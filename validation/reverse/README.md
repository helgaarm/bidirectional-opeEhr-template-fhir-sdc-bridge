# Independent checks for draft OPT XML v1

On 2026-12-18, all three synthetic drafts passed the published XML schema and explicit XMLBeans validation. The EHRbase SDK projected each draft to Web Template 2.3. The [recorded run](evidence.json) includes the XML and Web Template digests, tool versions, lock digests and twelve negative controls. **These drafts have no clinical approval.** The checks establish selected structure and parser behaviour. Entry choice, clinical meaning, authoring validity, terminology, runtime behaviour and deployment to a CDR remain unresolved.

| Synthetic source | XML constraint objects | Modelled nodes in SDK output | Additional SDK nodes |
|---|---:|---:|---:|
| [Medication intake](../../examples/reverse/inputs/medication-intake.json) | 13 | 8 | 10 |
| [Intake with constraints](../../examples/reverse/inputs/intake-constraints.json) | 11 | 7 | 10 |
| [Simple forward output](../../examples/conversion/generated-simple.json), Questionnaire only | 9 | 6 | 10 |

The constrained fixture retains five of twelve source items. It omits a required coded question. The unconstrained quantity has a decimal magnitude and free-text unit in the SDK output. It lacks the unit list and numeric limits required for the guarded forward quantity adapter. See [draft modelling consequences](../../docs/mappings/draft-opt.md).

## Verify release files from the openEHR repository

