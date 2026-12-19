"""Review installed Noble binaries without a USN threshold. All modes are offline."""
import argparse
import bz2
from collections import Counter
from hashlib import sha256
from io import BytesIO
import json
import lzma
from pathlib import Path
import re
import runpy
import sys
from xml.etree import ElementTree as ET

HERE = Path(__file__).resolve().parent
NOTICES = runpy.run_path(str(HERE / "notices.py"))
RECORD = HERE / "gaps.json"
REPORT_SHA256 = "26280b7de67a13a86f872effab5584ae644f5c3a98b9c16b068694ac64db7753"
SUITES = ("noble", "noble-security", "noble-updates")
INDEX = "main/binary-amd64/Packages.xz"
# Exact InRelease bytes checked separately with the Ubuntu 2018 archive signing key.
PINS = {
    "noble-InRelease": "cdb2f31d809f589719a53c6ad15f255b27569c4059542ada282aaa21b8e164b0",
    "noble-Packages.xz": "2a6a199e1031a5c279cb346646d594993f35b1c03dd4a82aaa0323980dd92451",
    "noble-security-InRelease": "0ba60d213ba7e63c6978e92df45412b78adff794b500d1b8b457006055922e7d",
    "noble-security-Packages.xz": "bbf90267c1264ce8aeddfd326852d6e6e7da48f73ee9b8b4cb74844d931aa727",
    "noble-updates-InRelease": "2a3732bcd054f2f44cb7ff3f2cb45dd81f009f87bd2abca1237f1a79bd2032c3",
    "noble-updates-Packages.xz": "ea0b9a7c2e73e14d1cadeb6024a7c103ed1187396a209b717965527c63532801",
    "usn.bz2": NOTICES["PIN"],
    "cve.bz2": "603a8b5916f415464c70456c08f71ae92b7cb39fd0de3745c16b701f3054dbad",
    "CVE-2026-102473.json": "e5c562785028cfc92859e29f15b6981d14c373633807e09fd393cc645e7b2a71",
    "CVE-2026-102474.json": "6474673ef95f26a7819749903d44d191829fbf230a7d35be37b3ca28b63092db",
    "CVE-2026-112060.json": "d6b400b6510797cc0138acb8d14bacf94e96b5f1b5e6d5fd3aad608a2cfa11d0",
    "CVE-2026-112061.json": "d40a38b668bc9fe433219f7a6560d7c99bdbf2f9f8684fc0e7f68c9ad7a7d831",
    "CVE-2026-54369.json": "d2134526cdc903f013318f484c643b7a30308d589888b3800409454b1e20fd1a",
    "CVE-2026-54370.json": "c9527d3d68b7e0bf83e39c66304c5ce899300472583fd7724dd9df58551f0266",
}
CVE_TIME = "2026-12-18T10:10:59"
encode = NOTICES["encode"]


def require(ok):
    if not ok:
        raise ValueError("Noble coverage evidence requires review")


def pinned(folder, name):
    path = folder / name
    require(path.is_file() and not path.is_symlink() and path.stat().st_size < 16 << 20)
    raw = path.read_bytes()
    require(sha256(raw).hexdigest() == PINS[name])
    return raw


def inventory(image, usn, root=None):
    report = NOTICES["review"](image, root)
    require(encode(report) == usn and not report["candidates"])
    names = set(report["withoutThreshold"])
    result = {p["package"]: {k: p[k] for k in ("arch", "source", "sourceVersion", "version")}
              for p in json.loads(image)["installed"] if p["package"] in names}
    require(len(result) == len(names) == 62)
    return result


