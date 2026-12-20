#!/usr/bin/env python3
"""Check saved HAPI R4B observations or reproduce reviewed request bytes without making network calls."""
import argparse
from datetime import datetime
import json
import os
from pathlib import Path
import runpy
import stat
import sys

HERE = Path(__file__).resolve().parent
PUBLIC = runpy.run_path(str(HERE / "public_terminology.py"))
read, decode, require, digest = (PUBLIC[k] for k in ("read", "decode", "require", "digest"))
BASE = "https://hapi.fhir.org/baseR4B"
SERVER = {"name": "HAPI FHIR Server", "version": "8.13.10-SNAPSHOT/6bd250944e/2026-09-25"}
PROOF = HERE / "hapi-r4b-evidence.json"
ROUTES = dict(PUBLIC["ROUTES"], barelookup="CodeSystem/$lookup",
              baremembership="ValueSet/$validate-code", setref="ValueSet/$validate-code")
ERRORS = {"dictionary": (400, "HAPI-0908"), "lookup": (404, "HAPI-1738"),
          "membership": (400, "HAPI-0901"), "barelookup": (404, "HAPI-1738"),
          "baremembership": (400, "HAPI-0901")}


def requests():
    bodies = PUBLIC["checked_requests"]()
    membership = decode(bodies["membership"])["parameter"]
    value_set, coding, extra = membership
    require(extra["name"] == "tx-resource" and coding["name"] == "coding", "Unexpected membership parameters")
    terms = value_set["resource"]
    for name, parameters in {
        "barelookup": [coding],
        "baremembership": [value_set, coding],
        "setref": [{"name": "url", "valueUri": terms["url"]},
                   {"name": "valueSetVersion", "valueString": terms["version"]}, coding],
    }.items():
        bodies[name] = json.dumps({"resourceType": "Parameters", "parameter": parameters},
                                  ensure_ascii=False, separators=(",", ":")).encode()
    return bodies


def capabilities(folder):
    # Only the decompressed CapabilityStatement exceeds the usual 1 MiB fixture limit.
    with os.fdopen(os.open(folder / "metadata.json", os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as f:
        require(stat.S_ISREG(os.fstat(f.fileno()).st_mode), "Expected regular metadata file")
        raw = f.read(3 * 1024 * 1024 + 1)
    require(0 < len(raw) <= 3 * 1024 * 1024, "Unexpected metadata size")
    meta = decode(raw)
    require(meta["resourceType"] == "CapabilityStatement" and meta["status"] == "active"
            and meta["fhirVersion"] == "4.3.0" and meta["software"] == SERVER, "Review HAPI release")
    advertised = {(r["type"], op["name"]): op["definition"] for rest in meta["rest"] if rest["mode"] == "server"
                  for r in rest["resource"] for op in r.get("operation", [])}
    ops = {}
    for key, code, resources in (("CodeSystemValueSet-it-validate-code", "validate-code", ["CodeSystem", "ValueSet"]),
                                 ("CodeSystem-t-lookup", "lookup", ["CodeSystem"])):
        data = read(folder / (key + ".json"))
        op = decode(data)
        url = BASE + "/OperationDefinition/" + key
        require(op["resourceType"] == "OperationDefinition" and op["url"] == url and op["status"] == "active"
                and op["code"] == code and op["resource"] == resources and op["affectsState"] is False
                and op["type"] is True and all(advertised[r, code] == url for r in resources), "Review operation")
        inputs = [p["name"] for p in op["parameter"] if p["use"] == "in"]
        require("coding" in inputs and not {"codeSystem", "valueSet", "tx-resource"}.intersection(inputs),
                "Review inline vocabulary support")
        ops[code] = {"definition": url, "inputs": inputs, "sha256": digest(data)}
    return {"metadataSha256": digest(raw), "operations": ops}


def finding(name, status, body, coding):
    if name in ("reference", "setref"):
        system = coding["system"] + "|" + coding["version"]
        message = f"CodeSystem is unknown and can't be validated: {system} for '{system}#{coding['code']}'"
        require(status == 200 and body["resourceType"] == "Parameters" and len(body["parameter"]) == 2,
                "Unexpected reference result")
        result, detail = body["parameter"]
        require(set(result) == {"name", "valueBoolean"} and result["name"] == "result"
                and result["valueBoolean"] is False and detail == {"name": "message", "valueString": message},
                "Review reference diagnostic")
        return {"result": False, "reason": "unknown-code-system"}
    expected, identifier = ERRORS[name]
    require(status == expected and body["resourceType"] == "OperationOutcome" and len(body["issue"]) == 1,
            "Unexpected error response")
    issue = body["issue"][0]
    require(issue["severity"] == "error" and issue["code"] == "processing"
            and issue["diagnostics"].startswith(identifier + ": "), "Review HAPI diagnostic")
    return {"issue": "processing", "severity": "error", "diagnosticId": identifier}


def record(folder, bodies):
    details, _ = PUBLIC["vocabulary"]()
    coding, = details["coding"]
    results = {}
    for name, request in bodies.items():
        prefix = folder / name
        require(read(prefix.with_suffix(".json")) == request, "Unexpected request")
        response = read(prefix.with_suffix(".result"))
        http, mime, size = read(prefix.with_suffix(".status")).decode().split()
        require(mime == "application/fhir+json;charset=utf-8" and size == str(len(response)), "Unexpected response")
        started = read(prefix.with_suffix(".time")).decode().strip()
        datetime.strptime(started, "%Y-%m-%dT%H:%M:%SZ")
        results[name] = {"operation": ROUTES[name], "startedUtc": started, "requestSha256": digest(request),
                         "http": int(http), "responseSha256": digest(response),
                         **finding(name, int(http), decode(response), coding)}
    return {"base": BASE, "fhirVersion": "4.3.0", "software": SERVER, **capabilities(folder),
            "warningSha256": PUBLIC["TX"]["NOTICE_SHA"], "coding": coding,
            "checks": results, "terminologyVerified": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--request", choices=ROUTES)
    mode.add_argument("--capture", type=Path, help="Check an existing private capture directory offline")
    args = parser.parse_args()
    bodies = requests()
    snapshot = decode(read(PROOF))
    require(all(digest(data) == snapshot["checks"][name]["requestSha256"] for name, data in bodies.items()),
            "Review changed HAPI request bytes")
    if args.request:
        sys.stdout.buffer.write(bodies[args.request])
    else:
        print(json.dumps(record(args.capture, bodies), indent=2))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, TypeError, LookupError, AttributeError, RecursionError):
        sys.exit("Review the saved HAPI trial and the pinned vocabulary. No request was sent.")
