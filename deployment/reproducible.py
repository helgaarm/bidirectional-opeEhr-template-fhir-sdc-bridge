"""Assemble the reviewed Linux/amd64 synthetic image from a private local Engine save.

This is specific to the pinned eight-layer build. No extraction, registry, source archive
fallback, or permissions changes. Unknown content must fail before Docker loads the result.
"""
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "validation/readiness/rights/image"))
import build_probe
import build_replay
from layers import PREFIX, digest, require, safe

REFERENCE = json.loads(build_probe.REFERENCE.read_bytes())
IDS = REFERENCE["diffIds"]
CONFIG = REFERENCE["configId"]
MANIFEST, = REFERENCE["exportManifests"]
INDEX = "3ca7bf94b8643baa5675784d6cba512e38f1ce65f3ae5a8b3fb98099405df2cc"
ARCHIVE = "6ab1cf191e6fd48187ac48168e46d15afb85bd337bbdccae6a979d176d9c3f97"
# Parent mtimes inherited from the five pinned Temurin layers by the reviewed VFS build.
# The overlay writer emits zero for these. Never use a host clock or alter file times.
PARENTS = {
    "usr": 1797267372,
    "usr/lib": 1797388438,
    "usr/lib/systemd": 1797388438,
    "usr/lib/x86_64-linux-gnu/perl-base/auto": 1712347032,
    "usr/lib/x86_64-linux-gnu/perl-base/auto/File": 1712347032,
    "usr/lib/x86_64-linux-gnu/perl-base/auto/Hash": 1712347032,
    "usr/lib/x86_64-linux-gnu/perl-base/auto/List": 1712347032,
    "usr/lib/x86_64-linux-gnu/perl-base/unicore": 1712347032,
    "usr/lib/x86_64-linux-gnu/perl-base/unicore/lib": 1712347032,
    "usr/libexec": 1797388439,
    "usr/share": 1797388439,
    "usr/share/apport": 1712646062,
    "usr/share/doc": 1797388439,
    "usr/share/lintian": 1797267370,
    "usr/share/lintian/profiles": 1711842677,
    "usr/share/polkit-1": 1711842677,
    "usr/share/zsh": 1797388438,
    "var": 1797267849,
    "var/cache": 1797388441,
    "var/lib": 1797267428,
    "var/lib/dpkg/triggers": 1797388438,
    "var/lib/systemd": 1797388443,
}


def stage_bytes(name, data):
    """Recognize a measured tar layout and return the canonical layer and original /demo time."""
    records = {}
    times = {}
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:") as stage:
        for entry in stage:
            path = safe(entry.name)
            require(len(records) < 1000 and path not in records and not entry.pax_headers
                    and entry.offset_data == entry.offset + 512
                    and (entry.isdir() or entry.isfile() or entry.issym() or entry.islnk()))
            require(not entry.islnk() or entry.linkname in records)
            records[path] = entry.isdir()
            if entry.isdir():
                times[path] = entry.mtime
        require(data[stage.offset:] == bytes(1024))
    require("demo" in times)
    if name == "workdir":
        require(list(records) == ["demo"])
    elif name == "application":
        # The exact digest also binds all class files, timestamps and directory metadata.
        return build_replay.layouts(data, False)[0], times["demo"]
    else:
        require(name == "updates")
        extra = build_replay.EXTRA.intersection(records)
        require(extra in (set(), build_replay.EXTRA))
        require(all(times[k] in (0, t) for k, t in PARENTS.items()))
        require(all(t == 0 for k, t in times.items() if k != "demo" and k not in PARENTS))
        # layouts() checks the seven complete headers before removing them. The final
        # digest check rejects unknown orders, missing entries and any other drift.
        if extra:
            data = build_replay.layouts(data, True)[0]
    layer = bytearray(data)
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:") as stage:
        for entry in stage:
            if entry.isdir():
                build_replay.set_time(layer, entry.offset, PARENTS.get(entry.name, 0))
    return bytes(layer), times["demo"]


