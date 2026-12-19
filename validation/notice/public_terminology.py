#!/usr/bin/env python3
"""Prepare fixed vocabulary-only requests or check a saved public trial. Never opens a connection."""
import argparse
from datetime import datetime
import json
from pathlib import Path
import runpy
import sys

HERE = Path(__file__).resolve().parent
TX = runpy.run_path(str(HERE / "validate_terminology.py"))
read, decode, digest, require = (TX[k] for k in ("read", "decode", "digest", "require"))
ROUTES = {"reference": TX["CS"], "dictionary": TX["CS"], "lookup": TX["LOOKUP"], "membership": TX["VS"]}
EVIDENCE = HERE / "public-terminology-evidence.json"


def vocabulary():
    # Do not use the local fixture corpus, mutations, an arbitrary resource or a user-supplied URL.
    notice = TX["REVIEW"]["ORIGINAL"]
    expansion = read(TX["REVIEW"]["TERMS"])
    require(digest(notice) == TX["NOTICE_SHA"] and digest(expansion) == TX["SET_SHA"], "Review vocabulary change")
    details = decode(notice)["issue"][0]["details"]
    terms = decode(expansion)
    TX["REVIEW"]["binding_for"](terms)
    return details, terms


def requests(details, terms):
    coding, = details["coding"]
    dictionary = TX["PROFILE"]["dictionary"](details)
    code = {"name": "coding", "valueCoding": coding}
    extra = {"name": "tx-resource", "resource": dictionary}
    params = {
        "reference": TX["request"](url=coding["system"], code=coding["code"], version=coding["version"])["parameter"],
        "dictionary": [{"name": "codeSystem", "resource": dictionary}, code],
        "lookup": [code, extra],
        "membership": [{"name": "valueSet", "resource": terms}, code, extra],
    }
    return {name: json.dumps({"resourceType": "Parameters", "parameter": values},
                             ensure_ascii=False, separators=(",", ":")).encode() for name, values in params.items()}


def checked_requests():
    details, terms = vocabulary()
    bodies = requests(details, terms)
    snapshot = decode(read(EVIDENCE))
    require(snapshot["coding"] == details["coding"][0] and snapshot["valueSet"] == terms["url"] + "|" + terms["version"]
            and snapshot["requests"] == request_index(bodies), "Request differs from the reviewed public trial")
    return bodies


def request_index(bodies):
    return {name: {"operation": ROUTES[name], "sha256": digest(body)} for name, body in bodies.items()}


def outcome(name, raw, details):
    coding, = details["coding"]
    response = (200, decode(raw))
    if name != "lookup":
        case = "unloaded" if name == "reference" else "exact"
        return TX["validate"](response, coding, case, ROUTES[name])
    fields = TX["parameters"](response, coding)
    require(set(fields) == {"name", "code", "version", "system", "display", "definition", "property"}
            and fields["name"]["valueString"] == "NoticeProject"
            and fields["definition"]["valueString"] == details["text"]
            and fields["display"]["valueString"] == coding["code"]
            and fields["property"]["part"] == [{"name": "code", "valueCode": "inactive"},
                                               {"name": "value", "valueBoolean": False}], "Unexpected public definition")
    return {"definitionSha256": digest(fields["definition"]["valueString"].encode()), "display": coding["code"]}


def observe(folder, release, details):
    raw = read(folder / f"{release}-meta.json")
    meta = decode(raw)
    TX["check_metadata"](release, {(release, "metadata"): (200, meta)})
    feature = "http://hl7.org/fhir/uv/tx-ecosystem/FeatureDefinition/CodeSystemAsParameter"
    require(any(e.get("extension") == [{"url": "definition", "valueCanonical": feature},
                                       {"url": "value", "valueBoolean": True}] for e in meta["extension"]),
            "Unexpected CodeSystemAsParameter capability")
    checks = {}
    for name in ROUTES:
        prefix = folder / f"{release}-{name}"
        body = read(prefix.with_suffix(".result"))
        status = read(prefix.with_suffix(".status")).decode().strip()
        require(status == f"200 application/fhir+json; charset=utf-8 {len(body)}", "Unexpected HTTP result")
        started = read(prefix.with_suffix(".time")).decode().strip()
        datetime.strptime(started, "%Y-%m-%dT%H:%M:%SZ")
        checks[name] = {"startedUtc": started, "http": 200, "responseSha256": digest(body),
                        **outcome(name, body, details)}
    return {"base": "https://tx.fhir.org/" + release, "fhirVersion": meta["fhirVersion"],
            "server": "FHIRsmith 1.2.1", "metadataSha256": digest(raw), "codeSystemAsParameter": True,
            "checks": checks}


def record(folder):
    details, terms = vocabulary()
    bodies = requests(details, terms)
    for name, body in bodies.items():
        require(body == read(folder / (name + ".json")), "Unexpected request bytes")
    return {"warningSha256": TX["NOTICE_SHA"], "coding": details["coding"][0],
            "valueSet": terms["url"] + "|" + terms["version"], "requests": request_index(bodies),
            "observations": {r: observe(folder, r, details) for r in TX["RELEASES"]}}


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--request", choices=ROUTES, help="Write one previously reviewed POST body to stdout")
    mode.add_argument("--capture", type=Path, help="Check an existing private capture directory offline")
    args = parser.parse_args()
    bodies = checked_requests()
    if args.request:
        sys.stdout.buffer.write(bodies[args.request])
    else:
        print(json.dumps(record(args.capture), indent=2))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, TypeError, LookupError, AttributeError, RecursionError):
        sys.exit("Review the inputs and public terminology results. No request was sent.")
