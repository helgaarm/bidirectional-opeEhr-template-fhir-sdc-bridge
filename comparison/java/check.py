"""Check the observed Java baseline, including known failure modes, against the separate oracle."""
import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path
import runpy

HERE = Path(__file__).resolve().parent
MANIFEST = (HERE.parent / "fixtures/manifest.json").read_bytes()
# comparison/results/java.json at 0038b74fb0364858ad98e4e394d8eaf59e0b0a88
MILESTONE1_SHA256 = "fca005953e95b9150444ec42246c1e2391f52c64c7d83d6bd058af8e87d5dfd8"
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("report", type=Path, nargs="?", help="Current replay (defaults to the recorded result)")
parser.add_argument("--milestone1", type=Path, help="Compare outcomes with the original Java result")
args = parser.parse_args()
baseline = json.loads((HERE.parent / "results/java.json").read_bytes())
data = json.loads(args.report.read_bytes()) if args.report else baseline


def require(condition, message):
    if not condition:
        raise SystemExit(f"Java comparison drift: {message}")


def observations(report):
    cases = [{k: v for k, v in case.items() if k != "elapsedMs"} for case in report["cases"]]
    # Comparing serialized forms keeps JSON booleans distinct from integer 0 and 1.
    return json.dumps(cases, sort_keys=True, allow_nan=False)


if args.milestone1:
    original = args.milestone1.read_bytes()
    require(sha256(original).hexdigest() == MILESTONE1_SHA256, "Milestone 1 result digest")
    historical = json.loads(original)
    for key in ("runner", "version", "sourceRevision", "fixtureManifestSha256", "hapiR4Serialization"):
        require(data[key] == historical[key], f"Milestone 1 {key}")
    require(observations(data) == observations(historical), "Milestone 1 observations")


require(data["fixtureManifestSha256"] == sha256(MANIFEST).hexdigest(), "manifest")
lock = HERE / "runtime.tsv"
dependency = runpy.run_path(str(HERE.parents[1] / "scripts/comparison-java.py"))["dependency"]
with lock.open(encoding="utf-8") as source:
    dependencies = [dependency(row) for row in csv.DictReader(source, delimiter="\t")]
require(data["runtimeLockSha256"] == baseline["runtimeLockSha256"] == sha256(lock.read_bytes()).hexdigest(),
        "JAR lock")
require(data["dependencies"] == baseline["dependencies"] == dependencies, "ordered JARs and licences")
for key in ("runner", "version", "sourceRevision"):
    require(data[key] == baseline[key], key)
for key, checks in (("hapiR4Serialization", {"decimalToken12_30", "booleanFalse"}),
                    ("readerCompatibility", {"archieIsoDate", "traceStateEqualsGuavaMap"})):
    for report in (data, baseline):
        require(set(report[key]) == checks and all(report[key][flag] is True for flag in checks), key)
expected = json.loads(MANIFEST)["cases"]
require(len(expected) == len(data["cases"]) == len(baseline["cases"]), "case count")
for fixture, entry, saved in zip(expected, data["cases"], baseline["cases"]):
    case = fixture["id"]
    require(entry["id"] == case and entry["inputSha256"] == fixture["sha256"], case)
    for field in ("guard", "native", "xmlBeansValidation", "observed", "webTemplate", "limitations"):
        require(entry[field] == saved[field], f"{case} {field}")
    oracle = fixture["expect"]
    projection = entry["webTemplate"]
    if oracle["xsd"] != "valid":
        require(projection["status"] == "not-run" and not entry["observed"]["nodes"], case)
        if case == "10-doctype":
            require(entry["guard"]["status"] == "rejected" and entry["native"]["status"] == "not-run", case)
        else:
            require(entry["native"]["status"] == "rejected" or entry["xmlBeansValidation"] == "invalid", case)
        continue
    require(entry["native"]["status"] == "accepted" and entry["xmlBeansValidation"] == "valid", case)
    for key in ("templateId", "rootRmType", "nodes"):
        require(entry["observed"][key] == oracle[key], f"{case} source {key}")
    if case == "12-no-description":
        require(projection == {"status": "error", "diagnostic": "NullPointerException"}, case)
        continue
    require(projection["status"] == "accepted" and projection["version"] == "2.3", case)
    require(len(projection["nodes"]) == len(oracle["nodes"]), f"{case} projected node count")
    for target, actual in zip(oracle["nodes"], projection["nodes"]):
        for key in ("path", "rmType", "min", "max", "units", "codes"):
            if key in target:
                require(actual.get(key) == target[key], f"{case} projection {target['path']} {key}")
print("Java observations match the recorded baseline and bounded source oracle, including known failures.")
