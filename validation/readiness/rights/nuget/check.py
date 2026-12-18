#!/usr/bin/env python3
"""Reconcile the comparison NuGet review offline. Optionally inspect private archives."""

import argparse
from base64 import b64encode
import csv
from hashlib import sha1, sha256, sha512
from io import BytesIO
import json
from pathlib import Path
import struct
import xml.etree.ElementTree as ET
from zipfile import BadZipFile, ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
# Pin the manual review, including observations that need external sources to refresh.
REVIEW_SHA256 = "adb4b8541bb8e259e47cea501b8a462316401fd4ef6e882b4ce839f5b1db81cf"
BMM = "DotnetOpenEhr.Bmm.Rm"
TERM = "DotnetOpenEhr.Terminology"
NOTICE = "THIRD_PARTY_NOTICES.md"
SIGNATURE = ".signature.p7s"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_review(path):
    raw = path.read_bytes()
    require(sha256(raw).hexdigest() == REVIEW_SHA256, "NuGet review changed")
    return json.loads(raw)


def package_path(name, version):
    return f"{name}/{version}/{name}.{version}.nupkg".lower()


def reconcile(review, locked, result, rows):
    require(len(locked) == len(review["packages"]) == 9 and review["redistribution"] == "blocked",
            "Review the comparison package set and disposition")
    require(result["sourceRevision"] == review["sourceRevision"], "Changed SDK source")
    declarations = []
    findings = []
    for (name, dep), item in zip(sorted(locked.items()), review["packages"], strict=True):
        version = dep["resolved"]
        purl = f"pkg:nuget/{name}@{version}"
        url = "https://api.nuget.org/v3-flatcontainer/" + package_path(name, version)
        finding = {BMM: "embedded", TERM: "conflict"}.get(name, "notices")
        require(item["purl"] == purl and item["url"] == url and version == result["version"]
                and item["contentHash"] == dep["contentHash"] and item["finding"] == finding,
                f"Changed NuGet evidence for {name}")
        declarations.append({"name": name, "version": version, "license": item["declaration"]})
        findings.append([purl, review["use"], item["declaration"], finding])
    require(sorted(result["dependencies"], key=lambda d: d["name"]) == declarations,
            "Comparison declarations changed")
    require(sorted(row for row in rows if row[0].startswith("pkg:nuget/")) == sorted(findings),
            "NuGet inventory differs from review")


def content_hash(raw, archive):
    """Reconstruct the pre-signature ZIP for this exact NuGet layout."""
    entries = archive.infolist()
    sig = entries[-1]
    require(sig.filename == SIGNATURE and not sig.extra and not sig.comment
            and len(entries) == len(set(archive.namelist())), "Unsupported NuGet signature layout")
    # Classic, single-disk end record, no comment. The signature is the final
    # local file and the final central directory entry (46 bytes plus name).
    end = struct.Struct("<4s4H2IH")
    magic, disk, start, count, total, size, offset, comment = end.unpack(raw[-end.size:])
    require(magic == b"PK\x05\x06" and disk == start == comment == 0
            and count == total == len(entries) and offset + size == len(raw) - end.size,
            "Unexpected NuGet ZIP end record")
    central = raw[offset:offset + size - 46 - len(SIGNATURE)]
    unsigned_end = end.pack(magic, 0, 0, count - 1, total - 1, len(central), sig.header_offset, 0)
    unsigned = raw[:sig.header_offset] + central + unsigned_end
    return b64encode(sha512(unsigned).digest()).decode("ascii")


def git_blob(data):
    # GitHub reports these source object IDs in Git's SHA-1 object format.
    return sha1(f"blob {len(data)}\0".encode() + data, usedforsecurity=False).hexdigest()


