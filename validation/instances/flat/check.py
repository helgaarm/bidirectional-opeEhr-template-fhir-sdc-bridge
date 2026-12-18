#!/usr/bin/env python3
"""Replay both synthetic FLAT pairs and exercise refusal controls, offline."""
import argparse
from copy import deepcopy
import os
from pathlib import Path
import runpy

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SDK = runpy.run_path(str(HERE.parent / "openehr/validate.py"))
ADAPTER = runpy.run_path(str(HERE / "adapter.py"))
load, dump = ADAPTER["load"], ADAPTER["dump"]
to_flat, from_flat = ADAPTER["to_flat"], ADAPTER["from_flat"]


def refused(name, operation, *args):
    try:
        operation(*args)
    except ValueError:
        return
    raise SystemExit("Unexpected FLAT acceptance for " + name)


def controls(jars, opt, flat, header, composition):
    root = "measurement_notes/"
    group = root + "questionnaire_responses/one_reading:0/"
    height = group + "height_in_centimetres"
    raw = dump(flat)
    if b"171.20" not in raw or flat[group + "step_count"] != 0:
        raise SystemExit("Expected the reviewed synthetic measurement fixture")
    # Change the second answer within the first group only. Supply an empty
    # header, so no copy of the original answers can influence decoding.
    altered = dict(flat)
    altered[group + "notes_on_the_reading:1"] = "Synthetic note Æ"
    expected = deepcopy(composition)
    first = expected["content"][0]["data"]["items"][0]
    first["items"][3]["value"]["value"] = "Synthetic note Æ"
    # Also check that the SDK's UTC spelling does not alter an explicit offset.
    utc_header = deepcopy(header)
    stamp = "2026-12-18T10:00:00+00:00"
    utc_header["context"]["start_time"]["value"] = stamp
    expected["context"]["start_time"]["value"] = stamp
    altered[root + "context/start_time"] = stamp
    if dump(from_flat(jars, opt, dump(altered), utc_header)) != dump(expected):
        raise SystemExit("Misplaced edited answer")

    for name, payload in (
        ("extra field", dump({**flat, root + "unsupported": "synthetic"})),
        ("missing mandatory value", dump({k: v for k, v in flat.items() if not k.startswith(height)})),
        ("context conflict", dump({**flat, root + "context/setting|value": "different"})),
        ("absent event time", dump({k: v for k, v in flat.items() if not k.endswith("/start_time")})),
        ("coerced count", dump({**flat, group + "step_count": False})),
        ("negative count", dump({**flat, group + "step_count": -1})),
        ("raw branch", dump({**flat, group + "_raw": "{}"})),
        ("SDK default", dump({**flat, "ctx/time": "now"})),
        ("changed unit", dump({**flat, height + "|unit": "m"})),
        ("zero height", raw.replace(b"171.20", b"0.00")),
        ("missing precision", dump({k: v for k, v in flat.items() if not k.endswith("|precision")})),
        ("changed scale", raw.replace(b"171.20", b"171.2")),
        ("extra precision", raw.replace(b"171.20", b"171.200000000000001")),
        ("duplicate key", raw[:-1] + b', "measurement_notes/territory|code":"NO"}'),
        ("missing group index", raw.replace(b"one_reading:1/", b"one_reading:2/")),
        ("missing answer index", raw.replace(b"notes_on_the_reading:1", b"notes_on_the_reading:2")),
        ("oversized index", raw.replace(b"one_reading:1/", b"one_reading:2147483647/")),
        ("nonfinite", raw.replace(b"171.20", b"NaN")),
        ("scientific notation", raw.replace(b"171.20", b"1.7120e2")),
        ("nested array", dump({**flat, group + "step_count": [0]})),
    ):
        refused(name, from_flat, jars, opt, payload, header)

    refused("unreviewed OPT", from_flat, jars, opt + b" ", raw, header)
    refused("answers in header", from_flat, jars, opt, raw, composition)
    changed = deepcopy(header)
    changed["archetype_details"]["template_id"]["value"] = "other.v0"
    refused("template mismatch", from_flat, jars, opt, raw, changed)
    invalid = deepcopy(composition)
    invalid["content"][0]["subject"]["_type"] = "unsupported"
    refused("untrusted discriminator", to_flat, jars, opt, dump(invalid))
    refused("unsupported RM field", to_flat, jars, opt, dump({**composition, "unknown": "value"}))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cache", type=Path, default=os.environ.get("COMPARISON_CACHE", ROOT.parent / "bridge-comparison-cache"))
    jars = SDK["classpath"](cli.parse_args().cache, False)
    for name, (path, _, _) in SDK["FIXTURES"].items():
        folder = ROOT / "examples/data" / name
        opt = load((ROOT / "examples" / path).read_bytes())["opt"]["xml"].encode()
        composition = (folder / "composition.json").read_bytes()
        flat = (folder / "flat.json").read_bytes()
        header = load(composition)
        del header["content"][0]["data"]["items"]
        if dump(to_flat(jars, opt, composition)) != dump(load(flat)):
            raise SystemExit("Unexpected FLAT projection")
        if dump(from_flat(jars, opt, flat, header)) != dump(load(composition)):
            raise SystemExit("Unexpected FLAT expansion")
        if name == "measurements":
            controls(jars, opt, load(flat), header, load(composition))
    print("Verified both FLAT pairs and refusal controls with the locked SDK.")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, TypeError, LookupError):
        raise SystemExit("FLAT checks failed. Check the synthetic pairs and SDK cache.") from None
