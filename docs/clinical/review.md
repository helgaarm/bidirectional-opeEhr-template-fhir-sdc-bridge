# Independent clinical review packet

**Milestone 10 · PROD-2 remains open.** No qualified independent clinical review or clinical approval is recorded here. The engineering checks below characterize synthetic examples. A passing check can reproduce a hazard. Keep the drafts and transaction Bundles offline. Neither a reviewer record nor a passing test authorizes a clinical write, delivery or release.

## Review procedure

1. Have the owner define the intended use, permitted decisions, exclusions and accountable clinical authority for each direction. Assign independent reviewers qualified in the relevant clinical domain. Include openEHR modelling, FHIR/SDC and terminology expertise. Document independence from authorship, conflicts and how qualifications were verified.
2. Give reviewers the source definitions, context, synthetic scenarios and field policies first. Before showing bridge results or the findings below, record what each source asserts, who it concerns, when it applies, what is unknown and which outputs or refusals would be acceptable. Include an independently devised counterexample per scenario. Preserve these expectations with a timestamp and digest. Use the [source-only input sheets](independent-inputs.md) for G3, G4, G5 and G8. Keep this document and the test results out of the first pass.
3. Compare the original and returned resources field by field using the full reports, traces and actual target bytes. Check every parent occurrence and coded assertion. Record structure, meaning, behaviour and display separately. Use the relevant renderer to compare what was displayed with what was saved. Mark untested dimensions explicitly. An unchanged answer list or replayed source does not establish semantic equivalence.
4. Reconcile disagreements with the designated clinical authority. Keep the original decisions, dissent, mitigation, retest and residual risks. Refer changes affecting meaning to the owner. Keep any unresolved scope blocked.

## Generic bridge · engineering observations

The [offline tests](../../validation/readiness/clinical/test_review.py) call the compiled Java CLI with Python standard library checks. Run from the repository root with Python 3.12, JDK 21 and the [locked JARs](../../core/dependencies.sha256) already in `BRIDGE_M2` or `.cache/m2`.

```sh
python3 scripts/core.py build
python3 -IB validation/readiness/clinical/test_review.py -v
```

On 2026-12-19 all eight tests passed. The 29 calls yielded **13 synthetic review outputs, three discovery reports and 13 refusals**. One additional refusal follows the [chronology change](sdc-coding-review.md). A new control isolates the missing subject with valid event chronology. Each refusal returned exit 3 and only the expected blocked status and diagnostic code. Every successful report marked clinical approval false and equivalence unassessed. The checks compare parsed JSON including type, array order and decimal scale. They use the original fixture files for baseline inputs and private temporary files for variants and return legs.

The two [instance agreements](../mappings/clinical-data.md) are version 1.0.0 on FHIR R4 4.0.1 and openEHR RM 1.1.0 with draft OPT XML v1. Each stores one EVALUATION. G4–G7 use SDC 4.0.0 on R4, with an additional SDC 3.0.0 baseline in G6. G8 tests discovery against Web Template 2.3. These tests do not exercise Helsenorge.

| Case and material | Observed in the generic CLI | Decision needed before relying on the result |
|---|---|---|
| G1 [Medicines response and mapping](../../examples/data/medicines/) · [form](../../examples/reverse/inputs/medication-intake.json) | Only the first medicine has a note. The return retains both names in order and an explicit false follow-up. Omitting follow-up leaves it absent. JSON null in current use is refused. | Is a generic answer record suitable for this use? Define missingness, who supplied each answer and whether further reconciliation is needed. The free text provides no verified medication identity or order. |
| G2 [Measurements](../../examples/data/measurements/) | Two groups retain 171.20 and 172.5 cm with precision 2 and 1. Only the first has a zero count. Remark indices restart as 0, 1 then 0. A mismatched UCUM code, altered RM precision and a null flavour alongside a value each block conversion. | Check unit system, code, display, scale, acceptable domain, repeat identity and the treatment of omitted values. Decide whether each reading needs separate timing, protocol or state. |
| G3 [External context](../../examples/data/measurements/context.json) | The same Composition returns a different authored time if the caller supplies one. The original response rejects that changed time. A Dec 19 event supplied for a Dec 18 response now blocks both directions. Missing subject is refused with either valid or invalid chronology. | Define trusted subject linkage, composer, event chronology and source evidence. PARTY_SELF alone cannot recover a patient reference. Verify that both supplied times describe the intended event even when their order is valid. |
| G4 [Prefill and native draft](../../examples/sdc/population/measurements/) | A 48-hour policy admits an event aged 87,300 seconds. Reducing the window to 24 hours produces no items. Changing protected 171.20 to 171.2 is refused. Five fields retained from Dec 17 produce identical entry content under a Dec 18 event. | Decide when reuse is allowed, how to preserve the original event and source outside the draft, and how to distinguish a retained answer from a new measurement. Require evidence of deliberate confirmation. |
| G5 [Medicines edits](../../examples/sdc/population/medicines/submit.json) | Changing only editable `current-use` to false still produces a draft with both read-only names and the existing note. Field protection does not reconcile the answers. | Decide how to handle this combination, who may reconcile protected fields and when to withhold a result. Avoid silently removing detail or inferring medication status. |
| G6 [Observation previews](../../examples/sdc/observations/) | Each release produces three Observations with effective times from group 1, group 1 and group 2. The trace marks three remarks excluded and one count omitted. Reversing timing rows or setting one effective instant a second after issuance blocks the SDC 4 preview. | Review loss of notes and group relationships, time provenance, synthetic codes, performer, status and unresolved references. Decide whether any exclusion changes interpretation. |
| G7 [Statement preview](../../examples/sdc/statements/) | A separate annotated form produces a MedicationStatement and a text-only, unconfirmed Condition with distinct use and onset times. Both attribute the report to the supplied source. Changing verification to confirmed blocks both entries. | Review the underlying assertions separately, medication reference, reporter versus recorder, status and coding versions. No causal relationship or indication is established. Keep both POST requests offline. |
| G8 [History definitions](../../examples/semantic/history/) | Both “Asthma” candidates score 100. With the original code, the bridge proposes personal history. Removing it leaves neither eligible. Changing only the code to family history proposes the family path despite the unchanged personal-history wording. All three reports retain unresolved context. | Check whose history is described against the whole form, template path, code system, version and binding evidence. Withhold a decision when these conflict. A proposal cannot transfer an answer. |

