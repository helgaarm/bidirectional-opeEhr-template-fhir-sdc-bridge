#!/usr/bin/env python3
"""Build or check an offline CycloneDX 1.6 lock inventory and licence review queue."""

import argparse
import base64
import csv
import json
import os
from collections import Counter
from dataclasses import dataclass, replace
from hashlib import sha256
from pathlib import Path
import re
from urllib.parse import quote
import xml.etree.ElementTree as ET

import verify

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
NPM = {
    "web": "web",
    "comparison/typescript": "comparison",
    "contracts/typescript": "contracts",
    "validation/helsenorge/refero": "refero-test",
    "validation/helsenorge/structor": "structor-mapper",
}
# Observed declarations checked against local artefacts in verification mode.
CORE = {
    "com.networknt:json-schema-validator": "Apache-2.0",
    "com.ethlo.time:itu": "Apache-2.0",
    "com.fasterxml.jackson.core:jackson-databind": "Apache-2.0",
    "com.fasterxml.jackson.core:jackson-annotations": "Apache-2.0",
    "com.fasterxml.jackson.core:jackson-core": "Apache-2.0",
    "org.slf4j:slf4j-api": "MIT",
    "org.slf4j:slf4j-nop": "MIT",
}
PYTHON = {
    "attrs": "MIT", "jsonschema": "MIT", "jsonschema-specifications": "MIT",
    "lxml": "BSD-3-Clause", "referencing": "MIT", "rpds-py": "MIT",
    "typing-extensions": "PSF-2.0",
}
SPDX = {"0BSD", "MIT", "Apache-2.0", "OFL-1.1", "ISC", "MPL-2.0", "CC0-1.0",
        "BSD-3-Clause", "BlueOak-1.0.0", "Python-2.0", "PSF-2.0", "Unicode-3.0"}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read(relative):
    def unique(pairs):
        value = dict(pairs)
        require(len(pairs) == len(value), f"Duplicate JSON key in {relative}")
        return value

    return json.loads((ROOT / relative).read_bytes(), object_pairs_hook=unique)


def sha512(encoded):
    raw = base64.b64decode(encoded, validate=True)
    require(len(raw) == 64, "Invalid SHA-512 pin")
    return raw.hex()


@dataclass(frozen=True)
class Package:
    ecosystem: str
    name: str
    version: str
    digest: str
    licence: str | None
    group: str = ""
    classifier: str = ""

    @property
    def purl(self):
        prefix = quote(self.group) + "/" if self.group else ""
        extra = "?classifier=" + self.classifier if self.classifier else ""
        return f"pkg:{self.ecosystem}/{prefix}{quote(self.name)}@{quote(self.version)}{extra}"

    def finding(self):
        if not self.licence:
            return "missing"
        if self.licence.upper().startswith("SEE LICENSE"):
            return "file-reference"
        if self.name == "DotnetOpenEhr.Terminology":
            return "conflict"
        if self.name in {"json-schema-validator", "jackson-core", "lucide-react", "lxml",
                          "DotnetOpenEhr.Bmm.Rm"}:
            return "embedded"
        if self.licence == "OFL-1.1":
            return "font"
        if self.licence == "CC0-1.0" or self.name == "@helsenorge/fhir-sdf":
            return "content"
        if self.licence in {"MIT", "ISC", "Apache-2.0", "BSD-3-Clause", "0BSD"}:
            return "notices"
        if re.fullmatch(r"(The )?(Apache (Software )?License,? ([Vv]ersion )?2\.0|MIT License( \(MIT\))?)",
                        self.licence):
            return "notices"
        return "review-terms"

    def component(self, uses):
        scope = "excluded"
        if uses & {"core", "web"}:
            scope = "required"
        elif uses & {"reader-java", "reader-python"}:
            scope = "optional"
        kind = "data" if uses & {"fhir-data", "helsenorge-data"} else "library"
        item = {"type": "application" if "validator" in uses else kind,
                "bom-ref": self.purl, "name": self.name, "version": self.version,
                "scope": scope, "purl": self.purl}
        if self.group:
            item["group"] = self.group
        props = [{"name": "bridge:use", "value": use} for use in sorted(uses)]
        if self.ecosystem == "nuget":
            # NuGet lock contentHash differs from the digest of the signed nupkg.
            props.append({"name": "bridge:nuget:contentHash:base64",
                          "value": base64.b64encode(bytes.fromhex(self.digest)).decode()})
        else:
            item["hashes"] = [{"alg": f"SHA-{len(self.digest)*4}", "content": self.digest}]
        if self.licence:
            key = "id" if self.licence in SPDX else "name"
            item["licenses"] = [{"license": {key: self.licence}}]
        item["properties"] = props
        return item


