# Why the activity draft still has two SDC errors

The [independent Questionnaire](../../examples/scoped-inputs/independent.json) supplies a business version, `1.2.0`. It supplies neither a canonical identifier nor a rule for ordering versions. **Both require publisher evidence.** A title, file digest or local identifier cannot establish a canonical. A version that resembles SemVer cannot establish a comparison policy. Dropping the supplied version would lose information and leave the URL error.

The [recorded HL7 Validator 7.0.10 results](../../validation/authoring/activity-narrative.json) show both errors at `Questionnaire` on the original and the narrated copy when explicitly checking `http://hl7.org/fhir/uv/sdc/StructureDefinition/sdc-questionnaire|4.0.0`. The [narrative and English fragment checks](independent-family-review.md#trace-the-narrative-warning) address separate warnings. The profile run used selected definitions with HTTP and the terminology server disabled. A validator cannot verify who controls a canonical or whether the publisher follows a declared algorithm.

## Where each requirement comes from

| Definition on FHIR R4 4.0.1 | `url` | `version` | Effect on the draft |
|---|---|---|---|
| [Base Questionnaire](https://hl7.org/fhir/R4/questionnaire-definitions.html) | 0..1 | 0..1 | Neither error follows from base R4. |
| [SDC 3.0.0](https://hl7.org/fhir/uv/sdc/STU3/StructureDefinition-sdc-questionnaire.html) | 1..1 | 0..1 | Requires a URL. Its snapshot has no `sdc-2` algorithm rule. |
| [SDC 4.0.0 common parent](https://hl7.org/fhir/uv/sdc/STU4/en/StructureDefinition-sdc-questionnairecommon.html) | 0..1 | 0..1 | Abstract. Introduces `sdc-2` and `sdc-3` at the Questionnaire root. |
| [SDC 4.0.0 regular Questionnaire](https://hl7.org/fhir/uv/sdc/STU4/en/StructureDefinition-sdc-questionnaire.html) | 1..1 | 0..1 | Adds the URL minimum and inherits both algorithm rules. Draft status gives no exemption. |
| [SDC 4.0.0 adaptive Questionnaire](https://hl7.org/fhir/uv/sdc/STU4/en/StructureDefinition-sdc-questionnaire-adapt.html) | 0..0 | 0..0 | A separate child of the common profile for a response-specific contained form. `sdc-adapt-1` checks the response’s `#id` reference. This standalone form is outside that case. |

The regular profile’s **URL minimum** explains `Validation_VAL_Profile_Minimum`. [Questionnaire.url](https://hl7.org/fhir/R4/questionnaire-definitions.html#Questionnaire.url) is an absolute URI that must stay the same across servers. It should be globally unique and point to the authoritative publication. The separate `cnl-1` warning on that element checks `exists() implies matches('^[^|# ]+$')`. A versioned canonical reference can use `[url]|[version]`. Keep that suffix out of the URL itself.

The author manages [Questionnaire.version](https://hl7.org/fhir/R4/questionnaire-definitions.html#Questionnaire.version) separately from the server’s `meta.versionId`. The common profile marks the version and the `versionAlgorithm` extension slice Must Support, both 0..1. Its error invariant `sdc-2` **requires the algorithm extension when the version element exists**.

```fhirpath
version.exists() implies extension.where(url='http://hl7.org/fhir/StructureDefinition/artifact-versionAlgorithm').exists()
```

Only the Questionnaire’s own `extension` collection counts. An item, primitive, contained resource or enclosing response cannot supply this extension on its behalf. The rule tests presence only. It has no reverse implication and no contained-resource exception.

The separate `sdc-3` best-practice **warning** prefers SemVer for package tooling. Its `all()` is true for an empty collection. For each matching extension it tests the Coding system and code, independently of the version string.

```fhirpath
extension.where(url='http://hl7.org/fhir/StructureDefinition/artifact-versionAlgorithm').all(value.ofType(Coding).where(system='http://hl7.org/fhir/version-algorithm' and code='semver').exists())
```

## How the extension is represented

The SDC 4.0.0 profiles above are active, trial use, FHIR maturity level 4. The [SDC package](https://hl7.org/fhir/uv/sdc/STU4/package.tgz) and the slice’s `type.profile` select [R4 Extensions 5.3.0-ballot-tc1](https://packages.fhir.org/hl7.fhir.uv.extensions.r4/5.3.0-ballot-tc1). Its `artifact-versionAlgorithm` definition is draft, maturity level 1, targeting **FHIR 4.0.1**. Use the exact, unversioned extension URL in `sdc-2`. The package version belongs to the profile reference.

The extension prohibits nested extensions and requires exactly one `value[x]`. The two JSON choices have different meanings.

- `valueCoding` has an [extensible binding](https://hl7.org/fhir/R4/terminologies.html#extensible) to [VersionAlgorithm](https://hl7.org/fhir/R5/valueset-version-algorithm.html). Use a matching code when the set covers the intended algorithm. The ballot contains the ValueSet and [CodeSystem](https://hl7.org/fhir/R5/codesystem-version-algorithm.html) at 5.0.0. The system defines `semver`, `integer`, `alpha`, `date` and `natural`. Membership alone establishes no publisher choice.
- `valueString` denotes a FHIRPath comparator over `%version1` and `%version2`. The definition describes a negative result for a newer first version, positive for a newer second one and zero for indeterminate order. A plain scheme name conveys no such expression. This review evaluates no supplied expression.

The ballot’s **context and usage guidance diverge**. It lists `Questionnaire` as an allowed context without a version qualifier. Its `purpose` nevertheless recommends the cross-version extension for resources that acquired the native element in [R5](https://hl7.org/fhir/R5/questionnaire-definitions.html), including Questionnaire. Substituting a different extension URL on this versioned draft would fail the literal `sdc-2` test. Native R5 `versionAlgorithmCoding` and `versionAlgorithmString` are unavailable on R4. The [base validator dependency 5.2.0](https://packages2.fhir.org/packages/hl7.fhir.uv.extensions.r4/5.2.0) declares the broader `Resource` context. The [scoped checks](../../validation/authoring/validate_scoped.py) additionally load the ballot definition and vocabulary. Keep this dependency distinction visible when comparing validator results.

## Inspect the packages offline

Inspected on **2026-12-19 UTC** using sources retrieved on **2026-12-18 UTC**. See the [FHIR and SDC register](evidence/fhir-sources.csv), [ballot register, row X4](evidence/mapping-standards.tsv), [base lock](../../scripts/hl7-validator.lock.json), [release locks](../../formats/validation/packages.lock.json) and [selected member hashes](../../validation/authoring/scoped-standards.json). Archive hashes and all 17 selected member hashes matched. The comparison includes the [R4](https://hl7.org/fhir/R4/hl7.fhir.r4.core.tgz), [R5](https://hl7.org/fhir/R5/hl7.fhir.r5.core.tgz) and [STU 3](https://hl7.org/fhir/uv/sdc/STU3/package.tgz) archives. Only R4 with STU 4 was the target of the recorded profile run.

From the repository root, use the [release cache](fhir-versions-validation.md#reproduce-the-hl7-checks) and [ballot archive](scoped-validation.md#reproduction). This reads verified archives in memory and prints selected definitions. For instance validation, see the [activity reproduction](independent-family-review.md#reproduce-the-checks).

```bash
python3 -IB - <<'PY'
from hashlib import sha256
from pathlib import Path
import io, json, os, tarfile

cache = Path(os.environ.get("POC_CACHE", ".cache/hl7"))
ballot = Path(os.environ.get("SCOPED_EXTENSIONS", cache / "hl7.fhir.uv.extensions.r4-5.3.0-ballot-tc1.tgz"))
base = json.loads(Path("scripts/hl7-validator.lock.json").read_bytes())
formats = json.loads(Path("formats/validation/packages.lock.json").read_bytes())
selected = json.loads(Path("validation/authoring/scoped-standards.json").read_bytes())["hl7"]["selectedResources"]
pins = {(p["name"], p["version"]): p["sha256"] for p in base["packages"] + formats["packages"] + formats["sdc"]}
pins["hl7.fhir.uv.extensions.r4", "5.3.0-ballot-tc1"] = selected["extensionsR4"]["sha256"]

def inspect(path, name, version, *stems):
    data = path.read_bytes()
    if sha256(data).hexdigest() != pins[name, version]:
        raise SystemExit(f"Unexpected digest for {path}")
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as archive:
        for entry in selected.values():
            if entry["sha256"] == pins[name, version]:
                for member, digest in (entry["definitions"] | entry.get("terms", {})).items():
                    if sha256(archive.extractfile("package/" + member).read()).hexdigest() != digest:
                        raise SystemExit(f"Unexpected digest for {member}")
        for stem in ("package", *stems):
            d = json.load(archive.extractfile("package/" + stem + ".json"))
            print(stem, d["version"], d.get("fhirVersion", d.get("fhirVersions")), d.get("status", ""))
            for x in d.get("extension", []):
                if x["url"].endswith(("structuredefinition-fmm", "structuredefinition-standards-status")):
                    print(x["url"].split("/")[-1], x.get("valueCode", x.get("valueInteger")))
            if stem == "package":
                print(d.get("dependencies", {}))
            if stem.endswith("versionAlgorithm"):
                print(d["purpose"], [c for c in d["context"] if c["expression"] in ("Resource", "Questionnaire")])
            if "compose" in d:
                print(d["url"], d["compose"])
            for e in d.get("snapshot", {}).get("element", []):
                if e["id"] == "Extension":
                    print(e["comment"])
                if e["id"] in fields:
                    print(e["id"], e["min"], e["max"], e.get("mustSupport"), e["type"], e.get("binding", ""))
                for c in e.get("constraint", []):
                    if c["key"] in ("sdc-2", "sdc-3", "cnl-1", "sdc-adapt-1"):
                        print(e["id"], c["key"], c["severity"], c["expression"])
            if "concept" in d:
                print(d["url"], [c["code"] for c in d["concept"]])

fields = {"Questionnaire.url", "Questionnaire.version", "Questionnaire.extension:versionAlgorithm",
          "Questionnaire.versionAlgorithm[x]", "Extension.extension", "Extension.value[x]", "Extension.value[x]:valueCoding"}
q, ext = "StructureDefinition-sdc-questionnaire", "StructureDefinition-artifact-versionAlgorithm"
inspect(cache/"hl7.fhir.r4.core.tgz", "hl7.fhir.r4.core", "4.0.1", "StructureDefinition-Questionnaire")
inspect(cache/"hl7.fhir.uv.sdc-3.0.0.tgz", "hl7.fhir.uv.sdc", "3.0.0", q)
inspect(cache/"hl7.fhir.uv.sdc.tgz", "hl7.fhir.uv.sdc", "4.0.0", q+"common", q, q+"-adapt")
inspect(cache/"hl7.fhir.uv.extensions.r4.tgz", "hl7.fhir.uv.extensions.r4", "5.2.0", ext)
inspect(ballot, "hl7.fhir.uv.extensions.r4", "5.3.0-ballot-tc1", ext, "ValueSet-version-algorithm", "CodeSystem-version-algorithm")
inspect(cache/"hl7.fhir.r5.core.tgz", "hl7.fhir.r5.core", "5.0.0", "StructureDefinition-Questionnaire")
PY
```
