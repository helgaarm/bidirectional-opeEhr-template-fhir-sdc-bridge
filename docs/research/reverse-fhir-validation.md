# Milestone 3 · Independent FHIR R4 input validation

On 2026-12-18, HL7 FHIR Validator CLI [7.0.10](https://github.com/hapifhir/org.hl7.fhir.core/releases/tag/7.0.10) checked four independently authored, synthetic [R4 4.0.1 Questionnaires](https://hl7.org/fhir/R4/questionnaire.html). **All four inputs had zero errors and two warnings each.** Two deliberately invalid controls each failed the expected invariant. The [execution record](evidence/reverse-fhir-validation.json) includes SHA-256 digests for the input files, the compact JSON submitted to HL7, the tool, packages, extension definitions and locks.

| Case | Input or mutation | Expected challenge | Errors | Warnings |
| --- | --- | --- | ---: | ---: |
| input-1 | [Medicines you take](../../examples/reverse/inputs/medication-intake.json) | Two top-level items, a nested repeating group, required name per occurrence and a versioned local item code | 0 | 2 |
| input-2 | [Medicines taken in the past week](../../examples/reverse/inputs/intake-constraints.json) | Identical prompts under different parents with different codes and length constraints, a required coded choice, conditional descendants and two expressions | 0 | 2 |
| input-3 | [Equipment inspection](../../mappings/openehr/reuse-demo-questionnaire.json) | Boolean and text questions with synthetic item codes | 0 | 2 |
| input-4 | [Temperature log](../../mappings/openehr/reuse-temperature-questionnaire.json) | Nested repeats and a required quantity with a synthetic item code | 0 | 2 |
| duplicate-link | Append a Boolean reusing the first linkId of input-1 | `que-2` at `Questionnaire` | 1 | 2 |
| empty-group | Replace input-1 items with one childless group | `que-1` at `Questionnaire.item[0]` | 1 | 2 |

Each case lacked resource narrative (`dom-6`). Without a terminology server, the validator could not verify the language tag. The runner checks the [invariants](https://hl7.org/fhir/R4/questionnaire.html#invs) by issue ID, severity and expression in each OperationOutcome. The controls must each produce exactly one error. A successful CLI process exit alone cannot satisfy the checks.

The adverse case is intentionally valid R4. Its `scheduled-name` and `as-needed-name` questions illustrate why matching text cannot establish equivalent meaning. Only the second has `maxLength`. The `missing-details` group depends on the selected answer to `complete`. Its child would lose that condition if projected in isolation. The read-only entry count uses `calculatedExpression`, while the hidden start date uses `initialExpression`. Validation does not evaluate either FHIRPath expression.

## Reproduce the six cases

Use Python 3.12, Java 21, curl and a private cache. The recorded run used Python 3.12.14 and OpenJDK 21.0.13. Run these commands from the repository root. Set `POC_CACHE` or supply `--cache` to both invocations to override `.cache/hl7`.

```sh
set -eu
python3 scripts/validate-questionnaires.py --sdc-extensions --fetch-only
work=$(mktemp -d)
python3 scripts/validate-questionnaires.py --sdc-extensions \
  examples/reverse/inputs/medication-intake.json \
  examples/reverse/inputs/intake-constraints.json \
  mappings/openehr/reuse-demo-questionnaire.json \
  mappings/openehr/reuse-temperature-questionnaire.json \
  > "$work/reverse-fhir-validation.json"
cmp docs/research/evidence/reverse-fhir-validation.json "$work/reverse-fhir-validation.json"
```

The [runner](../../scripts/validate-questionnaires.py) downloads missing pinned files only in acquisition mode, which accepts no input resources. Validation uses local definitions in a temporary directory with `-version 4.0.1 -tx n/a -no-http-access -allow-example-urls true`. See the [base runner limits](milestone2-validation.md#validation-boundaries) and [base package lock](../../scripts/hl7-validator.lock.json).

The optional [extension lock](../../scripts/hl7-sdc-extensions.lock.json) pins the published [SDC STU 4 package](https://hl7.org/fhir/uv/sdc/STU4/package.tgz) version 4.0.0, dated 2026-03-24 and [retrieved 2026-12-18](evidence/fhir-sources.csv). The runner verifies the archive and supplies exactly two hash-checked StructureDefinitions via a local `-ig` directory. No SDC profile, operations, transitive IG package set or expression engine is loaded by this option. The standard hidden extension is in the base validation set. See [SDC expressions](https://hl7.org/fhir/uv/sdc/STU4/en/expressions.html) and the [artifact inventory](evidence/fhir-sdc-artifacts.csv).

Two additional checks were run separately from the recorded cases. Omitting `--sdc-extensions` left four unresolved-extension errors on input-2. With the flag enabled, replacing either expression's `valueExpression` object with `valueString` containing its expression text produced three errors per modified form. The original Milestone 2 runner command also reproduced its five-case report byte for byte.

## What the result establishes

The checks cover input resource structure against this offline package set. They establish neither SDC conformance nor correct rendering, population, calculation, answer validation, clinical interpretation or openEHR output. Example URLs and coding systems are local identifiers. No terminology crosswalk or independent clinical approval follows from validation.

The [medication review proposal](../../mappings/openehr/medication-review.json) links input-1's versioned synthetic `current-use` coding and exact source bytes to a possible target for human review. In the [published ADL 1.4 archetype, revision 1.0.3](https://github.com/openEHR/CKM-mirror/blob/c93bac96e1176c2d63f7645e54d0ee0313d790bb/local/archetypes/entry/observation/openEHR-EHR-OBSERVATION.medication_screening.v1.adl#L284-L310), the local element `at0027` permits a Boolean alongside other types. The [term description](https://github.com/openEHR/CKM-mirror/blob/c93bac96e1176c2d63f7645e54d0ee0313d790bb/local/archetypes/entry/observation/openEHR-EHR-OBSERVATION.medication_screening.v1.adl#L452-L456) leaves the screening context open. A reviewer must resolve the current-use window, repeated events, answer cardinality, missingness and clinical context. This proposal cannot execute. The record includes the exact Git blob and SHA-256 of the original ADL bytes, retrieval date, attribution and licensing limits. No clinical model or terminology table is bundled.
