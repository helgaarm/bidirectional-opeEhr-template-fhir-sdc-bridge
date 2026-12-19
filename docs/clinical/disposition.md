# Clinical and coding decisions for the source preview

**19 December 2026 · v0.1.0-preview.1 · synthetic evaluation only.** The project owner authorized publication of the source with known issues. The bridge can produce useful drafts for comparison. Do not use them to make clinical decisions, update a chart, populate a live form or submit a transaction.

This is an AI-assisted clinical informatics and software review of the repository through Milestone 11, starting at `1c124f2`. It covers the supported workflows in the [feature matrix](../specifications/support-matrix.md), their example agreements and the evidence cited below. It does not establish population safety, exhaustive coverage of imported models, independent professional coding verification or clinical approval. No new clinical code equivalence is asserted. The [independent review packet](review.md) and its [blinded inputs](independent-inputs.md) remain open.

## Decisions by clinical risk

| When this happens | Decision for this preview | What still has to happen |
|---|---|---|
| Meaning depends on a unit, an ADL definition, local option wording or translation | Compare the underlying definitions and reports. Three materially different pairs yielded identical forms. Reject duplicate code identities as usable options. Withhold reuse where prefixes or coding displays add unexamined wording. | Review the actual administered wording, language, answer polarity and target path in each direction. A generic OPT can still omit qualifiers. [Definition review](model-conversion-review.md) |
| A history code conflicts with the person named by the question | Reject the proposal for clinical use even if scored 100. Separate the person the fact concerns, the respondent and the recorder. The full family record blocks proxy reporters even with refreshed evidence. | Verify independent sources for each parent, event, relationship and reporter. Codes alone can still lead discovery to the wrong subject in [G8](review.md). |
| A family member has no details | Preserve the relative. Keep explicit No, withheld, missing collection and unanswered distinct. Require one selection per relative in the fixed interview. | Do not substitute a negative family history, standard null flavour or standard data-absent reason. External equivalence requires a scoped agreement. [Family review](model-safety-review.md) |
| A question or its enabling condition changes | Keep the administered form and revision. Do not transfer answers on the clinical hash alone. The self-report example now uses one synthetic participant. | A neutral sample may contain a value hidden by a form rule. Require behavioural replay, including stale answers and repeat context. [Clinical constraints](../specifications/clinical-model.md) |
| A quantity is ambiguous | Retain decimal spelling, unit triple, per-unit bounds, scale, protocol, state, event and original offset. The scoped R4 path blocks a symbol different from the UCUM code. | Require independent dimension and range checks. Never infer kilograms from a weight label or calculate BMI from unmatched events. The general browser entry still accepts unverified units. |
| An event appears after authorship or a prior observation is reused | Both completed synthetic agreements refuse a start later than authorship. Preserve distinct source, effective, authored and recording times. | Hold the G4 prefill for reconciliation. Require evidence of remeasurement before assigning a new effective date. A freshness window or repeated entry alone is insufficient. [Population review](sdc-coding-review.md) |
| A person answers No to current use but protected medication names remain | Hold G5 as contradictory. Keep both responses for reconciliation. Never infer discontinuation, erase protected names or create orders. | Confirm current versus historical use, formulation, route, dose, schedule, reporter and medication identity. The generic record can still contain both assertions. The proposed [screening link](../../mappings/openehr/medication-review.json) stays non-executable. |
| An answer is invisible or a returned response changes a value | Refuse unreadable input in the reviewed paths. Preserve accepted text exactly. The browser checks returned answers and source association, and shows the position of exported repeats. | Test legitimate scripts needing format controls separately. Verify the actual renderer, protected fields and data submission independently. [Workbench review](workbench-safety-review.md) |
| Norwegian codes or labels look interchangeable | Keep the versioned model, dictionary occurrence, language and question context together. Keep all seven strict CKM conversions blocked, six partial drafts private and all chemistry defaults withheld. | Resolve the chemistry and question context with source stewards. Review SYSVAK state transitions separately. Structor, Refero, Skjema and Helsenorge conventions belong only to the selected service. [Norwegian review](norway-coding-review.md) |

