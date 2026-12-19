"""Check the recorded npm review offline. Optionally replay against private npm caches."""
import argparse
from collections import Counter
import csv
from hashlib import sha256, sha512
import json
from pathlib import Path
import sys
import tarfile
import tempfile
from urllib import request

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "supply"))
try:
    import inventory
    import verify
finally:
    sys.path.pop(0)

# Pin the whole review, including observations, permission boundaries and the only
# public coordinates eligible for optional acquisition. Never derive a fetch list
# from a changed lock or accept an arbitrary URL.
REVIEWED_SHA256 = "57ee5cb19fc2ccf35984300f71371b1ab8e391a1f585786f7f9338d5e108f32c"
EVIDENCE = HERE / "evidence.json"
REGISTRY = "https://registry.npmjs.org/"
require = inventory.require


def check():
    verify.file(EVIDENCE, REVIEWED_SHA256)
    record = inventory.read(EVIDENCE)
    require(record["productionApproved"] is False and record["redistributionApproved"] is False
            and record["registry"] == REGISTRY, "Unexpected review scope")
    expected = {f"{folder}/{name}" for folder in inventory.NPM for name in ("package.json", "package-lock.json")}
    require(expected == record["inputsSha256"].keys(), "Unexpected npm inputs")
    for relative, digest in record["inputsSha256"].items():
        verify.file(inventory.ROOT / relative, digest)

    with (inventory.ROOT / "docs/research/evidence/converters-sources.tsv").open() as stream:
        sources = list(csv.DictReader(stream, delimiter="\t"))
    for key in ("LOINC", "UCUM"):
        terms = record["externalTerms"][key]
        rows = [r for r in sources if r["source_url"] == terms["url"]]
        require(len(rows) == 1 and rows[0]["http_status"] == "200"
                and rows[0]["retrieved_utc"] == terms["retrieved"]
                and rows[0]["sha256_raw_response"] == terms["sha256"], "Review changed terminology terms")

    packages, uses, references = {}, {}, {}
    entries = 0
    for folder, role in inventory.NPM.items():
        for pkg, use in inventory.npm(folder, role, False):
            entries += 1
            require(packages.setdefault(pkg.purl, pkg) == pkg, "Conflicting npm records")
            uses.setdefault(pkg.purl, set()).add(use)
            if pkg.finding() == "file-reference":
                references[pkg.purl] = verify.REFERENCES[pkg.name, pkg.version]

    reconcile(packages, uses)
    archives = record["archives"]
    require(packages.keys() == archives.keys(), "Incomplete archive evidence")
    for ref, pkg in packages.items():
        row = archives[ref]
        require(row["sha512"] == pkg.digest and row["declaration"] == pkg.licence
                and row["uses"] == sorted(uses[ref]) and 0 < row["bytes"] <= 12_000_000,
                "Archive record drift")
    require(references.keys() == record["licenceFiles"].keys(), "Review all licence references")
    for ref, digest in references.items():
        require(record["licenceFiles"][ref]["member"] == "package/LICENSE.md"
                and record["membersSha256"][ref]["package/LICENSE.md"] == digest, "Licence digest drift")
    fetched = record["fetchedPlatform"]
    require(fetched == sorted(set(fetched)) and set(fetched) <= packages.keys(), "Invalid platform list")
    require(record["coverage"] == {
        "lockEntries": entries, "distinctArchives": len(packages),
        "archiveBytes": sum(row["bytes"] for row in archives.values()),
        "previouslyCached": len(packages) - len(fetched), "additionalPlatformArchives": len(fetched),
        "verifiedSha512AndManifest": len(packages), "lockOnly": 0
    }, "Inconsistent coverage")
    return record, packages


def reconcile(packages, uses):
    supply = HERE.parents[1] / "supply"
    bom = inventory.read(supply / "bridge.cdx.json")
    components = [item for item in bom["components"] if item["purl"].startswith("pkg:npm/")]
    expected = [packages[key].component(uses[key]) for key in sorted(packages)]
    require(components == expected, "npm SBOM scope, digest or terms changed")
    with (supply / "licences.tsv").open(encoding="utf-8") as stream:
        rows = [row for row in csv.reader(stream, delimiter="\t") if row[0].startswith("pkg:npm/")]
    require(rows == [[key, ",".join(sorted(uses[key])), pkg.licence, pkg.finding()]
                     for key, pkg in sorted(packages.items())], "npm licence queue changed")


class NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise ValueError("Refusing npm redirect")


def fetch(pkg, record, scratch):
    require(pkg.purl in record["fetchedPlatform"], "Unreviewed platform package")
    row = record["archives"][pkg.purl]
    require(pkg.digest == row["sha512"], "Unreviewed archive digest")
    url = f"{REGISTRY}{pkg.name}/-/{pkg.name.split('/')[-1]}-{pkg.version}.tgz"
    with request.build_opener(NoRedirect).open(url, timeout=30) as response:
        require(response.status == 200 and response.geturl() == url, "Unexpected npm response")
        data = response.read(row["bytes"] + 1)
    require(len(data) == row["bytes"] and sha512(data).hexdigest() == pkg.digest, "Invalid npm download")
    path = verify.tarball(scratch, pkg.digest)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(data)


def inspect_members(path, pins, definitions):
    found = {}
    with tarfile.open(path, "r|gz") as archive:
        for member in archive:
            name = member.name
            if name not in pins:
                continue
            require(name not in found and member.isfile() and 0 < member.size <= 2_000_000,
                    "Invalid review member")
            data = archive.extractfile(member).read()
            found[name] = sha256(data).hexdigest()
            if name == "package/data/ucumDefs.min.json":
                table = json.loads(data)
                units = table["units"]
                source = units["config"].index("source_")
                labels = Counter(row[source] for row in units["data"])
                require(len(table["prefixes"]["data"]) == definitions["prefixRows"]
                        and len(units["data"]) == definitions["unitRows"]
                        and dict(labels) == definitions["sourceLabels"], "Unit provenance changed")
    require(found == pins, "Missing or changed notice or content")


def cached(caches, digest):
    for cache in caches:
        path = verify.tarball(cache, digest)
        require(path.resolve() == path.absolute(), "Linked npm cache path")
        if path.exists():
            return path
    return None


def replay(record, packages, caches, fetch_platform=False):
    pending = []
    for ref, pkg in packages.items():
        path = cached(caches, pkg.digest)
        if path is None:
            require(fetch_platform and ref in record["fetchedPlatform"], "Missing npm archive for " + ref)
            pending.append(pkg)
            continue
        require(path.is_file() and path.stat().st_size == record["archives"][ref]["bytes"],
                "Unexpected npm archive size")
        # Require every platform option, even on an incompatible host.
        verify.NpmArchives(caches).check(pkg, platform_only=False)
        if ref in record["membersSha256"]:
            inspect_members(path, record["membersSha256"][ref], record["ucumDefinitions"])
    # Verify all local evidence before making any request. Discard each temporary
    # archive before starting the next. Caller caches stay read-only.
    for pkg in pending:
        with tempfile.TemporaryDirectory() as directory:
            scratch = Path(directory)
            fetch(pkg, record, scratch)
            verify.NpmArchives([scratch]).check(pkg, platform_only=False)
    return len(pending)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--npm-archives", type=Path, nargs="+", metavar="CACHE",
                        help="Require all reviewed archives in private content-v2 caches")
    parser.add_argument("--fetch-platform", action="store_true",
                        help="Allow temporary npm downloads of missing reviewed platform archives only")
    args = parser.parse_args()
    if args.fetch_platform and not args.npm_archives:
        parser.error("--fetch-platform requires --npm-archives")
    record, packages = check()
    if args.npm_archives:
        count = replay(record, packages, args.npm_archives, args.fetch_platform)
        print(f"Verified {len(packages)} npm archives including {count} temporary downloads.")
    else:
        print(f"Checked offline records for {len(packages)} npm archives. No archive bytes read.")
    print("Two licence references reviewed. Redistribution and production remain blocked.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, KeyError, ValueError, TypeError, tarfile.TarError) as error:
        sys.exit(f"npm review failed. {error}")
