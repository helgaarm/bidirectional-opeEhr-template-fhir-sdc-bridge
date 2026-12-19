"""Reconcile reviewed external model rights evidence. No network, extraction or input execution."""
import argparse
import ast
import csv
from hashlib import sha256
import io
import json
from pathlib import Path
import re
import tarfile
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
SNAPSHOT = HERE / "evidence.json"
REVIEW_SHA256 = "e7618f834f3395d6f03dff5a6dc7ab05360b8dce72677bdcaf271d1fbfbddcd0"
DATE = "2026-12-18"
RAW = "https://raw.githubusercontent.com/"
SDK = RAW + "ehrbase/openEHR_SDK/53675f9390e9de8e2e3ea06bddf72dac54c28c91/"
CKM = RAW + "openEHR/CKM-mirror/"
EARLY = CKM + "00d8c6f7c3cb5d6e6cd23f0c2db87df4a9a190a5/"
LATE = CKM + "c93bac96e1176c2d63f7645e54d0ee0313d790bb/"
ITS = RAW + "openEHR/specifications-ITS-XML/"
V1 = ITS + "f7a937778bf9ea43b01b0f9d8a616e47f35017c1/"
V2 = ITS + "de8b37ba6c9a5e126623a063cafba3b58ebf1107/"
CISTEC = RAW + "cistec-com/openEHR2FHIRquestionnaire/f801fa149005f1ac05c5ffe3ea809745510fc277/"
ITC = RAW + "ITCAdvies/sdc-oeb-examples/0748886a0337727901c52662aa597aceaa0065b9/"
XSD = "https://specifications.openehr.org/releases/ITS-XML/Release-1.0.2/components/ALL/"
WEB = "inputs/multi_occurrence.json"
OPT = "inputs/ehrbase_multi_occurrence.de.opt"
OET = "CompositionTemplate-1.0.1.xsd"
RANGE = "openEHR-EHR-CLUSTER.range_of_motion.v1.adl"
SCHEMA_REVIEW = "Apache-2.0 repository and unversioned CC BY-SA policy"
MODEL_REVIEW = "Apache-2.0 software and unresolved clinical content"
SHA_APACHE = "b40930bbcf80744c86c46a12bc9da056641d722716c378f5659b9e555ef833e1"

# Manually reviewed source snapshots. Never select a licence from these declarations.
NOTICES = {
    "cc3.html": ("https://creativecommons.org/licenses/by-sa/3.0/legalcode.en", "f81173518830fa4b9efb09d3115ff39c9fbc9b432af01869c44637c83f874d90"),
    "cc.html": ("https://creativecommons.org/licenses/by-sa/4.0/legalcode.en", "9e99bdab4fd31bb2247c586f8201da927548fe664cc92edfbce41d40e92997e5"),
    "gov.html": ("https://openehr.org/governance/", "75153e13a53fc276e153c0ef2d3a2d55e5b2b206fa802a3cb0a0339297c0c216"),
    "its1.license": (V1 + "LICENSE", SHA_APACHE),
    "its2.license": (V2 + "LICENSE", SHA_APACHE),
    "oet.adoc": (V2 + "components/OET/Release-1.0.1/README.adoc", "be05657c2bb7a673bcc44a7b799fd86756e85a9e8c4d5e2098f7a64c344aa026"),
    "sdk.license": (SDK + "LICENSE.md", "980f892f3df8067587ce58df5375963e8eed6d41b20fc70cdd698aa0228fbc9b"),
    "ckm-old.license": (EARLY + "LICENSE", "57af6f95937b451248252ebb22a129d3b65136b0c34340815b60f41b87afb6c6"),
    "ckm-old.md": (EARLY + "README.md", "4e360cfe9c3f3892ccbf89b3521ff5511ec49b1002c919a75df7df593b2d6e1b"),
    "ckm.license": (LATE + "LICENSE", "323c591067d0e840eeac90828eb1862af612b8be24781a2c48109ac4938ee337"),
    "ckm.md": (LATE + "README.md", "2c1cfe93026559dd0ae8c8784b82513b3b5fde152e1fe2c83fff693d70b795a5"),
    "cistec.license": (CISTEC + "LICENSE", "658ec9fe77e48745e41d85bad841a73ac8939097e0b4158a4dfc95869a31bd4b"),
    "itc.md": (ITC + "README.md", "d64d0f31801c78efa6dc69c1d3c9f433b6ebe1b2a0dd70a710d0426281a7e6d7"),
}
# Archive members and independently retrieved CKM comparison files.
MEMBERS = {
    RANGE: ("range-previous.adl", "archetypes/cluster/", "4.0",
            "e26d2601ec8ce55bdaf98a398a9e438c1d9b5fc2b7b5c7762ba72158f3776608"),
    "Demo with hide-on-form.oet": ("demo-old.oet", "templates/composition/", "absent",
            "6702dde7299cc890925b92fc6b4524c5a4733e52baa2ef1ab45bba968f492098"),
    "Imaging.oet": ("imaging.oet", "templates/entry/observation/", "blank",
            "7b296ace936125a1f8072b7baed40fed9f855fffce67701e5d320a92e888f5f3"),
    "Imaging examination result.oet": ("result.oet", "templates/entry/observation/", "4.0",
            "6bed13be034a7ff8632eaaa0db94d88dd6f4c43c5d1548583621d9dd007554c0"),
    "Symptom_sign screening.oet": ("symptom.oet", "templates/entry/observation/", "4.0",
            "66b418723165518b914582fa7ec41ddf95b26fcfed0e4868b85823f3b69048be"),
}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(data):
    return sha256(data).hexdigest()