def index_versions(suite, release, compressed, installed):
    header, hashes = release.decode().split("\nSHA256:\n")
    require({"Origin: Ubuntu", "Codename: noble", "Suite: " + suite} <= set(header.splitlines()))
    section = hashes.split("\nAcquire-By-Hash:", 1)[0]
    row, = [s.split() for s in section.splitlines() if s.endswith(" " + INDEX)]
    require(row == [sha256(compressed).hexdigest(), str(len(compressed)), INDEX])
    reader = lzma.LZMADecompressor(memlimit=64 << 20)
    data = reader.decompress(compressed, max_length=16 << 20)
    require(reader.eof)
    # The original release index ends in a second empty XZ stream.
    if reader.unused_data:
        end = lzma.LZMADecompressor(memlimit=64 << 20)
        require(suite == "noble" and not end.decompress(reader.unused_data, max_length=1)
                and end.eof and not end.unused_data)
    versions = {}
    for paragraph in data.decode().split("\n\n"):
        name = paragraph.partition("\n")[0].removeprefix("Package: ")
        if name not in installed:
            continue
        fields = [line.split(": ", 1) for line in paragraph.splitlines()
                  if not line.startswith((" ", "\t")) and ": " in line]
        entry = dict(fields)
        source, revision = re.fullmatch(r"([a-z0-9+.-]+)(?: \(([^)]+)\))?", entry.get("Source", name)).groups()
        pkg = installed[name]
        require(len(fields) == len(entry) and name not in versions and entry["Package"] == name
                and entry["Architecture"] == pkg["arch"] and source == pkg["source"])
        if entry["Version"] == pkg["version"]:
            require((revision or entry["Version"]) == pkg["sourceVersion"])
        versions[name] = entry["Version"]
    return versions


def cve_tests(tests, objects, variables, installed):
    values = {v.get("id"): {x.text for x in v} for v in variables if v.tag.endswith("}constant_variable")}
    binaries = {o.get("id"): values[o[0].get("var_ref")] for o in objects if o.tag.endswith("}dpkginfo_object")}
    matched = {}
    counts = Counter()
    for test in tests:
        if not test.tag.endswith("}dpkginfo_test"):
            continue
        counts[len(test)] += 1
        names = binaries[test[0].get("object_ref")] & installed.keys()
        if names:
            # The three selected tests check existence only. Never fold a new state into this category.
            require(len(test) == 1 and test.get("check_existence") == "at_least_one_exists"
                    and test.get("check") == "at least one")
            name, = names
            matched[test.get("id")] = name
    require(len(values) == len(binaries) == 2854 and counts == {1: 2461, 2: 1879} and len(matched) == 3)
    return matched


def signals(compressed, installed):
    reader = bz2.BZ2Decompressor()
    xml = reader.decompress(compressed, max_length=336 << 20)
    require(reader.eof and not reader.unused_data and b"<!DOCTYPE" not in xml and b"<!ENTITY" not in xml)
    # The package selectors follow the 42,635 definitions. Read selectors first, then
    # stream the definitions so descriptions and unrelated criteria do not accumulate.
    head = xml.index(b"<definitions>")
    tail = xml.index(b"</definitions>") + len(b"</definitions>")
    generator, tests, objects, _, variables = ET.fromstring(xml[:head] + xml[tail:])
    require(generator.findtext("{*}timestamp") == CVE_TIME)
    matches = cve_tests(tests, objects, variables, installed)
    result = {name: {} for name in installed}
    for _, item in ET.iterparse(BytesIO(xml)):
        if not item.tag.endswith("}definition"):
            continue
        for criterion in item.findall(".//{*}criterion"):
            name = matches.get(criterion.get("test_ref"))
            if name is None:
                continue
            criteria = item.find("{*}criteria")
            require(len(criteria) == 2 and criteria[1] == criterion and criteria.get("operator", "AND") == "AND"
                    and criteria[0].get("definition_ref") == "oval:com.ubuntu.noble:def:100"
                    and criteria[0].get("applicability_check") == "true" and criterion.get("negate", "false") == "false"
                    and criterion.get("comment") == installed[name]["source"] +
                    " source package in noble, might be affected and may need fixing.")
            metadata = item.find("{*}metadata")
            reference, = metadata.findall("{*}reference")
            cve, = metadata.findall("{*}advisory/{*}cve")
            require(metadata.findtext("{*}affected/{*}platform") == "Ubuntu 24.04 LTS"
                    and reference.get("source") == "CVE" and reference.get("ref_id") == cve.text
                    and re.fullmatch(r"CVE-\d{4}-\d+", cve.text) and cve.text not in result[name]
                    and cve.get("priority") == metadata.findtext("{*}advisory/{*}severity").lower())
            result[name][cve.text] = cve.get("priority")
        item.clear()
    return result


