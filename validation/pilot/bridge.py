"""Use the bridge and its independent validators on one fixed, synthetic contract."""
from http.client import HTTPConnection
import os
from pathlib import Path
import runpy
import subprocess
from threading import Thread

from lxml import etree

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CASE = ROOT / "examples/data/measurements"
DATA = runpy.run_path(str(ROOT / "scripts/data.py"))
FHIR = runpy.run_path(str(ROOT / "validation/instances/fhir/check.py"))
SDK = runpy.run_path(str(ROOT / "validation/instances/openehr/validate.py"))
API = runpy.run_path(str(ROOT / "web/server/serve.py"))
read, digest, parse, dump = (DATA[k] for k in ("read", "digest", "parse", "dump"))
PINS = {
    "questionnaire": "8bfaf4238cd722a54966fe927afa9f58a13ca57c28c1b8291a447c8c825aa307",
    "model": "321ad4d2c7662c6a01b4a33c6a8dbc0edabd6cea4470e34b2e2e1514faa41d11",
    "mapping": "a85e8add528042e900ec4cd0ec730a5682db7f0f4d3d6f29ee9837d1be29d18c",
    "context": "5bb0dafa9deaba598119641bbacbfa31b7fa1b2f26a59fcb58c3ffdc13d3f4b1",
    "response": "cab43024fa22989ba9c202c1d0d86927d59780771bcf2d3141ab5c86d40e463a",
    "composition": "fcf45cd72cb3241451c5f020e154ce0c3e2aa3eb93c778dce0ca6533c7aac637",
    "returned": "8dff4691ef6bfa44137e4ca5c1c5fc68206511f3581429ae81be34210673029c",
}
NOTICE = "a420b34f7c46b969771263ea2a8973b14038f0752816a183f862b0ccbc477ca0"
COVERAGE = {"answers": 6, "groups": 2, "missingOptional": 1, "semantic": "not-assessed"}
# Ordered paths and occurrence indices recorded separately in validation/instances/roundtrip.json.
TRACE = "a03813e7a3debefa625ca0f7c9ec3e0cd0df251491bfb23b0810b6dd226bef50"
LAUNCH = "2026-12-19T10:15:00+01:00"


def check(ok, message):
    if not ok:
        raise ValueError(message)


def fixtures():
    inputs = {key: read(CASE / (key + ".json")) for key in PINS}
    check({k: digest(v) for k, v in inputs.items()} == PINS, "Unreviewed input")
    inputs["warning"] = read(ROOT / "contracts/conversion-warning.json")
    check(digest(inputs["warning"]) == NOTICE, "Unreviewed notice")
    return inputs


def review(result, inputs):
    report = result["report"]
    check(report["status"] == "review" and dump(report["operationOutcome"]) == dump(parse(inputs["warning"])),
          "Missing review or changed warning")
    return report


def convert_form(folder, inputs):
    """Call the existing loopback API once. Require the exact reviewed template and envelope."""
    worker = API["compile_worker"](folder)
    request = {"op": "convert", "format": "fhir", "source": inputs["questionnaire"].decode(),
               "mode": "extended", "release": "4.0.1", "date": "2026-12-18"}
    with API["Server"](0, {}, worker) as server:
        thread = Thread(target=server.serve_forever, args=(0.05,))
        thread.start()
        conn = HTTPConnection(*server.server_address, timeout=100)
        try:
            conn.request("POST", "/api/v1/run", dump(request),
                         {"Origin": "http://" + server.authority, "Content-Type": "application/json",
                          "X-Bridge-Request": "1"})
            response = conn.getresponse()
            check(response.status == 200, "Bridge HTTP result")
            reply = parse(response.read(262145))
        finally:
            conn.close()
            server.shutdown()
            thread.join()
    check(reply["result"].encode() == inputs["model"], "Model replay")
    model = parse(inputs["model"])
    review(model, inputs)
    opt = reply["target"].encode()
    check(opt == model["opt"]["xml"].encode() and digest(opt) == parse(inputs["mapping"])["optSha256"],
          "Template identity")
    return opt


def render(inputs, form, draft=None, policies=None):
    body = {"questionnaire": parse(form), "mapping": parse(inputs["mapping"]),
            "context": parse(inputs["context"]), "draft": draft, "policies": policies}
    rendered = subprocess.run(["node", HERE / "render.mjs"], input=dump(body), timeout=15,
                              check=True, capture_output=True).stdout
    result = parse(rendered)
    check(dump(result["response"]) == dump(draft or parse(inputs["response"])), "Displayed answers")
    return result["response"], result["previewSha256"]


def convert(runtime, inputs, raw, forward):
    source, target = ("response", "composition") if forward else ("composition", "response")
    args = ("measurements", source, target, inputs["context"], "2026-12-18", raw)
    result, artifact = runtime.convert(*args)
    report = review(result, inputs)
    check(len(result["trace"]) == 8 and digest(dump(result["trace"])) == TRACE, "Trace changed")
    check(report["coverage"] == COVERAGE and report["clinicalApproval"] is False and
          report["mapping"]["sha256"] == PINS["mapping"] and report["contextSha256"] == PINS["context"],
          "Mapping, context or coverage")
    check(artifact == dump(parse(inputs["composition" if forward else "returned"])), "Conversion changed")
    runtime.replay(dump(result), *args)
    return result, artifact


