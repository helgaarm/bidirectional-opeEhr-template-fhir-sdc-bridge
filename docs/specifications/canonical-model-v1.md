# Experimental canonical contracts 0.1.0

For a new definition without an existing openEHR or FHIR source use the [independent authoring contract](authoring-model.md). The 0.1.0 import contract remains unchanged.

**Milestone 1 covers definition modelling, mapping review and planning assessments.** A model can represent an independent form with no known clinical graph, a clinical fragment with no form, or both with explicit links. No part of this contract authorizes template conversion, clinical inference or a write to a patient record.

## Start with the examples

| Input | What to inspect |
|---|---|
| [Equipment check](../../examples/canonical/boolean.json) | A draft binding names one exact scalar correspondence. The concept remains unresolved. Its [draft registry](../../examples/registry/draft.json) contains no approved rule. |
| [Temperature series](../../examples/canonical/temperature.json) | Six clinical nodes correspond to a much smaller form. Events may occur 2–4 times. Each of two units has its own bounds and precision. Subject, event time and occurrence identity remain unresolved. The Norwegian and English labels carry no terminology claim. |
| [Independent form](../../examples/canonical/questionnaire.json) | Two items have the same label and distinct IDs. No clinical node is inferred. A required expression has unknown version and remains inert. |

These are synthetic fixtures. The [source fragments](../../examples/canonical/evidence/) make their hashes and JSON pointers inspectable. Temperature bounds are test inputs, never clinical guidance. No model has clinical approval.

From the repository root with Python 3 and a JDK 21 compiler module, acquire verified core dependencies once, then validate offline.

```sh
python3 scripts/core.py --fetch build
python3 scripts/core.py validate model examples/canonical/temperature.json
python3 scripts/core.py validate registry examples/registry/draft.json
python3 scripts/core.py assess examples/canonical/temperature.json examples/registry/draft.json forward strict 2026-12-18
```

The last command intentionally prints a blocked assessment and exits 3. An empty diagnostics list from `validate` establishes only the checks implemented for that contract. The [Milestone 0 experiment](../tutorials/proof-of-concept.md) produces a different envelope and uses separate logic.

### Java reference API

Use `org.openehr.bridge` with the [locked classpath](../../core/dependencies.sha256). Run from the project root or point the JVM option `-Dbridge.schemas` at a trusted copy of the three schemas. The transport records below are separate from the validation API.

| Entry point | Result |
|---|---|
| `JsonIO.read(Path)` then `JsonIO.parse(byte[])` | Bounded local bytes and a Jackson tree. Keep the bytes for hash checks. |
| `Bridge.validate(kind, tree)` | A list of diagnostics with stable codes and locations. Pass `model`, `registry` or `report`. |
| `Bridge.selectRule(registry, new Bridge.Selector(direction, sourceType, targetType, property), verifiedPreconditions)` | A selection status, optional rule ID and missing preconditions. The draft example returns `no-approved-rule`. |
| `Bridge.assess(modelBytes, registryBytes, direction, mode, date)` | A report tree, including blocked results. An invalid request or mismatched lock is refused before assessment. Use a calendar date in `YYYY-MM-DD` form. |

## Three closed documents

