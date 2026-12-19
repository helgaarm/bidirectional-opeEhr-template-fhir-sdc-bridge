# Importing a FHIR R4 Questionnaire

**Milestone 3 · FHIR 4.0.1 JSON · canonical model 0.1.0**

Milestone 4 also reads supported primitive translation extensions on `_title` and `_text` into canonical labels. Primitive metadata still excludes the affected scope from generic storage. The [multilingual test](../../formats/test_projection.py) checks all three labels and verifies that all three form items remain excluded. See the [R4B/R5 release rules](fhir-versions.md).

The [Java importer](../../core/src/main/java/org/openehr/bridge/FhirR4Importer.java) reads a standalone form definition. The result contains a [canonical form](../specifications/canonical-model-v1.md), source evidence, diagnostics and a set of form IDs excluded from storage proposals. Clinical nodes and bindings start empty. A separate [storage policy](../../mappings/openehr/r4-generic-storage.json) governs which eligible items can become draft openEHR structures.

To inspect a synthetic form locally, run the following from the project root with the locked dependencies installed. The JSON result includes the original field contents. Keep that output out of diagnostic logs.

```sh
python3 scripts/core.py inspect-r4 examples/reverse/inputs/intake-constraints.json
```

The embedded Java API exposes the same three parts.

```java
byte[] source = JsonIO.read(Path.of("examples/reverse/inputs/medication-intake.json"));
var imported = FhirR4Importer.importQuestionnaire(source);
var form = imported.model().requiredAt("/form/items");
var exclusions = imported.excluded();
var issues = imported.issues();
```

Select this adapter only when the source release is known to be R4 4.0.1. A Questionnaire can have the same wire shape in different FHIR releases. Its business `version` and `meta.versionId` cannot identify the release. The importer refuses a conflicting version on the base Questionnaire profile, a top-level `fhirVersion` property and recognised R5-only constructs such as `answerConstraint`, `disabledDisplay` and item type `coding`. It cannot identify every cross-version input from the bytes alone.

## Reading the canonical form

| Source | Canonical representation | Review boundary |
|---|---|---|
| Original UTF-8 document | `sources[0]` has ID `q`, release `4.0.1` and SHA-256 over the exact input bytes. The package ID is `q-` followed by that digest. | Resource `id` becomes `artifactId`, `url` becomes `canonical` and a business version fitting the canonical grammar becomes `artifactVersion`. Otherwise the version stays in source evidence with `Q_VERSION_METADATA_ONLY`. |
| Lifecycle, language, title | Package status is always `draft`. The original status remains in the root construct. Language and title are copied when present. | Missing language becomes `und`. A missing title receives the package placeholder “Untitled Questionnaire” tagged `und`. Each absence has a diagnostic. These fallbacks establish no source language or clinical title. |
| Item hierarchy | Depth-first form items carry their original `linkId`, zero-based sibling order, parent ID where applicable, and a source JSON Pointer. | IDs use `f-` plus the first 32 hexadecimal digits of SHA-256 over the unmodified UTF-8 link ID. This identity is local to one form. Changing a label or rearranging siblings does not change the ID. Equal IDs in unrelated forms establish no correspondence. |
| Presentation | `group` and `display` retain their kind. Every other R4 item type becomes a question with its exact `answerType`. Text becomes a label in the declared language. Prefix stays in evidence. | A missing text receives “Unlabelled item” tagged `und` and excludes the branch. All labels are untrusted plain text. The adapter renders no HTML, markdown or styles. |
| Completion and repetition | Explicit `required`, `repeats` and `readOnly` booleans retain their values. Omitted fields stay absent. | A repeated group can represent several occurrences. A repeated question can have several answers. A required group does not require every child. No RM occurrence identity or null policy follows from these flags. |
| `item.code` | Complete system and code pairs become `concepts` with purpose `concept` and status `unresolved`. Explicit version and display are copied when present. | No mapping uses the label, prefix, item ID, answer options or root-level code to infer a concept. A missing version stays absent. Incomplete or unsupported codings exclude the item and keep the entire coding list in evidence. A partial list could produce an unsafe match. |
| Expressions | Inline `valueExpression` text carries source location, supplied language, enclosing resource or item context, version `unknown`, and `executable=false`. Directly recognised extension URLs identify purpose. | An expression reference stays in the construct. The adapter runs no FHIRPath, CQL, query, script or expression dependency analysis. It never follows URLs. |

## Exclusions and refusals

Within each `item.code` list and separately within coded answer options, a repeated system, version and code triggers `Q_DUPLICATE_CODING` even when the displays differ. Two omitted versions compare alike. The affected list stays in the source construct and the branch is excluded. R4 options remain evidence only in all cases. The [coding controls](../clinical/model-conversion-review.md) distinguish this collision check from terminology validation.

A supplied `effectivePeriod` withholds the whole storage draft. The caller's report date cannot verify applicability. Subject types, contexts of use, root codes and jurisdictions remain in source evidence with separate review diagnostics. The generic storage exporter needs an explicit title and supported source language. An import placeholder cannot become an openEHR clinical name.

