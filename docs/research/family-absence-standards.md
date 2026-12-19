# Can standard absence codes replace the family-history markers?

**Independent Milestone 11 review · 19 December 2026 UTC · synthetic data only**

**Keep both markers under the existing policy.** The [definition](../../examples/clinical-models/family-history.json) gives no clinical definition of `withheld` that selects a standard code. Replacing the second marker with a coded missing value would also create a field where the [sample](../../examples/clinical-samples/family-history.json) has none. This review establishes no terminology equivalence or clinical approval.

| Within one relative | What must survive | Existing [R4](../../examples/absence-manifests/sdc.json) and [OPT](../../examples/absence-manifests/opt.json) alternatives |
|---|---|---|
| Present details and a Boolean | One `related` field identity with exactly the reported truth value | `related` or `at0005` carries true or false |
| Present details and a reason, relative A | One field identity, `statement`, with system `urn:example:synthetic-absence`, version `1`, code `withheld` | `bridge-reason-1` or `at0007` must be true |
| Absent details, relative B | The relative, event and `collectionPresent=false` survive. No field identity or reason exists | `bridge-absent` or `at0006` must be true |

The patient is the respondent in this sample. A marker says nothing about whether the patient reported the symptom. The [policy](../adr/0021-explicit-absence.md) enforces one alternative per repeat. The [ordered context](../../examples/absence-contexts/sdc.json) and sample digest bind the selected alternatives to the right people. A skipped question, disabled question, empty field, absent collection and negative answer cannot substitute for one another.

## FHIR R4 4.0.1

### Which element is missing?

