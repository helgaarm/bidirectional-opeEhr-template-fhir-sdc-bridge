# Inspecting independent definitions for reuse

[SemanticIndex](../../core/src/main/java/org/openehr/bridge/SemanticIndex.java) compares one synthetic FHIR R4 4.0.1 Questionnaire with one separately supplied EHRbase-style Web Template (WT) 2.3. [SemanticBridge](../../core/src/main/java/org/openehr/bridge/SemanticBridge.java) repeats this step for the local catalogue. The index helps a modeller find possible targets and inspect structural refusals. It makes no statement about clinical equivalence.

## Reading the index

`SemanticIndex.build(questionnaireBytes, webTemplateBytes)` snapshots both definitions and uses the existing [R4 importer](questionnaire-import.md) and [WT importer](web-template-r4.md). Each input is limited to 256 KiB. Each tree has at most 256 items or nodes and 16 levels. The WT supports up to 32 declared languages. Invalid input and a compact index above 1 MiB cause rejection. The index never follows a URL, runs a path or expression, reads an instance, or writes a clinical record.

| Field | Evidence |
| --- | --- |
| `source`, `target` | [Milestone 3](archetype-reuse.md) definition identities and SHA-256 digests of original bytes and compact canonical models. Missing scope information stays absent and blocks reuse. |
| `questions[]` | Independent source questions in input order. Each `source` selector carries the Questionnaire digest, link ID, answer type, required and repeats flags, ordered parent scopes and a code when usable. |
| `elements[]` | Canonical WT value bindings in tree order that pass the path tests below. The `target` selector carries the entry archetype ID, local node ID, inert path, RM class, occurrence bounds and ordered parent scopes. Quantity units, ranges and precision remain available separately in `quantity`. |
| `pointer`, `label`, `labels`, `blockers` | Each row carries a JSON Pointer into its definition, a primary caption, available tagged captions and any document-level refusals. WT values can also carry `localizedDescriptions`. A missing source caption leaves the search text empty. |
| `losses[]` | Original importer findings with their source pointers, unavailable scope or coding, unsupported paths and open review obligations. The document field identifies the owning input. |

Use fresh rows from the same build with `SemanticIndex.blockers(question, element)`. An empty array means that the pair passed these local checks.