The normative shapes for this experiment use JSON Schema Draft 2020-12, [Core](https://json-schema.org/draft/2020-12/json-schema-core.html) and [Validation](https://json-schema.org/draft/2020-12/json-schema-validation.html), consulted 2026-12-18. All schema references point inside the same file. No external schema, custom vocabulary or format assertion is necessary. Unknown object properties fail. Every root declares exactly `schemaVersion: "0.1.0"`. The file name of this guide identifies the first contract generation. The version field controls compatibility.

| Root | Schema | Purpose |
|---|---|---|
| `ModelPackage` | [canonical-model](../../schemas/canonical-model.schema.json) | Metadata, source and dependency locks, separate graphs, bindings, context needs, inert expressions and preserved constructs |
| `MappingRegistry` | [mapping-registry](../../schemas/mapping-registry.schema.json) | Versioned, directional property rules with review state and evidence |
| `ConversionReport` | [conversion-report](../../schemas/conversion-report.schema.json) | Per-property ledger, independent dimensions of coverage, diagnostics and checks |

Model and registry identity each consist of `id` and `version`. A changed document needs a new version for reuse. Each source names its format, version and SHA-256, with separate optional dialect, artefact identity, artefact version, canonical and licence. A format version never supplies a missing RM, archetype or profile version. Dependencies and the optional registry lock use ID, version and SHA-256. File digests cover the **original bytes**, including whitespace and line endings. A matching hash establishes byte identity only. Source references and evidence URLs do not cause retrieval.

Keep the original document and its digest when changing the schema. A migration must declare both versions, preserve IDs or supply an explicit correspondence, account for altered semantics and obtain fresh review for affected rules. There is no automatic migration or unknown-version fallback.

## Clinical and form models

The design follows the [linked-model proposal](canonical-model-proposal.md), the [feature matrix](../mappings/feature-matrix.md) and the [shared OPT fixture evidence](../comparison/fixtures.md). The [executed comparison](../comparison/decision.md) tested v1 operational-template XML. The [Milestone 1 decision](../adr/0005-milestone1-java-contract-core.md) selects Java 21 as the reference library. The abstract distinction between attribute and object constraints also appears in [AOM2 §4](https://specifications.openehr.org/releases/AM/Release-2.3.0/AOM2.html). The contract does not imply an OPT2 parser.

- `clinical.nodes` records a node's RM class, source locators and semantic state. A containment `parentId` references another clinical node. `specializesId`, `slotIds`, `choiceGroup` and `typeAlternatives` describe distinct relationships. A choice group is a shared local key. A slot reference does not resolve the slot. Archetype identity, source node ID, attribute and path remain distinct.
- `form.items` records group, question or display items with separate parent links, sibling order, link IDs and translations. Questions require an answer type. Display items cannot collect answers or contain children. Instructions, help, hidden state, controls, read-only state, options and initial values have independent fields. The model does not establish renderer support.
- On nodes, items, expressions, context, constructs, translations and literals, `sourceRefs` are **locators** with a source ID, pointer and optional syntax. A JSON pointer can be empty for the document root. AQL and other paths remain inert. In a **binding only**, `sourceRefs` and `targetRefs` are arrays of endpoint IDs. Forward is clinical to form. Reverse is form to clinical. The direction never reverses implicitly. Multiplicity alone supplies no aggregation or splitting rule.
- `context` describes requirements such as subject, respondent, encounter, participation, event time, interval, statistic, occurrence identity, protocol, state, missingness and provenance. Its optional `nodeId` is the package clinical ID. A clinical node's own `nodeId` is its source identifier. The records contain no instance values and cannot resolve missing context.

### Bounds and terminology

The three count constraints attach to the child node in the context of its incoming attribute. Absence of a field means no assertion here. It never defaults to optional or unlimited.

| Field | Meaning | Temperature example |
|---|---|---|
| `existence` | Presence of the parent attribute, with integer bounds in 0–1 | The events attribute must exist |
| `cardinality` | Total children across alternatives on that attribute, including order and uniqueness | At least one child, ordered, duplicates allowed, no stated finite cap |
| `occurrences` | Count of this particular constrained child | Two to four point events |

Counts and order use integer JSON tokens. A count `max` of JSON `null` explicitly means unbounded, except that existence always has a finite maximum. A finite zero upper bound prohibits occurrences. Cross-alternative satisfiability, inherited constraints and full RM legality need a model-aware validator beyond these checks.

A decimal bound is a string such as `"10.00"` plus an explicit inclusive flag. The lexical form excludes exponent notation and retains trailing zeros. Compare values using decimal arithmetic. Keep the original text even when two bounds compare equal. The `quantity.units` list associates each literal symbol with its own range and precision. A range may omit either endpoint. Symbols imply neither a code system nor a conversion factor. A precision bound counts fractional digits. General typed literals retain their lexical value and may carry temporal precision, timezone and purpose. A default, an assumed value and a fixed value have different purposes. This release does not validate every literal against its source datatype.

Clinical concepts and individual terms carry states `unresolved`, `proposed`, `verified` or `rejected`. A local term needs the artefact scope in `archetypeId`. An external term needs a system. Each term has a code and language. A verified term also requires a version and evidence. A recorded verification assertion is subject to external review. Keep display text, translated labels, binding strength, value-set version, expansion digest and correspondence distinct. No code or reusable archetype is selected from a label.

### Expressions and extensions

`expressions` records language, version, context, purpose, text, requiredness and source. `dependsOn` points to expression IDs. Unknown versions remain explicit, as in the independent form. `executable` must be false. Calculations, queries, extraction, population, visibility, enablement and pattern text are never evaluated.

For features without typed support, add a record to `constructs` and link it through `constructIds`. Preserve namespace, version, media type, source location, modifier and required flags, purpose and original text. A construct digest covers UTF-8 bytes of the decoded `payload` string, without JSON quotes or escape syntax. The payload stays opaque. Its digest cannot prove identical source-file bytes. A retained modifier carries no authority to ignore its meaning. A consumer unable to interpret it must block use of the affected output.

## Review and selection

The [eight classifications](../mappings/feature-matrix.md#reading-a-row) are `exact`, `structural`, `conditional`, `approximate`, `metadata`, `external`, `human` and `unsupported`. Each applies to a named property in one direction. For example, the two Boolean truth values may correspond exactly while absence, clinical interpretation and provenance remain unresolved.

A rule ID is scoped to its registry ID and version. `selectRule` matches the exact tuple of `direction`, `sourceType`, `targetType` and `property`. Duplicate rule IDs or two approved writers for the same tuple invalidate the registry. There is no priority by file position. Draft, proposed and rejected records cannot be selected. Approved records require reviewer, calendar date, evidence and rationale. Approval is an assertion in an input document. Authenticating reviewers and managing revocation require external governance.

The caller supplies verified precondition strings. Missing strings prevent selection. The selector compares these strings literally and runs no transformation or condition text. Once conditions are met, exact, conditional and structural rules may return `selected`. Metadata returns `preservation-only`. The other four classifications return `review-required`. Selecting a rule grants neither clinical approval nor proof that a receiver supports an extension. The [older descriptive rule set](../../mappings/generic/rules.json) uses a different draft format and cannot be fed to this registry validator.

## Assessment and coverage

`assess` accepts a validated model and registry, direction, mode and caller-supplied date. Modes are `strict`, `extended`, `semantic` and `reconstruction`. All produce a planning record. No mode creates a target resource. The report binds both input byte digests and versions, the engine version and the target standard version where supplied.

1. The source inventory contains each present top-level property of every clinical node for forward assessment or form item for reverse assessment. Nested fields roll up into their containing property. Each expression, construct and context requirement contributes one additional row. Metadata and bindings are outside the denominator. This inventory cannot measure unknown constraints in a raw source document.
2. The key is `(sourceId, property)`. A positive occurrence, existence or cardinality minimum, or the item's required flag, marks the node's rows required for conservative planning. Other records have explicit required flags. Strict mode reports missing required handling as an error and returns `blocked`. Other findings can lead to `review`.
3. Each coverage dimension has a separate total and covered count. In this version both totals equal the ledger size. Count the corresponding true flags separately. Milestone 1 produces zero covered rows because no target is built. Metadata-only preservation contributes to neither count. A zero-length inventory establishes no percentage. Semantic status is `not-assessed`. Behaviour, presentation and reconstruction are also unassessed.
4. Losses record source ID, property, diagnostic code and severity. Validation records distinguish passed, failed, unavailable and not-run with tool identity and version. Passed checks need evidence. No target check ran during planning. Never put patient values into diagnostics.

## Validation boundaries

| Layer | Enforced here | Remaining work |
|---|---|---|
| JSON Schema | Closed shapes, types, required fields, ranges of individual integers, lexical decimal syntax, supported enums and conditional field requirements | No graph resolution or proof of clinical meaning |
| [Reference checks](../../core/src/main/java/org/openehr/bridge/Bridge.java) | Unique identities, referential integrity, containment and specialization cycles, expression cycles, display parents, sibling order, duplicate unit symbols and translation languages, inverted bounds, empty decimal intervals, calendar dates and construct hashes | Slot resolution, arbitrary paths, language/terminology registries and effective RM constraints require separate validators |
| Assessment | Supplied registry lock, binding-rule consistency, unique ledger keys, coverage totals and counts. The reference checker rejects `accepted` reports, nonzero structural or semantic coverage and claims of semantic assessment in this release | No target syntax, profile, execution, behavioural or clinical conformance evidence |

The [independent schema check](../../scripts/check-schemas.py) uses Python jsonschema 4.26.0 with an offline reference registry. It checks all three schemas against their meta-schema, validates the seven fixed example documents, verifies the local fixture pointers and file digests, and tests 24 invalid mutations. It provides an independent check of contract shape only. Install the pinned test dependencies in a Python 3.12 Linux virtual environment.

```sh
python3 -m pip install --require-hashes -r scripts/schema-requirements.txt
python3 scripts/check-schemas.py -v
```

The package checker can confirm a source ID exists without access to the original bytes. Verify the supplied file and pointer separately when importing. References, source fragments, extensions and expressions are untrusted data. Reject duplicate JSON members before constructing a typed object. Use the [bounded reader](../../core/src/main/java/org/openehr/bridge/JsonIO.java) for local documents.

## Generated data types

[TypeScript interfaces](../../contracts/typescript/contracts.ts), [Java records](../../contracts/java/org/openehr/bridge/contracts/Contracts.java) and [.NET records](../../contracts/dotnet/Contracts.g.cs) are generated projections of the same schemas. The [generator](../../scripts/generate-contracts.py) supports the closed shapes in this release. It leaves value ranges, patterns, array constraints, conditional requirements and referential checks to validation. TypeScript also represents constant values and enumerations as literal types. Java and .NET use strings for such codes. Validate before deserializing, including before relying on default primitive values.

Run the checks from the repository root. The compiler tests require Node, TypeScript 5.9.3 from the lockfile, JDK 21 and .NET SDK 10. Acquire dependencies once, then run [the local check](../../scripts/check-contracts.sh).

```sh
python3 scripts/generate-contracts.py --check
npm ci --prefix contracts/typescript --ignore-scripts --no-fund --no-audit
bash scripts/check-contracts.sh
```

The script reads pinned core dependencies from `.cache/m2` by default. Set `BRIDGE_M2` to a different verified Maven cache when needed. After a reviewed schema change, regenerate with `python3 scripts/generate-contracts.py` and inspect the diff. The tests compile each language and compare the fixture JSON trees. The [Jackson example](../../contracts/tests/RoundTrip.java) explicitly retains required null upper bounds while omitting absent optional fields. TypeScript checks fixture literals with strict optional properties before Node checks the parsed JSON trees. Tree equality allows changes in whitespace and property order. It demonstrates transport of the tested fields only.