def jar(path, digest, declaration=None):
    require(re.fullmatch(r"(?:[\w][\w.-]*/){3,}[\w.-]+\.jar", path), "Invalid JAR path")
    *group, name, version, filename = path.split("/")
    match = re.fullmatch(re.escape(f"{name}-{version}") + r"(?:-([\w.-]+))?\.jar", filename)
    require(match, "Invalid JAR filename")
    group = ".".join(group)
    if declaration is None:
        declaration = CORE[f"{group}:{name}"]
    return Package("maven", name, version, digest, declaration, group, match[1] or "")


def core(check):
    tree = read("core/dependencies.json")
    pom = ET.parse(ROOT / "core/pom.xml")
    direct = [tuple(d.findtext("{*}" + k) for k in ("groupId", "artifactId", "version"))
              for d in pom.findall("./{*}dependencies/{*}dependency")]
    require(direct == [(d["groupId"], d["artifactId"], d["version"]) for d in tree["children"]],
            "Direct dependencies differ between core POM and tree")

    def walk(node):
        for child in node.get("children", []):
            require(child["type"] == "jar" and not child["classifier"]
                    and child["scope"] in {"compile", "runtime"}, "Unexpected core dependency")
            group, name, version = child["groupId"], child["artifactId"], child["version"]
            yield f"{group.replace('.', '/')}/{name}/{version}/{name}-{version}.jar"
            yield from walk(child)

    pins = [line.split() for line in (ROOT / "core/dependencies.sha256").read_text().splitlines()]
    require(list(walk(tree)) == [path for _, path in pins], "Core tree differs from classpath lock")
    for digest, path in pins:
        pkg = jar(path, digest)
        if check:
            verify.core(pkg, Path(os.getenv("BRIDGE_M2", ROOT / ".cache/m2")), path)
        yield pkg, "core"


def web_runtime(packages):
    # This workbench has a flat tree. Distinguish the optional React type
    # peer from the code and fonts required through production dependencies.
    require(all(path.count("node_modules/") <= 1 for path in packages), "Review nested web dependencies")
    pending = list(packages[""]["dependencies"])
    seen = set()
    while pending:
        name = pending.pop()
        if name not in seen:
            entry = packages["node_modules/" + name]
            seen.add(name)
            pending.extend(entry.get("dependencies", {}))
            for peer in entry.get("peerDependencies", {}):
                if not entry.get("peerDependenciesMeta", {}).get(peer, {}).get("optional"):
                    pending.append(peer)
    return seen


def npm(directory, use, check, archives=None):
    root = read(directory + "/package.json")
    lock = read(directory + "/package-lock.json")
    packages = lock["packages"]
    require(lock["lockfileVersion"] == 3, "Unsupported npm lock")
    for key in ("name", "version", "dependencies", "devDependencies", "optionalDependencies"):
        require(packages[""].get(key) == root.get(key), f"Manifest differs from lock in {directory}")
    for key in ("dependencies", "devDependencies"):
        for name, version in root.get(key, {}).items():
            require(packages["node_modules/" + name]["version"] == version, "Expected exact npm pin")
    production = web_runtime(packages) if use == "web" else set()
    for path, entry in packages.items():
        if not path:
            continue
        segment = r"node_modules/(?:@[\w-][\w.-]*/)?[\w-][\w.-]*"
        require(re.fullmatch(f"(?:{segment}/)*{segment}", path)
                and "name" not in entry, "Unsupported npm path or alias")
        name = path.split("node_modules/")[-1]
        version = entry["version"]
        url = f"https://registry.npmjs.org/{name}/-/{name.split('/')[-1]}-{version}.tgz"
        require(entry["resolved"] == url, "Unexpected npm registry or tarball")
        require(entry["integrity"].startswith("sha512-"), "Expected SHA-512 integrity")
        pkg = Package("npm", name, version, sha512(entry["integrity"][7:]), entry.get("license"))
        if archives is not None:
            platform_only = entry.get("optional") and (entry.get("os") or entry.get("cpu"))
            archives.check(pkg, platform_only)
        role = use
        if use == "web":
            role = "web-tool" if entry.get("dev") else "web-types" if entry.get("devOptional") else "web"
            require((role == "web") == (name in production), "Review changed web runtime dependencies")
            if role != "web-tool":
                require(pkg.licence in {"ISC", "MIT", "OFL-1.1"}, "Review web licence before build")
                if check:
                    verify.npm(pkg, ROOT / directory / path)
        yield pkg, role


