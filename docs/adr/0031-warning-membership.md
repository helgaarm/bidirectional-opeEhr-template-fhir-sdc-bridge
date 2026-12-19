# 0031 · Verify membership locally and keep the warning receipt immutable

Accepted for the synthetic investigation on 19 December 2026. The optional profiles are drafts. This decision changes no emitted conversion or clinical artifact.

## Decision

Keep [the original notice](../../contracts/conversion-warning.json), the [closed profiles](0030-warning-profiles.md), their previous validation results and the host checks. Add two explicit verification paths for R4 4.0.1, R4B 4.3.0 and R5 5.0.0. See the [integrator instructions](../../profiles/conversion-warning/review.md) and [offline results](../../validation/notice/review-evidence.json).

1. **Verify the original.** Derive the bound profile from the original release profile. Give `OperationOutcome.issue.details` a `required` binding to a versioned project [ValueSet](../../profiles/conversion-warning/ValueSet-bridge-conversion-notices.json). The stored expansion contains exactly the existing system URI, version and code. The exact value and cardinality constraints stay in force. This input has no `text.div`. Retain the real `dom-6` warning.
2. **Prepare a readable copy when needed.** After exact verification, add only a `generated` XHTML narrative to a separate [view](../../examples/notice/narrative.json). It shows the severity and the complete review wording. Preserve the original issue bytes. Require the expected XHTML and its agreement with `details.text`. Never place a view back into a report. A host can continue to use its own display or translations.

Both steps use local files and the unchanged, pinned HL7 CLI. The validator's warnings describe its input. They are separate from the `warning` issued by the bridge.

## Why this resolves the terminology findings

The three releases give `issue.details` an example binding. [R4B explicitly permits other bindings in derived profiles](https://hl7.org/fhir/R4B/terminologies.html#example), including [strengthening to required](https://hl7.org/fhir/R4B/profiling.html#tx). An enumerated [stored expansion](https://hl7.org/fhir/R5/valueset.html#combinations) checks membership in the project's one-code vocabulary without asking the validator to find an entire CodeSystem by URI. Its expansion identifier, timestamp, version, flat structure and omission of designations describe the fixed local list. A different expansion needs a fresh identifier and review.

The unmodified validator rejects a changed code, a changed fragment and a stripped fragment using the required binding alone. It accepts `1.0.1` in that experiment. Keep the explicit primitive version constraint. A required CodeableConcept binding also allows additional codings when one coding matches. The profiles enforce one issue and one coding. A compose-only trial still raised `UNKNOWN_CODESYSTEM_VERSION_NONE` on R4B. A profile using only the expansion and no CodeSystem resource removed both terminology diagnostics in this scope. No alias, code migration, server request, modified validator, cached validation answer or severity filter is involved.

The [base and dictionary checks](../../profiles/conversion-warning/README.md#results-and-limits) continue to report the original limitations. The project membership check gives no assurance that a terminology server can resolve the fragment-bearing URI. It does not supply the missing HL7 example ValueSet.

## R4B evidence

The published binding references `http://hl7.org/fhir/ValueSet/operation-outcome`. On 19 December 2026 the [R4B core package](https://hl7.org/fhir/R4B/hl7.fhir.r4b.core.tgz), [valuesets.json](https://hl7.org/fhir/R4B/valuesets.json) and [definitions.json.zip](https://hl7.org/fhir/R4B/definitions.json.zip) each supplied the same 721 distinct ValueSet URLs. None matched. For the two collections inspect `entry[].resource` in `valuesets.json`. For the package inspect JSON resources, including Bundle entries and contained resources. Select `resourceType = ValueSet` and compare the full `url`. The SHA-256 of the sorted unique URLs joined by LF in UTF-8 without a trailing LF was `da72adad1bf3386aa9f5ab0b19682b457faae002364c326284ae426d644e828a` in all three cases.

The [offline test](../../validation/notice/validate_review.py) searches the eight pinned R4B validation packages by canonical URL. A new match requires review. R4 and R5 use different systems in their examples. Neither establishes a missing R4B definition. Page and download hashes are in the [source index](../research/evidence/fhir-sources.csv) and [package lock](../../formats/validation/packages.lock.json).

## Narrative and compatibility limits

The [R4](https://hl7.org/fhir/R4/narrative.html), [R4B](https://hl7.org/fhir/R4B/narrative.html) and [R5](https://hl7.org/fhir/R5/narrative.html) narrative rules require safe human interpretation. The original receipt has no room for a root narrative under its closed contract. Removing `dom-6` on that exact object would require a contract change or suppression. Neither is part of this decision.

The view invariant uses FHIRPath string replacement to compare escaped markup with a fixed, minimal template. It compares the first issue's wording after separate cardinality constraints require exactly one issue. A duplicate issue must fail without an evaluation exception. The selected validator's XHTML serialization and primitive traversal are implementation-sensitive. Another engine may render equivalent markup differently. Reproduce the controls before relying on a different implementation. Keep strict host comparison and never render untrusted XHTML.

A valid view cannot prove that an original was issued, who produced it, the accuracy of a mapping or the regulatory status of an application. Keep the complete report and its replay evidence.