def check_resources(dll, prefix, files):
    """Match resource names and length-prefixed payloads without loading .NET code."""
    for filename, pin in files.items():
        require((prefix + filename).encode() in dll, f"Missing resource name {filename}")
        size = pin["size"]
        length = struct.pack("<I", size)
        pos = dll.find(length)
        while pos >= 0:
            if git_blob(dll[pos + 4:pos + 4 + size]) == pin["gitBlob"]:
                break
            pos = dll.find(length, pos + 1)
        require(pos >= 0, f"Resource bytes differ from source for {filename}")


def check_manifest(raw, name, dep, declaration, review):
    metadata = ET.fromstring(raw).find("{*}metadata")
    require(metadata is not None and name == metadata.findtext("{*}id")
            and dep["resolved"] == metadata.findtext("{*}version"), f"Wrong identity for {name}")
    licenses = metadata.findall("{*}license")
    require(len(licenses) == 1 and licenses[0].get("type") == "expression"
            and licenses[0].text == declaration, f"Unexpected licence declaration for {name}")
    repo = metadata.find("{*}repository")
    require(repo is not None and repo.get("url") == review["repository"]
            and repo.get("commit") == review["sourceRevision"], f"Wrong source for {name}")
    deps = [(e.get("id"), e.get("version")) for e in metadata.findall(".//{*}dependency")]
    require(sorted(deps) == sorted(dep.get("dependencies", {}).items()), f"Changed edges for {name}")


def check_archive(raw, name, dep, item, review):
    require(sha256(raw).hexdigest() == item["signedArchiveSha256"], f"Wrong signed archive for {name}")
    with ZipFile(BytesIO(raw)) as archive:
        require(content_hash(raw, archive) == dep["contentHash"], f"Wrong lock contentHash for {name}")
        require(archive.testzip() is None, f"Invalid ZIP member for {name}")
        check_manifest(archive.read(name + ".nuspec"), name, dep, item["declaration"], review)
        require(sha256(archive.read("LICENSE")).hexdigest() == review["licenseFile"]["sha256"],
                f"Changed LICENSE for {name}")
        require((NOTICE in archive.namelist()) == (name == BMM), f"Changed notices for {name}")
        if name == BMM:
            require(git_blob(archive.read(NOTICE)) == review["schemaResources"]["sourceNoticeGitBlob"],
                    "Changed BMM notice")
        if name in (BMM, TERM):
            role, suffix = ("schemaResources", ".Resources.") if name == BMM else (
                "terminologyResources", ".Groups.")
            dll = archive.read(f"lib/net10.0/{name}.dll")
            check_resources(dll, name + suffix, review[role]["files"])


def check(packages=None):
    review = read_review(HERE / "evidence.json")
    lock = (ROOT / "comparison/dotnet/packages.lock.json").read_bytes()
    require(sha256(lock).hexdigest() == review["lockSha256"], "Comparison lock changed")
    locked = json.loads(lock)["dependencies"]["net10.0"]
    result = json.loads((ROOT / "comparison/results/dotnet.json").read_bytes())
    with (HERE.parents[1] / "supply/licences.tsv").open(encoding="utf-8") as source:
        reconcile(review, locked, result, csv.reader(source, delimiter="\t"))
    if packages is not None:
        base = packages.resolve(strict=True)
        for (name, dep), item in zip(sorted(locked.items()), review["packages"], strict=True):
            path = base / package_path(name, dep["resolved"])
            require(path.resolve(strict=True) == path and path.is_file() and path.stat().st_size <= 1 << 20,
                    f"Unsafe archive path or size for {name}")
            check_archive(path.read_bytes(), name, dep, item, review)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packages", type=Path, help="Offline NuGet global packages directory")
    args = parser.parse_args()
    try:
        check(args.packages)
    except (OSError, ValueError, KeyError, ET.ParseError, BadZipFile) as error:
        parser.exit(1, f"NuGet review failed. {error}\n")
    scope = "9 archives and 24 embedded files" if args.packages else "9 records, archives unchecked"
    print(f"NuGet comparison evidence matches ({scope}). Redistribution remains blocked.")