def populate(runtime, inputs, retrieved):
    # Use the actual readback, never the previous offline request's historical snapshot.
    context = parse(inputs["context"])
    request = {
        "sdcVersion": "4.0.0", "case": "measurements",
        "launch": {"subject": context["subject"], "authored": LAUNCH},
        "policy": {"maxAgeHours": 48, "stale": "exclude", "conflict": "reject",
                   "fields": {"height": "read-only", "steps": "when-absent", "remark": "editable"}},
        "contexts": {"snapshot-1": context},
        "source": {"records": [{"id": "snapshot-1", "composition": parse(retrieved)}]},
    }
    source, saved = runtime.work / "population.json", runtime.work / "draft.json"
    source.write_bytes(dump(request))
    args = ["populate", source, "2026-12-19"]
    issued = DATA["command"]([*runtime.java, "sdc", *args])
    saved.write_bytes(issued)
    result = parse(issued)
    report = review(result, inputs)
    check(report["clinicalApproval"] is False and report["sourceSha256"] == digest(source.read_bytes())
          and result["coverage"] == COVERAGE, "Population provenance")
    record, = result["sources"]
    check(record["compositionSha256"] == digest(retrieved) and record["contextSha256"] == digest(dump(context)),
          "Population source binding")
    check((record["id"], record["ageSeconds"], record["decision"]) == ("snapshot-1", 87300, "selected"),
          "Source selection")
    draft = DATA["command"]([*runtime.java, "sdc-export", *args, saved])
    expected = dict(parse(inputs["response"]), authored=LAUNCH, status="in-progress")
    check(digest(draft) == report["targetSha256"] and dump(parse(draft)) == dump(expected), "Draft mismatch")
    return draft, result


def check_protected(runtime, inputs, draft, population):
    """Attempt two prohibited edits, offline only. Neither attempt may produce a Composition."""
    request = parse(read(runtime.work / "population.json"))
    context = dict(parse(inputs["context"]), authored="2026-12-19T10:30:00+01:00")
    path = runtime.work / "changed.json"
    for index in (0, 1):
        attempt = dict(parse(draft), authored=context["authored"], status="completed")
        answer = attempt["item"][0]["item"][index]["answer"][0]
        if index == 0:
            answer["valueQuantity"]["value"] = 170
        else:
            answer["valueInteger"] = 1
        path.write_bytes(dump({"sdcVersion": "4.0.0", "population": request, "populationId": population["populationId"],
                               "response": attempt, "context": context}))
        result = subprocess.run([*runtime.java, "sdc", "compose", path, "2026-12-19"], cwd=ROOT,
                                capture_output=True, stdin=subprocess.DEVNULL, timeout=45)
        check(result.returncode == 3 and not result.stderr and
              parse(result.stdout) == {"status": "blocked", "code": "PROTECTED_ANSWER_CHANGED"},
              "Protected answer control")


class Validator:
    def __init__(self, folder, cache, opt):
        self.opt = opt
        self.template = SDK["OPT"]["parse"](opt)
        schema, jars = SDK["prepare"](cache, False)
        schema.assertValid(self.template)
        for element in self.template.iter():
            element.tag = etree.QName(element).localname
        self.inspect = SDK["compile_probe"](str(folder), jars)

    def composition(self, data):
        result = self.inspect(self.opt.decode(), {"checked": data.decode()})
        check(result["templateId"] == self.template.findtext("template_id/value")
              and result["webTemplate"] == "2.3", "SDK projection")
        checks = SDK["CHECKS"]
        findings = checks["results"](self.template, data, result["samples"]["checked"])
        check(checks["clean"](findings), "Composition validation")
        return findings

    def server_record(self, raw):
        # Only after strict comparison of the entire tree, including the UID.
        sample = self.inspect(self.opt.decode(), {"checked": raw.decode()})["samples"]["checked"]
        check(sample["rmViolations"] == 0 and sample["templateViolations"] == 0, "Stored RM or template")
        SDK["CHECKS"]["direct_opt"](self.template, parse(raw))
        return {"rmViolations": sample["rmViolations"], "templateViolations": sample["templateViolations"]}


def validate_fhir(folder, resources):
    """Require a per-file outcome for each exact resource including server-assigned metadata."""
    hl7 = FHIR["HL7"]
    hl7["prepare"](Path(os.environ["POC_CACHE"]).resolve(), folder, False)
    records = {}
    for name, raw in resources.items():
        (folder / name).write_bytes(raw)
        records[name] = {}
    subprocess.run(["java", "-Xmx2g", f"-Duser.home={folder}", f"-Djava.io.tmpdir={folder}",
                    "-Duser.language=en", "-Duser.country=US", "-Djavax.xml.accessExternalDTD=",
                    "-Djavax.xml.accessExternalSchema=", "-jar", hl7["JAR"], "-version", "4.0.1",
                    "-tx", "n/a", "-no-http-access", "-allow-example-urls", "true", "-ig", "form.json",
                    "-questionnaire", "required", "-output", "results.json", *records],
                   cwd=folder, timeout=180, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    FHIR["collect"](FHIR["decode"]((folder / "results.json").read_bytes()), records)
    warnings = {}
    for name, record in records.items():
        extra = {"warning/language-terminology-warning": 1} if name == "form.json" else {"warning/offline-code-warning": 2}
        check(record["matchedExpectation"] and record["messages"] == {"warning/dom-6": 1, **extra},
              "Review HL7 diagnostics")
        warnings[name] = record["messages"]
    return warnings
