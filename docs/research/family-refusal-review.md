# Which checks caught the altered family histories?

**Milestone 11 · independent review on 19 December 2026 · synthetic records only.** The bridge blocked all 18 original COMPOSITION changes and all four later text substitutions. **Seven changes had zero Archie and Web Template violations and matched the direct OPT checks.** They still changed a pinned fact, a scalar type, the order of relatives or the truth of a marker.

## What the record must preserve

The [model](../../examples/clinical-models/family-history.json), [sample](../../examples/clinical-samples/family-history.json), [OPT manifest](../../examples/absence-manifests/opt.json) and [ordered context](../../examples/absence-contexts/composition.json) establish the following expectations. The [execution file](../../examples/absence-execution/family-history.json) identifies the patient `index` as the subject of the single `PARTY_SELF` EVALUATION. The patient is also the respondent throughout.

| Subject and occurrence | Expected field or state |
|---|---|
| Patient, `interview` | Exactly one `personal` field, `own` at `at0003`, with Boolean `false`. |
| Relative A, first `at0004`, 2024-05-01 | Details present. The `related` field consumes identity `statement`. A true `at0007` selects `withheld` in `urn:example:synthetic-absence` version `1`. |
| Relative B, second `at0004`, 2023-06-01 | True `at0006` selects an absent details collection. No field identity, answer or reason belongs to B. |

Each relative requires one alternative. A Boolean answer about a relative uses `at0005`. Neither original relative has one. The identical prompt on the patient and relative fields cannot identify the subject.

## Original 18 changes

The case names join the [independent results](../../validation/authoring/composition-standards.json) under `controls` to the [bridge results](../../validation/authoring/composition-evidence.json) under `sdkControlRefusals`. RM and Web count violations from Archie 3.13.0 and the EHRbase SDK 2.37.0 walk of Web Template 2.3 on the JSON record. **Skipped** means the RM check stopped the walk. **Exception** means the walk started and aborted. Both have a null count. “Matched” covers only the constraints the [direct OPT reader](../../validation/instances/openehr/checks.py) examined.

| Case | Change to the expected record | RM | Web | Direct OPT | Bridge refusal |
|---|---|---:|---:|---|---|
| `wrong-template-id` | COMPOSITION template ID replaced by `other.v0` | 0 | 0 | `template-id` | `ABSENCE_COMPOSITION_HEADER` |
| `wrong-entry-archetype` | EVALUATION archetype in metadata disagrees with its node ID | 0 | 0 | `archetype-id` | `ABSENCE_COMPOSITION_HEADER` |
| `wrong-rm-version` | COMPOSITION RM version changed from 1.1.0 to 1.0.4 | 0 | 0 | Matched | `ABSENCE_COMPOSITION_HEADER` |
| `wrong-subject` | EVALUATION subject replaced by `PARTY_IDENTIFIED` | 0 | 0 | Matched | `ABSENCE_COMPOSITION_HEADER` |
| `wrong-time` | Encounter start moved from 10:00 to 11:00 at the same offset. Historical dates unchanged | 0 | 0 | Matched | `ABSENCE_COMPOSITION_HEADER` |
| `missing-composer` | COMPOSITION composer removed | 1 | Skipped | Matched | `ABSENCE_COMPOSITION_HEADER` |
| `duplicate-entry` | Entire patient EVALUATION repeated | 0 | 1 | `cardinality` | `ABSENCE_COMPOSITION_HEADER` |
| `wrong-value-type` | Patient `personal` replaced by `DV_QUANTITY` 1.5 cm | 0 | 0 | `rm-type` | `ABSENCE_COMPOSITION_BOOLEAN` |
| `string-boolean` | Patient `DV_BOOLEAN` contains the string `"false"` | 0 | 0 | Matched | `ABSENCE_COMPOSITION_BOOLEAN` |
| `changed-personal` | Patient `personal` changed to Boolean `true` | 0 | 0 | Matched | `SAMPLE_LOCK` |
| `missing-personal` | Patient `personal` removed | 0 | 1 | `occurrences` | `OCCURRENCE_LOCK` |
| `duplicate-personal` | Patient `personal` repeated | 0 | 1 | `occurrences` | `OCCURRENCE_LOCK` |
| `swapped` | B’s absent collection precedes A’s reason with identity rows fixed | 0 | 0 | Matched | `EXPECTED_SCOPE_CONTEXT` |
| `two-markers` | B keeps `at0006` and gains a copy of A’s `at0007` | 0 | 0 | `cardinality` | `ALTERNATIVE_COUNT` |
| `missing-marker` | A’s cluster loses the entire `items` attribute | 1 | Skipped | `existence` | `ABSENCE_COMPOSITION_ITEM` |
| `missing-marker-value` | A’s reason element loses its `value` object | 1 | Skipped | `existence` | `ABSENCE_COMPOSITION_ITEM` |
| `false-marker` | A’s reason marker set to Boolean `false` | 0 | 0 | Matched | `MARKER_MUST_BE_TRUE` |
| `unknown-child` | A’s `at0007` renamed `at9999` with the label intact | 0 | 1 | `unknown-child` | `ABSENCE_COMPOSITION_NODE` |

