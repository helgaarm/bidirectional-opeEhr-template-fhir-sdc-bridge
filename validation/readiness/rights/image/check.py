"""Reconcile a local synthetic image against archive digests and the source inventory."""
import argparse
import csv
from email import message_from_string
import json
from pathlib import Path
import re
import runpy
import sys
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
NOBLE = runpy.run_path(str(ROOT / "deployment/noble.py"))
sys.path.insert(0, str(HERE))
from layers import digest, doc, file, read, require

IMAGE = "d5b369260afb256123342b4fa7f8e0bf0c66598d28751d86855346d8fbf3d16a"
NODE = "171871cd5a058e209fa2aa446dd48b41e2eeb0f86e81b9f5b2b1d22c65192670"
STATUS = "var/lib/dpkg/status"
OS = "usr/lib/os-release"
JDK = "opt/java/openjdk/release"
LEGAL = "opt/java/openjdk/legal/"
NOTICES = ("LICENSE", "core/NOTICES.md")
PINNED = ("deployment/Dockerfile", "deployment/runtime.py", "deployment/runtime.mjs", "deployment/reproducible.py",
          "deployment/noble.py", "deployment/noble.lock.json", "deployment/install-noble.sh",
          "deployment/compile.sh", "core/dependencies.sha256", "comparison/java/runtime.tsv",
          "validation/instances/openehr/runtime.tsv", "scripts/hl7-validator.lock.json", *NOTICES)
RECORD = HERE / "evidence.json"
BOM = HERE / "image.cdx.json"
# Ordered package name, architecture and version lines from the verified pre-update image at 029d703.
BEFORE = "fc1f9c1573200c53df40f2e0d65658e2f3d88825d33fcc0ba1512890b0af9969"


def verify_updates(installed):
    """Prove the complete inventory delta, including packages outside the USN projection."""
    expected = NOBLE["lock"]()["packages"].copy()
    before = []
    for item in installed:
        name, arch, version = item["package"], item["arch"], item["version"]
        if name in expected:
            patch = expected.pop(name)
            require(arch == "amd64" and version == patch["version"])
            version = patch["from"]
        before.append(f"{name} {arch} {version}\n")
    require(not expected and digest("".join(before).encode()) == BEFORE)


def selected(name):
    return name in {STATUS, OS, JDK, "node", "NODE-LICENSE"} or name.startswith(
        ("usr/share/doc/", "demo/", LEGAL))


def packages(status, files):
    result = []
    for stanza in status.decode().strip().split("\n\n"):
        item = message_from_string(stanza)
        require(item["Status"] == "install ok installed")
        name, arch, version = item["Package"], item["Architecture"], item["Version"]
        require(arch in {"all", "amd64"} and re.fullmatch(r"[a-z0-9+.-]+", name))
        source, source_version = re.fullmatch(r"([a-z0-9+.-]+)(?: \(([^)]+)\))?", item.get("Source", name)).groups()
        result.append({"package": name, "version": version, "arch": arch,
                       "source": source, "sourceVersion": source_version or version,
                       "copyrightSha256": doc(files, name)})
    require(len(result) == len({(c["package"], c["arch"]) for c in result}))
    return sorted(result, key=lambda c: c["package"])


def application():
    expected = {}
    core = [line.split() for line in (ROOT / "core/dependencies.sha256").read_text().splitlines()]
    for checksum, path in core:
        expected["demo/core/" + Path(path).name] = checksum
    for lock in ("comparison/java/runtime.tsv", "validation/instances/openehr/runtime.tsv"):
        with (ROOT / lock).open() as stream:
            for row in csv.DictReader(stream, delimiter="\t"):
                key = "demo/sdk/" + Path(row["jar"]).name
                require(key not in expected)
                expected[key] = row["sha256"]
    hl7 = json.loads((ROOT / "scripts/hl7-validator.lock.json").read_bytes())
    expected["demo/validator_cli.jar"] = hl7["validator"]["sha256"]
    for pkg in hl7["packages"]:
        expected["demo/" + pkg["name"] + ".tgz"] = pkg["sha256"]
    return expected


def observe(archive, node):
    # Inspect only the two fixed local images. Never invoke Docker or load image code here.
    opts, node_layers, runtime = read(node, NODE, lambda n: n in {"usr/local/bin/node", "usr/local/LICENSE"})
    require("NODE_VERSION=24.24.0" in opts["Env"])
    config, layers, files = read(archive, IMAGE, selected)
    require(config["Entrypoint"] == ["/node", "--disable-warning=ExperimentalWarning", "runtime.mjs"]
            and config["User"] == "10001:10001" and config["WorkingDir"].rstrip("/") == "/demo")
    for src, dst in [("usr/local/bin/node", "node"), ("usr/local/LICENSE", "NODE-LICENSE")]:
        require(file(runtime, src)[0] == file(files, dst)[0])
    for path in NOTICES:
        require(file(files, "demo/" + path)[0] == digest((ROOT / path).read_bytes()))
    observed = {n: file(files, n)[0] for n in files if n.startswith("demo/") and n.endswith((".jar", ".tgz"))}
    require(observed == application())
    os_name, = re.findall(r'^PRETTY_NAME="(.+)"$', file(files, OS)[1].decode(), re.M)
    jdk_name, = re.findall(r'^IMPLEMENTOR_VERSION="(.+)"$', file(files, JDK)[1].decode(), re.M)
    legal = {n[len(LEGAL):]: h for n, (kind, h, _) in files.items() if n.startswith(LEGAL) and kind == "file"}
    return {"imageId": IMAGE, "nodeImageId": NODE, "layers": layers, "nodeLayers": node_layers,
            "system": os_name, "jdk": jdk_name, "jdkLegal": legal,
            "node": "24.24.0", "nodeSha256": file(files, "node")[0],
            "nodeLicenceSha256": file(files, "NODE-LICENSE")[0],
            "inputs": {name: digest((ROOT / name).read_bytes()) for name in PINNED},
            "applicationArchives": len(observed), "dpkgStatusSha256": file(files, STATUS)[0],
            "installed": packages(file(files, STATUS)[1], files)}


