# Milestone 4 · Independent validation across FHIR releases

On 2026-12-18 the [HL7 FHIR Validator CLI 7.0.10](https://github.com/hapifhir/org.hl7.fhir.core/releases/tag/7.0.10) checked **eight inputs with zero errors, twelve warnings and seven information messages**. Seven distinct synthetic files went through four runs. The [medicines questionnaire](../../examples/reverse/inputs/intake-constraints.json) ran twice, once with each set of R4 SDC definitions. Separate probes tested whether the validator distinguished the releases.

| Selected release and recorded run | Input 1 | Input 2 | Errors | Warnings | Information |
|---|---|---|---:|---:|---:|
| [R4B 4.3.0](../../formats/validation/evidence/r4b.json) | [Appointment](../../examples/formats/fhir/intake-r4b.json) | [Visit choices](../../examples/formats/fhir/choices-r4b.json) | 0 | 4 | 1 |
| [R5 5.0.0](../../formats/validation/evidence/r5.json) | [Appointment](../../examples/formats/fhir/intake-r5.json) | [Visit choices](../../examples/formats/fhir/choices-r5.json) | 0 | 0 | 3 |
| [R4 4.0.1 with selected SDC 3.0.0 definitions](../../formats/validation/evidence/stu3.json) | [Equipment label](../../formats/sdc/fixtures/stu3.json) | Medicines | 0 | 4 | 1 |
| [R4 4.0.1 with selected SDC 4.0.0 definitions](../../formats/validation/evidence/stu4.json) | [Equipment list](../../formats/sdc/fixtures/stu4.json) | Medicines | 0 | 4 | 2 |

On R4 and R4B each form lacked narrative (`dom-6`) and the validator could not check the resource language offline. In this R5 run the CLI emitted only information for the resource language. Additional information concerned translation language tags and the recommended Common Languages value set. No terminology server checked bindings to external systems. In particular, the synthetic answer value set in each visit form has no verified expansion.

The appointment uses a nested group, a versioned local coding and a repeated question. The visit forms add an open answer, conditional text, a value set reference and translated content. R5 uses `coding` with `answerConstraint` and adds `disabledDisplay` and `versionAlgorithmString`. See the published [R4B](https://hl7.org/fhir/R4B/questionnaire.html) and [R5](https://hl7.org/fhir/R5/questionnaire.html) definitions. The explicit release selects the validator core. The Questionnaire's business `version` does not identify the FHIR release.

## Controls and scope

All **24 controls** matched their expected outcomes. Each row below describes a fixed, synthetic draft with a known location for each expected issue. Controls are excluded from the input totals above.

| Probe | R4 with each SDC selection | R4B | R5 |
|---|---|---|---|
| Duplicate linkId | `que-2` error | `que-2` error | `que-2` error |
| Group without children | `que-1` error | `que-1b` warning | `que-1b` warning |
| Optional repeated text with `questionnaire-maxOccurs` | `Profile_EXT_Not_Here` error | Same error | Same error |
| `choice` with a coded option | No errors | No errors | Three errors |
| `coding` with the same option | Three errors | Three errors | No errors |
| String in place of `calculatedExpression.valueExpression` | Three errors | Outside scope | Outside scope |
| String in place of `initialExpression.valueExpression` | Three errors | Outside scope | Outside scope |

The optional maximum probe exercises the [extension context restriction](milestone4-validation.md) separately from the draft fixtures. The item type failures combined `que-5` at the item with two terminology errors at its type. The malformed expressions triggered an extension type error, a missing mandatory language and `exp-1`. See the expected message IDs and paths in each execution record. Even with a zero Java exit code, the [runner](../../formats/validation/validate.py) requires a unique OperationOutcome per file, exactly the expected errors and the designated empty-group warning. Fatal issues fail the run. The evidence records all severity counts and groups unrecognized IDs under `other`. It omits diagnostics and source paths.

The SDC runs supplied three local StructureDefinitions each via `-ig`. Both included `initialExpression` and `calculatedExpression`. [STU 3](https://hl7.org/fhir/uv/sdc/STU3/index.html) added `itemExtractionContext`, and [STU 4](https://hl7.org/fhir/uv/sdc/STU4/en/index.html) added `definitionExtract`. All six definitions target [FHIR R4 4.0.1](https://hl7.org/fhir/R4/questionnaire.html). The runner refuses these selections on R4B and R5. These checks cover structure and selected constraints only. They establish no SDC profile conformance, expression results, extraction, rendering, semantic equivalence or clinical safety.

## Reproduce the HL7 checks

Run from the repository root with Python 3.12, JDK 21 and curl. The recorded runs used Python 3.12.14 and OpenJDK 21.0.13. Use a private cache selected by `--cache` or `POC_CACHE` (default `.cache/hl7`). The acquisition command accepts no input files. It reuses the [existing validator lock](../../scripts/hl7-validator.lock.json) and checks the [additional package and definition hashes](../../formats/validation/packages.lock.json).

```sh
set -eu
runner=formats/validation/validate.py
python3 "$runner" --fetch-only
python3 formats/validation/test_runner.py -v
work=$(mktemp -d)
for release in 4.3.0 5.0.0; do
  tag=r4b
  if [ "$release" = 5.0.0 ]; then tag=r5; fi
  python3 "$runner" --fhir "$release" \
    "examples/formats/fhir/intake-$tag.json" "examples/formats/fhir/choices-$tag.json" \
    > "$work/$tag.json"
  cmp "formats/validation/evidence/$tag.json" "$work/$tag.json"
done
for stu in 3 4; do
  python3 "$runner" --fhir 4.0.1 --sdc "$stu.0.0" \
    "formats/sdc/fixtures/stu$stu.json" examples/reverse/inputs/intake-constraints.json \
    > "$work/stu$stu.json"
  cmp "formats/validation/evidence/stu$stu.json" "$work/stu$stu.json"
done
```

The [base runner](../../scripts/validate-questionnaires.py) supplies the bounded JSON reader and common controls. Supply 1–16 trusted, synthetic, local UTF-8 files up to 1 MiB each. The reader rejects symlinks, duplicate JSON keys and non-integer number tokens. It expects a first item with a linkId. The new runner also rejects a versioned base Questionnaire profile that contradicts the selected release. A conversion envelope must contain `questionnaire` and `report.source.sha256`. The HL7 check records that declared hash without replaying the conversion. It hashes the input file separately from the compact UTF-8 Questionnaire bytes submitted for validation.

Only acquisition downloads. Each validation run verifies the working copies, expands a single core and its pinned support packages into a temporary home, disables HTTP and remote terminology through `-no-http-access -tx n/a` and permits example URLs. The CLI may report that its latest-version lookups were blocked and use local packages. These are application settings. Each Java process has a 2 GiB heap limit and 180-second timeout. The five separate runner tests cover refusal before invocation, cache integrity, output matching, redaction and core selection.

### Published artifacts

These package archives were retrieved on 2026-12-18. The dates below come from the packages. The [source register](evidence/fhir-sources.csv) also records the specification pages and SDC archives. The R5 validator requested extension pack 5.2.0 in addition to 5.1.0, which the pinned HL7 Terminology 6.2.0 package depends on. Both are present in the R5 execution record.

| Published package | Version | Package date |
|---|---|---|
| [R4B core](https://hl7.org/fhir/R4B/hl7.fhir.r4b.core.tgz) | 4.3.0 | 2022-05-28 |
| [R5 core](https://hl7.org/fhir/R5/hl7.fhir.r5.core.tgz) | 5.0.0 | 2023-03-26 |
| [R5 extensions](https://packages.fhir.org/hl7.fhir.uv.extensions.r5/5.2.0) | 5.2.0 | 2025-02-10 |
| [SDC STU 3](https://hl7.org/fhir/uv/sdc/STU3/package.tgz) | 3.0.0 | 2022-03-08 |
| [SDC STU 4](https://hl7.org/fhir/uv/sdc/STU4/package.tgz) | 4.0.0 | 2026-03-24 |

## Independent checks on the resulting OPT drafts

Both [R4B](../../examples/formats/fhir/generated-intake-r4b.json) and [R5](../../examples/formats/fhir/generated-intake-r5.json) appointment drafts passed exact-source Java replay, ITS-XML 1.0.2 schema validation, XMLBeans 3.1.0 validation and projection to Web Template 2.3 using EHRbase SDK 2.37.0. Prepare the separate [OPT validation caches and Python dependencies](../../validation/reverse/README.md#reproduce-the-run) first.

```sh
python3 scripts/validate-reverse-opt.py --fhir 4.3.0 \
  --source examples/formats/fhir/intake-r4b.json examples/formats/fhir/generated-intake-r4b.json
python3 scripts/validate-reverse-opt.py --fhir 5.0.0 \
  --source examples/formats/fhir/intake-r5.json examples/formats/fhir/generated-intake-r5.json
```

Selecting 5.0.0 for the R4B source and result failed replay before XML parsing. Omitting `--fhir` retains the original 4.0.1 replay. The release option requires `--source`. The three locked R4 fixtures retain their existing XML digest gates. For local draft replay the SDK check covers the template ID and root identity only. Its result explicitly reports `independentGraphCheck` as `not-run`. No conclusion about preservation of all constraints follows from a successful projection.