def unique(entries):
    result = dict(entries)
    require(len(result) == len(entries), "duplicate key")
    return result


def read(name):
    return json.loads((ROOT / name).read_bytes(), object_pairs_hook=unique)


def record(url, checksum, use, rights, cache="review"):
    require(re.fullmatch("[a-f0-9]{64}", checksum), "invalid SHA-256")
    return dict(url=url, sha256=checksum, use=use, rightsReview=rights, cache=cache)


def schemas(pins):
    result = {}
    rm = read("validation/instances/rmxml/schemas.lock.json")
    require(set(rm) == {"Composition.xsd", "Content.xsd", "Structure.xsd"}, "RM schema set")
    require(set(pins) == {WEB, OPT, "v1/Template.xsd", "v1/Archetype.xsd", "v1/BaseTypes.xsd",
                          "v1/OpenehrProfile.xsd", "v1/Resource.xsd"}, "comparison input set")
    require(XSD in (ROOT / "validation/instances/rmxml/adapter.py").read_text(), "RM release")
    for filename, checksum in rm.items():
        result["v1/" + filename] = record(XSD + filename, checksum, "Composition XML validation", SCHEMA_REVIEW, "comparison")
    for name, pin in pins.items():
        if name.startswith("v1/"):
            require(pin["url"] == XSD + name[3:], "OPT schema release")
            use = "OPT reader and validation"
            if name == "v1/BaseTypes.xsd":
                use = "OPT reader, OPT validation and Composition XML validation"
            result[name] = record(pin["url"], pin["sha256"], use, SCHEMA_REVIEW, "comparison")

    # Read literal constants without importing the optional reader or lxml.
    tree = ast.parse((ROOT / "formats/oet/reader.py").read_bytes())
    schema, = [n.value for n in tree.body if isinstance(n, ast.Assign) and
               any(isinstance(t, ast.Name) and t.id == "SCHEMA" for t in n.targets)]
    constants = {k.value: v.value for k, v in zip(schema.keys, schema.values) if isinstance(v, ast.Constant)}
    with (ROOT / "docs/research/evidence/openehr-sources.tsv").open(encoding="utf-8") as stream:
        entries = [(row["id"], row) for row in csv.DictReader(stream, delimiter="\t") if row["url"].endswith(".xsd")]
    require(set(unique(entries)) == {"oet", "opt1", "profile", "xarch"}, "XSD research inventory")
    for key, row in entries:
        url = row["url"]
        checksum = row["content_fingerprint"].removeprefix("sha256:")
        require(row["retrieved_utc"] == DATE and row["edition_or_commit"] == "ITS-XML-2.0.0", "XSD evidence")
        if key == "oet":
            require((url, checksum) == (constants["canonical"], constants["sha256"]), "OET reader pin")
            result[OET] = record(url, checksum, "OET reader and validation", SCHEMA_REVIEW, "comparison")
        else:
            result[Path(url).name] = record(url, checksum, "v2 namespace research only", SCHEMA_REVIEW)
    require(len(result) == 12, "schema count")
    return result


