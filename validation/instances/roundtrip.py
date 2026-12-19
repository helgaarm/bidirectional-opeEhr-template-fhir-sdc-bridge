#!/usr/bin/env python3
"""Exercise all cross-standard transports from two synthetic pairs with independent input bytes."""
import argparse
import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CLI = runpy.run_path(str(ROOT / "scripts/data.py"))
dump, parse, digest = (CLI[key] for key in ("dump", "parse", "digest"))
DATE = "2026-12-18"


def require(condition, key):
    if not condition:
        raise SystemExit("Instance comparison failed: " + key)


def matches(fmt, left, right):
    if fmt.endswith("-xml"):
        return left == right
    return dump(parse(left)) == dump(parse(right))


def original(folder, fmt):
    return (folder / (fmt.replace("-xml", ".xml") if fmt.endswith("-xml") else fmt + ".json")).read_bytes()


def compare(path, data, write):
    if write:
        path.write_bytes(data)
    require(path.read_bytes() == data, path.name)


def matrix(runtime, case, write):
    folder = ROOT / "examples/data" / case
    context = (folder / "context.json").read_bytes()
    forms = {fmt: original(folder, fmt) for fmt in CLI["FHIR"] + CLI["EHR"]}
    expected = (5, 3, 1) if case == "medicines" else (6, 2, 1)
    for fhir in CLI["FHIR"]:
        for ehr in CLI["EHR"]:
            # Choose both starting standards. Include a second pass through real target bytes.
            sides = [(fhir, ehr)]
            if fhir == "response" and ehr == "composition":
                sides.append((ehr, fhir))
            for src, dst in sides:
                raw = forms[src]
                first, converted = runtime.convert(case, src, dst, context, DATE, raw)
                require(matches(dst, converted, forms[dst]), "target")
                second, returned = runtime.convert(case, dst, src, context, DATE, converted)
                require(matches(src, raw, returned), "returned")
                require(first["trace"] == second["trace"], "trace")
                for result in [first, second]:
                    counts = result["report"]["coverage"]
                    require(tuple(counts[k] for k in ("answers", "groups", "missingOptional")) == expected, "coverage")
                    require(counts["semantic"] == "not-assessed", "overclaim")
                if src == "response" and dst == "composition":
                    compare(folder / "review.md", CLI["explain"](first), write)
                    compare(folder / "result.json", dump(first), write)
                    require(matches("response", returned, (folder / "returned.json").read_bytes()), "validator input")
                print(f"{case} {src} -> {dst} -> {src} matched", flush=True)
                yield {"case": case, "from": src, "via": dst, "sourceSha256": digest(raw),
                       "targetSha256": digest(converted), "returnedSha256": digest(returned),
                       "sourceBytesEqual": raw == returned, "normalizedValuesAndStructure": "matched",
                       "compared": "literal-xml" if src.endswith("-xml") else "ordered-arrays-and-scaled-json",
                       "traceSha256": digest(dump(first["trace"])), "contextSha256": digest(context),
                       "mappingSha256": first["report"]["mapping"]["sha256"], "answers": expected[0],
                       "groups": expected[1], "missingOptional": expected[2], "behaviour": "not-assessed",
                       "clinicalEquivalence": "not-assessed", "sourceReconstruction": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        runtime = CLI["Runtime"](tmp)
        rows = [row for case in CLI["CASES"] for row in matrix(runtime, case, args.write)]
        require(len(rows) == 14, "matrix")
        compare(HERE / "roundtrip.json", (json.dumps(rows, indent=2) + "\n").encode(), args.write)
        print(f"{len(rows)} trips. {sum(row['sourceBytesEqual'] for row in rows)} byte-identical results.")
