"""Compare installed binary versions against Canonical's USN dpkg thresholds, offline."""
import argparse
import bz2
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
RECORD = HERE / "usn.json"
SOURCE = "https://security-metadata.canonical.com/oval/com.ubuntu.noble.usn.oval.xml.bz2"
PIN = "20e1337c5f4478ec65b32a82375cf95e9fa30813519611ad45fdc9bb6727a341"


def require(ok):
    if not ok:
        raise ValueError("USN evidence requires review")


def older(version, fixed):
    require(all(re.fullmatch(r"[0-9][0-9.+:~a-zA-Z-]{0,120}", v) for v in (version, fixed)))
    status = subprocess.run(["dpkg", "--compare-versions", version, "lt", fixed],
                            env={"PATH": "/usr/bin:/bin"}, timeout=5).returncode
    require(status in (0, 1))
    return status == 0


def feed(path):
    require(path.is_file() and not path.is_symlink() and path.stat().st_size < 4 << 20)
    archive = path.read_bytes()
    require(sha256(archive).hexdigest() == PIN)
    xml = bz2.BZ2Decompressor().decompress(archive, max_length=64 << 20)
    require(len(xml) < 64 << 20 and b"<!DOCTYPE" not in xml and b"<!ENTITY" not in xml)
    return ET.fromstring(xml)


def collect(root, installed):
    """Compute candidate notices only. Applicability logic outside dpkg remains unassessed."""
    generator, definitions, tests, objects, states, variables = root
    refs = defaultdict(set)
    severity = {}
    for definition in definitions:
        notices = [n.get("ref_id") for n in definition.findall("./{*}metadata/{*}reference")
                   if n.get("source") == "USN"]
        for notice in notices:
            severity[notice] = definition.findtext("./{*}metadata/{*}advisory/{*}severity")
        for criterion in definition.findall(".//{*}criterion"):
            refs[criterion.get("test_ref")].update(notices)
    names = {v.get("id"): {n.text for n in v} for v in variables if v.tag.endswith("}constant_variable")}
    group = {o.get("id"): names[o[0].get("var_ref")] for o in objects if o.tag.endswith("}dpkginfo_object")}
    limits = {s.get("id"): s[0].text for s in states if s.tag.endswith("}dpkginfo_state")
              and len(s) == 1 and s[0].get("operation") == "less than"
              and s[0].get("datatype") == "debian_evr_string"}
    comparisons = defaultdict(set)
    dpkg = supported = 0
    for test in tests:
        if test.tag.endswith("}dpkginfo_test"):
            dpkg += 1
            state = test[1].get("state_ref")
            if state in limits and refs[test.get("id")]:
                supported += 1
                for name in group[test[0].get("object_ref")] & installed.keys():
                    comparisons[name, limits[state]].update(refs[test.get("id")])
    require(dpkg == 1785 and supported and comparisons)
    candidates = [{"package": name, "installed": installed[name], "fixed": limit, "notices": sorted(notices)}
                  for (name, limit), notices in sorted(comparisons.items()) if older(installed[name], limit)]
    covered = {key[0] for key in comparisons}
    return {"feed": SOURCE, "sha256": PIN, "feedTimestamp": generator.find("{*}timestamp").text,
            "scope": "binary-version-candidates-only", "installed": len(installed),
            "coverage": len(covered), "withoutThreshold": sorted(installed.keys() - covered),
            "dpkgTests": dpkg, "testsWithThresholdAndNotice": supported,
            "comparisons": len(comparisons), "candidates": candidates,
            "noticeSeverity": {n: severity[n] for c in candidates for n in c["notices"]}}


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--oval", type=Path, help="Path to the exact reviewed compressed feed")
    parser.add_argument("--emit", action="store_true")
    args = parser.parse_args()
    raw = (HERE / "evidence.json").read_bytes()
    installed = {p["package"]: p["version"] for p in json.loads(raw)["installed"]}
    if args.oval:
        result = collect(feed(args.oval), installed)
        result["imageEvidenceSha256"] = sha256(raw).hexdigest()
    else:
        require(not args.emit)
        result = json.loads(RECORD.read_bytes())
    require(result["imageEvidenceSha256"] == sha256(raw).hexdigest() and result["sha256"] == PIN
            and result["feed"] == SOURCE and result["scope"] == "binary-version-candidates-only"
            and result["installed"] == len(installed) == result["coverage"] + len(result["withoutThreshold"]))
    for c in result["candidates"]:
        require(installed[c["package"]] == c["installed"] and c["notices"] and older(c["installed"], c["fixed"]))
    require(set(result["noticeSeverity"]) == {n for c in result["candidates"] for n in c["notices"]})
    rendered = json.dumps(result, sort_keys=True, indent=2) + "\n"
    if args.emit:
        print(rendered, end="")
    else:
        require(rendered.encode() == RECORD.read_bytes())
        print(len(result["candidates"]), "Ubuntu package/threshold candidates. No release authority.")


if __name__ == "__main__":
    main()
