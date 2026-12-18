# Comparing a returned definition

Use synthetic definitions only. The workbench checks differences between two models. **It does not establish clinical equivalence, validate conformance or test what a renderer will do.** A stored copy of the original cannot supply evidence that a concept survived conversion.

## Try a comparison

1. Convert **Equipment check** in extended mode. Open the round-trip tab and choose **Run round trip**. A blocked first conversion has no draft to send back. The workbench never changes modes to obtain one.
2. Select the **Equipment checked** row marked **Changed**. The Web Template requires one occurrence. The proposed OPT permits zero or one ELEMENT for the answer. Within that ELEMENT, the value still has one occurrence. Inspect both `answerOccurrences` and `occurrences`.
3. Use the search box to locate a node, ID, field or category such as `Constraints`. Filter by **Source only** and **Return only** to find unmatched nodes. The separate **Document metadata** row shows changes outside the node list.
4. Save **Differences JSON**, the returned definition and **Return report** together with the original inputs, first draft and first conversion report. For OET this includes the supplied ADL dependency. Keep these files private. Field comparisons and reports can contain verbatim definition text.

Each click starts a fresh local conversion of the **exact first target** using the same release, mode and date. The return request omits the original input, dependency, manifests, loss reports and preserved fragments. It uses the selected FHIR version (4.0.1, 4.3.0 or 5.0.0), fixed at 4.0.1 for a Web Template. The browser checks the SHA-256 digests of all three files against the two conversion results. These checks detect accidental mixing of runs. They cannot authenticate a report. A blocked return has a report but no returned model to compare.

## What is measured

| Start | Conversion route | Compared data |
|---|---|---|
| FHIR Questionnaire | Questionnaire → draft OPT XML v1 → Questionnaire | Original and returned Questionnaire JSON, including groups, item order, parent relationships and document fields. The return needs the local definition readers enabled with `--formats`. |
| Web Template 2.3, ADL 1.4 or 2, OET, OPT XML v1 or OPT 2 | openEHR definition → Questionnaire → draft OPT XML v1 | The first reader’s canonical clinical nodes and the second writer’s proposed clinical nodes, plus format, version, artifact ID, title and language. The download contains the actual draft OPT. This comparison does not reimport that XML or regenerate the original syntax. |

The [comparison code](../../web/src/compare/compare.ts) aligns only through projected manifest entries. Equal captions, sibling order and similar codes never establish identity.

- **Questionnaire.** Follow the original item's `linkId` and JSON Pointer to its OPT path in the first manifest. Look up that exact path in the second manifest and resolve the new `linkId` against the actual returned JSON. A projected ELEMENT and its value can share the same form ID. The reverse path identifies the value. An absent flag differs from an explicit false in this view, even when the release gives them the same effective meaning. No expressions run.
- **Clinical graph.** Join the first reader’s node ID to an intermediate `linkId` and from there to the draft target ID. An ELEMENT owner maps to the returned value’s direct ELEMENT parent. This keeps owners and values distinct when both bind to one question. A Web Template leaf flattens the owner and value. The derived `answerOccurrences` field compares its bounds with the proposed owner’s bounds, separately from the returned value. This is a structural comparison only. It cannot infer answer presence or a null policy.
- **Limits.** The clinical comparison omits source references, preserved constructs, graph dependencies and context outside the nodes. It compares labels by language and text. It cannot recover restrictions that the reader omitted or retained only as evidence. Inspect both loss reports for intermediate changes, terminology, missingness, collection constraints and context. A field displayed as absent can have moved to another part of the graph.

## Reading the difference file

The file records the scope, run IDs, release, mode, date, three digests, node counts, metadata differences and node pairs. Each pair includes its locations and, where aligned, the OPT path or intermediate `linkId`. Pointers are relative to the Questionnaire or to the `canonical` object of each result. A source-only or return-only node lacks a manifest match. Those counts alone cannot establish loss or invention of clinical meaning. Ambiguous alignments are refused.

Each differing field contributes once, including each field of unmatched nodes. The file keeps values as JSON **text** to preserve numeric digits and scale. A JSON null in the difference record means the field was absent. The string `"null"` represents a present JSON null. Arrays retain order and count as a single field. Object member order and whitespace outside strings are ignored. The browser requires Web Crypto and a JSON parser with numeric token source access. Downloads of the returned model and report use the original response strings.

These counts can differ from the [earlier SDK experiment](../research/roundtrip-results.md), which used a separate XML validation and Web Template projection step and applied comparison defaults to some FHIR flags. The workbench performs neither operation.

## Local checks

Run `npm test` in [web](../../web/). The [comparison tests](../../web/src/compare/compare.test.mts) exercise exact return requests, ambiguous joins, stale bytes, duplicate captions, parent changes, terminology, precision and owner/value separation. The following synthetic checks also exercise the local readers.

| Example | FHIR version | Aligned / source | Return only | Inspect |
|---|---|---:|---:|---|
| [Vital signs](../../web/examples/vital-signs.json) | 4.0.1 | 13 / 14 | 11 | Compare the quantity constraints on systolic pressure. Body position has no match. |
| [Equipment check](../../examples/poc/template.json) | 4.0.1 | 4 / 4 | 5 | The source COMPOSITION and EVALUATION both map to CLUSTERs. |
| [Medicines you take](../../examples/reverse/inputs/medication-intake.json) | 4.0.1 | 6 / 6 | 2 | The current-use code disappears and the medicine name changes from string to text. |
| [Intake constraints](../../examples/reverse/inputs/intake-constraints.json) | 4.0.1 | 4 / 12 | 2 | Search for `enableWhen` and `extension` among unmatched items. |
| [Bench inspection](../../formats/oet/inspection.oet) with [ADL](../../formats/adl/inspection.adl) | 4.3.0 | 5 / 6 | 3 | ITEM_TREE has no projected question. |
| [Intake R4B](../../examples/formats/fhir/intake-r4b.json) and [Intake R5](../../examples/formats/fhir/intake-r5.json) | 4.3.0 and 5.0.0 | 3 / 3 each | 2 each | The interpreter code disappears. |
