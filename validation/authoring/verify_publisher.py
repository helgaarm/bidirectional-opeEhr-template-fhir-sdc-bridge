"""Check SDC declarations offline against a single pinned publication and private omission controls."""
import argparse
from io import BytesIO
import os
from pathlib import Path
import stat
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from validate import FHIR, HL7, decode, read
from verify import compact, digest, launcher, record, require

DATE = "2026-12-19"
EVIDENCE = HERE / "publisher-evidence.json"
MEMBER = "package/example/Questionnaire-sdc-modular-contact.json"
MEMBER_SHA = "dcb6c66ead7ebb85a3757d1d6bf585bc06e791a4b62ea4a1d924b01b8e5ce1e6"
ALGORITHM = HL7["BASE"] + "artifact-versionAlgorithm"
URL_REQUIRED = "SDC_URL_REQUIRED"
RULE_REQUIRED = "SDC_VERSION_ALGORITHM_REQUIRED"
CHANGED = "SDC_CONTENT_CHANGED"
REQUIRED = {URL_REQUIRED: "/url", RULE_REQUIRED: "/extension"}


def publication(cache):
    """Hash the bounded snapshot before opening the archive. Read one regular member into memory."""
    lock = decode(read(HL7["SDC_LOCK"]))
    pin = FHIR["FORMATS"]["SDC"]["4.0.0"]
    require(lock["name"] == pin["name"] == "hl7.fhir.uv.sdc" and lock["version"] == pin["version"]
            and lock["sha256"] == pin["sha256"])
    limit = HL7["LIMIT"]
    path = cache / HL7["SDC_ARCHIVE"]
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as stream:
        require(stat.S_ISREG(os.fstat(stream.fileno()).st_mode))
        data = stream.read(2 * limit + 1)
    require(len(data) <= 2 * limit and digest(data) == pin["sha256"])
    with tarfile.open(fileobj=BytesIO(data), mode="r:gz") as archive:
        member, = [m for m in archive if m.name == MEMBER]
        require(member.isfile() and 0 < member.size <= limit)
        with archive.extractfile(member) as stream:
            raw = stream.read(limit + 1)
        require(len(raw) == member.size and digest(raw) == MEMBER_SHA)
    return raw, pin["sha256"]


def controls(raw):
    """Build omissions by deletion only. Leave all other root extensions in their original order."""
    form = decode(raw)
    require(form["resourceType"] == "Questionnaire" and form["version"] == "4.0.0" and form["url"])
    rule, = [ext for ext in form["extension"] if ext["url"] == ALGORITHM]
    other = [ext for ext in form["extension"] if ext != rule]
    require(other and form["extension"][0] == rule and len(form["item"]) > 1)
    no_url = {k: v for k, v in form.items() if k != "url"}
    return {
        "published": raw,
        "no-url": compact(no_url),
        "no-algorithm": compact({**form, "extension": other}),
        "neither": compact({**no_url, "extension": other}),
        "reordered-items": compact({**form, "item": form["item"][::-1]}),
        "lost-version": compact({k: v for k, v in form.items() if k != "version"}),
        "lost-other-extension": compact({**form, "extension": [e for e in form["extension"] if e != other[0]]}),
    }


