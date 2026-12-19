# Review a synthetic family history

Use **Family history** in the [local workbench](../../web/server/README.md#build-and-start). The patient reports on themselves and one to three relatives. All identities and dates are fixed synthetic examples. The editor opens blank and never loads an uploaded form or patient record. It does not submit data.

1. Choose **Yes** or **No** for the patient. Select exactly one answer for each relative. Arrow keys move between choices in a group. **Clear** returns it to unanswered. An unanswered group blocks review.
2. To see a known case, select **Load reviewed example**. The patient reports no prior symptom, A has a withheld answer and B has no details. “Reviewed” here refers to the synthetic engineering fixture.
3. Add C, select **No**, then move C to the top. Check the summary by name and event date. Reordering keeps the answer with the person. Removing a relative removes that repeat entirely. Re-adding the person requires a fresh answer.
4. Choose **Review answers**. After the checks pass, **Download review** saves one JSON file containing both representations and their supporting evidence. Editing any field clears the review. A failed request leaves the choices available for correction or retry. Leaving the page clears the interview.

The [patient](../../examples/clinical-models/family-history.json) answers throughout. The interview covers 1 January 2023 inclusive through 1 March 2026 exclusive. A, B and C have event dates 1 May 2024, 1 June 2023 and 12 June 2025. Those dates differ from the synthetic COMPOSITION context start. The patient’s own answer cannot carry absence in this example.

## Read the alternatives

| Selection for one relative | ClinicalSample 0.3.0 | R4 child and value | openEHR child and value |
|---|---|---|---|
| Yes | Details present, related field true | `related` true | `at0005` true |
| No | Details present, related field false | `related` false | `at0005` false |
| Answer withheld | Details present, child with one explicit reason and no Boolean | `bridge-reason-1` true | `at0007` true |
| Details absent | Relative and event remain, `collectionPresent` false and no child occurrence | `bridge-absent` true | `at0006` true |
| Unanswered | No sample can be submitted | No export | No export |

Only the first two selections express a Boolean symptom answer. Each technical marker must be true and exclusive within the repeat. A marker represents the selected state. The reason is `urn:example:synthetic-absence`, version `1`, code `withheld`. [Standards review](../research/family-absence-standards.md) found no authorized translation to a FHIR Data Absent Reason or openEHR null flavour. Never infer refusal, inability to answer or a negative history from missing details.

The R4 parent is `history`. Its first child is `personal`, followed by one `family` group per relative. The openEHR parent is `at0002` with personal ELEMENT `at0003` and one CLUSTER `at0004` per relative. Use the [R4 manifest](../../examples/absence-manifests/sdc.json), [OPT manifest](../../examples/absence-manifests/opt.json) and ordered occurrence contexts to recover the person, event, provenance and child identity. A, B and C have possible child IDs `statement`, `answer-b` and `answer-c` respectively. An absent collection consumes no child ID. A path or ordinal by itself does not identify a person.

## Run without a browser

From the checkout root, prepare the [locked Java classpath](../../web/server/README.md#build-and-start). Keep results in a private directory. The [input](../../examples/family-interview/choices.json) is the three-relative case before reordering.

```sh
set -eu
umask 077
work=$(mktemp -d)
python3 -IB scripts/core.py family-interview examples/family-interview/choices.json > "$work/review.json"
```

The library entry point is [`FamilyInterview.review(byte[])`](../../core/src/main/java/org/openehr/bridge/FamilyInterview.java). The workbench [local transport](workbench-operations.md) uses `op` equal to `family` with the exact request encoded as a `source` string. These three callers share the same engine and checkout fixtures. The request can contain only `policy` equal to `family-interview/1.0.0`, `personal` equal to `yes` or `no`, and `relatives` with one to three distinct `id` values drawn from `a`, `b` and `c`. Each relative also requires `choice` equal to `yes`, `no`, `withheld` or `absent`. The maximum request size is 4096 UTF-8 bytes. Duplicate keys, additional fields and execution or record inputs are refused.

A successful CLI call exits 0 with `status` equal to `review` and `clinicalApproval` false. Domain refusals exit 3 with only an error code. `INTERVIEW_REQUEST` identifies invalid selections, `INTERVIEW_FIXTURE` missing or changed pinned files and `INTERVIEW_REPLAY` a failed internal check. Invalid options, unreadable input or outer limits can fail earlier. Discard any unsuccessful output.

## Keep the complete result

- `model` and `sample` are sorted neutral evidence. `execution` retains the [pinned synthetic header](../../examples/absence-execution/family-history.json) with only the new sample digest changed. The fixed engineering date is 19 December 2026.
- `questionnaire` and `response` are the unchanged experimental Questionnaire and a linked in-progress R4 response with English narrative. `opt` is the draft XML string. `composition` is the corresponding full synthetic RM 1.1.0 record.
- `sdcManifest`, `optManifest`, `sdcContext` and `optContext` accompany the native files. Preserve compact JSON byte order, use the decoded UTF-8 XML string, and retain each original digest. Sorting a manifest or rebuilding it from the sorted model can invalidate its pin.
- `request` and `report` identify the selected choices, policies, source file digests and section digests. `bidirectionalReplay` records the two internal transfers. External validation remains separate. A digest cannot establish authority over a changed record. The bundle is never accepted as a new interview request.

The generic preview, reverse projection and expression engine refuse the reserved technical form. This also applies when its canonical changes but a reserved link ID or marker caption remains. The generic importer flags `Q_ABSENCE_POLICY_REQUIRED` and retains the form for inspection. The editor never interprets an upload as the trusted example. Removing every reserved identifier and label would erase the signal. Treat any such edit as an unreviewed definition.

## What the evidence establishes

The [seven cases](../../validation/authoring/interview-evidence.json) cover one, two and three relatives, every state for every relative, both patient answers and intact reordering. Independent Python expectations cover the complete native choices, narrative, dates, roles and evidence. HL7 Validator 7.0.10 checked the linked R4 4.0.1 responses offline with a pinned English-only terminology fragment. All seven returned “All OK”. Direct OPT checks and EHRbase SDK 2.37.0 readback matched all seven records with zero RM and Web Template violations. Six malformed requests produced no record. These outcomes concern the seven exact files only.

The [Java and TypeScript comparison](../../validation/authoring/interview_matrix.mjs) exercises all 984 complete choices in this fixed editor. Two patient answers combine with 12 single-relative, 96 ordered two-relative and 384 ordered three-relative cases. It checks the editor request, both native answers, narrative, contexts, digests, unique samples and refusal of an answer set for a different request. The seven independently validated input digests must occur in that matrix. [Browser tests](../../web/e2e/family.spec.ts) separately cover keyboard interaction, mobile layout, stale replies, retries and download safety.

The [independent record experiment](../research/independent-records.md) demonstrates that valid native files may still have conflicting attribution. [Repeated measurements](../research/repeated-details.md) demonstrate additional constraints outside this policy. Neither this workflow nor those experiments authorize clinical reuse, publication, a general renderer or migration of old evidence.

For each of those seven cases the matrix also replaces the response subject, response source, recorder or record start time and recomputes the transport digests. All 28 edits must fail. The editor pins the compact execution, response and COMPOSITION headers together in that order. It excludes only the sample digest, response items and text, and COMPOSITION data items. Those variable fields have separate checks.

## Repeat the checks

Follow the [offline validator setup](../research/scoped-validation.md#reproduction) and [workbench setup](../../web/server/README.md#build-and-start) first. Run from the checkout root with the locked caches and an installed Playwright Chromium. Set `BRIDGE_CHROMIUM` for a local Chromium executable when necessary. The validators and browser use synthetic inputs only. Allow one workbench client at a time.

```sh
set -eu
umask 077
work=$(mktemp -d)
python3 -IB scripts/core.py test
python3 -IB -m unittest discover -s validation/authoring
python3 -IB validation/authoring/verify_absence.py --stage "$work/drafts"
python3 -IB validation/authoring/verify_composition.py --stage "$work/drafts"
python3 -IB validation/authoring/verify_interview.py --stage "$work/reviews" "$work/drafts"
python3 -IB validation/authoring/verify_independent_records.py --check "$work/drafts"
python3 -IB validation/authoring/verify_repeated_details.py --check
python3 -IB validation/authoring/verify_migration.py --check
node validation/authoring/interview_matrix.mjs
npm run build --prefix web
npm test --prefix web
python3 -B web/server/test_server.py -v
npm run e2e --prefix web
```

Use `--check` instead of `--stage "$work/reviews"` to compare evidence without retaining bundles. Keep the earlier [full validator and narrative checks](../research/independent-family-review.md#reproduce-the-checks) alongside this new evidence. See [ADR 0026](../adr/0026-family-interview.md) for the decision boundary.