The R4 [Data Absent Reason extension](https://hl7.org/fhir/R4/extension-data-absent-reason.html) is draft, maturity level 1. It describes missing content of **the element it extends**. Its [context](https://hl7.org/fhir/R4/defining-extensions.html#context) is `type=element`, `expression=Element`. Both the primitive `boolean` and `BackboneElement` derive from `Element`. That broad context does not choose a location for this form.

| Location inside the intended `family` repeat | Scope |
|---|---|
| `related` item → `answer[0]._valueBoolean.extension[0]` | Missing Boolean primitive value. The [primitive JSON rule](https://hl7.org/fhir/R4/json.html#primitive) renders the underscore property alone when the value is absent. Omit `valueBoolean`, including any JSON null or placeholder false. |
| `related` item → `answer[0].extension[0]` | Missing content of the answer object. This creates an answer backbone without selecting a Boolean value element. |
| `related` item → `extension[0]` | Missing content of the question item. The extension alone creates no answer. |
| `family` group → `extension[0]` | Missing content of the group. The extension alone identifies neither a particular child nor the model’s collection state. A group cannot itself answer a question. |

Use these as separate diagnostic cases. None is an alternative accepted by the [existing response reader](../../core/src/main/java/org/openehr/bridge/AbsenceResponse.java). R4 [missing-data guidance](https://hl7.org/fhir/R4/extensibility.html#Special-Case) distinguishes requiring an element from requiring its primitive value. [Answer value](https://hl7.org/fhir/R4/questionnaireresponse-definitions.html#QuestionnaireResponse.item.answer.value_x_) has cardinality `0..1` and must match the question type when supplied. [Linked responses](https://hl7.org/fhir/R4/questionnaireresponse.html#link) preserve hierarchy and link IDs. [Requiredness](https://hl7.org/fhir/R4/questionnaire-definitions.html#Questionnaire.item.required) concerns enabled items in completed responses. A required group needs at least one child. Here the group repeats and the three individual questions are optional. An extension’s presence cannot prove completion, a unique branch or correct handling by a renderer. The [original checks](absence-validation.md) used a linked **in-progress R4 response** and checked the SDC 4.0.0 **Questionnaire** profile separately.

### What the extension constrains

* Use a normal `extension` with fixed URL `http://hl7.org/fhir/StructureDefinition/data-absent-reason`. [Cardinality](https://hl7.org/fhir/R4/defining-extensions.html#cardinality) is `0..1` per host element. Nested extensions are prohibited. Its `value[x]` is `1..1`, type `code`, represented as `valueCode`.
* `ele-1` requires a value or children beyond an ID. `ext-1` requires exactly one of nested extensions and the extension’s own value. The R4 extension declares no `contextInvariant` excluding a scalar on the host. Reject a claim of missing Boolean paired with a Boolean, even false. [Response rule `qrs-1`](https://hl7.org/fhir/R4/questionnaireresponse.html#invs) excludes sibling `answer` and `item` arrays on one item. It does not enforce this missing-value rule.
* [Observation rule `obs-6`](https://hl7.org/fhir/R4/observation.html#invs) governs the dedicated `Observation.dataAbsentReason` and `Observation.value[x]`. It has no force on QuestionnaireResponse. [SDC STU4 observation-based extraction](https://hl7.org/fhir/uv/sdc/STU4/en/extraction.html#obs-extract) explicitly excludes capture of that Observation reason.

### Which codes are available?

The [required binding](https://hl7.org/fhir/R4/terminologies.html#required) targets `http://hl7.org/fhir/ValueSet/data-absent-reason|4.0.1`. The [R4 expansion](https://hl7.org/fhir/R4/valueset-data-absent-reason.html) uses version `4.0.1` of the complete, case-sensitive [CodeSystem](https://hl7.org/fhir/R4/codesystem-data-absent-reason.html) `http://terminology.hl7.org/CodeSystem/data-absent-reason`. Its 15 codes include two distinct possibilities that require additional facts.

| Code | Fact needed |
|---|---|
| `asked-declined` | The source was asked and declined to answer. |
| `masked` | Security, privacy or related restrictions prevented disclosure. HL7 cautions that revealing masking can itself compromise confidentiality. |
| `unknown`, `asked-unknown`, `temp-unknown`, `not-asked` | The value is unknown, with different evidence about questioning or workflow for the more specific codes. |
| `not-applicable`, `unsupported`, `as-text`, `error`, `not-a-number`, `negative-infinity`, `positive-infinity`, `not-performed`, `not-permitted` | Each asserts its own circumstance. For example, `not-permitted` concerns a value disallowed in context. It does not imply a refusal to answer. |

`withheld` is outside this set. A primitive `valueCode` carries neither the synthetic system nor its version. Replacing it with `valueCoding` violates the extension type. Changing the question answer itself to a Coding would also break the linked Boolean definition.

**Version distinction.** The core ValueSet’s `compose.include` omits the CodeSystem version. [HL7 Terminology 6.2.0](https://terminology.hl7.org/6.2.0/CodeSystem-data-absent-reason.html) supplies the same canonical and code strings with CodeSystem version `1.0.0`. The [locked R4 extensions pack 5.2.0](../../scripts/hl7-validator.lock.json) supplies the same extension URL with an unversioned ValueSet binding. The [separately selected ballot resources](../../validation/authoring/absence-standards.json) for the SDC Questionnaire omit this extension. A wire URL alone cannot identify which definition a tool resolved. The rules above use the published R4 core snapshot.

## openEHR RM 1.1.0

[Data Structures §§4.1 and 5.2.3](https://specifications.openehr.org/releases/RM/Release-1.1.0/data_structures.html#_element_class) place three optional attributes on an existing `ELEMENT`. Their individual cardinalities of `0..1` are subject to four invariants.

| Invariant | Consequence |
|---|---|
| `Inv_is_null_valid` | `is_null()` is true exactly when `value` is absent. A present `DV_BOOLEAN(false)` is a value. |
| `Inv_null_flavour_indicated` | Exactly one of `value` and `null_flavour` must be present. |
| `Inv_null_flavour_valid` | A null leaf needs a `DV_CODED_TEXT` whose `defining_code` belongs to the openEHR null flavours group. |
| `Inv_null_reason_valid` | `null_reason` may add detail only on a null leaf. It cannot replace the flavour. |

The [RM support constants](https://specifications.openehr.org/releases/RM/Release-1.1.0/support.html#_openehr_terminology_group_identifiers_class) identify terminology `openehr` and group `null flavours`. The invariant prints singular `Group_id_null_flavour`, while Support names the constant `Group_id_null_flavours`. [TERM 3.0.0 §3.2.7](https://specifications.openehr.org/releases/TERM/Release-3.0.0/SupportTerminology.html#_null_flavours) and its [English release XML](https://raw.githubusercontent.com/openEHR/specifications-TERM/Release-3.0.0/computable/XML/en/openehr_terminology.xml) identify group `null_flavours` with four active codes. The English rubrics are `271` no information, `253` unknown, `272` masked and `273` not applicable.

A test of `272` needs the [coded text](https://specifications.openehr.org/releases/RM/Release-1.1.0/data_types.html#_dv_coded_text_class) rubric `masked` and [CODE_PHRASE](https://specifications.openehr.org/releases/RM/Release-1.1.0/data_types.html#_code_phrase_class) with `terminology_id.value = "openehr"` and `code_string = "272"`. A bare [terminology identifier](https://specifications.openehr.org/releases/BASE/Release-1.2.0/base_types.html#_terminology_id_class) records no edition. Pin TERM separately from RM. Check membership in the group, since `433` (event) is a real openEHR code in a different group. Optional `null_reason` has type `DV_TEXT`, which permits a coded subtype. A text label alone cannot preserve the source triple. A coded detail would still require an independently justified flavour, an exact terminology identifier and a permitted carrier.

**Two further constraints matter here.**

1. [CLUSTER](https://specifications.openehr.org/releases/RM/Release-1.1.0/data_structures.html#_cluster_class) has a required items list. It has no leaf null attributes. Adding an ELEMENT with a flavour to relative B would consume a field identity. Under the [pinned OPT](../../validation/authoring/absence-standards.json), each of `at0005`, `at0006` and `at0007` occurs zero or one time, with exactly one child in total per `at0004`. Each selected ELEMENT requires `value` existence `1..1` of type `DV_BOOLEAN`. A null leaf can satisfy the RM and still fail this template.
2. The [locked ITS-XML 1.0.2 Structure.xsd](https://specifications.openehr.org/releases/ITS-XML/Release-1.0.2/components/ALL/Structure.xsd) requires one or more CLUSTER items. Its ELEMENT sequence allows optional `value` then optional `null_flavour`. This alone permits both or neither and offers no `null_reason` slot. Keep schema results separate from RM checks. Silently dropping the detail to fit XML would lose information.

## Recheck the sources

Published pages and tagged terminology XML were retrieved on 19 December 2026 UTC. The RM Data Structures, Data Types and TERM pages match the [source register](evidence/openehr-sources.tsv) rows `ds`, `types` and `terms`. The R4 extension and STU4 extraction pages match [rows EXT.3 and WORKFLOW.2](evidence/mapping-standards.tsv). I inspected the [R4 core package](https://hl7.org/fhir/R4/hl7.fhir.r4.core.tgz), two companion archives, the [schema](../../validation/instances/rmxml/schemas.lock.json) and the generated Questionnaire and OPT against their repository pins. These are source checks. They establish no validator outcome for a modified instance.

To repeat offline from the repository root, set `POC_CACHE` and `COMPARISON_CACHE` to the prepared cache directories and `TERM_XML` to a local copy of the linked English XML. This reads only the named files.

```bash
python3 -IB - <<'PY'
from hashlib import sha256
from pathlib import Path
from xml.etree import ElementTree as ET
import io, json, os, tarfile

def checked(path, expected):
    data = Path(path).read_bytes()
    assert sha256(data).hexdigest() == expected
    return data

lock = json.loads(Path("scripts/hl7-validator.lock.json").read_bytes())
pins = {p["name"]: p["sha256"] for p in lock["packages"]}
def read(name, kind):
    data = checked(Path(os.environ["POC_CACHE"]) / (name + ".tgz"), pins[name])
    with tarfile.open(fileobj=io.BytesIO(data)) as package:
        return json.load(package.extractfile("package/" + kind + "-data-absent-reason.json"))

core = "hl7.fhir.r4.core"
for name in (core, "hl7.fhir.uv.extensions.r4"):
    profile = read(name, "StructureDefinition")
    print(profile["version"], profile["context"])
    for e in profile["snapshot"]["element"]:
        print(e["id"], e["min"], e["max"], e.get("binding", {}).get("valueSet"))
print(read(core, "ValueSet")["compose"])
def codes(items):
    for item in items:
        yield item["code"]
        yield from codes(item.get("concept", []))
for name in (core, "hl7.terminology.r4"):
    system = read(name, "CodeSystem")
    print(system["url"], system["version"], list(codes(system["concept"])))

term = ET.fromstring(checked(os.environ["TERM_XML"],
    "a1a64cc8665afff3992b4c511997e8a8acd1a3706efc32b775894aaf601f0bcf"))
group = term.find("group[@openehr_id='null_flavours']")
print(term.attrib, group.attrib, [c.attrib for c in group])
pins = json.loads(Path("validation/instances/rmxml/schemas.lock.json").read_bytes())
path = Path(os.environ["COMPARISON_CACHE"]) / "v1/Structure.xsd"
schema = ET.fromstring(checked(path, pins["Structure.xsd"]))
for name in ("ELEMENT", "CLUSTER"):
    node = schema.find("{*}complexType[@name='" + name + "']")
    print(name, [e.attrib for e in node.findall(".//{*}element")])
PY
```

For the native definitions, follow the [fragment replay](absence-validation.md#standards-and-reproducibility) and compare `family-history.json` and `family-history.opt` with `hl7.questionnaireSha256` and `openEhr.template.optSha256` in the original evidence. Inspect the `family` children and the `at0004` items constraints directly. Any proposed replacement still needs an explicit source meaning, evidence of lossless return by occurrence, recipient behaviour and clinical review.
