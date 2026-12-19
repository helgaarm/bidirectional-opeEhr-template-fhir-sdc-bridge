# Clinical safety of definitions and answers

**19 December 2026 UTC · engineering review of synthetic examples.** Keep these mappings offline and unapproved. A negative answer assigned to the wrong person, an inverted question and a thousandfold unit discrepancy can each survive a structural check. This review documents what the current guards detect and what still requires the [independent clinical review procedure](review.md). It grants no authority to use records in care, publish drafts or write to a server.

## Which definition did the person answer?

Keep the [import evidence and migration decisions](../specifications/import-migration-review.md) for 0.1.0 separate. A retained source or an identical label cannot establish a clinical concept, stable event identity or the meaning of a missing field. [Authoring 0.2.0](../research/authoring-validation.md) separates clinical structure from a form and checks the resulting pair. Its paired writers refuse [ClinicalModel 0.3.0](../specifications/clinical-model.md). The opt-in [scoped mappings](../mappings/scoped-review.md) need the exact R4 Questionnaire or OPT XML v1 and a separately pinned companion. An OPT can omit the entire view. A Questionnaire can omit the clinical context and per-unit limits. Neither draft establishes equivalent behaviour.

The [new counterexamples](../../validation/authoring/test_model_safety.py) exercise the [episode definition](../../examples/clinical-models/episode-review.json) and [sample](../../examples/clinical-samples/episode-review.json).

* Changing “Var du i hvile?” to “Var du ikke i hvile?” adds a negation. The old false answer still passes. The clinical digest and OPT stay unchanged. The definition digest, both companions and the Questionnaire change, even though its example URL and business version stay the same. The activity question still activates on false. **Review polarity with its dependent questions.** Record the actual administered wording, language, form bytes and version. Never carry answers across this edit on the clinical digest alone.
* A synthetic true answer to the rest question plus text for the activity detail passes the sample check despite the form condition. The neutral checker validates occurrences independently of execution. Test both branches, stale answers and repeat scope in the intended renderer before accepting a submission.
* The Bokmål title “Egenrapporterte episoder” describes self-report. The original synthetic example named `synthetic-one` as subject and `synthetic-two` as respondent. The positive fixture now explicitly uses the same synthetic participant. A regression test reconstructs the original bytes and shows that structural validation also accepts distinct reporters. Never change an actual reporter to match a label. Proxy histories require their own wording, authority and attribution evidence.

## Who reported whose history?

The [family record](../mappings/family-composition.md) concerns the index patient's history. The patient reports on themselves and the relatives. `PARTY_SELF` applies to the EVALUATION. It does not assign a relative's symptom to the patient. Keep the [sample](../../examples/clinical-samples/family-history.json), occurrence context, execution header and native files together. The linked response remains in progress.

| Subject and effective date | Reading | R4 and openEHR evidence |
|---|---|---|
| Patient, 1 January 2023 inclusive to 1 March 2026 exclusive | Explicit negative personal history in this period | `personal` and `at0003` false |
| A, 1 May 2024 | Answer withheld, with child identity `statement` and exact local reason | `bridge-reason-1` and `at0007` true |
| B, 1 June 2023 | Event retained, details absent, no child identity | `bridge-absent` and `at0006` true |
| C, 12 June 2025, added in the [interview](../mappings/family-interview.md) | Explicit negative answer for C | `related` and `at0005` false |

A true marker selects an alternative. It makes no assertion about the symptom. Match A's [reason](../mappings/explicit-absence.md) by system `urn:example:synthetic-absence`, version `1` and code `withheld`. This local code supplies no evidence of who withheld the answer or why. An unanswered choice blocks review. Never derive a reason, null flavour or negative answer from silence. Move the entire occurrence on reorder. Check the event ID, subject, date and child independently even when two answers have identical bytes.

**Respondent correction.** In the original full-record path, changing only A's reporter invalidated the execution binding. Substituting freshly hashed synthetic evidence then produced the same COMPOSITION with a different context. The narrative route already refused that reporter. [Full-record validation](../../core/src/main/java/org/openehr/bridge/AbsenceExecution.java) now rejects the changed sample under the original execution with `EXECUTION_BINDING` and under the revised binding with `RECORD_RESPONDENT`. This enforces the existing patient-only agreement. A matching ID or digest still cannot authenticate the person supplying the answers.

## What was measured and when?

