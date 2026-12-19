"""Test the directory timestamp explanation against four public synthetic build receipts.

Only compute digests of in-memory copies. Never write a layer, extract files or change a Docker ID.
"""
import io
import json
import tarfile

from layers import digest, require

# GitHub job, inferred /demo directory mtime (Unix seconds), logged Docker config ID.
# Source logs and the inference method are in docs/security/ubuntu-coverage.md.
BUILDS = (
    ("155758048057", 1797678349, "9539944e3cf8c65b02a97c104ff30b5e02b3994e900c293b123e65858066ef46"),
    ("155758032482", 1797678393, "9e822d6097ebf0ec0fce09ef469287f6514158723f620e6a9b30e6b59524f4ca"),
    ("155776581261", 1797682304, "1bd10aa47ebb9bb4ccaa0819b74201cca2ff2977adfc9b09fc3abb498393db43"),
    ("155776569855", 1797682326, "ca85c6083f4c38bd0221a9387f9613b4ef34fa9d64a3b09d81e1b8f016a3948a"),
)


def set_time(layer, offset, seconds):
    """Preserve the Go writer's exact USTAR encoding, including device fields and padding."""
    header = layer[offset:offset + 512]
    require(header[257:265] == b"ustar\x0000" and header[156:157] == tarfile.DIRTYPE)
    header[136:148] = f"{seconds:011o}".encode("ascii") + b"\0"
    header[148:156] = b" " * 8
    header[148:156] = f"{sum(header):06o}".encode("ascii") + b"\0 "
    layer[offset:offset + 512] = header


def directory_variants(data):
    """Set parent directory times to zero and vary only the fixed working directory."""
    layer = bytearray(data)
    offsets = []
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:") as archive:
        for entry in archive:
            if entry.isdir():
                require(not entry.pax_headers and entry.offset_data == entry.offset + 512)
                set_time(layer, entry.offset, 0)
                if entry.name == "demo":
                    offsets.append(entry.offset)
    offset, = offsets
    variants = {}
    for job, seconds, _ in BUILDS:
        set_time(layer, offset, seconds)
        variants[job] = digest(layer)
    return variants


def reproduce(config, workdir, updates):
    """Substitute only the two measured uncompressed layer IDs. Retain exact config serialization."""
    ids = json.loads(config)["rootfs"]["diff_ids"]
    require(len(ids) == 8 and len(set(ids)) == 8)
    results = {}
    for job, _, expected in BUILDS:
        projected = config
        for original, new in zip(ids[5:7], (workdir[job], updates[job]), strict=True):
            old = original.encode("ascii")
            require(projected.count(old) == 1)
            projected = projected.replace(old, b"sha256:" + new.encode("ascii"))
        results[job] = digest(projected) == expected
    return results
