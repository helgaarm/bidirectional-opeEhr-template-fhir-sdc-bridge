# TypeScript comparison with Ehrtslib

Executed **2026-12-18 UTC** on Linux x64 with Node.js 24.22.3 and npm 11.19.1. This Milestone 1 experiment calls the library's OPT 1.4 XML reader and Web Template generator directly. The [shared oracle](../../comparison/fixtures/manifest.json), [recorded results](../../comparison/results/typescript.json) and [reproduction code](../../comparison/typescript/) are separate.

**Finding.** All seven valid inputs produced models matching all 29 selected source nodes, including attribute existence, container cardinality, occurrences and the applicable unit or code constraints. The native parser also accepted all **four invalid inputs** that reached it. The wrapper blocked the fifth invalid input, a DTD. Require independent XML, schema and semantic validation before relying on this reader. Keep the constraint model for mapping. A generated Web Template alone loses distinctions and can appear plausible even after a bad import.

The [security replay](../security/typescript-reader-update.md) runs fast-xml-parser 5.12.1 and verifies the actual ES module loaded. All per-case results reproduced apart from timing. The timing and memory figures below describe the [Milestone 1 run](https://github.com/helgaarm/bidirectional-opeEhr-template-fhir-sdc-bridge/blob/0038b74fb0364858ad98e4e394d8eaf59e0b0a88/comparison/results/typescript.json).

## Observations

| Cases | Native model | Web Template with `cdrProfile: 'ehrbase'` |
|---|---|---|
| 01 public temperature | Template ID, root type, root archetype, language, relevant term scope and local node IDs retained. Observation and event each 0..*, element 1..1. Event parent attribute existence 0..1 and cardinality 1..* are distinct. Quantity units `Cel` [0, 100) and `[degF]` [30, 200), precision 1 each. | Both per-unit lists and repeated event bounds preserved. The general magnitude validation shows only the first unit's range. Applying it globally would reject 120 °F even though the Fahrenheit branch permits it. |
| 02 synthetic | Single observation and event, a metre quantity [0, 10] at precision 2. | The event has no separate node in the selected WT branch. Its predicate remains in the leaf path. |
| 03 finite | Event occurrences 2..4, parent cardinality 1..*. | A distinct EVENT retains 2..4. |
| 04 units | `m` (0, 10] at precision 2 and `cm` [1, 950) at precision 0. | Unit entries retain both ranges, open ends and precision zero. Again the general magnitude metadata repeats the first unit. |
| 05 optional | Observation 0..*, element 0..1, quantity value 1..1 within that element. | Collapsed DV_QUANTITY uses the **element** bounds 0..1. The single WT bound cannot convey all three underlying constraints. |
| 06 codes | Local `CODE_PHRASE` constrained to `at0005` and `at0006`. | DV_CODED_TEXT leaf with the same local code list. No external terminology or clinical equivalence established. |
| 07 missing template ID | Accepted. The template identifier exposed through `archetype_id.value` falls back to the root archetype ID. | Generated with the substituted identifier. Never treat this fallback as a source template ID. |
| 08 wrong namespace, 09 malformed end tag | Both accepted. The XML mapper removes namespace prefixes and calls the parser without a separate well-formedness check. | Both produced normal-looking quantities. |
| 10 DTD | The fixture guard refused the declaration before invoking the library. Native status `not-run`. | No projection. Native entity behaviour remains untested. |
| 11 unknown `xsi:type` | Accepted as a generic `C_PRIMITIVE_OBJECT` with DV_QUANTITY RM type. Value occurrences and unit restrictions absent. | A DV_QUANTITY still appears, with no unit-specific constraints. Fail closed for unsupported constraints. |
| 12 missing optional description | Valid. Accepted with no description, indistinguishable on this property from case 02 where a description was supplied. | Quantity retained. |

**Identity and provenance.** Case 01's paired SDK Web Template version 2.3 uses `…/items[at0004]/value`. The generated WT reports version 1.0.0 and `…/items[at0004]`. Preserve exact paths and explicit associations between the element, value and presented field. Never strip predicates to establish identity across templates. All eleven calls produced the native concept metadata warning. The public OPT contains a UID and description, yet the measured model's `uid` and `description` were unset. The reader assigns `rm_release = "1.0.4"` in code. Retain source identifiers, metadata, version evidence and digests separately.

**Scope.** [The projection](../../comparison/typescript/projection.ts) visits native objects before generating the WT. AOM probe paths omit predicates only on the shared, unambiguous branches. WT evidence preserves the returned AQL paths. The script counts six ARCHETYPE_SLOT objects with one include each for case 01. No assertion semantics, slot filling, term binding accuracy, arbitrary cardinality overlays, non-singleton precision intervals or complete model reconstruction were verified. No Composition, FHIR conversion, rendering, FHIRPath runtime or persisted data was tested.

## Reproduction

Run from the repository root on Linux with Node 24, npm, curl, GNU tar, coreutils and the shared [fixture builder](../../scripts/comparison-fixtures.py) Python prerequisites. Use an empty dedicated cache outside the checkout. Acquisition uses the pins in [source.json](../../comparison/typescript/source.json), [package-lock.json](../../comparison/typescript/package-lock.json) and [fixture sources](../../comparison/fixtures/sources.lock.json).

```sh
export COMPARISON_CACHE="$(realpath -m ../bridge-comparison-cache)"
mkdir -p "$COMPARISON_CACHE"
python3 scripts/comparison-fixtures.py --fetch > "$COMPARISON_CACHE/fixtures.json"
bash comparison/typescript/prepare.sh
```

The builder downloads only missing pinned inputs. For a prepared cache, omit `--fetch`. An already populated npm cache also supports `npm_config_offline=true bash comparison/typescript/prepare.sh`. For the offline comparison and the recorded result check:

```sh
node --experimental-transform-types comparison/typescript/run.ts > "$COMPARISON_CACHE/typescript-run.json"
node comparison/typescript/check.mjs "$COMPARISON_CACHE/typescript-run.json"
node comparison/typescript/check.mjs
```

[The runner](../../comparison/typescript/run.ts) checks archive and package-lock digests, installed dependency versions, exact case inventory, regular files, the 1 MiB fixture limit, input SHA-256 and UTF-8. It blocks DTD/entity declarations and NULs. This guard is scoped to the pinned corpus. It intentionally permits the malformed controls to reach the native parser. The runner never reads expected outcomes to derive observations. The [offline checker](../../comparison/typescript/check.mjs) compares supplied positive probes and projected leaves, confirms wrapper refusal and **prints** native false acceptances as findings. A successful checker exit does not mean the parser rejected every invalid input. A repeat run matched the recorded fields excluding timing and memory.

For a separate integrity check, all 1,839 regular files in the archive matched the extracted bytes. In temporary copies of the fixture cache, adding a trailing byte to case 03 and introducing an extra OPT each caused a non-zero exit without emitting a report.

## Dependencies, limits and source evidence

* [Ehrtslib v0.24](https://github.com/ErikSundvall/ehrtslib/tree/3d75b280506523ce926076104754f9e2408a32c9), [Apache-2.0](https://github.com/ErikSundvall/ehrtslib/blob/3d75b280506523ce926076104754f9e2408a32c9/LICENSE), retrieved 2026-12-18. The [preparation script](../../comparison/typescript/prepare.sh) verifies archive SHA-256 `2e16fd6818d3743489b36bb76d9d3903383cda7cb85b2808b5bfd282707fed7f` before extraction. Keep the installed cache private and trusted. Recreate it from the pins if modified.
* Executed [parseOptXml](https://github.com/ErikSundvall/ehrtslib/blob/3d75b280506523ce926076104754f9e2408a32c9/parser/legacy/opt_xml_parser.ts), [the XML mapper](https://github.com/ErikSundvall/ehrtslib/blob/3d75b280506523ce926076104754f9e2408a32c9/parser/legacy/xml_aom_mapper.ts) and [buildWebTemplate](https://github.com/ErikSundvall/ehrtslib/blob/3d75b280506523ce926076104754f9e2408a32c9/serialization/simplified/web_template_builder.ts). The private npm manifest installs only the dependency tree required for these entry points. `fast-xml-parser` 5.12.1 and seven transitive packages all declare MIT. Versions, registry URLs and SHA-512 integrity values are in the lockfile. Installation disables lifecycle scripts. No third-party source archive, template or clinical terminology is bundled.
* The upstream package omits an explicit module type. Node warns about ESM detection and experimental type transformation. This was a runtime test without static type checking of the upstream library. Review these internal source imports and their runtime fields on any upgrade.
* Recorded `elapsedMs` covers the guard, parsing, measurement and WT generation after input reading, hashing and decoding. The Milestone 1 public case took 73.007 ms. Accepted synthetic cases took 1.904–4.237 ms. Node reported a process peak RSS of 106,500 KiB including imports and runtime. The first input was also the largest. This single-process run cannot rank production performance, memory per template or throughput.
