"""Compare synthetic Docker builds without publishing archives, config values or file names."""
import argparse
from collections import Counter
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tarfile
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_replay
from layers import MIB, PREFIX, digest, require, safe

REFERENCE = HERE / "build-reference.json"
LOCAL = json.loads((HERE / "evidence.json").read_bytes())
STAGES = ("workdir", "updates", "application")
# Only the last three layers are produced by this demo. The first five are the pinned base.
BASE = LOCAL["layers"][:-len(STAGES)]
ID = r"sha256:[0-9a-f]{64}"


def fingerprint(value):
    return digest(json.dumps(value, sort_keys=True, separators=(",", ":")).encode())


def members(data):
    """Index one trusted synthetic layer in memory. Never apply it to a host directory."""
    entries = {}
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:") as layer:
        for entry in layer:
            if entry.isdir() and entry.name == ".":
                continue
            name = safe(entry.name.removeprefix("./"))
            require(name not in entries and len(entries) < 5000 and entry.size <= 256 * MIB)
            require(entry.isfile() or entry.isdir() or entry.issym() or entry.islnk())
            content = hashlib.file_digest(layer.extractfile(entry), "sha256").hexdigest() if entry.isfile() else ""
            payload = (entry.type.hex(), entry.size, content, entry.linkname)
            permissions = (entry.mode, entry.uid, entry.gid)
            entries[name] = (entry.isdir(), payload, permissions, entry.mtime, entry.pax_headers)
    return entries


def overlay(tree, entries):
    # The known base uses ordinary OCI file removals. Fail on unsupported opaque directories.
    for path in entries:
        parent, _, name = path.rpartition("/")
        if name.startswith(".wh."):
            require(name != ".wh..wh..opq")
            old = (parent + "/" if parent else "") + name[4:]
            for target in [n for n in tree if n == old or n.startswith(old + "/")]:
                del tree[target]
    for path, row in entries.items():
        if not path.rpartition("/")[2].startswith(".wh."):
            require(path not in tree or tree[path][0] == row[0])
            tree[path] = row


def summary(entries):
    times = Counter("epoch" if row[3] == 0 else "beforeSnapshot" if row[3] < 1797663600
                    else "sinceSnapshot" for row in entries.values())
    ordered = sorted(entries.items())
    files = [(path, row) for path, row in ordered if not row[0]]
    return {"count": len(entries), "nonDirectories": len(files), "mtimeCounts": dict(times),
            "payload": fingerprint([(path, row[1]) for path, row in files]),
            "permissions": fingerprint([(path, row[2]) for path, row in files]),
            "fileTimes": fingerprint([(path, row[3]) for path, row in files]),
            "directories": fingerprint([(path, row[2]) for path, row in ordered if row[0]]),
            "dirTimes": fingerprint([(path, row[3]) for path, row in ordered if row[0]]),
            "extendedHeaders": fingerprint([(path, row[4]) for path, row in ordered if row[4]]),
            "order": fingerprint(list(entries))}


def update_groups(entries):
    # Fixed categories only. Include directory metadata and regular files, independent of tar order.
    groups = {name: [] for name in ("packages", "libraries", "node", "system", "other")}
    for path, row in sorted(entries.items()):
        if path.startswith("var/lib/dpkg/"):
            group = "packages"
        elif path.startswith(("etc/ld.so", "var/cache/ldconfig")):
            group = "libraries"
        elif path in ("NODE-LICENSE", "node"):
            group = "node"
        elif path.startswith(("etc/", "usr/")):
            group = "system"
        else:
            group = "other"
        groups[group].append((path, row))
    return {key: fingerprint(rows) for key, rows in groups.items()}


def metadata(path):
    # Read one local Engine save. Some stores compress each OCI blob individually.
    require(path.is_file() and not path.is_symlink() and 0 < path.stat().st_size < 1400 * MIB)
    blobs = {}
    manifest = None
    total = 0
    with tarfile.open(path, "r|*") as saved:
        for i, entry in enumerate(saved):
            name = safe(entry.name)
            total += entry.size
            require(i < 128 and total < 1400 * MIB and entry.size <= 384 * MIB)
            if entry.isdir():
                continue
            require(entry.isfile())
            if name == "manifest.json":
                require(manifest is None and entry.size < MIB)
                manifest, = json.load(saved.extractfile(entry))
            elif name.startswith(PREFIX):
                key = name[len(PREFIX):]
                require(re.fullmatch("[0-9a-f]{64}", key) and key not in blobs)
                body = saved.extractfile(entry).read() if entry.size <= MIB else None
                if body is not None:
                    require(digest(body) == key)
                blobs[key] = body
            else:
                require(name in ("index.json", "oci-layout"))
    require(manifest and len(manifest["Layers"]) == len(LOCAL["layers"]))
    keys = [manifest["Config"], *manifest["Layers"]]
    require(all(k.startswith(PREFIX) and k[len(PREFIX):] in blobs for k in keys))
    config_key, *layers = [k[len(PREFIX):] for k in keys]
    config = json.loads(blobs[config_key])
    require((config["architecture"], config["os"]) == ("amd64", "linux"))
    diff_ids = config["rootfs"]["diff_ids"]
    require(len(set(layers)) == len(layers) == len(diff_ids) and all(re.fullmatch(ID, d) for d in diff_ids))
    require([v[7:] for v in diff_ids[:len(BASE)]] == BASE)
    manifests = []
    for key, body in blobs.items():
        if body and body.startswith(b"{"):
            obj = json.loads(body)
            if obj.get("config", {}).get("digest") == "sha256:" + config_key:
                manifests.append(key)
    return config_key, config, sorted(manifests), layers, blobs[config_key]


