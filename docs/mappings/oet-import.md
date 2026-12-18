# OET 1.0.1 authoring templates

**A template without its archetype can be inspected, but projection is blocked.** The [reader](../../formats/oet/reader.py) implements one binding experiment. An explicit path in [inspection.oet](../../formats/oet/inspection.oet) makes the Boolean element in [inspection.adl](../../formats/adl/inspection.adl) mandatory. No terminology, instance context or clinical approval follows from the structural match.

## Evidence and dialect

The [ITS-XML 2.0.0 release](https://specifications.openehr.org/releases/ITS-XML/Release-2.0.0) of 2021-04-26 marks OET as trial. Its standalone [OET 1.0.1 CompositionTemplate.xsd](https://specifications.openehr.org/releases/ITS-XML/Release-2.0.0/components/OET/Release-1.0.1/CompositionTemplate.xsd) has no imports or includes. Retrieved 2026-12-18, its SHA-256 matched the [discovery ledger](../research/evidence/openehr-sources.tsv) entry `oet`, `9e7241723cb72a13e2ec88e77ff39dcce05426c466ae5c253ec44cd69fdf884a`. The root is `template` in `openEHR/v1/Template`, with `id`, `name`, optional `description` and a typed `definition`. An operational template in an OPT namespace fails this check.

The XSD specifies the vocabulary and types. It allows unresolvable paths and missing occurrence limits. It gives no complete algorithm for compiling editor output. In a local compatibility check on 2026-12-18, all four files under `test_data/oet14` in the [Ehrtslib 0.24.0 archive](../../comparison/typescript/source.json) failed this XSD. Examples of incompatibilities were `concept_name`, an incomplete description and `integrity_checks`. The reader rejects such files without deleting unknown information to force a match. The [Ehrtslib compiler](https://github.com/ErikSundvall/ehrtslib/blob/3d75b280506523ce926076104754f9e2408a32c9/parser/legacy/oet_compiler.ts) applies min/max to the matched object's occurrences. This informed the narrow experiment below. Its behaviour for missing bounds or unsupported paths does not authorize an interpretation here. No vendor editor or independent OET compiler has verified semantic equivalence.

The [licensing assessment](../research/licensing-analysis.md) identifies openEHR's separate terms for computable artefacts. The XSD lacks its own licence declaration. Download the pinned bytes to a local external cache for validation. Distribution remains subject to review. The [locked Python dependencies](../../scripts/schema-requirements.txt) include lxml 6.1.1, whose package declares BSD-3-Clause. The tested wheel reports libxml2 2.14.6. Check bundled library notices separately before redistribution. The Java archetype parser uses the [comparison dependency inventory](../../comparison/java/runtime.tsv). No XSD, upstream templates or parser binaries are included in this adapter. Both OET examples are project-authored synthetic data.

## Authoring inventory

| Source | Canonical representation and handling |
|---|---|
| Template identity | The original byte digest, OET version, namespace and template ID are recorded in `sources[0]`. The schema pin is in `dependencies`. Template names use language `und` because OET 1.0.1 does not declare their language. The draft package has its own lifecycle. Description XML stays separate. |
| Archetyped references | Each occurrence has its own clinical ID, RM class from the validated type, archetype ID, source locator, parent and order. The explicit `Context` element supplies the event context. Without binding these edges describe the authoring tree only. Duplicate names or archetype IDs remain distinct. |
| Editor constraints | Mapped references carry their attributes as JSON constructs in the unbound tree. A rule and its ordered children remain together in an XML construct. Paths, min/max, excluded nodes, nested template IDs, defaults, clones, names, null flavours, units, terminology queries and hidden fields remain reviewable. Source pointers use one-based sibling indexes within the OET namespace. |
| Conditions | `Conditional` and rule-level `conditionalNode` also produce inert expressions. No condition, query, URL, path expression or default is evaluated. Every unresolved reference and every unsupported rule blocks the entire projection. No lower or upper bound is inferred. |

The [nested example](../../formats/oet/constraints.oet) has six authoring nodes and two conditions. It includes a required hidden element and an exclusion on another branch. Neither can be resolved from an identical label. Construct hashes cover the normalized UTF-8 payload, which can differ from the original XML serialization. Keep original evidence for byte reconstruction.

## Binding one entry

The caller supplies one local ADL 1.4 file through `--dependency`. Only the bridge's [Java reader](../../formats/java/AdlReader.java) result from those bytes may reach the internal binding API. It must pass its parser, AOM and RM guards with no blocked or excluded nodes. Both source digests remain in the package. A matching major-version identifier cannot establish that these are the author's original dependency bytes. Review the actual revision and provenance. The bound package uses the ADL entry title and language. The original OET title stays available as an inert JSON construct with language `und`. The reader reports `OET_ENTRY_TITLE_FROM_DEPENDENCY` alongside the ADL metadata and undeclared RM release diagnostics.

1. Match the root EVALUATION and its exact archetype ID. Accept a single mandatory ITEM_TREE with distinct direct ELEMENT paths, explicit existence and collection cardinality, each element occurring 0..1 or 1..1 times.
2. Admit only empty `Rule` elements with an exact `/data[atNNNN]/items[atNNNN]` path, `min="1"` and `max="1"`. The definition can also have no rules. Reject duplicate targets, unknown paths, additional attributes, exclusions, missing limits, conditions and nested templates. Check the combined minimum and possible maximum against collection cardinality before applying any rule.
3. Copy the guarded ADL graph and attach the OET definition and matching rule pointers. Change only the matched object occurrences. In the example, `at0002` changes from 0..1 to 1..1, `at0003` remains 1..1, and collection cardinality remains ordered 1..2. The element's value bounds stay independent. Failure yields the blocked authoring inventory without partial changes.

This is an entry-level structural experiment. It does not compile a composition, resolve arbitrary slots, validate the author's dependency selection, infer FHIR behaviour, or supply a deployable OPT.

## Reproduce the checks

From the repository root use Python 3.12 with the locked schema dependencies and JDK 21. Set `COMPARISON_CACHE` to an absolute directory outside the checkout. The [CLI](../../scripts/formats.py) populates the pinned caches explicitly. The second command inspects the bound example offline.

```sh
python3 scripts/formats.py --cache "$COMPARISON_CACHE" prepare
python3 scripts/formats.py --cache "$COMPARISON_CACHE" inspect oet formats/oet/inspection.oet \
  --dependency formats/adl/inspection.adl
```

Run `python3 formats/oet/test_reader.py --cache "$COMPARISON_CACHE" -v` offline. The [tests](../../formats/oet/test_reader.py) include positive and negative XSD checks using lxml and a separate [JDK validator](../../formats/oet/SchemaProbe.java), canonical shape checks, Java ADL binding, ambiguous or conflicting constraints, schema tampering, DTDs, encodings and limits. The reader accepts UTF-8 only, rejects DTDs, processing instructions and external schema hints, and never fetches on input. It limits input and serialized results to 1 MiB each, depth to 32 elements and element count to 2,048. A successful XSD check establishes structural validity within the selected dialect. It cannot establish review, clinical safety or eligibility for projection.
