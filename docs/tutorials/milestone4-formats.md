# Milestone 4 · Convert a clinical definition and review what changed

Use local, synthetic definitions. Start with [an OET rule](../../formats/oet/inspection.oet) that makes “Seal intact” mandatory in [one ADL 1.4 entry](../../formats/adl/inspection.adl). The two original files, the constrained clinical graph, the proposed form and the mapping ledger are separate parts of the [example result](../../examples/formats/inspection-result.json). No patient record is needed.

## Prepare once

Use Linux x86-64, JDK 21, Python 3.12, curl and a private external cache. The wheel hashes are platform-specific. Run in a fresh virtual environment from the project root. Acquisition requires HTTPS to the pinned sources.

```sh
umask 077
export COMPARISON_CACHE="$(mktemp -d)"
export POC_CACHE="$(mktemp -d)"
export BRIDGE_M2="$PWD/.cache/m2"
work="$(mktemp -d)"
python3 -m pip --isolated install --only-binary=:all: --require-hashes -r scripts/schema-requirements.txt
python3 scripts/formats.py prepare
```

Keep those environment variables for the commands below. The SDK and schemas stay in `COMPARISON_CACHE` outside the checkout. The core and its seven runtime JARs use a separate classpath. Conversion runs without downloading dependencies or following references.

## Inspect, bind and convert

```sh
oet=formats/oet/inspection.oet
adl=formats/adl/inspection.adl
python3 scripts/formats.py inspect oet "$oet" > "$work/authoring.json"
python3 scripts/formats.py inspect adl14 "$adl" > "$work/entry.json"
python3 scripts/formats.py convert oet "$oet" --dependency "$adl" \
  --target 4.3.0 --mode extended --date 2026-12-18 > "$work/draft.json"
python3 scripts/formats.py verify oet "$oet" "$work/draft.json" --dependency "$adl"
python3 scripts/formats.py explain oet "$oet" "$work/draft.json" --dependency "$adl"
python3 scripts/formats.py export oet "$oet" "$work/draft.json" --dependency "$adl" > "$work/form.json"
cmp "$work/form.json" examples/formats/generated/bound.json
```

The unbound authoring tree has no resolved values. Conversion without `--dependency` exits 3 with a blocked report. With the exact matching entry, one element changes from 0..1 to 1..1. The other remains mandatory. The [review](../../examples/formats/inspection-review.md) shows how five of six clinical nodes contribute to three items. The ITEM_TREE stays in the clinical graph. The entry title supplies the form title because the OET title has no declared language. Check the dependency revision with the author before reuse.

`inspect` returns clinical structure, source references, diagnostics and exclusions. `convert` produces the [definition result contract](../../schemas/definition-result.schema.json) with evidence, canonical model, manifest, report and an optional draft. Read `report.losses` alongside `manifest.nodes`. One answer can bind several nodes. Structural coverage counts contributing nodes. Semantic coverage remains unassessed. The embedded target validation field stays `not-run` because external checks are separate files. `verify`, `explain` and `export` all replay the source, dependency and declared options. Replacing the dependency with a different revision invalidates verification.

For `scripts/formats.py`, exit 0 means the requested output was produced. A blocked conversion emits JSON and exits 3. Invalid inputs, unavailable caches, failed replay and exporting a blocked result exit 1 with a generic refusal. A blocked report can still be explained. Strict mode blocks these projections because clinical equivalence remains unproved. Extended mode can omit mandatory information with an explicit loss. Never use a standalone draft to collect clinical data.

The optional [OPT review](../../validation/norway/README.md#replay-the-opt-review) accepts `convert opt14 --opt-review` for R4 4.0.1 in the source language. Use it for offline structural inspection of standalone observations, action descriptions and explicitly named clusters. It keeps separate policy and link identities. The default examples below retain their original policy. See [ADR 0015](../adr/0015-opt-review.md) for review restrictions.

## Select the source representation

| Reader | Supported input and limits |
|---|---|
| `opt14` | [OPT XML v1](../mappings/opt-import.md) under the pinned ITS-XML 1.0.2 schema closure. No authoring history recovery. |
| `adl14` | [Standalone ADL 1.4](../mappings/adl-import.md) EVALUATION. A converted copy undergoes RM 1.1.0 checks. |
| `adl2` | [ADL 2.0.6](../mappings/adl-import.md) EVALUATION with RM 1.1.0 and local terms. |
| `opt2` | Experimental ADL 2.0.6 `operational_template` text for a single entry. No components or XML v2. |
| `oet` | [OET 1.0.1](../mappings/oet-import.md) inventory. Only the documented single-entry ADL 1.4 binding can project. |

Choose `--target 4.0.1`, `4.3.0` or `5.0.0`. The selected FHIR release controls the JSON representation. Use `--language` for a language present in the model. There is no automatic translation. A missing title blocks conversion and a missing item label excludes the branch. Compare the [Bokmål](../../examples/formats/generated/bokmal.json) and [Nynorsk](../../examples/formats/generated/nynorsk.json) forms. They share link IDs with the [English](../../examples/formats/generated/translated.json) form.

```sh
python3 scripts/formats.py convert adl2 formats/adl/inspection.adls \
  --target 5.0.0 --language nn --mode extended --date 2026-12-18 > "$work/nn.json"
python3 scripts/formats.py inspect opt2 formats/adl/inspection.opt > "$work/experimental.json"
```

To examine the public temperature template, first check the [licensing assessment](../research/licensing-analysis.md). The acquisition command fetches the pinned EHRbase pair and builds comparison fixtures in the external cache. Keep the source and all derivatives private.

```sh
python3 scripts/comparison-fixtures.py --fetch
python3 scripts/formats.py inspect opt14 "$COMPARISON_CACHE/cases/01-temperature.opt" > "$work/temperature.json"
```

## Start with FHIR instead

Follow the [R4 commands](milestone3-reverse.md) for 4.0.1. Select 4.3.0 or 5.0.0 explicitly for [R4B and R5](../mappings/fhir-versions.md). The supported release cannot be inferred from business metadata. The generic storage strategy only issues drafts for the permitted subset. [Java, Node and .NET](../../examples/integration/) share the Java conversion core.

```sh
form=examples/formats/fhir/intake-r5.json
python3 scripts/core.py inspect-fhir 5.0.0 "$form" > "$work/inspection.json"
python3 scripts/core.py reverse-fhir 5.0.0 "$form" extended 2026-12-18 > "$work/reverse.json"
python3 scripts/core.py export-opt-fhir 5.0.0 "$form" "$work/reverse.json" > "$work/returned.opt"
python3 scripts/formats.py convert opt14 "$work/returned.opt" \
  --target 5.0.0 --mode extended --date 2026-12-18 > "$work/returned.json"
```

The last command reads XML alone. Compare the versioned interpreter coding on the original with the [returned form](../../examples/formats/generated/returned-r5.json). The question text survives, but the code does not. A linked manifest is necessary for review.

For R4, the [SDC inspector](../mappings/sdc-versions.md) checks a release inventory and reports static conflicts. Both invocations use the same source. The STU 4 run flags the retired extension. An empty list of issues is still subject to review. No expression or operation is executed.

```sh
python3 scripts/formats.py sdc 3.0.0 formats/sdc/fixtures/stu3.json
python3 scripts/formats.py sdc 4.0.0 formats/sdc/fixtures/stu3.json
```

See the [projection rules](../mappings/definition-forms.md), [validation instructions](../research/milestone4-validation.md), [CI workflow](../../.github/workflows/formats.yml) and [security limits](../security/security.md).
