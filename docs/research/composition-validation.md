# Whole-record validation for synthetic family history

**18 December 2026.** The original family-history record and two variations reached zero reference-model violations and zero Web Template violations. Both transfer directions preserved the clinical declarations. These runs checked the header, the EVALUATION and all nested data together. The harness also tested 18 altered records. **Eleven passed both SDK checks. The bridge refused all 18.**

## Evidence

| Original or variation | Occurrences | What returned | Independent results |
|---|---:|---|---|
| [Original interview](../../examples/clinical-samples/family-history.json) | 5 | Patient answered false. Relative A has an answer withheld with its original reason. Relative B has no details collection. | [Full COMPOSITION](../../validation/authoring/composition-standards.json), [linked R4 response](../../validation/authoring/absence-standards.json) |
| [Third relative, false](../../validation/authoring/family-repeats.json) | 7 | The first two relatives stayed unchanged. The patient reported false about relative C. | RM and Web Template 0/0, direct OPT comparison, SDK readback, XML projection and linked R4 response passed. |
| Third relative, true | 7 | Only the patient's report about relative C changed to true. The other occurrences and scopes stayed intact. | Same checks passed with a distinct native record and response digest. |

The [original replay](../../validation/authoring/composition-evidence.json) compared all four files in both target sets byte for byte. These are the definition, mapping manifest, instance and occurrence context. The execution file is a separate input to both directions. The original ITEM_TREE still matches the COMPOSITION’s typed data. The [three-relative checks](../../validation/authoring/validate_family_repeats.py) introduce a synthetic relative with a distinct ID and event at 2025-06-12. They supply a manually constructed R4 answer, independently build the expected RM node `at0005`, validate the returned response and compare all seven neutral occurrences. A fourth relative exceeded the reviewed maximum and was refused with `COLLECTION_COUNT`.

## What the tools verified

- **Template and record.** The exact OPT XML v1 passed [ITS-XML 1.0.2](https://specifications.openehr.org/releases/ITS-XML/Release-1.0.2/components/ALL/Template.xsd) and XMLBeans 3.1.0. The [EHRbase SDK 2.37.0 probe](../../validation/instances/openehr/ValidateComposition.java) generated a Web Template 2.3 from the OPT, read the full canonical JSON and invoked Archie 3.13.0 RM validation with invariants enabled. It then validated the COMPOSITION against the Web Template with extra-child detection. An RM failure skips the template walk. A skipped result is recorded as null.
- **Direct comparisons.** The [OPT walker](../../validation/instances/openehr/checks.py) visits each parent independently, comparing type, IDs, attribute existence, cardinality and child occurrences. SDK JSON serialization omits five concrete type indicators under `archetype_details`. The comparator requires those tags in the input, allows their documented omission on readback and compares the remaining scalar types, keys and array order. A second [independent reader](../../validation/authoring/validate_composition.py) builds the complete expected header from both OPT dictionaries and the execution file, and compares the ordered tree with the original declarations. No original record is copied into the context to restore values.
- **XML.** A validation-only projection from each checked JSON record passed the [published COMPOSITION schema](https://specifications.openehr.org/releases/ITS-XML/Release-1.0.2/components/ALL/Composition.xsd), SDK typed XML readback and RM validation. Removing the composer failed XSD. Truncation failed parsing. The false marker passed XSD. The separate XML wire adapter retains its previous template restrictions.
- **FHIR.** HL7 Validator 7.0.10 on the exact form found no errors against R4 4.0.1 or the explicit SDC 4.0.0 Questionnaire profile. Each form pass reported one offline language warning. All three R4 responses were checked against the actual Questionnaire with `-questionnaire required`. Each had two warnings for offline language validation and a missing narrative (`dom-6`). Their status stayed in progress. No SDC response profile, renderer or completed workflow was assessed.

## Negative controls

The same 18 input digests were used for [external validation](../../validation/authoring/composition-standards.json) and [bridge refusal](../../validation/authoring/verify_composition.py). Recomputing the native-file hash and occurrence-context pin tests the meaning and structure checks beyond transport integrity. The original clinical sample and trusted execution evidence remain fixed.

| SDK outcome | Altered records | Additional check |
|---|---|---|
| 3 RM failures, template skipped | Missing composer, missing marker leaving an empty CLUSTER, marker without value | Header or item shape |
| 4 Web Template failures | Duplicate EVALUATION, missing or duplicated patient answer, unknown child | Header, count or node checks |
| 4 accepted by SDK | Changed template ID, EVALUATION archetype ID mismatch, DV_QUANTITY replacing DV_BOOLEAN, two markers in one repeat | Direct OPT identity, type and cardinality checks |
| 7 accepted by SDK | Changed RM version, subject or event time, Boolean as a string, changed patient answer, swapped relatives, false marker | Complete header, exact scalar type, per-person context, original sample and marker truth |

The SDK coerced the string Boolean. The exploratory DV_TEXT substitution aborted in the SDK. A [separate ten-case investigation](validation-diagnostics.md) located the exception and checked both FHIR warnings. No SDK violation count is available for the interrupted walk. These cases remain outside the original 18 controls. The pinned type control uses DV_QUANTITY. The Java policy rejects every non-Boolean leaf. [Seventeen targeted refusals](../../validation/authoring/composition-evidence.json) additionally cover strict mode, execution inputs, sample binding, reason and Questionnaire versions, changed headers and repeat order. Some scenarios overlap the SDK controls.

## Reproduce and interpret

Follow the [end-to-end commands](../mappings/family-composition.md#reproduce-both-transfers). The [reverse workflow](../../.github/workflows/reverse-validation.yml) prepares the pinned tools. `--report` prints proposed evidence for manual comparison. A result file or digest alone cannot establish trust or authorize a new mapping. The offline harness accepts only the named synthetic sources. It never sends a record to a server. Separate [core checks](../../core/src/test/java/org/openehr/bridge/AbsenceRecordTests.java) cover stricter and more permissive declarations, including explicitly empty fields where allowed.

The [source register](evidence/openehr-sources.tsv) records RM 1.1.0 published 29 September 2020 and retrieved 18 December 2026. See the [composition model](https://specifications.openehr.org/releases/RM/Release-1.1.0/ehr.html), [data structures](https://specifications.openehr.org/releases/RM/Release-1.1.0/data_structures.html), [FHIR validation sources](absence-validation.md#standards-and-reproducibility) and [tool provenance and normalization rules](instance-openehr-validation.md). The design uses the existing [locked SDK dependencies](../../validation/instances/openehr/runtime.tsv). No external terminology or archetype provider was configured. The draft template, identity assertions and clinical interpretation remain unapproved. No CDR acceptance, persistence, signature or general conformance was tested.
