# Milestone 6 · Independent FHIR R4 checks for SDC runtime examples

On 2026-12-18 the [HL7 Validator CLI 7.0.10](https://github.com/hapifhir/org.hl7.fhir.core/releases/tag/7.0.10) reported **zero errors and 68 warnings across 29 synthetic fixture checks** against FHIR R4 4.0.1. Each release ran in a separate Java process. The [execution record](../../validation/sdc/fhir/evidence.json) lists the exact inputs by digest, selected definitions and issue counts per case.

| Selected SDC definitions | Fixture checks | Errors | Warnings | Information | Malformed controls | Expected errors found |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| STU 3 · 3.0.0 | 10 | 0 | 25 | 10 | 7 | 10 |
| STU 4 · 4.0.0 | 19 | 0 | 43 | 23 | 11 | 14 |

## What was checked

The [runner](../../validation/sdc/fhir/check.py) checks each Questionnaire as a resource and supplies the same bytes as a local definition via `-ig`. It requires every QuestionnaireResponse to name the corresponding canonical URL and business version joined by `|`, then runs the validator with `-questionnaire required`. This exact-version rule is stricter than the [base R4 reference requirement](https://hl7.org/fhir/R4/questionnaireresponse-definitions.html#QuestionnaireResponse.questionnaire).

| Synthetic example | Resources checked | Checks per run |
| --- | --- | ---: |
| [Expressions](../../examples/sdc/expressions) · both releases | Questionnaire, launch Patient, in-progress input and resulting QuestionnaireResponse | 4 |
| [Observation extraction](../../examples/sdc/observations) · both releases | Questionnaire, completed response, transaction Bundle and three Observations | 6 |
| [Definition extraction](../../examples/sdc/statements) · STU 4 | Questionnaire, completed response, transaction Bundle, MedicationStatement and Condition | 5 |
| [Population](../../examples/sdc/population) · included once in the STU 4 run | Original [measurements](../../examples/data/measurements/questionnaire.json) and [medicines](../../examples/reverse/inputs/medication-intake.json) forms with their in-progress responses | 4 |

Counts include repeats. Each transaction went through HL7 as a whole, then each entry resource went through independently. The runner also checks the expected entry order, resource types and matching POST targets. The transactions are local previews. No server processed them.

The 68 warnings comprise 34 missing narratives (`dom-6`), 14 offline Quantity code checks, 12 unknown versions of the synthetic observation code system, four language checks and four Condition coding version warnings. For the last four, both the Bundle and the standalone Condition specify the [R4 core](https://hl7.org/fhir/R4/hl7.fhir.r4.core.tgz) versions of the clinical and verification status code systems, 4.0.1. [HL7 Terminology for R4 6.2.0](https://packages2.fhir.org/packages/hl7.terminology.r4/6.2.0) supplies versions 3.0.0 and 2.0.1 respectively. The validator reports `VALUESET_VALUE_MISMATCH_DEFAULT`. The fixtures retain their explicit versions. Of 33 information messages, 23 concern unresolved relative references in transactions and ten concern draft terminology.

## Definition selection

The [SDC STU 3](https://hl7.org/fhir/uv/sdc/STU3/package.tgz) and [SDC STU 4](https://hl7.org/fhir/uv/sdc/STU4/package.tgz) archives were retrieved on 2026-12-18. See the [source register](evidence/fhir-sources.csv) and [package records](fhir-versions-validation.md#published-artifacts). Both runs load the release-specific R4 extensions for `launchContext`, `initialExpression`, `calculatedExpression`, `enableWhenExpression` and `observationExtract`, plus the launch context CodeSystem and ValueSet. STU 4 adds `definitionExtract`, `definitionExtractValue` and the observation extraction relationship CodeSystem and ValueSet.

The [R4 extensions package 5.2.0](https://packages2.fhir.org/packages/hl7.fhir.uv.extensions.r4/5.2.0) binds the Coding slice of `artifact-versionAlgorithm` to `http://hl7.org/fhir/ValueSet/version-algorithm`. The offline R4 package set alone could not resolve the system for `semver`. The STU 4 run uses exactly two vocabulary files from the [published R5 5.0.0 archive](https://hl7.org/fhir/R5/hl7.fhir.r5.core.tgz), `CodeSystem-version-algorithm.json` and `ValueSet-version-algorithm.json`. No R5 core is installed in the validator cache. All resource checks use R4 4.0.1. The evidence includes SHA-256 hashes of both archives and individual selected files.

These checks cover base R4 and selected extension constraints. They establish no full SDC profile or operation conformance, general expression evaluation, server acceptance, clinical equivalence, completeness of terminology validation or openEHR conformance. The example files are checked as supplied. Replaying the bridge against the expected results is a separate step.

## Malformed controls

All 18 controls produced the expected 24 errors, with 18 additional warnings and five information messages excluded from the fixture totals. The runner compares exact error IDs, locations and multiplicity for each file. Each run includes these checks.

- Request an unavailable Questionnaire version, answer an integer with a string and answer the conditional question before its total exists. These produce `Questionnaire_QR_Q_NotFound`, `Questionnaire_QR_Item_WrongType` and `Questionnaire_QR_Item_NotEnabled2`.
- Supply a string where `calculatedExpression` requires an Expression. Check three errors covering the extension type, mandatory element and `exp-1` constraint.
- Check two errors for the wrong `observationExtract` type. STU 3 rejects the STU 4 code `independent`. STU 4 rejects a string. The corresponding positive examples use a Boolean in STU 3 and a code in STU 4.
- Omit the transaction entry request (`bdl-3`) and, separately, omit an Observation code inside a transaction.

STU 4 also omits the required definition from each of the two definition-based extensions in separate probes. Two more transactions omit a Condition subject or a MedicationStatement medication. The controls require errors at the extension or nested resource in question.

## Reproduce locally or in CI

Use Python 3.12, JDK 21, curl and a private cache. The recorded run used Python 3.12.14 and OpenJDK 21.0.13 on Linux. From the repository root, set `POC_CACHE` or use the default `.cache/hl7`. The [shared acquisition command](../../formats/validation/validate.py) accepts no fixtures and downloads only missing artifacts from the [validator lock](../../scripts/hl7-validator.lock.json) and [formats lock](../../formats/validation/packages.lock.json). This prepares the wider formats cache too.

```sh
python3 formats/validation/validate.py --fetch-only
```

After generating or replaying the synthetic examples, run the [runner tests](../../validation/sdc/fhir/test_check.py) and both offline validations. The comparison checks all case digests and counts, including warnings and information.

```sh
set -eu
python3 validation/sdc/fhir/test_check.py -v
work=$(mktemp -d)
python3 validation/sdc/fhir/check.py > "$work/sdc-fhir.json"
cmp "$work/sdc-fhir.json" validation/sdc/fhir/evidence.json
```

Only the fixed synthetic fixtures in a trusted checkout are accepted. The reader requires regular, non-symlink UTF-8 files up to 1 MiB and rejects duplicate JSON keys. Embedded resources are sliced from the original JSON so the validator sees the original decimal scale. The runner records both container and submitted byte digests. Each run stages at most 32 cases in a private temporary directory, verifies local copies of dependencies and limits Java to 2 GiB heap and 180 seconds. The CLI uses `-no-http-access -tx n/a` and `-allow-example-urls true`. These are application settings without OS-level network isolation.

The CLI can exit successfully despite reporting validation errors. Each file must have exactly one OperationOutcome. Missing, duplicate and unexpected outcomes fail the run, as do fatal errors and unknown message categories. The report suppresses raw diagnostics, clinical text, interpolated IDs and untrusted paths.
