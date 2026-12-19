# Repeated details and measurement precision

**19 December 2026 UTC · Milestone 11 · synthetic engineering review.** A required group with two different fields survived both [scoped definition transfers](../mappings/scoped-review.md) with pinned companions. Both targets lost the ability to enforce the written measurement scale on their own. **An optional collection of two fields remains blocked.** The [replay](../../validation/authoring/verify_repeated_details.py) checked [ClinicalSample 0.3.0](../specifications/clinical-model.md) against the original and returned definitions. It created no QuestionnaireResponse or COMPOSITION.

## What belongs to one check?

The independently authored example permits two to four specimen checks for one synthetic patient. Each check owns a unique event ID, an effective time with minute precision, a separate recording time with second precision, performer and provenance. Both children inherit that context through the exact parent occurrence ID. The first two checks share the same local clock reading and are an hour apart.

| Check | Effective time on 27 October 2024 | Mass | Container sealed |
|---|---|---|---|
| A | `02:30+02:00` | `1.200 kg` | Explicit false |
| B | `02:30+01:00` | `0 g` | Explicitly empty field |
| C | `02:45+01:00` | `5.000 kg` | Field with reason `urn:example:synthetic-absence`, version `1`, code `withheld` |
| D, optional-collection control only | `02:50+01:00` | No field | No field |

Each present collection needs exactly one mass and one seal field. A check and its two fields use three occurrence IDs. Check D has only its own ID. It consumes no child identity. The three-check sample has nine rows and the four-check variant has ten.

The [recorded controls](../../validation/authoring/repeated-details.json) include a wrong parent, duplicate occurrence and event IDs, a different patient, an inherited context override, missing recording time, a recording timestamp substituted for event time and a missing offset. All failed. Moving just one child to a previous check violated the totals and the per-field counts for both checks. Providing two masses met the total but failed the field counts. An unanswered field without an explicit state, simultaneous false and withheld, and the wrong reason version all failed.

**Swapping false and withheld between A and C passed the definition check.** Both answers are permitted at both occurrences. The ordered sample digest changed. A definition digest alone cannot establish that a particular answer stayed with its event. A future record route would need independently reviewed evidence for the ordered sample, identities, time and native values.

## Which units and magnitudes pass?

These limits deliberately exercise different endpoints. They carry no clinical recommendation. Match UCUM system `http://unitsofmeasure.org`, version `2.2` and case-sensitive code first. The driver compares Python Decimal values and written scales independently of Java.

| Code | Synthetic constraint | Accepted | Refused |
|---|---|---|---|
| `g` | Integral, 0 through 5000 inclusive | `0`, `5000` | `0.0`, `5001` |
| `kg` | Exactly three fractional digits, above 0 through 5 inclusive | `0.001`, `1.200`, `5.000` | `0.000`, `1.2`, `1.2000`, `5.001` |

A different system, version `2.1`, `Kg` and even the valid mass code `mg` were outside the model. The sample schema separately rejected `1,200`, `1.2E0` and an unquoted integer. No conversion, rounding, padding or decimal separator substitution took place.

## What each target carries

| Property | R4 4.0.1 Questionnaire | openEHR OPT XML v1 |
|---|---|---|
| Group and children | Required repeating `visit` group with `minOccurs=2`, `maxOccurs=4` and child link IDs `weight` and `seal`. Collection rules travel in the companion. | `CLUSTER at0002` occurs two to four times. Its required ordered items list has cardinality two. Each child ELEMENT occurs once. The [evidence](../../validation/authoring/repeated-details.json) includes full paths. |
| Mass | Required Quantity question with two versioned `questionnaire-unitOption` Codings. Bounds, endpoint inclusions and both precision modes travel in `unitLimits`. | Required `DV_QUANTITY` value at `at0003`. The companion carries the entire ordered unit list and constraints. |
| Seal | Optional Boolean answer. The companion restores field minimum one via `presentMin`, empty permission and the reason triple. | `at0004` has optional `DV_BOOLEAN` value existence. The companion declares the permitted states. A missing value supplies no valid null flavour. |
| Context | The companion carries subject, scope and time rules. | The companion carries those rules and the authored view. The provisional EVALUATION wrapper supplies no event identity. |

Both strict projections and both imports without companions were refused. Each paired import recovered the entire definition, retained the valid sample and refused the shortened `1.2 kg`. Changing the companion’s kilogram mode from exact to maximum failed its byte pin. Recomputing only that pin still gave `MANIFEST_CONFLICT` for SDC and `CLINICAL_LOCK` for OPT.

