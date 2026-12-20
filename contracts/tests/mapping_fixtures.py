"""Build transport-only cases in a temporary directory. These are not admitted plans or run results."""
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "examples/data/measurements"


def digest(content):
    return hashlib.sha256(content.encode("utf8")).hexdigest()


def fixtures():
    raw = (ROOT / "examples/workbench-mapping/measurements-package.json").read_bytes().decode("utf8")
    package = json.loads(raw)
    revision = json.loads(next(d["content"] for d in package["documents"] if d["id"] == package["revisionRef"]["id"]))
    route = revision["routes"][0]
    base = dict(schemaVersion="1.0.0", routeId=route["id"], direction=route["direction"],
                mode="synthetic-only", date="2024-02-29")
    control = "TRANSPORT_CHECK_ONLY"
    assessment = dict(executionStatus="blocked", blockers=[control], requiredContextKeys=[],
                      coverage=dict(selected=0, excluded=0, proposed=0, uncovered=len(route["bindings"])))
    plan = dict(**base, id="transport-test", mappingRevisionLock=package["revisionRef"],
                modelLocks=[m["documentRef"] for m in revision["models"]],
                ruleLocks=[route["bindings"][0]["parametersRef"]], implementationRef=route["implementationRef"],
                contextContractRef="instance-context", inputConstraints=["composition"], outputContracts=["response"],
                lossPolicy="test-only", assessment=assessment)
    test = dict(kind="test", id="transport-check", subjectLock=package["revisionRef"],
                direction=base["direction"], routeId=route["id"],
                planLock=dict(id=plan["id"], sha256=digest(json.dumps(plan))), caseIds=["measurement"],
                checks=[dict(id="independent", status="not-run")])
    for key, name in (("fixtureLocks", "composition"), ("contextLocks", "context")):
        test[key] = [dict(id=name, sha256=digest((DATA / (name + ".json")).read_bytes().decode("utf8")))]
    report = dict(status="blocked", blockers=[control], clinicalApproval=False,
                  operationOutcome=json.loads((ROOT / "contracts/conversion-warning.json").read_bytes()))
    # Equal output bytes still have distinct output IDs.
    content = (DATA / "response.json").read_bytes().decode("utf8")
    outputs = [dict(outputId=key, alias="q", format="response", content=content,
                    sha256=digest(content)) for key in ("first", "second")]
    return {"package": package, "revision": revision, "plan": plan, "evidence": test,
            "request": dict(**base, workspace=raw),
            "result": dict(schemaVersion="1.0.0", operation="mapping-run", report=report),
            "target": dict(schemaVersion="1.0.0", kind="workbench-mapping-target", outputs=outputs)}


if __name__ == "__main__":
    for kind, value in fixtures().items():
        directory = Path(sys.argv[1]) / ("mapping-" + kind)
        directory.mkdir()
        (directory / "shape.json").write_text(json.dumps(value), encoding="utf8")
