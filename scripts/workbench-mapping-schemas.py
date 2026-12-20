"""Generate local, closed Draft 2020-12 schemas for mapping workspaces and synthetic runs."""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VERSION = "1.0.0"


def ref(name):
    return {"$ref": "#/$defs/" + name}


def record(required, /, **fields):
    return {"type": "object", "additionalProperties": False,
            "required": required.split(), "properties": fields}


def text(size=256):
    return {"type": "string", "minLength": 1, "maxLength": size}


def fixed(value):
    return {"type": "string", "const": value}


def options(*values):
    return {"type": "string", "enum": list(values)}


def array(items, maximum, minimum=0, unique=False):
    result = {"type": "array", "items": items, "minItems": minimum, "maxItems": maximum}
    if unique:
        result["uniqueItems"] = True
    return result


def when(key, value, **guard):
    return {"if": {"required": [key], "properties": {key: {"const": value}}}, "then": guard}


def present(key, **guard):
    return {"if": {"required": [key]}, "then": guard}


def schema(name, title, description, root, **definitions):
    return {"$schema": "https://json-schema.org/draft/2020-12/schema",
            "$id": f"urn:openehr-fhir-bridge:workbench-mapping-{name}:{VERSION}",
            "title": title, "description": description, **root, "$defs": definitions}


# Raw strings retain original whitespace, offsets and numeric spelling. The transport and
# individual readers also enforce byte limits, which maxLength alone cannot express.
V = fixed(VERSION)
MODE = fixed("synthetic-only")
DATE = {**text(10), "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$(?![\s\S])"}
DIRECTION = options("forward", "reverse")
ID = {**text(128), "pattern": r"^[A-Za-z0-9][A-Za-z0-9_.-]*$(?![\s\S])"}
HASH = {**text(64), "pattern": r"^[0-9a-f]{64}$(?![\s\S])"}
BOOL = {"type": "boolean"}
LOCK = ref("MappingLock")
LOCK_DEF = record("id sha256", id=ID, sha256=HASH, version=text(128))
IMPLEMENTATION = record("id version policy", id=ID, version=text(128), policy=ID)
GRAPH = options("clinical", "form")
STATUS = options("review", "blocked")
CHECK = options("passed", "failed", "unavailable", "not-run")
RAW = text(1024 * 1024)
ENVELOPE = text(6 * 1024 * 1024)
IDENTIFIERS = array(ID, 8, unique=True)


def package():
    doc = record("id mediaType content sha256", id=ID, mediaType=options("application/json", "application/xml"),
                 content=ENVELOPE, sha256=HASH)
    root = record("schemaVersion kind editingState revisionRef documents evidenceRefs", schemaVersion=V,
                  kind=fixed("workbench-mapping-package"), editingState=options("draft", "frozen"),
                  revisionRef=LOCK, documents=array(ref("ArtifactDocument"), 256, 1),
                  evidenceRefs=array(LOCK, 128, unique=True))
    return schema("package", "MappingWorkspacePackage",
                  "Definition documents only. Verify digests and resolve references before use. "
                  "Evidence belongs outside the revision and never authorizes execution.",
                  root, MappingLock=LOCK_DEF, ArtifactDocument=doc)


