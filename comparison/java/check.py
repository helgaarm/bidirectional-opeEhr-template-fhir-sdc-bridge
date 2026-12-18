"""Check the observed Java baseline, including known failure modes, against the separate oracle."""
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
MANIFEST = (HERE.parent / "fixtures/manifest.json").read_bytes()
baseline = json.loads((HERE.parent / "results/java.json").read_bytes())
data = json.loads(Path(sys.argv[1]).read_bytes()) if len(sys.argv) > 1 else baseline


def require(condition, message):
    if not condition:
        raise SystemExit(f"Java comparison drift: {message}")


require(data["fixtureManifestSha256"] == sha256(MANIFEST).hexdigest(), "manifest")
require(data["runtimeLockSha256"] == sha256((HERE / "runtime.tsv").read_bytes()).hexdigest(), "JAR lock")
for key in ("runner", "version", "sourceRevision", "dependencies"):
    require(data[key] == baseline[key], key)
require(data["hapiR4Serialization"] == {"decimalToken12_30": True, "booleanFalse": True}, "R4 scalars")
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
