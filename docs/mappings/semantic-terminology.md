# Question codes and directional ConceptMap evidence

The [equipment Questionnaire](../../mappings/openehr/reuse-demo-questionnaire.json) asks whether equipment was checked. Its first question carries code `at0002` in the synthetic `bridge-review` system, version `v1`. The [catalogue](../../examples/semantic/catalog.json) assigns `inspected` in the `equipment` system, version `1.0.0`, to one exact template path. The [draft R4 ConceptMap](../../examples/semantic/concept-map.json) asserts that these concepts are equivalent in that direction.

That assertion can support a **proposal for human review**. The catalogue binding, code definitions, template constraints and intended use still need independent review. A local openEHR node identifier such as `at0002` alone supplies no terminology binding. The bridge never derives one from path text, question wording, answer choices, displays or synonyms.

## Reproduce a comparison

[SemanticBridge](../../core/src/main/java/org/openehr/bridge/SemanticBridge.java) compares each question concept with the catalogue concept attached to a candidate path. To inspect the terminology step alone, use the [Java helper](../../core/src/main/java/org/openehr/bridge/SemanticTerminology.java) with these repository files.

```java
var form = JsonIO.parse(JsonIO.read(Path.of("mappings/openehr/reuse-demo-questionnaire.json")));
var catalog = JsonIO.parse(JsonIO.read(Path.of("examples/semantic/catalog.json")));
var terms = SemanticTerminology.parse(JsonIO.read(Path.of("examples/semantic/concept-map.json")));
var evidence = terms.evidence(form.at("/item/0/item/0/code/0"),
        catalog.at("/templates/0/bindings/0/concept"));
```

The first result has `kind=equivalent`, `reason=DIRECT_EQUIVALENCE` and `provenance.pointer=/group/0/element/0/target/0`. The second row maps `at0003` to `comment`. Reversing the inputs yields `unresolved`. Supplying `null` to `parse` disables map evidence and leaves exact identity available. The helper assumes the caller already checked the source item, path and file identities. Use the [complete discovery and review workflow](../adr/0011-semantic-review.md) to check those constraints.

## Reading the evidence

Each comparison returns a `kind`, a machine-readable `reason`, `direction=source-to-target` and `trust=untrusted`. Each valid side contributes an exact `system`, `version` and `code`. Comparison is case-sensitive with no URI normalization, version fallback or whitespace repair. A map lookup uses the entire source triple and the target system **and version**. It gathers all claims in that scope across groups before checking the requested target code.

| Kind | Meaning | Can support a proposal? |
| --- | --- | --- |
| `identity` | Both complete triples match exactly and there is no scoped map row. | Yes |
| `equivalent` | Exactly one unconditional `equal` or `equivalent` assertion names the requested target. An explicit row can connect different versions. | Yes |
| `related` | The sole assertion is `relatedto`, `wider`, `subsumes`, `narrower`, `specializes` or `inexact`. The relation describes the target relative to the source. | No |
| `ambiguous` | Multiple claims in the same scope, including duplicate rows, competing codes or repeated elements. Input order cannot break a tie. | No |
| `conflict` | An applicable `disjoint` or `unmatched` assertion, a contradictory positive and negative pair, or a different mapped code where identical triples were requested. | No |
| `unresolved` | Missing or malformed coding, missing evidence, version mismatch, different target, incomplete element or unassessed dependency or product. | No |

A scoped row takes precedence over bare identity. A conditional claim cannot establish equivalence even if both codes look identical. The helper never evaluates a dependency or emits additional products. It carries `dependsOn` and `product` flags for inspection. A missing element target remains visible as incomplete evidence. Combining it with another row in that scope still blocks selection.

A matching scope includes `provenance` with the FHIR release, map URL, business version, publication status, optional experimental flag and SHA-256 of the exact input bytes. A single row has a JSON Pointer into those bytes and retains its stated `equivalence` and `mappedCode` when present. For multiple rows, `alternatives` carries those details per pointer. Compare `kind` before interpreting a relation. A row for a different code can still say `equivalent` about **its own** target. Displays, comments and dependency values remain in the original file. Keep that file with the discovery and review evidence.

