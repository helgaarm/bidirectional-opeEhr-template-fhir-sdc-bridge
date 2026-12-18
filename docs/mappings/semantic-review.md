# Semantic discovery and review contract 0.1.0

A proposed reference connects **one question** to **one value path** in a particular template. It does not transfer a patient's answers. The [walkthrough](../tutorials/milestone7-semantic.md) uses synthetic codes and the [decision record](../adr/0011-semantic-review.md) explains why approval is a separate operation.

## Evidence sources

| Evidence | Role | Boundary |
|---|---|---|
| [Independent R4 Questionnaire](../../mappings/openehr/reuse-demo-questionnaire.json) | Exact source bytes, business version, link ID, ordered group constraints and question Coding | R4 4.0.1 reader. An item code cannot select an answer vocabulary. |
| [Web Template](../../examples/poc/template.json) library | Exact template bytes, composition ID, anchored archetype, node and path, RM type, occurrences and optional quantity constraints | EHRbase-style WT 2.3, projected EVALUATION and OBSERVATION event values only. WT metadata is insufficient for full OPT validation. |
| [Catalogue](../../examples/semantic/catalog.json) | Local, versioned assertions binding paths to question concepts, aliases and supporting evidence | These assertions require independent review. No CKM lookup or implicit node-to-code translation. |
| [ConceptMap](semantic-terminology.md) | Optional versioned source-to-target question code relationship | Exact coding identity or one unconditional scoped equal/equivalent relationship can support a proposal. |
| [Optional provider](semantic-advice.md) | Alternative ordering of already eligible candidates with uncertainty and local evidence pointers | A suggestion has no writer or approval rights. Only trusted local code may implement the provider. |

## Local catalogue

The [catalogue schema](../../schemas/semantic-catalog.schema.json) requires a schema version, catalogue ID, three-part version, author identifier, effective date and 1–8 templates. Each entry names a unique template ID and SHA-256. Supply every file exactly once. Order on the command line is immaterial. Missing, stale or duplicated files fail the request. No document chooses a file path. Versions are separate from content hashes.

Each template may carry up to 256 bindings. A binding names one exact supported value path, an evidence string and 0–16 explicit synonyms. Its optional concept carries a system URI, version, code and optional display. A missing concept leaves that path without terminology evidence. An unbound element is still indexed. A binding that names a nonexistent or excluded path fails the catalogue. Duplicate path assertions fail even when identical. Absolute source identifiers use the same restricted HTTP, HTTPS or URN forms as the [terminology reader](semantic-terminology.md). Relative identifiers cannot produce eligible references.

## Reading discovery

The [index](semantic-index.md) compares all indexed questions against all available elements. The bridge retains disqualified pairs with their blockers and importer losses. The [discovery schema](../../schemas/semantic-discovery.schema.json) describes the review envelope and core invariants. Detailed selectors use the [reuse rules](archetype-reuse.md). The schema alone cannot establish that an index was computed correctly.

- `shapeCompatible` checks the supported answer and RM type pair, target path scope, and ordered leaf and group occurrences. `indexChecksPassed` additionally requires the source and target identification, a complete item code and supported source context.
- `eligible` requires all index checks and applicable identity or equivalence evidence. `lexicalScore` affects display order only. The score is an integer overlap measure, with no calibrated probability. The candidate ID breaks display ties.
- A question is `unresolved` with no eligible pair, `proposed` with one and `ambiguous` with more. The entire discovery is unresolved if no single template covers every indexed question. Otherwise an ambiguous question makes the overall result ambiguous. Conflicting or conditional ConceptMap assertions are ineligible and retain their diagnostic kinds.
- Coverage counts questions, never candidate pairs. Compare `withCompatibleStructure`, `passingIndexChecks` and `withCodeAndStructureEvidence` separately. `templatesCoveringAllQuestions` is a set intersection before writer and group consistency checks. `clinicalEquivalence` remains `not-assessed`.
- The scope is deliberately narrow. Excluded form items, unsupported RM features, quantity domains, missing values, timing, protocol and other uncertain meaning remain visible in `losses`. Eligibility cannot remove a review obligation.

Question IDs hash the compact source selector. Candidate IDs hash the entire compact candidate before adding its own ID. The discovery ID hashes the compact report before adding its own ID. This includes the engine version, source and model locks, all template identities, catalogue digest, optional map digest, alternatives and losses. SHA-256 is calculated over exact UTF-8 bytes using this release's deterministic field order. It is not a general JSON canonicalization algorithm. Reformatting an input, changing evidence or changing the implementation can invalidate a prior decision. Rebuild with the original sources and the recorded tool version.

