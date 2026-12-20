# 0034 · Exchange independently authored 0.3.0 examples on isolated services

Accepted 20 December 2026 for a synthetic test only. [Run and inspect the exchange](../tutorials/independent-pilot.md).

## Decision

Exercise two independent [ClinicalModel 0.3.0](../specifications/clinical-model.md) definitions, three ordered samples and two native directions. Retain [the original pilot](0033-connected-measurements.md) as a separate regression. Reuse its disposable services, version checks, checked serialization and locked validators. Give the new test its own decoder. Leave the production library, web application, CLI policies, original models, refusal cases and release unchanged.

A two-sided replay can agree even when both writers make the same mistake. Supply a [hand-authored family pair](../../validation/authoring/verify_independent_records.py), a [separately written R4 response and event check](../../validation/pilot/measurement_review.py), and quantify representation changes separately from sample equality. A recovered sample must include every row in order, the right parent, versioned absence reason, identity, event context and timing. Its digest must match before re-encoding. A missing native value cannot be supplied from the reference bytes.

### Family history

Use the opt-in [absence-record agreement](0022-family-history-composition.md) with its original file pins and Java CLI receipts. One test starts from a 0.3.0 sample, the other from independently authored native records for that same definition. The patient supplies all answers. The EVALUATION concerns the patient's reported family history. The scoped context assigns each relative and each date. Identical labels or template identifiers cannot establish whose answer is present. A false Boolean is a value. A withheld answer uses a true technical marker. The absence of the entire details collection uses a different marker and consumes no child identity.

### Repeated observations

Use [one closed agreement](../../validation/pilot/observation-policy.json) with an explicit origin, Composition start time, synthetic roles, subjects, labels, technical keys, version and unit policy. The original [paired measurements](../../examples/clinical-models/paired-measurements.json) and [sample](../../examples/clinical-samples/paired-measurements.json) are unchanged. Require the two independent Java scoped projections to import with their pinned manifests and reproduce the full 0.3.0 definition. Their ordinary OPT uses EVALUATION. Neither scoped manifest authorizes record processing.

Derive a distinct, private, synthetic template and Questionnaire in the harness. Pin both digests. They have separate test identifiers and never replace the approved source projections. The example.org identifier is a test fixture only. It gives no publisher identity to any imported form. No public canonical, profile declaration, standard absence code or clinical concept crosswalk has been assigned.

| Decision | Reason and consequence |
|---|---|
| OBSERVATION → HISTORY → POINT_EVENT → ITEM_TREE | One ordered series with 2–4 events. The explicitly supplied origin, composition context and each event time have different roles. Minute precision and offsets must survive retrieval. SDK and EHRbase acceptance is implementation evidence. |
| One alternative per event | An ELEMENT contains a quantity or a distinct true technical marker. The technical codes in the mapping select an exact synthetic system, version and reason from the model. No implied RM null flavour. A missing, false, extra or competing marker fails. |
| Preserve the lower bound outside the pilot form | In the pinned HL7 run a group with child items and no direct answers triggers a minimum-answer diagnostic for each of three occurrences when minOccurs is 2. Keep the original extension on the original projection. Test a separate control with it, keep required, repeats and maxOccurs on the derivative, and validate the full 2–4 count against the model and OPT. A standalone renderer can therefore accept too few readings. |
| Keep event context separately | A companion contains identities and context with the mass values and reasons removed. Its digest is pinned independently. Use the QR group element id and the event time and position in the RM history. Preserve recorded time, performer, encounter, protocol, state and provenance separately. Never infer them from server metadata. |
| Produce two limited R4 Observation previews | The execution agreement supplies the two synthetic references and status. Use the declared field label as text. A minute-precision timestamp cannot supply the required FHIR seconds without an assumption. Keep effective time externally. Recorded time does not establish availability for issued. Withhold the third preview because the local reason has no approved clinical binding. Keep that event in the linked response and native record. |
| Verify the combined return | Reverse the two measured previews before joining by unique event identifier. Require both measured values, actor references, the third response marker and the complete linked context. Reject conflict or omission. The previews by themselves are insufficient to reconstruct the source. |

All new measurement conversion reports, including refusals, carry the unchanged [conversion warning](0029-conversion-warning.md). Outputs remain drafts. No workflow creates a new observation from carried-forward data. This adapter is deliberately outside generic import, extraction and rendering routes.

## Alternatives considered

- Discarding the third event, treating absence as zero or choosing a clinical code from a similar label would lose or invent meaning.
- Using the old Measurement notes storage shape would collapse the relationship between measurement time, recording time and event identity. A separate policy limits these assumptions to the pinned synthetic example.
- Replacing an original form or publishing an incomplete stand-alone clinical mapping would exceed the available evidence. The independent controls and the baseline remain reproducible.

## Primary references reviewed 20 December 2026

- [openEHR RM 1.1.0 OBSERVATION](https://specifications.openehr.org/releases/RM/Release-1.1.0/ehr.html#_observation_class), [HISTORY, EVENT and POINT_EVENT](https://specifications.openehr.org/releases/RM/Release-1.1.0/data_structures.html#_history_class), [ELEMENT](https://specifications.openehr.org/releases/RM/Release-1.1.0/data_structures.html#_element_class) and [DV_QUANTITY](https://specifications.openehr.org/releases/RM/Release-1.1.0/data_types.html#_dv_quantity_class).
- [RM DV_DATE_TIME](https://specifications.openehr.org/releases/RM/Release-1.1.0/data_types.html#_dv_date_time_class) and [BASE 1.2.0 time definitions](https://specifications.openehr.org/releases/BASE/Release-1.2.0/foundation_types.html#_time_definitions_class). Portability of minute-plus-offset serialization to other repositories is untested.
- FHIR R4 4.0.1 [QuestionnaireResponse](https://hl7.org/fhir/R4/questionnaireresponse-definitions.html), [Observation](https://hl7.org/fhir/R4/observation-definitions.html), [dateTime](https://hl7.org/fhir/R4/datatypes.html#dateTime) and [extensible terminology bindings](https://hl7.org/fhir/R4/terminologies.html#extensible).
- [Original scoped projections and versioned validation dependencies](../research/scoped-validation.md) and [family evidence](../research/composition-validation.md). The server and REST sources are in [ADR 0033](0033-connected-measurements.md#evidence-consulted-on-20-december-2026).