def revision():
    model = record("alias kind documentRef format formatVersion derivation dependencyRefs",
                   alias=ID, kind=options("template", "questionnaire"), documentRef=LOCK,
                   format=options("opt", "wt", "fhir"), formatVersion=text(128),
                   derivation=options("imported-definition", "generated-definition", "instance-observed"),
                   dependencyRefs=array(LOCK, 128, unique=True), identity=text(1024), businessVersion=text(128),
                   canonical=text(1024), rmVersion=text(128), profileLocks=array(LOCK, 128, unique=True),
                   neutralModelRef=LOCK)
    model["allOf"] = [
        when("kind", "questionnaire", properties={"format": fixed("fhir")}),
        when("kind", "template", properties={"format": options("opt", "wt")})]
    endpoint = record("modelAlias graphKind nodeId", modelAlias=ID, graphKind=GRAPH, nodeId=text(4096),
                      sourceLocator=text(4096), linkId=text(255), scopeId=text(256))
    scope = record("sourceEndpointRefs targetEndpointRefs excludedEndpointRefs",
                   sourceEndpointRefs=array(ref("EndpointRef"), 4096),
                   targetEndpointRefs=array(ref("EndpointRef"), 4096),
                   excludedEndpointRefs=array(ref("EndpointRef"), 4096))
    binding = record("id sourceEndpoints targetEndpoints property disposition", id=ID,
                     sourceEndpoints=array(ref("EndpointRef"), 512, 1), targetEndpoints=array(ref("EndpointRef"), 512),
                     property=text(), disposition=options("proposed", "selected", "excluded"),
                     existingBindingRef=ref("MappingMemberRef"), registryRuleRef=ref("MappingMemberRef"),
                     implementationRef=ref("ImplementationRef"), parametersRef=LOCK, rationale=text(2048))
    binding["allOf"] = [when("disposition", "excluded", required=["rationale"]),
                        *[when("disposition", state, properties={"targetEndpoints": {"minItems": 1}})
                          for state in ("selected", "proposed")]]
    context = record("key type scopeId sourceKind required", key=ID, type=ID, scopeId=text(),
                     sourceKind=options("record", "execution-context"), required=BOOL,
                     sourceEndpointRef=ref("EndpointRef"), parameter=ID)
    context["allOf"] = [
        when("sourceKind", "record", required=["sourceEndpointRef"], properties={"parameter": False}),
        when("sourceKind", "execution-context", required=["parameter"], properties={"sourceEndpointRef": False})]
    assembly = record("mode groupKeys orderPolicy missingPolicy conflictPolicy outputCardinality",
                      mode=options("one-to-one", "split", "merge", "many-to-many"),
                      groupKeys=array(ID, 64, unique=True), orderPolicy=ID, missingPolicy=ID,
                      conflictPolicy=ID, outputCardinality=text())
    route = record("id direction sourceAliases targetAliases scope bindings contextRequirements assembly",
                   id=ID, direction=DIRECTION, sourceAliases=IDENTIFIERS, targetAliases=IDENTIFIERS,
                   scope=ref("ScopeDeclaration"), bindings=array(ref("BindingUse"), 512),
                   contextRequirements=array(ref("MappingContextRequirement"), 128),
                   assembly=ref("AssemblySpec"), pairedRouteId=ID, implementationRef=ref("ImplementationRef"))
    root = record("id version title usage requestedDirections models routes", id=ID, version=text(128),
                  title=text(512), usage=fixed("synthetic-review"), requestedDirections=array(DIRECTION, 2, unique=True),
                  models=array(ref("ModelRef"), 16), routes=array(ref("MappingRoute"), 16),
                  description=text(4096), previousRevisionLock=LOCK)
    return schema("revision", "MappingSetRevision",
                  "Exact revision bytes are hashed independently. Drafts may contain unfinished routes. "
                  "Check model locks, endpoint ancestry, coverage and writer conflicts with the core.",
                  root, MappingLock=LOCK_DEF, ModelRef=model, MappingRoute=route, ImplementationRef=IMPLEMENTATION,
                  EndpointRef=endpoint, ScopeDeclaration=scope, BindingUse=binding,
                  MappingMemberRef=record("documentRef id", documentRef=LOCK, id=ID),
                  MappingContextRequirement=context, AssemblySpec=assembly)


def evidence():
    # Each variant has a disjoint set of entries, even when carried in the same transport type.
    variants = {
        "review": dict(id=ID, scope=text(1024), decisionDocumentRef=LOCK, receiptRef=LOCK),
        "retirement": dict(scope=text(1024), reason=text(2048), evidenceRef=LOCK),
        "test": dict(id=ID, planLock=LOCK, caseIds=array(ID, 256, 1, True),
                     checks=array(ref("MappingEvidenceCheck"), 512, 1),
                     fixtureLocks=array(LOCK, 256, 1), contextLocks=array(LOCK, 256, 1)),
    }
    fields = {k: v for shape in variants.values() for k, v in shape.items()}
    root = record("kind subjectLock routeId direction", kind=options(*variants), subjectLock=LOCK, routeId=ID,
                  direction=DIRECTION, **fields)
    root["allOf"] = [when("kind", kind, required=list(shape),
                          properties={k: False for k in fields if k not in shape})
                     for kind, shape in variants.items()]
    return schema("evidence", "MappingEvidence",
                  "Independent review, retirement or test evidence. Fixture and context locks do not carry answers.",
                  root, MappingLock=LOCK_DEF, MappingEvidenceCheck=record("id status", id=ID, status=CHECK))


