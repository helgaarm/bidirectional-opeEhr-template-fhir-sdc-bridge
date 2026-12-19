# Can a hand-authored record transfer?

**19 December 2026 · synthetic engineering assessment.** Both hand-authored inputs transferred under `absence-record/1.0.0` with the pinned definition, manifest, occurrence context and execution evidence. **Neither record transferred alone.** Even changing only indentation or object member order blocked replay in both directions. Keep the original bytes and their evidence together.

## One new interview, two independent inputs

The [test](../../validation/authoring/verify_independent_records.py) uses the [family-history definitions](../mappings/family-composition.md) but constructs a new R4 QuestionnaireResponse and a complete RM 1.1.0 COMPOSITION separately. Neither builder takes a generated instance, header, answer tree or bridge receipt as input. A third declaration supplies the expected ClinicalSample 0.3.0 and execution. All answers here are ordinary Booleans. The [absence and identity study](independent-family-review.md#review-the-family-history) covers the technical alternatives separately.

| Subject, in interview order | Effective history | Patient P's answer | R4 item | openEHR node |
|---|---|---|---|---|
| Patient P | From 2022-08-01 until 2026-01-01, end excluded | Yes | `personal` | `at0003` |
| Relative X, event `report-x` | 2025-03-20 | No | First `family/related` | First `at0004/at0005` |
| Relative Y, event `report-y` | 2022-12-19 | Yes | Second `family/related` | Second `at0004/at0005` |

P is the respondent throughout. The two historical events deliberately run in reverse date order. The composer is “Synthetic historian”. The event starts at `2026-12-10T11:30:00+01:00`. This time is independent of the historical dates. The in-progress response carries no authored time. The EVALUATION's `PARTY_SELF` refers to the index patient.

The [evidence](../../validation/authoring/independent-records.json) records two successful transfers. Both recovered the entire declared model and six ordered occurrences, including each field's parent. Each produced the opposite definition, manifest, instance and occurrence context byte for byte. Each input met the bridge's exact serialization rules by design. These are controlled synthetic examples, with no independent vendor or EHR deployment involved.

## What stopped the other transfers?

The CLI received the same pinned definition in every case. Missing companions were simulated with empty files while retaining their expected pins. Each blocked command exited 3 with a report and no transferred data.

| Condition | From R4 | From openEHR |
|---|---|---|
| No manifest, occurrence context or execution | `MANIFEST_LOCK` at import | Same |
| Only occurrence context missing | `CONTEXT_LOCK` at decode | Same |
| Only execution missing | `EXECUTION_LOCK` at encode | `EXECUTION_LOCK` at decode |
| Another patient's record with P's unchanged context | `DATA_LOCK` | Same |
| Same other record with updated transport pins | `QR_HEADER` | `ABSENCE_COMPOSITION_HEADER` |
| Indentation only, updated transport pins | `NATIVE_REPLAY` | Same |
| Top-level object member order only, updated transport pins | `NATIVE_REPLAY` | Same |
| Patient answer changed to false, updated transport pins | `SAMPLE_LOCK` | Same |

The last four controls update both the native digest in the context and the digest of that context. They keep the expected sample, execution and manifest fixed. The JSON comparison ignores object member order and whitespace while preserving primitive types and array order. Both equivalent serializations still reached the final byte comparison. The experiment performed no normalization before transfer or validation.

**Why another patient cannot borrow this evidence.** Patient Q's records carry the very same answers. The response supplies Q's `subject` and `source` identifiers and an `authored` time of `2026-12-10T12:15:00+01:00`. The EVALUATION supplies Q's `subject.external_ref` on `PARTY_SELF`. Those extra attributes are outside this closed policy. The bridge refused the headers. It did not resolve the references or verify that P and Q are different people. Stripping those attributes would erase the distinction. Identical bare answers cannot establish ownership or identify a relative. Replacing all trusted evidence together can describe a different interview. Neither a verifier nor a digest can authenticate a self-asserted assignment.

## Independent checks and limits

The validators saw five distinct inputs per format, including the exact serialization, both equivalent rewrites, the other patient's record and the changed answer. The eight refusals per direction reuse some of these same native files with different evidence.

- **FHIR R4 4.0.1.** HL7 Validator 7.0.10 checked each response against the exact Questionnaire with `-questionnaire required`, HTTP and terminology servers disabled and the [one-code English fragment](validation-diagnostics.md#separate-language-narrative-and-clinical-consistency). All five returned only the missing narrative warning `dom-6`. The [original SDC 4.0.0 Questionnaire checks](absence-validation.md#standards-and-reproducibility) remain separate. No SDC response profile or completed workflow was assessed.
- **openEHR.** EHRbase SDK 2.37.0 with Archie 3.13.0 returned zero RM and zero Web Template 2.3 violations on all five records. Direct OPT comparisons and typed readback matched under the [existing SDK normalization rules](composition-validation.md#what-the-tools-verified). Every template walk ran. No repository write or acceptance by a CDR was tested.

The [source register](evidence/mapping-standards.tsv) records [R4 QuestionnaireResponse](https://hl7.org/fhir/R4/questionnaireresponse-definitions.html) and [RFC 8259](https://www.rfc-editor.org/rfc/rfc8259.html#section-4), retrieved 18 December 2026. The [openEHR register](evidence/openehr-sources.tsv) records the [EHR information model](https://specifications.openehr.org/releases/RM/Release-1.1.0/ehr.html) and [common information model](https://specifications.openehr.org/releases/RM/Release-1.1.0/common.html) for RM 1.1.0, retrieved the same day. Exact replay is a local safeguard. The native checks cannot establish the correctness of the answers, provenance or assignment. Clinical approval, general record import and production use remain blocked.

## Reproduce the checks

Prepare the [offline caches](absence-validation.md#standards-and-reproducibility) and JDK 21. From the repository root use a fresh private directory. If the five files have already been staged, run just the last command with that directory. The verifier accepts only those exact inputs. Use `--report` in place of `--check` to print proposed evidence for review without changing the pins.

```bash
set -eu
umask 077
work=$(mktemp -d)
python3 -IB scripts/core.py build
python3 -IB validation/authoring/test_independent_records.py -v
python3 -IB validation/authoring/verify_absence.py --stage "$work/drafts"
python3 -IB validation/authoring/verify_composition.py --stage "$work/drafts"
python3 -IB validation/authoring/verify_independent_records.py --check "$work/drafts"
```
