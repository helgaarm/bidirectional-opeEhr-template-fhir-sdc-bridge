# What the workbench shows and saves

**19 December 2026 · synthetic engineering review of `1c124f2` and follow-up controls.** Keep these drafts offline. No clinical use, deployment or record submission is approved. The [independent clinical review](review.md) remains open.

| Hazard observed in the baseline | Control and remaining limitation |
|---|---|
| A height of `171.20` with an arbitrary unit can look like a checked measurement. | [Form preview](../../web/src/preview/QuestionnairePreview.tsx) now warns beside the unit input. It preserves the decimal token and stores the entered unit as text. It cannot verify UCUM membership, source limits, precision or agreement with “Height in centimetres”. Check the original definition and conversion losses before interpreting any quantity. |
| Two choices can share a code across systems or versions. The selector previously showed only the label and code. | Different systems or versions appear alongside the options. The selected code, system and version remain visible. Missing metadata stays unspecified. The [bounded renderer](../mappings/workbench-renderer.md) still refuses duplicate identities, ambiguous same-code and same-display pairs, unsupported controls and conflicting disabled answers. Terminology validity and translation require separate review. |
| Entry 2 may become the first exported reading when entry 1 is blank. | The preview marks omitted blank entries and shows the new draft position for later groups and answers. Zero and explicit false remain answers. Missing required fields may remain in an in-progress response. Never use the displayed ordinal alone to identify a person or event. |
| A separate completed response with its own subject and time appeared even after changing the source FHIR release. | [Export](../../web/src/panels.tsx) now identifies the completed Measurement notes fixture and offers it only for R4 4.0.1. The user's synthetic draft remains separate. Keep the exact form and release with each draft, especially an unlinked one. |
| Matching copies of an SDC response could conceal a changed editable answer. | The [packet session](../../web/src/preview/expressions.ts) checks request and result digests, metadata, item order, answer types and preserved edits. A cleared prefill must stay cleared on recalculation. Java still owns initialization, calculations and enablement. A digest cannot prove intent or validate the expression clinically. |

The generic draft now rejects blank fillers, isolated combining marks and Unicode formatting controls in typed answers and units. It also refuses ambiguous invisible coding fields. Accepted text retains its original spelling and combining marks. The guard can exclude valid scripts or emoji requiring formatting characters. It does not judge clinical completeness or diagnose unsupported glyphs. The packet check rejects misplaced enablement pointers, nested returned items and unaccounted-for empty calculated answers. A cleared stale calculation can retain a matching empty item.

## Separate workflows

The [family interview](../mappings/family-interview.md) keeps the index patient as respondent. Each dated relative has one choice. Unanswered blocks review. No, answer withheld and details absent carry different meanings. Browser checks cover clearing, moving, adding and removing entries, stale replies and refusing edited technical markers in ordinary preview. Keep the complete review package. The native records alone cannot establish attribution.

A Bokmål form with two coding systems stays in generic preview. Only the explicitly selected [Helsenorge panel](../mappings/helsenorge-panel.md) uses the profile workflow. Previously, only authoring checked both input digests in the browser. The [panel adapter](../../web/src/helsenorge/review.ts) now checks the supplied file digests on every action, including blocked results. It also checks the requested language, translated draft bytes and review-only status. A mislabeled Bokmål draft requested as Nynorsk and a report for a different response both withhold output. The [Norwegian review](norway-coding-review.md) describes separate evidence needed for wording, clinical intent and access.

## Offline reproduction

Use the [workbench prerequisites](../../web/server/README.md#build-and-start) with the built core, locked dependencies and local Chromium. Run from the repository root.

```sh
npm test --prefix web
npm run build --prefix web
npm run e2e --prefix web
```

These are local Node and Chromium checks. They do not establish accessibility conformance, user comprehension, standards validation or behaviour in another renderer.
