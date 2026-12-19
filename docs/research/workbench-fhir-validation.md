# Milestone 8 · Independent FHIR R4 checks for workbench exports

On 2026-12-18 the [HL7 Validator CLI 7.0.10](https://github.com/hapifhir/org.hl7.fhir.core/releases/tag/7.0.10) reported **zero errors, six warnings and one information message** on four synthetic resources against FHIR R4 4.0.1. Only the measurements response was checked against its Questionnaire. The [execution record](../../validation/workbench/fhir/evidence.json) separates these four results from three malformed controls and one probe of the validator's limits.

| Resource | Warnings | Information |
| --- | --- | --- |
| Questionnaire generated from the [vital signs Web Template 2.3](../../web/examples/vital-signs.json) | Missing narrative, offline language check | None |
| [Vital signs response](../../validation/workbench/fhir/vitals-response.json) | Missing narrative | No Questionnaire reference |
| [Measurements Questionnaire](../../examples/data/measurements/questionnaire.json) | Missing narrative, offline language check | None |
| [Measurements response](../../validation/workbench/fhir/measurements-response.json) | Missing narrative | None |

On 19 December 2026 we repeated this check with the [conversion notice](../specifications/conversion-warning.md). Only the SHA-256 of the complete vital signs conversion result changed. Removing exactly the notice restored the previous digest. All four resource digests, controls and validator messages matched. The four staging tests now include a missing or changed warning and verify that the Questionnaire carries no notice code.

## What the two previews establish

The [runner](../../validation/workbench/fhir/check.py) invokes the prebuilt Java core with `convert web/examples/vital-signs.json extended 2026-12-18`. It checks the source and target digests in the conversion report and submits the original bytes of the embedded Questionnaire to HL7. The report remains in `review` status. The [mapping losses](../mappings/web-template-r4.md) include unenforced unit-specific constraints. The draft omits the body position question.

The two `in-progress` responses are exact UTF-8 exports from [the preview model](../../web/src/preview/model.ts) with no added newline. To reproduce them in the workbench, use FHIR R4 4.0.1, leave unspecified fields empty and export after entering these synthetic answers.

- For vital signs enter systolic pressure `120` and diastolic pressure `80`, both with unit `mm[Hg]`. Set pulse rate to `72` with unit `/min` and answer No for irregular pulse.
- For measurements enter a single reading with height `171.20`, unit `cm` and step count `0`. The original decimal token, including its trailing zero, goes to HL7 unchanged.

The vital signs draft has no canonical URL or business version. The preview omits [QuestionnaireResponse.questionnaire](https://hl7.org/fhir/R4/questionnaireresponse-definitions.html#QuestionnaireResponse.questionnaire), which is optional in R4. With `-questionnaire check`, HL7 reports `Questionnaire_QR_Q_None` as information. Replacing the response's top-level group identifier with `unknown-group` produced the same information and warning, with no error. **Base resource validation cannot establish that this unlinked response fits the generated form.**

The runner loads the measurements Questionnaire locally via `-ig` and requires the response to name its exact URL and business version, joined by `|`. The version check is a local rule. HL7 checks the referenced form's [answer types](https://hl7.org/fhir/R4/questionnaireresponse-definitions.html#QuestionnaireResponse.item.answer.value_x_). Each of these controls caused exactly one expected error.

| Change | HL7 error | Location |
| --- | --- | --- |
| Give the first child the generated form's root group identifier | [`que-2`](https://hl7.org/fhir/R4/questionnaire.html#invs) | `Questionnaire` |
| Add an answer alongside nested items in the unlinked response | [`qrs-1`](https://hl7.org/fhir/R4/questionnaireresponse.html#invs) | `QuestionnaireResponse.item[0]` |
| Change the measurements height answer from Quantity to Boolean | `Questionnaire_QR_Item_WrongType` | `QuestionnaireResponse.item[0].item[0].answer[0].value.ofType(boolean)` |

The unit strings are display text. No UCUM system or code is asserted. These checks provide no evidence of unit correctness, completed-response readiness, SDC profile conformance, openEHR reconstruction or clinical equivalence. See the [separate SDC checks](sdc-runtime-fhir-validation.md) for the expressions example.

## Reproduce the evidence

Use a trusted checkout, Python 3.12 and JDK 21. The recorded Linux runs used Python 3.12.14, OpenJDK 21.0.13 and Node 24.22.3 for the preview exports. The [FHIR source register](evidence/fhir-sources.csv) and [acquisition record](milestone2-validation.md#reproduce-the-checks) document the R4 release and 2026-12-18 retrieval of the [locked validator and packages](../../scripts/hl7-validator.lock.json).

From the repository root, prepare the Java build and validator cache once. These commands use curl only for missing pinned dependencies. Use `BRIDGE_M2` and `POC_CACHE` to override the default private directories `.cache/m2` and `.cache/hl7`.

```sh
python3 scripts/core.py --fetch build
python3 scripts/validate-questionnaires.py --fetch-only
```

With those caches and compiled classes present, replay the three [staging tests](../../validation/workbench/fhir/test_check.py) and offline HL7 checks. This step reads the saved preview exports. Two local runs produced identical evidence bytes.

```sh
set -eu
work=$(mktemp -d)
python3 validation/workbench/fhir/test_check.py -v
python3 validation/workbench/fhir/check.py > "$work/workbench-fhir.json"
cmp "$work/workbench-fhir.json" validation/workbench/fhir/evidence.json
```

The runner uses the fixed synthetic fixtures only. It verifies cached copies in a temporary home and limits HL7 to 2 GiB of Java heap and 180 seconds. The settings `-tx n/a -no-http-access -allow-example-urls true` disable remote terminology and HTTP within the validator while permitting example URLs. These are application settings. The [shared outcome checker](../../validation/sdc/fhir/check.py) requires one OperationOutcome per file and exact error identifiers, counts and locations. Fatal issues and unknown message categories fail the run. The record excludes resource text and raw validator diagnostics.
