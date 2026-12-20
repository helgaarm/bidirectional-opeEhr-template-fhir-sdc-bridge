#!/usr/bin/env python3
"""Exercise one reviewed synthetic pair across a local workbench, Blaze and EHRbase."""
from datetime import datetime
import json
import os
from pathlib import Path
import re
import runpy
import signal
import sys
from tempfile import TemporaryDirectory

from lxml import etree

HERE = Path(__file__).resolve().parent
LAB = runpy.run_path(str(HERE / "sandbox.py"))
BRIDGE = runpy.run_path(str(HERE / "bridge.py"))
check, dump, parse, digest = (BRIDGE[k] for k in ("check", "dump", "parse", "digest"))
BASE = LAB["BASE"]
FORMS = BASE + LAB["FORMS"]
HOST = "http://127.0.0.1:8180"
FHOST = "http://127.0.0.1:8080"
UUID = r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}"
VERSION = UUID + r"::pilot\.ehr\.invalid::1"
TEMPLATE = "bridge-draft-8bfaf4238cd722a5.v0"
STORED_OPT = "22895988a0b4feaba47ceaaf673e44ed0ee53f72fac9c17b53a28888c440a9a1"


def stage(name):
    # Fixed progress labels only. Never emit a URL, native payload, Docker error or record ID.
    print(name, file=sys.stderr, flush=True)


def call(server, expected, path, method="GET", body=b"", **options):
    status, headers, raw = server.request(path, method, body, **options)
    check(status == expected, "HTTP response")
    mime = "application/fhir+json" if path.startswith("/fhir/") else (
        "application/xml" if options.get("xml") else "application/json")
    check(headers["Content-Type"].split(";")[0] == mime, "Media type")
    return headers, raw


def fhir_body(resource, key):
    # Database id is a local routing identifier, independent of the canonical URL.
    check("id" not in resource and "meta" not in resource, "Unexpected FHIR envelope")
    return dump(dict(resource, id=key))


def unwrap(raw, key, etag, submitted):
    value = parse(raw)
    meta = value.pop("meta")
    check(value.pop("id") == key and set(meta) == {"versionId", "lastUpdated"}, "FHIR identity")
    version = meta["versionId"]
    check(re.fullmatch(r"[1-9][0-9]{0,15}", version) and etag == f'W/"{version}"', "FHIR version")
    check(datetime.fromisoformat(meta["lastUpdated"]).tzinfo is not None, "FHIR timestamp")
    check(dump(value) == dump(submitted), "FHIR changed data")
    return dump(value)


def conflict(server, status, path, body, condition):
    _, raw = call(server, status, path, "PUT", body, condition=condition)
    problem = parse(raw)
    issue, = problem["issue"]
    check(problem["resourceType"] == "OperationOutcome" and issue["severity"] == "error"
          and issue["code"] == "conflict", "Expected a FHIR conflict")


def store(server, route, key, resource, *, stale=False):
    check(resource["resourceType"] == route, "Resource type")
    path = f"/fhir/{route}/{key}"
    body = fhir_body(resource, key)
    headers, _ = call(server, 201, path, "PUT", body, condition={"If-None-Match": "*"})
    etag = headers["ETag"]
    check(re.fullmatch(r'W/"[1-9][0-9]{0,15}"', etag), "Create ETag")
    version_path = path + "/_history/" + etag[3:-1]
    # Compare, never follow, server-provided locations.
    check(headers["Location"] == FHOST + version_path, "Create location")
    if stale:
        conflict(server, 412, path, body, {"If-Match": 'W/"999999"'})
    history, historical = call(server, 200, version_path)
    latest, raw = call(server, 200, path)
    check(latest["ETag"] == history["ETag"] == etag and historical == raw, "FHIR history")
    return raw, unwrap(raw, key, etag, resource)


def new_ehr(server):
    headers, raw = call(server, 201, BASE + "/ehr", "POST")
    record = parse(raw)
    key = record["ehr_id"]["value"]
    check(record["_type"] == "EHR" and record["system_id"]["value"] == "pilot.ehr.invalid"
          and re.fullmatch(UUID, key) and headers["ETag"] == f'"{key}"'
          and headers["Location"] == HOST + BASE + "/ehr/" + key, "EHR creation")
    return BASE + "/ehr/" + key + "/composition"


