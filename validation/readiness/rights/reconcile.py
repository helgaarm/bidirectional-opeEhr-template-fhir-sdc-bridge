"""Join the lock inventory to the historical byte checks, six reviews and image findings."""
from collections import Counter
import csv
import json
from pathlib import Path
import re
import runpy

FAMILIES = ("helsenorge", "image", "java", "models", "npm", "nuget", "validator", "wheels")
NOTICES = runpy.run_path(str(Path(__file__).with_name("image") / "notices.py"))
GAPS = runpy.run_path(str(Path(__file__).with_name("image") / "gaps.py"))


def require(ok):
    if not ok:
        raise ValueError("Inconsistent distribution evidence")


def match_archives(bom, reports):
    # The signed nupkg file digest and NuGet's pre-signature contentHash
    # identify different bytes. Bind both without interchanging them.
    signed = reports["nuget"]["packages"]
    families = {"npm": reports["npm"]["archives"], "maven": reports["java"]["archives"],
                "pypi": {w["purl"]: w for w in reports["wheels"]["wheels"]},
                "nuget": {n["purl"]: n for n in signed}}
    require(len(signed) == len(families["nuget"]) and len(reports["wheels"]["wheels"]) == len(families["pypi"]))
    expected = {}
    for component in bom["components"]:
        key = component["purl"]
        family = key.split("/", 1)[0].removeprefix("pkg:")
        if family not in families:
            require(family in ("generic", "github"))
            continue
        require(key not in expected and key in families[family])
        expected[key] = family
        review = families[family][key]
        if family == "nuget":
            props = {p["name"]: p["value"] for p in component["properties"]}
            require(props["bridge:nuget:contentHash:base64"] == review["contentHash"]
                    and re.fullmatch("[0-9a-f]{64}", review["signedArchiveSha256"]))
        else:
            bits = "512" if family == "npm" else "256"
            require(component["hashes"] == [{"alg": "SHA-" + bits, "content": review["sha" + bits]}])
    require({p: f for f in families for p in families[f]} == expected)
    return Counter(expected.values())


def reviews(rows, reports):
    pending = {r["purl"]: r["finding"] for r in rows if r["finding"] in {"file-reference", "missing", "conflict"}}
    actual = {}
    for item in reports["helsenorge"]["packages"] + [reports["validator"]]:
        require(item["finding"] == "missing" and item["disposition"] == "redistribution-blocked")
        actual[item["purl"]] = ("missing", "obtain-bundle-rights")
    for ref in reports["npm"]["licenceFiles"]:
        actual[ref] = ("file-reference", "preserve-notice-and-verify-content-rights")
    for pkg in reports["nuget"]["packages"]:
        if pkg["finding"] == "conflict":
            actual[pkg["purl"]] = ("conflict", "exclude-until-terms-reconciled")
    require(len(pending) == 6 and pending == {p: finding for p, (finding, _) in actual.items()})
    return [{"purl": ref, "finding": finding, "requiredAction": action}
            for ref, (finding, action) in sorted(actual.items())]


def workbench(report, bom, readers):
    require(report["compositions"][0]["aggregate"] == "incomplete")
    scopes = {"required", "optional"} if readers else {"required"}
    wanted = {c["purl"]: c["hashes"] for c in bom["components"] if c["scope"] in scopes}
    rows = report["components"]
    require(len(rows) == len({r["bom-ref"] for r in rows}) and all(r["scope"] == "required" for r in rows))
    require({c["purl"]: c["hashes"] for c in rows if "purl" in c} == wanted)
    files = Counter(c["bom-ref"].split(":", 1)[0] for c in rows if c["type"] == "file")
    require(files == ({"example": 46, "reader-xsd": 6} if readers else {"example": 46}))
    require(len(rows) == len(wanted) + sum(files.values()))
    return {"packages": len(wanted), "examples": files["example"], "externalSchemas": files["reader-xsd"],
            "coverage": "incomplete"}


def ubuntu_review(raw, review):
    """Recompute the pinned binary comparisons even when the recorded candidate list is empty."""
    require(review == NOTICES["review"](raw) and review["scope"] == "binary-version-candidates-only")
    return {
        "ubuntuPackages": review["installed"], "usnScope": review["scope"],
        "usnFeedTimestamp": review["feedTimestamp"], "usnComparisons": review["comparisons"],
        "usnThresholdCoverage": review["coverage"], "usnWithoutThreshold": len(review["withoutThreshold"]),
        "usnPackageCandidates": len({c["package"] for c in review["candidates"]}),
        "usnCandidateComparisons": len(review["candidates"]),
        "noticeSeverity": Counter(review["noticeSeverity"].values()),
    }


def reconcile(evidence):
    """Read through the assessment's digest recorder. No network or cache access."""
    base = "validation/readiness/"
    path = base + "rights/"
    reports = {key: evidence(path + key + "/evidence.json") for key in FAMILIES if key != "image"}
    for key in FAMILIES:
        evidence(path + key + "/check.py", raw=True)
    for extra in ("image/layers.py", "image/notices.py", "image/thresholds.json", "image/gaps.py",
                  "image/build_probe.py", "image/build_replay.py", "image/build-reference.json",
                  "validator/members.tsv", "reconcile.py"):
        evidence(path + extra, raw=True)
    bom = evidence(base + "supply/bridge.cdx.json")
    for source in ("supply/inventory.py", "supply/probe_readers.py"):
        evidence(base + source, raw=True)
    modes = {mode: workbench(evidence(base + f"supply/workbench-{mode}.cdx.json"), bom, mode == "formats")
             for mode in ("base", "formats")}
    rows = list(csv.DictReader(evidence(base + "supply/licences.tsv", raw=True).splitlines(), delimiter="\t"))
    require(len(rows) == len(bom["components"]) and {c["purl"] for c in bom["components"]} == {r["purl"] for r in rows})
    require(reports["npm"]["redistributionApproved"] is False)
    require(all(reports[group]["redistribution"] == "blocked" for group in ("java", "nuget", "models")))
    raw = evidence(path + "image/evidence.json", raw=True).encode()
    image = json.loads(raw)
    usn = evidence(path + "image/usn.json", raw=True).encode()
    review = ubuntu_review(raw, json.loads(usn))
    gaps = GAPS["review"](raw, usn, evidence(path + "image/gaps.json", raw=True).encode())
    require(gaps["packages"] == review["usnWithoutThreshold"])
    output = evidence(path + "image/image.cdx.json")
    require(output["metadata"]["component"]["version"] == "sha256:" + image["imageId"]
            and output["compositions"][0]["aggregate"] == "incomplete")
    packages = {p["package"]: p["version"] for p in image["installed"]}
    binaries = [c for c in output["components"] if c["bom-ref"].startswith("pkg:deb/ubuntu/")]
    require(len(packages) == len(image["installed"]) == len(binaries) == review["ubuntuPackages"]
            and packages == {c["name"]: c["version"] for c in binaries})
    return {
        "status": "redistribution-blocked",
        "registryArchiveChecks": match_archives(bom, reports),
        "priorityFindings": reviews(rows, reports),
        "externalModelAndSchemaFiles": len(reports["models"]["assets"]),
        "workbenchInputs": modes,
        "syntheticImage": {
            "id": image["imageId"], "componentCount": len(output["components"]),
            "coverage": "incomplete", "unresolvedUbuntuCoverage": gaps, **review,
        },
    }
