#!/usr/bin/env python3
"""Check pinned R4 form and context packages. Only --fetch permits downloads."""
import argparse
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import tarfile
from tempfile import TemporaryDirectory

LOCK = Path(__file__).resolve().parents[2] / "profiles/helsenorge/packages.lock.json"
SOURCES = (
    ("@helsenorge/fhir-sdf", "0.1.38", "draft-sdf"),
    ("hl7.fhir.no.basis", "2.2.2", "national-context"),
    ("no.nhn.fhir.helsenorge.profiles", "2.5.40", "test-context"),
)
BASE = "http://hl7.org/fhir/StructureDefinition/"
SDF = "http://ehelse.no/fhir/StructureDefinition/"
Q, QR = "Questionnaire", "QuestionnaireResponse"
MAX_ARCHIVE = 1024 * 1024


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def unique(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), "Duplicate JSON key")
    return result


def source(pin):
    name, version = pin["name"], pin["version"]
    require((name, version, pin["role"]) in SOURCES, "Unexpected package source")
    filename = f"{name.split('/')[-1]}-{version}.tgz"
    url = (f"https://registry.npmjs.org/{name}/-/{filename}" if name.startswith("@")
           else f"https://packages.fhir.org/{name}/{version}")
    require((pin["archive"], pin["url"]) == (filename, url), "Unexpected package source")
    return filename, url


def load_lock():
    raw = LOCK.read_bytes()
    lock = json.loads(raw, object_pairs_hook=unique)
    require([pin["name"] for pin in lock["packages"]] == [name for name, _, _ in SOURCES],
            "Unexpected package inventory")
    for pin in lock["packages"]:
        source(pin)
    return lock, digest(raw)


def archive_bytes(cache, pin, fetch=False):
    filename, url = source(pin)
    path = cache / filename
    require(not cache.is_symlink() and not path.is_symlink(), "Unexpected cache symlink")
    if fetch and not path.exists():
        cache.mkdir(parents=True, mode=0o700, exist_ok=True)
        with TemporaryDirectory(dir=cache) as folder:
            tmp = Path(folder) / path.name
            subprocess.run(["curl", "-qfsS", "--proto", "=https", "--max-filesize", str(MAX_ARCHIVE),
                            "--max-time", "45", "--retry", "2", url, "-o", str(tmp)],
                           timeout=150, check=True)
            raw = archive_bytes(tmp.parent, pin)
            tmp.replace(path)
            return raw
    require(path.is_file(), f"Missing {path.name}. Prepare the cache with --fetch.")
    with path.open("rb") as stream:
        raw = stream.read(MAX_ARCHIVE + 1)
    require(len(raw) <= MAX_ARCHIVE and digest(raw) == pin["sha256"],
            "Archive size or digest mismatch for " + path.name)
    return raw


def members(raw):
    # Hash before decompression, bound the expanded tar, never expand paths on disk.
    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as stream:
        data = stream.read(2 * MAX_ARCHIVE + 1)
    require(len(data) <= 2 * MAX_ARCHIVE, "Expanded archive too large")
    seen = set()
    with tarfile.open(mode="r:", fileobj=io.BytesIO(data)) as archive:
        for member in archive:
            path = member.name
            require(member.isfile() and not member.issparse() and 0 <= member.size <= 262144
                    and len(seen) < 256 and path not in seen and path.startswith("package/")
                    and "\\" not in path and not {"", ".", ".."}.intersection(path.split("/")),
                    "Unsafe or duplicate archive member")
            seen.add(path)
            if path.endswith(".json") and not path.startswith("package/false/"):
                with archive.extractfile(member) as stream:
                    yield path, stream.read()


