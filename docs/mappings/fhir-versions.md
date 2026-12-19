# Importing FHIR R4B and R5 Questionnaires

Use [VersionedFhir](../../core/src/main/java/org/openehr/bridge/VersionedFhir.java) for a standalone UTF-8 JSON **Questionnaire definition** from a known FHIR release. The caller must select `4.3.0` (R4B) or `5.0.0` (R5). For `4.0.1`, use the existing [R4 commands](questionnaire-import.md). The reader builds canonical model 0.1.0 from the selected source directly. It never rewrites a Questionnaire into another FHIR release.

The [fixtures](../../examples/formats/fhir/) use synthetic appointment prompts. Both intake forms project all three items into a draft OPT. Both choices forms withhold all four items. The coded options, conditional question, external value set and translated text each have a reason for exclusion.

## Run the examples

From the repository root with locked dependencies installed, inspect the constrained R4B example and replay the R5 intake draft.

```sh
forms=examples/formats/fhir
python3 scripts/core.py inspect-fhir 4.3.0 "$forms/choices-r4b.json"
source_file="$forms/intake-r5.json"
result="$forms/generated-intake-r5.json"
python3 scripts/core.py reverse-fhir 5.0.0 "$source_file" extended 2026-12-18
python3 scripts/core.py verify-reverse-fhir 5.0.0 "$source_file" "$result"
python3 scripts/core.py explain-reverse-fhir 5.0.0 "$source_file" "$result"
python3 scripts/core.py export-opt-fhir 5.0.0 "$source_file" "$result"
```

Use the R4B intake files and `4.3.0` for the other draft. Strict mode always withholds generic storage. A blocked conversion writes its review envelope and exits 3. An invalid request or failed replay exits 2. Export requires a verified envelope containing an issued draft. Keep original source bytes and the entire envelope together. Inspection and conversion expose source content, so keep them out of logs.

```java
byte[] source = JsonIO.read(Path.of("examples/formats/fhir/intake-r4b.json"));
var imported = VersionedFhir.inspect(source, "4.3.0");
var result = VersionedFhir.convert(source, "4.3.0", "extended", "2026-12-18");
byte[] envelope = JsonIO.MAPPER.writeValueAsBytes(result);
String xml = VersionedFhir.exportOpt(source, "4.3.0", envelope);
```

## Release and identity

The selected release appears in `sources[0].version`, every preserved construct and the report. `Questionnaire.version` is the business version, copied into `artifactVersion` when it fits the canonical grammar. `meta.versionId` is a resource revision. Neither selects a FHIR release. A versioned base Questionnaire profile must agree exactly with the selection. A custom profile excludes the entire form from storage. The reader rejects a top-level `fhirVersion`, conflicting release markers and unsupported selectors. Identical source bytes without such markers can be valid under either release. The caller is responsible for knowing which release was used.

Report identity binds the release, exact input SHA-256, engine version, [pinned storage policy](../../mappings/fhir/versioned-generic-storage.json), mode and date. The [versioned envelope schema](../../schemas/versioned-reverse-result.schema.json) checks shape. Verification reruns conversion and compares the full JSON tree. The package ID and OPT identifiers remain source-derived, so the identifiers alone cannot distinguish different release selections for identical bytes. This local replay provides no signature, clinical approval or equivalence assessment.

## What the reader preserves

[Common guards and size limits](questionnaire-import.md) apply to both releases. [FhirRelease](../../core/src/main/java/org/openehr/bridge/FhirRelease.java) selects the native vocabulary. The shared [reader](../../core/src/main/java/org/openehr/bridge/FhirR4Importer.java) retains the original root and item fields in scoped JSON constructs, with JSON Pointers and hashes. It checks unique link IDs, hierarchy, choice shapes, conditions and dependency cycles. Unknown modifiers, ordinary extensions, primitive metadata, expressions, constraints and unsupported fields exclude their scope and descendants. Consumers of inspection results must honour `excluded()`.

| Feature | R4B 4.3.0 | R5 5.0.0 | Storage boundary |
|---|---|---|---|
| Native item types | 16 concrete types including `choice` and `open-choice` | 15 concrete types including `coding` | The canonical question retains its exact answer type. A coded question never becomes unrestricted text. |
| Allowed answers | `open-choice` admits a free-text alternative | `answerConstraint` supports `optionsOnly`, `optionsOrType` and `optionsOrString` | Each R5 code has its own diagnostic. An absent constraint stays absent. The last code allows a string alternative in initial and condition values. Listed options must still agree with the item type. |
| Disablement | `enableWhen` and `enableBehavior` | Also `disabledDisplay` with `hidden` or `protected` | Disabled display is conditional. It never becomes an unconditional hidden flag. The branch is withheld even when only the display setting is supplied. |
| Versioning and rights | No algorithm or copyright label fields | `versionAlgorithmString` or `versionAlgorithmCoding`, and `copyrightLabel` | Retained with diagnostics. The bridge never executes a version comparison or determines usage rights. |
| Quantity | A quantity can include a comparator | The answer is a SimpleQuantity. An initial comparator is refused. | A type-only DV_QUANTITY cannot enforce answer-specific units or precision. Review the wider target domain. |

