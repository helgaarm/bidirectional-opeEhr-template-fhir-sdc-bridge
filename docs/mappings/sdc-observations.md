# Previewing Observations from synthetic readings

[SDC observation extraction](../../core/src/main/java/org/openehr/bridge/SdcObservations.java) takes a completed FHIR R4 4.0.1 QuestionnaireResponse, its Questionnaire, a versioned test mapping and explicit clinical context. It returns a **review-only transaction Bundle**. The two example requests each produce three Observations in reading order.

| Reading | Explicit effective time | Height | Step count | Remarks excluded |
|---|---|---|---|---|
| First | 10:00:00 +01:00 | 171.20 cm | 0 | 2 |
| Second | 10:15:00 +01:00 | 172.5 cm | Omitted | 1 |

Both readings are dated 2026-12-18. The response was authored at 10:30:00 +01:00. The caller explicitly confirms the same instant for issuance. Neither observation time comes from the response's authored time.

## Run the examples

Use the locked Java dependencies and run from the repository root. The final argument supplies the run date.

```sh
python3 scripts/core.py sdc observations examples/sdc/observations/request.json 2026-12-18
python3 scripts/core.py sdc observations examples/sdc/observations/request-stu3.json 2026-12-18
```

| Published SDC edition | Item-level `sdc-questionnaire-observationExtract` in this agreement | Fixtures |
|---|---|---|
| 3.0.0 | `valueBoolean: true` on each of the two coded questions | [Request](../../examples/sdc/observations/request-stu3.json) and [Bundle](../../examples/sdc/observations/resource-stu3.json) |
| 4.0.0 | `valueCode: independent` on each coded question. The form also declares the semantic version algorithm. | [Request](../../examples/sdc/observations/request.json) and [Bundle](../../examples/sdc/observations/resource.json) |

Both use the full extension URL `http://hl7.org/fhir/uv/sdc/StructureDefinition/sdc-questionnaire-observationExtract`. STU 3 admits only a Boolean. STU 4 also permits a Boolean and the relationship codes `member`, `component` and `derived`. Those alternative STU 4 encodings are outside this agreement. The repeating parent is uncoded. No panel or member relationship is inferred.

The [Milestone 5 measurement form](../../examples/data/measurements/questionnaire.json) has no extraction instructions. Its [storage agreement](clinical-data.md) remains unchanged. These two derived examples have their own canonical URLs, business version 1.0.0, response identities and instructions. They make no change to an openEHR model or record.

## Admitted agreement

The engine pins one SHA-256 digest per edition for `synthetic-sdc-observations` 1.0.0. Each mapping pins the entire Questionnaire and specifies the parent, ordered rules, codings and exclusions. The mapping, form, response and context digests in `metadata` use compact UTF-8 Jackson JSON with recursively sorted object properties and arrays in input order. Editing the form and supplying a replacement hash cannot authorize another mapping. Changing a code, type, question text, instruction, version or additional extension requires a new engineering review.

The response must name the exact `url|version`, use `completed` and include matching item text. Each of 1–16 ordered `reading` groups must have its own unique `id` of the form `reading-1` through `reading-9999`. Each group begins with its required height. The step count and remarks may follow in that order. Omit an optional item entirely when absent. Unknown fields, conflicting labels, empty answers, extra nesting, duplicates and unsupported extensions stop the entire preview.

