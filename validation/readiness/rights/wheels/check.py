"""Audit the seven pinned Linux Python wheels as data. Never import or extract wheel code."""
import argparse
import base64
import csv
import email
from hashlib import sha256
import io
import json
from pathlib import Path
import re
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
RECORD = HERE / "evidence.json"
LOCK = ROOT / "scripts/schema-requirements.txt"
BOM = HERE.parents[1] / "supply/bridge.cdx.json"


def require(condition):
    if not condition:
        raise ValueError("Wheel audit mismatch")


def targets():
    packages = {row["purl"]: row for row in json.loads(BOM.read_bytes())["components"]
                if row["purl"].startswith("pkg:pypi/")}
    expected = {}
    for line in LOCK.read_text().splitlines():
        if line and not line.startswith("#"):
            name, version, digest = re.fullmatch(r"([\w-]+)==([\d.]+) --hash=sha256:([a-f0-9]{64})", line).groups()
            purl = f"pkg:pypi/{name}@{version}"
            row = packages.pop(purl)
            require(row["hashes"] == [{"alg": "SHA-256", "content": digest}])
            expected[purl] = (digest, row["licenses"][0]["license"]["id"])
    require(not packages and len(expected) == 7)
    return expected


def contents(archive, prefix):
    names = [m.filename for m in archive.infolist() if not m.is_dir()]
    require(len(names) == len(set(names)) <= 500 and sum(m.file_size for m in archive.infolist()) < 16 << 20)
    manifest = prefix + "/RECORD"
    rows = list(csv.reader(io.StringIO(archive.read(manifest).decode())))
    require(len(rows) == len(names) and {row[0] for row in rows} == set(names))
    for path, token, size in rows:
        if path == manifest:
            require(not token and not size)
        else:
            data = archive.read(path)
            encoded = base64.urlsafe_b64encode(sha256(data).digest()).rstrip(b"=").decode()
            require(size == str(len(data)) and token == "sha256=" + encoded)
    return names


def inspect(path, digest, licence):
    require(path.is_file() and not path.is_symlink() and 0 < path.stat().st_size < 10 << 20)
    data = path.read_bytes()
    require(sha256(data).hexdigest() == digest)
    with ZipFile(io.BytesIO(data)) as archive:
        meta, = [n for n in archive.namelist() if n.endswith(".dist-info/METADATA")]
        folder = meta.rsplit("/", 1)[0]
        names = contents(archive, folder)
        message = email.message_from_bytes(archive.read(meta))
        name, version = message["Name"].lower().replace("_", "-"), message["Version"]
        require(folder == name.replace("-", "_") + "-" + version + ".dist-info")
        labels = message.get_all("License-Expression", []) + message.get_all("License", [])
        require(labels == [licence])
        terms = {}
        for file in message.get_all("License-File", []):
            text = archive.read(folder + "/licenses/" + file)
            require(text.strip())
            terms[file] = sha256(text).hexdigest()
        require(terms)
        rust = []
        for n in names:
            if n.endswith(".cyclonedx.json"):
                bom = json.loads(archive.read(n))
                require(name == "rpds-py" and bom["bomFormat"] == "CycloneDX" and bom["specVersion"] == "1.5")
                for component in bom["components"]:
                    tag, = component["hashes"]
                    require(tag["alg"] == "SHA-256")
                    rust.append({"purl": component["purl"], "declaredSha256": tag["content"],
                                 "expression": component["licenses"][0]["expression"]})
        return {"purl": f"pkg:pypi/{name}@{version}", "archive": path.name, "sha256": digest, "licence": licence,
                "files": len(names), "terms": terms,
                "nativeExtensions": sorted(n for n in names if n.endswith(".so")),
                "schemaResources": sorted(n for n in names if n.endswith((".xsl", ".rng"))),
                "declaredCrates": sorted(rust, key=lambda c: c["purl"])}


def generate(folder):
    rows = []
    for purl, (digest, licence) in sorted(targets().items()):
        name, version = purl.removeprefix("pkg:pypi/").split("@")
        path, = folder.glob(name.replace("-", "_") + "-" + version + "-*.whl")
        row = inspect(path, digest, licence)
        require(row["purl"] == purl)
        rows.append(row)
    return {"target": "CPython 3.12 Linux x86_64", "wheels": rows,
            "embeddedPurls": sorted(c["purl"] for row in rows for c in row["declaredCrates"])}


def validate(data):
    rows = data["wheels"]
    require(len(rows) == 7 and {r["purl"]: (r["sha256"], r["licence"]) for r in rows} == targets())
    crates = [c for row in rows for c in row["declaredCrates"]]
    require(data["embeddedPurls"] == sorted({c["purl"] for c in crates}) and len(crates) == 17)
    require(len(data["embeddedPurls"]) == 17 and all(re.fullmatch(r"pkg:cargo/[\w-]+@[\d.]+", c["purl"])
            and re.fullmatch("[a-f0-9]{64}", c["declaredSha256"]) and c["expression"] for c in crates))
    require(sum(len(r["nativeExtensions"]) for r in rows) == 8 and sum(len(r["schemaResources"]) for r in rows) == 8)
    require(sum(len(r["terms"]) for r in rows) == 8 and all(r["terms"] for r in rows))


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--wheels", type=Path, help="Recheck actual wheel archives from a private directory")
    parser.add_argument("--emit", action="store_true", help="Print a proposed record after file checks")
    args = parser.parse_args()
    if args.emit and not args.wheels:
        parser.error("Supply the pinned wheels for a refresh")
    data = generate(args.wheels) if args.wheels else json.loads(RECORD.read_bytes())
    validate(data)
    encoded = json.dumps(data, indent=2, sort_keys=True) + "\n"
    if args.emit:
        print(encoded, end="")
    else:
        require(RECORD.read_bytes() == encoded.encode())
        print("Verified wheel archives and RECORDs." if args.wheels else "Wheel evidence matches seven pins.")


if __name__ == "__main__":
    main()
