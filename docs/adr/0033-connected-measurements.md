# 0033 · Connect one synthetic measurement pair in an isolated test

Accepted on 20 December 2026 for the test harness. The published preview and production boundaries remain unchanged.

## Decision

Use the [Measurement notes agreement](../../examples/data/measurements/mapping.json), the existing loopback model conversion API and the existing Java data and SDC engines. Run real [Blaze 1.14.0](https://github.com/samply/blaze/tree/v1.14.0) and [EHRbase 2.40.0](https://github.com/ehrbase/ehrbase/tree/v2.40.0) in an ephemeral sandbox. Keep transport outside the core. Neither the workbench nor the converter gains a configurable storage destination.

The [offline exercise](../tutorials/runtime-assessment.md) remains useful for reproducible local validation. Its SQLite store cannot check server identity fields, REST versioning, cross-EHR access, post-restart data or changes in serialization. Connecting to public test servers would expose the submitted resources and make a clean initial state difficult to verify.

The original R4 Questionnaire determines the draft template's identity through the exact source digest. Register that same pair and verify both server copies. Use the form read from Blaze to render and collect the fixed test answers. Never rebuild the template from Blaze's additional administrative fields. The storage draft is an EVALUATION of form answers. The word “height” does not authorize reuse as a clinical OBSERVATION. Keep the same versioned agreement, clinical context and [conversion warning](0029-conversion-warning.md) in each applicable bridge operation.

## Readback policy

| Boundary | Accepted difference | Required evidence |
|---|---|---|
| Blaze | Logical `id`, `meta.versionId`, `meta.lastUpdated`, JSON formatting and member order | Submitted logical ID, ETag, exact history URL, equal latest and versioned bytes. Require exact remaining data including the versioned canonical, answer order and decimal scale. |
| EHRbase template | XML declaration and empty element syntax | Check the reviewed server digest before parsing and require canonical XML equality to the API export. |
| EHRbase Composition | Generated version UID, five omitted RM type discriminators and a trailing zero omitted from the first magnitude | Compare ETag, expected system name, version, object and full UID routes, then check the complete tree. Use the surviving DV_QUANTITY precision only when no rounding is required. Require exact normalized equality and preserve the raw difference in evidence. |
| Source identity and time | A Composition lacks the external FHIR reference and authored time | Bind one synthetic Patient to the first test EHR for this run only. Keep the original execution context and the following day's launch separate. Check the selected source and context digests. Ignore administrative timestamps for clinical timing. |

These allowances are assertions about this pair and these releases only. Unexpected server changes stop the test. A new serializer behavior, template, terminology or patient linkage needs separate review. No server-generated value can fill a missing clinical field. The raw Composition and the normalized copy both undergo distinct checks.

## Scope and consequences

The [pilot](../tutorials/connected-pilot.md) exercises a headless form model, fresh synthetic data collection, native storage, prepopulation and two protected-answer refusals. It exposes no clinical write API. An ephemeral basic-auth test on one side and process isolation on the other give no evidence of operational access control, consent, tenant separation or patient matching. A test can pass while all [readiness requirements](../../validation/readiness/assessment.json) remain open. Do not submit an automatically carried-forward value as a new observation. Keep [independent clinical review](../clinical/review.md) separate.

## Evidence consulted on 20 December 2026

- [FHIR R4 REST interactions](https://hl7.org/fhir/R4/http.html) and [QuestionnaireResponse](https://hl7.org/fhir/R4/questionnaireresponse.html) describe resource history, conditional interactions, canonical links and nested answers.
- openEHR ITS-REST 1.0.3 [Definition](https://specifications.openehr.org/releases/ITS-REST/Release-1.0.3/definition.html) and [EHR](https://specifications.openehr.org/releases/ITS-REST/Release-1.0.3/ehr.html) describe template registration, EHR creation and Composition version identifiers.
- The pinned [database bootstrap](https://github.com/ehrbase/ehrbase/blob/v2.40.0/createdb.sql), [image references](../../validation/pilot/sandbox.py) and [observed results](../../validation/pilot/evidence.json) document this implementation. A successful interaction does not certify conformance to an entire specification.