def projection(source, raw_id):
    key, config, _, blobs, raw = build_probe.metadata(source)
    require(raw_id == "sha256:" + key and config["rootfs"]["type"] == "layers")
    actual = [v[7:] for v in config["rootfs"]["diff_ids"]]
    require(len(set(actual)) == len(IDS) == 8 and actual[:5] == IDS[:5])
    layers, clocks = {}, {}
    for blob, body in build_probe.verified_layers(source, blobs, actual):
        i = blobs.index(blob)
        if i >= 5:
            stage = build_probe.STAGES[i - 5]
            body, clocks[stage] = stage_bytes(stage, body)
            require(digest(body) == IDS[i])
            old = ("sha256:" + actual[i]).encode()
            require(raw.count(old) == 1)
            raw = raw.replace(old, ("sha256:" + IDS[i]).encode())
        layers[IDS[i]] = body
    require(0 <= clocks["workdir"] == clocks["updates"] and clocks["application"] == 0)
    require(digest(raw) == CONFIG)
    return raw, layers


def compact(data):
    return json.dumps(data, separators=(",", ":")).encode("ascii")


def descriptor(kind, key, size):
    return {"mediaType": "application/vnd.oci.image." + kind,
            "digest": "sha256:" + key, "size": size}


def documents(config, layers):
    # Emit only the referenced blobs. Drop builder-specific tags, legacy IDs and ancillary records.
    entries = [descriptor("layer.v1.tar", k, len(layers[k])) for k in IDS]
    manifest = compact({"schemaVersion": 2, "mediaType": "application/vnd.oci.image.manifest.v1+json",
                        "config": descriptor("config.v1+json", CONFIG, len(config)), "layers": entries})
    index = compact({"schemaVersion": 2, "mediaType": "application/vnd.oci.image.index.v1+json",
                     "manifests": [descriptor("manifest.v1+json", MANIFEST, len(manifest))]})
    require(digest(manifest) == MANIFEST and digest(index) == INDEX)
    docker = compact([{"Config": PREFIX + CONFIG, "RepoTags": None, "Layers": [PREFIX + k for k in IDS],
                       "LayerSources": {item["digest"]: item for item in entries}}])
    return {"oci-layout": compact({"imageLayoutVersion": "1.0.0"}), "index.json": index,
            "manifest.json": docker, PREFIX + CONFIG: config, PREFIX + MANIFEST: manifest,
            **{PREFIX + k: layers[k] for k in IDS}}


def write_archive(path, files):
    with path.open("xb") as output, tarfile.open(fileobj=output, mode="w", format=tarfile.USTAR_FORMAT) as tar:
        for name in sorted(files):
            info = tarfile.TarInfo(safe(name))
            info.mode = 0o644
            info.size = len(files[name])
            tar.addfile(info, io.BytesIO(files[name]))
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def assemble(source, target, raw_id):
    config, layers = projection(source, raw_id)
    checksum = write_archive(target, documents(config, layers))
    require(checksum == ARCHIVE)
    return checksum


def produce(cli, build, reproduce, export=None):
    """Verify before import. The daemon only sees the canonical, untagged save."""
    if export is not None:
        export = export.absolute()
        require(export.resolve() == export and not export.is_relative_to(ROOT) and not export.exists())
    first = None
    with tempfile.TemporaryDirectory(prefix="bridge-build-") as folder:
        for attempt in range(2 if reproduce else 1):
            raw = build()
            print("Builder image", raw, flush=True)
            with tempfile.TemporaryDirectory(dir=folder) as scratch:
                source = Path(scratch) / "builder.tar"
                output = Path(scratch) / "image.tar"
                subprocess.run([*cli, "image", "save", "-o", str(source), raw], check=True, timeout=300)
                checksum = assemble(source, output, raw)
                print("Verified archive sha256:" + checksum, flush=True)
                if attempt == 0:
                    first = checksum
                    final = Path(folder) / "verified.tar"
                    output.rename(final)
                elif first != checksum:
                    raise SystemExit("Uncached builds produced different archives.")
        expected = "sha256:" + CONFIG
        with final.open("rb") as image:
            require(hashlib.file_digest(image, "sha256").hexdigest() == ARCHIVE)
            image.seek(0)
            subprocess.run([*cli, "image", "load", "--quiet"], stdin=image, stdout=subprocess.DEVNULL,
                           check=True, timeout=300)
        identity = subprocess.check_output([*cli, "image", "inspect", "--format",
                                            "{{.Id}} {{json .RootFS.Layers}}", expected],
                                           text=True, timeout=30)
        actual, _, layers = identity.strip().partition(" ")
        require(actual == expected and json.loads(layers) == ["sha256:" + key for key in IDS])
        if export is not None:
            with final.open("rb") as source, export.open("xb") as target:
                os.fchmod(target.fileno(), 0o600)
                while chunk := source.read(1024 * 1024):
                    target.write(chunk)
        print("Local image", expected, flush=True)
        return expected
