# Independent R4 and draft SDF validation

On 2026-12-18 UTC, [HL7 Validator CLI 7.0.10](https://github.com/hapifhir/org.hl7.fhir.core/releases/tag/7.0.10) reported **no errors on the three synthetic form and response pairs** in [Bokmål](../../examples/helsenorge/nb/), [Nynorsk](../../examples/helsenorge/nn/) and [English](../../examples/helsenorge/en/). The same bytes passed both base FHIR R4 4.0.1 and explicit draft profile checks. **The published profile inputs themselves produced 15 errors.** Treat the instance results as evidence for the constraints exercised here. They establish no NHN approval, deployment compatibility or national conformance.

The [evidence](../../validation/helsenorge/fhir/evidence.json) separates four CLI invocations. This table excludes negative controls and probes. The two profile rows reuse six of the nine base files.

| Invocation | Inputs | Errors | Warnings | Information |
| --- | --- | ---: | ---: | ---: |
| Base R4 | Three Questionnaire (Q) and QuestionnaireResponse (QR) pairs, two [Tasks and one collection Bundle](../../examples/helsenorge/tasks/) | 0 | 15 | 0 |
| R4 checks on published StructureDefinitions | Two draft profiles and nine referenced local extension definitions | 15 | 11 | 1 |
| Explicit `sdf-Questionnaire` | Three Qs | 0 | 4 | 0 |
| Explicit `sdf-QuestionnaireResponse` | Three linked QRs | 0 | 4 | 0 |

The base run reported 12 missing narratives ([`dom-6`](https://hl7.org/fhir/R4/domainresource.html#invs)), including the Task and three forms inside the Bundle. The other three warnings concerned unverified English language codes with terminology offline. Each instance profile run had three narrative warnings and one language warning. Absence of a warning for a language does not verify the translation. The Task checks address R4 structure only. They do not exercise assignment, delivery or authorization.

## Why the profile checks are limited

The [source review](helsenorge.md) and [package lock](../../profiles/helsenorge/packages.lock.json) identify [`@helsenorge/fhir-sdf` 0.1.38](https://registry.npmjs.org/@helsenorge/fhir-sdf/-/fhir-sdf-0.1.38.tgz). The [package reader](../../validation/helsenorge/packages.py) checks the archive and member hashes. The [runner](../../validation/helsenorge/fhir/check.py) passes the original two draft profiles and all nine `ehelse.no` extension definitions referenced by their differentials to the validator via `-ig`. It leaves the HL7 extension definitions to the [locked validator packages](../../scripts/hl7-validator.lock.json). It does not install the npm archive as a FHIR IG or load a Norwegian base profile, Helsenorge service profile or HL7 SDC package.

The validator accepted the drafts as `-profile` inputs and enforced some differential constraints even though ten of the eleven individual definitions failed base R4 validation. The expected error in every case was `Validation_VAL_Profile_Minimum` on `StructureDefinition.differential.element[i].slicing`. Each affected element omitted the required [`slicing.rules`](https://hl7.org/fhir/R4/elementdefinition-definitions.html#ElementDefinition.slicing.rules). The following indices are zero-based.

| Unmodified artifact | Indices | Missing rules |
| --- | --- | ---: |
| Q profile | 10, 13, 17, 21, 26, 29 for entryFormat, maxDecimalPlaces, minLength, regex, itemControl and hidden values | 6 |
| QR profile | None | 0 |
| Extension definitions for authentication requirement, permitted performer, accessibility to response, discretion, endpoint, FHIRPath, option reference, repeats text and validation text | 1 in each | 9 |

Each definition also lacked a narrative. The validator noted that the Q profile depends on the deprecated HL7 regex extension resolved at 5.2.0. No repairs, guessed slicing rules or invented business versions were supplied. The definition run checks for the recorded findings. A successful replay means the validator found those same defects.

The two instance runs select `http://ehelse.no/fhir/StructureDefinition/sdf-Questionnaire` and `http://ehelse.no/fhir/StructureDefinition/sdf-QuestionnaireResponse` explicitly. Neither draft supplies `StructureDefinition.version`. The npm release identifies the distribution. The [documented QR canonical discrepancy](helsenorge.md) remains unresolved. No fixture asserts `meta.profile`. The responses are synthetic, in progress and omit subject. These results provide no assessment of subject identity, consent or readiness for submission.

## Controls and limits

The runner verifies matching language and exact `url|version` before staging each pair. HL7 loads the three local Qs via `-ig` with `-questionnaire required` on both QR runs. Mutations bypass those local checks. Each mutated Q has its own URL to keep negative examples from shadowing the real validation targets. Each negative case produced one error at the expression recorded in the evidence.

| Run | Mutation | Expected HL7 error |
| --- | --- | --- |
| Base R4 | Duplicate Q linkId | [`que-2`](https://hl7.org/fhir/R4/questionnaire.html#invs) |
| Base R4 | Reference a version missing from the cache (9.9.9) | `Questionnaire_QR_Q_NotFound` |
| Base R4 | Replace boolean with string | `Questionnaire_QR_Item_WrongType` |
| Base R4 | Omit Task intent | `Validation_VAL_Profile_Minimum` |
| Draft Q | Omit name or title in separate controls | `Validation_VAL_Profile_Minimum` for each |
| Draft QR | Change the nested question text | `Questionnaire_QR_Item_Text` |
| Draft QR | Repeat the discretion extension | `Validation_VAL_Profile_Maximum` |

The discretion control uses the extension's fixed coding system and a synthetic code. The validator also returned two information messages for an unknown code system. The test establishes only the maximum cardinality of this slice.

Seven limit probes returned zero errors. Base R4 accepted the same two Qs missing a name or title. The draft Q check accepted separate `url` and `reference` questions. The draft QR check accepted an unversioned local link, a response labelled Nynorsk retaining Bokmål content and linkage, and `amended` status. These results explain why version, language, item-type and workflow restrictions need separate checks. The [Helsenorge guidance](helsenorge.md) goes beyond the tested draft differentials.

## Helsenorge authoring and preview

On 2026-12-18 UTC the [separate base R4 replay](../../validation/helsenorge/fhir/check_authoring.py) tested the same [fresh Refero response](../../examples/helsenorge/authoring/fresh-response.json) against two synthetic forms. The response omits the form version and language and contains an untouched Boolean. The replay bypasses the bridge's pair check to measure what HL7 can detect. It loads one local form per isolated process with `-questionnaire required` because both forms share the same URL and version.

| Form plus fresh response | R4 errors | Warnings | Separate control replacing the Boolean with a string |
| --- | ---: | --- | --- |
| [Original Bokmål draft](../../examples/helsenorge/nb/questionnaire.json) | 0 | Two missing narratives | One `Questionnaire_QR_Item_WrongType` error |
| [Structor re-export](../../examples/helsenorge/authoring/regional-output.json), first entry | 0 | Two missing narratives and two security coding warnings | One `Questionnaire_QR_Item_WrongType` error |

The [record](../../validation/helsenorge/fhir/authoring-evidence.json) retains the searchset digest and the digest of `entry[0].resource` serialized as compact UTF-8 JSON. Only that Questionnaire was validated from the searchset. Each control also has one missing narrative warning.

The offline validator could not resolve the code system at `Questionnaire.meta.security[0].system` (`UNKNOWN_CODESYSTEM`) and warned about the [extensible SecurityLabels binding](https://hl7.org/fhir/R4/resource-definitions.html#Meta.security) at `Questionnaire.meta.security[0]` (`Terminology_TX_NoValid_13`). The initial review flagged these warnings as unexpected. This replay requires both at those exact paths on that form alone.

These results establish neither access rights nor a deliberate answer. The [renderer observations](helsenorge-refero.md) and [Helsenorge bridge checks](../mappings/helsenorge.md) address those risks separately. No SDF profile was selected for this comparison.

## Replay

Use a trusted checkout with Python 3.12 and JDK 21. Two local runs on Linux with Python 3.12.14 and OpenJDK 21.0.13 produced byte-identical evidence. The [HL7 acquisition record](milestone2-validation.md#reproduce-the-checks) and package lock identify the public dependencies. Prepare them once from the repository root. Set `POC_CACHE` to override `.cache/hl7`.

```sh
python3 scripts/validate-questionnaires.py --fetch-only
python3 validation/helsenorge/packages.py --fetch
```

Run the [staging and evidence tests](../../validation/helsenorge/fhir/test_check.py) and compare the offline replay byte for byte.

```sh
set -eu
work=$(mktemp -d)
python3 validation/helsenorge/fhir/test_check.py -v
python3 validation/helsenorge/fhir/check.py > "$work/helsenorge-fhir.json"
cmp "$work/helsenorge-fhir.json" validation/helsenorge/fhir/evidence.json
python3 -B validation/helsenorge/fhir/check_authoring.py > "$work/helsenorge-authoring.json"
cmp "$work/helsenorge-authoring.json" validation/helsenorge/fhir/authoring-evidence.json
```

The checker uses fixed synthetic inputs, an isolated temporary home, a 2 GiB heap and a 180-second timeout per Java process. It uses `-tx n/a -no-http-access -allow-example-urls true`. The [outcome checker](../../validation/sdc/fhir/check.py) matches one OperationOutcome per file, exact error identifiers, paths and counts, and rejects fatal or unrecognized messages. The report contains hashes and categorized findings. Raw diagnostic text and answer values stay out of the record.
