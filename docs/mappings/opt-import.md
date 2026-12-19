# Reading OPT XML v1 before form projection

[OptReader](../../formats/java/OptReader.java) reads the constrained object graph of an operational template in the ADL 1.4 family. The input must have a `template` root in `http://schemas.openehr.org/v1`. The format declaration `openEHR-OPT`, version `XML-v1`, identifies that representation. It leaves the RM release and versions of referenced terminologies unspecified. The reader uses the typed OPT bindings directly. This keeps the source constraints visible before any form or Web Template simplification.

The [published ITS-XML 1.0.2 Template.xsd](https://specifications.openehr.org/releases/ITS-XML/Release-1.0.2/components/ALL/Template.xsd) bears the internal version 1.0.1. The [source lock](../../comparison/fixtures/sources.lock.json) records the five schema URLs, retrieval on 2026-12-18 and digests. See [AOM 1.4 §§4.3.2–6](https://specifications.openehr.org/releases/AM/Release-2.3.0/AOM1.4.html), [ADL 1.4 §§5.3.6 and 8.8.2](https://specifications.openehr.org/releases/AM/Release-2.3.0/ADL1.4.html) and the [source register](../research/evidence/openehr-sources.tsv). Never rewrite a v2 namespace to force a v1 parse.

## What the graph keeps

The [canonical model](../specifications/canonical-model-v1.md) starts with no form items or bindings. The coordinator can subsequently propose a form. All concepts and terminology assertions remain unresolved. A retained field carries no clinical approval.

| Input | Canonical representation and limits |
|---|---|
| Original bytes, template ID and concept | SHA-256 includes the UTF-8 BOM if present. The outer template ID supplies `sources[0].artifactId`. The declared language and concept supply the package title. The document UID and component template IDs are separate metadata constructs with XML locators. |
| Definition and nested objects | One node per constrained object in XML preorder. `id` is an import-local key. `parentId`, zero-based sibling `order`, RM class, incoming attribute, source `nodeId` when nonempty and archetype-root `archetypeId` remain distinct. |
| Locations | `sourceRefs[0]` is an exact `xml-path` within the v1 namespace. Repeated elements have one-based indexes, for example `/template/definition/attributes[1]/children[1]`. The separate clinical `path` begins at `/` and uses attribute names with archetype-root or node-ID predicates where present. A sole unnamed data value ends in `/value`. These paths are inert. |
| Incoming C_ATTRIBUTE | Each member carries the shared `existence`. A C_MULTIPLE_ATTRIBUTE also supplies collection `cardinality`, `ordered` and `unique`. Sibling counts cannot be added to recover that cardinality. |
| C_OBJECT | `occurrences` belongs to this specific constraint. The reader requires nonnegative inclusive finite counts, with an explicit unbounded upper represented by JSON null. A zero maximum prohibits projection. No arbitrary defaults fill missing or inconsistent endpoints. |
| Local terms | At-codes resolve inside the current archetype dictionary. Inline text belongs to the declared language. Matching flat ontology and component ontology entries can add translated labels with exact XML pointers. The primary description is retained when it fits. Unused terms, other dictionary items and additional descriptions stay in source evidence. |
| Term bindings and codes | Referenced node bindings keep their source identifiers as unresolved mappings with unknown equivalence. Local CODE_PHRASE options on `DV_CODED_TEXT/defining_code` keep archetype scope, code, language and display as answer terms. An assumed local code that is present in the list remains an assumed literal. It cannot supply an initial answer. External terminology names provide no basis for choosing a FHIR system URI. |
| C_DV_QUANTITY | Each distinct unit symbol retains its own magnitude endpoints, inclusivity and optional precision interval. A property code stays a separate concept assertion. The reader takes the XML character data for real bounds before binary floating-point conversion and compares plain decimal strings with BigDecimal. A source value such as `-0.0100` keeps its scale. This preserves the lexical constraint without claiming exact agreement with every consumer of xs:float. No unit conversion is attempted. |

## What can proceed to projection

The default hierarchy begins at one COMPOSITION. Its content can include SECTION, OBSERVATION and EVALUATION. Observation data goes through HISTORY and EVENT, POINT_EVENT or INTERVAL_EVENT. Evaluation or event data goes through ITEM_TREE, optionally nested CLUSTERs and an ELEMENT with one value. The reader permits type-only DV_BOOLEAN, DV_TEXT and DV_COUNT, a constrained DV_QUANTITY, and DV_CODED_TEXT with local code options. Form conversion applies further checks.

An explicit [review option](../adr/0015-opt-review.md) adds singleton OBSERVATION roots, scoped ACTION descriptions, fixed name presentation and review of named sibling clusters. It retains four-digit versions on matching terminology identifiers. See [the per-template evidence](../research/norwegian-ckm.md#opt-in-review-results). Template differentials block both policies.

For seven pinned Norwegian definitions only, a [separate offline assessment](../adr/0016-ckm-review-package.md) compares original warnings with six derived R4 review copies. The clinical chemistry report traces all eight differentials and possible competing locations. Neither policy imports these local dictionaries as clinical mappings or applies the source defaults.

The current projection subset uses the declared ISO_639-1 language and expects openEHR-EHR archetype identifiers whose RM class agrees with the constrained root. Each supported archetype root starts at `at0000`. Other specializations require review.

The reader records diagnostic codes and source locations without copying source values into losses. It excludes unsafe branches and their descendants. An unsafe value or defining code also withholds the owning ELEMENT. Examples include the following.

- Duplicate paths, alternate children of a single attribute, unresolved labels, conflicting dictionaries and obvious contradictions between collection and member counts.
- Context, category, state, protocol, unresolved slots, primitive constraints and unsupported RM roles. Slot assertions and patterns are never evaluated.
- Open or external code sets, unsupported defaults, assumed answers and unsupported additional value constraints. An unrestricted quantity, ambiguous unit list, exponent, non-finite magnitude or contradictory range cannot become an unrestricted answer.
- Template differential constraints block the whole proposal. View settings, annotations and resource history remain source evidence with review losses. Reviewers must inspect the original evidence for presentation and workflow requirements.

These checks cover a restricted grammar. They do not establish full RM legality, slot resolution, effective archetype inheritance, clinical equivalence or form behaviour. Read [the WT comparison](web-template-r4.md) for the distinction between required storage and required answers.

## Example and independent checks

The [pinned public fixture](../comparison/fixtures.md) has **32 constraint objects**. Only seven remain eligible along the temperature branch. The other 25 remain available for inspection. The enclosing items attribute can be absent, its cardinality when present is `1..*`, the ELEMENT occurs `1..1`, and its value attribute can be absent even though the quantity object occurs `1..1`. A single required flag cannot express this combination. The outer template ID contains `occurrence` and the inner definition ID contains `occurence`. Both are retained and the discrepancy produces `OPT_COMPONENT_TEMPLATE_ID`. Neither spelling selects a language.

The [focused checks](../../formats/opt/test_reader.py) use the [manifest](../../comparison/fixtures/manifest.json) for 29 independent node probes in seven accepted inputs, including a missing optional description. They also exercise five refused fixtures, mutations and readback of the [three synthetic OPT drafts](../../validation/reverse/). The tests compare source locations, identifiers, bounds, labels, scoped codes and units. The [draft exporter](draft-opt.md) supplied no unit restriction for one quantity. Its object and owning ELEMENT remain in the graph but cannot supply a draft question. Re-reading these OPTs measures selected graph properties only. It cannot recover facts lost before the OPT was written.

Run from the repository root with Java 21 including the compiler module, Python 3.12, lxml and the external caches from the [pinned setup](../../validation/reverse/README.md). The first command below adds the locked public fixture and builds the comparison cases. With both caches prepared the second runs offline.

```sh
python3 scripts/comparison-fixtures.py --fetch
python3 formats/opt/test_reader.py -v
```

For an end-to-end example, inspect the [case with finite event occurrences](../../comparison/fixtures/manifest.json) and request a review draft through the [coordinator](../../scripts/formats.py).

```sh
work=$(mktemp -d)
source_file="$COMPARISON_CACHE/cases/03-finite.opt"
python3 scripts/formats.py inspect opt14 "$source_file" > "$work/clinical.json"
python3 scripts/formats.py convert opt14 "$source_file" --target 4.0.1 --mode extended \
  --date 2026-12-18 > "$work/review.json"
python3 scripts/formats.py verify opt14 "$source_file" "$work/review.json"
```

Follow the EVENT in `canonical.clinical.nodes`. Its occurrences are `2..4`, existence `1..1` and cardinality `1..*`. Compare the four items in `canonical.form.items` with the proposed Questionnaire, loss report and [draft projection policy](../../mappings/openehr/definition-forms.json). Strict mode withholds the Questionnaire.

The tests use `COMPARISON_CACHE` for fixtures, schemas and the [77-JAR runtime](../../comparison/java/runtime.tsv), and `BRIDGE_M2` for [core dependencies](../../core/dependencies.sha256). The caller checks the pinned XSD closure independently. The isolated JVM receives at most 1 MiB of strict UTF-8. A namespace-aware JDK parser refuses DTDs and NUL, disables XInclude and external resource access and limits XML depth to 96. EHRbase SDK 2.37.0 OPT bindings and XMLBeans 3.1.0 parse and validate the resulting DOM. Invalid inputs and exceeded budgets return process status 2 without parser messages or graph output. Reader budgets include 512 clinical nodes, 4,096 labels, 4,096 terms, 2,048 loss entries, 256 units per quantity and a 1 MiB compact output. Keep clinical models in the external cache under the [licensing guidance](../research/licensing-analysis.md). Use synthetic data only.
