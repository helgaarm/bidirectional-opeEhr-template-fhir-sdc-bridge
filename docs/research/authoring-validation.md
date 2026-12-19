# Milestone 11 · Independent authoring results

**18 December 2026.** Three synthetic definitions produced paired review drafts. The fourth definition passed the authoring checks and was refused by the writers. All four are experimental. The [source contract](../specifications/authoring-model.md) can carry clinical distinctions that disappear from both drafts. No clinical mapping has been verified.

## What survived

| Independently authored source | Clinical nodes | Form items | Bound IDs | Observed result |
|---|---:|---:|---:|---|
| [Activity, Nynorsk](../../examples/authoring/clinical-only.json) | 3 | 0 authored, 3 proposed | 3 proposed | One group, a mandatory Boolean and optional notes. Without the explicit clinical-order option both outputs are withheld. |
| [Symptom history, English](../../examples/authoring/symptom-history.json) | 4 | 6 | 3 | A clinical wrapper has no form binding. Two visual groups and one display have no storage roles. Patient and relative have identical prompts and different IDs. |
| [Episodes, Bokmål](../../examples/authoring/episode-review.json) | 4 | 4 | 4 | One optional repeating group. The Boolean in this occurrence controls an optional sibling on literal false. Count and free-text presentation order differs from storage order. |
| [Paired measurements, Nynorsk](../../examples/authoring/paired-measurements.json) | 2 | 2 | 0 exported | Both outputs withheld. Two to four measurements and per-unit precision and range cannot be enforced by the paired policy. |

The [recorded comparisons](../../validation/authoring/evidence.json) show **10 structural bindings and zero verified clinical bindings** across three successful pairs. Clinical nodes, form items and bindings count different things. The direct reader checks the actual XML and JSON for labels, identifiers, parents, sibling order, scalar types, occurrence bounds, repeated scope, attribute existence, collection cardinality and the two Boolean conditions. It aligns by explicit identity. It never fills a missing target value from the original definition.

For each pair the [reader](../../validation/authoring/readback.py) refused ten variations. They include reversed siblings, swapped paths, changed requiredness or condition, a change of value type, a fake approval, a changed author, injected bindings or defaults, active status and a DOCTYPE. The Java replay compares the entire output, including the manifest and report. These are independent checks of selected properties. They establish neither semantic equivalence nor a clinical round trip.

## Single changes at fixed model ID and business version

The [replay](../../validation/authoring/verify.py) mutates one property of the history definition at a time. It also tests Unicode outside the basic multilingual plane. These are temporary comparisons, never published revisions.

| Edit | Questionnaire | OPT | Conclusion |
|---|---|---|---|
| Change the subject from relative to patient | Identical | Changed source digest and draft identifiers | A form alone cannot prove who a question concerns. The XML digest detects an edit without expressing the subject. |
| Change the question prompt | Changed | Identical | Storage path identity is independent of the text of a question. |
| Flip the condition | Changed | Identical | Form enablement cannot be inferred from the OPT. |
| Change a clinical label | Identical | Changed | Display text and clinical dictionary text are separately authored. |

The [Java tests](../../core/src/test/java/org/openehr/bridge/AuthoringTests.java) also exercise changed event timing, terminology versions, missing precision versus zero, duplicate labels, an empty decimal interval at a specified scale, unsupported units, moved bindings, required-answer guards, reordered unrelated branches and tampered evidence. No clinical meaning is inferred from equal bytes.

## Independent standards checks

The [pinned execution record](../../validation/authoring/standards.json) covers the exact drafts generated in the three successful runs. HL7 Validator 7.0.10 using base FHIR 4.0.1 returned zero errors and one warning. The English Questionnaire had a terminology warning at `Questionnaire.language`. The offline validator could not verify the BCP 47 code against its packaged terminology. The two Norwegian drafts had no warnings. An earlier diagnostic about missing XHTML language attributes was fixed by supplying both lang and xml:lang. All three duplicate-link controls failed que-2.

All three OPTs passed [ITS-XML 1.0.2 and XMLBeans 3.1.0](../../comparison/fixtures/sources.lock.json). EHRbase SDK 2.37.0 projected each into a Web Template 2.3 with matching template and root identities. Omitting the template ID failed both XML checks in all three controls. These checks do not validate a clinical archetype, an SDC implementation guide, terminology equivalence, workflow behaviour or a generated Composition. No standards validation of a withheld target was attempted.

## Checks against earlier model evidence

We used these sources to challenge the assumptions in the new model. None was converted into a clinical mapping.

- The [national CKM replay](norwegian-ckm.md) reproduced the 38 pinned source checks, including 349 national and 93 remote archetype entries and 75 national template records. The [context review](norwegian-question-context.md) shows why repeated ancestry, optional values and terminology scope need distinct checks. The test cases use newly written synthetic data. Source and derived CKM files remain private.
- We repeated the [international ADL snapshot probe](norwegian-modelling.md#from-openehr-terms-to-a-language-specific-form). Revision 1.0.2 has 47 matching English and Bokmål term IDs and four parser warnings. The [national index](../../validation/norway/archetypes.tsv) records revision 1.0.0 for 1078.36.3103 asset 4. Neither the common identifier nor the 47 keys establishes equivalence. This comparison uses a pinned Ehrtslib snapshot. Current international CKM publication and clinical approval remain unverified.
- The [independently written SDC fixture](../../formats/sdc/fixtures/stu4.json) includes a repeating group, coded options and behaviour beyond the typed condition. Re-import through `inspect-r4` left five form items, five exclusions and zero inferred clinical nodes. The existing import contract remains separate. No automatic promotion into the new authoring model was attempted.

## Reproduction

Use the [onboarding guide](../tutorials/developer-onboarding.md) and [locked validator setup](../../validation/reverse/README.md). Set `BRIDGE_M2`, `COMPARISON_CACHE` and `POC_CACHE` to the prepared core, SDK/XML and HL7 caches respectively. For CI cache acquisition see the [reverse workflow](../../.github/workflows/reverse-validation.yml). Run the following offline from the checkout root with the pinned Python tools, JDK 21, Node 24, TypeScript and .NET 10.

```sh
set -eu
umask 077
python3 -IB scripts/core.py test
python3 -IB scripts/check-schemas.py -v
bash scripts/check-contracts.sh
python3 -IB validation/authoring/test_validate.py -v
python3 -IB validation/authoring/verify.py
python3 -IB validation/authoring/verify.py --standards
```

The last two commands check the committed results. `--report` alone prints proposed comparison evidence. With `--standards --report` the comparison must already reproduce before proposed independent results are printed. Neither operation updates pins. Inspect all changed fields, errors and negative controls before accepting a new record. The [standalone validator](../../validation/authoring/validate.py) also accepts one to sixteen pairs of trusted synthetic Questionnaire JSON and OPT XML files. It reports structural outcomes without establishing model identity.

To repeat the source checks separately, follow the [private CKM acquisition instructions](../../validation/norway/README.md#verify-the-evidence), run `node validation/helsenorge/terminology.mjs` on the pinned public ADL archive and run `python3 -IB scripts/core.py inspect-r4 formats/sdc/fixtures/stu4.json`. The historical script location conveys no Helsenorge profile requirement. No model bytes are sent to a service.
