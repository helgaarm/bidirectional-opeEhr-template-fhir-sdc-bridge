"""Acquire a reviewed Noble security snapshot. Only --fetch contacts Ubuntu."""
import argparse
from hashlib import sha256
import json
import lzma
import os
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
LOCK = HERE / "noble.lock.json"
PIN = "2356266b2dfb4c33fcb15a13611875fa04cffabea37dec8f2e73e26ebc81370a"
ARCHIVE = "https://snapshot.ubuntu.com/ubuntu/"
INDEX = "main/binary-amd64/Packages.xz"
NAMES = {"curl", "dpkg", "libcurl4t64", "login", "passwd", "perl-base", "wget"}


def require(ok):
    if not ok:
        raise ValueError("Unverified Ubuntu update")


def lock():
    raw = LOCK.read_bytes()
    require(sha256(raw).hexdigest() == PIN)
    data = json.loads(raw)
    require(set(data["packages"]) == NAMES and re.fullmatch(r"\d{8}T\d{6}Z", data["snapshot"]))
    return data


def sources(data):
    base = ARCHIVE + data["snapshot"] + "/"
    dist = base + "dists/noble-security/"
    yield "InRelease", dist + "InRelease", data["InRelease"]
    yield "Packages.xz", dist + INDEX, data["Packages.xz"]
    for name, pkg in data["packages"].items():
        require(re.fullmatch(r"pool/main/[a-z]/[a-z0-9+-]+/[a-z0-9.+~-]+_[a-zA-Z0-9.+~-]+_amd64.deb",
                             pkg["path"]))
        yield name + ".deb", base + pkg["path"], pkg


def verify_index(data, release, compressed):
    # Both inputs are already digest-checked. gpgv verifies this same InRelease
    # against the pinned base image's Ubuntu keyring before any dpkg operation.
    parts = release.decode().split("\nSHA256:\n")
    require(len(parts) == 2 and {"Suite: noble-security", "Codename: noble"} <= set(parts[0].splitlines()))
    row, = [line.split() for line in parts[1].splitlines() if line.endswith(" " + INDEX)]
    require(row == [sha256(compressed).hexdigest(), str(len(compressed)), INDEX])
    reader = lzma.LZMADecompressor(memlimit=64 << 20)
    text = reader.decompress(compressed, max_length=32 << 20)
    require(reader.eof and not reader.unused_data)
    seen = set()
    for paragraph in text.decode().split("\n\n"):
        if paragraph.partition("\n")[0].removeprefix("Package: ") not in NAMES:
            continue
        fields = [line.split(": ", 1) for line in paragraph.splitlines()
                  if not line.startswith(" ") and ": " in line]
        item = dict(fields)
        name = item["Package"]
        pkg = data["packages"][name]
        require(len(fields) == len(item) and name not in seen and item["Architecture"] == "amd64"
                and item["Version"] == pkg["version"] and item["Filename"] == pkg["path"]
                and item["Size"] == str(pkg["size"]) and item["SHA256"] == pkg["sha256"])
        seen.add(name)
    require(seen == NAMES)


def cache():
    parent = Path(os.environ["COMPARISON_CACHE"])
    require(parent.is_absolute() and parent == parent.resolve() and not parent.is_relative_to(HERE.parent))
    return parent / ("noble-" + PIN[:16])


def verified(data, folder, fetch=False):
    require(folder.is_absolute() and folder.resolve() == folder and not folder.is_relative_to(HERE.parent))
    plan = list(sources(data))
    result = {}
    acquire = fetch and not folder.exists()
    if not acquire:
        require({p.name for p in folder.iterdir()} == {name for name, _, _ in plan})
    for name, url, item in plan:
        size = item["size"]
        require(0 < size <= 4 << 20)
        if acquire:
            raw = subprocess.check_output(
                ["curl", "-qfsS", "--proto", "=https", "--max-redirs", "0", "--connect-timeout", "10",
                 "--max-time", "45", "--max-filesize", str(size), "--retry", "2", url], timeout=150)
        else:
            path = folder / name
            require(not path.is_symlink() and path.is_file() and path.stat().st_size == size)
            raw = path.read_bytes()
        require(len(raw) == size and sha256(raw).hexdigest() == item["sha256"])
        result[name] = raw
        if name == "Packages.xz":
            verify_index(data, result["InRelease"], raw)
    if acquire:
        folder.mkdir(mode=0o700)
        for name, raw in result.items():
            with (folder / name).open("xb") as stream:
                stream.write(raw)
    return result


def stage(target):
    data = lock()
    files = verified(data, cache())
    target.mkdir()
    for name, raw in files.items():
        (target / name).write_bytes(raw)
    (target / "SHA256SUMS").write_text("".join(
        f"{item['sha256']}  {name}\n" for name, _, item in sources(data)))
    (target / "versions").write_text("".join(
        f"{name} {item['from']} {item['version']}\n" for name, item in data["packages"].items()))
    (target / "signer").write_text(data["signer"] + "\n")
    (target / "install.sh").write_bytes((HERE / "install-noble.sh").read_bytes())
    for path in [target, *target.iterdir()]:
        path.chmod(0o755 if path.is_dir() else 0o644)
        os.utime(path, (0, 0))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--fetch", action="store_true", help="Populate a new external cache if missing")
    args = parser.parse_args()
    os.umask(0o077)
    try:
        verified(lock(), cache(), args.fetch)
    except (KeyError, ValueError, OSError, lzma.LZMAError, subprocess.SubprocessError):
        sys.exit("Cannot verify Noble security snapshot. Check COMPARISON_CACHE and the reviewed pins.")
    print("Verified the pinned Noble release, package index and seven amd64 archives.")
