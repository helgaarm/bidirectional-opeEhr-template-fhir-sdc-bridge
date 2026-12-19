# openEHR COMPOSITION JSON for synthetic answers

The [composition adapter](../../core/src/main/java/org/openehr/bridge/CompositionData.java) reads and writes one event COMPOSITION containing one EVALUATION with an ITEM_TREE. This is a closed subset of canonical openEHR JSON for RM 1.1.0. The [binding plan](../../core/src/main/java/org/openehr/bridge/DataPlan.java) admits two test mappings, [medicines](../../examples/data/medicines/mapping.json) and [measurements](../../examples/data/measurements/mapping.json). Each ties a versioned Questionnaire to an exact draft OPT. Neither mapping has clinical approval.

## Header and context

The plan supplies the template and archetype identifiers, names and node paths. Both archetype roots use their full archetype ID as `archetype_node_id` and repeat it in `archetype_details.archetype_id.value`. Only the COMPOSITION carries `archetype_details.template_id`. Every object has an explicit `_type`. Each named RM object has a `DV_TEXT` name matching the plan. The adapter resolves a node by ID within its parent before checking the name.

The [explicit context](../../examples/data/medicines/context.json) supplies the remaining header values. The examples illustrate the local profile.

| RM location | Context and representation |
|---|---|
| Both archetype roots | `rmVersion` supplies `archetype_details.rm_version`. Both use `language` as an `ISO_639-1` code. |
| COMPOSITION | `territory` uses `ISO_3166-1`. The category uses `categoryCode` and `category` as the openEHR term 433, event. |
| `composer` | A `PARTY_IDENTIFIED` carrying only the supplied `composerName` as its name. No identity lookup is performed. |
| `context` | An `EVENT_CONTEXT` with `startTime` as a `DV_DATE_TIME`, retaining its offset. The setting uses `settingCode` and `setting` as the openEHR term 238, other care. |
| `content[0]` | The EVALUATION uses `encoding` as an `IANA_character-sets` code and `subjectRole` as `PARTY_SELF`. |

The [QuestionnaireResponse](instance-response.md) subject reference, completion status and authored timestamp stay in the external context. A `PARTY_SELF` role alone cannot recover a patient reference. The event starts at 10:00 in the example and the response was authored at 10:30. Converting back requires the same context. The bridge cannot verify the subject of an EHR, infer a measurement time from a submission time or create record identifiers and audit history.

## Reading the tree

The adapter walks `content[0].data.items` in plan order. Repetition belongs to the current parent occurrence. A missing optional child remains absent. Explicit nulls, empty groups, empty answers, `null_flavour` and `null_reason` block this conversion. The [common answer checks](../../core/src/main/java/org/openehr/bridge/AnswerLedger.java) apply the requiredness, type and repetition constraints at each level. The bridge accepts at most 100 occurrences of a group or values of a question within one parent, with a combined limit of 256 group occurrences and answers.

| Form type | RM representation | Preservation rule |
|---|---|---|
| Group | CLUSTER with `items` | Emit one CLUSTER per occurrence, even for consecutive groups with the same ID. |
| Boolean | ELEMENT with `DV_BOOLEAN.value` | Require a JSON boolean. Preserve `false`. |
| Integer | ELEMENT with `DV_COUNT.magnitude` | The step count accepts a nonnegative signed 32-bit integer token, including zero. |
| String or text | ELEMENT with `DV_TEXT.value` | Keep accepted text verbatim. Require nonblank text of at most 4,096 UTF-16 code units without carriage returns. Only the plan can distinguish the two form types. |
| Quantity | ELEMENT with `DV_QUANTITY` | Keep numeric `magnitude`, exact case-sensitive UCUM `units` and integral `precision`. The measurement mapping accepts only positive heights in `cm`. The draft OPT alone supplies no unit constraint. |

The [medicines example](../../examples/data/medicines/composition.json) contains two `at0004` CLUSTERs. Only the first contains the `at0006` note. In the [measurements example](../../examples/data/measurements/composition.json) the first `at0002` CLUSTER has two consecutive `at0005` ELEMENTs. These become two ordered values of one question. The second CLUSTER starts its own list of values. The bridge neither sorts answers nor combines occurrences across parents.

The first height has this representation.

```json
{"_type":"DV_QUANTITY","magnitude":171.20,"units":"cm","precision":2}
```

The internal magnitude is the string `"171.20"`. The bridge uses plain decimals with at most 12 significant digits and zero to four fractional places. The number of fractional places must equal `precision`, including trailing zeroes. The bridge rejects a value of `171.2` with precision 2. Keep the original decimal tokens when passing JSON between applications. Binary floating-point parsing or automatic removal of trailing zeroes can change a valid record before the bridge sees it.

## Validation and limits

On import the adapter regenerates the complete COMPOSITION from the plan, context and extracted answers. It compares object fields, types, array order, scalar values and decimal scale. A changed identifier, additional entry, unsupported metadata or mismatched context blocks the entire result. Object member order, escapes and whitespace can change on output. The [Java tests](../../core/src/test/java/org/openehr/bridge/CompositionDataTests.java) compare both fixtures with their response graphs and exercise malformed variants, including removal and null substitution of each field.

The [independent checks](../../validation/instances/openehr/evidence.json) recorded no RM or template violations for either example using Archie 3.13.0 and EHRbase SDK 2.37.0. Negative controls show why the bridge checks its own contract. The SDK checks allowed a changed template ID and an incorrect quantity precision. SDK serialization also omitted concrete `_type` fields on ARCHETYPED, ARCHETYPE_ID and TEMPLATE_ID and emitted `171.2` with precision 2. The strict reader requires the original explicit representation. These tests cover two synthetic drafts and establish no general RM, terminology, clinical or server conformance.

## Published sources

The [source register](../research/evidence/openehr-sources.tsv) records retrieval on 2026-12-18 and hashes for these publications.

- RM 1.1.0 [EHR](https://specifications.openehr.org/releases/RM/Release-1.1.0/ehr.html), [Common](https://specifications.openehr.org/releases/RM/Release-1.1.0/common.html), [Data Structures](https://specifications.openehr.org/releases/RM/Release-1.1.0/data_structures.html) and [Data Types](https://specifications.openehr.org/releases/RM/Release-1.1.0/data_types.html) define the record structure, subject roles and quantity semantics.
- [Support Terminology 3.0.0](https://specifications.openehr.org/releases/TERM/Release-3.0.0/SupportTerminology.html) supplies the code set identifiers and the event and care setting terms.
- [ITS-REST 1.1.0 Overview](https://specifications.openehr.org/releases/ITS-REST/Release-1.1.0/overview.html) describes canonical JSON naming and type discrimination. Requiring an explicit discriminator on every object is a bridge rule. See the [specification review](../research/openehr-ecosystem.md) for the development status of ITS-JSON.
