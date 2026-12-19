"""Read a private Docker Engine image-save stream for the synthetic exercise only.

The expected Linux/amd64 images have uncompressed layers inside one gzipped tar.
Do not extract any path or execute any inspected file.
"""
import hashlib
import json
import posixpath
import re
import tarfile

MIB = 1024 * 1024
PREFIX = "blobs/sha256/"


def require(ok):
    if not ok:
        raise ValueError("Unexpected image evidence")


def digest(data):
    return hashlib.sha256(data).hexdigest()


class Hashed:
    def __init__(self, source):
        self.source = source
        self.hash = hashlib.sha256()

    def read(self, size):
        chunk = self.source.read(size)
        self.hash.update(chunk)
        return chunk

    def finish(self):
        while self.read(MIB):
            pass
        return self.hash.hexdigest()


def safe(name):
    require(name and not name.startswith("/") and len(name) < 1024
            and not any(part in ("", ".", "..") for part in name.split("/")))
    return name


def layer(source, selected):
    entries = {}
    with tarfile.open(fileobj=source, mode="r|") as members:
        for index, item in enumerate(members):
            require(index < 50_000 and 0 <= item.size <= 256 * MIB)
            if item.isdir() and item.name == ".":
                continue
            name = safe(item.name.removeprefix("./"))
            if posixpath.basename(name).startswith(".wh."):
                # The two pinned images have no removals in the observed paths.
                require(not selected(posixpath.dirname(name) + "/") and not selected(name))
            if not selected(name):
                continue
            require(name not in entries)
            if item.isdir():
                continue
            if item.issym() or item.islnk():
                target = posixpath.normpath(posixpath.join(posixpath.dirname(name) if item.issym() else "",
                                                           item.linkname))
                entries[name] = ("link", target, None)
            else:
                require(item.isfile())
                stream = members.extractfile(item)
                if name in ("var/lib/dpkg/status", "usr/lib/os-release", "opt/java/openjdk/release"):
                    require(0 < item.size <= MIB)
                    data = stream.read()
                    entries[name] = ("file", digest(data), data)
                else:
                    entries[name] = ("file", hashlib.file_digest(stream, "sha256").hexdigest(), None)
    return entries


def read(path, image, selected):
    require(path.is_file() and not path.is_symlink() and 0 < path.stat().st_size < 1024 * MIB)
    blobs = {}
    config = manifest = None
    total = 0
    with tarfile.open(path, mode="r|gz") as archive:
        for i, item in enumerate(archive):
            name = safe(item.name)
            total += item.size
            require(i < 100 and 0 <= item.size <= 384 * MIB and total < 1200 * MIB)
            if item.isdir():
                continue
            require(item.isfile())
            stream = archive.extractfile(item)
            if name == "manifest.json":
                require(manifest is None and item.size < MIB)
                manifest, = json.load(stream)
            elif name.startswith(PREFIX):
                key = name.removeprefix(PREFIX)
                require(re.fullmatch("[a-f0-9]{64}", key) and key not in blobs)
                reader = Hashed(stream)
                if key == image:
                    require(item.size < MIB)
                    config = json.loads(reader.read(item.size))
                # The local Engine exports uncompressed tar layers. Other blobs
                # hold small JSON records. Refuse unknown formats and layouts.
                if item.size >= 1024 and item.size % 512 == 0 and key != image:
                    blobs[key] = layer(reader, selected)
                else:
                    require(item.size < MIB)
                    blobs[key] = None
                require(reader.finish() == key)
            else:
                require(name in ("index.json", "oci-layout") and item.size < MIB)
    require(config and manifest and manifest["Config"] == PREFIX + image)
    require((config["os"], config["architecture"]) == ("linux", "amd64"))
    layers = [key.removeprefix("sha256:") for key in config["rootfs"]["diff_ids"]]
    require([PREFIX + key for key in layers] == manifest["Layers"])
    files = {}
    for key in layers:
        require(blobs[key] is not None)
        files.update(blobs[key])
    return config["config"], layers, files


def file(files, path):
    kind, hashed, data = files[path]
    require(kind == "file")
    return hashed, data


def doc(files, package):
    """Follow only in-image doc directory aliases, never host symlinks."""
    root = "usr/share/doc/"
    directory = root + package
    for _ in range(8):
        require(directory.startswith(root))
        if directory in files:
            kind, directory, _ = files[directory]
            require(kind == "link")
            continue
        return linked_file(files, directory + "/copyright", root)
    raise ValueError("Circular documentation link")


def linked_file(files, name, root):
    for _ in range(8):
        require(name.startswith(root))
        if name not in files:
            return None
        kind, value, _ = files[name]
        if kind == "file":
            return value
        name = value
    raise ValueError("Circular file link")
