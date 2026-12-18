#!/usr/bin/env python3
"""Build and invoke the Java reference library with a checksum-locked classpath."""
import argparse
import hashlib
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--m2', type=Path, default=ROOT / '.cache/m2')
parser.add_argument('--fetch', action='store_true', help='Acquire only missing pinned Maven Central JARs')
parser.add_argument('command', choices=['build', 'test', 'validate', 'assess', 'classpath', 'inspect', 'convert', 'validate-conversion', 'explain'])
parser.add_argument('arguments', nargs='*')
args = parser.parse_args()
paths = []
for line in (ROOT / 'core/dependencies.sha256').read_text().splitlines():
    digest, relative = line.split()
    path = args.m2.resolve() / relative
    if not path.exists():
        if not args.fetch:
            sys.exit('Missing locked dependency; use --fetch during acquisition or supply --m2 cache')
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix('.download')
        try:
            subprocess.run(['curl', '-qfsSL', '--proto', '=https', '--proto-redir', '=https',
                            '--max-time', '120', 'https://repo.maven.apache.org/maven2/' + relative,
                            '-o', str(temporary)], check=True, timeout=125)
            if hashlib.sha256(temporary.read_bytes()).hexdigest() != digest:
                sys.exit('Dependency checksum mismatch')
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)
    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        sys.exit('Dependency checksum mismatch')
    paths.append(str(path))
classpath = os.pathsep.join(paths)
if args.command == 'classpath':
    print(classpath)
    sys.exit(0)
build = ROOT / '.cache/core/classes'
build.mkdir(parents=True, exist_ok=True)
sources = sorted((ROOT / 'core/src/main/java').rglob('*.java'))
if args.command == 'test':
    sources += sorted((ROOT / 'core/src/test/java').rglob('*.java'))
subprocess.run(['java', '-m', 'jdk.compiler/com.sun.tools.javac.Main', '-source', '21', '-target', '21',
                '-encoding', 'UTF-8', '-cp', classpath, '-d', str(build), *map(str, sources)],
               check=True, cwd=ROOT, timeout=90)
if args.command != 'build':
    options = [] if args.command == 'test' else [args.command, *args.arguments]
    mains = ['org.openehr.bridge.ContractTests', 'org.openehr.bridge.ConversionTests'] if args.command == 'test' else ['org.openehr.bridge.Main']
    for main in mains:
        run = subprocess.run(['java', '-Xmx256m', '-cp', str(build) + os.pathsep + classpath,
                              main, *options], cwd=ROOT, timeout=90)
        if run.returncode:
            sys.exit(run.returncode)
