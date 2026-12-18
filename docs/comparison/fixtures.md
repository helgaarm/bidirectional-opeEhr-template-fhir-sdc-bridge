# Shared OPT fixtures and independent checks

**Executed 2026-12-18 UTC.** All three language runners received the same twelve OPT files. Seven passed the published v1 XML schema, three failed it, one was malformed and the DOCTYPE policy blocked one before parsing. The independent XML checks confirmed all **29 targeted constraint nodes** across the seven schema-valid inputs. This establishes a baseline for the [comparison](../../comparison/README.md). It does not establish clinical approval, complete archetype consistency, application behaviour or a round trip.

## Reproduce the corpus

Use Python 3.10 or newer with lxml and curl. The recorded run used Python 3.12.14, lxml 6.1.1 and libxml2 2.14.6. Run from the repository root. The test command only needs the checked-in sources. The first fixture run downloads the seven public inputs listed in the [source lock](../../comparison/fixtures/sources.lock.json). All clinical models and schema files stay outside the repository.

```sh
export COMPARISON_CACHE=/workspace/bridge-comparison-cache
python3 comparison/fixtures/test_fixtures.py -v
python3 scripts/comparison-fixtures.py --fetch
python3 scripts/comparison-fixtures.py > "$COMPARISON_CACHE/replay.json"
cmp "$COMPARISON_CACHE/replay.json" comparison/fixtures/validation.json
```

For a different workspace, choose a writable, private external directory using `COMPARISON_CACHE` or `--cache DIR`. The [builder](../../scripts/comparison-fixtures.py) defaults to offline execution. Use `--fetch` only to fill missing cache entries. It admits fixed HTTPS locations, checks SHA-256 before use, refuses stale bytes or extra OPTs and leaves existing files intact. If a source, fixture or schema has changed, investigate the difference and use a fresh directory for a clean reproduction. No runner should rewrite the [manifest](../../comparison/fixtures/manifest.json) or receive a specially repaired copy of an input.

The resulting cache contains `inputs/` for the public OPT and Web Template, `v1/` for the schema closure and `cases/` for the twelve OPTs consumed by each runner. The [recorded report](../../comparison/fixtures/validation.json) includes the source-lock and manifest digests, per-case digests, XSD outcomes and the two pre-schema outcomes. Offline replay and a separate clean download produced identical reports here. Other lxml or libxml2 builds may change version strings and diagnostic labels. Inspect those differences before comparing the actual outcomes.

## Case inventory

| ID | What changes or is checked | Independent outcome |
|---|---|---|
| 01-temperature | Original public temperature model. Repeating observations and events, nested data, both units and different upper bounds. | XSD valid, four probes |
| 02-synthetic | New comparison document and observation. Baseline quantity in m, [0, 10], precision 2. | XSD valid, four probes |
| 03-finite | EVENT occurrences 2..4 on an attribute with existence 1..1 and cardinality 1..*. | XSD valid, four probes |
| 04-units | m (0, 10] with precision 2 and cm [1, 950) with precision 0. The differing ranges are intentional. | XSD valid, four probes |
| 05-optional | Optional repeating OBSERVATION 0..* and optional ELEMENT 0..1. The corresponding collection attributes allow absence. | XSD valid, four probes |
| 06-codes | Local CODE_PHRASE permits at0005 and at0006. The synthetic terms have no external mapping. | XSD valid, five probes |
| 07-missing-id | Required template_id omitted. | XSD invalid |
| 08-wrong-namespace | Wrong default namespace despite familiar element names. | XSD invalid |
| 09-malformed | Mismatched root end tag. | XML parse failed, XSD skipped |
| 10-doctype | DTD with an external entity referencing only the inert URN `urn:bridge:inert-sentinel`. No private file or live service is named. | Input guard blocked before XML, XSD and native parsing |
| 11-unknown-type | Unknown `xsi:type` on a constrained value. | XSD invalid |
| 12-no-description | Baseline shape with the optional description omitted. Distinguishes accepting XML from generating downstream metadata. | XSD valid, four probes |

Case 01 is used byte-for-byte. Cases 02–12 are generated from a new, deliberately small set of constraints. The synthetic identifiers, terms and limits are test data. They have no associated approved archetype library or clinical interpretation. None of the cases contains patient records.