def inventory():
    lock = read("comparison/fixtures/sources.lock.json")
    require(lock["retrieved"] == DATE, "source date")
    pins = lock["pins"]
    assets = schemas(pins)
    for name, subdir, use in [(OPT, "operationaltemplate", "public OPT comparison and import"),
                              (WEB, "webtemplate", "comparison, PoC, conversion and semantic tests")]:
        url = SDK + "test-data/src/main/resources/" + subdir + "/" + Path(name).name
        require(pins[name]["url"] == url, "SDK source")
        assets[name] = record(url, pins[name]["sha256"], use, MODEL_REVIEW, "comparison")

    archive = read("comparison/typescript/source.json")
    require(archive["tag"] == "v0.24" and archive["archive"] == "ehrtslib-v0.24.tar.gz"
            and archive["directory"] == "ehrtslib-0.24", "unexpected archive")
    for name, (local, origin, terms, checksum) in MEMBERS.items():
        member = "test_data/" + ("adl14/" if name == RANGE else "oet14/") + name
        use = "optional Norwegian ADL probe" if name == RANGE else "historical OET compatibility check"
        declared = "CC BY-SA 4.0" if terms == "4.0" else terms
        url = RAW + "ErikSundvall/ehrtslib/" + archive["sourceRevision"] + "/" + quote(member)
        item = record(url, checksum, use,
                      f"file licence {declared}, early mirror CC BY-SA 3.0, later mirror CC BY-SA 4.0",
                      "archive")
        item.update(member=archive["directory"] + "/" + member, originSha256=checksum,
                    originUrl=EARLY + "local/" + origin + quote(name))
        if local == "demo-old.oet":
            item["originSha256"] = "187226f090863e0ac2e3934bf69f4a063991d6cd53e6bbc7fcf71163291613a8"
        if name == RANGE:
            probe = (ROOT / "validation/helsenorge/terminology.mjs").read_text()
            require(member in probe and checksum in probe and '"1.0.2"' in probe, "ADL probe")
        assets[local] = item

    medication = read("mappings/openehr/medication-review.json")
    source = medication["evidence"]
    url = LATE + "local/archetypes/entry/observation/openEHR-EHR-OBSERVATION.medication_screening.v1.adl"
    require(source["url"] == url.replace(RAW + "openEHR/CKM-mirror/", "https://github.com/openEHR/CKM-mirror/blob/")
            and source["licence"]["url"] == "https://creativecommons.org/licenses/by-sa/4.0/"
            and medication["executable"] is False and medication["target"]["revision"] == "1.0.3", "CKM proposal")
    assets["medication.adl"] = record(url, source["sha256"], "reference only",
                                      "CC BY-SA 4.0 with separate SNOMED CT content")
    assets["sample_webtemplate.json"] = record(CISTEC + "samples/sample_webtemplate.json",
        "c7ab2e17abee57a6d89711a036945bda4af478b3bf29c947a03b198c681040c8",
        "historical Cistec comparison", "MIT repository, sample and translations unresolved")
    for key, path, checksum in [
        ("itc-form.json", "01-publish/Questionnaire-vl-900.json", "c339ba44c7ed65dcd8d03639e0ea2f9dbcd5af4ea8c45304187056d96c6ede2f"),
        ("itc-map.json", "mapping/binding-table.json", "4236c498732a32155b5b8f9bc74f4541998aa8f6b4c13e90b240e44dd5a22a3e"),
    ]:
        assets[key] = record(ITC + path, checksum, "reference only", "no licence found")
    require(len({a["sha256"] for a in assets.values()}) == len(assets) == 23, "asset coverage")
    return dict(reviewedUtc=DATE, redistribution="blocked", archive=archive,
                notices={k: dict(url=u, sha256=s) for k, (u, s) in NOTICES.items()},
                assets=assets, committedEvidenceSha256=references(assets))