def request():
    batch = record("inputId eventId alias input context", inputId=ID, eventId=ID, alias=ID, input=RAW,
                   context=RAW, returnContext=RAW)
    root = record("schemaVersion workspace routeId direction date mode", schemaVersion=V, workspace=ENVELOPE,
                  routeId=ID, direction=DIRECTION, date=DATE, mode=MODE, plan=RAW, input=RAW, context=RAW,
                  returnPlan=RAW, returnContext=RAW, inputs=array(ref("MappingInput"), 256, 1))
    root["allOf"] = [
        present("inputs", required=["plan"], properties={"input": False, "context": False, "returnContext": False}),
        present("input", required=["plan", "context"]), present("context", required=["input"]),
        present("returnPlan", required=["plan"]), present("returnContext", required=["input", "returnPlan"])]
    return schema("request", "MappingRequest",
                  "Exact package and optional exact plan strings. Only the outer command selects an operation. "
                  "Check its permitted input fields and independently reproduce supplied plans before running.",
                  root, MappingInput=batch)


def assessment():
    count = {"type": "integer", "minimum": 0, "maximum": 65536}
    summary = record("executionStatus blockers requiredContextKeys coverage",
                     executionStatus=options("ready", "blocked", "unavailable"), blockers=array(text(), 1024),
                     requiredContextKeys=array(ID, 128, unique=True), coverage=ref("MappingCoverage"))
    summary["allOf"] = [
        when("executionStatus", "ready", properties={"blockers": {"maxItems": 0}}),
        *[when("executionStatus", status, properties={"blockers": {"minItems": 1}})
          for status in ("blocked", "unavailable")]]
    return dict(MappingAssessment=summary, MappingCoverage=record(
        "selected excluded proposed uncovered", selected=count, excluded=count, proposed=count, uncovered=count))


def plan():
    root = record("schemaVersion id mappingRevisionLock routeId direction modelLocks ruleLocks implementationRef "
                  "contextContractRef inputConstraints outputContracts lossPolicy date mode assessment",
                  schemaVersion=V, id=ID, mappingRevisionLock=LOCK, routeId=ID, direction=DIRECTION,
                  modelLocks=array(LOCK, 16, 2), ruleLocks=array(LOCK, 512), implementationRef=ref("ImplementationRef"),
                  contextContractRef=text(512), inputConstraints=array(text(1024), 512),
                  outputContracts=array(text(1024), 512, 1), lossPolicy=text(512), date=DATE,
                  mode=MODE, assessment=ref("MappingAssessment"))
    return schema("plan", "MappingPlan",
                  "One reproducible directional plan. A matching shape is not execution authority.",
                  root, MappingLock=LOCK_DEF, ImplementationRef=IMPLEMENTATION, **assessment())


def target():
    output = record("outputId alias format content sha256", outputId=ID, alias=ID, format=ID, content=RAW, sha256=HASH)
    root = record("schemaVersion kind outputs", schemaVersion=V, kind=fixed("workbench-mapping-target"),
                  outputs=array(ref("MappingTarget"), 256, 2))
    return schema("target", "MappingTargetPackage",
                  "Multiple synthetic targets. Each output ID and digest must match its receipt.",
                  root, MappingTarget=output)