def inspect(raw, pin):
    expected = {art["member"]: art for art in pin["artifacts"]}
    require(len(expected) == len(pin["artifacts"]), "Duplicate artifact pin")
    selected, forms = {}, []
    count = 0
    manifest = False
    for path, data in members(raw):
        doc = json.loads(data, object_pairs_hook=unique)
        if path == "package/package.json":
            fields = ("name", "version", "license", "fhirVersions", "dependencies")
            require(digest(data) == pin["manifestSha256"] and
                    all(doc.get(key) == pin[key] for key in fields), "Package manifest mismatch")
            manifest = True
        if doc.get("resourceType") != "StructureDefinition":
            continue
        count += 1
        if doc["type"] in (Q, QR):
            forms.append(doc["type"])
        if path in expected:
            artifact = expected.pop(path)
            fields = ("url", "version", "status", "fhirVersion", "type", "baseDefinition")
            require(digest(data) == artifact["sha256"] and doc["fhirVersion"] == "4.0.1"
                    and all(doc.get(key) == artifact[key] for key in fields),
                    "StructureDefinition mismatch")
            selected[path] = data
    require(manifest and not expected and count == pin["structureDefinitions"],
            "Incomplete package inventory")
    require(sorted(forms) == ([Q, QR] if pin["role"] == "draft-sdf" else []),
            "Unexpected Questionnaire profile inventory")
    return selected


def sdf_definitions(selected, conflicts):
    docs = {name: json.loads(data) for name, data in selected.items()}
    definitions = {doc["url"]: doc for doc in docs.values()}
    require(len(definitions) == len(docs) == 12, "Unexpected SDF definition inventory")
    q, qr = definitions[SDF + "sdf-" + Q], definitions[SDF + "sdf-" + QR]
    control = definitions[BASE + "questionnaire-itemControl"]
    referenced = set()
    for profile, resource in ((q, Q), (qr, QR)):
        require(profile["type"] == resource and profile["baseDefinition"] == BASE + resource
                and profile["status"] == "draft" and "version" not in profile,
                "Unexpected SDF profile identity")
        for element in profile["differential"]["element"]:
            for datatype in element.get("type", []):
                referenced.update(url for url in datatype.get("profile", []) if url.startswith(SDF))
    local = {url for url, doc in definitions.items() if url.startswith(SDF) and doc["type"] == "Extension"}
    require(len(referenced) == 9 and referenced == local,
            "SDF extension references do not match the pinned definitions")
    q_items = {e["id"]: e for e in q["differential"]["element"]}
    qr_items = {e["id"]: e for e in qr["differential"]["element"]}
    require(q_items["Questionnaire.name"]["min"] == q_items["Questionnaire.title"]["min"] == 1
            and qr_items["QuestionnaireResponse.extension:discretion"]["max"] == "1",
            "Unexpected SDF cardinalities")
    values = [e["type"] for e in control["differential"]["element"] if e["path"] == "Extension.value[x]"]
    require(values == [[{"code": "CodeableConcept"}]] and
            [(c["prose"], c["sdf"]) for c in conflicts] == [
                (BASE + "sdf-" + QR, qr["url"]), ("valueCoding", "valueCodeableConcept")],
            "Unexpected SDF conflict evidence")
    # Never shadow the validator's HL7 extension definitions with npm copies.
    return {name: selected[name] for name, doc in docs.items() if doc["url"].startswith(SDF)}


def read_sdf(cache):
    """Verified original bytes for the two profiles and nine local extensions."""
    lock, _ = load_lock()
    pin = lock["packages"][0]
    return sdf_definitions(inspect(archive_bytes(cache, pin), pin), lock["conflicts"])


def verify(cache, fetch=False):
    lock, sha = load_lock()
    report = []
    for pin in lock["packages"]:
        selected = inspect(archive_bytes(cache, pin, fetch), pin)
        if pin["role"] == "draft-sdf":
            sdf_definitions(selected, lock["conflicts"])
        item = {key: pin[key] for key in ("name", "version", "sha256", "role", "structureDefinitions")}
        report.append({**item, "verifiedArtifacts": len(selected)})
    return {"lockSha256": sha, "packages": report, "unresolvedConflicts": lock["conflicts"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=os.environ.get("POC_CACHE", ".cache/hl7"))
    parser.add_argument("--fetch", action="store_true", help="Download missing pinned archives only")
    args = parser.parse_args()
    try:
        print(json.dumps(verify(args.cache, args.fetch), indent=2))
    except (OSError, EOFError, ValueError, KeyError, TypeError, tarfile.TarError,
            subprocess.SubprocessError) as error:
        raise SystemExit("Package verification failed (" + type(error).__name__ + ")") from None


if __name__ == "__main__":
    main()