def review(result, source_hash, target_hash, expected, additions):
    """Verify declarations, refusals and their locations without recording any input values."""
    require(set(result) == {"schemaVersion", "report"} and result["schemaVersion"] == "1.0.0")
    report = result["report"]
    require(report["status"] == ("blocked" if expected else "review")
            and report["operation"] == ("compare-sdc" if target_hash else "check-sdc")
            and report["policy"] == "sdc-publication-review/1.0.0" and report["date"] == DATE
            and report["sourceSha256"] == source_hash and report.get("targetNativeSha256") == target_hash
            and report["clinicalApproval"] is report["publicationAuthorized"] is False
            and report["publisherAuthority"] == "unverified" and report["profileConformance"] == "not-assessed"
            and report["externalValidation"] == "not-run-in-core")
    if additions is None:
        require("additions" not in report and "otherContentUnchanged" not in report)
    else:
        require(report["additions"] == additions and report["otherContentUnchanged"] is True)
    issues = [(code, REQUIRED.get(code, "")) for code in expected]
    if all(code in REQUIRED for code in expected):
        facts = report["declarations"]
        require(facts["versionPresent"] is facts["sdc2Applies"] is True
                and facts["urlPresent"] is (URL_REQUIRED not in expected)
                and facts["algorithmPresent"] is (RULE_REQUIRED not in expected)
                and facts["algorithmExtension"] == ALGORITHM)
        if RULE_REQUIRED not in expected:
            require(facts["algorithmPath"] == "/extension/0" and facts["algorithmType"] == "Coding")
        issues.append(("SDC_REVIEW_ONLY", ""))
    else:
        require("declarations" not in report)
    require([(i["code"], i["path"]) for i in report["issues"]] == issues)
    return {"status": report["status"], "refusals": list(expected)}


def replay(folder):
    raw, archive_hash = publication(Path(os.environ.get("POC_CACHE", ".cache/hl7")))
    files = controls(raw)
    hashes = {name: digest(data) for name, data in files.items()}
    require(len(set(hashes.values())) == len(files))
    for name, data in files.items():
        (folder / name).write_bytes(data)
    run = launcher()

    def test(source, candidate=None, expected=(), additions=None, bad_source=False, bad_candidate=False):
        args = ["check-sdc" if candidate is None else "compare-sdc", DATE, folder / source]
        if candidate is not None:
            args.extend([hashes[candidate if bad_source else source], folder / candidate,
                         hashes[source if bad_candidate else candidate]])
        result = decode(run("scoped", *args, status=3 if expected else 0))
        return review(result, hashes[source], hashes.get(candidate), expected, additions)

    checks = {"published": test("published"),
              "no-url": test("no-url", expected=(URL_REQUIRED,)),
              "no-algorithm": test("no-algorithm", expected=(RULE_REQUIRED,)),
              "neither": test("neither", expected=(URL_REQUIRED, RULE_REQUIRED))}
    comparisons = {"published": test("published", "published", additions=[]),
                   "no-url": test("no-url", "published", additions=["/url"]),
                   "no-algorithm": test("no-algorithm", "published", additions=["/extension/0"]),
                   "neither": test("neither", "published", additions=["/url", "/extension/0"])}
    refused = {
        "incomplete": test("neither", "no-url", (URL_REQUIRED,), additions=["/extension/0"]),
        "lost-url": test("published", "no-url", (CHANGED,)),
        "lost-algorithm": test("published", "no-algorithm", (CHANGED,)),
        "wrong-source-pin": test("neither", "published", ("SDC_SOURCE_LOCK",), bad_source=True),
        "wrong-candidate-pin": test("neither", "published", ("SDC_CANDIDATE_LOCK",), bad_candidate=True),
    }
    for candidate in ("reordered-items", "lost-version", "lost-other-extension"):
        refused[candidate] = test("neither", candidate, (CHANGED,))
    require({path.name: read(path) for path in folder.iterdir()} == files)
    return {"date": DATE, "clinicalApproval": False, "publicationAuthorized": False,
            "externalValidation": "not-run-in-core", "packageSha256": archive_hash, "sha256": hashes,
            "check": checks, "compareToPublished": comparisons, "negativeControls": refused}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--report", action="store_true")
    args = parser.parse_args()
    os.umask(0o077)
    try:
        with TemporaryDirectory() as work:
            record(EVIDENCE, replay(Path(work)), args.report)
        if args.check:
            print("Publisher controls reproduced. Publication and clinical use remain blocked.")
    except (OSError, TypeError, ValueError, LookupError, AttributeError, tarfile.TarError,
            subprocess.SubprocessError, SystemExit):
        sys.exit("Publisher verification failed. Check the local package, member, core and evidence pins.")
