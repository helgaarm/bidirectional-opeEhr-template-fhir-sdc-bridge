# Milestone 5 · Independent FHIR R4 response checks

The [HL7 Validator CLI 7.0.10](https://github.com/hapifhir/org.hl7.fhir.core/releases/tag/7.0.10) checked two synthetic Questionnaires and six QuestionnaireResponses against R4 **4.0.1**. All eight fixtures passed with 16 warnings in total. The [execution record](../../validation/instances/fhir/evidence.json) includes SHA-256 digests for the exact bytes submitted, the CLI, all eight packages and the lock. The run used Python 3.12.14 and OpenJDK 21.0.13 on 2026-12-18 UTC.

| Synthetic form | Questionnaire warnings | Input JSON warnings | Input XML warnings | Returned JSON warnings |
| --- | ---: | ---: | ---: | ---: |
| Medicines | [2](../../examples/reverse/inputs/medication-intake.json) | [1](../../examples/data/medicines/response.json) | [1](../../examples/data/medicines/response.xml) | [1](../../examples/data/medicines/returned.json) |
| Measurements | [2](../../examples/data/measurements/questionnaire.json) | [3](../../examples/data/measurements/response.json) | [3](../../examples/data/measurements/response.xml) | [3](../../examples/data/measurements/returned.json) |

Each resource lacks a narrative (`dom-6`). The offline validator could not verify the language on either form or the two Quantity codes in each measurements response. No terminology server or SDC profiles were loaded.

## What the local forms establish

The [runner](../../validation/instances/fhir/check.py) supplies each Questionnaire via `-ig`, validates both as resources and sets `-questionnaire required`. Each completed response must resolve to its form. [QuestionnaireResponse.questionnaire](https://hl7.org/fhir/R4/questionnaireresponse-definitions.html#QuestionnaireResponse.questionnaire) is optional in base R4. A reference to a form requires a consistent hierarchy. Its [answer type](https://hl7.org/fhir/R4/questionnaireresponse-definitions.html#QuestionnaireResponse.item.answer.value_x_) must match the corresponding question. [Questionnaire.item](https://hl7.org/fhir/R4/questionnaire-definitions.html#Questionnaire.item) distinguishes repeating groups, multiple answers to one question and required items in completed responses. See the [source register](evidence/fhir-sources.csv) for the R4 release, retrieval dates and digests.

Six mutations of the medicines JSON and one mutation of the measurements XML each caused exactly one expected error. The runner checks the message ID, severity and expression, including the specific occurrence of a repeated group. The issue IDs below omit the common `Questionnaire_QR_` prefix.

| Mutation | HL7 error ID |
| --- | --- |
| Remove the form reference | `Q_None` |
| Request an unavailable version of the same form | `Q_NotFound` |
| Replace the optional follow-up link ID with an unknown one | `Item_NotFound` |
| Remove the required name answer from the **second** medicine only | `Item_Missing` |
| Duplicate a nonrepeating Boolean question | `Item_OnlyOneI` |
| Supply two answers to that question | `Item_OnlyOneA` |
| Supply a Boolean for the first required Quantity | `Item_WrongType` |

Two additional probes show what the validator accepted. The runner sends these mutations directly to HL7 after checking the original fixtures.

- A bare canonical resolved with one version of the form loaded. For the six actual responses, the runner separately requires the exact local URL and business version joined by `|`. The FHIR release comes from the explicit CLI setting.
- Changing the first height's unit and code from `cm` to `kg` preserved its decimal token and passed with the same three warnings. The form specifies a Quantity and mentions centimetres only in the prompt. The [test mapping](../../examples/data/measurements/mapping.json) supplies that rule separately. The [bridge tests](../../core/src/test/java/org/openehr/bridge/ResponseDataTests.java) check that the [local adapter](../mappings/instance-response.md) rejects both mutations.

These fixtures passed the structural checks enabled by this configuration. Subject identity, terminology accuracy, decimal fidelity across conversion, clinical equivalence, openEHR conformance and suitability for care remain outside the HL7 check. The runner validates the returned files as supplied. Conversion replay and comparison are separate checks.

## Reproduce locally or in CI

From the repository root, use Python 3.12, JDK 21, curl and a private cache. The default is `.cache/hl7`. Set `POC_CACHE` or pass the same `--cache` directory to both commands to override it. Run the following once to acquire missing [checksum-locked dependencies](../../scripts/hl7-validator.lock.json). This mode accepts no resources.

```sh
python3 scripts/validate-questionnaires.py --fetch-only
```

After reproducing the synthetic fixtures, run the five [runner tests](../../validation/instances/fhir/test_check.py) and the offline HL7 check. Compare the entire report, including hashes and warnings.

```sh
set -eu
python3 validation/instances/fhir/test_check.py
work=$(mktemp -d)
python3 validation/instances/fhir/check.py > "$work/instance-fhir.json"
cmp validation/instances/fhir/evidence.json "$work/instance-fhir.json"
```

The runner accepts only the fixed local fixtures, up to 1 MiB each in UTF-8. It writes their original bytes to a private temporary directory and uses the [shared preparation code](../../scripts/validate-questionnaires.py) to copy, hash and extract cached dependencies. It disables HTTP and remote terminology with `-no-http-access -tx n/a` and permits synthetic URLs with `-allow-example-urls true`. These are application settings. No operating-system network isolation is implied. Allow up to 2 GiB of Java heap and 180 seconds for the CLI.

The CLI can exit successfully despite reporting errors. The runner requires one OperationOutcome per staged file. Missing, duplicate or unexpected results fail the check. Only fixed labels, expected paths, digests, counts and check results appear in the report. Raw CLI output and diagnostic text are suppressed. Use only reviewed synthetic fixtures in a protected checkout.