def others(check):
    cache = Path(os.getenv("COMPARISON_CACHE", ROOT.parent / "bridge-comparison-cache"))
    for table, folder, use in [("comparison/java", "java-m2", "reader-java"),
                               ("validation/instances/openehr", "instance-sdk", "instance-test")]:
        with (ROOT / table / "runtime.tsv").open() as source:
            for row in csv.DictReader(source, delimiter="\t"):
                pkg = jar(row["jar"], row["sha256"], row["declaredLicences"])
                if check:
                    verify.reader(pkg, cache / folder / row["jar"])
                yield pkg, use

    for line in (ROOT / "scripts/schema-requirements.txt").read_text().splitlines():
        if line.startswith("#"):
            continue
        pin, digest = line.split(" --hash=sha256:")
        name, version = pin.split("==")
        pkg = Package("pypi", name, version, digest, PYTHON[name])
        if check:
            verify.python(pkg)
        # scripts/formats.py loads both the XML reader and the JSON Schema validator.
        yield pkg, "reader-python"
        yield pkg, "schema-test"

    results = {(e["name"], e["version"]): e["license"]
               for e in read("comparison/results/dotnet.json")["dependencies"]}
    for name, dep in read("comparison/dotnet/packages.lock.json")["dependencies"]["net10.0"].items():
        version = dep["resolved"]
        yield Package("nuget", name, version, sha512(dep["contentHash"]), results[name, version]), "comparison"

    source = read("comparison/typescript/source.json")
    if check:
        require(Path(source["archive"]).name == source["archive"], "Invalid source filename")
        verify.file(cache / source["archive"], source["sha256"])
    yield Package("generic", source["name"], source["version"], source["sha256"], source["license"]), "comparison"

    poc = Path(os.getenv("POC_CACHE", ROOT / ".cache/hl7"))
    replay = (ROOT / "validation/helsenorge/structor/replay.mjs").read_text()
    revision = re.search(r'^const revision = "([a-f0-9]{40})"$', replay, re.M)[1]
    digest = re.search(r'^const archiveHash = "([a-f0-9]{64})"$', replay, re.M)[1]
    if check:
        verify.structor(poc / f"structor-{revision[:7]}.tar.gz", digest, revision)
    yield Package("github", "structor", revision, digest, "MIT", "helsenorge"), "structor-mapper"

    hl7 = read("scripts/hl7-validator.lock.json")
    cli = hl7["validator"]
    if check:
        verify.file(poc / "validator_cli.jar", cli["sha256"])
    yield Package("generic", "validator_cli", cli["version"], cli["sha256"], None), "validator"

    formats = read("formats/validation/packages.lock.json")
    archives = hl7["packages"] + formats["packages"] + formats["sdc"] + [read("scripts/hl7-sdc-extensions.lock.json")]
    profiles = read("profiles/helsenorge/packages.lock.json")["packages"]
    for entry in archives + profiles:
        # The HL7 declarations were read from these tarball manifests. Keep the
        # separately locked Helsenorge profile declarations, including nulls.
        licence = entry["license"] if entry in profiles else "CC0-1.0"
        pkg = Package("generic", entry["name"], entry["version"], entry["sha256"], licence)
        if check:
            verify.fhir(pkg, poc, entry.get("archive"))
        yield pkg, "helsenorge-data" if entry in profiles else "fhir-data"


def combine(ref, sources):
    """Coalesce identical inputs and preserve the reviewed Maven alias on overlaps."""
    distinct = set(sources.values())
    labels = []
    if len(distinct) > 1:
        # Only this exact POM spelling is equivalent to the core's Apache ID.
        # Equality still checks digest, coordinates and classifier.
        distinct = {replace(p, licence="Apache-2.0")
                    if p.ecosystem == "maven" and p.licence == "The Apache Software License, Version 2.0"
                    else p for p in distinct}
        require(len(distinct) == 1, "Conflicting digest or licence for " + ref)
        labels = [{"name": "bridge:declared-license:" + role, "value": p.licence}
                  for role, p in sorted(sources.items())]
    pkg = distinct.pop()
    component = pkg.component(set(sources))
    component["properties"].extend(labels)
    return pkg, component


def document(components, name="openEHR FHIR SDC bridge"):
    # One component per line keeps lock diffs local. No clock or random serial.
    head = {"$schema": "http://cyclonedx.org/schema/bom-1.6.schema.json",
            "bomFormat": "CycloneDX", "specVersion": "1.6", "version": 1,
            "metadata": {"component": {"type": "application", "name": name,
                                       "bom-ref": "bridge", "licenses": [{"license": {"id": "MIT"}}]}},
            "compositions": [{"aggregate": "incomplete", "assemblies": ["bridge"]}]}
    body = ",\n".join("    " + json.dumps(c, separators=(",", ":")) for c in components)
    return json.dumps(head, indent=2)[:-2] + ',\n  "components": [\n' + body + "\n  ]\n}\n"