Each transfer reproduced the other target’s native bytes and companion JSON tree. **Preserve the actual companion bytes.** Going through SDC placed `label` ahead of `parentId` on presentation questions in the OPT companion. The direct OPT pin failed with `MANIFEST_LOCK`. The separately pinned transferred companion restored the same definition. JSON object member order can change while the array order and declarations agree.

## Where the policies stop

Two separately validated clinical-only variants permit an absent collection. The second uses two Boolean fields to isolate the child limit. In each, inserting children under an absent collection failed the sample check. The proposed Questionnaire layout was selected explicitly. Neither policy returned a draft or companion on refusal.

| Optional details | Ordinary Questionnaire | Ordinary OPT | [Explicit absence](../mappings/explicit-absence.md), both formats |
|---|---|---|---|
| Mass and seal | `FHIR_EMPTY_GROUP` | `OPT_COLLECTION` | `SINGLE_BOOLEAN_ONLY` |
| Labelled and sealed | `FHIR_EMPTY_GROUP` | `OPT_COLLECTION` | `SINGLE_INHERITED_CHILD` |

The [R4 required-group rule](https://hl7.org/fhir/R4/questionnaire-definitions.html#Questionnaire.item.required) requires at least one child in a completed response. The [RM 1.1.0 CLUSTER](https://specifications.openehr.org/releases/RM/Release-1.1.0/data_structures.html#_cluster_class) requires items. The existing explicit absence expansion selects one alternative for one inherited Boolean. Requiring children, dropping an event or inventing a placeholder answer would change the source.

## Independent checks and limits

* HL7 Validator 7.0.10 accepted the draft under R4 and the [SDC 4.0.0 Questionnaire profile](https://hl7.org/fhir/uv/sdc/STU4/en/StructureDefinition-sdc-questionnaire.html). SDC emitted two informational slice messages for the occurrence extensions. Both runs detected a duplicate link ID with `que-2`. The [local language and UCUM fragments](validation-diagnostics.md#check-the-earlier-scoped-forms-separately) covered English, grams and kilograms only.
* The [ITS-XML 1.0.2 schema](https://specifications.openehr.org/releases/ITS-XML/Release-1.0.2/components/ALL/Template.xsd) and XMLBeans 3.1.0 accepted the OPT. EHRbase SDK 2.37.0 returned the expected Web Template 2.3 paths and types. Both XML checks refused a missing template ID.
* Raising the maximum from four to five independently in each draft passed both HL7 runs and both XML checks. The direct Questionnaire and XML comparisons each rejected the altered bound. Native validation cannot confirm whether an authored requirement survived.

Published sources were retrieved on 18 December 2026 UTC, as recorded in the [openEHR](evidence/openehr-sources.tsv), [FHIR and SDC](evidence/fhir-sources.csv) and [mapping](evidence/mapping-standards.tsv) registers. The [R4 core package](https://hl7.org/fhir/R4/hl7.fhir.r4.core.tgz) was checked offline against the [lock](../../scripts/hl7-validator.lock.json). R4 [Quantity](https://hl7.org/fhir/R4/datatypes.html#Quantity) carries implicit precision but lacks a unit version field. The [unit option](https://hl7.org/fhir/R4/extension-questionnaire-unitoption.html) carries a Coding. A [maximum decimal count](https://hl7.org/fhir/uv/sdc/STU4/en/behavior.html#maxDecimalPlaces) cannot assert the exact lexical scale of a Quantity per unit. RM [DV_QUANTITY](https://specifications.openehr.org/releases/RM/Release-1.1.0/data_types.html#_dv_quantity_class) can carry precision, but a [separate SDK instance check](instance-openehr-validation.md) read back `171.20` as `171.2` while preserving precision 2. This experiment makes no native instance precision, rendering, clinical equivalence or deployment claim.

## Reproduce offline

Use the [locked scoped validation setup](scoped-validation.md#reproduction) with the same Java 21 core build, Python dependencies, SDK and HL7 caches, and pinned ballot extension package. HTTP and remote terminology are disabled. From the checkout root run

```bash
set -eu
umask 077
python3 -IB scripts/core.py build
python3 -IB validation/authoring/verify_repeated_details.py --check
```

The driver creates only private temporary fixtures. Use `--report` to inspect candidate evidence without changing the reviewed file. Keep the [earlier scoped results](scoped-validation.md) and [family-history record checks](composition-validation.md) separate. Clinical review is still required.