| Question | Explicit agreement | Observation result |
|---|---|---|
| `height` | One positive Quantity with at most 12 significant digits and 4 decimal places. Require `http://unitsofmeasure.org` and both unit and code `cm`. Reject comparators. | Copy `valueQuantity` with its scale and the question's `demo-height` coding. |
| `steps` | Zero or one integer from 0 through 2,147,483,647. | Copy `valueInteger` and the question's `demo-steps` coding. Zero produces an entry. An omission produces none. |
| `remark` | Optional, up to eight nonblank string answers of at most 4,096 UTF-16 code units each. Apply the [shared answer check](clinical-data.md#bidirectional-rules), including refusal of carriage returns, Unicode format controls and blank-only content. | Validate each answer and record its exclusion. No remark is copied into an Observation. |

The synthetic codes use `https://example.org/fhir/CodeSystem/synthetic-readings` version 1.0.0. The engine copies the exact Questionnaire coding after checking the mapping. Labels, unit displays and answer order never choose a code. These test codes carry no equivalence claim to LOINC, SNOMED CT or a local clinical vocabulary. The quantity answer supplies the complete unit. The mapping checks it without conversion.

## Context, provenance and limits

- The caller asserts `new-readings` and explicitly supplies Observation status `final`. This is a synthetic input assertion. The software performs no clinical sign-off.
- The caller must confirm the exact response subject `Patient/synthetic-1` and confirm the author `Practitioner/synthetic-recorder` as the performer. The context's `issued` must equal `response.authored` including its offset. Neither author nor authored time alone establishes these roles.
- Each `context.readings` entry must match the response group by position **and** reading ID. Its effective time applies to the observations from that group and must be no later than issuance. Use complete calendar timestamps through seconds with `Z` or a numeric offset of at most 14 hours. The unknown offset `-00:00` is refused.
- `derivedFrom` copies the context's edition-specific reference to version 1 of the source QuestionnaireResponse after checking `id` and `meta.versionId`. These fixed synthetic references remain unresolved. The bridge performs no identity, source authenticity or history lookup.
- Each trace row points to the mapping, question and source value. Created entries include coding and effective-time pointers into the request and a value pointer into the Bundle. An omitted question points to its present parent group. Excluded remarks have separate source pointers. Trace rows contain no answer values.
- The three entries contain `POST Observation` instructions and deterministic temporary `urn:uuid` names scoped to the source reference, reading ID and question. The converter makes no network request. **Do not submit this Bundle.** It contains neither authorization nor duplicate prevention. Repeated submissions could create duplicates.

The original response, mapping and context remain necessary for review. Extraction loses the remarks and form structure. [Clinical review controls](../clinical/sdc-coding-review.md#observations) show that a changed remark can leave the Bundle unchanged and that distinct reading IDs with identical answers and times still create separate entries. No Provenance resource, category, interpretation, reference range, encounter, inferred absent reason, inherited extraction rule, conditional request, update or deletion is produced. Existing or prepopulated Observations, multiple subjects, panel relationships, entry metadata and arbitrary profiles require other handling. There is no claim of reversible extraction, behavioural equivalence, clinical validation or full SDC conformance.

## Evidence

The published [STU 3 extraction guide](https://hl7.org/fhir/uv/sdc/STU3/extraction.html), [STU 4 extraction guide](https://hl7.org/fhir/uv/sdc/STU4/en/extraction.html), [STU 3 package](https://hl7.org/fhir/uv/sdc/STU3/package.tgz) and [STU 4 package](https://hl7.org/fhir/uv/sdc/STU4/package.tgz) were retrieved on 2026-12-18 UTC and checked against the [source ledger](../research/evidence/fhir-sources.csv). The package definitions for `sdc-questionnaire-extr-obsn`, `sdc-questionnaire-observationExtract` and STU 4's `observation-extract-relationship` establish the release-specific shapes. The STU 4 extension definition and code system specify independent extraction despite the guide prose describing a true flag. Both guides discuss inferring effective time from authored time only for suitable current observations. This test requires separate times for each reading.

The [R4 core package](https://hl7.org/fhir/R4/hl7.fhir.r4.core.tgz) was checked against the [validator lock](../../scripts/hl7-validator.lock.json) on 2026-12-18 UTC. Its Bundle, Observation and QuestionnaireResponse snapshots define request, reference, typed value and timing fields. [Java tests](../../core/src/test/java/org/openehr/bridge/SdcObservationTests.java) exercise the two example Bundles, numeric scale, ordered groups, omissions, excluded answers and refusal cases. [Independent validator evidence](../../validation/sdc/fhir/evidence.json) covers selected published definitions. A base R4 validation pass cannot establish mapping correctness or verify these synthetic references.
