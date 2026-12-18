#!/usr/bin/env python3
"""Fetch locked Java artifacts, or run the measurement offline against pinned OPT fixtures."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from hashlib import sha256
import json
import os
from pathlib import Path
import runpy
import subprocess
import tempfile
import time
from urllib.error import HTTPError
from urllib.request import build_opener, HTTPRedirectHandler

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "comparison/java"
LOCK = SOURCE / "runtime.tsv"
CENTRAL = "https://repo.maven.apache.org/maven2/"
JARS = runpy.run_path(str(ROOT / "scripts/locked_jars.py"))


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise ValueError("Unexpected Maven Central redirect")


def download(relative):
    """Retry only transient HTTP errors at the same Maven Central URL."""
    opener = build_opener(NoRedirect())
    for delay in (2, 4, 8, 16, None):
        try:
            with opener.open(CENTRAL + relative, timeout=60) as response:
                return response.read(32 * 1024 * 1024 + 1)
        except HTTPError as exc:
            exc.close()
            if delay is None or exc.code not in {408, 429, 500, 502, 503, 504}:
                raise
            wait = exc.headers.get("Retry-After", "")
            if wait.isdecimal():
                if len(wait) > 2 or int(wait) > 60:
                    raise
                delay = max(delay, int(wait))
            time.sleep(delay)


def jar(item, repository, fetch):
    relative = item["jar"]
    path = JARS["artifact"](repository, relative)
    if not path.exists():
        if not fetch:
            raise SystemExit(f"Missing {relative}. Use --fetch first.")
        content = download(relative)
        if len(content) > 32 * JARS["MIB"] or sha256(content).hexdigest() != item["sha256"]:
            raise ValueError(f"Download digest mismatch: {relative}")
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as out:
                temporary = Path(out.name)
                out.write(content)
            JARS["verify"](temporary, item["sha256"])
            temporary.replace(path)
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
    else:
        JARS["verify"](path, item["sha256"])
    return str(path)


def dependency(item):
    *group, name, version, filename = item["jar"].split("/")
    classifier = filename.removesuffix(".jar").removeprefix(name + "-" + version)
    return {"name": ".".join(group) + ":" + name + classifier, "version": version,
            "license": item["declaredLicences"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=os.environ.get(
        "COMPARISON_CACHE", "/workspace/bridge-comparison-cache"))
    parser.add_argument("--m2", type=Path, help="Optional local Maven repository")
    parser.add_argument("--fetch", action="store_true", help="Populate the dependency cache and exit")
    args = parser.parse_args()
    cache = args.cache.resolve()
    repo = (args.m2 or cache / "java-m2").resolve()
    if cache.is_relative_to(ROOT) or repo.is_relative_to(ROOT):
        parser.error("Use a cache outside the repository")
    with LOCK.open(encoding="utf-8") as stream:
        entries = list(csv.DictReader(stream, delimiter="\t"))
    with ThreadPoolExecutor(max_workers=4) as pool:
        jars = list(pool.map(lambda item: jar(item, repo, args.fetch), entries))
    if args.fetch:
        print(f"Verified {len(jars)} JARs")
        return
    with tempfile.TemporaryDirectory() as classes:
        subprocess.run(["java", "-m", "jdk.compiler/com.sun.tools.javac.Main",
                        "-proc:none", "-d", classes, "-cp", os.pathsep.join(jars),
                        SOURCE / "Probe.java"], check=True, timeout=60)
        result = subprocess.run(["java", "-Xmx512m", "-Djavax.xml.accessExternalDTD=",
                                 "-Djavax.xml.accessExternalSchema=", "-Djdk.xml.maxElementDepth=128",
                                 "-cp", os.pathsep.join([classes, *jars]), "Probe",
                                 ROOT / "comparison/fixtures/manifest.json", cache / "cases", LOCK],
                                check=True, timeout=60, stdout=subprocess.PIPE)
    report = json.loads(result.stdout)
    report["dependencies"] = [dependency(item) for item in entries]
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    try:
        main()
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        raise SystemExit(f"Java comparison failed: {type(exc).__name__}") from None
