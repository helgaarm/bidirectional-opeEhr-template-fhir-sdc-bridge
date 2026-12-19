# Generic answer storage in a draft openEHR OPT

**Milestone 3 · definition review only · 2026-12-18.** This experiment proposes a storage structure for selected answers from a FHIR R4 4.0.1 Questionnaire. The bridge provisionally groups them in one EVALUATION. [RM 1.1.0 §8.3.5](https://specifications.openehr.org/releases/RM/Release-1.1.0/ehr.html#_evaluation_class) defines this type for statements that evaluate other information. The form alone cannot establish that role. A reviewer must decide whether these answers are assessments, observations, another kind of information or inappropriate for storage. The draft has no approval for clinical use. [Reviewing existing archetypes](archetype-reuse.md) is a separate process.

Strict conversion withholds the draft. Extended conversion can return an incomplete draft with a source-item manifest and loss report. Read them together. In [the constrained intake example](../../examples/reverse/inputs/intake-constraints.json), only five of twelve items reach the draft. The required coded question about completeness is absent. The two medicine-name questions have the same label. Only the first survives because the second has an unsupported length constraint. Neither label establishes clinical identity.

## Reading a draft

After [R4 import](questionnaire-import.md), [GenericStorage](../../core/src/main/java/org/openehr/bridge/GenericStorage.java) builds a candidate clinical graph according to the [locked engineering policy](../../mappings/openehr/r4-generic-storage.json). A group becomes a CLUSTER and a question becomes an ELEMENT with a single value. The following rules apply after exclusions. They distinguish attribute presence, constraints on all members together and occurrences of each individual member, as defined in [AOM 1.4 §§4.3.2–6](https://specifications.openehr.org/releases/AM/Release-2.3.0/AOM1.4.html).

| Attribute | Existence | Collection cardinality | Child occurrences |
|---|---|---|---|
| COMPOSITION.content | 1..1 | 1..1 | One EVALUATION |
| EVALUATION.data | 1..1 | Single attribute | One ITEM_TREE |
| ITEM_TREE.items | 1..1 if any direct child is required, otherwise 0..1 | `1..*` when present | Per CLUSTER or ELEMENT |
| CLUSTER.items | 1..1 | `1..*` | Per CLUSTER or ELEMENT |
| ELEMENT.value | 1..1 | Single attribute | One typed value |

The root occurs once. Collections are ordered and permit duplicates. A retained item's minimum is one when required and zero otherwise. Its maximum is unbounded when repeating and one otherwise. Repeating questions repeat the entire ELEMENT. A present ELEMENT must have a value. This proposal excludes null-flavoured ELEMENTs and supplies no reason for missing data.

[RM Data Structures §§4.3.5 and 5.2](https://specifications.openehr.org/releases/RM/Release-1.1.0/data_structures.html) allows an empty ITEM_TREE and requires the items attribute on a CLUSTER. This draft requires at least one item in each present collection. In the constrained example a present `as-needed` group must therefore contain `doses`, its only surviving child, even though that question was optional. Review this difference alongside `CLUSTER_MUST_CONTAIN_ITEMS` and the omitted required items. [R4 completion and repetition rules](https://hl7.org/fhir/R4/questionnaire-definitions.html#Questionnaire.item.required) also depend on enablement and parent context. The OPT cannot reproduce form behaviour.

| Eligible question | Proposed value type | Consequence |
|---|---|---|
| Boolean | DV_BOOLEAN | False is a value. An absent answer does not supply a truth value. |
| String or text | DV_TEXT | Single-line and multiline intent collapse. Text length and formatting need review. |
| Integer | DV_COUNT | Countable intent is unverified. Integer64 has a wider domain than R4's signed 32-bit integer. |
| Quantity | DV_QUANTITY | No unit list, precision, magnitude bounds or comparison rule is supplied. No unit coding is inferred. |

Each value has a type-only constraint. Review [R4 datatypes](https://hl7.org/fhir/R4/datatypes.html) and [RM Data Types §§6.2.8–9](https://specifications.openehr.org/releases/RM/Release-1.1.0/data_types.html) before mapping any actual values. For example, the RM assumes case-sensitive UCUM in the absence of `units_system`. A unit display label cannot establish that coding. A reviewer must also resolve subject, respondent, composer, timing, provenance, missingness and repeated-instance identity. This experiment creates no Composition instance.

## Identifiers and evidence

[OptDraftExporter](../../core/src/main/java/org/openehr/bridge/OptDraftExporter.java) validates the canonical package and writes only the supported clinical graph, title, language and source digest. It reads no Questionnaire bytes, follows no URLs and uses no form or preserved payload to build the XML. The generator identifies itself in `original_author`. Lifecycle is `unmanaged`, status is `draft`, and `source_sha256` covers the full original input bytes. The purpose text marks the document for review in the chosen language, currently `en`, `nb` or `nn` ([Support Terminology §3.1.3](https://specifications.openehr.org/releases/TERM/Release-3.0.0/SupportTerminology.html)).

- The template ID is `bridge-draft-<prefix>.v0`. Synthetic archetype IDs use `openEHR-EHR-<RM>.bridge_draft_<prefix>.v0` for COMPOSITION and EVALUATION. The first 16 hexadecimal digits of the source digest distinguish examples. Retain the full hashes for verification. These identifiers have no registry authority. Version zero signals an unmanaged candidate under [Archetype Identification §§4–5](https://specifications.openehr.org/releases/AM/Release-2.3.0/Identification.html).
- Each archetype defines a separate `at0000`. Within EVALUATION the tree is `at0001`, followed by groups and ELEMENTs in preorder. Each local code has one term. The text and description both repeat its label because the form supplies no reviewed clinical definition. The bridge supplies generic wrapper labels. It creates no external term bindings.
- A sole data value has an empty XML `node_id`, following the [v1 comparison fixtures](../comparison/fixtures.md) and the single-child path convention in [ADL 1.4 §§5.3.6 and 8.8.2](https://specifications.openehr.org/releases/AM/Release-2.3.0/ADL1.4.html). The manifest carries the owning ELEMENT code and a path ending in `/value`. These paths identify constraints in this draft. Reordering or editing the source can change the IDs.

The [ADL 2 experiment](../../scripts/reverse-archetype.py) separately generates an EVALUATION candidate from the graph. The OPT is written directly from the graph, so agreement between the two outputs does not demonstrate compilation or recovery of an authoring project.

The JDK XML writer escapes labels and preserves carriage returns as character references. The writer rejects unsupported clinical constraints, inconsistent sibling bounds, incorrect synthetic identities or paths, ambiguous ordering, missing labels and XML-incompatible text. It allows at most 20 object levels and 65,536 UTF-8 bytes. A rejection withholds all XML.

## Checking the result

From the repository root, with verified core dependencies and the external comparison cache already available, run the synthetic example offline.

```sh
work=$(mktemp -d)
source_file=examples/reverse/inputs/medication-intake.json
python3 scripts/core.py reverse "$source_file" extended 2026-12-18 > "$work/draft.json"
python3 scripts/core.py export-opt "$source_file" "$work/draft.json" > "$work/draft.opt"
python3 scripts/validate-reverse-opt.py "$work/draft.json"
```

The export command checks deterministic replay. The [separate fixture validator](../../scripts/validate-reverse-opt.py) uses [ITS-XML 1.0.2 Template.xsd](https://specifications.openehr.org/releases/ITS-XML/Release-1.0.2/components/ALL/Template.xsd) and its [pinned v1 closure](../../comparison/fixtures/sources.lock.json), XMLBeans and the [EHRbase SDK](../comparison/java.md). The tested namespace is `http://schemas.openehr.org/v1`. In fixture mode the validator compares the synthetic source, canonical graph, XML and SDK projection. For another synthetic input, use `--source` with the original JSON and its matching envelope. That mode checks replay, schema validity and the SDK projection root only. These checks leave clinical interpretation, complete RM and archetype consistency, editor compatibility, deployment and behaviour unresolved.

The [openEHR](../research/evidence/openehr-sources.tsv) and [FHIR](../research/evidence/fhir-sources.csv) source registers record the published versions, retrieval on 2026-12-18 and content hashes.
