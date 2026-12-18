"""Print the resolved runtime classpath as a digest and licence inventory.

Inputs are local Maven dependency:tree (JSON) and a populated Maven cache.
Record each artifact's first selected parent. Maven's omitted conflicts are
not part of the classpath. This extracts declarations, not legal conclusions.
"""
import hashlib
import json
from pathlib import Path
import sys
from xml.etree import ElementTree as ET


def directory(group, name, version):
    return Path(*group.split(".")) / name / version


def licences(cache, group, name, version):
    for _ in range(12):
        source = directory(group, name, version) / f"{name}-{version}.pom"
        if not (cache / source).is_file():
            break
        root = ET.parse(cache / source)
        names = root.findall("./{*}licenses/{*}license/{*}name")
        if names:
            return "; ".join(" ".join(str(s.text).split()) for s in names), str(source)
        parent = root.find("./{*}parent")
        if parent is None:
            break
        group, name, version = (parent.findtext("{*}" + key) for key in ("groupId", "artifactId", "version"))
    return "unresolved", "-"


def walk(tree, parent, cache):
    for dep in tree.get("children", []):
        group, name, version = (dep[key] for key in ("groupId", "artifactId", "version"))
        classifier = "-" + dep["classifier"] if dep["classifier"] else ""
        jar = directory(group, name, version) / f"{name}-{version}{classifier}.jar"
        digest = hashlib.sha256((cache / jar).read_bytes()).hexdigest()
        print(jar, digest, parent, *licences(cache, group, name, version), sep="\t")
        walk(dep, f"{group}:{name}:{version}{classifier}", cache)


if __name__ == "__main__":
    print("jar", "sha256", "selectedParent", "declaredLicences", "licencePom", sep="\t")
    walk(json.loads(Path(sys.argv[1]).read_bytes()), "direct", Path(sys.argv[2]))
