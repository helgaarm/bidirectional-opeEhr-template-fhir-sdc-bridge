#!/usr/bin/env python3
"""Reconcile the validator review offline. Optionally compare pinned local archives."""
import argparse
from collections import Counter
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import re
import stat
from zipfile import BadZipFile, ZipFile

HERE = Path(__file__).resolve().parent
READINESS = HERE.parents[1]
LOCK = HERE.parents[3] / "scripts/hl7-validator.lock.json"
CLASSPATH = READINESS / "advisories/validator-classpath.txt"
SUPPLY = READINESS / "supply"
# Includes dated upstream observations. Review both files before changing pins.
REVIEW_SHA256 = "58cb9503656a6157c36844192b0ec1ae1b9f68f111b427a694b31870fdead983"
MEMBERS_SHA256 = "adae43d21f372757ea0ed990d7df76232d028ef709a8e8471f9873fd154ba12c"
NATIVE = (".dll", ".so", ".dylib", ".jnilib")
MANIFEST = "META-INF/MANIFEST.MF"
CLI = "META-INF/maven/ca.uhn.hapi.fhir/org.hl7.fhir.validation.cli/pom."
# One example per additional coordinate. The exact release builds and reference
# archive comparisons support these assignments. Paths alone cannot give versions.
SAMPLES = {
    "com/fasterxml/jackson/core/internal/shaded/fdp/v2_22_4/FastDoubleMath.class":
        "ch.randelshofer/fastdoubleparser@2.0.1",
    "META-INF/versions/24/net/bytebuddy/jar/asmjdkbridge/JdkClassReader.class":
        "codes.rafael.asmjdkbridge/asm-jdk-bridge@0.0.13",
    "com/nimbusds/jose/shaded/jcip/GuardedBy.class": "com.github.stephenc.jcip/jcip-annotations@1.0-1",
    "com/nimbusds/jose/shaded/gson/internal/GsonBuildConfig.class": "com.google.code.gson/gson@2.12.1",
    "org/junit/jupiter/params/shadow/com/univocity/parsers/csv/CsvParser.class":
        "com.sonofab1rd/univocity-parsers@2.10.1",
    "org/jline/jansi/Ansi.class": "org.jline/jansi-core@4.3.1",
    "org/jline/nativ/JLineLibrary.class": "org.jline/jline-native@4.3.1",
    "org/jline/terminal/Terminal.class": "org.jline/jline-terminal@4.3.1",
    "org/jline/terminal/impl/jni/JniTerminalProvider.class": "org.jline/jline-terminal-jni@4.3.1",
    "net/bytebuddy/jar/asm/ClassReader.class": "org.ow2.asm/asm@9.9.1",
    "net/bytebuddy/jar/asm/commons/ClassRemapper.class": "org.ow2.asm/asm-commons@9.9.1",
}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def unique(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), "Duplicate key")
    return result


def read(path, limit=512 * 1024, digest=None):
    # Freeze bytes before opening as ZIP. Do not block on a FIFO or follow a final link.
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as f:
        info = os.fstat(f.fileno())
        require(stat.S_ISREG(info.st_mode) and 0 < info.st_size <= limit, "Invalid file or size")
        data = f.read(limit + 1)
    require(len(data) == info.st_size, "Input changed while reading")
    if digest:
        require(sha256(data).hexdigest() == digest, "Input digest mismatch")
    return data


def archive(path, pin):
    data = read(path, pin["size"], pin["sha256"])
    require(len(data) == pin["size"], "Archive size mismatch")
    return ZipFile(BytesIO(data))


def member(z, path):
    require(z.getinfo(path).file_size <= 2 * 1024 * 1024, "Unexpected member size")
    return z.read(path)


def identities(z):
    # Only the simple properties layout observed in these pinned archives.
    coordinates = []
    for path in z.namelist():
        if path.endswith("pom.properties"):
            lines = member(z, path).decode().splitlines()
            props = unique([line.split("=", 1) for line in lines if line and not line.startswith("#")])
            group, name = props["groupId"], props["artifactId"]
            require(path == f"META-INF/maven/{group}/{name}/pom.properties", "Unexpected Maven path")
            coordinates.append(f"pkg:maven/{group}/{name}@{props['version']}")
    return sorted(coordinates)


def kind(path):
    if path in SAMPLES:
        return "pkg:maven/" + SAMPLES[path]
    if path.endswith(NATIVE):
        return "native"
    if path.endswith((".jar", ".zip", ".tgz", ".tar", ".gz", ".war", ".ear")):
        return "nested"
    if path.endswith(("pom.properties", "pom.xml")) or path == MANIFEST:
        return "metadata"
    if path.endswith("version.properties"):
        return "version"
    if path in {"AUTHORS", "about.html", "META-INF/DEPENDENCIES", "mozilla/public-suffix-list.txt",
                "com/google/gson/internal/GsonBuildConfig.class", "org/hl7/fhir/validation/cli/ValidatorCli.class"}:
        return "context"
    if not path.endswith(("/", ".class", ".xsb", ".lombok")) and re.search(
            "licen[cs]|copyright|copying|notice", path, re.I):
        return "notice"
    return None


def inventory(z):
    names = z.namelist()
    require(len(names) == len(set(names)), "Duplicate member")
    lines = ["kind\tpath\tbytes\tsha256"]
    for path in sorted(names):
        label = kind(path)
        if label:
            data = member(z, path)
            lines.append(f"{label}\t{path}\t{len(data)}\t{sha256(data).hexdigest()}")
    return ("\n".join(lines) + "\n").encode()


