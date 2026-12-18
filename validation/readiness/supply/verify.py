"""Read trusted private dependency caches without installing or running packages."""

import hashlib
from importlib import metadata
import json
import os
from pathlib import Path
import tarfile
import xml.etree.ElementTree as ET
from zipfile import ZipFile


def file(path, digest):
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"Missing regular cache file for {path.name}")
    with path.open("rb") as source:
        actual = hashlib.file_digest(source, "sha512" if len(digest) == 128 else "sha256")
    if actual.hexdigest() != digest:
        raise ValueError(f"Digest mismatch for {path.name}")


def markers(data, *required):
    text = " ".join(data.decode().split())
    if not all(marker in text for marker in required):
        raise ValueError("Licence or notice evidence changed")


def core(pkg, cache, relative):
    path = cache / relative
    file(path, pkg.digest)
    with ZipFile(path) as archive:
        def meta(name):
            return archive.read("META-INF/" + name)

        prefix = f"maven/{pkg.group}/{pkg.name}/pom"
        expected = [f"artifactId={pkg.name}", f"groupId={pkg.group}", f"version={pkg.version}"]
        if sorted(meta(prefix + ".properties").decode().splitlines()) != sorted(expected):
            raise ValueError("Unexpected JAR identity")
        pom = ET.fromstring(meta(prefix + ".xml"))
        if pkg.licence == "MIT":
            markers(meta("LICENSE.txt"), "QOS.ch", "Permission is hereby granted, free of charge")
            return
        url = pom.findtext("{*}licenses/{*}license/{*}url")
        if url not in {"https://www.apache.org/licenses/LICENSE-2.0",
                       "https://www.apache.org/licenses/LICENSE-2.0.txt"}:
            raise ValueError("Unexpected core POM licence")
        jackson(pkg, archive)
        if pkg.name == "json-schema-validator" and not any(
                name.startswith("com/networknt/org/apache/commons/validator/") for name in archive.namelist()):
            raise ValueError("Recheck embedded Commons Validator")


def jackson(pkg, archive):
    if pkg.name.startswith("jackson-"):
        terms = archive.read("META-INF/LICENSE")
        if (pkg.name, pkg.version) == ("jackson-datatype-jsr310", "2.18.13"):
            # This module includes a short reference rather than the licence text.
            markers(terms, "Apache (Software) License, version 2.0", "apache.org/licenses/LICENSE-2.0")
        else:
            markers(terms, "Apache License Version 2.0")
        markers(archive.read("META-INF/NOTICE"), "Tatu Saloranta")
    if pkg.name == "jackson-core":
        markers(archive.read("META-INF/FastDoubleParser-LICENSE"), "MIT License", "Werner Randelshofer")
        markers(archive.read("META-INF/FastDoubleParser-ThirdParty-LICENSE"), "Boost Software License",
                "Permission is hereby granted", "Redistribution and use")
        markers(archive.read("META-INF/Schubfach-LICENSE"), "Raffaello Giulietti", "Permission is hereby granted")


def reader(pkg, path):
    """Compare embedded identity and direct licence declarations where present."""
    file(path, pkg.digest)
    with ZipFile(path) as archive:
        prefix = f"META-INF/maven/{pkg.group}/{pkg.name}/pom"
        if prefix + ".properties" in archive.namelist():
            props = archive.read(prefix + ".properties").decode().splitlines()
            fields = [line for line in props if line.startswith(("artifactId=", "groupId=", "version="))]
            expected = [f"artifactId={pkg.name}", f"groupId={pkg.group}", f"version={pkg.version}"]
            if sorted(fields) != sorted(expected):
                raise ValueError("Unexpected reader JAR identity")
        if prefix + ".xml" in archive.namelist():
            pom = ET.fromstring(archive.read(prefix + ".xml"))
            names = pom.findall("./{*}licenses/{*}license/{*}name")
            if names and "; ".join(" ".join(n.text.split()) for n in names) != pkg.licence:
                raise ValueError("Unexpected reader POM licence")
        jackson(pkg, archive)


def tarball(cache, digest):
    return cache / "_cacache/content-v2/sha512" / digest[:2] / digest[2:4] / digest[4:]


# Exact LICENSE.md files reviewed for the two remaining file references.
# Do not infer a generic BSD licence from their introductory language.
REFERENCES = {
    ("fhirpath", "5.2.3"): "e3845fb19fe87896d697d9f350e90ad1c00255ffbf2882d843d3009e589a4dac",
    ("@lhncbc/ucum-lhc", "7.1.10"): "ce376744b303732fd459938dd06ae943bec8384310d7cf0e46250d10d96ac140",
}


class NpmArchives:
    """Inspect pinned npm tarballs across private caches, without execution or extraction."""

    def __init__(self, caches):
        self.caches = caches
        self.checked = set()
        self.absent = set()

    def check(self, pkg, platform_only):
        if pkg in self.checked:
            return
        paths = (tarball(cache, pkg.digest) for cache in self.caches)
        path = next((p for p in paths if p.exists()), None)
        if path is None:
            if not platform_only:
                raise ValueError("Missing npm archive for " + pkg.purl)
            self.absent.add(pkg)
            return
        file(path, pkg.digest)
        contents = {}
        with tarfile.open(path, "r|gz") as archive:
            for member in archive:
                # The root folder can be the package name, e.g. DefinitelyTyped.
                root, _, name = member.name.partition("/")
                if name not in {"package.json", "LICENSE.md"}:
                    continue
                if not root or not member.isfile() or name in contents or member.size > 1024 * 1024:
                    raise ValueError("Invalid npm metadata member")
                contents[name] = archive.extractfile(member).read()
        manifest = json.loads(contents["package.json"])
        licence = manifest.get("license")
        if isinstance(licence, dict):  # Legacy npm syntax, e.g. xmldoc 0.4.0.
            licence = licence["type"]
        if (manifest["name"], manifest["version"], licence) != (pkg.name, pkg.version, pkg.licence):
            raise ValueError("Archive metadata differs from npm lock")
        if pkg.finding() == "file-reference":
            expected = REFERENCES.get((pkg.name, pkg.version))
            if not expected or hashlib.sha256(contents.get("LICENSE.md", b"")).hexdigest() != expected:
                raise ValueError("Review changed npm licence file")
        self.absent.discard(pkg)
        self.checked.add(pkg)


