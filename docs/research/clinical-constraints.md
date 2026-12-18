# Clinical constraints in independent authoring 0.3.0

**The [definition](../../schemas/clinical-model.schema.json) states what a [synthetic sample](../../schemas/clinical-sample.schema.json) must supply.** The [paired draft writers](../adr/0018-independent-authoring.md) accept only 0.2.0. [Scoped review](../mappings/scoped-review.md) adds a separate policy for 0.3.0. It requires explicit declarations on return. See the [native limits and refusal cases](scoped-validation.md).

## Whose observation, and when?

Use `scopeId` to locate the context requirements. For each repeat, distinguish occurrence and event identity, subject ID and role, respondent and performer. A shared prompt or position cannot identify a participant or pair two histories.

| Source requirement | openEHR RM 1.1.0 | FHIR R4 4.0.1 |
|---|---|---|
| Subject and role | [ENTRY](https://specifications.openehr.org/releases/RM/Release-1.1.0/ehr.html#_entry_class) distinguishes subject, information provider and other participants. The composition has its own composer. | [QuestionnaireResponse](https://hl7.org/fhir/R4/questionnaireresponse-definitions.html#QuestionnaireResponse.subject) distinguishes subject, respondent (`source`) and recorder (`author`). These fields apply to the response as a whole. |
| Encounter, method and state | [EVENT_CONTEXT](https://specifications.openehr.org/releases/RM/Release-1.1.0/ehr.html#_event_context_class) describes an encounter or activity. Protocol belongs to the care entry. State can have its own [observation history](https://specifications.openehr.org/releases/RM/Release-1.1.0/ehr.html#_observation_class) or accompany one event. | The response encounter concerns response creation. A different encounter, protocol or state per reading needs an explicit binding. |
| Effective point or interval | A [history](https://specifications.openehr.org/releases/RM/Release-1.1.0/data_structures.html#_history_class) requires an origin. A point carries event time. An [interval](https://specifications.openehr.org/releases/RM/Release-1.1.0/data_structures.html#_interval_event_class) requires end time, width and a coded math function. Start equals end minus width. Never infer a mean. | Observation `effective[x]` can carry a dateTime or [Period](https://hl7.org/fhir/R4/datatypes.html#Period). Period includes both endpoints and cannot directly express a half-open interval. Base [response answers](https://hl7.org/fhir/R4/questionnaireresponse-definitions.html#QuestionnaireResponse.item.answer.value_x_) lack a Period choice. |
| Recorded time | [Audit time](https://specifications.openehr.org/releases/RM/Release-1.1.0/common.html#_audit_details_class) records committal. Capture time needs its own evidence. | `authored` marks the last answer change. Observation `issued` marks availability. [Provenance.recorded](https://hl7.org/fhir/R4/provenance.html) concerns recording the activity. |

Preserve the declared precision and offset. [R4 dateTime](https://hl7.org/fhir/R4/datatypes.html#dateTime) requires seconds and a zone when hours and minutes appear. Padding with zeros can hide minute precision. [SDC 4.0.0 observation-based extraction](https://hl7.org/fhir/uv/sdc/STU4/en/extraction.html#obs-extract) describes inferring effective time from authored time for current answers. This model requires separate evidence. [Definition-based extraction](https://hl7.org/fhir/uv/sdc/STU4/en/extraction.html#definition-extract) can describe explicit time ranges.

## What must be present?

[AOM 1.4 §4.3](https://specifications.openehr.org/releases/AM/Release-2.3.0/AOM1.4.html#_c_attribute_class) separates attribute existence, total collection cardinality and occurrences of each child. A sibling can satisfy the total while a mandatory field is missing. Check each parent separately.

With coded absence allowed and `allowEmpty` false, a mandatory field must occur. Each occurrence carries exactly one typed value or one permitted absence code. An explicit empty marker requires `allowEmpty` true. Zero and false are values.

* [ELEMENT](https://specifications.openehr.org/releases/RM/Release-1.1.0/data_structures.html#_element_class) requires a value or a valid `null_flavour`. Optional `null_reason` adds detail. An empty marker supplies no flavour. A template requiring `value` rules out coded absence.
* [Questionnaire.item.required](https://hl7.org/fhir/R4/questionnaire-definitions.html#Questionnaire.item.required) concerns enabled items in a completed response. A skipped answer supplies no reason. The [absence extension](https://hl7.org/fhir/R4/extension-data-absent-reason.html) needs reviewed codes, placement and receiver behaviour. Observation invariant `obs-6` excludes simultaneous value and `dataAbsentReason`. SDC observation-based extraction cannot carry that reason.

## Which measurements satisfy the definition?

Match system, version and code exactly before applying each unit’s bounds and endpoint rules. Preserve trailing zeros. Requiring exactly two decimal places admits `1.20` and rejects `1.2`. A maximum of two admits both. The open interval `(1.20, 1.21)` contains no number at that scale.

* [DV_QUANTITY](https://specifications.openehr.org/releases/RM/Release-1.1.0/data_types.html#_dv_quantity_class) defaults to case-sensitive UCUM when the system is omitted. Optional precision counts decimal places. Zero means integral and −1 means unlimited. The [OPT v1 profile](https://specifications.openehr.org/releases/ITS-XML/Release-1.0.2/components/ALL/OpenehrProfile.xsd) pairs each unit string with optional magnitude and precision intervals. [Float endpoints](https://specifications.openehr.org/releases/ITS-XML/Release-1.0.2/components/ALL/BaseTypes.xsd) risk rounding. [SDK readback](instance-openehr-validation.md) changed `171.20` to `171.2` with precision still two.
* [Quantity](https://hl7.org/fhir/R4/datatypes.html#Quantity) distinguishes display, system and code. Both quantity types lack a dedicated unit version field. [SDC unit options](https://hl7.org/fhir/uv/sdc/STU4/en/behavior.html#unitOption) can list coded units. [Quantity bounds](https://hl7.org/fhir/uv/sdc/STU4/en/behavior.html#minQuantity) require UCUM and comparison in common units. Independent per-unit limits need separate checks. [maxDecimalPlaces](https://hl7.org/fhir/uv/sdc/STU4/en/behavior.html#maxDecimalPlaces) caps decimal answers. It cannot enforce exact scale on a Quantity.

## Evidence

Reviewed offline against publications retrieved on 2026-12-18 UTC. Digests match the [RM 1.1.0 and AM 2.3.0 register](evidence/openehr-sources.tsv), [ITS-XML 1.0.2 lock](../../comparison/fixtures/sources.lock.json), [FHIR and SDC register](evidence/fhir-sources.csv), [extension register](evidence/mapping-standards.tsv) and [R4 core lock](../../scripts/hl7-validator.lock.json). Observation findings use `package/StructureDefinition-Observation.json` in the [4.0.1 package](https://hl7.org/fhir/R4/hl7.fhir.r4.core.tgz). No terminology equivalence or clinical mapping was tested.
