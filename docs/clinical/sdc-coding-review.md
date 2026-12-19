# Clinical coding and time in the SDC examples

**19 December 2026 · synthetic engineering review of `1c124f2` and follow-up controls.** Keep the draft records and both kinds of transaction Bundle offline. A Bundle contains actual POST instructions. Replaying it on a server could create duplicates. The [independent clinical review](review.md) remains open.

## What changed

| Reproduced on the baseline | Control and remaining uncertainty |
|---|---|
| Both the medicines and measurements routes could accept a completed response dated before its event began. An older source with the same inconsistency could also prefill a form. | [ClinicalData](../../core/src/main/java/org/openehr/bridge/ClinicalData.java) now requires event start at or before authorship for both completed event agreements, in both directions. The comparison uses instants and preserves the two supplied strings. It precedes source selection and stale exclusion. This prevents one impossible ordering within these agreements. It cannot establish who recorded the times or what each reading describes. |
| A nonbreaking space, zero-width space or isolated combining mark could be the entire problem description of an active Condition. A Unicode line separator or directional override could also pass the single-line check. The transaction contained both proposed creates. | The [shared text check](../../core/src/main/java/org/openehr/bridge/AnswerLedger.java) requires content beyond whitespace, marks and listed blank fillers, and rejects Unicode format controls. The [statement extractor](../../core/src/main/java/org/openehr/bridge/SdcStatements.java) also refuses line and paragraph separators. Failure withholds the entire Bundle. Accepted text retains its exact spelling. Even visible text can express negation, uncertainty or the wrong subject. A reviewer must read it in context. |
| An excluded measurement remark could contain only invisible text. | [Observation extraction](../../core/src/main/java/org/openehr/bridge/SdcObservations.java) applies the same content check before exclusion. Valid multiline remarks still stay in the source. Changing one can leave the entire Bundle identical while changing the response digest. Review remarks before relying on a reading. |

The text rules belong to these fixed synthetic examples. Applying them to other languages or scripts requires a separate review, especially where format characters affect spelling or direction.

## Observations