1. The source needs an absolute canonical URL and business version. The target needs a versioned COMPOSITION archetype. Importer exclusions anywhere in the form, additional root fields outside the [M3 subset](archetype-reuse.md#rule-checks-and-trust) and coded groups block the form. An excluded sibling cannot disappear to make a proposal appear complete.
2. A usable question code is exactly one item Coding with absolute system URI, version and code. Missing, competing or incomplete codings leave `source.code` absent and produce `AMBIGUOUS_OR_INCOMPLETE_CODE`. The question remains visible. The code describes the question and supplies no answer vocabulary.
3. Only projected scalar values in direct EVALUATION data or OBSERVATION event data enter the target list. Each path must agree with its actual entry and any EVENT ancestor. This subset uses simple versioned archetype IDs and local IDs of the form `at` plus four digits. Other projected paths produce scope losses. The [WT projection rules](web-template-r4.md#import-boundary) already exclude technical context, prohibited values, unsupported input constraints, dependencies and hidden branches.
4. Supported pairs are Boolean with DV_BOOLEAN, string or text with DV_TEXT, integer with DV_COUNT and quantity with DV_QUANTITY. Compare the leaf and each ordered group separately. Required maps to minimum 1 and optional to 0. A single occurrence requires maximum 1. Repetition requires unbounded maximum, represented by canonical JSON `null`. A finite repeated maximum fails.
5. Results can include several refusals, such as both `DATATYPE_MISMATCH` and an absent code. Consistent sibling pairings, unique writers, coverage, terminology evidence and review remain separate checks. The [review process](../adr/0011-semantic-review.md) replays discovery and checks the complete selection with `ArchetypeReuse.plan`.

A WT count cannot settle whether an ELEMENT value must exist, how a missing observation should be represented, or which event a repeated answer concerns. R4 integer covers a narrower domain than DV_COUNT. A quantity still needs explicit unit, precision and range review. See the [paired temperature example](web-template-r4.md#why-a-question-can-be-optional-even-when-the-wt-says-11).

For the whole source, any item prefix or any `item.code[].display` that differs from the exact item text triggers `UNSUPPORTED_SOURCE_CONTEXT`. Look for `UNACCOUNTED_ITEM_PREFIX` and `UNACCOUNTED_CODING_DISPLAY` with their Questionnaire pointers. Candidates retain their scores and terminology evidence but cannot enter review decisions or optional ranking. This deliberately withholds ordinary numbering and legitimate alternative wording too. See the [qualifier example](../clinical/model-conversion-review.md).

## How lexical ranking works

`SemanticIndex.lexicalScore(question, element, synonyms)` compares each available question caption with each target caption, localized description and explicitly supplied target alias. Aliases are optional, with at most 16 nonblank strings of up to 256 Unicode code points each. They apply only to that call. The scorer uses Java 21 Unicode NFC normalization and simple lowercase per code point. Each token starts with a Unicode letter or number and can continue with letters, numbers or combining marks. Repeated tokens count once per phrase.

For token sets A and B, the score is the integer floor of `2 × weight × |A ∩ B| / (|A| + |B|)`. Empty token sets score zero. Captions and aliases have weight 100 and descriptions have weight 75. The largest pairwise score wins. Two shared words in “Has the equipment been checked?” and “Equipment checked” yield 57. An explicit identical alias raises that score to 100 while every structural and terminology check remains unchanged.

Labels can collide across languages, subjects, times and units. Word order and negation scope are lost. No stemming, translation, inferred synonyms or clinical interpretation occurs. Even a score of 100 cannot select a reference. An imported translation can help search while its extension still blocks an M3 proposal.

## Verification and sources

The [Java checks](../../core/src/test/java/org/openehr/bridge/SemanticIndexTests.java) exercise exact M3 headers and selectors, missing and duplicate coding, identical labels on different nodes, Unicode and alias handling, unsupported ancestors, ordered repeat scopes, malformed input and retained losses. After `python3 scripts/core.py test`, optionally include the external [SDK fixture](../comparison/fixtures.md) from the comparison cache.

```sh
java -Xmx256m -cp ".cache/core/classes:$(python3 scripts/core.py classpath)" \
  org.openehr.bridge.SemanticIndexTests "$COMPARISON_CACHE/inputs/multi_occurrence.json"
```

Published sources retrieved and reviewed on 2026-12-18 are recorded in the [FHIR](../research/evidence/fhir-sources.csv) and [openEHR](../research/evidence/openehr-sources.tsv) evidence registers.

- [R4 4.0.1 Questionnaire item definitions](https://hl7.org/fhir/R4/questionnaire-definitions.html#Questionnaire.item.linkId) distinguish link identity, question codes, requiredness and repeats. [Coding](https://hl7.org/fhir/R4/datatypes.html#Coding) permits omission of a version. This review policy requires one.
- [AM 2.3.0 identification](https://specifications.openehr.org/releases/AM/Release-2.3.0/Identification.html) explains archetype and interior node identifiers. [RM 1.1.0 data structures](https://specifications.openehr.org/releases/RM/Release-1.1.0/data_structures.html) distinguishes ELEMENT value and null information.
- [ITS-REST 1.1.0 simplified formats §2.2](https://specifications.openehr.org/releases/ITS-REST/Release-1.1.0/simplified_formats.html) excludes WT metadata as a resource. The [producer evidence](web-template-r4.md#evidence-reviewed-on-2026-12-18) pins SDK commit `53675f9`. The path tests, scoring formula and conservative shape checks are bridge choices. Passing them establishes neither specification conformance nor clinical validation.