def restore(raw, uid, sent):
    """Pilot-only decoder for this one observed EHRbase representation."""
    value = parse(raw)
    check(re.fullmatch(VERSION, uid) and value.pop("uid") == {"_type": "OBJECT_VERSION_ID", "value": uid},
          "Composition version")
    # Before adding any type tags, require precisely the five observed omissions,
    # same fields, types, values, repeat order and one decimal-scale change.
    changes = BRIDGE["SDK"]["CHECKS"]["readback"](parse(sent), value)
    check(changes == 1, "Unexpected serialization change")
    for node in (value, value["content"][0]):
        details = node["archetype_details"]
        details["_type"] = "ARCHETYPED"
        details["archetype_id"]["_type"] = "ARCHETYPE_ID"
    value["archetype_details"]["template_id"]["_type"] = "TEMPLATE_ID"
    data = value["content"][0]["data"]
    quantity = data["items"][0]["items"][0]["value"]
    check(str(quantity["magnitude"]) == "171.2" and quantity["precision"] == 2, "Unexpected precision")
    BRIDGE["DATA"]["FLAT"]["restore_scales"](data)
    result = dump(value)
    check(result == sent, "Loss or rounding")
    return result


def check_template(raw, opt):
    # Do not hand arbitrary server bytes to an XML reader.
    check(digest(raw) == STORED_OPT, "Unexpected stored template")
    parse_opt = BRIDGE["SDK"]["OPT"]["parse"]
    check(etree.tostring(parse_opt(raw), method="c14n") == etree.tostring(parse_opt(opt), method="c14n"),
          "Stored constraints")


def repository(server, opt, sent):
    # An authenticated read of an empty sandbox is required before the first write.
    _, empty = call(server, 200, FORMS)
    check(parse(empty) == [], "Nonempty template library")
    template = FORMS + "/" + TEMPLATE
    headers, created = call(server, 201, FORMS, "POST", opt, xml=True)
    check(headers["Location"] == HOST + template and headers["ETag"] == f'"{TEMPLATE}"', "Template registration")
    check_template(created, opt)
    primary, other = new_ehr(server), new_ehr(server)
    check(primary != other, "EHR isolation")
    headers, body = call(server, 201, primary, "POST", sent)
    uid = parse(body)["uid"]["value"]
    check(re.fullmatch(VERSION, uid), "Version format")
    object_id = uid.split("::")[0]
    check(headers["Location"] == HOST + primary + "/" + object_id and headers["ETag"] == f'"{uid}"',
          "Composition receipt")
    # Restart the application only. PostgreSQL stays alive in tmpfs.
    stage("Restarting EHRbase and checking both retrieval routes")
    server.restart()
    t, downloaded = call(server, 200, template, xml=True)
    check(t["ETag"] == f'"{TEMPLATE}"' and downloaded == created, "Template readback")
    missing = parse(sent)
    del missing["composer"]
    _, rejected = call(server, 400, primary, "POST", dump(missing))
    check(parse(rejected)["message"] == "Composition missing mandatory attribute: composer", "Composer control")
    for suffix, message in ((object_id, "No COMPOSITION with given id: " + object_id),
                            (uid, "No COMPOSITION with given ID found")):
        _, refused = call(server, 404, other + "/" + suffix)
        check(parse(refused) == {"error": "Not Found", "message": message}, "EHR boundary")
        path = primary + "/" + suffix
        h, retrieved = call(server, 200, path)
        check(h["ETag"] == headers["ETag"] and retrieved == body and
              h["Location"] == HOST + path, "Version or body mismatch")
    return retrieved, restore(retrieved, uid, sent)


