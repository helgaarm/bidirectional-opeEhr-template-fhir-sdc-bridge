"""Print the resolved runtime classpath as a digest and licence inventory.

Inputs are Maven dependency:tree (JSON), the cache and dependency:build-classpath output.
Record each artifact's first selected parent. Maven's omitted conflicts are
not part of the classpath. This extracts declarations, not legal conclusions.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
from xml.etree import ElementTree as ET


def directory(group, name, version):
    return Path(*group.split(".")) / name / version


def licences(cache, group, name, version):
    artifact = f"{group}:{name}:{version}"
    for _ in range(12):
        source = directory(group, name, version) / f"{name}-{version}.pom"
        if not (cache / source).is_file():
            break
        root = ET.parse(cache / source)
        names = root.findall("./{*}licenses/{*}license/{*}name")
        if names and all((s.text or "").strip() for s in names):
            return "; ".join(" ".join(s.text.split()) for s in names), str(source)
        parent = root.find("./{*}parent")
        if parent is None:
            break
        group, name, version = (parent.findtext("{*}" + key) for key in ("groupId", "artifactId", "version"))
    raise SystemExit(f"Missing licence declaration for {artifact}")


def walk(tree, parent, cache):
    for dep in tree.get("children", []):
        group, name, version = (dep[key] for key in ("groupId", "artifactId", "version"))
        classifier = "-" + dep["classifier"] if dep["classifier"] else ""
        jar = directory(group, name, version) / f"{name}-{version}{classifier}.jar"
        digest = hashlib.sha256((cache / jar).read_bytes()).hexdigest()
        yield jar, digest, parent, *licences(cache, group, name, version)
        yield from walk(dep, f"{group}:{name}:{version}{classifier}", cache)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tree", type=Path)
    parser.add_argument("cache", type=Path)
    parser.add_argument("classpath", type=Path, nargs="?", help="Default: classpath beside tree.json")
    args = parser.parse_args()
    rows = list(walk(json.loads(args.tree.read_bytes()), "direct", args.cache))
    paths = [str(args.cache.absolute() / row[0]) for row in rows]
    classpath = args.classpath or args.tree.with_name("classpath")
    if (not paths or len(set(paths)) != len(paths)
            or paths != classpath.read_text(encoding="utf-8").strip().split(os.pathsep)):
        raise SystemExit("Dependency tree must match the unique ordered Maven runtime classpath")
    print("jar", "sha256", "selectedParent", "declaredLicences", "licencePom", sep="\t")
    for row in rows:
        print(*row, sep="\t")