The [two measurement forms](../mappings/sdc-observations.md) use SDC 3.0.0 Boolean `true` and SDC 4.0.0 code `independent` respectively. Both target FHIR R4 4.0.1. Only the pinned questions can produce independent [Observations](https://hl7.org/fhir/R4/observation-definitions.html). The synthetic system `https://example.org/fhir/CodeSystem/synthetic-readings` version 1.0.0 grants no equivalence to any clinical terminology.

| Coding | Observed behaviour | Decision before use |
|---|---|---|
| `demo-height` | One required positive Quantity per group. Both unit and code must be `cm` with `http://unitsofmeasure.org`. The first value retains `171.20`. Both `1.7120 m` and an uppercase `CM` substitution block the whole preview. | Establish the measurement method, population, allowable range, precision and intended target vocabulary independently. Positivity and a matching unit cannot establish plausibility. |
| `demo-steps` | A supplied integer zero produces an entry. Omitting the second count produces none. No missing reason is inferred. | The question gives no counting interval, device or protocol. Withhold interpretations such as a daily activity total. |

The caller separately asserts new readings, `final` status, a performer matching the recorder, and issuance matching response authorship. R4 distinguishes the time a value applies from the time the result became available. A completed form alone establishes none of those assertions. Each group has its own effective time at or before issuance and a matching reading ID. A duplicated ID, extra height answer or reversed timing list blocks extraction. Two **distinct** groups with identical heights, counts and instants produce four entries. Whether they describe distinct events is unresolved. Preserve the source version, reading IDs, timing rows, remarks and trace together. The temporary Bundle names provide no durable event identity.

## Patient-reported medication use and problem

The [definition-based preview](../mappings/sdc-statements.md) requires SDC 4.0.0. The supplied Patient is both subject and [respondent](https://hl7.org/fhir/R4/questionnaireresponse-definitions.html#QuestionnaireResponse.source). The Practitioner records the answers. Only the respondent supplies `informationSource` and `asserter`. These relative references remain unverified. Missing, duplicate or reordered required answers block both creates.

| R4 assertion | Preserved meaning and limit |
|---|---|
| [MedicationStatement](https://hl7.org/fhir/R4/medicationstatement-definitions.html) | The synthetic Medication reference remains unresolved. An explicit Coding from `http://hl7.org/fhir/CodeSystem/medication-statement-status` version 4.0.1 supplies the primitive status. `active` indicates ongoing use, `stopped` implies permanent early cessation, and `unknown` records uncertainty about current use. Missing status cannot be converted to `unknown`. The reported use instant cannot establish a treatment interval, stop date, dose, adherence or prescription. Retain the source Coding. |
| [Condition](https://hl7.org/fhir/R4/condition-definitions.html) | Text alone supplies `code.text`. The explicit `unconfirmed` verification remains separate from `active` or `inactive` clinical status. A confirmed answer blocks extraction. R4 describes onset in terms of clinical opinion. The example supplies only a patient-reported time. Require review before assigning clinical significance to onset. Neither the presence of the medication nor the order of the two entries establishes a cause or indication. |

**Changing a coding version can change the assertion.** The two Condition systems use the prefix `http://terminology.hl7.org/CodeSystem/`. The pinned R4 core CodeSystems both declare version 4.0.1. Comparison with [HL7 Terminology for R4 6.2.0](https://packages2.fhir.org/packages/hl7.terminology.r4/6.2.0) found these differences in the published definitions.

| System and code | R4 core 4.0.1 | Terminology package default |
|---|---|---|
| `condition-clinical` · `inactive` | Symptoms have ceased **or** evidence is absent. | 3.0.0 requires absence of the condition or situation **and** no remaining evidence or appreciable risk. |
| `condition-clinical` · `active` | Current symptoms or evidence of the condition. | 3.0.0 also includes significant risk. |
| `condition-ver-status` · `unconfirmed` | Insufficient diagnostic or clinical evidence for confirmation. | 2.0.1 describes insufficient evidence to assert presence. |

Keep the four validator version warnings visible. They concern two codings checked both inside the Bundle and separately. The [CLI tests](../../validation/sdc/test_runtime.py) confirm that replacing either version with the validator default blocks both entries. Resolve intended definitions with the responsible clinician and terminology steward before any change.

## Prefill and expressions

- [Population and submission](../mappings/sdc-population.md) validate every supplied local record or [offline AQL candidate](../mappings/sdc-aql.md) against its own context. Source authorship cannot follow launch. The completed submission cannot predate launch or its own event start. The measurement event starts at 10:00, launch is at 10:15 and completion is at 10:30, all at +01:00. Comparing event start to launch as a lower bound would wrongly reject this draft.
- The age window applies at launch. The example carries five answer lists across dates. Neither the selected source nor field protection proves that an answer is current or appropriate for the target event. A retrospective draft can even describe an earlier event than the selected source. Require confirmation of reuse, original event and respondent for each occurrence. A review changing current use to false can retain both protected medicine names. Reconcile that combination with the respondent before relying on it. Do not infer a medication status or silently discard protected answers.
- [Expression sessions](../mappings/sdc-expressions.md) concern an in-progress packet request. [Patient.active](https://hl7.org/fhir/R4/patient-definitions.html#Patient.active) concerns use of the patient record. It cannot supply vital status, illness activity or medication status. An absent flag yields no initial answer. Explicit false is an answer, as is zero in the packet count. Recalculation preserves an edited initial value and clears a stale total if an operand disappears. Extra answers and answers on disabled items block the step. Empty expression enablement disables the item with a warning in STU 3 under local policy. STU 4 specifies false for an empty result. Retain the exact session, launch and release to review changes.

## Evidence and reproduction

Source packages were retrieved on 18 December 2026 UTC. On 19 December the cached [R4 core](https://hl7.org/fhir/R4/hl7.fhir.r4.core.tgz), Terminology 6.2.0 and [SDC 3.0.0](https://hl7.org/fhir/uv/sdc/STU3/package.tgz) and [4.0.0](https://hl7.org/fhir/uv/sdc/STU4/package.tgz) digests matched the [validator lock](../../scripts/hl7-validator.lock.json) and [published source register](../research/evidence/fhir-sources.csv). The comparison used the CodeSystem concept definitions and StructureDefinition snapshots. The offline validator loads selected extensions. The [full STU 4 dependency list](../research/fhir-sdc-ecosystem.md) includes a different terminology package, 7.1.0.

Using the [offline setup](../research/milestone6-validation.md), rerun the following from a private checkout with JDK 21, Python 3.12 and the locked caches already present.

```sh
set -eu
python3 -IB scripts/core.py test
python3 -IB validation/readiness/clinical/test_review.py -v
python3 -IB validation/readiness/clinical/test_packet.py -v
python3 -IB validation/sdc/test_runtime.py -v
python3 -IB validation/sdc/aql/validate.py
work=$(mktemp -d)
for check in expressions fhir
do
  python3 -IB "validation/sdc/$check/test_check.py" -v
  python3 -IB "validation/sdc/$check/check.py" > "$work/$check.json"
  cmp "$work/$check.json" "validation/sdc/$check/evidence.json"
done
```

The [population](../../core/src/test/java/org/openehr/bridge/SdcPopulationTests.java) and [Observation](../../core/src/test/java/org/openehr/bridge/SdcObservationTests.java) tests include equal instants at different offsets, one-second violations, stale candidates, unit substitutions and identical readings in distinct groups. The source-only review packet stayed unchanged. The offline EHRbase SDK 2.37.0 query check passed. Both [42 FHIRPath checks](../research/sdc-fhirpath-validation.md) and the [R4 validator record](../research/sdc-runtime-fhir-validation.md) matched byte for byte. The 29 fixture checks had zero errors, 68 warnings and 33 informational messages. All 18 malformed controls produced their expected errors.

For a separate [UCUM](https://ucum.org/ucum) check, a temporary copy of the [fixed probe](../../validation/authoring/UcumProbe.java) tested `cm`, `m`, `CM` and `kg` with property `length` in the locked validator 7.0.10. Its SHA-256 check selects `/ucum-essence.xml` version 2.2. The service recognized both lowercase length codes with canonical unit `m`, rejected `CM` and identified `kg` as outside length. No conversion was applied. R4 Quantity has no unit-version field. Keep the verification context separately. These checks establish neither complete terminology validation nor clinical equivalence.

To reproduce the length check, continue in the same shell after verifying the validator cache above.

```sh
sed -e 's/"g", "kg", "Kg", "s", "mg"/"cm", "m", "CM", "kg"/' -e 's/"mass"/"length"/g' \
  validation/authoring/UcumProbe.java > "$work/UcumProbe.java"
java -Xmx256m -cp "${POC_CACHE:-.cache/hl7}/validator_cli.jar" "$work/UcumProbe.java"
```