The public specification server timed out during the Norwegian CKM follow-up. For CI we verified the same nine schema files from the official [ITS-XML 1.0.2 revision](https://github.com/openEHR/specifications-ITS-XML/tree/f7a937778bf9ea43b01b0f9d8a616e47f35017c1/components/ALL) and [OET 1.0.1 in ITS-XML 2.0.0](https://github.com/openEHR/specifications-ITS-XML/tree/de8b37ba6c9a5e126623a063cafba3b58ebf1107/components/OET/Release-1.0.1). All SHA-256 digests matched the [existing review](../readiness/rights/models/evidence.json) on 18 December 2026. Redistribution remains blocked.

The [optional setup](../../scripts/prepare-xml-cache.py) uses curl and Python 3.12. Choose exactly one scope in a new absolute directory outside the checkout. `opt` fetches the five OPT schemas, `formats` adds the OET schema and `instances` adds the three Composition schemas. The existing readers check all hashes again. Changed bytes fail the run. Only these fixed paths at raw.githubusercontent.com are requested. No model, user-provided URL or redirect selects a download.

```sh
export COMPARISON_CACHE="$(mktemp -d)/schemas"
python3 -IB scripts/prepare-xml-cache.py formats
python3 -IB validation/reverse/test_xml_cache.py -v
```

Keep this variable set for the subsequent acquisition steps. Skip the first export below when using this option.

## Reproduce the run

Use Linux, Python 3.12, a JDK 21 with the compiler module and curl. Run from the repository root. Keep both caches in trusted directories. Acquisition uses the [pinned Python dependencies](../../scripts/schema-requirements.txt), [core lock](../../core/dependencies.sha256), [five published schemas](../../comparison/fixtures/sources.lock.json) and the [77-JAR comparison lock](../../comparison/java/runtime.tsv). Only acquisition requires the network. Existing verified caches may be reused.

```sh
export COMPARISON_CACHE=$(mktemp -d)
export BRIDGE_M2="$COMPARISON_CACHE/core-m2"
python3 -m pip install --only-binary=:all: --require-hashes -r scripts/schema-requirements.txt
python3 scripts/core.py --m2 "$BRIDGE_M2" --fetch build
python3 scripts/validate-reverse-opt.py --fetch-only
```

The fixture run uses the two saved envelopes and a fresh reverse conversion of the compact, UTF-8 Questionnaire from the simple forward output. The script recomputes fixture source hashes and checks the canonical hash, template identity and exact reviewed XML digest before parsing each OPT. Any changed fixture needs review before updating the XML pins in [the runner](../../scripts/validate-reverse-opt.py). The separate source replay below checks the complete conversion envelope.

```sh
work=$(mktemp -d)
python3 - "$work/form.json" <<'PY'
import json, pathlib, sys
q = json.loads(pathlib.Path("examples/conversion/generated-simple.json").read_bytes())["questionnaire"]
pathlib.Path(sys.argv[1]).write_bytes(json.dumps(q, ensure_ascii=False, separators=(",", ":")).encode())
PY
python3 scripts/core.py --m2 "$BRIDGE_M2" reverse "$work/form.json" extended 2026-12-18 > "$work/forward.json"
python3 scripts/validate-reverse-opt.py --wt-dir "$work/wt" \
  examples/reverse/generated-intake.json examples/reverse/generated-complex.json \
  "$work/forward.json" > "$work/evidence.json"
python3 validation/reverse/test_refusal.py -v
```

Compare `$work/evidence.json` with [the recorded run](evidence.json). JVM build strings can differ. Repeated local runs with the recorded versions produced identical evidence and Web Template digests. The optional `--wt-dir` must be new. The runner creates files exclusively, with the same distinct lowercase JSON names as the synthetic inputs. It writes them only after every case and control passes.

## Check one local bridge result

For an extended review draft, provide both original files. The bridge recompiles in an isolated directory with its own seven locked JARs. It verifies the exact source bytes and replays the complete envelope against private snapshots before XML validation. Only a replayed OPT can proceed. The command checks XSD, XMLBeans, SDK projection, template ID, root RM class and root archetype identity. It reports `independentGraphCheck: not-run` because the fixture-specific expectations do not apply in this mode. Web Template export is disabled here.

```sh
python3 scripts/validate-reverse-opt.py --m2 "$BRIDGE_M2" \
  --source examples/reverse/inputs/medication-intake.json examples/reverse/generated-intake.json
```

Use only synthetic input. The runner accepts bounded regular local JSON files and never accepts a raw XML path. It captures parser output and withholds labels, paths and exception details. The [refusal tests](test_refusal.py) cover changed source bytes, altered XML with a recalculated hash, symlinks, duplicate keys, malformed UTF-8, unsafe export and accidental overwrite.

## What was tested

1. **Schema.** The [published ITS-XML 1.0.2 Template.xsd](https://specifications.openehr.org/releases/ITS-XML/Release-1.0.2/components/ALL/Template.xsd) targets `http://schemas.openehr.org/v1` and declares version 1.0.1. Its four includes resolve solely from verified bytes in memory. See the [2026-12-18 retrieval record](../../docs/comparison/fixtures.md). XML input cannot select the schema. Both wrappers block the DOCTYPE token and NUL before parsing. The parsers disable external DTD loading and entity resolution.
2. **Source and storage graph.** For the three fixtures, [the independent Python check](graph.py) reads source questions directly, with explicit retention choices for the constrained fixture. It compares order, ancestry, paths, identifiers, RM types, value shape, required and repeated counts, existence, collection cardinality, labels and scoped term lists against both canonical nodes and XML. It also checks the draft markings and six unresolved canonical context requirements. It never executes expressions or uses preserved Questionnaire payloads.
3. **Independent reader.** [The Java probe](ValidateOpt.java) uses the [EHRbase SDK 2.37.0 comparison runtime](../../docs/comparison/java.md). XMLBeans 3.1.0 must parse the XML and return true from `TemplateDocument.validate()` before `OPTParser.parse` and the SDK's `Filter` run. The SDK collapses ITEM_TREE and ELEMENT. Values take their owning ELEMENT's label, code and occurrences. The serializer emits the SDK's empty root AQL path explicitly for the forward adapter. The fixture check compares all modelled nodes and separately checks the ten additional subject, language, encoding, composer, context, category and territory nodes. Their presence supplies no clinical context values.
4. **Controls.** The runner mutates the first accepted fixture in memory, past the positive digest guard. Both wrappers block an inert DTD. The XSD rejects missing template ID and wrong namespace. XMLBeans detects the missing ID during validation and rejects the namespace at parse time. Nine changes still satisfy XSD. The graph check must independently reject the wrong template and archetype identities, altered occurrences, existence, cardinality and ordering, duplicate term codes, duplicate term text entries and a changed label. A failure at an unexpected stage fails the run.

The independent XML reader and projection SDK share a runtime. The bridge core runs separately. Matching parser outputs cannot demonstrate full RM consistency, behavioural equivalence, independent clinical modelling or standards conformance beyond the stated checks.