## Supported R4 subset

These are local restrictions for a synthetic, offline review. A valid R4 resource can fall outside the subset. The parser rejects an unsupported map as a whole with a fixed diagnostic. A missing or unsupported input coding instead leaves its pair unresolved.

| Input | Accepted shape and limits |
| --- | --- |
| Document | UTF-8 JSON through [JsonIO](../../core/src/main/java/org/openehr/bridge/JsonIO.java), at most 256 KiB and 48 nesting levels. Duplicate keys, invalid Unicode and trailing tokens fail. |
| Resource | `resourceType=ConceptMap`, `url`, `version`, `status` of `draft` or `active` and 1–32 groups. Optional `name` up to 255 characters and Boolean `experimental`. |
| Group | `source`, `sourceVersion`, `target`, `targetVersion` and at least one `element`. At most 256 elements across all groups. |
| Element | Required `code` and optional `display` and `target` array. At most 16 claims per scope, counting incomplete elements. |
| Target | Required R4 `equivalence`. Require `code` except for `unmatched`, where it must be absent. Optional `display` and `comment` up to 2,048 characters each. R4 `cmd-1` requires a comment for `narrower` and `inexact`. |
| Dependencies and products | Optional `dependsOn` and `product` arrays of at most 16 entries each. Require `property` URI and `value` up to 1,024 characters. Optional `system` URI and `display`. |
| Compared coding | Exactly `system`, `version`, `code` and optional `display`. Versions use up to 96 ASCII letters, digits, dots, underscores, plus signs or hyphens, starting with a letter or digit. Codes use up to 256 characters with only single internal spaces as whitespace. |
| Identifiers and text | HTTP or HTTPS with a host, or a URN, up to 1,024 characters. Lowercase schemes only. No user information, query or fragment. Text is nonblank and excludes controls and formatting characters. Displays allow up to 2,048 characters. Lengths use Java UTF-16 units. |

All supplied arrays must be nonempty. Unlisted fields fail, including extensions, primitive metadata, scope value sets, R5 `relationship`, `noMap` and `group.unmapped` defaults. No URL is fetched. There is no inverse search, map chaining, terminology server, membership check, value set expansion, answer translation or licensed clinical crosswalk. Keep identifiers and evidence private, treat all text as untrusted data and review terminology rights separately. A digest enables replay and cannot authenticate a publisher or authorize use.

## Published evidence and checks

Retrieved the following HL7 FHIR R4 4.0.1 Trial Use pages on 2026-12-18.

| Source | Evidence | SHA-256 of retrieved HTML |
| --- | --- | --- |
| [ConceptMap §4.10.1](https://hl7.org/fhir/R4/conceptmap.html) | Business context, direction, multiple targets and incomplete maps | `ff7c5391318de29f5913e5d45b7eabe1062d8510cf447859c6c217efbb955ed6` |
| [Element definitions](https://hl7.org/fhir/R4/conceptmap-definitions.html) | Group versions, ignored displays, modifier equivalence, `cmd-1`, dependencies, products and defaults | `ff85716d670eb46c89a183b20206369c76231fa53a0aaeaf4d36d47d8861d27b` |
| [ConceptMapEquivalence](https://hl7.org/fhir/R4/codesystem-concept-map-equivalence.html) | Ten R4 codes, including distinct negative assertions | `1460fe5a7c1b602996e1af1646c19a76c975ab678ad7a2b873f3f4ad0e26aac7` |

The [Java tests](../../core/src/test/java/org/openehr/bridge/SemanticTerminologyTests.java) exercise both equipment rows, replay, malformed inputs, scope changes, duplicate claims, dependencies and limits. The [independent HL7 checks](../research/semantic-fhir-validation.md) also accepted two changes to the map. Switching the first relation to `wider` yields `related` here. Switching the source version to `v2` yields `unresolved` for the `v1` questions. The validator lacked the synthetic code systems. Clinical applicability and code membership remain unverified.