**All consumers must honour `excluded()`.** Exclusions propagate through every descendant. For an exclusion at the root, every form ID is excluded. A retained item may still be ineligible for a particular target. The downstream policy must prune empty groups and review storage assumptions separately.

| Scope | Why storage is withheld |
|---|---|
| Entire form | Retired or unknown lifecycle, `implicitRules`, unknown profile, security labels, contained resources, unresolved root extensions or unknown root fields. A `meta.tag` carrying `SUBSETTED` or `REDACTED` from the R4 package's `http://terminology.hl7.org/CodeSystem/v3-ObservationValue` also withholds the form because information may be missing. |
| Item and descendants | Display text, missing label, unknown item fields, read-only behaviour, item definition, unsupported coding shape, answer-level children, an initial value, answer options, value set, length constraint or condition. |
| Any affected scope | Ordinary or modifier extensions and primitive metadata, including those nested inside other fields. Even `questionnaire-hidden=false` is retained conservatively under the extension rule. A true hidden flag also becomes `hidden=true`. |
| Item types | Only groups, Boolean, string, text, integer and quantity are candidates for generic storage. Decimal, temporal, URL, choice, open-choice, attachment and reference types retain their specific form meaning without a storage proposal. Integer domain, units, precision and clinical meaning need separate review even for candidates. |

For [the constrained form](../../examples/reverse/inputs/intake-constraints.json), the `missing-details` group depends on an answer to `complete`. A source pointer of `/item/4/enableWhen` identifies the condition. The importer retains both the group and its free-text child. It reports `Q_CONDITIONAL` on the group and `Q_ANCESTOR_EXCLUDED` on the child at `/item/4/item/0`. Moving that child outside the group could turn a conditional question into an unconditional one. Across this fixture, 5 of 12 form items remain candidates. All 6 items in [the independent intake form](../../examples/reverse/inputs/medication-intake.json) remain candidates. These counts describe the import gate only.

Malformed supported structures stop import with a value-free exception. Checks include missing or duplicate link IDs, invalid group or display structure, invalid primitive or choice shapes, incompatible initial values, simultaneous answer options and value set, and multiple initial values on a single-answer item. The adapter requires one typed comparison value per `enableWhen`, a Boolean for `exists`, and `all` or `any` for multiple conditions. It resolves forward references and rejects dangling references, non-question targets and cycles including those through containment. No condition is evaluated.

The [published R4 snapshot](https://hl7.org/fhir/R4/questionnaire.profile.json) contains two relevant discrepancies. The `que-12` expression uses a threshold of more than two conditions, while the description and [enableBehavior definition](https://hl7.org/fhir/R4/questionnaire-definitions.html#Questionnaire.item.enableBehavior) require the field for more than one. This adapter uses the latter threshold. The `que-5` prose names only the choice types while its expression admits additional question types. The adapter uses the expression's list as an outer bound, then checks the supported typed option shapes. All option and value-set constraints exclude projection regardless of that check.

## Evidence and limits

One inert JSON construct preserves the resource fields and one per item preserves that item's fields. Child `item` arrays are represented by the ordered graph. Compact payloads retain ordinary decimal scale, primitive metadata and extension arrays. The payload digest covers the UTF-8 encoding of the decoded string. Whitespace, escapes and numeric spelling can differ from the source. Retain the original bytes for verification. Neither digest proves clinical equivalence or execution behaviour.

The importer accepts at most 256 KiB, 256 items across 16 levels, 256 entries in each checked array, 256 inline expressions and 65,536 UTF-16 code units per construct. A form needs at least one item. Link IDs have at most 255 UTF-16 code units, with single internal spaces allowed. Labels have at most 8,192. The [JSON reader](../../core/src/main/java/org/openehr/bridge/JsonIO.java) rejects duplicate keys, trailing tokens, malformed UTF-8, invalid surrogate sequences, excessive nesting and excessive decimal scale. The canonical model has a 1 MiB cap and must pass `Bridge.validate("model", model)`.

The [adapter tests](../../core/src/test/java/org/openehr/bridge/FhirR4ImporterTests.java) cover synthetic forms, the earlier generated R4 drafts, source pointers and hashes, scoped exclusions, dependency cycles and malformed inputs. Run `python3 scripts/core.py test` with the locked dependencies installed. The adapter checks a restricted subset of R4. Full datatype validation, terminology, custom profiles, SDC conformance and rendering remain outside these checks. See the separate [HL7 validator evidence](../research/evidence/reverse-fhir-validation.json) for the tested examples and warnings.

The published [Questionnaire](https://hl7.org/fhir/R4/questionnaire.html), [element definitions](https://hl7.org/fhir/R4/questionnaire-definitions.html), [JSON representation](https://hl7.org/fhir/R4/json.html), [extension rules](https://hl7.org/fhir/R4/extensibility.html) and [hidden extension](https://hl7.org/fhir/R4/extension-questionnaire-hidden.html) were retrieved on 2026-12-18. The [evidence ledger](../research/evidence/fhir-sources.csv) records versions, URLs and hashes. The local [package lock](../../scripts/hl7-validator.lock.json) identifies the `hl7.fhir.r4.core#4.0.1` snapshot checked for this adapter. See [SDC research](../research/fhir-sdc-ecosystem.md) for the separate published guides and behavioural limits.
