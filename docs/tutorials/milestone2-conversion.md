# Web Template to R4 conversion

This experimental Java pipeline imports a guarded Web Template 2.3 subset into the canonical clinical/form model and projects supported items into a base FHIR R4 4.0.1 Questionnaire. Outputs are review-required drafts. No SDC profile, semantic equivalence, Composition generation or reverse conversion is claimed.

## Run locally

Use Java 21 and Python 3. The first command acquires only checksum-locked dependencies; subsequent commands run offline. Supply `--m2 /path/to/cache` before the command to reuse an existing cache.

```sh
python3 scripts/core.py --fetch test
python3 scripts/core.py inspect examples/conversion/measurements.json
python3 scripts/core.py convert examples/conversion/measurements.json extended 2026-12-18 > result.json
python3 scripts/core.py validate-conversion examples/conversion/measurements.json result.json
python3 scripts/core.py explain examples/conversion/measurements.json result.json > report.md
```

`convert` writes a compact JSON envelope to stdout. It does not create files, fetch references or log source values. Exit 0 means a draft is available for review, **not clinical approval**. Exit 3 means conversion is blocked and the envelope has no Questionnaire. Exit 2 means malformed, unsupported-version, over-limit input or invalid local configuration. Strict mode currently blocks every Web Template clinical-model conversion because the source projection cannot establish full RM semantics.

```sh
python3 scripts/core.py convert examples/conversion/measurements.json strict 2026-12-18
```

`inspect` reports detected version, hash, node counts and issues; it is not OPT validation. `validate-conversion` replays the conversion with the original bytes. It rejects edited targets, losses, counts, source hashes or policy identities. It accepts JSON object-order/whitespace changes to the envelope, since replay compares trees. Original source byte changes intentionally change provenance. The date is supplied explicitly for reproducibility and is not authenticated time evidence.

## Artefacts and reporting

The [conversion-result schema](../../schemas/conversion-result.schema.json) defines:

- `canonical`: separately validated canonical model 0.1.0, including clinical/form graphs, source hashes, source pointers and inert constructs.
- `questionnaire`: emitted only for an extended draft with supported items. Status is draft, experimental is true and there is no SDC profile declaration or assigned canonical URL.
- `manifest.nodes`: one row per source clinical node, with emitted linkId and form ID or a metadata-only disposition.
- `report`: source/target versions, engine and policy versions, loss locations, hashes, structural counts and unassessed semantic coverage.

`losses.document` distinguishes a pointer into the original source from a pointer into the canonical model. `required` indicates source occurrence or a safety obligation; it is not a declaration that the Questionnaire answer is mandatory. The human-readable `explain` command groups diagnostic codes and retains the detailed JSON as the authoritative locations. Descriptions of mapping limits are in the [mapping guide](../mappings/web-template-r4.md).

Source SHA-256 covers the exact submitted bytes. Generated canonical/target hashes cover Jackson compact UTF-8 JSON in engine insertion order, without a trailing newline. This is a documented engine representation, not RFC 8785 JSON canonicalization. Replay checks the entire generated tree. Neither source preservation nor replay establishes semantic round-trip equivalence.

## Scope and safety

The accepted WT dialect requires the documented envelope, root COMPOSITION, consistent labels, unique source paths and bounded node structures. Supported projected types are groups, unrestricted DV_TEXT, DV_BOOLEAN, DV_COUNT and recognized DV_QUANTITY inputs. Unknown syntax, unsupported types and clinical context remain explicit. The actual whitelist is specified in the mapping guide and tested; a file labelled 2.3 is not automatically accepted.

Limits include 256 KiB source bytes, 256 clinical nodes, clinical depth 16, JSON nesting 48, 1 MiB output envelope, 65,536-character individual strings/preserved payloads, 128-character number tokens and decimal precision/exponent budgets. Integer occurrence fields require integer JSON tokens. Duplicate keys, invalid UTF-8, unpaired surrogates, trailing JSON, symlink inputs and resource-limit breaches are refused. Unknown URL strings and expressions are retained as inert data; conversion performs no network access. Local schema and mapping-policy files are trusted deployment configuration and validated/locked before use.

## Validation and embedding

Use the independent HL7 runner described in [validation evidence](../research/milestone2-validation.md). Bridge schema validity and deterministic replay are distinct from FHIR validity; even a valid FHIR resource can lose clinical constraints.

Java callers use `Conversions.convert(byte[], mode, date)` and may call `WebTemplateImporter.importTemplate` and `FhirR4Exporter.export` separately. Direct adapter use does not itself produce a complete report; the orchestrator is the supported audited path. The Java, Node and .NET integration examples exercise the same engine. The M1 schemas and generated DTOs are unchanged; the new conversion envelope is an additional experimental transport contract.

```mermaid
sequenceDiagram
  participant Caller
  participant Importer
  participant Canonical
  participant Exporter
  participant Report
  participant Validator as Independent HL7 validator
  Caller->>Importer: Bounded WT 2.3 bytes
  Importer->>Canonical: Clinical/form views, paths, constraints, inert constructs
  Canonical-->>Importer: Schema and graph checks
  Importer->>Exporter: Validated canonical model
  Exporter->>Report: Candidate R4 items, mappings, unresolved constraints
  Report-->>Caller: Strict block or extended review envelope
  Caller->>Report: Replay original bytes and envelope
  Report-->>Caller: Reproduction result, no semantic claim
  Caller->>Validator: Extracted draft resource
  Validator-->>Caller: Separate conformance evidence
```
