#!/usr/bin/env python3
"""Reproduce synthetic conversion envelopes and a human report. No public models or network IO."""
import argparse
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--m2', type=Path, default=os.environ.get('BRIDGE_M2', ROOT / '.cache/m2'))
parser.add_argument('--write', action='store_true')
args = parser.parse_args()
core = ['python3', str(ROOT / 'scripts/core.py'), '--m2', str(args.m2)]
subprocess.run([*core, 'build'], check=True, cwd=ROOT, timeout=100)
cp = subprocess.check_output([*core, 'classpath'], cwd=ROOT, text=True).strip()
java = ['java', '-Xmx256m', '-cp', str(ROOT / '.cache/core/classes') + os.pathsep + cp, 'org.openehr.bridge.Main']
cases = [
    ('examples/poc/template.json', 'extended', 'generated-simple.json'),
    ('examples/conversion/measurements.json', 'extended', 'generated-measurements.json'),
    ('examples/conversion/measurements.json', 'strict', 'generated-strict.json'),
]
for source, mode, name in cases:
    result = subprocess.run([*java, 'convert', source, mode, '2026-12-18'], cwd=ROOT, capture_output=True, timeout=90)
    if result.returncode != (3 if mode == 'strict' else 0):
        raise SystemExit('Conversion fixture failed')
    target = ROOT / 'examples/conversion' / name
    if args.write:
        target.write_bytes(result.stdout)
    elif not target.exists() or target.read_bytes() != result.stdout:
        raise SystemExit('Conversion fixture differs: ' + name)
    subprocess.run([*java, 'validate-conversion', source, str(target)], check=True, cwd=ROOT,
                   stdout=subprocess.DEVNULL, timeout=90)
report = subprocess.check_output([*java, 'explain', 'examples/conversion/measurements.json',
    'examples/conversion/generated-measurements.json'], cwd=ROOT, timeout=90)
target = ROOT / 'examples/conversion/generated-measurements.md'
if args.write:
    target.write_bytes(report)
elif not target.exists() or target.read_bytes() != report:
    raise SystemExit('Human conversion report differs')
print('Three synthetic conversion envelopes and the human report reproduced and replay-verified.')
