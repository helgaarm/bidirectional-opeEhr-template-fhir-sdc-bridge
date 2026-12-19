# Reviewing an R4 Questionnaire against SDC 3 or 4

Both published guides use **FHIR R4 4.0.1**. Supply the guide explicitly. The same bytes can have different implications under the two releases. The [STU 3 fixture](../../formats/sdc/fixtures/stu3.json) declares extraction into a Device using `itemExtractionContext`. In STU 4 that extension is retired. The [STU 4 fixture](../../formats/sdc/fixtures/stu4.json) uses the new, draft `definitionExtract` on a repeating group. Replacing one URL with the other would lose the difference between a resource code or expression and a complex extension with a canonical definition.

After [setting up the format readers](../tutorials/milestone4-formats.md), run these commands at the repository root.

```sh
python3 scripts/formats.py sdc 3.0.0 formats/sdc/fixtures/stu3.json
python3 scripts/formats.py sdc 4.0.0 formats/sdc/fixtures/stu4.json
python3 scripts/formats.py sdc 4.0.0 formats/sdc/fixtures/stu3.json
python3 scripts/formats.py sdc 3.0.0 formats/sdc/fixtures/stu4.json
```

The command first runs the [Java R4 importer](questionnaire-import.md). The [inspector](../../formats/sdc/reader.py) reads the same bytes, and the command checks the two source digests. `r4ImportIssues` and `storageExcluded` retain the importer's findings. An SDC inspection never clears a storage exclusion. Do not apply this reader to R4B or R5.

| Synthetic equipment form | SDC 3.0.0 findings in `issues` | SDC 4.0.0 findings in `issues` |
|---|---|---|
| Equipment label, 3 items, 8 extension occurrences including parts | None | `RETIRED_EXTENSION` at `/extension/0` |
| Equipment list, 5 items, 9 extension occurrences including parts | `EXTENSION_OUTSIDE_RELEASE` at `/item/0/extension/0` | None |

The four command runs preserved the Java importer's 11 issues and 3 storage exclusions on the label form, and 16 issues and 5 exclusions on the list. Both forms remain entirely excluded from the generic storage draft. Neither fixture declares an SDC profile. **An empty issue list leaves IG conformance unassessed and human review required.** A successful command means a report was produced. A conflicting SDC profile version appears in that report. A malformed base Questionnaire, an unsupported release selector or a resource limit stops inspection.

## How to interpret the report