Eleven changes returned zero on both SDK checks. Direct OPT comparison caught four of those. The [independent comparison with the expected header and ordered data](../../validation/authoring/validate_composition.py) detected all 18. SDK JSON readback exposed a scalar type change only for `string-boolean`. A correctly typed `true` on the patient field instead fails the [sample comparison](../../core/src/main/java/org/openehr/bridge/AbsenceSamples.java) against the pinned context.

The [occurrence reader](../../core/src/main/java/org/openehr/bridge/AbsenceOccurrences.java) consumes a field identity for A’s reason and none for B’s absent collection. After the swap the second group lands on a field row with no scope context. [Scope validation](../../core/src/main/java/org/openehr/bridge/ClinicalSamples.java) detects that mismatch. In a separate transfer control, `swappedWithRows` moves the field row too and reaches `SAMPLE_LOCK`.

## Four substitutions with DV_TEXT

These cases come from the [separate ten-case investigation](../../validation/authoring/dv-text-evidence.json). Each replaced the whole `DV_BOOLEAN` object with `DV_TEXT` under the original OPT.

| Case | Affected field or marker and literal | RM | Web | Direct OPT | Bridge refusal |
|---|---|---:|---:|---|---|
| `personal-false` | Patient `at0003`, `"false"`, sorted keys | 0 | Exception | `rm-type` | `ABSENCE_COMPOSITION_BOOLEAN` |
| `personal-native-order` | Patient `at0003`, `"false"`, original key order | 0 | Exception | `rm-type` | `ABSENCE_COMPOSITION_BOOLEAN` |
| `personal-other` | Patient `at0003`, `"demo"`, sorted keys | 0 | Exception | `rm-type` | `ABSENCE_COMPOSITION_BOOLEAN` |
| `marker-true` | A’s withheld marker `at0007`, `"true"`, sorted keys | 0 | Exception | `rm-type` | `ABSENCE_COMPOSITION_BOOLEAN` |

The [probe](../../validation/authoring/DvTextProbe.java) recorded `java.util.NoSuchElementException` in `WebTemplateValidationUtils.getInputWithType` called by `DvTextValidator.validate`. All four XML projections passed XSD, typed readback and XML RM checks. The template walk used JSON. Sorted keys alone returned zero Web violations and triggered bridge `NATIVE_REPLAY`. The same sorted patient text under a test OPT declaring text returned zero Web violations. The [driver](../../validation/authoring/validate_dv_text.py) excluded that OPT from conversion.

## Evidence and limits

Reviewed commit `f0c33813bcebec3b5713748d8edaf91244844824` and the 18 December archive `family-validation-review.zip` (SHA-256 `2f3fbfeabeccd32123f1c5f4caab59f48b07797e6de6c6e8133bd435c47aa5f7`). All 43 listed checksums verified. All nine evidence files matched the commit byte for byte. The archived sample uses sorted compact JSON and matches the execution digest. The separate source digest covers the formatted repository sample.

I independently reconstructed all 22 altered inputs from the archived original, matched every `inputSha256` and checked the recorded direct comparisons against the archived OPT. The SDK and bridge outcomes here come from the pinned runs. The [record harness](../../validation/authoring/verify_composition.py) and text driver refreshed the native digest and context pin while keeping the sample and execution fixed. The [record decoder](../../core/src/main/java/org/openehr/bridge/AbsenceComposition.java) checks the header, structure and Boolean type before occurrence reconstruction. These are `absence-record/1.0.0` decode refusals. Only selected changes also have transfer controls.

The [original SDK probe](../../validation/instances/openehr/ValidateComposition.java) used canonical JSON. Of the 18 changes, separate XML checks covered the false marker (XSD valid), missing composer (XSD invalid, XML readback skipped) and duplicate entry (XSD valid, XML readback matched, zero XML RM violations). There is no per-change FHIR verdict.

**Presentation correction.** The earlier archive’s index says the third relative answered yes or no. In both `negative/sample.json` and `positive/sample.json`, the patient `index` reported the answer about `relative-c`. The labels misidentify the respondent. These [two variations](../../validation/authoring/family-repeats.json) are separate from the 22 changes above.

The results establish consistency with one synthetic definition and its companions. Clinical meaning, real identities, terminology equivalence, repository acceptance and live writes remain outside this review. No clinical approval or deployment authorization follows.
