"""Validate the explicit classpath in an operator-controlled cache before launching Java."""
from hashlib import sha256
import os
import re
import stat
from zipfile import BadZipFile, ZipFile

MIB = 1024 * 1024
# JAXB's legacy manifest names an unversioned neighbour. Supply only the locked, versioned API.
JAXB_CORE = "d2ecba63615f317a11fb55c6468f6a9480f6411c10951d9881bafd9a9a8d0467"


def artifact(cache, relative):
    if (os.pathsep in str(cache) or not cache.is_absolute()
            or any(ord(ch) < 32 for ch in str(cache))
            or not re.fullmatch(r"(?:[A-Za-z0-9][A-Za-z0-9._-]*/)+[A-Za-z0-9._-]+\.jar", relative)):
        raise ValueError("Invalid dependency location")
    path = cache / relative
    if path.resolve() != path:
        raise ValueError("Linked dependency path")
    return path


def check_manifest(stream, path, expected):
    with ZipFile(stream) as jar:
        manifests = [f for f in jar.infolist() if f.filename.upper() == "META-INF/MANIFEST.MF"]
        if not manifests:
            return
        if len(manifests) != 1 or manifests[0].file_size > MIB:
            raise ValueError("Ambiguous or oversized Java manifest")
        # Only the main section defines the classpath. Unfold continuations before comparing.
        main = jar.read(manifests[0]).replace(b"\r\n", b"\n").replace(b"\r", b"\n").split(b"\n\n", 1)[0]
        lines = main.replace(b"\n ", b"").split(b"\n")
        links = [line.partition(b":")[2].strip() for line in lines if line.lower().startswith(b"class-path:")]
        if links:
            if expected != JAXB_CORE or links != [b"jaxb-api.jar"] or os.path.lexists(path.with_name("jaxb-api.jar")):
                raise ValueError("Unpinned Java manifest dependency")


def verify(path, expected, limit=32 * MIB):
    """Hash bounded regular files first. No network access or loading classes from the archive."""
    if path.resolve() != path or not re.fullmatch(r"[a-f0-9]{64}", expected):
        raise ValueError("Invalid dependency path or digest")
    try:
        with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or not 0 < info.st_size <= limit:
                raise ValueError("Invalid dependency file")
            digest = sha256()
            remaining = info.st_size
            while remaining:
                chunk = stream.read(min(MIB, remaining))
                if not chunk:
                    raise ValueError("Incomplete dependency")
                digest.update(chunk)
                remaining -= len(chunk)
            if stream.read(1) or digest.hexdigest() != expected:
                raise ValueError("Dependency checksum mismatch")
            check_manifest(stream, path, expected)
    except (OSError, BadZipFile) as error:
        raise ValueError("Invalid dependency archive") from error