- **Provenance.** `sourceSha256` binds the exact UTF-8 input. `packageSha256`, `corePackageSha256` and `inventorySha256` identify the guide, base package and lookup table. Questionnaire business version and `meta.versionId` never select a guide. The inspector compares exact known `meta.profile` canonicals and any explicit version with the selection. Unversioned SDC, unknown and out-of-release profiles require review. A declaration establishes no conformance.
- **Extensions.** Each occurrence has its JSON Pointer, local context and modifier flag. Recognised URLs carry the indexed definition version and publication status. The inspector checks selected contexts, the outer JSON shape of `value[x]`, allowed types, named parts and their minimum and maximum counts. A simple extension supplied with subextensions is flagged for review. The check covers neither complete datatypes nor open slicing rules. Unrecognised URLs, unexpected child names, modifier extensions, unsupported critical rendering and unresolved contexts remain explicit issues.
- **Behaviour.** Pointers identify item constraints, `definition` references, and `valueExpression` occurrences including reference-only expressions. The inspector distinguishes inline and referenced content. It flags selected item type restrictions and collisions with static initials, answer lists or simple enablement. It does not evaluate FHIRPath, CQL, queries, constraints, defaults or conditions. It cannot check result types, variable scopes or cycles in expressions.
- **Languages.** The R4 [translation extension](https://hl7.org/fhir/R4/extension-translation.html) belongs on primitive metadata such as `_title` or `_text`. The fixtures use Norwegian Bokmål (`nb`), Norwegian Nynorsk (`nn`) and English (`en`). Duplicates on one primitive, missing required parts and unreviewed tags get findings. Only those three exact tags are reported by name, ignoring case. Other tags, including regional variants, appear as `other`. There is no automatic translation, fallback or assessment of linguistic equivalence.
- **Terminology.** Pointers separate item codes, coded options, condition answers and value set references. Presence of system, version, code or display can be reviewed without exposing the values. Membership, version applicability, units, subsumption and mappings remain unchecked. No concept is inferred from a label.

This is an intentionally limited summary. Keep the source for review of labels, translations, actual codes, expression text, URLs, constraints and all unexamined fields. The inspector only emits recognised names and controlled vocabulary. Pointers through arbitrary field names are null to prevent disclosure. Digests, local identifiers and structural metadata can still correlate inputs. Use synthetic data only. Nothing is fetched, executed, rendered, extracted or approved for clinical use. The inspector has a 256 KiB input limit, a 48-level nesting bound, a 1,024-extension bound including parts and a 1 MiB report limit. The importer's separate limits also apply.

## Published evidence and reproduction

HL7 International's archives were retrieved on 2026-12-18 UTC. The [source ledger](../research/evidence/fhir-sources.csv), [R4 package lock](../../scripts/hl7-validator.lock.json) and [release comparison](../research/fhir-sdc-ecosystem.md) document versions, dependencies and uncertainties. Each archive declares CC0-1.0 in its package metadata. The [inventory](../../formats/sdc/inventory.json) contains extracted structural facts only.

| Source archive | Extension definitions | Questionnaire profiles or base |
|---|---:|---:|
| [SDC 3.0.0](https://hl7.org/fhir/uv/sdc/STU3/package.tgz), published 2022-03-08 | 42 | 13 |
| [SDC 4.0.0](https://hl7.org/fhir/uv/sdc/STU4/package.tgz), published 2026-03-24 | 53 | 16 |
| [FHIR R4 4.0.1](https://hl7.org/fhir/R4/hl7.fhir.r4.core.tgz) | 25 selected | 1 |

The [generator](../../formats/sdc/inventory.py) verifies each archive's digest before parsing. It reads only package metadata and top-level StructureDefinitions. It uses snapshot types, fixed URLs and cardinalities. Both guides' extension counts include definitions outside Questionnaire contexts. The R4 subset includes `questionnaire-*`, `translation`, `variable`, `ordinalValue` and `regex`. The inspector checks the generated file's digest before use.

For a second example, [STU 3 extraction](https://hl7.org/fhir/uv/sdc/STU3/extraction.html) has a Boolean `observationExtract`. [STU 4 extraction](https://hl7.org/fhir/uv/sdc/STU4/en/extraction.html) also allows a code. The [tests](../../formats/sdc/test_reader.py) check that the same `valueCode` triggers a type conflict only in STU 3. They also compare the inventory with [earlier package research](../research/evidence/fhir-sdc-artifacts.csv) and check synthetic source digests against the separate validator records.

```sh
python3 -m unittest formats.sdc.test_reader

# Set POC_CACHE to a private external directory. Acquisition needs network access.
python3 formats/validation/validate.py --cache "$POC_CACHE" --fetch-only
python3 formats/sdc/inventory.py "$POC_CACHE/hl7.fhir.uv.sdc-3.0.0.tgz" \
  "$POC_CACHE/hl7.fhir.uv.sdc.tgz" "$POC_CACHE/hl7.fhir.r4.core.tgz" \
  | cmp formats/sdc/inventory.json -
```

The 14 offline tests passed and the regenerated inventory matched byte for byte. Separately, HL7 Validator CLI 7.0.10 checked the [STU 3](../../formats/validation/evidence/stu3.json) and [STU 4](../../formats/validation/evidence/stu4.json) fixtures against R4 with three selected SDC definitions per release. Each fixture had zero errors and two warnings, for absent narrative and offline language verification. These runs omitted full SDC profiles and transitive IG dependencies. They establish no rendering, population, extraction or clinical equivalence.
