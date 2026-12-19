"""Replay directory metadata and tar ordering against six public synthetic build receipts.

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
    ("155779088003", 1797682810, "10cf7402b8a940c9b04b395c243a91f4739d024e9de5c608dfe7dba9f2010954"),
    ("155779074696", 1797682787, "a66e0e1d1d28ec3096e050407aece8b948cce3e6365cf01f6d1429adce07d924"),
)
PATH_ORDER_JOB = "155779074696"
# This writer emitted seven additional directory headers for paths already in the pinned base.
EXTRA = {"etc/alternatives", "etc/cron.daily", "etc/default", "etc/dpkg", "etc/logrotate.d",
         "etc/pam.d", "var/lib/dpkg/updates"}


def set_time(layer, offset, seconds):
    """Preserve the Go writer's exact USTAR encoding, including device fields and padding."""
    header = layer[offset:offset + 512]
    require(header[257:265] == b"ustar\x0000" and header[156:157] == tarfile.DIRTYPE)
    header[136:148] = f"{seconds:011o}".encode("ascii") + b"\0"
    header[148:156] = b" " * 8
    header[148:156] = f"{sum(header):06o}".encode("ascii") + b"\0 "
    layer[offset:offset + 512] = header


def directory_variants(data, *, path_order=None):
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
        if path_order is not None and path_order != (job == PATH_ORDER_JOB):
            continue
        set_time(layer, offset, seconds)
        variants[job] = digest(layer)
    return variants


def layouts(data, updates):
    """Project the two observed orders, preserving each complete entry and all archive padding."""
    view = memoryview(data)
    records = {}
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:") as archive:
        for entry in archive:
            require(entry.name not in records)
            records[entry.name] = view[entry.offset:archive.offset]
        tail = view[archive.offset:]
    def by_path(path):
        return path.split("/")

    lexical = list(records) == sorted(records)
    if lexical == (list(records) == sorted(records, key=by_path)):
        # Unknown or ambiguous order. Leave the original unchanged for both comparisons.
        return data, data
    if updates:
        if "etc" not in records or EXTRA.intersection(records) != (set() if lexical else EXTRA):
            return data, data
        for name in EXTRA:
            header = bytearray(records["etc"])
            require(len(header) == 512)
            header[:100] = (name + "/").encode().ljust(100, b"\0")
            set_time(header, 0, 0)
            if lexical:
                records[name] = header
            else:
                # Never drop a changed directory, a file or a whiteout in the reverse projection.
                require(records.pop(name) == header)
    order = sorted(records, key=by_path if lexical else None)
    alternate = b"".join([records[k] for k in order] + [tail])
    return (data, alternate) if lexical else (alternate, data)


def variants(stage, data):
    if stage == "workdir":
        return directory_variants(data)
    lexical, by_path = layouts(data, stage == "updates")
    if stage == "updates":
        return {**directory_variants(lexical, path_order=False), **directory_variants(by_path, path_order=True)}
    require(stage == "application")
    first, second = digest(lexical), digest(by_path)
    return {job: second if job == PATH_ORDER_JOB else first for job, _, _ in BUILDS}


def reproduce(config, workdir, updates, application):
    """Substitute only the measured stage digests. Retain exact config serialization."""
    ids = json.loads(config)["rootfs"]["diff_ids"]
    require(len(ids) == 8 and len(set(ids)) == 8)
    results = {}
    for job, _, expected in BUILDS:
        projected = config
        for original, new in zip(ids[5:], (workdir[job], updates[job], application[job]), strict=True):
            old = original.encode("ascii")
            require(projected.count(old) == 1)
            projected = projected.replace(old, b"sha256:" + new.encode("ascii"))
        results[job] = digest(projected) == expected
    return results
