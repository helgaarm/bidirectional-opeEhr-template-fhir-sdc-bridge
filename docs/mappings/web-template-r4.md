# Web Template 2.3 to FHIR R4 Questionnaire

**Milestone 2 · definition preview · 2026-12-18.** This mapping accepts a restricted EHRbase-style Web Template (WT) and targets a base FHIR R4 4.0.1 Questionnaire. A modeller can review the proposed question tree, the clinical constraints retained in the [canonical model](../specifications/canonical-model-v1.md) and the reported differences. A recipient given only the Questionnaire cannot enforce all the source constraints.

**Strict mode blocks every WT-only case.** The input lacks enough evidence about the underlying Reference Model (RM) and complete operational template (OPT). Extended mode can emit a draft, experimental Questionnaire when a supported form remains. Unsupported content must be reported even in that mode. No SDC profile, custom extensions, executable conditions, generated answers, clinical terminology approval or reverse conversion are claimed.

For a worked example, inspect the [synthetic equipment checks](../../examples/conversion/measurements.json) alongside the [versioned mapping policy](../../mappings/openehr/web-template-r4.json). The draft contains two groups, a Boolean, a text question, a count and a quantity. The mandatory coded surface question has no supported mapping. This omission alone prevents clinical use even if the draft passes a FHIR validator.

## Why a question can be optional even when the WT says 1..1

The [paired temperature fixture](../comparison/fixtures.md) is a useful counterexample. The WT shows a single `DV_QUANTITY` leaf with `nodeId=at0004` and `min=1, max=1`. Its OPT distinguishes the following four facts.

| OPT fact | Observed bound | Meaning |
|---|---|---|
| ITEM_TREE.items existence | 0..1 | The containing attribute can be absent. |
| ITEM_TREE.items cardinality | 1..* | A present collection has a lower bound across its members. |
| ELEMENT at0004 occurrences | 1..1 | The constrained element has its own count within that collection. |
| ELEMENT.value existence | 0..1 | The attribute carrying the actual value may be absent. |

