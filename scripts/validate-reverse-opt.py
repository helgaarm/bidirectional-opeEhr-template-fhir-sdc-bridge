#!/usr/bin/env python3
"""Check locked synthetic reverse fixtures, or replay and validate one local review draft offline."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import csv
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import tempfile

from lxml import etree

ROOT = Path(__file__).resolve().parents[1]
CHECKS = ROOT / "validation/reverse"
VERIFY = runpy.run_path(str(CHECKS / "graph.py"))["verify"]
FIXTURES = runpy.run_path(str(ROOT / "scripts/comparison-fixtures.py"))
JAVA = runpy.run_path(str(ROOT / "scripts/comparison-java.py"))
REPLAY = runpy.run_path(str(ROOT / "scripts/reverse-archetype.py"))
SOURCES = ROOT / "comparison/fixtures/sources.lock.json"
NS = FIXTURES["NS"]
# Fixture mode never gives unreviewed XML to a parser. Update only after checking the draft.
APPROVED_XML = {
    "medication-intake": "75a299a0c86bab6f3b149ab81ad207b208b3cd7200d4a5e755b94b4adc16db1e",
    "intake-constraints": "3aa97ca5e6b4b92ac93c14d7366a9e7987d0aa11694f0f1b6cf76195fd9e3ade",
    "forward-simple": "dc384f084dd5286acf175533380c719a3db7e535283c97bdc6db005fe6017525",
}


def require(ok, message):
    if not ok:
        raise SystemExit(message)


def digest(data):
    return sha256(data).hexdigest()


def compact(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()


def prepare(cache, fetch):
    # Only locked Maven Central JARs and the five ITS-XML files. Never use URLs in a draft.
    require(os.pathsep not in str(cache) and not cache.is_relative_to(ROOT), "Use a comparison cache outside the repository")
    pins = json.loads(SOURCES.read_bytes())["pins"]
    schemas = {}
    for name in ("Template", "OpenehrProfile", "Archetype", "Resource", "BaseTypes"):
        key = "v1/" + name + ".xsd"
        path, pin = cache / key, pins[key]
        url = "https://specifications.openehr.org/releases/ITS-XML/Release-1.0.2/components/ALL/" + name + ".xsd"
        require(path == path.resolve() and url == pin["url"], "Untrusted schema location")
        if fetch and not path.exists():
            raw = subprocess.check_output(["curl", "-qfsS", "--proto", "=https", "--max-time", "60",
                                           "--max-filesize", "2000000", "--retry", "2", url], timeout=200)
            require(digest(raw) == pin["sha256"], "Schema download digest mismatch")
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as stream:
                stream.write(raw)
        require(path.is_file(), "Missing XSD. Prepare the cache with --fetch-only")
        schemas[key] = path.read_bytes()
        require(digest(schemas[key]) == pin["sha256"], "Cached schema digest mismatch")
    with JAVA["LOCK"].open(encoding="utf-8") as stream:
        entries = list(csv.DictReader(stream, delimiter="\t"))
    with ThreadPoolExecutor(max_workers=4) as pool:
        jars = list(pool.map(lambda item: JAVA["jar"](item, cache / "java-m2", fetch), entries))
    return FIXTURES["load_schema"](schemas), os.pathsep.join(jars)


def compile_probe(folder, jars):
    subprocess.run(["java", "-m", "jdk.compiler/com.sun.tools.javac.Main", "-proc:none",
                    "-encoding", "UTF-8", "-cp", jars, "-d", folder, CHECKS / "ValidateOpt.java"],
                   cwd=folder, check=True, timeout=60, capture_output=True)

    def inspect(xml):
        command = ["java", "-Xmx512m", "-Duser.language=en", "-Duser.country=US",
                   f"-Duser.home={folder}", f"-Djava.io.tmpdir={folder}",
                   "-Djavax.xml.accessExternalDTD=", "-Djavax.xml.accessExternalSchema=",
                   "-Djdk.xml.maxElementDepth=128", "-cp", folder + os.pathsep + jars, "ValidateOpt"]
        result = subprocess.run(command, cwd=folder, check=True, timeout=60, input=xml, capture_output=True)
        return json.loads(result.stdout)

    return inspect


def unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "Duplicate input key")
    return obj


def load(path, fhir="4.0.1"):
    # Input is a private, bounded snapshot in both modes.
    doc = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)
    model, opt, report = doc["canonical"], doc["opt"], doc["report"]
    source, = model["sources"]
    key = source["sha256"]
    require(source == report["source"] and source["format"] == "FHIR-Questionnaire"
            and source["version"] == fhir, "Unexpected source")
    require(report["mode"] == "extended" and report["status"] == "review"
            and report["strategy"] == "generic-storage" and opt["status"] == "draft"
            and report["conformanceClaims"] == [] and report["reviewRequired"]
            and report["coverage"]["semantic"]["status"] == "not-assessed", "Expected a review draft")
    xml = opt["xml"].encode()
    require(len(xml) <= 65536 and digest(xml) == opt["sha256"]
            and opt["templateId"] == "bridge-draft-" + key[:16] + ".v0", "Unexpected OPT identity")
    return model, xml, report


def parse(xml):
    if b"<!DOCTYPE" in xml or b"\0" in xml:
        return None
    parser = etree.XMLParser(encoding="UTF-8", no_network=True, load_dtd=False, resolve_entities=False)
    return etree.fromstring(xml, parser)


def controls(schema, inspect, root, model, fixture):
    # Only mutate the already validated first synthetic fixture. Bypass envelope
    # hashes here to exercise each independent validator on the changed XML.
    results = {}
    doctype = b'<!DOCTYPE template [<!ENTITY probe "inert">]>' + etree.tostring(root)
    require(parse(doctype) is None and inspect(doctype)["status"] == "blocked", "DTD guard failed")
    results["doctype"] = "blocked-before-parse"
    missing = deepcopy(root)
    missing.remove(missing.find(f"{{{NS}}}template_id"))
    for name, xml, status in (
        ("missing-template-id", etree.tostring(missing), "invalid"),
        ("wrong-namespace", etree.tostring(root).replace(NS.encode(), b"urn:bridge:wrong"), "rejected"),
    ):
        require(not schema.validate(parse(xml)) and inspect(xml)["status"] == status,
                "Independent XML control mismatch")
        results[name] = "xsd-invalid+xmlbeans-" + status
    for name, path, value, reason in (
        ("wrong-template-id", "template_id/value", "unrelated.v0", "template"),
        ("wrong-archetype", "definition/archetype_id/value", "openEHR-EHR-COMPOSITION.other.v0", "archetype"),
        ("changed-occurrence", "definition/occurrences/lower", "0", "occurrences"),
        ("changed-existence", "definition/attributes/existence/lower", "0", "existence"),
        ("changed-cardinality", "definition/attributes/cardinality/interval/upper", "2", "cardinality"),
        ("unordered-items", ".//cardinality/is_ordered", "false", "cardinality"),
        ("duplicate-term", "definition/term_definitions", None, "terms"),
        ("duplicate-text", "definition/term_definitions/items", None, "terms"),
        ("changed-label", "definition/term_definitions/items", "unrelated", "terms"),
    ):
        altered = deepcopy(root)
        target = altered.find(path, {"": NS})
        if value is None:
            target.addnext(deepcopy(target))
        else:
            target.text = value
        require(schema.validate(altered), "Expected XSD-valid semantic control")
        try:
            VERIFY(altered, model, fixture)
        except ValueError as exc:
            require(str(exc) == reason, "Control failed for unexpected reason")
            results[name] = "xsd-valid+rejected-" + reason
        else:
            raise SystemExit("Undetected graph alteration")
    return results


def tool_versions():
    return {"clinicalApproval": False, "lxml": etree.__version__,
            "libxml2": ".".join(map(str, etree.LIBXML_VERSION)),
            "schemaRelease": "ITS-XML 1.0.2", "sourcesLockSha256": digest(SOURCES.read_bytes()),
            "xmlbeans": "3.1.0", "ehrbaseSdk": "2.37.0", "runtimeLockSha256": digest(JAVA["LOCK"].read_bytes())}


def validate_local(args, schema, inspect, work):
    # The Java replay verifies a private byte snapshot of the original source and
    # the complete envelope. Never parse arbitrary XML from the submitted file.
    source, envelope = work / "source.json", work / "result.json"
    REPLAY["snapshot"](args.source, source)
    REPLAY["snapshot"](args.inputs[0], envelope)
    fhir = args.fhir or "4.0.1"
    REPLAY["replay"](args.m2.resolve(), work, source, envelope, fhir)
    model, xml, report = load(envelope, fhir)
    require(report["source"]["sha256"] == digest(source.read_bytes()), "Unexpected replay identity")
    root = parse(xml)
    require(root is not None and schema.validate(root), "Generated OPT failed XSD or XML guard")
    result = inspect(xml)
    require(result["status"] == "valid", "XMLBeans did not validate generated OPT")
    wt = result["webTemplate"]
    require(wt["templateId"] == root.findtext("template_id/value", namespaces={"": NS})
            and wt["version"] == "2.3" and wt["tree"]["rmType"] == "COMPOSITION"
            and wt["tree"]["nodeId"] == model["clinical"]["nodes"][0]["archetypeId"], "Unexpected SDK root")
    print(json.dumps({"scope": "local-replayed-draft", **tool_versions(), "java": result["runtime"],
                      **({"sourceFhir": fhir} if args.fhir else {}),
                      "replayVerified": True, "xsd": "valid", "xmlbeansValidation": "valid",
                      "sdkProjection": "2.3", "independentGraphCheck": "not-run"}, indent=2))


def validate_fixtures(args, schema, inspect, work):
    fixtures = {}
    for name in ("medication-intake", "intake-constraints"):
        data = (ROOT / f"examples/reverse/inputs/{name}.json").read_bytes()
        fixtures[digest(data)] = json.loads(data), name
    q = json.loads((ROOT / "examples/conversion/generated-simple.json").read_bytes())["questionnaire"]
    fixtures[digest(compact(q))] = q, "forward-simple"
    evidence = {"scope": "synthetic-unmanaged-drafts", **tool_versions(), "cases": []}
    templates = {}
    for index, path in enumerate(args.inputs):
        envelope = work / f"envelope-{index}.json"
        REPLAY["snapshot"](path, envelope)
        model, xml, report = load(envelope)
        key = report["source"]["sha256"]
        require(key in fixtures and digest(xml) == APPROVED_XML[fixtures[key][1]]
                and report["canonicalSha256"] == digest(compact(model)), "Unexpected synthetic fixture")
        fixture = fixtures[key]
        root = parse(xml)
        require(root is not None and schema.validate(root), "Generated OPT failed XSD or XML guard")
        verify_sdk = VERIFY(root, model, fixture)
        result = inspect(xml)
        require(result["status"] == "valid", "XMLBeans did not validate generated OPT")
        evidence["java"] = result["runtime"]
        wt = result["webTemplate"]
        summary = verify_sdk(wt)
        templates[path.name] = compact(wt)
        evidence["cases"].append({"fixture": fixture[1], "sourceSha256": model["sources"][0]["sha256"],
                                  "optSha256": digest(xml), "xsd": "valid", "xmlbeans": "valid",
                                  "webTemplate": "2.3", "wtSha256": digest(templates[path.name]), **summary})
        if len(templates) == 1:
            evidence["controls"] = controls(schema, inspect, root, model, fixture)
    if args.wt_dir:
        args.wt_dir.mkdir(mode=0o700)
        for name, data in templates.items():
            with (args.wt_dir / name).open("xb") as stream:
                stream.write(data)
    print(json.dumps(evidence, indent=2))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cache", type=Path, default=os.environ.get("COMPARISON_CACHE", "/workspace/bridge-comparison-cache"))
    cli.add_argument("--fetch-only", action="store_true", help="Acquire locked tools only, without inputs")
    cli.add_argument("--source", type=Path, help="Original Questionnaire for one local draft. Requires Java replay.")
    cli.add_argument("--fhir", choices=("4.0.1", "4.3.0", "5.0.0"),
                     help="Explicit Questionnaire release for --source (default 4.0.1)")
    cli.add_argument("--m2", type=Path, default=os.environ.get("BRIDGE_M2", ROOT / ".cache/m2"),
                     help="Locked core dependencies for --source")
    cli.add_argument("--wt-dir", type=Path, help="New directory for SDK Web Templates (same names as inputs)")
    cli.add_argument("inputs", type=Path, nargs="*")
    args = cli.parse_args()
    require(not args.fhir or args.source, "--fhir requires --source")
    if args.fetch_only:
        require(not args.source and not args.wt_dir and not args.inputs, "Acquisition does not accept inputs or export options")
        prepare(args.cache.resolve(), True)
        print("Verified the pinned XSD and SDK runtime dependencies.")
        return
    if args.source:
        require(len(args.inputs) == 1 and not args.wt_dir and os.pathsep not in str(args.m2.resolve()),
                "Local validation requires a source and a single result. No Web Template export.")
    else:
        require(1 <= len(args.inputs) <= 16 and len({p.name for p in args.inputs}) == len(args.inputs)
                and all(re.fullmatch(r"[a-z][a-z0-9-]{0,63}\.json", p.name) for p in args.inputs),
                "Supply distinct, lowercase synthetic JSON fixture names")
        require(not args.wt_dir or not (args.wt_dir.exists() or args.wt_dir.is_symlink()),
                "The SDK export directory must be new")
    schema, jars = prepare(args.cache.resolve(), False)
    with tempfile.TemporaryDirectory() as folder:
        require(os.pathsep not in folder, "Unsupported temp directory")
        inspect = compile_probe(folder, jars)
        work = Path(folder) / "replay"
        work.mkdir(mode=0o700)
        if args.source:
            validate_local(args, schema, inspect, work)
        else:
            validate_fixtures(args, schema, inspect, work)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, LookupError, TypeError, AttributeError, RecursionError,
            etree.LxmlError, subprocess.SubprocessError):
        raise SystemExit("OPT validation failed. Check the inputs, locked tools and draft graph.") from None
