"""Verify the Norwegian and Helsenorge rights observations offline."""
import argparse
import csv
import json
from pathlib import Path
import sys
import tarfile

HERE = Path(__file__).resolve().parent
SUPPLY = HERE.parents[1] / "supply"
sys.path.insert(0, str(HERE.parents[3]))
from validation.helsenorge import packages
sys.path.pop(0)

# Includes dated human observations which cannot be reconstructed from a local archive.
REVIEW_SHA256 = "797b464e8412140fb79f45e85018f4f63e1d227a6f798ceb8fc7fcb312c8fa36"
SNOMED = "http://snomed.info/sct"
RIGHTS_FIELDS = {"license", "licence", "licenses", "copyright", "copyrightLabel"}


def archive_facts(raw):
    members = list(packages.members(raw))
    docs = [(path, data, json.loads(data, object_pairs_hook=packages.unique))
            for path, data in members]
    systems = [doc for _, _, doc in docs if doc.get("resourceType") == "CodeSystem"]
    values = [doc for _, _, doc in docs if doc.get("resourceType") == "ValueSet"]
    includes = [inc for doc in values for inc in doc.get("compose", {}).get("include", [])
                if inc.get("system") == SNOMED]
    return {
        "jsonMembers": len(docs),
        "membersWithRightsFields": sum(not RIGHTS_FIELDS.isdisjoint(doc) for _, _, doc in docs),
        "guides": [
            {"member": path, "sha256": packages.digest(data), "version": doc.get("version"),
             "status": doc.get("status"), "license": doc.get("license")}
            for path, data, doc in docs if doc.get("resourceType") == "ImplementationGuide"
        ],
        "completeCodeSystemsWithConcepts": sum(
            doc["content"] == "complete" and bool(doc.get("concept")) for doc in systems),
        "codeSystemsNotPresent": sum(doc["content"] == "not-present" for doc in systems),
        "topLevelConcepts": sum(len(doc.get("concept", [])) for doc in systems),
        "codeSystemsCitingSkatteetaten": sum(
            "Skatteetaten" in doc.get("publisher", "") for doc in systems),
        "valueSets": len(values),
        "conceptMaps": sum(doc.get("resourceType") == "ConceptMap" for _, _, doc in docs),
        "membersMentioningSnomedUri": sum(SNOMED.encode() in data for _, data in members),
        "snomedValueSetCodesWithDisplay": sum(
            bool(c.get("code") and c.get("display")) for inc in includes for c in inc.get("concept", [])),
        "snomedValueSetFilters": sum(len(inc.get("filter", [])) for inc in includes),
    }


def verify_record(record, pin, rows, components, cache=None):
    purl = f"pkg:generic/{pin['name']}@{pin['version']}"
    if (record["purl"] != purl or record["role"] != pin["role"]
            or record["archiveUrl"] != pin["url"] or record["archiveSha256"] != pin["sha256"]
            or record["manifestSha256"] != pin["manifestSha256"]):
        raise ValueError("Context package identity or provenance changed")
    if (pin["license"] is not None or record["manifestLicense"] is not None
            or record["finding"] != "missing" or record["disposition"] != "redistribution-blocked"):
        raise ValueError("Context terms require renewed review")
    matches = [r for r in rows if r["purl"] == purl]
    if matches != [{"purl": purl, "uses": "helsenorge-data", "declaration": "-", "finding": "missing"}]:
        raise ValueError("Licence report no longer matches the context review")
    items = [item for item in components if item["purl"] == purl]
    if (len(items) != 1 or items[0]["scope"] != "excluded" or items[0].get("licenses")
            or items[0]["hashes"] != [{"alg": "SHA-256", "content": pin["sha256"]}]):
        raise ValueError("SBOM no longer matches the excluded context archive")
    if cache is not None:
        raw = packages.archive_bytes(cache, pin)
        packages.inspect(raw, pin)
        if archive_facts(raw) != record["archiveFacts"]:
            raise ValueError("Archive rights evidence changed")


def check(cache=None):
    evidence = (HERE / "evidence.json").read_bytes()
    records = json.loads(evidence, object_pairs_hook=packages.unique)["packages"]
    if packages.digest(evidence) != REVIEW_SHA256:
        raise ValueError("Review the changed source observations and their scope")
    lock, _ = packages.load_lock()
    pins = [p for p in lock["packages"] if p["role"] in ("national-context", "test-context")]
    with (SUPPLY / "licences.tsv").open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream, delimiter="\t"))
    sbom = json.loads((SUPPLY / "bridge.cdx.json").read_bytes(), object_pairs_hook=packages.unique)
    for record, pin in zip(records, pins, strict=True):
        verify_record(record, pin, rows, sbom["components"], cache)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, help="also inspect the two prefilled, pinned archives")
    args = parser.parse_args()
    try:
        check(args.cache)
    except (OSError, EOFError, ValueError, KeyError, TypeError, tarfile.TarError) as error:
        raise SystemExit(f"Rights evidence check failed ({error})") from None
    print("Verified both context records" + (" and archives" if args.cache else "")
          + ". Both declarations remain missing. Redistribution stays blocked.")