def npm(pkg, installed):
    cache = Path(os.getenv("npm_config_cache", Path.home() / ".npm"))
    source = tarball(cache, pkg.digest)
    file(source, pkg.digest)
    # npm strips the leading directory. No tar extraction to the filesystem.
    if installed.is_symlink() or not installed.is_dir():
        raise ValueError("Missing local web package")
    files = set()
    for path in installed.rglob("*"):
        if path.is_symlink():
            raise ValueError("Symlink in web package")
        if not path.is_dir():
            files.add(path.relative_to(installed).as_posix())
    with tarfile.open(source, "r|gz") as archive:
        for member in archive:
            if member.isdir():
                continue
            relative = member.name.partition("/")[2]
            if not member.isfile() or relative not in files:
                raise ValueError("Unexpected, duplicate or missing web package member")
            files.remove(relative)
            path = installed / relative
            if not path.is_file() or archive.extractfile(member).read() != path.read_bytes():
                raise ValueError("Installed web package differs from archive")
    if files:
        raise ValueError("Extra files in web package")
    manifest = json.loads((installed / "package.json").read_bytes())
    if (manifest["name"], manifest["version"], manifest["license"]) != (pkg.name, pkg.version, pkg.licence):
        raise ValueError("Installed package differs from lock")
    terms = (installed / "LICENSE").read_bytes()
    expected = {"MIT": "Permission is hereby granted, free of charge",
                "OFL-1.1": "SIL Open Font License, Version 1.1",
                "ISC": "Permission to use, copy, modify, and/or distribute"}
    markers(terms, "Copyright", expected[pkg.licence])
    if pkg.name == "lucide-react":
        markers(terms, "Feather project", "The MIT License", "Cole Bemis")


def bundle(web, packages):
    # Check this Vite build's literal notice block without executing JavaScript.
    notices = []
    fonts = []
    for pkg in sorted(packages, key=lambda p: p.name):
        folder = web / "node_modules" / pkg.name
        notices.append(f"{pkg.name} {pkg.version} · {pkg.licence}\n" + (folder / "LICENSE").read_text())
        if pkg.licence == "OFL-1.1":
            fonts.append({p.read_bytes() for p in (folder / "files").glob("*.woff2")})
    assets = web / "dist/assets"
    if not any("\n\n".join(notices) in path.read_text() for path in assets.glob("*.js")):
        raise ValueError("Expected complete licence text block in workbench build")
    outputs = [path.read_bytes() for path in assets.glob("*.woff2")]
    if len(outputs) != len(fonts) or not all(sum(data in family for data in outputs) == 1 for family in fonts):
        raise ValueError("Expected one unmodified WOFF2 per font package")
    print(f"Found {len(notices)} notices and {len(outputs)} original WOFF2 files in workbench build.")


def python(pkg):
    dist = metadata.distribution(pkg.name)
    declaration = dist.metadata.get("License-Expression") or dist.metadata.get("License")
    if (dist.version, declaration) != (pkg.version, pkg.licence):
        raise ValueError("Python package version or licence drift")


def structor(path, digest, revision):
    file(path, digest)
    with tarfile.open(path) as archive:
        member = archive.getmember(f"structor-{revision}/web/LICENSE")
        if not member.isfile() or member.size > 4096:
            raise ValueError("Unexpected Structor web licence")
        markers(archive.extractfile(member).read(), "MIT License", "Norsk Helsenett SF")


def fhir(pkg, cache, filename):
    if not filename:
        filename = f"{pkg.name}-{pkg.version}.tgz"
        if not (cache / filename).exists():
            filename = f"{pkg.name}.tgz"
    if Path(filename).name != filename:
        raise ValueError("Unexpected archive filename")
    path = cache / filename
    file(path, pkg.digest)
    with tarfile.open(path) as archive:
        member = archive.getmember("package/package.json")
        if not member.isfile() or member.size > 1024 * 1024:
            raise ValueError("Unexpected FHIR manifest")
        manifest = json.load(archive.extractfile(member))
        if (manifest["name"], manifest["version"], manifest.get("license")) != (pkg.name, pkg.version, pkg.licence):
            raise ValueError("FHIR package identity or declaration changed")


def schema(report, directory):
    from jsonschema import Draft7Validator
    from referencing import Registry, Resource

    bom, spdx = directory / "bom-1.6.schema.json", directory / "spdx.schema.json"
    file(bom, "3e92dddbc30cf7f6a02b80f0942b1a4cfd4fb1c26f1dfc4310afa9d613cafb93")
    file(spdx, "baa9d3bd1ed57b6751b0887edead6b5063ff53ff7429cf85d476c6c94af0166e")
    vocabulary = json.loads(spdx.read_bytes())
    registry = Registry().with_resource(vocabulary["$id"], Resource.from_contents(vocabulary))
    Draft7Validator(json.loads(bom.read_bytes()), registry=registry).validate(json.loads(report))
    print("CycloneDX 1.6 JSON schema validation passed.")