def properties(**values):
    return [{"name": "bridge:" + key, "value": value} for key, value in sorted(values.items())]


def sbom(data):
    require(data["imageId"] == IMAGE and data["nodeImageId"] == NODE)
    require(data["system"] == "Ubuntu 24.04.5 LTS" and data["jdk"] == "Temurin-21.0.13.1+2"
            and data["node"] == "24.24.0")
    require(data["inputs"] == {name: digest((ROOT / name).read_bytes()) for name in PINNED})
    require(all(data[k] in (ROOT / "deployment/Dockerfile").read_text()
                for k in ("nodeSha256", "nodeLicenceSha256")))
    require(len(data["installed"]) == 145 and len(data["jdkLegal"]) == 38)
    verify_updates(data["installed"])
    inventory = json.loads((HERE.parents[1] / "supply/bridge.cdx.json").read_bytes())
    # A JAR shared between the two JVMs has one component identity and two locations.
    files = application()
    require(len(files) == data["applicationArchives"])
    by_hash = {}
    for c in inventory["components"]:
        for h in c.get("hashes", []):
            if h["content"] in files.values():
                require(h["content"] not in by_hash)
                by_hash[h["content"]] = c
    require(set(by_hash) == set(files.values()))
    rows = []
    for checksum, c in by_hash.items():
        row = {k: v for k, v in c.items() if k not in {"scope", "properties"}}
        row["properties"] = [{"name": "bridge:image-path", "value": "/" + p}
                             for p in sorted(files) if files[p] == checksum]
        rows.append(row)
    for pkg in data["installed"]:
        purl = "pkg:deb/ubuntu/{}@{}?arch={}&distro=noble".format(
            pkg["package"], quote(pkg["version"], safe=""), pkg["arch"])
        rows.append({"type": "library", "name": pkg["package"], "version": pkg["version"], "bom-ref": purl,
                     "purl": purl, "properties": properties(source=pkg["source"], sourceVersion=pkg["sourceVersion"],
                                                           copyrightSha256=pkg["copyrightSha256"] or "unresolved")})
    rows.extend([{"type": "application", "name": "Node.js", "version": data["node"], "bom-ref": "node",
                  "hashes": [{"alg": "SHA-256", "content": data["nodeSha256"]}],
                  "properties": properties(noticeSha256=data["nodeLicenceSha256"], noticePath="/NODE-LICENSE")},
                 {"type": "application", "name": "Eclipse Temurin JDK", "version": data["jdk"].split("-", 1)[1],
                  "bom-ref": "temurin", "properties": properties(legalDirectory="/" + LEGAL)},
                 {"type": "operating-system", "name": "Ubuntu", "version": "24.04.5 LTS", "bom-ref": "ubuntu"},
                 inventory["metadata"]["component"]])
    require(len(rows) == len({c["bom-ref"] for c in rows}))
    parent = {"type": "container", "name": "bridge-synthetic-exercise", "bom-ref": "image",
              "version": "sha256:" + IMAGE, "properties": properties(platform="linux/amd64")}
    return {"bomFormat": "CycloneDX", "specVersion": "1.6", "version": 1, "metadata": {"component": parent},
            "components": sorted(rows, key=lambda c: c["bom-ref"]),
            "compositions": [{"aggregate": "incomplete", "assemblies": ["image"]}]}


def encode(data):
    return (json.dumps(data, sort_keys=True, indent=2) + "\n").encode()


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--archive", type=Path, help="Gzipped image save of the exact exercise")
    parser.add_argument("--node", type=Path, help="Gzipped image save of the pinned Node base")
    parser.add_argument("--emit", choices=["evidence", "bom"], help="Write a proposed record to stdout")
    args = parser.parse_args()
    if bool(args.archive) != bool(args.node) or (args.emit == "evidence" and not args.archive):
        parser.error("Supply both private image archives for an image inspection")
    data = observe(args.archive, args.node) if args.archive else json.loads(RECORD.read_bytes())
    bom = sbom(data)
    if args.emit:
        sys.stdout.buffer.write(encode(data if args.emit == "evidence" else bom))
    else:
        require(encode(data) == RECORD.read_bytes() and encode(bom) == BOM.read_bytes())
        print("Verified both image archives." if args.archive else "Reproduced the synthetic image inventory.")


if __name__ == "__main__":
    main()