def result():
    warning = json.loads((ROOT / "contracts/conversion-warning.json").read_text(encoding="utf8"))
    issue = warning["issue"][0]
    detail = issue["details"]
    code = detail["coding"][0]
    notice = {
        "MappingNotice": record("resourceType issue", resourceType=fixed(warning["resourceType"]),
                                issue=array(ref("MappingNoticeIssue"), 1, 1)),
        "MappingNoticeIssue": record("severity code details", severity=fixed(issue["severity"]),
                                     code=fixed(issue["code"]), details=ref("MappingNoticeDetails")),
        "MappingNoticeDetails": record("coding text", coding=array(ref("MappingNoticeCoding"), 1, 1),
                                       text=fixed(detail["text"])),
        "MappingNoticeCoding": record("system version code", **{key: fixed(value) for key, value in code.items()}),
    }
    report = record("status blockers clinicalApproval", status=STATUS, blockers=array(text(), 1024),
                    clinicalApproval={"type": "boolean", "const": False}, operationOutcome=ref("MappingNotice"))
    report["allOf"] = [
        when("status", "review", properties={"blockers": {"maxItems": 0}}),
        when("status", "blocked", properties={"blockers": {"minItems": 1}})]
    node = record("nodeId graphKind label type", nodeId=text(4096), graphKind=GRAPH, label=text(4096),
                  type=text(), required=BOOL, repeats=BOOL, sourceLocator=text(4096), linkId=text(255),
                  unit=text(), parentId=text(4096))
    state = options("exact-match", "new-revision", "unregistered", "unresolved-model", "conflict")
    model = record("alias state nodes", alias=ID, state=state, identity=text(1024), nodes=array(ref("MappingNode"), 4096),
                   derivation=options("imported-definition", "generated-definition", "instance-observed"))
    route = record("routeId direction assessment", routeId=ID, direction=DIRECTION, assessment=ref("MappingAssessment"))
    output = record("outputId alias format sha256 eventId inputId", outputId=ID, alias=ID, format=ID, sha256=HASH,
                    eventId=ID, inputId=ID)
    receipt = record("id planLock direction inputLocks contextLock status outputs trace report",
                     id=ID, planLock=LOCK, direction=DIRECTION, inputLocks=array(LOCK, 256, 1), contextLock=LOCK,
                     status=STATUS, outputs=array(ref("MappingOutputLock"), 256), trace=array(text(4096), 4096),
                     report=ENVELOPE)
    receipt["allOf"] = [when("status", "blocked", properties={"outputs": {"maxItems": 0}}),
                        when("status", "review", properties={"outputs": {"minItems": 1}})]
    comparison = record("status scope checks", status=CHECK, scope=text(1024), checks=array(text(1024), 1024))
    root = record("schemaVersion operation report", schemaVersion=V,
                  operation=options("mapping-inspect", "mapping-observe", "mapping-plan", "mapping-run", "mapping-roundtrip"),
                  report=ref("MappingResultReport"), mappingRevisionLock=LOCK, models=array(ref("MappingModelSummary"), 16),
                  routes=array(ref("MappingRouteSummary"), 16), plan=RAW, planLock=LOCK,
                  targetKind=options("native", "mapping-package"), targetSha256=HASH,
                  outputs=array(ref("MappingOutputLock"), 256), receipts=array(ref("RunReceipt"), 512),
                  comparison=ref("MappingComparison"))
    # Refusals may still retain previous leg receipts, never a plan or exportable target.
    run_fields = ["mappingRevisionLock", "planLock", "receipts", "targetKind"]
    successes = {
        "mapping-inspect": ["mappingRevisionLock", "models", "routes"],
        "mapping-observe": ["models"],
        "mapping-plan": ["mappingRevisionLock", "plan", "planLock"],
        "mapping-run": run_fields,
        "mapping-roundtrip": [*run_fields, "comparison"],
    }
    root["allOf"] = [
        *[{"if": {"properties": {"operation": {"const": op},
                                 "report": {"properties": {"status": {"const": "review"}}}}},
           "then": {"required": fields}} for op, fields in successes.items()],
        *[when("operation", op, properties={"targetKind": False, "outputs": False, "receipts": False})
          for op in ("mapping-inspect", "mapping-observe", "mapping-plan")],
        *[when("operation", op, properties={"report": {"required": ["operationOutcome"]}})
          for op in ("mapping-run", "mapping-roundtrip")],
        present("plan", required=["planLock"], properties={"operation": fixed("mapping-plan")}),
        present("comparison", properties={"operation": fixed("mapping-roundtrip")}),
        present("targetSha256", required=["targetKind"]),
        present("targetKind", required=["targetSha256", "outputs"], properties={"receipts": {"minItems": 1}}),
        when("targetKind", "native", properties={"outputs": {"minItems": 1, "maxItems": 1}}),
        when("targetKind", "mapping-package", properties={"outputs": {"minItems": 2}}),
        {"if": {"properties": {"report": {"properties": {"status": {"const": "blocked"}}}}},
         "then": {"properties": {"plan": False, "targetKind": False, "outputs": {"maxItems": 0}}}}]
    return schema("result", "MappingResult",
                  "Synthetic inspection, planning or run result. Native targets travel separately. "
                  "The immutable conversion notice applies even to blocked conversions.",
                  root, MappingLock=LOCK_DEF, MappingResultReport=report, MappingModelSummary=model,
                  MappingNode=node, MappingRouteSummary=route, MappingOutputLock=output,
                  RunReceipt=receipt, MappingComparison=comparison, **assessment(), **notice)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="detect stale outputs without writing")
    args = parser.parse_args()
    for contract in (package(), revision(), evidence(), request(), plan(), target(), result()):
        path = ROOT / "schemas" / (contract["$id"].split(":")[-2] + ".schema.json")
        data = (json.dumps(contract, ensure_ascii=False, indent=2) + "\n").encode("utf8")
        if args.check:
            if not path.exists() or path.read_bytes() != data:
                raise SystemExit(f"Regenerate {path.name} with scripts/workbench-mapping-schemas.py")
        else:
            path.write_bytes(data)
