#!/usr/bin/env python3
"""Exercise the fixed conversion warning against an isolated, pre-pulled FHIRsmith instance."""
import argparse
from io import BytesIO
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tarfile

HERE = Path(__file__).resolve().parent
REVIEW = runpy.run_path(str(HERE / "validate_review.py"))
PROFILE, FHIR = REVIEW["PROFILE"], REVIEW["FHIR"]
read, decode, digest, require = (REVIEW[k] for k in ("read", "decode", "digest", "require"))
IMAGE = "ghcr.io/healthintersections/fhirsmith@sha256:f16cca652f100d7732f3e12910627c8086d27ca9dc1f97e7d3ee0a3b3d67a4de"
RELEASES = {"r4": "4.0.1", "r5": "5.0.0"}
NOTICE_SHA = "a420b34f7c46b969771263ea2a8973b14038f0752816a183f862b0ccbc477ca0"
SET_SHA = "02c8d81e748a15da71995a7f52f0112d86bb60793b1b88f104da6a0b2cdbad8e"
CS = "CodeSystem/$validate-code"
VS = "ValueSet/$validate-code"
LOOKUP = "CodeSystem/$lookup"
TYPES = {"url": "Uri", "version": "String", "code": "Code", "coding": "Coding", "valueSetVersion": "String"}


def fixtures():
    raw, expansion = REVIEW["ORIGINAL"], read(REVIEW["TERMS"])
    require(digest(raw) == NOTICE_SHA and digest(expansion) == SET_SHA, "Unexpected warning or expansion")
    terms = decode(expansion)
    REVIEW["binding_for"](terms)
    details = decode(raw)["issue"][0]["details"]
    # Each synthetic receipt must carry the same warning before deduplicating the terminology requests.
    counts = {v: len(list(PROFILE["positives"](v, raw))) for v in PROFILE["RELEASES"]}
    require(counts == {"4.0.1": 6, "4.3.0": 2, "5.0.0": 2}, "Review warning coverage")
    return details, expansion, counts


def request(**values):
    return {"resourceType": "Parameters", "parameter": [
        {"name": k, "value" + TYPES[k]: v} for k, v in values.items()
    ]}


def cases(coding):
    system = coding["system"]
    base = system.split("#")[0]
    return {
        "exact": coding,
        "otherCode": dict(coding, code="OTHER"),
        "changedCase": dict(coding, code=coding["code"].lower()),
        "wrongVersion": dict(coding, version="1.0.1"),
        "missingFragment": dict(coding, system=base),
        "changedFragment": dict(coding, system=base + "#other"),
        "slashInstead": dict(coding, system=system.replace("#", "/")),
        "missingVersion": {"code": coding["code"], "system": system},
    }


def requests(coding, terms):
    yield "lookup", LOOKUP, request(coding=coding)
    for key, current in cases(coding).items():
        version = {"version": current["version"]} if "version" in current else {}
        yield key + ".cs", CS, request(url=current["system"], code=current["code"], **version)
        yield key + ".vs", VS, request(url=terms["url"], valueSetVersion=terms["version"], coding=current)
    for version in ("1.0.1", "9.9.9"):
        yield "set-" + version, VS, request(url=terms["url"], valueSetVersion=version, coding=coding)


def inline_requests(coding, dictionary, terms):
    # A fresh library has neither project resource. Compare resolution before and after the inline requests.
    reference = request(url=coding["system"], version=coding["version"], code=coding["code"])
    yield "before", CS, reference
    value_set = {"name": "valueSet", "resource": terms}
    alone = request(coding=coding)
    alone["parameter"].insert(0, value_set)
    yield "expansionOnly", VS, alone
    for key, current in cases(coding).items():
        if key in ("exact", "otherCode"):
            cs = request(coding=current)
            cs["parameter"].insert(0, {"name": "codeSystem", "resource": dictionary})
            yield key + ".cs", CS, cs
        vs = request(coding=current)
        vs["parameter"].insert(0, value_set)
        vs["parameter"].append({"name": "tx-resource", "resource": dictionary})
        yield key + ".vs", VS, vs
    yield "after", CS, reference


def core_packages():
    for version in RELEASES.values():
        package, = (p for p in FHIR["packages"](version) if p["name"] == FHIR["CORE"][version])
        require(package["version"] == version, "Unexpected terminology core")
        yield FHIR["filename"](package), package["sha256"]


def settings(inline=False):
    # Read only preloaded packages. No registry, federation or tracker traffic can leave this container.
    server = {"server": {"port": 3000, "administratorEmail": "terminology@internal.example"},
              "tracker": {"post": False}, "npmAudit": {"enabled": False},
              "modules": {"tx": {"enabled": True, "librarySource": "/app/data/library.yml",
                                 "packageServers": ["http://127.0.0.1:1"], "packageServerTimeout": 1,
                                 "endpoints": [{"path": "/tx/r4", "fhirVersion": "4.0"},
                                               {"path": "/tx/r5", "fhirVersion": "5.0"}]}}}
    library = {"base": {"url": "http://127.0.0.1:1"},
               "sources": ["internal:lang"] if inline else ["file:/app/data/cs.json=project", "file:/app/data/vs.json=set"]}
    return server, library