## Reviewer responsibilities

1. Open the definitions and catalogue from a controlled source. Confirm intended subject, event and episode, clinical role, polarity, time, entry scope, units, missing values and repeat identity. Check licensing, authority and version of every code assertion. Record outstanding obligations. Do not promote a proposal when clinical meaning is uncertain.
2. Start with `semantic-draft`. Supply a distinct rule-set ID, version, reviewer identifier, decision date and a rationale and traceable evidence reference for each eligible candidate. Complete the [decision contract](../../schemas/semantic-review.schema.json) with `approved` or `rejected` on every row. All decisions are `review-only`. Reject the alternatives explicitly. A rejected question without a selected alternative leaves the whole mapping blocked.
3. Have the reviewing process supply a separately trusted SHA-256 of the exact decision bytes. Supply the source definitions and the decision file to `semantic-review`. The engine recomputes discovery, checks the independent digest, verifies completeness and rejects a date before the catalogue takes effect. Every eligible candidate needs exactly one decision. A stale ID, an extra or repeated decision, or a provider reply in place of decisions causes refusal.
4. A single writer per question must cover the entire form within one template. The final [reuse check](../../core/src/main/java/org/openehr/bridge/ArchetypeReuse.java) also checks unique target writers, consistent sibling and ancestor pairings, and one implicit data container per entry or event. A failed check withholds every rule. Inspect the receipt's blockers and any reuse losses.
5. Only a `verified` engineering review can emit the [ordinary mapping format](../../mappings/openehr/semantic-equipment-test.json). Rule IDs identify selected candidates. The rule evidence carries the decision digest and discovery ID. Preserve the source files, dependencies, decision history including rejections, optional suggestion report, receipt, exported rules and independently trusted digests together in a controlled repository. Use new versions for changed evidence and repeat review. `semantic-verify` reproduces and compares exact mapping bytes. The older `reuse` command can then check those references independently of the provider.

The bridge neither authenticates the reviewer nor enforces global version uniqueness or revocation across checkouts. A malicious caller can compute their own SHA-256. Treat identity, authorization, signatures, expiry, audit and clinical approval as separate governance responsibilities. The [equipment fixture](../../examples/semantic/fixture-review.json) is a simulation with a fictitious reviewer.

## Java and CLI

Use [SemanticBridge](../../core/src/main/java/org/openehr/bridge/SemanticBridge.java) with raw byte arrays. The templates argument is a list of byte arrays. A null map disables ConceptMap evidence. The library returns Jackson objects and performs no network access. Internal index and advice helpers expect freshly built trees. Keep all definition text and outputs private.

```java
var result = SemanticBridge.discover(form, catalog, map, templates);
var receipt = SemanticBridge.review(form, catalog, map, templates, decisions, trustedReviewSha256);
```

All commands use `python3 scripts/core.py` and end with `QUESTIONNAIRE CATALOG CONCEPTMAP|- WT [WT ...]`. The hyphen stands for an absent map. Extra arguments in the table go **before** this common suffix.

| Command | Extra arguments | Output |
|---|---|---|
| `semantic-discover` | None | JSON evidence, alternatives, coverage and losses |
| `semantic-explain` | None | Markdown summary with source pointers and candidate IDs |
| `semantic-draft` | None | Incomplete review with blank metadata and pending decisions |
| `semantic-review` | `DECISIONS PIN` | Verified or blocked receipt |
| `semantic-export` | `DECISIONS PIN` | Exact review-only rule set on success |
| `semantic-verify` | `RULES DECISIONS PIN` | Replay result for the supplied rule bytes |
| `semantic-request` | None | Minimized ranking request |
| `semantic-sample` | None | Synthetic provider response |
| `semantic-simulate` | None | Assessment of the synthetic response |
| `semantic-assess` | `RESPONSE` | Assessment of a separately supplied reply |

Successful inspection exits 0 even for unresolved questions or abstentions. A blocked decision, invalid file, stale reply or failed export exits 3 with a structured refusal. Check exit status before consuming stdout. The Python argument parser can exit 2 on invalid syntax. Size, input and provider boundaries are in the [security notes](../security/security.md).