def references(assets):
    web = assets[WEB]
    poc = (ROOT / "scripts/poc-real.sh").read_text()
    require(web["url"] in poc and web["sha256"] in poc, "PoC source")
    uses = ["comparison/fixtures/manifest.json", "comparison/fixtures/validation.json",
            "comparison/results/dotnet.json", "comparison/results/java.json", "comparison/results/typescript.json"]
    for name in uses:
        case, = [row for row in read(name)["cases"] if row["id"] == "01-temperature"]
        require(case.get("inputSha256", case.get("sha256")) == assets[OPT]["sha256"], "comparison digest")
    for name in ["mappings/openehr/reuse-temperature.json", "examples/semantic/temperature-catalog.json",
                 "docs/research/evidence/milestone2-fhir-validation.json", "docs/research/evidence/poc-validator.json"]:
        require(web["sha256"] in (ROOT / name).read_text(), "temperature source digest")
        uses.append(name)
    uses.extend(["examples/poc/temperature-answers.json", "mappings/openehr/reuse-temperature-questionnaire.json",
                 "mappings/openehr/medication-review.json"])
    return {name: digest((ROOT / name).read_bytes()) for name in uses}


def verified(cache, name, checksum, limit=1_000_000):
    path = cache / name
    require(path == path.resolve() and path.is_file() and path.stat().st_size <= limit, "cache file")
    data = path.read_bytes()
    require(digest(data) == checksum, "cache digest mismatch")
    return data


def check_members(data, assets):
    expected = {a["member"]: a["sha256"] for a in assets.values() if "member" in a}
    # Only open a verified archive. Read selected members in memory and refuse duplicate paths.
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as archive:
        found = set()
        for info in archive:
            if info.name in expected:
                require(info.name not in found and info.isfile() and info.size <= 100_000, "archive member")
                require(digest(archive.extractfile(info).read()) == expected[info.name], "member digest")
                found.add(info.name)
        require(found == expected.keys(), "missing member")


def verify(snapshot, comparison=None, poc=None, review=None):
    assets = snapshot["assets"]
    if comparison:
        archive = snapshot["archive"]
        data = verified(comparison, archive["archive"], archive["sha256"], 5_000_000)
        check_members(data, assets)
        for name, item in assets.items():
            if item["cache"] == "comparison":
                verified(comparison, name, item["sha256"])
        verified(comparison, "cases/01-temperature.opt", assets[OPT]["sha256"])
    if poc:
        verified(poc, "multi_occurrence.json", assets[WEB]["sha256"])
        preview, = [v for v in read("docs/research/evidence/poc-validator.json")["cases"] if v["name"] == "preview"]
        for key in ("questionnaire", "response"):
            verified(poc, f"preview-{key}.json", preview["outputSha256"][key])
    if review:
        for name, item in (snapshot["notices"] | assets).items():
            if item.get("cache") != "comparison":
                data = verified(review, name, item.get("originSha256", item["sha256"]))
                if name == "demo-old.oet":
                    require(digest(data.replace(b"\r\n", b"\n")) == item["sha256"], "OET line endings")


def render(snapshot):
    return (json.dumps(snapshot, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode()


def check():
    reviewed = SNAPSHOT.read_bytes()
    require(digest(reviewed) == REVIEW_SHA256, "changed model review")
    result = inventory()
    require(render(result) == reviewed, "stale model evidence")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--emit", action="store_true", help="print a candidate inventory for review")
    for name in ("comparison", "poc", "review"):
        parser.add_argument("--" + name + "-cache", type=Path)
    args = parser.parse_args()
    try:
        if args.emit:
            require(not any((args.comparison_cache, args.poc_cache, args.review_cache)), "separate generation from checks")
            print(render(inventory()).decode(), end="")
            return
        result = check()
        caches = []
        for path in (args.comparison_cache, args.poc_cache, args.review_cache):
            if path is not None:
                require(path.is_dir() and not path.is_symlink() and not path.resolve().is_relative_to(ROOT),
                        "use a private external cache")
            caches.append(path.resolve() if path else None)
        verify(result, *caches)
        checks = ", ".join(key for key, path in zip(("comparison", "PoC", "review"), caches) if path)
        result_note = f"Verified {checks} caches." if checks else "No caches checked."
        print(f"23 external assets reconciled. {result_note} Redistribution blocked.")
    except (KeyError, TypeError, SyntaxError, AttributeError, OSError, RuntimeError, ValueError, tarfile.TarError):
        raise SystemExit("Model inventory or cache verification failed. Redistribution blocked.") from None


if __name__ == "__main__":
    main()