def archive(cache, dictionary, expansion, probes, inline=False):
    server, library = settings(inline)
    files = {"config.json": json.dumps(server).encode(),
             "library.yml": json.dumps(library).encode(), "requests.json": json.dumps(probes).encode(),
             "terminology.mjs": read(HERE / "terminology.mjs")}
    if not inline:
        files.update({"cs.json": dictionary, "vs.json": expansion})
    for name, sha in core_packages():
        path = cache / name
        require(path.is_file() and not path.is_symlink() and path.stat().st_size < (32 << 20), "Missing or unsafe core")
        raw = path.read_bytes()
        require(digest(raw) == sha, "Core package hash mismatch")
        files[name] = raw
    result = BytesIO()
    with tarfile.open(fileobj=result, mode="w") as tar:
        for name, data in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, BytesIO(data))
    return result.getvalue()


START = """
cd /app/data
tar xf -
for item in hl7.fhir.r4.core#4.0.1 hl7.fhir.r5.core#5.0.0; do
  mkdir -p "terminology-cache/$item"
  tar xzf "${item%#*}.tgz" -C "terminology-cache/$item"
done
cd /app
node server.js --check >&2
node --expose-gc server.js >/app/data/startup.log 2>&1 &
exec timeout 150 node /app/data/terminology.mjs
"""


def run(data):
    args = ["docker", "--host=unix:///var/run/docker.sock", "run", "--pull=never", "--rm", "-i",
            "--platform=linux/amd64", "--network=none", "--read-only", "--cap-drop=ALL",
            "--security-opt=no-new-privileges", "--pids-limit=200", "--memory=1500m", "--user=1000:1000",
            "--tmpfs=/app/data:rw,nosuid,nodev,noexec,size=650m,uid=1000,gid=1000",
            "--env=FHIRSMITH_DATA_DIR=/app/data", "--entrypoint=sh", IMAGE, "-ec", START]
    env = {k: v for k, v in os.environ.items() if not k.startswith("DOCKER_")}
    return subprocess.run(args, input=data, env=env, stdout=subprocess.PIPE, check=True, timeout=210).stdout


def responses(raw, probes):
    require(0 < len(raw) <= (4 << 20), "Unexpected response batch size")
    output = {}
    keys = ["metadata"] + [name for name, _, _ in probes]
    for line in raw.splitlines():
        release, key, status, text = decode(line)
        require((release, key) not in output and type(status) is int, "Ambiguous operation result")
        output[release, key] = status, decode(text.encode())
    require(list(output) == [(r, k) for r in RELEASES for k in keys], "Incomplete or unexpected operation batch")
    return output


def issues(outcome):
    require(outcome["resourceType"] == "OperationOutcome" and outcome["issue"], "Expected diagnostic issues")
    result = []
    for issue in outcome["issue"]:
        detail, = issue["details"]["coding"]
        require(detail["system"] == "http://hl7.org/fhir/tools/CodeSystem/tx-issue-type", "Unexpected issue system")
        if detail["code"] == "status-check":
            require(any(ext.get("valueString") == "MSG_EXPERIMENTAL" and
                        ext["url"] == "http://hl7.org/fhir/StructureDefinition/operationoutcome-message-id"
                        for ext in issue["extension"]), "Review new terminology status")
        result.append((issue["severity"], issue["code"], detail["code"]))
    return sorted(result)


def parameters(response, coding):
    status, body = response
    require(status == 200 and body["resourceType"] == "Parameters", "Expected FHIR Parameters")
    fields = {p["name"]: p for p in body["parameter"]}
    require(len(fields) == len(body["parameter"]), "Ambiguous parameter")
    for key, kind in (("code", "Code"), ("system", "Uri"), ("version", "String")):
        require(fields[key] == {"name": key, "value" + kind: coding[key]}, "Unexpected returned coding")
    return fields


def validate(response, coding, case, op):
    fields = parameters(response, coding)
    valid = case in ("exact", "missingVersion", "set-1.0.1")
    unknown = case in ("wrongVersion", "missingFragment", "changedFragment", "slashInstead", "unloaded")
    expected = {"result", "code", "system", "version"}
    found = []
    if op == CS and not unknown:
        found.append(("information", "business-rule", "status-check"))
    if not valid:
        expected.add("message")
        if unknown:
            found.append(("error", "not-found", "not-found"))
            marker = "x-caused-by-unknown-system" if op == CS or case == "unloaded" else "x-unknown-system"
            expected.add(marker)
            ref = coding["system"] + ("|" + coding["version"] if case == "wrongVersion" else "")
            require(fields[marker]["valueCanonical"] == ref, "Unexpected unresolved system")
        else:
            found.append(("error", "code-invalid", "invalid-code"))
        if op == VS and case != "unloaded":
            found.append(("error", "code-invalid", "not-in-vs"))
    if found:
        expected.add("issues")
        require(issues(fields["issues"]["resource"]) == sorted(found), "Unexpected terminology diagnostic")
    require(set(fields) == expected and set(fields["result"]) == {"name", "valueBoolean"}
            and fields["result"]["valueBoolean"] is valid, "Unexpected validation result")
    return {"result": valid, "issues": [detail for _, _, detail in found]}