| Agreement | Decision and limit |
|---|---|
| [Paired measurements](../../examples/clinical-models/paired-measurements.json) | Preserve `72.500 kg` exactly. `72.5` loses the required scale. Both units exclude zero. A quantity by itself cannot identify the measured property, method or physiological state. |
| [Repeated specimen checks](../research/repeated-details.md) | Here `0 g` is allowed. Two checks at 02:30 with offsets +02:00 and +01:00 are one hour apart. Keep the mass and seal state under the correct parent. Swapping false and withheld passes the counts but changes the ordered sample digest. Required details transfer as definitions with companions. Optional multi-field details remain blocked. |
| [Completed generic responses](../mappings/clinical-data.md) | The measurement agreement requires positive centimetres. Preserve `171.20` and `172.5`, with precision 2 and 1. The first count is zero and the second is omitted. Restart the note index under each reading. These EVALUATION entries have no separate reading times or protocols. |

**Unit display correction.** Changing the kilogram symbol to `g` used to produce two options labelled `g` for distinct codes. The original sample rejects the changed definition. A revised synthetic sample binding still passes the neutral check. The [scoped R4 adapter](../../core/src/main/java/org/openehr/bridge/ScopedFhir.java) now requires exact display and code equality on projection and import, returning `FHIR_UNIT` for this conflict. This is a local restriction without an alias table. Check the intended dimension, UCUM version, displayed selection, scale and limits separately. Never convert or pad a value to obtain a pass.

Keep effective time, recording time, response authorship and COMPOSITION context distinct. The two generic agreements now refuse an event start later than authorship by instant. Equal instants under different offsets can pass. The context still supplies facts missing from each side. A plausible chronology cannot establish when a reading was taken or whether a prefilled value was remeasured.

**Text correction.** A single U+00A0, U+0301, U+200B, U+202E or U+2800 previously reached a medicine name or [Condition description](../mappings/sdc-statements.md). All five now block both generic directions with `TEXT_DOMAIN` and the Condition preview with `STATEMENT_TEXT`. The local guard preserves accepted text. It cannot verify a medicine, interpret negation or establish a diagnosis. Some legitimate scripts need format characters excluded by this agreement.

## What the validators missed

* In the [generic R4 checks](../research/instance-fhir-validation.md) eight resources produced 16 warnings about absent narratives, language and Quantity codes. Both HL7 Validator 7.0.10 and [EHRbase SDK 2.37.0](../research/instance-openehr-validation.md) accepted a unit outside the agreement. The SDK also read `171.20` back as `171.2` with precision 2. Check original bytes and typed readback.
* The [five independent family cases](../research/independent-records.md) each retained `dom-6` with local English evidence. In [separate controls](../research/validation-diagnostics.md), HL7 accepted a false summary changing withheld to “No”. The bridge refused it. Four incompatible text substitutions produced zero JSON RM violations and an SDK template exception. Missing composer produced one RM violation and a skipped template check. Neither outcome counts as successful validation.
* The [four scoped forms](../research/scoped-validation.md) had two English and two UCUM warnings per R4 and SDC check. Local fragments for `en`, `g` and `kg` at UCUM 2.2 address only these examples. Two informational SDC occurrence messages remain. The independent [activity draft](../mappings/sdc-publication.md) and its narrative copy still lack the publisher's canonical and version algorithm required here for SDC 4.0.0. Keep both refusals.

## Reproduce the focused checks

Use the [locked Java 21 setup](../tutorials/developer-onboarding.md) and prepared caches offline. These controls mutate only temporary synthetic inputs. Some passing cases deliberately demonstrate a hazard.

```sh
set -eu
umask 077
python3 -IB scripts/core.py build
python3 -IB validation/authoring/test_model_safety.py -v
python3 -IB validation/authoring/test_constraints.py -v
python3 -IB validation/authoring/test_independent_records.py -v
python3 -IB validation/readiness/clinical/test_review.py -v
```

Published sources retrieved on 18 December 2026 UTC are recorded in the [FHIR](../research/evidence/fhir-sources.csv), [openEHR](../research/evidence/openehr-sources.tsv) and [mapping](../research/evidence/mapping-standards.tsv) registers. Review FHIR R4 4.0.1 [conditional questions](https://hl7.org/fhir/R4/questionnaire-definitions.html#Questionnaire.item.enableWhen), [response source](https://hl7.org/fhir/R4/questionnaireresponse-definitions.html#QuestionnaireResponse.source), [Quantity](https://hl7.org/fhir/R4/datatypes.html#Quantity) and [unit options](https://hl7.org/fhir/R4/extension-questionnaire-unitoption.html) alongside openEHR RM 1.1.0 [ENTRY](https://specifications.openehr.org/releases/RM/Release-1.1.0/ehr.html#_entry_class), [ELEMENT](https://specifications.openehr.org/releases/RM/Release-1.1.0/data_structures.html#_element_class) and [DV_QUANTITY](https://specifications.openehr.org/releases/RM/Release-1.1.0/data_types.html#_dv_quantity_class). The restrictions above apply to these specific agreements.