## How to interpret the expected results

The checked-in manifest fixes independent expectations for each case. `expect.parse` is the desired admission decision for a guarded, schema-checked input. A library may parse XML without checking the schema. Keep its native outcome separate from the guard and from `expect.xsd`. For a pre-parser block the native result is `not-run`. The sentinel exercises that guard only. It provides no evidence of native DTD handling.

Each accepted case specifies template ID, root RM type and selected paths. The fixture builder checks the manually specified values against XML using lxml after schema validation. It consumes no candidate output. The language runners report what their libraries expose. Each probe distinguishes the following properties.

- `min` and `max` on each constrained object, representing occurrences. A maximum of −1 means unbounded.
- `existence` on the attribute leading to that object. A present collection also has its own `cardinality`.
- Unit-specific lower and upper values, inclusivity and exact decimal precision. The small examples use integral magnitude limits and singleton precision intervals.
- Local code list entries and node IDs when present. No inference is made from display text.

For example, the temperature ELEMENT at0004 occurs 1..1 in its constrained collection. Its parent items attribute has existence 0..1 and cardinality 1..*. The value attribute itself has existence 0..1, while a selected DV_QUANTITY object occurs 1..1. A collapsed display leaf that says “required” cannot convey all four constraints.

The short slash paths in the manifest are **fixture selectors**. Each selected step has exactly one matching child. The builder rejects ambiguity. These paths do not express a general openEHR path, and they cannot identify arbitrary repeated alternatives. The public case also checks the full predicate-bearing temperature path, template identifier, root type, both unit ranges and precision against the matching Web Template. This establishes a narrow correspondence without assuming the complete JSON was generated from those exact OPT bytes.

## Provenance, version choice and rights

- The [temperature OPT](https://github.com/ehrbase/openEHR_SDK/blob/53675f9390e9de8e2e3ea06bddf72dac54c28c91/test-data/src/main/resources/operationaltemplate/ehrbase_multi_occurrence.de.opt) and [Milestone 0 Web Template 2.3](https://github.com/ehrbase/openEHR_SDK/blob/53675f9390e9de8e2e3ea06bddf72dac54c28c91/test-data/src/main/resources/webtemplate/multi_occurrence.json) are pinned to EHRbase SDK commit `53675f9` of 2026-12-17. Both identify `ehrbase_multi_occurrence.de.v1`. The XML header reports Ocean Template Designer 2.8.94Beta. Its default namespace is `http://schemas.openehr.org/v1`. The [SDK notice](https://github.com/ehrbase/openEHR_SDK/blob/53675f9390e9de8e2e3ea06bddf72dac54c28c91/LICENSE.md) states Apache 2.0 for software. The OPT copyright field is empty and model attribution remains unresolved. See the [licensing review](../research/licensing-analysis.md).
- OPT 1.4 here denotes the ADL 1.4 operational template family. The matching published XSD is the [v1 Template.xsd](https://specifications.openehr.org/releases/ITS-XML/Release-1.0.2/components/ALL/Template.xsd) under [ITS-XML Release 1.0.2](https://specifications.openehr.org/releases/ITS-XML/Release-1.0.2), whose individual schema declares version 1.0.1. Its transitive includes are OpenehrProfile.xsd, Archetype.xsd, Resource.xsd and BaseTypes.xsd. A memory-only resolver restricts the schema to those pinned files. The newer [ITS-XML 2.0.0 AM 1.4 schema](https://specifications.openehr.org/releases/ITS-XML/Release-2.0.0/components/AM/Release-1.4/Template.xsd) targets a different namespace ending in v2. Rewriting the namespace would change the test.
- The five downloaded XSDs matched Git blob IDs in [Release-1.0.2v2, commit f7a9377](https://github.com/openEHR/specifications-ITS-XML/tree/f7a937778bf9ea43b01b0f9d8a616e47f35017c1/components/ALL), whose [repository licence](https://github.com/openEHR/specifications-ITS-XML/blob/f7a937778bf9ea43b01b0f9d8a616e47f35017c1/LICENSE) is Apache 2.0. Schema and specification text rights are distinct. The source lock records exact URLs, SHA-256 values and retrieval date. The project distributes no copy of these XSDs or the public clinical models here.