The reader takes concepts only from complete `item.code` lists. Complete, distinct `answerOption.valueCoding` lists on coded questions become canonical `options` with purpose `answer`. Each list has its own duplicate check on the exact system, version and code, including two absent versions. A second display or selection flag cannot distinguish the same coding. [Repeated identities](../clinical/model-conversion-review.md) trigger `Q_DUPLICATE_CODING`. An incomplete or duplicate list stays in evidence as a whole. Terms have status `unresolved`. No external value set is fetched or expanded. Neither answer options nor labels establish a clinical concept or an approved terminology binding.

The standard translation extension on `_title` and item `_text` can add a plain string label for a distinct language via `lang.valueCode` and `content.valueString`. Conflicting languages, markdown and unsupported extension parts stay in the evidence. The draft writer supports single-language names only, so even a recognised translation excludes that scope. A translated title therefore withholds the entire draft.

The [generic OPT proposal](draft-opt.md) is limited to eligible groups, Boolean, integer, string, text and quantity items. An unrelated sibling can survive an exclusion. Review every manifest row, especially `UNMAPPED_REQUIRED_ITEM`. The proposed EVALUATION, context, missingness rules, repetition semantics and all external code bindings still need clinical review. This path performs no SDC operation, behaviour evaluation, QuestionnaireResponse import or instance conversion.

## Specification checks and limits

Reviewed on 2026-12-18 against published [R4B](https://hl7.org/fhir/R4B/questionnaire-definitions.html) and [R5](https://hl7.org/fhir/R5/questionnaire-definitions.html) definitions, the [R5 answer constraint value set](https://hl7.org/fhir/R5/valueset-questionnaire-answer-constraint.html) and release snapshots. The [source ledger](../research/evidence/fhir-sources.csv) records retrieval dates and page hashes. The following are SHA-256 hashes of files inside the release packages inspected for this implementation.

| Release package | File under package/ | SHA-256 |
|---|---|---|
| [hl7.fhir.r4b.core 4.3.0](https://packages.fhir.org/hl7.fhir.r4b.core/4.3.0) | StructureDefinition-Questionnaire.json | `e53f240f4d37f5352510003ff0b17a3d6a761e2d1a4a8ce1e2d32af23bfd23fc` |
| hl7.fhir.r4b.core 4.3.0 | StructureDefinition-translation.json | `f1f841ac095e9f144fc67b12104d56edb8b1712dd71d5298a248d27004497f42` |
| [hl7.fhir.r5.core 5.0.0](https://packages.fhir.org/hl7.fhir.r5.core/5.0.0) | StructureDefinition-Questionnaire.json | `d7b5c37d4fd43c36ad59151a60b9da45177df041b37c49c6fb5150def4daee11` |
| [hl7.fhir.uv.extensions.r5 5.1.0](https://packages.fhir.org/hl7.fhir.uv.extensions.r5/5.1.0) | StructureDefinition-translation.json | `20280dc8a5122c6203c51d6cbecddccc63e7bb62252f623a532889019f4986be` |

- The importer requires nonempty groups even for drafts. Both published snapshots give a warning under `que-1b` and gate `que-1a` on a status of `complete`, outside the Questionnaire status vocabulary.
- Both releases require `enableBehavior` for multiple conditions under `que-12`. The reader uses the `que-5` expression to bound eligible option sources, then checks the listed value types.
- R5 `que-10` uses `optionOrString` while the published code is `optionsOrString`. The reader restricts R5 maximum length to the listed simple types. It refuses a length constraint on a coded item. R5 `que-14` warns when a constraint lacks an answer list or value set. The reader retains this case with `Q_ANSWER_SOURCE_UNRESOLVED` and excludes it.

The [test suite](../../core/src/test/java/org/openehr/bridge/VersionedFhirTests.java) checks source scope, release mismatches, unsupported fields, mixed branches, both modes, replay and exact output bytes. Run `python3 scripts/core.py test`. Independent HL7 and OPT validation remain separate from the importer and the envelope's `not-run` validation status. No complete datatype, terminology, profile or clinical conformance is claimed.
