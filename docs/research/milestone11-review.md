# Milestone 11 · Neutral clinical authoring and transfer

**Engineering assessment, 19 December 2026 UTC.** The [roadmap](../architecture/roadmap.md) experiments through IR-7 have reproducible local results. They establish a bounded path through a target-independent clinical model. Qualified clinical assessment, publisher declarations for the independent activity interview and authorization for real records remain open.

## What changed in the middle model?

A modeller can start from a clinical definition with no form. A presentation may have its own groups, instructions and conditions. Explicit bindings connect the two. ClinicalModel 0.3.0 describes what is allowed. ClinicalSample 0.3.0 describes particular occurrences. Each sample binds to a clinical definition. A definition alone cannot tell which relative a particular answer concerns, which field was absent, or what precision was actually recorded.

| Roadmap | Engineering result | Boundary to retain |
|---|---|---|
| IR-4 and IR-5 | [0.2.0 authoring](authoring-validation.md) preserved independent clinical and form edits. Three paired drafts passed their checks. | Both original writers refused the fourth valid definition. An inferred presentation requires explicit selection. |
| IR-6 | [0.3.0 constraints](../specifications/clinical-model.md) cover scope, time, absence, precision, repeated occurrences and [three synthetic controls](../../validation/authoring/constraints.json). | A valid neutral model can exceed the capabilities of either destination. |
| IR-6a | [Eight projections](scoped-validation.md) and two independent definitions exercise the native readers and both transfer directions. | Recovering information held in a companion requires its verified bytes. Retain losses, absent companion refusals and clinical review status. |
| IR-6b to IR-6d | [Explicit absence](absence-validation.md), [full records](composition-validation.md) and [narrative controls](validation-diagnostics.md) distinguish a missing collection from a present question with a versioned reason. | Missing values do not establish a reason. The SDK exception on a mistyped field is inconclusive. Check the actual type and the OPT separately. |
| IR-6e and IR-6f | [Assignment and narrative review](independent-family-review.md) tests the same native data with different assignments. [Publisher controls](../mappings/sdc-publication.md) isolate two outstanding SDC profile errors. | No inferred identity, algorithm, standard reason or clinical equivalence. The draft’s missing narrative warning stays in the original evidence. |
| IR-6g | [Exclusive capture](../mappings/family-interview.md) retains the patient respondent through both native formats. [Hand-authored inputs](independent-records.md) transferred with evidence. [Repeated detail checks](repeated-details.md) preserved event ownership and per-unit precision rules across both definition transfers. | Sixteen hand-authored variants were refused, including harmless reformatting. Optional multi-field collections remain blocked. A recipient without companion rules cannot enforce all precision constraints. |
| IR-7 | [Migration protocol](../specifications/import-migration-review.md) compares source revisions, locators, coverage and refused mappings across R4, OPT, synthetic Norwegian revisions and redacted Norwegian CKM receipts. | No automated migration, relabelled schema or clinical approval. The Helsenorge integration remains separate. |

## Review an answer without trusting the renderer

Start with the [three-relative request](../../examples/family-interview/choices.json). The patient is the respondent in all four entries. The two native formats repeat the same group identity. Compare the summary, in-progress response, COMPOSITION and ordered context for each of the following.

| Person | Historical event | Expected reading | Adverse check |
|---|---|---|---|
| Patient | Interview interval | Prior symptom reported as No | Clear the answer. No reviewed export should remain. |
| A | 1 May 2024 | Question present, answer withheld | Changing the wording to No misstates a coded reason. |
| B | 1 June 2023 | Details absent, relative still recorded | There must be no child occurrence or reason to recover. |
| C | 12 June 2025 | Explicit No | After moving C to the first position, the date and answer stay with C. |

The [seven exact exports](../../validation/authoring/interview-evidence.json) passed the linked R4 checks with offline English terminology, direct OPT checks and SDK validation. All 984 complete requests passed the [cross-language comparison](../../validation/authoring/interview_matrix.mjs). The matrix covers the fixed choice space. Native validators ran on seven specific exports. Neither operation supplies clinical sign-off.

## External decisions and handoff

- **Publisher evidence.** Bjartur tracks an authoritative, versioned declaration of the activity Questionnaire canonical URL and comparison algorithm. Keep both SDC errors visible until a supplied revision passes [comparison and independent checks](../mappings/sdc-publication.md#when-a-revision-is-available). The English review copy changes no declaration.
- **Clinical review.** Independently confirm the respondent, roles, event assignment, timing and language of each absence state. Verify the intended precision and unit policy before widening any data mapping. Use the [review protocol](../specifications/import-migration-review.md) for any older definition. No automated result supplies this authority.
- **Operations and rights.** Keep private sources outside Git and allow no clinical record writes. The [readiness assessment](milestone10-readiness.md) still blocks release, distribution and production use. No subsequent milestone or deployment is part of this change.

[Repeat the experiments](../mappings/family-interview.md#repeat-the-checks) and inspect the [test log summary](../../PROJECT_STATUS.md#test-results). Use the [prior independent review](independent-family-review.md#reproduce-the-checks) to compare the historical assignments and negative cases separately.