def verified_layers(path, layers, diff_ids):
    """Read only the selected blobs, checking both the transport and uncompressed digests."""
    seen = set()
    with tarfile.open(path, "r|*") as saved:
        for entry in saved:
            if not entry.name.startswith(PREFIX) or entry.name[len(PREFIX):] not in layers:
                continue
            blob = entry.name[len(PREFIX):]
            require(entry.isfile() and entry.size <= 384 * MIB and blob not in seen)
            seen.add(blob)
            data = saved.extractfile(entry).read()
            require(digest(data) == blob)
            if data.startswith(b"\x1f\x8b"):
                data = gzip.GzipFile(fileobj=io.BytesIO(data)).read(384 * MIB)
            require(len(data) < 384 * MIB and digest(data) == diff_ids[layers.index(blob)])
            yield blob, data
            del data
    require(seen == set(layers))


def analyze(path, *, replay=False):
    key, config, manifests, layers, raw = metadata(path)
    diff_ids = [d[7:] for d in config["rootfs"]["diff_ids"]]
    contents = {}
    variants = {}
    for blob, data in verified_layers(path, layers, diff_ids):
        contents[blob] = members(data)
        if replay and blob in layers[-3:]:
            variants[blob] = build_replay.variants(STAGES[layers[-3:].index(blob)], data)
        del data
    groups = {stage: summary(contents[blob]) for stage, blob in zip(STAGES, layers[-3:], strict=True)}
    tree = {}
    for blob in layers:
        overlay(tree, contents[blob])
    final = summary(tree)
    del final["order"]
    require(tree["var/lib/dpkg/status"][1][2] == LOCAL["dpkgStatusSha256"])
    result = {"configId": key, "exportManifests": manifests, "diffIds": diff_ids,
              "filesystem": final,
              "updateGroups": update_groups(contents[layers[-2]]),
              "configFields": {k: fingerprint(config.get(k)) for k in ("config", "created", "history")},
              "stages": groups}
    if replay:
        result["replay"] = build_replay.reproduce(raw, *(variants[blob] for blob in layers[-3:]))
    return result


def compare(reference, actual):
    require(reference["configId"] == LOCAL["imageId"] and reference["diffIds"] == LOCAL["layers"])
    require(actual["diffIds"][:len(BASE)] == BASE)

    def changed(section):
        return {k: v for k, v in actual[section].items() if reference[section][k] != v}

    stages = {}
    for i, name in enumerate(STAGES, len(BASE)):
        fields = actual["stages"][name]
        differences = {k: v for k, v in fields.items() if v != reference["stages"][name][k]}
        if actual["diffIds"][i] != reference["diffIds"][i] or differences:
            stages[name] = {"diffId": actual["diffIds"][i], "changed": differences}
    return {"configId": actual["configId"], "exportManifests": actual["exportManifests"],
            "changedFilesystem": changed("filesystem"), "changedUpdateGroups": changed("updateGroups"),
            "changedConfigFields": changed("configFields"), "changedStages": stages}


def probe(log):
    # The only output from the exercise used as an argument is a single immutable SHA-256.
    require(log.is_file() and not log.is_symlink() and log.stat().st_size <= 8192)
    image, = re.findall(r"^Local image (sha256:[0-9a-f]{64})$", log.read_text(), re.M)
    endpoint = os.environ.get("DOCKER_HOST") or subprocess.check_output(
        ["docker", "context", "inspect", "--format", "{{.Endpoints.docker.Host}}"],
        text=True, timeout=15).strip()
    require(endpoint.startswith("unix:///"))
    cli = ["docker", "--host", endpoint]
    info = subprocess.check_output([*cli, "info", "--format", "{{.ServerVersion}} {{.Driver}}"],
                                   text=True, timeout=15).strip()
    require(re.fullmatch(r"[0-9][0-9a-zA-Z.+~-]{1,48} [a-z0-9._-]{1,48}", info))
    with tempfile.TemporaryDirectory() as work:
        archive = Path(work) / "demo.tar"
        subprocess.run([*cli, "image", "save", "-o", str(archive), image], check=True, timeout=300)
        actual = analyze(archive, replay=True)
    result = compare(json.loads(REFERENCE.read_bytes()), actual)
    kind = ("config" if image[7:] == actual["configId"] else
            "export-manifest" if image[7:] in actual["exportManifests"] else "other")
    print("Build comparison " + json.dumps({"engine": info, "reportedId": image, "idKind": kind,
                                            "historicalIdMatches": actual["replay"], **result}, sort_keys=True))
    if not all(actual["replay"].values()):
        print("Historical image IDs differ after layout replay. Review changes before comparing builds.")


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--local-archive", type=Path)
    source.add_argument("--replay-archive", type=Path)
    source.add_argument("--runtime-log", type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    if args.replay_archive:
        result = analyze(args.replay_archive, replay=True)
        print(json.dumps(result["replay"], sort_keys=True))
        require(all(result["replay"].values()))
    elif args.local_archive:
        result = analyze(args.local_archive)
        require(result["configId"] == LOCAL["imageId"] and result["diffIds"] == LOCAL["layers"])
        print(json.dumps(result, sort_keys=True, indent=2))
    else:
        probe(args.runtime_log)


if __name__ == "__main__":
    main()