def reconcile(review, pin, cp, members, licences, components):
    release = review["release"]
    purl = review["purl"]
    require(pin == {"version": release["tag"], "sha256": release["sha256"]}
            and purl == "pkg:generic/validator_cli@" + pin["version"], "Changed validator pin")
    require(review["finding"] == "missing" and review["bundleDeclaration"] is None
            and review["disposition"] == "redistribution-blocked", "Review bundle rights")
    require([line for line in licences.splitlines() if line.split("\t")[0] == purl]
            == [f"{purl}\tvalidator\t-\tmissing"], "Licence report differs")
    item, = [c for c in components if c["purl"] == purl]
    require(item["scope"] == "excluded" and not item.get("licenses")
            and item["hashes"] == [{"alg": "SHA-256", "content": pin["sha256"]}], "SBOM differs")
    facts = review["archiveFacts"]
    digest, *paths = cp.decode().splitlines()
    gavs = {f"pkg:maven/{g.replace('/', '.')}/{a}@{v}"
            for g, a, v, _ in (path.rsplit("/", 3) for path in paths)}
    require(digest == pin["sha256"] and sha256(cp).hexdigest() == facts["classpathFileSha256"]
            and len(paths) == facts["classpathEntries"] and len(gavs) == facts["classpathDistinctGavs"],
            "Changed classpath")
    rows = [line.split("\t") for line in members.decode().splitlines()[1:]]
    counts = Counter(row[0] for row in rows)
    for label, field in [("native", "nativeFiles"), ("nested", "nestedArchives"),
                         ("notice", "noticePaths"), ("version", "versionProperties")]:
        require(counts[label] == facts[field], "Member count changed")
    samples = sorted(label for label, *_ in rows if label.startswith("pkg:"))
    require(samples == review["embeddedPurls"] == sorted("pkg:maven/" + s for s in SAMPLES.values())
            and gavs.isdisjoint(samples), "Changed embedded coordinates")
    pom, = [r for r in review["sources"] if r["url"].endswith("/org.hl7.fhir.validation.cli/pom.xml")]
    require([r[3] for r in rows if r[1] == CLI + "xml"] == [pom["sha256"]], "CLI POM differs")


def inspect(z, facts, cp, members):
    names = z.namelist()
    require(len(names) == facts["entries"] and sum(p.endswith(".class") for p in names) == facts["classes"]
            and sum(p.startswith("txCache/") and p.endswith(".cache") for p in names)
            == facts["terminologyCacheFiles"], "Changed archive counts")
    require(inventory(z) == members, "Changed member inventory")
    require(identities(z) == facts["embeddedMavenPurls"], "Changed Maven identity")
    lines = member(z, MANIFEST).decode().replace("\r\n ", "").splitlines()
    value, = [s.removeprefix("Class-Path: ") for s in lines if s.startswith("Class-Path: ")]
    require(value.split() == cp.decode().splitlines()[1:], "Manifest differs")


def compare(z, refs, folder):
    require(folder.is_dir() and not folder.is_symlink(), "Invalid reference directory")
    matched = set()
    for pin in refs:
        with archive(folder / pin["url"].rsplit("/", 1)[1], pin) as ref:
            names = ref.namelist()
            expected = [pin["purl"]]
            if "/nimbus-jose-jwt@" in pin["purl"]:
                expected.extend("pkg:maven/" + gav for path, gav in SAMPLES.items()
                                if path.startswith("com/nimbusds/"))
            if "/junit-jupiter-params@" in pin["purl"]:
                expected = []  # The Gradle release omits Maven properties.
            require(identities(ref) == sorted(expected), "Changed reference identities")
            classes = [p for p in names if p.endswith(".class") and not p.endswith("module-info.class")]
            native = [p for p in names if p.endswith(NATIVE)]
            require(len(classes) == pin["matchedClasses"] and len(native) == pin["matchedNative"],
                    "Reference count changed")
            for path in classes + native:
                require(path not in matched and member(z, path) == member(ref, path),
                        "Reference member mismatch")
                matched.add(path)
    require(matched.issuperset(SAMPLES), "Missing sample in references")


def check(jar=None, references=None):
    review = json.loads(read(HERE / "evidence.json", digest=REVIEW_SHA256), object_pairs_hook=unique)
    members = read(HERE / "members.tsv", digest=MEMBERS_SHA256)
    cp = read(CLASSPATH)
    pin = json.loads(read(LOCK), object_pairs_hook=unique)["validator"]
    sbom = json.loads(read(SUPPLY / "bridge.cdx.json"), object_pairs_hook=unique)
    reconcile(review, pin, cp, members, read(SUPPLY / "licences.tsv").decode(), sbom["components"])
    require(jar is not None or references is None, "Supply the validator with references")
    if jar is not None:
        with archive(jar, review["release"]) as z:
            inspect(z, review["archiveFacts"], cp, members)
            if references is not None:
                compare(z, review["referenceArchives"], references)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jar", type=Path, help="also verify the pinned validator archive")
    parser.add_argument("--references", type=Path, help="with --jar, compare eight local Maven releases")
    args = parser.parse_args()
    try:
        check(args.jar, args.references)
    except (ValueError, KeyError, TypeError, OSError, BadZipFile, RecursionError):
        raise SystemExit("Validator review incomplete. Check pins, inventory and local inputs.") from None
    mode = "release and references" if args.references else "release" if args.jar else "records only"
    print(f"Verified validator evidence ({mode}). Bundle rights remain unresolved. Redistribution blocked.")
