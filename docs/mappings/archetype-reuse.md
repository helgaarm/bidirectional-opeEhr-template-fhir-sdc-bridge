# Reviewing references to existing archetypes

Milestone 7 adds [discovery and a separate decision workflow](semantic-review.md) that produces rules for this checker. The original two unapproved proposals below still block. The checker now also refuses URI authorities carrying user information and incompatible single-valued data paths under one entry or event. For example, siblings under one EVALUATION cannot select different ITEM_TREE nodes for `data`. See [RM 1.1.0 EHR](https://specifications.openehr.org/releases/RM/Release-1.1.0/ehr.html) and the [regression tests](../../core/src/test/java/org/openehr/bridge/SemanticBridgeTests.java).

Milestone 3 supports a narrow question for a modeller. Given an independently authored R4 Questionnaire and a separately supplied Web Template (WT), where does each proposed answer belong in that exact template? The [Java adapter](../../core/src/main/java/org/openehr/bridge/ArchetypeReuse.java) checks explicit, directional rules. It returns references to existing nodes. It never infers a concept from a caption, retrieves a URL, executes expressions, generates an archetype or writes answers.

**Both bundled proposals are blocked.** They contain no approved mappings. A syntactically valid candidate lets a reviewer locate the two definitions and inspect the unresolved constraints. Only a complete set of separately pinned, reviewed rules can yield `status=review`. Clinical meaning remains unassessed in every result.

## Replay the two proposals

Use Java 21, Python 3 and the verified [core dependencies](../../core/dependencies.sha256). From the repository root, run `python3 scripts/core.py --fetch build` once if the default cache is empty. Each command below intentionally writes a JSON plan and exits **3**. Malformed input or invalid options exit 2. The digests below identify the checked-in proposals for reproduction only.

### Equipment inspection

```sh
python3 scripts/core.py reuse \
  mappings/openehr/reuse-demo-questionnaire.json \
  examples/poc/template.json \
  mappings/openehr/reuse-demo.json \
  0eb380b71595b397fe27d797b512778302c438e2721bd29f9fab356ce2cc1601
```

The [independent form](../../mappings/openehr/reuse-demo-questionnaire.json) uses one inspection group. The [proposal](../../mappings/openehr/reuse-demo.json) names two leaves in the [synthetic equipment WT](../../examples/poc/template.json). Expect two `candidates`, two `REVIEW_REQUIRED` losses and an empty `matches` array.

| Source linkId | Proposed node in openEHR-EHR-EVALUATION.bridge_review.v1 | Type pair | WT count |
| --- | --- | --- | --- |
| inspected | at0002 | boolean → DV_BOOLEAN | 1..1 |
| remarks | at0003 | text → DV_TEXT | 0..1 |

### Temperature log

Use a local copy of the [EHRbase SDK test WT](https://github.com/ehrbase/openEHR_SDK/blob/53675f9390e9de8e2e3ea06bddf72dac54c28c91/test-data/src/main/resources/webtemplate/multi_occurrence.json) from the [comparison cache](../comparison/fixtures.md). The commit is `53675f9390e9de8e2e3ea06bddf72dac54c28c91` dated 2026-12-17. Its clinical attribution remains [unresolved](../research/licensing-analysis.md). Keep this model outside the repository.

```sh
wt="${COMPARISON_CACHE:?Set the comparison cache directory}/inputs/multi_occurrence.json"
printf '%s  %s\n' d14c4b011bdee846c5a5da173a7746e580c701a01b626af4a01866d12c690cef "$wt" | sha256sum --check
python3 scripts/core.py reuse \
  mappings/openehr/reuse-temperature-questionnaire.json "$wt" \
  mappings/openehr/reuse-temperature.json \
  b4671f642149cfe3fccf85ffbb31223a7a7b3585d44fd52024c0c29928f63bb5
```

The [synthetic log](../../mappings/openehr/reuse-temperature-questionnaire.json) has two independent repeat levels, `series` and `measurement`. The [proposal](../../mappings/openehr/reuse-temperature.json) follows the repeating OBSERVATION and its repeating EVENT in `ehrbase_multi_occurrence.de.v1`. Expect one candidate for `reading` and zero matches. Its path is

```text
/content[openEHR-EHR-OBSERVATION.body_temperature.v2]/data[at0002]/events[at0003]/data[at0001]/items[at0004]/value
```

The `quantity` question cannot enforce that WT's per-unit range and precision. The plan reports `QUANTITY_DOMAIN_UNVERIFIED`, `WT_CONTEXT_REQUIRED` and `WT_TERMINOLOGY_UNMAPPED`, among other losses. Resolving event identity, time, patient, protocol and missing values requires separate evidence.

Both forms use local `example.org` namespaces to refer to existing test node IDs. Their `v1` and `v2` values scope these synthetic examples only. No official coding system, mapping of SDK terminology aliases, UCUM compatibility or terminology approval is asserted. The [independent HL7 run](../research/reverse-fhir-validation.md) recorded zero errors and two warnings per form. It did not test the references or clinical intent.

## Rule checks and trust

The local API is `ArchetypeReuse.plan(byte[] sourceQuestionnaire, byte[] targetWebTemplate, byte[] mapping, String trustedSha256)`. Each input is bounded to 256 KiB. The three inputs are definition files only. Use synthetic data and keep identifiers free of personal information.

1. Obtain the trusted lowercase SHA-256 of the exact mapping bytes from an independent configuration or review process. Computing the trusted pin from an incoming document defeats that protection. An absent or mismatched pin gives `UNTRUSTED_MAPPING`. The adapter has no default trust list, signature verifier, reviewer authentication or revocation service.
2. Supply a closed mapping with `schemaVersion=0.1.0`, an ID, a three-part numeric version, `intent=review-existing-template`, `source`, `target` and 1–256 rules. Give changed rules a new version and review the new bytes. The mapping has separate SHA-256 locks for the original form, its canonical model, the original WT and its canonical model. Each model digest covers `Conversions.compact(imported.model())` from the pinned implementation. The source includes the Questionnaire URL, business version and FHIR release 4.0.1. The target includes WT version 2.3, template ID and root COMPOSITION archetype ID.
3. Identify each question by its source digest, exact `linkId`, answer type, required and repeats flags, ordered ancestor group scopes and exactly one item coding with an absolute system URI, explicit version and code. The item code identifies the question. It supplies no answer vocabulary. Competing, incomplete and unversioned codings fail. All source items must participate. The adapter rejects importer exclusions, coded groups and extra root fields outside resource type, ID, URL, version, language, name, title, status, experimental and item.
4. Name the target archetype, local node ID, exact inert path, RM class, occurrence bounds and ordered ancestor groups. The independently imported WT must expose a supported scalar at that path. Only direct EVALUATION data and OBSERVATION event data are recognized. Their versioned archetype identifiers use simple lowercase concepts and their local identifiers use `at` followed by four digits. [M2 projection exclusions](web-template-r4.md) apply to the whole branch. Duplicate rule IDs, duplicate source or target writers, mismatched contexts and inconsistent group pairings invalidate the whole plan. File order gives no priority.
5. Supply each rule's `approval`. The checked-in examples have only `status=proposed`. A review record must have exactly `status=approved`, `scope=review-only`, a reviewer identifier, `reviewedAt` as a calendar date in YYYY-MM-DD, a nonempty rationale and an evidence string. The application checks the shape of this assertion. A pin establishes byte identity. Neither mechanism can grant clinical authorization.

The selector omits prefixes and coding displays. A source item or group prefix, or an item coding display differing from the exact item text, now blocks the whole plan with `UNSUPPORTED_SOURCE_CONTEXT`. The [discovery checks](semantic-index.md) use the same rule. Even an independently supplied rule with refreshed source digests cannot settle this missing context.

The supported scalar pairs are Boolean to DV_BOOLEAN, string or text to DV_TEXT, integer to DV_COUNT and quantity to DV_QUANTITY. As a conservative shape check, a required item or group must pair with minimum 1 and an optional one with minimum 0. A repeat requires an unbounded maximum, represented by JSON null in the canonical WT. A single occurrence requires maximum 1. The check rejects finite repeated maxima. A matching shape cannot establish value existence, null policy, numeric domain, occurrence identity or ordering. See the [temperature OPT counterexample](web-template-r4.md#why-a-question-can-be-optional-even-when-the-wt-says-11).

## Read the plan

| Field | Interpretation |
| --- | --- |
| `manifest` | Digests, scoped identities where checked, and one row per source item with a JSON pointer and disposition |
| `candidates` | Structurally checked references awaiting review. A conflict or failed check clears the entire list. |
| `matches` | Conditional review references only when every check and review gate passes. Each row names the rule, source and target pointers, form and clinical IDs, source coding and target path. |
| `unresolved` | Items without reviewed references and unbound target nodes, including their WT occurrence counts |
| `losses` | Importer findings, rule failures and continuing review obligations. The document and pointer identify the original input. |
| `coverage.semantic`, `clinicalApproval`, `validation` | Meaning and approval remain unassessed. The planner runs no independent validator. |

The [Java checks](../../core/src/test/java/org/openehr/bridge/ArchetypeReuseTests.java) build a mock review in memory only for the synthetic equipment case. They also change codes, paths, parent groups, types, bounds and context after refreshing file and model digests. These changes must still fail. To include the optional SDK case after `python3 scripts/core.py test`, run

```sh
java -Xmx256m -cp ".cache/core/classes:$(python3 scripts/core.py classpath)" \
  org.openehr.bridge.ArchetypeReuseTests "$wt"
```

The plan contains no reconstructed source, QuestionnaireResponse, new OPT or clinical data instance. Compare a fresh run against the same three original inputs and the same trusted mapping digest before relying on a stored plan. Full OPT constraints, archetype revision and provenance, terminology, clinical interpretation and implementation-specific storage remain separate review tasks.

## Evidence reviewed on 2026-12-18

- [R4 4.0.1 Questionnaire definitions](https://hl7.org/fhir/R4/questionnaire-definitions.html) and [Coding](https://hl7.org/fhir/R4/datatypes.html#Coding) describe link IDs, repetition, question codes and coding identity. The [FHIR retrieval register](../research/evidence/fhir-sources.csv) records dates and digests.
- [openEHR RM 1.1.0 data structures](https://specifications.openehr.org/releases/RM/Release-1.1.0/data_structures.html) and [AM 2.3.0 identification](https://specifications.openehr.org/releases/AM/Release-2.3.0/Identification.html) provide context for scoped node identifiers and the distinction between elements and values. See the [openEHR register](../research/evidence/openehr-sources.tsv) and the [SDK field evidence](web-template-r4.md#evidence-reviewed-on-2026-12-18). The two input formats alone cannot identify all these dependencies.