def workbench_files(readers):
    """Include the static example table and the external XML definitions used on demand."""
    def component(role, key, name, digest):
        require(re.fullmatch("[0-9a-f]{64}", digest), "Invalid file digest")
        return {"type": "file", "bom-ref": role + ":" + key, "name": name, "scope": "required",
                "hashes": [{"alg": "SHA-256", "content": digest}],
                "properties": [{"name": "bridge:use", "value": role}]}

    for key, name in sorted(read("web/server/examples.json").items()):
        path = ROOT / name
        require(re.fullmatch("[a-z0-9-]+", key) and not Path(name).is_absolute() and ".." not in Path(name).parts
                and path.resolve() == path and path.is_relative_to(ROOT)
                and path.is_file() and 0 < path.stat().st_size <= 1024 * 1024, "Invalid example")
        yield component("example", key, name, sha256(path.read_bytes()).hexdigest())
    if readers:
        assets = read("validation/readiness/rights/models/evidence.json")["assets"]
        names = ["v1/" + x + ".xsd" for x in ("Archetype", "BaseTypes", "OpenehrProfile", "Resource", "Template")]
        for name in [*names, "CompositionTemplate-1.0.1.xsd"]:
            yield component("reader-xsd", name, name, assets[name]["sha256"])


def workbench(packages, readers):
    roles = {"core", "web"}
    if readers:
        roles.update(("reader-java", "reader-python"))
    selected = []
    for ref, sources in sorted(packages.items()):
        uses = {role: p for role, p in sources.items() if role in roles}
        if uses:
            _, item = combine(ref, uses)
            item["scope"] = "required"
            selected.append(item)
    selected.extend(workbench_files(readers))
    return document(selected, "Bridge workbench " + ("with format readers" if readers else "base"))


def render(records):
    packages = {}
    for package, role in records:
        expected = 128 if package.ecosystem in {"npm", "nuget"} else 64
        require(re.fullmatch("[a-f0-9]+", package.digest) and len(package.digest) == expected, "Invalid digest")
        require(not re.search(r"[\t\r\n]", package.licence or ""), "Invalid declaration")
        ref = package.purl
        sources = packages.setdefault(ref, {})
        require(sources.setdefault(role, package) == package, "Conflicting input within " + role)
    components, rows, findings = [], ["purl\tuses\tdeclaration\tfinding"], Counter()
    for ref in sorted(packages):
        sources = packages[ref]
        pkg, component = combine(ref, sources)
        components.append(component)
        findings[pkg.finding()] += 1
        rows.append("\t".join([ref, ",".join(sorted(sources)), pkg.licence or "-", pkg.finding()]))
    print(f"{len(packages)} distinct components. Licence findings {dict(sorted(findings.items()))}")
    return {"bridge.cdx.json": document(components), "licences.tsv": "\n".join(rows) + "\n",
            "workbench-base.cdx.json": workbench(packages, False),
            "workbench-formats.cdx.json": workbench(packages, True)}


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--check", action="store_true", help="Require byte-for-byte match")
    action.add_argument("--write", action="store_true", help="Refresh after verifying the private caches")
    parser.add_argument("--verify-runtime", action="store_true", help="Inspect JARs and npm archives and installation")
    parser.add_argument("--verify-bundle", action="store_true", help="Also check built notices and fonts")
    parser.add_argument("--verify-optional", action="store_true", help="Check reader and validation caches")
    parser.add_argument("--npm-archives", type=Path, nargs="+", metavar="CACHE",
                        help="Inspect every available lock tarball in these npm caches")
    parser.add_argument("--schema", type=Path, help="Directory containing pinned CycloneDX and SPDX schemas")
    args = parser.parse_args()
    runtime = args.verify_runtime or args.verify_bundle or args.write
    optional = args.verify_optional or args.write
    records = list(core(runtime))
    archives = verify.NpmArchives(args.npm_archives) if args.npm_archives else None
    for directory, role in NPM.items():
        records.extend(npm(directory, role, runtime, archives))
    if archives:
        print(f"Verified {len(archives.checked)} npm archives. "
              f"{len(archives.absent)} platform options use lock evidence only.")
    records.extend(others(optional))
    if args.verify_bundle:
        verify.bundle(ROOT / "web", [p for p, use in records if use in {"web", "web-types"}])
    reports = render(records)
    if args.schema:
        for filename, report in reports.items():
            if filename.endswith(".cdx.json"):
                verify.schema(report, args.schema)
    for name, output in reports.items():
        path = HERE / name
        if args.write:
            path.write_bytes(output.encode())
        elif path.read_bytes() != output.encode():
            raise SystemExit(f"Stale {name}. Review lock changes and regenerate from verified caches.")
    print(f"Runtime files checked: {runtime}. Optional cache checks: {optional}. No redistribution approval.")


if __name__ == "__main__":
    main()