The holds on G4, G5 and G8 are clinical dispositions. The engineering examples deliberately retain the counterexamples. An application must not interpret a review output as permission to write. See [ADR 0028](../adr/0028-clinical-review-boundaries.md).

## Coding decisions

The [machine-readable register](../../validation/readiness/clinical/decisions.json) records **46 distinct coded identities and three identifier namespaces** across 31 system/version rows. This test inventory includes the new [conversion notice](../specifications/conversion-warning.md) as report metadata. The number of clinical codes has not changed. The [offline checks](../../validation/readiness/clinical/test_coding.py) scan JSON in `examples/`, `mappings/` and `profiles/` for explicit system/code, unit and openEHR terminology/code-string pairs. They also check all twelve mapping files, the direction of the equipment ConceptMap, subject distinction, agreement status and selected extraction fields. A null version records missing evidence. It never matches every version. The scan excludes embedded XML, source strings, free text, implicit code systems, private models and dynamically supplied terminology. The linked reviews cover those boundaries separately.

| Register use | Decision and rationale |
|---|---|
| `status-only` | Retain R4 4.0.1 meanings for medication statement status and both Condition axes. Active and unconfirmed can coexist. Do not map inactive to resolved, stopped to never taken or unknown to false. Do not upgrade coding versions merely to suppress four validator warnings. [Release-specific definitions](sdc-coding-review.md) |
| `unit-only` | The reviewed height agreement uses `cm`. The scoped mass pair uses `g` and `kg` on UCUM 2.2. Keep unversioned uses separate. A valid unit outside an agreement still fails that agreement. [UCUM controls](../../validation/authoring/validate_scoped_terms.py) |
| `explicit-absence` | `unknown` and `withheld` are local reasons, allowed only where declared. The marker is structural. It never asserts a disease or records an affirmative answer. [Absence convention](../mappings/explicit-absence.md) |
| `metadata-only` | Keep the bridge warning outside clinical content. Preserve encoding, language, territory, event category 433, setting 238, SDC launch context and declared version algorithm in their own roles. Use only supplied execution metadata. The independent activity form still lacks its own publisher canonical and version algorithm. [Publisher evidence](../mappings/sdc-publication.md) |
| `identifier-only` and `service-review` | Form numbers and identifiers are identifiers. Treat Volven 7618 code 3 as service-specific review evidence. Never derive patient consent, entitlement or national applicability from it. [Helsenorge evidence](norway-coding-review.md#helsenorge-only) |
| `test-only` | Local terms, `example.org` systems, the temperature proposal and the equipment ConceptMap demonstrate mechanics. Do not reuse bare at-codes, treat the fixture reviewer as a clinician or reverse the two synthetic equivalent claims. [ConceptMap rules](../mappings/semantic-terminology.md) |

**Withheld crosswalks.** No automatic LOINC, SNOMED CT, ICD-10/11, ICPC-2, ATC or national clinical assignment is supported by this evidence. A generic symptom, medication name or Observation label cannot establish a diagnosis, verified drug, specimen, method, laterality or clinical status. Do not assign a blood-pressure panel or component code without its specific measurement evidence. Preserve source codes as supplied, including edition, binding strength and language where available. New equivalences need an authorized edition, licensed evidence, context and direction, independent counterexamples and accountable human approval. Keep AI suggestions and discovery results provisional.

## Reproduce

Use the locked dependencies and commands in the linked reports. From the repository root with the Java cache installed, run the following offline.

```sh
python3 scripts/core.py test
python3 -IB validation/readiness/clinical/test_coding.py -v
python3 -IB validation/readiness/clinical/test_review.py -v
python3 -IB validation/authoring/test_model_safety.py -v
python3 -IB validation/semantic/test_model_conversion.py -v
python3 -IB validation/norway/test_coding_scope.py -v
python3 -B validation/readiness/assess.py --check
```

The format controls require the [comparison cache](../../.github/workflows/formats.yml) and the Norwegian checks use the pinned XML dependencies. Run the private CKM replay separately where authorized. The [project status](../../PROJECT_STATUS.md) and [readiness report](../../validation/readiness/assessment.json) distinguish engineering results from clinical and distribution decisions.