def check_metadata(release, batch):
    status, meta = batch[release, "metadata"]
    require(status == 200 and meta["resourceType"] == "CapabilityStatement" and meta["status"] == "active"
            and meta["fhirVersion"] == RELEASES[release] and meta["software"]["name"] == "FHIRsmith"
            and meta["software"]["version"] == "1.2.1", "Unexpected terminology endpoint")
    operations = {resource["type"] + "/$" + op["name"] for rest in meta["rest"] if rest["mode"] == "server"
                  for resource in rest["resource"] for op in resource.get("operation", [])}
    require({CS, VS, LOOKUP} <= operations, "Missing terminology capabilities")


def verify(release, batch, details, terms):
    check_metadata(release, batch)
    coding, = details["coding"]
    lookup = parameters(batch[release, "lookup"], coding)
    require(set(lookup) == {"name", "code", "version", "system", "display", "definition", "property"}
            and lookup["name"]["valueString"] == "NoticeProject" and lookup["display"]["valueString"] == coding["code"]
            and lookup["definition"]["valueString"] == details["text"]
            and lookup["property"]["part"] == [{"name": "code", "valueCode": "inactive"},
                                               {"name": "value", "valueBoolean": False}], "Unexpected lookup")
    result = {"lookup": {"definitionSha256": digest(lookup["definition"]["valueString"].encode()),
                         "display": lookup["display"]["valueString"]}, CS: {}, VS: {}}
    for key, current in cases(coding).items():
        # Record fallback as observed. An omitted version remains invalid in a bridge receipt.
        expected = coding if key == "missingVersion" else current
        for suffix, op in [(".cs", CS), (".vs", VS)]:
            result[op][key] = validate(batch[release, key + suffix], expected, key, op)
    result[VS]["set-1.0.1"] = validate(batch[release, "set-1.0.1"], coding, "set-1.0.1", VS)
    status, outcome = batch[release, "set-9.9.9"]
    require(status == 422 and issues(outcome) == [("error", "not-found", "not-found")]
            and terms["url"] + "|9.9.9" in outcome["issue"][0]["details"]["text"], "Unexpected ValueSet failure")
    result[VS]["set-9.9.9"] = {"http": status, "issues": ["not-found"]}
    return result


def verify_inline(release, batch, coding):
    check_metadata(release, batch)
    result = {key: validate(batch[release, key], coding, "unloaded", op)
              for key, op in (("before", CS), ("expansionOnly", VS), ("after", CS))}
    result["codeSystem"] = {}
    result["valueSetWithTxResource"] = {}
    for key, current in cases(coding).items():
        if key in ("exact", "otherCode"):
            result["codeSystem"][key] = validate(batch[release, key + ".cs"], current, key, CS)
        expected = coding if key == "missingVersion" else current
        result["valueSetWithTxResource"][key] = validate(batch[release, key + ".vs"], expected, key, VS)
    return result


def main():
    argparse.ArgumentParser(description=__doc__, allow_abbrev=False).parse_args()
    details, expansion, counts = fixtures()
    terms = decode(expansion)
    coding, = details["coding"]
    dictionary = json.dumps(PROFILE["dictionary"](details)).encode()
    probes = list(requests(coding, terms))
    cache = Path(os.environ.get("POC_CACHE", ".cache/hl7"))
    batch = responses(run(archive(cache, dictionary, expansion, probes)), probes)
    checks = {version: verify(k, batch, details, terms) for k, version in RELEASES.items()}
    inline = list(inline_requests(coding, decode(dictionary), terms))
    fresh = responses(run(archive(cache, dictionary, expansion, inline, inline=True)), inline)
    supplied = {version: verify_inline(k, fresh, coding) for k, version in RELEASES.items()}
    evidence = {"server": "FHIRsmith 1.2.1", "image": IMAGE, "network": "none", "cores": dict(core_packages()),
                "warningSha256": NOTICE_SHA, "codeSystemSha256": digest(dictionary), "valueSetSha256": SET_SHA,
                "coding": coding, "valueSet": terms["url"] + "|" + terms["version"], "receiptChecks": counts,
                "operationsPerRelease": {"installed": len(probes), "inline": len(inline)},
                "installed": checks, "inline": supplied}
    print(json.dumps(evidence, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, TypeError, LookupError, AttributeError, RecursionError, tarfile.TarError,
            subprocess.SubprocessError):
        sys.exit("Local terminology check failed. Review the pinned image, Docker, cached cores and fixtures.")
