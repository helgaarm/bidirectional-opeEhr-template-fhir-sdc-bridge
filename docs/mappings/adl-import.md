# Reading standalone ADL definitions

The [reader](../../formats/java/AdlReader.java) imports a small family of standalone EVALUATION definitions. It reads the authored constraint tree and local terms. A form derived from an archetype still needs clinical review of the purpose, missingness, context and permitted answers. All examples use synthetic data.

| Reader | Admitted source | Evidence and limits |
| --- | --- | --- |
| `adl14` | [ADL 1.4](../../formats/adl/inspection.adl), explicit version, major-version identifier, concept and ontology | Source `at` codes and anonymous value nodes survive. An RM release is absent. A converted copy is checked against RM 1.1.0. |
| `adl2` | [ADL 2.0.6](../../formats/adl/inspection.adls), explicit RM 1.1.0, three-part version, optionally `generated` | English, Bokmål and Nynorsk terms in the example. Also reads both [Milestone 3 drafts](../../validation/archetype/). No specialisation, parent repository or template overlays. |
| `opt2` | Experimental [operational_template ADL text](../../formats/adl/inspection.opt), explicit ADL 2.0.6 and RM 1.1.0 | One standalone entry with no components, no overlays and no referenced archetypes. Diagnostic preview only. XML v1 follows the [OPT XML path](opt-import.md). |

## Try the synthetic inputs

Run from the project root with the [locked Java runtime](../../comparison/java/runtime.tsv), JDK 21, Python 3.12 and the project schema test dependencies. Set `BRIDGE_M2` and `COMPARISON_CACHE` to the prepared caches. Use `python3 scripts/formats.py prepare` once for missing dependencies.

```sh
python3 scripts/formats.py inspect adl14 formats/adl/inspection.adl
python3 scripts/formats.py inspect opt2 formats/adl/inspection.opt
python3 scripts/formats.py convert adl2 formats/adl/inspection.adls \
  --language nb --target 4.0.1 --mode extended --date 2026-12-18
python3 formats/adl/check.py
```

The optional second parser uses the locked TypeScript compiler, Node 24, GNU tar and the [Ehrtslib 0.24.0 archive](../../comparison/typescript/source.json). After acquisition the check is offline. It builds a fresh parser from the verified archive and compares the parsed definition with the reader output.

```sh
npm ci --prefix contracts/typescript --ignore-scripts --no-audit --no-fund
bash comparison/typescript/prepare.sh
python3 formats/adl/check.py --independent
```

## Executed results on 2026-12-18

The [synthetic suite](../../formats/adl/AdlTests.java) passed 287 checks. These include wrong RM classes, mixed document kinds, changed releases, duplicate node IDs, incorrect terms, inconsistent translation metadata, constrained values, prohibited dependencies, a slot, a proxy and invalid UTF-8. A legal DV_BOOLEAN → DV_TEXT change with the same label changed the resulting node type. The Bokmål draft returned the title “Utstyrskontroll”.

Ehrtslib matched 40 objects and 35 local labels across the five examples, including containment, RM classes, source node IDs and explicit bounds. Its 1.4 parser first normalized the language version, removed the concept section and expanded the major version, producing three notices. All three ADL2 archetypes had no warnings. Its OPT2 parser reported one component section warning. The definition comparison provides no evidence of component parsing or independent RM validation.

## Reading the graph

* The SHA-256 digest covers the original UTF-8 bytes, including comments and newlines. The reader admits up to 1 MiB, 1,024 clinical nodes, 24 containment edges in a path and 16 two-letter languages. The coordinator checks the package against the separate core. The importer creates an empty form and no bindings.
* The supported containment chain is EVALUATION.data → ITEM_TREE.items → optional nested CLUSTER.items → ELEMENT.value. The reader admits simple DV_BOOLEAN, DV_TEXT, DV_COUNT and DV_QUANTITY constraints. Downstream policy decides whether a type can become a question. Bare DV_QUANTITY supplies no units and stays in the graph. The shared projector withholds the question with `QUANTITY_WITHOUT_EXPLICIT_UNITS`.
* Local IDs are scoped to the exact source artefact. For example, `/data[at0001]/items[at0002]/value` has no value node identifier in the 1.4 input. The reader assigns a package ID for containment. It leaves the source `nodeId` absent. The corresponding ADL2 path is `/data[id2]/items[id3]/value[id4]`. This example establishes no mapping between those independent definitions.
* Each incoming edge retains object occurrences, attribute existence and collection cardinality separately. Explicit collection ordering is required. The synthetic 1.4 collection allows one or two items, with an optional Boolean and one mandatory comment. The ADL2 collection allows one to three items, with one mandatory Boolean and zero to two notes. The root occurrence is absent from these sources. No default is inserted into the graph.
* Labels come from local term definitions. Source language comes first, followed by sorted translations. Translation languages must match declarations and description details. Descriptions in the original language are retained. Translated descriptions, administrative metadata and annotations stay in the source evidence. All semantic states remain unresolved.
* An implicit incoming bound, prohibited object, unconstrained choice, extra attribute, default, tuple, unsupported datatype or additional value restriction can exclude a branch. An excluded value also excludes its ELEMENT. A valid unresolved slot blocks the whole projection. Refusals include unknown releases, mismatched document kinds, duplicate keys, inconsistent terms, failed RM validation, rules, external terminology sections and unresolved references. No expression runs, no dependency is fetched and parser errors are suppressed at the process boundary.

## Validation and maturity

Archie 3.13.0 parses each source. The reader requires an error-free and warning-free ArchetypeValidator result with a flattened object using Archie's reflection RM. The canonical graph comes from the original parse. ADL 1.4 uses a separate validation copy with Archie's description, multiplicity and node ID conversion routines. The full converter requires a BMM repository to remove RM defaults. The check avoids that step, retains explicit constraints and records the undeclared RM as a loss. It does not establish full ADL 1.4 conformance.

OPT2 is **development** in AM 2.3.0. Archie emits one ambiguity warning on the final `>` of `component_terminologies = <>`. The reader admits exactly that token position and empty section, verifies that the component map is empty, and reports `OPT2_EMPTY_MAP_AMBIGUITY`. Other parser diagnostics refuse input. Ehrtslib also flags the component section. Keep OPT2 experimental pending a published stable profile, nonempty component and terminology tests, and independent evidence of correct flattening. This path neither assembles templates nor verifies an author's flattening claim.

## Sources and licensing

Checked on 2026-12-18 UTC against the [recorded hashes](../research/evidence/openehr-sources.tsv). Published openEHR AM 2.3.0 [ADL 1.4 §§5.3 and 8](https://specifications.openehr.org/releases/AM/Release-2.3.0/ADL1.4.html) describes VCOC, local codes and ontology. [ADL2 §§4.3 and 7](https://specifications.openehr.org/releases/AM/Release-2.3.0/ADL2.html) covers counts, identifiers and language sections. [OPT2 §§2–5](https://specifications.openehr.org/releases/AM/Release-2.3.0/OPT2.html) describes raw and profiled operational templates. The version recorded for `opt2` is the ADL language version. No OPT2 XML, JSON or deployment profile is implied.

The examples are authored for this repository. See the [Java dependencies](../comparison/java.md) and [TypeScript evidence](../comparison/typescript.md) for licence and redistribution considerations. No third-party model or dependency is bundled.