The OPT also constrains the DV_QUANTITY child itself to 1..1. This still cannot prove that a respondent must supply an answer. The RM permits explicit null information on an ELEMENT. Missing answers give no basis for selecting a null reason. See the [independently checked probes](../../comparison/fixtures/manifest.json), [AOM 1.4 §4.3](https://specifications.openehr.org/releases/AM/Release-2.3.0/AOM1.4.html) and [RM Data Structures, ELEMENT](https://specifications.openehr.org/releases/RM/Release-1.1.0/data_structures.html).

Use the WT count only as a projection of that WT node. Keep the original count and source pointer. Do not populate unstated attribute existence, collection cardinality, ordering, uniqueness or sibling alternatives from it. In R4, [required](https://hl7.org/fhir/R4/questionnaire-definitions.html#Questionnaire.item.required) affects completion of an enabled item. A required group does not make each child required. [Repeats](https://hl7.org/fhir/R4/questionnaire-definitions.html#Questionnaire.item.repeats) means multiple answers to one question or multiple occurrences of a group. Neither flag preserves an exact 2..4 interval or identifies the repeated event.

## Import boundary

The check is deliberately narrower than the set of files a producer may accept. Even an SDK-recognised field can carry behaviour the bridge cannot translate. The [REST 1.1.0 Simplified Formats specification, §§2.2 and 4.1](https://specifications.openehr.org/releases/ITS-REST/Release-1.1.0/simplified_formats.html) excludes the WT metadata resource from its scope. The stable FLAT and STRUCTURED data formats do not supply a universal WT schema.

| Level | Recognised fields or shapes | Decision |
|---|---|---|
| Source | A bounded local UTF-8 JSON object with `templateId`, `version`, `defaultLanguage`, `languages` and `tree`. Version is the string `"2.3"`. | Reject malformed inputs, duplicate keys, trailing tokens, invalid encoding or unsupported versions. An unknown top-level property can affect the entire form. Withhold the form. |
| Node | `id`, `rmType`, `nodeId`, `min`, `max`, `aqlPath`, `name`, `localizedName`, `localizedNames`, `localizedDescriptions`, `children`, `inputs`, `inContext`, `termBindings` and `dependsOn`. | Field recognition does not imply support for every value. Exclude a node carrying an unknown property and its descendants from the draft. Preserve the source evidence and report the gap. Never lift its children to the next visible parent. |
| Identity and location | Source document digest, scoped node identity, ancestry and source location. Display names may repeat. | Distinguish a WT field `id`, clinical `nodeId`, archetype identifier, path, canonical node ID and R4 `linkId`. Keep paths inert. A generated identifier conveys no terminology meaning. |
| Bounds | Non-negative integer minimum and finite maximum at least the minimum, or `-1` for unbounded maximum. | Keep unbounded maximum as explicit canonical `null`. A prohibited node (maximum zero) supplies no form item. Never broaden an invalid count to an arbitrary default. |
| Technical context | `inContext=true` can designate metadata such as event time, subject, composer or category. | Exclude from respondent questions. Account for absent context independently. Even a mandatory category can be system-supplied. A missing time cannot be replaced with the current time. |
| Dependencies | `dependsOn` is a producer-specific reference, with no established R4 operator, comparison value or occurrence scope. | Suppress affected items from the review form. Do not emit `enableWhen`, compute defaults, evaluate expressions or fetch external definitions. |
| Terminology | `termBindings` can associate names and code strings with the node. | Keep evidence without translating a source key into a FHIR coding system URI or inferring a value set. A code identifying the measurement does not specify its units or permissible answers. |

Additional constructs seen in the SDK model include `annotations`, `cardinalities`, `archetypeSlot` and `proportionTypes`. They fall outside this allowlist. An opaque fragment can document what was skipped. It cannot make the resulting form behave as the source did.

### Which checks stop the whole conversion?

- The [importer](../../core/src/main/java/org/openehr/bridge/WebTemplateImporter.java) limits input to 256 KiB, 256 WT nodes, 16 tree levels and 32 languages. Its sole COMPOSITION must be the root with count 1..1 and empty `aqlPath`. A missing root title, invalid count, conflicting default-language labels, duplicate scoped WT path or duplicate AQL path invalidates the input. These are bridge restrictions. Passing them does not establish valid AQL or a legal RM graph.
- Each node requires `id`, `rmType`, `min`, `max` and `aqlPath`. Non-root paths extend the parent path with one or more simple attribute segments, each optionally qualified by one identifier in brackets. For projected non-root nodes the last predicate matches `nodeId` and a scalar ends in `/value`. Projected nodes need a nonempty `nodeId` and label. IDs starting with `openEHR-EHR-` must identify the matching RM class before projection. Technical nodes may omit the ID or use an empty one. Unsupported ancestors hide their whole subtree.
- Unknown envelope or node properties cause `WT_UNSUPPORTED_FIELD`. The importer marks the preserved construct as required. Unknown envelope fields affect the entire tree and prevent a draft. A property scoped to one clinical node excludes its branch. The [exporter](../../core/src/main/java/org/openehr/bridge/FhirR4Exporter.java) can keep unaffected siblings. Known but unsupported RM classes, input shapes, dependencies and technical context can also be omitted locally with losses. A draft needs at least one surviving question within a supported hierarchy.
- `languages` must include the exact `defaultLanguage` tag. Case-insensitive duplicate tags are refused. Translation keys must name declared languages. The selected label uses `localizedNames[defaultLanguage]`, `localizedName` or `name`. All supplied versions of that label must agree. The bridge checks a restricted tag syntax, without proving that a language code or translation is clinically appropriate.

## Item mapping and losses

The table concerns **question definitions**. The answer type describes R4 semantics for review. It does not imply a QuestionnaireResponse converter.

| Source shape eligible for review | R4 item | Limit to report |
|---|---|---|
| COMPOSITION, OBSERVATION, EVALUATION, SECTION, CLUSTER or EVENT with retained children | `group`, preserving the proposed parent and sibling order | A section heading cannot enforce clinical entry type, history, event timing, state or protocol. Omit empty groups. The source group minimum can suggest group presence, with the storage-to-form assumption recorded. |
| DV_BOOLEAN with one unrestricted `BOOLEAN` input | `boolean`, corresponding to `valueBoolean` | A true-only list, default or other restriction cannot be projected as unrestricted yes/no. False, unknown, disabled and absent are different states. |
| DV_TEXT with one unrestricted `TEXT` input | `text`, corresponding to `valueString` | A plain response permits multiline text. No inference of a short widget, rich formatting, encoding, mappings or hyperlinks. |
| DV_COUNT with one unrestricted `INTEGER` input | `integer`, corresponding to `valueInteger` | RM magnitude uses Integer64. R4 integer is signed 32-bit. Explicitly record possible loss outside −2,147,483,648 through 2,147,483,647. A source validation range needs an additional rule and does not qualify as unrestricted. |
| DV_QUANTITY with decimal `magnitude` and a coded `unit` list | `quantity`, corresponding to `valueQuantity` | Keep the unit-specific range, inclusive or exclusive endpoints and precision in the canonical model. The draft enforces none of those. Do not replace them with a single range, infer a coding system from a unit label or introduce conversion factors. |
| Other RM types, open coded choices, restricted inputs or unsupported suffixes | No automatic question | Record the affected scope. A generic string question could incorrectly expand the permitted domain or discard the original code. |

Question requiredness stays false even with a positive source minimum. Report the uncertainty when mandatory storage would otherwise imply a required answer. For groups use positive minimum only as a draft indication. A maximum greater than one or unbounded can indicate repetition. Lower bounds above one and finite upper limits above one require independent enforcement. Preserve the parent group with each repeating event. Repeating the event's children as independent questions would lose their association.

### Input shapes

A group has no `inputs`. A scalar has no `children`. A plain Boolean, text or count accepts exactly one input carrying only `type`. Any list, default or validation on that input prevents unrestricted projection. Even an otherwise compatible optional question must not be used to bypass such a restriction.

The quantity shape has two inputs in order.

1. `{"suffix":"magnitude","type":"DECIMAL"}`
2. An input with `suffix="unit"`, `type="CODED_TEXT"` and a nonempty `list` of at most 256 entries. `listOpen` must be absent or false. Each entry has a unique `value`, the same literal `label` and its own `validation` object with `range` and `precision`.

Both intervals use `min`, `minOp`, `max` and `maxOp`. Magnitude accepts `>` or `>=` and `<` or `<=`. Equal endpoints require two inclusive operators. Precision is a separate non-negative integer interval with inclusive bounds. Zero is a constraint. The canonical decimal strings retain scale for values such as `-0.0100`. Duplicate symbols and contradictory endpoints invalidate the input. Unsupported nested fields or operators prevent projection of the quantity.

### Reading the result

The [conversion result](../../schemas/conversion-result.schema.json) contains a canonical graph, a per-source-node manifest and a report. Manifest rows point to projected form IDs and link IDs or record `metadata-only`. An emitted item can still incur losses such as `WT_OCCURRENCE_NOT_VALUE_EXISTENCE`, `COUNT_DOMAIN_NARROWER`, `FINITE_OCCURRENCES_NOT_EXPORTED` and `QUANTITY_CONSTRAINTS_NOT_EXPORTED`. A structural count answers how many nodes reached the draft. Semantic coverage remains unassessed. Independent HL7 validation is a separate check on the generated resource.

The [coordinator](../../core/src/main/java/org/openehr/bridge/Conversions.java) verifies the mapping policy digest and records source and canonical hashes. The original source digest covers raw input bytes. The canonical and target digests use the engine's compact JSON serialization. For a blocked result the Questionnaire and its digest are absent and projected coverage is zero. For a review result consult the losses before interpreting the Questionnaire. A matching replay confirms deterministic reproduction within the locked implementation. See the [CLI tutorial](../tutorials/milestone2-conversion.md) and [Java, Node and .NET examples](../../examples/integration/README.md).

## Replayed cases and provenance

The Java 21 CLI ran each input in strict and extended mode on 2026-12-18. These counts describe the returned manifest, independently of any later HL7 validation.

| Input | Strict outcome | Extended draft | Metadata-only nodes in extended mode |
|---|---|---|---|
| [Paired public temperature WT](../comparison/fixtures.md) | Blocked | 4 of 19 nodes | 15 |
| [Synthetic equipment checks](../../examples/conversion/measurements.json) | Blocked | 6 of 7 nodes | 1 |
| [Earlier synthetic example](../../examples/poc/template.json) | Blocked | 4 of 4 nodes | 0 |

Even the four-of-four projection requires review. Its group assumptions, storage semantics and question requiredness remain unresolved.

The [SDK WT](https://github.com/ehrbase/openEHR_SDK/blob/53675f9390e9de8e2e3ea06bddf72dac54c28c91/test-data/src/main/resources/webtemplate/multi_occurrence.json) contains 19 nodes. Ten carry `inContext=true`. An unlabelled EVENT_CONTEXT wraps two of those fields and accounts for the eleventh context obligation. Four clinical leaves carry `dependsOn`, including a DV_TEXT, a range-constrained DV_COUNT and two open coded choices. One coded choice also has a default. The extended review tree contains COMPOSITION → OBSERVATION → EVENT → DV_QUANTITY. The repeating parents remain separate. The temperature unit constraints are Cel [0, 100) and [degF] [30, 200), both precision 1. These are test constraints, never clinical recommendations.

The fixture's `language` identifier occurs at two different levels. Its `templateId` contains `.de.` but its declared default language is `en`. Use the declared language and matching localised label, then the default-language label fields when consistent. Do not derive a locale from an identifier. Retain source translations and descriptions as evidence where available. Only one language is selected for the draft. Never invent a translation or a clinical concept from a caption.

Retain the original byte digest and versioned source identity. The WT format version does not specify an RM release, OPT schema, archetype revision, terminology version or publication status. Consult the [source lock](../../comparison/fixtures/sources.lock.json) for hashes and external URLs. Neither opaque JSON re-serialization nor a matching caption proves byte-level source recovery. Keep complete public models outside the repository under the [model licensing guidance](../research/licensing-analysis.md).

## Evidence reviewed on 2026-12-18

- EHRbase SDK source snapshot `53675f9`, 2026-12-17. [WebTemplate](https://github.com/ehrbase/openEHR_SDK/blob/53675f9390e9de8e2e3ea06bddf72dac54c28c91/web-template/src/main/java/org/ehrbase/openehr/sdk/webtemplate/model/WebTemplate.java#L33-L40), [WebTemplateNode](https://github.com/ehrbase/openEHR_SDK/blob/53675f9390e9de8e2e3ea06bddf72dac54c28c91/web-template/src/main/java/org/ehrbase/openehr/sdk/webtemplate/model/WebTemplateNode.java#L44-L72) and [WebTemplateInput](https://github.com/ehrbase/openEHR_SDK/blob/53675f9390e9de8e2e3ea06bddf72dac54c28c91/web-template/src/main/java/org/ehrbase/openehr/sdk/webtemplate/model/WebTemplateInput.java#L28-L39) describe producer fields. [OPTParser](https://github.com/ehrbase/openEHR_SDK/blob/53675f9390e9de8e2e3ea06bddf72dac54c28c91/web-template/src/main/java/org/ehrbase/openehr/sdk/webtemplate/parser/OPTParser.java) lines 218–240, 778–856 and 1301–1324 show the version literal, context handling, transfer of node properties and occurrence extraction.
- [InputHandler](https://github.com/ehrbase/openEHR_SDK/blob/53675f9390e9de8e2e3ea06bddf72dac54c28c91/web-template/src/main/java/org/ehrbase/openehr/sdk/webtemplate/parser/InputHandler.java#L244-L300) maps several RM classes to similar primitive inputs. The SDK's [true-only Boolean fixture](https://github.com/ehrbase/openEHR_SDK/blob/53675f9390e9de8e2e3ea06bddf72dac54c28c91/validation/src/test/resources/webtemplate_nodes/dv_boolean_true_allowed.json) illustrates why checking just the input type is insufficient.
- [RM 1.1.0 Data Types §§4–6](https://specifications.openehr.org/releases/RM/Release-1.1.0/data_types.html), [R4 Questionnaire definitions](https://hl7.org/fhir/R4/questionnaire-definitions.html), [R4 item types](https://hl7.org/fhir/R4/codesystem-item-type.html) and [R4 datatypes](https://hl7.org/fhir/R4/datatypes.html). The [locked](../../scripts/hl7-validator.lock.json) local `hl7.fhir.r4.core#4.0.1` package supplied the Questionnaire, integer and Quantity StructureDefinitions and item-type CodeSystem. See the [openEHR](../research/evidence/openehr-sources.tsv) and [FHIR](../research/evidence/fhir-sources.csv) evidence registers for release dates and retrieval records.
