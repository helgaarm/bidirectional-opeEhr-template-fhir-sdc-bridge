"""Populate a new external comparison cache from fixed openEHR ITS-XML release commits."""
import argparse
from hashlib import sha256
import os
from pathlib import Path
import runpy
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
REVIEW = runpy.run_path(str(ROOT / "validation/readiness/rights/models/check.py"))
OPT = ("Template", "Archetype", "OpenehrProfile", "BaseTypes", "Resource")
RM = ("Composition", "Content", "Structure")
LIMIT = 2_000_000


def plan(scope):
    # The reviewed inventory checks every existing schema lock. No URL from a model is used.
    if scope not in ("opt", "instances", "formats"):
        raise ValueError("scope")
    assets = REVIEW["check"]()["assets"]
    result = {}
    for stem in OPT + (RM if scope == "instances" else ()):
        name = stem + ".xsd"
        key = "v1/" + name
        result[key] = (REVIEW["V1"] + "components/ALL/" + name, assets[key]["sha256"])
    if scope == "formats":
        key = REVIEW["OET"]
        result[key] = (REVIEW["V2"] + "components/OET/Release-1.0.1/CompositionTemplate.xsd",
                       assets[key]["sha256"])
    return result


def prepare(cache, scope):
    if not cache.is_absolute() or cache.resolve() != cache or cache.is_relative_to(ROOT) or os.path.lexists(cache):
        raise ValueError("new external cache required")
    verified = {}
    for key, (url, expected) in plan(scope).items():
        raw = subprocess.check_output(["curl", "-qfsS", "--proto", "=https", "--max-redirs", "0",
                                       "--connect-timeout", "10", "--max-time", "30", "--max-filesize", str(LIMIT),
                                       "--retry", "2", url], timeout=100)
        if not 0 < len(raw) <= LIMIT or sha256(raw).hexdigest() != expected:
            raise ValueError("schema digest")
        verified[key] = raw
    # Check the entire set before writing. Existing readers rehash each schema before use.
    cache.mkdir(mode=0o700)
    (cache / "v1").mkdir(mode=0o700)
    for key, data in verified.items():
        with (cache / key).open("xb") as stream:
            stream.write(data)
    return len(verified)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("scope", choices=("opt", "instances", "formats"))
    args = parser.parse_args()
    os.umask(0o077)
    try:
        total = prepare(Path(os.environ["COMPARISON_CACHE"]), args.scope)
    except (KeyError, OSError, ValueError, subprocess.SubprocessError):
        sys.exit("Cannot prepare the locked XML schemas. Check the external cache and release pins.")
    print(f"Verified {total} openEHR schemas against the original SHA-256 locks.")