def triage(record, source, cve, priority):
    """Keep Canonical's release decision separate from package presence and runtime impact."""
    require(record["id"] == cve and record["priority"] == priority and record["status"] == "active")
    pkg, = [p for p in record["packages"] if p["name"] == source]
    status, = [s for s in pkg["statuses"] if s["release_codename"] == "noble"]
    require(status["status"] in ("ignored", "deferred") and status["pocket"] == "security")
    return {"source": source, "noble": status["status"], "updatedAt": record["updated_at"]}


def assemble(image, usn, installed, versions, cves, statuses):
    packages = {}
    exact = Counter()
    for name, pkg in installed.items():
        available = {s: versions[s][name] for s in SUITES if name in versions[s]}
        matches = [s for s, v in available.items() if v == pkg["version"]]
        require(matches and all(not NOTICES["older"](pkg["version"], v) for v in available.values()))
        exact.update(matches)
        packages[name] = {**pkg, "indexVersions": available, "exactIn": matches,
                          "cveStatus": "existence-only" if cves[name] else "unlisted", "cves": cves[name]}
    count = sum(bool(v) for v in cves.values())
    require({k: p["source"] for p in packages.values() for k in p["cves"]}
            == {k: v["source"] for k, v in statuses.items()})
    decisions = Counter(v["noble"] for v in statuses.values())
    require(decisions == {"deferred": 4, "ignored": 2})
    coverage = {"packages": len(packages), "sources": len({(p["source"], p["sourceVersion"]) for p in installed.values()}),
                "cveUnlisted": len(packages) - count, "cveExistenceOnly": count,
                "cveRecords": sum(map(len, cves.values())), "nobleDecisions": dict(decisions),
                "versionThresholds": 0, "exactBySuite": dict(exact)}
    return {"scope": "installed-binaries-without-usn-threshold", "coverage": coverage,
            "assessment": "unresolved", "packages": packages, "ubuntuTriage": statuses,
            "limits": ["Index matches compare metadata only. Installed file integrity is unassessed.",
                       "Existence tests give no fixed version. Unlisted packages may still be affected."],
            "imageEvidenceSha256": sha256(image).hexdigest(), "usnReportSha256": sha256(usn).hexdigest(),
            "snapshot": "20261219T070000Z", "index": INDEX, "sha256": PINS,
            "usnTimestamp": json.loads(usn)["feedTimestamp"], "cveTimestamp": CVE_TIME}


def reproduce(folder, image, usn):
    root = NOTICES["feed"](folder / "usn.bz2")
    installed = inventory(image, usn, root)
    del root
    versions = {s: index_versions(s, pinned(folder, s + "-InRelease"), pinned(folder, s + "-Packages.xz"), installed)
                for s in SUITES}
    cves = signals(pinned(folder, "cve.bz2"), installed)
    statuses = {cve: triage(json.loads(pinned(folder, cve + ".json")), installed[name]["source"], cve, priority)
                for name, group in cves.items() for cve, priority in group.items()}
    return assemble(image, usn, installed, versions, cves, statuses)


def review(image_raw, usn_raw, report_raw):
    """Reconcile the pinned projections with the current inventory and USN results without caches."""
    require(sha256(report_raw).hexdigest() == REPORT_SHA256)
    installed = inventory(image_raw, usn_raw)
    previous = json.loads(report_raw)
    rows = previous["packages"]
    versions = {s: {n: r["indexVersions"][s] for n, r in rows.items() if s in r["indexVersions"]} for s in SUITES}
    report = assemble(image_raw, usn_raw, installed, versions, {n: r["cves"] for n, r in rows.items()},
                      previous["ubuntuTriage"])
    require(encode(report) == report_raw)
    return report["coverage"]


def main():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("--sources", type=Path, help="Two OVAL feeds, three signed index pairs and six CVE records")
    cli.add_argument("--emit", action="store_true", help="Print proposed evidence from the local sources")
    args = cli.parse_args()
    image = (HERE / "evidence.json").read_bytes()
    usn = NOTICES["RECORD"].read_bytes()
    if args.emit and not args.sources:
        cli.error("--emit requires --sources")
    if args.sources:
        data = encode(reproduce(args.sources, image, usn))
        if args.emit:
            sys.stdout.buffer.write(data)
            return
        require(data == RECORD.read_bytes())
    review(image, usn, RECORD.read_bytes())
    print("62 Ubuntu binaries checked. Six versionless CVE signals require review. No release authority.")


if __name__ == "__main__":
    main()