G3–G5 and G8 demonstrate why a syntactically accepted conversion or proposal can still require intervention. These are characterization tests. If a reviewed policy later changes a result, replace the corresponding expectation with evidence for the new policy.

### Evidence to inspect alongside the tests

Use the [instance](../tutorials/milestone5-data.md), [SDC](../tutorials/milestone6-sdc.md) and [discovery](../tutorials/milestone7-semantic.md) walkthroughs to inspect each baseline after recording independent expectations. For a changed case, use the corresponding test method to identify the exact input edit. Keep the request, original context, report, trace and returned target together. Record both wire hashes and internal report hashes where available. Object order, whitespace and encoding can change a wire digest without changing the parsed record.

- Compare the [14 wire round trips](../../validation/instances/roundtrip.json), [FHIR controls](../research/instance-fhir-validation.md) and [openEHR controls](../research/instance-openehr-validation.md). The base FHIR validator accepted a wrong unit. The unit rule belongs to the specific agreement. The broader [model round trips](../research/roundtrip-results.md) show separate losses.
- Inspect [SDC validation](../research/sdc-runtime-fhir-validation.md) for unresolved references and Condition coding version warnings. Review the [population policy](../mappings/sdc-population.md) and the [discovery review contract](../mappings/semantic-review.md). Its engineering decision digests cannot authenticate clinical reviewers.
- G1–G8 cover selected JSON paths only. Extend the review for new forms, multiple entries or events, additional wire formats, expression behaviour, accessibility, terminology and real deployment workflows. See the [support matrix](../specifications/support-matrix.md) for boundaries. No real records are needed for this packet.

## Optional Helsenorge review · separate evidence

Use this section only when that profile is explicitly selected. The following are prior Milestone 9 observations, excluded from G1–G8. Norwegian content or use of a national standard does not select an editor, renderer, service or workflow.

| Case | Prior observation | Additional evidence needed |
|---|---|---|
| H1 [Language variants and authoring](../research/helsenorge-structor.md) | The tested Structor mapper skipped two variants with short language tags. In a separate case, distinct coding systems shared a code and both options acquired the same translated display. | Obtain qualified bilingual review for every intended language, including wording, polarity, help and options. Verify the exact administered bytes, form version, language evidence and resulting answers independently for each variant. |
| H2 [Renderer state](../research/helsenorge-refero.md) | Refero 24.1.2 (historical) and 26.0.14 inserted false without interaction on fresh forms. Version and language were absent from fresh responses. A displayed check can also coexist with no stored answer. | Test the intended filler and settings with untouched, explicitly false, true, cleared and hidden states. Compare visible state, user action and serialized response across language, form and respondent changes. Require evidence of intent. |
| H3 [Draft SDF validation](../research/helsenorge-validation.md) | Six draft-profile instance checks had zero errors while the published definitions produced 15 errors in ten of eleven files. | Resolve the accepted profile versions, source defects and workflow contracts separately with the responsible parties. No NHN acceptance or access is established. |

## Proposed acceptance criteria and record

For each proposed use, require an independent disposition for every applicable case, including every counterexample, exclusion and loss. Record a reason for each exclusion from scope. Require exact agreement with the independently recorded expectations for subject, event, scope, polarity, missingness, values, units, precision, codes, provenance, edit restrictions and refusal behaviour. Require the same for displayed and submitted state wherever rendering is in scope. An unknown, unexplained difference, unresolved hazard, missing review or unsupported dependency keeps that use blocked. A refusal can be the expected result.

Copy the blank record below into the designated controlled review system for each case, direction and reviewer. Retain only synthetic evidence. Keep reviewer identity verification and signatures outside public fixtures. Bind the review to exact inputs and outputs using full SHA-256 digests and a separately authenticated decision record. A hash alone cannot establish authority.

| Record field | To be completed by the independent review process |
|---|---|
| Record ID, revision, preceding or superseded decision, UTC date | |
| Case ID and variant, direction, intended use, population and exclusions | |
| Reviewer identity reference, qualifications, verification authority, independence and conflicts | |
| Build revision, engine, renderer and settings, applicable standard and profile releases | |
| Source and target IDs, business versions, language, mapping, catalogue and terminology versions | |
| Evidence references and SHA-256 for definitions, synthetic input, context, policy and independent expectations recorded before inspection | |
| Run or discovery ID, output and report digests, full source and target paths with occurrence indices, refusal codes | |
| Expected versus observed structure, meaning, behaviour and display, including omissions and lost context | |
| Hazard, potential consequence, severity rationale, uncertainty, mitigation, accountable person and due date | |
| Disposition for this use, reasons, dissent, adjudication, retest evidence and residual risk decision | |
| Authenticated decision reference, signature verification, validity period, revocation and review triggers | |

Reopen affected decisions when models, codes, mappings, context rules, renderer, implementation, deployment or intended use change. A clinical review decision has its own scope. Security, licensing, standards validation, operational readiness and owner approval remain separate gates.