def workflow(server, runtime, validator, inputs, opt):
    stage("Storing and reading the R4 form and synthetic response in Blaze")
    raw_form, form = store(server, "Questionnaire", "measurement-notes", parse(inputs["questionnaire"]))
    completed, preview_hash = BRIDGE["render"](inputs, form)
    # The only Patient is an explicit empty synthetic reference target. EHR association
    # exists only in this run, never inferred from PARTY_SELF, labels or timestamps.
    conflict(server, 409, "/fhir/QuestionnaireResponse/completed",
             fhir_body(completed, "completed"), {"If-None-Match": "*"})
    store(server, "Patient", "synthetic-1", {"resourceType": "Patient"})
    raw_completed, response = store(server, "QuestionnaireResponse", "completed", completed, stale=True)
    forward, sent = BRIDGE["convert"](runtime, inputs, response, True)
    before = validator.composition(sent)
    stage("Registering the template and storing one Composition in EHRbase")
    raw, retrieved = repository(server, opt, sent)
    stored = validator.server_record(raw)
    after = validator.composition(retrieved)
    check(before == after, "SDK checks changed")
    stage("Reversing the retrieved Composition and checking the next draft")
    backward, returned = BRIDGE["convert"](runtime, inputs, retrieved, False)
    check(returned == response and backward["trace"] == forward["trace"], "Round trip")
    draft, population = BRIDGE["populate"](runtime, inputs, retrieved)
    raw_draft, read_draft = store(server, "QuestionnaireResponse", "prepopulated", parse(draft))
    _, prefill_hash = BRIDGE["render"](inputs, form, parse(read_draft), population["fieldPolicies"])
    check(preview_hash == prefill_hash, "Preview before and after transfer")
    BRIDGE["check_protected"](runtime, inputs, read_draft, population)
    report = {
        "scope": "isolated-synthetic-measurements", "clinicalApproval": False, "productionReady": False,
        "inputsSha256": BRIDGE["PINS"], "warningSha256": BRIDGE["NOTICE"], "images": LAB["IMAGES"],
        "model": {"bridgeApi": "POST /api/v1/run", "result": "review", "optSha256": digest(opt),
                  "storedOptSha256": STORED_OPT, "canonicalXmlMatched": True},
        "fhir": {"server": "Blaze 1.14.0", "version": "4.0.1", "historyMatchesLatest": True,
                 "referenceConflict": 409, "staleUpdate": 412, "serverFields": ["id", "meta.versionId", "meta.lastUpdated"]},
        "openEhr": {"imageRelease": "EHRbase 2.40.0", "applicationRestart": True, "anonymous": 401,
                    "missingComposer": 400, "otherEhrLatest": 404, "otherEhrVersion": 404,
                    "serverFields": ["uid"], "omittedTypeMarkers": 5, "rawMagnitudeScale": 1,
                    "explicitPrecision": 2, "scaleRestoredWithoutRounding": True, "rawByteMatch": False,
                    "sdkStored": stored, "sdkBeforeAndAfterNormalization": after},
        "transfer": {"mapping": forward["report"]["mapping"], "coverage": forward["report"]["coverage"],
                     "formPreviewSha256": preview_hash,
                     "matchingTraceEntries": len(forward["trace"]), "traceSha256": BRIDGE["TRACE"],
                     "responseSha256": digest(response),
                     "returnedSha256": digest(returned), "compositionSha256": digest(retrieved),
                     "forward": forward["report"]["id"], "reverse": backward["report"]["id"]},
        "prepopulation": {"sdc": "4.0.0", "status": "in-progress", "ageSeconds": population["sources"][0]["ageSeconds"],
                          "fieldPolicies": population["fieldPolicies"], "previewModelChecked": True,
                          "protectedEditsBlocked": ["height", "steps"],
                          "sourceMatchesRetrieval": True, "draftSha256": digest(read_draft)},
    }
    return report, {"form.json": raw_form, "completed.json": raw_completed,
                    "returned.json": returned, "draft.json": raw_draft}


def main():
    check(len(sys.argv) == 1, "The pilot takes no arguments")
    inputs = BRIDGE["fixtures"]()
    cache = Path(os.environ["COMPARISON_CACHE"]).resolve()
    with TemporaryDirectory() as temp:
        folder = Path(temp)
        api, core, sdk, hl7 = (folder / name for name in ("api", "core", "sdk", "hl7"))
        for directory in (api, core, sdk, hl7):
            directory.mkdir()
        stage("Replaying the reviewed model through the bridge API")
        opt = BRIDGE["convert_form"](api, inputs)
        runtime = BRIDGE["DATA"]["Runtime"](core)
        validator = BRIDGE["Validator"](sdk, cache, opt)
        stage("Starting the isolated database and servers")
        with LAB["sandbox"](cache) as server:
            report, resources = workflow(server, runtime, validator, inputs, opt)
        stage("Containers removed. Checking four FHIR resources offline")
        report["hl7R4Warnings"] = BRIDGE["validate_fhir"](hl7, resources)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    def interrupted(signum, frame):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, interrupted)
    try:
        main()
    except (Exception, KeyboardInterrupt):
        sys.exit("Pilot stopped. Check the pinned fixtures, tools, local images, caches and service checks.")
