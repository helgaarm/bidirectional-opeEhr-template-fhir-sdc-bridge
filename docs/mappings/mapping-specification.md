# Generic mapping specification, draft 0.1.0

[Ten JSON rule records](../../mappings/generic/rules.json) illustrate the [feature matrix](feature-matrix.md). They are proposed review material. **No rule engine, production schema or rule schema validator is implemented.** The PoC hard-codes a narrower experiment and does not load this file. Matching rule IDs indicate overlap only. In particular the PoC quantity preview checks a literal unit locally and omits coded unit semantics and target constraints.

## Why use JSON records for review?

| Format | Appropriate role | Limit for this project |
|---|---|---|
| [JSON](https://www.rfc-editor.org/rfc/rfc8259.html) | Typed, portable records and examples consumable by Java, Node.js and .NET. Can later constrain them with [JSON Schema 2020-12](https://json-schema.org/draft/2020-12). | More verbose. Reject duplicate keys and preserve numeric precision. Schema shape alone cannot establish semantic equivalence. |
| [YAML 1.2.2](https://yaml.org/spec/1.2.2/) | Optional future authoring view with comments | Tags, aliases and implicit scalar typing complicate reproducibility. If introduced, require a bounded JSON-compatible subset, reject duplicate keys and compare the resulting typed data with the reviewed JSON. |
| [R4 ConceptMap](https://hl7.org/fhir/R4/conceptmap.html) | Curated, scoped code relationships with equivalence and dependencies | Directional. Reverse relationships require review. Does not represent group structure, clinical context or constraint transformations. |
| [R4 StructureMap](https://hl7.org/fhir/R4/structuremap.html) and [Mapping Language](https://hl7.org/fhir/R4/mapping-language.html) | Candidate for bounded instance transformations, potentially including non-FHIR named trees where the engine exposes the model | Requires mapping services, data access, type support where used and explicit reverse rules. Does not establish template authoring lineage, invertibility, terminology approval or renderer behaviour. |

Propose a JSON review record referencing separately governed ConceptMaps or StructureMaps where appropriate. Any executable language, formal schema or production registry requires later approval. [Evidence register](../research/evidence/mapping-standards.tsv) records the retrieved sources and dates.

## Record interpretation

| Field | Meaning |
|---|---|
| `formatVersion`, `id`, `version`, `approval`, `executable` | Draft layout version and immutable rule-set identity. Proposed records cannot authorize conversion. Rule identity is the set ID, version and rule ID together. |
| `scope`, `assumptions` | Inherited by every rule. RM 1.1.0 and AM 2.3.0 source concepts, base R4 4.0.1 target. The optional SDC 4.0.0 comparison uses a ballot dependency. It requires an explicit profile and full dependency lock before execution. |
| `source.construct`, `target.itemType`, `target.answerField` | Descriptive source selector and Q/QR destinations. A null answer field means no scalar answer. A null item type means metadata only. Reverse mapping starts from these targets plus the binding. |
| `classification.forward` and `.reverse` | Separate ratings for the named component under the [eight classes](feature-matrix.md#reading-a-row). Never a blanket rating for an entire resource. |
| `poc` | `subset` for partial overlap, `preview` for a lossy experiment or `none`. No full rule is claimed as implemented. |
| `preconditions`, `constraints`, `transform` | Preconditions are conjunctive. Constraints must remain true. Forward and reverse instructions are independent prose specifications, never evaluated as code. |
| `reversibility`, `losses` | State what can be recovered, the conditions and risks. A retained fragment may enable reconstruction only. |
| `extensions`, `extensionCatalog` | Rule-specific references to exact canonical URLs. Use only when the stated constraint applies and the locked package and receiver support it. GROUP_BOUNDS requires both extensions. DV_ORDINAL requires the SDC 4 scoring capability. |
| `validation`, `evidence` | Expected checks, not results. Evidence keys include the corresponding numbered rows in the mapping evidence register. |
| `examples.positive`, `examples.boundary` | Synthetic fragments and expected outcomes. Named fields such as childLinks summarize bindings. These are not standalone FHIR or RM documents. `reject` indicates an invalid input for the rule. `block` indicates insufficient proof or a missing capability. Neither allows unqualified output. |

## Applying a future binding

1. Identify source format, dialect, model ID, version and digest. Resolve all dependencies. Bind clinical nodes using scoped archetype IDs, node IDs, typed paths and containment. Bind form items by Q canonical, version, digest and linkId. At instance level include ancestor occurrences and answer identities. Never match solely on labels or position.
2. Select a unique approved rule per property and direction. An explicit reviewed binding specifies how rules compose, e.g. GROUP and GROUP_BOUNDS on one node. No implied priority from file order. Reject conflicting writers, missing mandatory inputs, ambiguous mappings or unknown versions. Require reviewer identity, rationale, evidence and date for clinical decisions.
3. For definitions, test admissible domains in both directions. For a mapping claimed equivalent, every allowed source instance must have a valid target and every permitted target must map back without violating the source. For an instance, compare actual values, identity, precision, missingness, context and provenance. Matching one answer cannot prove domain equality.
4. In strict mode stop on an unrepresented required constraint, unresolved clinical meaning, incompatible profile or unavailable required check. Extended mode records needed extensions, external dependencies, preserved-only fields and receiver obligations. Block unsafe use even if a preview is possible. For an independent Questionnaire, require approved archetype reuse or a reviewed draft. Omitted answers alone cannot select a model or establish null semantics.
5. Report rule/version, direction, source and target pointers, occurrence context, classification, failed conditions, losses, severity, preservation method and validation results. Keep patient values out of diagnostics. Validate syntax, RM/template constraints, Q and QR profiles, QR against its Q, terminology, behaviour and clinical meaning separately. Record validator versions, configuration and unavailable checks.
6. Test both directions with independently authored fixtures, invalid inputs and changed dependency versions. Compare structural, semantic, behavioural and presentation outcomes separately from original-byte reconstruction. Include a target-only test without companion metadata to expose dependencies.

For example, a known group with 2..4 occurrences needs both bounds enforced per parent. Removing either extension can still leave a syntactically valid Q. The reverse step must report the lost limit and block equivalence. Restoring the limit from an archived template only demonstrates source reconstruction.

The [linked model proposal](../specifications/canonical-model-proposal.md) describes where a future binding could live. [ADR 0002](../adr/0002-loss-and-validation.md) keeps these handling rules subject to owner review.
