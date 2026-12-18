#!/usr/bin/env python3
"""Offline SDK instance checks on the two reviewed, synthetic OPT and COMPOSITION pairs."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from hashlib import sha256
import json
import os
from pathlib import Path
import runpy
import subprocess
import tempfile

from lxml import etree

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OPT = runpy.run_path(str(ROOT / "scripts/validate-reverse-opt.py"))
JAVA = OPT["JAVA"]
EXTRA = HERE / "runtime.tsv"
CHECKS = runpy.run_path(str(HERE / "checks.py"))
# Never send an unreviewed _type or untrusted XML to the SDK, even in --write mode.
FIXTURES = {
    "medicines": ("reverse/generated-intake.json",
                  "75a299a0c86bab6f3b149ab81ad207b208b3cd7200d4a5e755b94b4adc16db1e",
                  "99b1b8dd05de4a9a33e7791d0d1e8f9866f96b828f1bc6492455a1a4e1126559"),
    "measurements": ("data/measurements/model.json",
                     "70823489ca71bf23d2f3edf38cd949a3cde9544f8e8c8834f239fb92150c1e3f",
                     "fcf45cd72cb3241451c5f020e154ce0c3e2aa3eb93c778dce0ca6533c7aac637"),
}


def prepare(cache, fetch):
    cache = cache.resolve()
    schema, base = OPT["prepare"](cache, fetch)
    with EXTRA.open(encoding="utf-8") as stream, ThreadPoolExecutor(max_workers=4) as pool:
        rows = csv.DictReader(stream, delimiter="\t")
        additions = pool.map(lambda item: JAVA["jar"](item, cache / "instance-sdk", fetch), rows)
        return schema, os.pathsep.join([base, *additions])


def classpath(cache, fetch):
    """Shared with the SDK simplified formats check."""
    return prepare(cache, fetch)[1]


def compile_probe(folder, jars):
    subprocess.run(["java", "-m", "jdk.compiler/com.sun.tools.javac.Main", "-proc:none",
                    "-encoding", "UTF-8", "-cp", jars, "-d", folder, HERE / "ValidateComposition.java"],
                   cwd=folder, check=True, timeout=60, capture_output=True)

    def inspect(xml, samples):
        command = ["java", "-Xmx512m", "-Duser.language=en", "-Duser.country=US", "-Duser.timezone=UTC",
                   f"-Duser.home={folder}", f"-Djava.io.tmpdir={folder}",
                   "-Djavax.xml.accessExternalDTD=", "-Djavax.xml.accessExternalSchema=",
                   "-Djdk.xml.maxElementDepth=128", "-cp", folder + os.pathsep + jars, "ValidateComposition"]
        request = json.dumps({"xml": xml, "samples": samples}).encode()
        result = subprocess.run(command, cwd=folder, check=True, timeout=60, input=request, capture_output=True)
        return json.loads(result.stdout)

    return inspect


def medicines_controls(raw):
    for name in ("missing-composer", "missing-element-value", "missing-name-in-first-repeat",
                 "duplicate-boolean", "duplicate-entry", "unknown-child", "wrong-template-id", "wrong-value-type"):
        data = json.loads(raw)
        items = data["content"][0]["data"]["items"][0]["items"]
        if name == "missing-composer":
            del data["composer"]
        elif name == "missing-element-value":
            del items[0]["value"]
        elif name == "missing-name-in-first-repeat":
            del items[1]["items"][0]
        elif name == "duplicate-boolean":
            items.insert(0, items[0])
        elif name == "duplicate-entry":
            data["content"] *= 2
        elif name == "unknown-child":
            items.append(dict(items[0], archetype_node_id="at9999"))
        elif name == "wrong-template-id":
            data["archetype_details"]["template_id"]["value"] = "other.v0"
        elif name == "wrong-value-type":
            items[0]["value"] = {"_type": "DV_QUANTITY", "magnitude": 1.5, "units": "cm", "precision": 1}
        yield name, json.dumps(data)


def measurements_controls(raw):
    # A float parse and re-encode would already have erased the original 171.20 scale.
    for name, old, new in (
        ("missing-units", '"units": "cm",', ""),
        ("wrong-units", '"units": "cm"', '"units": "kg"'),
        ("fractional-count", '"magnitude": 0', '"magnitude": 1.25'),
        ("string-magnitude", '171.20', '"171.20"'),
        ("fractional-precision", '"precision": 2', '"precision": 2.1'),
        ("incorrect-precision", '"precision": 2', '"precision": 0'),
        ("lossy-magnitude", '171.20', '171.20999999999999991'),
    ):
        if old not in raw:
            raise ValueError("Unexpected measurement fixture")
        changed = raw.replace(old, new, 1)
        if name == "lossy-magnitude":
            # Keep the declared precision consistent so the SDK readback must catch the loss.
            changed = changed.replace('"precision": 2', '"precision": 17', 1)
        yield name, changed


def snapshot(path, limit):
    if not path.is_file() or path.resolve() != path:
        raise ValueError("Unexpected fixture path")
    with path.open("rb") as stream:
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("Oversized fixture")
    return raw


def validate(name, schema, inspect):
    model, xml_digest, data_digest = FIXTURES[name]
    opt = json.loads(snapshot(ROOT / "examples" / model, 1048576), object_pairs_hook=OPT["unique"])["opt"]
    xml = opt["xml"].encode()
    raw = snapshot(ROOT / "examples/data" / name / "composition.json", 65536)
    if (len(xml) > 65536 or sha256(raw).hexdigest() != data_digest
            or sha256(xml).hexdigest() != xml_digest or opt["sha256"] != xml_digest):
        raise ValueError("Unreviewed fixture")
    template = OPT["parse"](xml)
    schema.assertValid(template)
    for element in template.iter():
        element.tag = etree.QName(element).localname
    original = raw.decode()
    controls = medicines_controls if name == "medicines" else measurements_controls
    samples = {"original": original, **dict(controls(original))}
    sdk = inspect(xml.decode(), samples)
    if (sdk["templateId"] != template.findtext("template_id/value") or sdk["webTemplate"] != "2.3"
            or sdk["archetypeId"] != template.findtext("definition/archetype_id/value")):
        raise ValueError("Wrong SDK projection")
    results = {}
    for case, payload in samples.items():
        outcome = CHECKS["results"](template, payload, sdk["samples"][case])
        if CHECKS["clean"](outcome) != (case == "original"):
            raise ValueError("Unexpected acceptance or rejection")
        results[case] = outcome
    return {"optSha256": xml_digest, "compositionSha256": data_digest, "optXsd": "valid", "xmlbeans": "valid",
            "webTemplate": sdk["webTemplate"], "original": results.pop("original"), "controls": results}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cache", type=Path, default=os.environ.get("COMPARISON_CACHE", ROOT.parent / "bridge-comparison-cache"))
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--fetch-only", action="store_true", help="Download locked dependencies without reading any inputs")
    mode.add_argument("--write", action="store_true", help="Update the evidence file")
    args = cli.parse_args()
    schema, jars = prepare(args.cache, args.fetch_only)
    if args.fetch_only:
        print("Verified pinned openEHR SDK instance dependencies.")
        return
    evidence = {"scope": "synthetic-instances", "clinicalApproval": False, "ehrbaseSdk": "2.37.0",
                "archie": "3.13.0", "xmlbeans": "3.1.0", "schemaRelease": "ITS-XML 1.0.2",
                "sourcesLockSha256": sha256(OPT["SOURCES"].read_bytes()).hexdigest(),
                "baseRuntimeLockSha256": sha256(JAVA["LOCK"].read_bytes()).hexdigest(),
                "extraRuntimeLockSha256": sha256(EXTRA.read_bytes()).hexdigest()}
    with tempfile.TemporaryDirectory() as folder:
        if os.pathsep in folder:
            raise ValueError("Unsupported temp directory")
        inspect = compile_probe(folder, jars)
        evidence["cases"] = {name: validate(name, schema, inspect) for name in FIXTURES}
    output = (json.dumps(evidence, indent=2) + "\n").encode()
    saved = HERE / "evidence.json"
    if args.write:
        saved.write_bytes(output)
    elif saved.read_bytes() != output:
        raise SystemExit("Unexpected SDK validation results. Inspect the locked tools and synthetic fixtures.")
    print("Verified both synthetic compositions and their controls.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, LookupError, TypeError, RecursionError, etree.LxmlError, subprocess.SubprocessError):
        raise SystemExit("SDK validation failed. Check the locked dependencies and synthetic fixtures.") from None
