"""Compare installed binary versions against Canonical's USN dpkg thresholds, offline."""
import argparse
import bz2
from collections import defaultdict
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
RECORD = HERE / "usn.json"
THRESHOLDS = HERE / "thresholds.json"
SOURCE = "https://security-metadata.canonical.com/oval/com.ubuntu.noble.usn.oval.xml.bz2"
PIN = "1a8a1918468f4ff09e8b423d4c3f96840c825353d6cb70c480e1dab6e0492ee8"
THRESHOLDS_SHA256 = "bcd877fd876aa69c6c04fd032f73b5e4eb845aa70c23998fad301ad00b87dade"


def require(ok):
    if not ok:
        raise ValueError("USN evidence requires review")


@lru_cache(maxsize=512)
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
    reader = bz2.BZ2Decompressor()
    xml = reader.decompress(archive, max_length=64 << 20)
    require(reader.eof and not reader.unused_data)
    require(len(xml) < 64 << 20 and b"<!DOCTYPE" not in xml and b"<!ENTITY" not in xml)
    return ET.fromstring(xml)


def collect(root, installed):
    """Keep the limits for every installed name, independent of its installed version."""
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
    thresholds = {name: {} for name in installed}
    dpkg = supported = 0
    for test in tests:
        if test.tag.endswith("}dpkginfo_test"):
            dpkg += 1
            state = test[1].get("state_ref")
            if state in limits and refs[test.get("id")]:
                supported += 1
                for name in group[test[0].get("object_ref")] & installed.keys():
                    for notice in refs[test.get("id")]:
                        # This feed declares one fixed version per binary and notice.
                        require(thresholds[name].setdefault(notice, limits[state]) == limits[state])
    require(dpkg == supported == 1796)
    timestamp = generator.find("{*}timestamp").text
    require(timestamp == "2026-12-18T09:42:21")
    affected = {n for limits in thresholds.values() for n in limits}
    require(len(affected) == 154)
    return {"feed": SOURCE, "sha256": PIN, "feedTimestamp": timestamp,
            "dpkgTests": dpkg, "testsWithThresholdAndNotice": supported,
            "noticeSeverity": {n: severity[n] for n in affected}, "thresholds": thresholds}


def encode(data):
    return (json.dumps(data, sort_keys=True, indent=2) + "\n").encode()


def packages(raw):
    rows = json.loads(raw)["installed"]
    installed = {p["package"]: p["version"] for p in rows}
    require(len(installed) == len(rows) == 145)
    return installed


def review(raw, root=None):
    """Recompute candidates even without the full feed. No full OVAL applicability claim."""
    installed = packages(raw)
    projection = THRESHOLDS.read_bytes()
    require(sha256(projection).hexdigest() == THRESHOLDS_SHA256)
    if root is not None:
        require(encode(collect(root, installed)) == projection)
    metadata = json.loads(projection)
    thresholds = metadata.pop("thresholds")
    severity = metadata.pop("noticeSeverity")
    require(metadata["sha256"] == PIN and metadata["feed"] == SOURCE and thresholds.keys() == installed.keys())
    comparisons = defaultdict(set)
    for name, limits in thresholds.items():
        for notice, fixed in limits.items():
            comparisons[name, fixed].add(notice)
    covered = {key[0] for key in comparisons}
    require(len(comparisons) == 344 and len(covered) == 83)
    candidates = [{"package": name, "installed": installed[name], "fixed": limit, "notices": sorted(notices)}
                  for (name, limit), notices in sorted(comparisons.items()) if older(installed[name], limit)]
    return {**metadata, "thresholdsSha256": THRESHOLDS_SHA256, "imageEvidenceSha256": sha256(raw).hexdigest(),
            "scope": "binary-version-candidates-only", "installed": len(installed),
            "coverage": len(covered), "withoutThreshold": sorted(installed.keys() - covered),
            "comparisons": len(comparisons), "candidates": candidates,
            "noticeSeverity": {n: severity[n] for c in candidates for n in c["notices"]}}


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--oval", type=Path, help="Path to the exact reviewed compressed feed")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--emit", action="store_true", help="Print a proposed image report from the reviewed feed")
    mode.add_argument("--emit-thresholds", action="store_true", help="Print the installed-name projection of the feed")
    args = parser.parse_args()
    raw = (HERE / "evidence.json").read_bytes()
    if (args.emit or args.emit_thresholds) and not args.oval:
        parser.error("Supply --oval to regenerate evidence")
    root = feed(args.oval) if args.oval else None
    if args.emit_thresholds:
        sys.stdout.buffer.write(encode(collect(root, packages(raw))))
        return
    result = review(raw, root)
    if args.emit:
        sys.stdout.buffer.write(encode(result))
    else:
        require(encode(result) == RECORD.read_bytes() and not result["candidates"])
        print(len(result["candidates"]), "Ubuntu package/threshold candidates. No release authority.")


if __name__ == "__main__":
    main()
