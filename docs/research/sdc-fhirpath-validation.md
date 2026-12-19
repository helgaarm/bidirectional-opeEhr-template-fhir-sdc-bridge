# Milestone 6 · Independent FHIRPath checks

The R4 engine bundled with [HL7 Validator CLI 7.0.10](https://github.com/hapifhir/org.hl7.fhir.core/releases/tag/7.0.10) reproduced the initial answer and calculated total in the [synthetic result](../../examples/sdc/expressions/resource.json) for both SDC releases. It also returned `true` for the enablement expression after calculation. The [execution record](../../validation/sdc/expressions/evidence.json) contains **42 checks** and SHA-256 digests of the engine JAR and all three fixture files. The run used OpenJDK 21.0.13 and Python 3.12.14 on 2026-12-18 UTC.

## What ran

The [Java probe](../../validation/sdc/expressions/CheckFhirPath.java) calls `org.hl7.fhir.r4.fhirpath.FHIRPathEngine` directly with the compiled R4 **4.0.1** model. It runs without the bridge parser or evaluation code on its classpath. It checks each declaration's extension, language and exact source against fixed constants in the probe. Only those constants and fixed controls reach the engine.

The [SDC 3.0.0 request](../../examples/sdc/expressions/request-stu3.json) and [SDC 4.0.0 request](../../examples/sdc/expressions/request.json) use identical expressions. For each request, the probe supplies the launch Patient, evaluates the root variable against the input QuestionnaireResponse and binds the resulting collection as `%requested`. It reads back the two generated answers with separate paths on the expected result and checks type, cardinality and value. That result supplies `%resource` for enablement. This gives six checks per release.

| Declaration | Exact FHIRPath source | Observed singleton |
|---|---|---|
| Initial answer for active | `%patient.active` | Boolean false |
| Root variable requested | `%resource.item.where(linkId = 'packets').answer.value` | Integer 2 |
| Calculated total | `%requested + %resource.item.where(linkId = 'spares').answer.value` | Integer 2 |
| Enable combined | `%resource.item.where(linkId = 'total').answer.value > 1` | Boolean true |

The probe supplies the two response states and the bindings explicitly. It tests the expressions in those states. It does not implement SDC scheduling or verify the core `enableWhen` rule, initial-answer retention, recalculation order, profile conformance, UI behaviour or clinical meaning. The [bridge evaluator](../../core/src/main/java/org/openehr/bridge/SdcExpressions.java) handles the supported session rules. Its [session tests](../../core/src/test/java/org/openehr/bridge/SdcExpressionTests.java) compare the generated response to the same result fixture and verify the enablement decisions.

## Shared controls and limits

Thirty further checks use the SDC 4.0.0 example and in-memory mutations. Several mutations deliberately exceed the bridge input subset.

| Probe | Engine observation |
|---|---|
| Presence | `false` and `0` both satisfy `.exists()`. A missing total gives an empty collection for the comparison and `false` for `.exists()`. A total of 1 yields the Boolean `false` for enablement. |
| Arithmetic | Adding zero to zero yields integer 0. Raising spares to 3 gives 5. Missing either operand gives an empty collection. Parentheses change `2 + 1 * 3` from 5 to 9 when the addition is grouped. The controls also cover subtraction and all six comparison operators in the subset. |
| Scope | An unbound `%requested` raises `PathEngineException`. A bound empty collection propagates through addition. A fresh Patient with no active value yields empty, then setting active to true yields true. Even with focus on a group containing a second packets item, the direct `%resource.item` path returns the root value alone. |
| Cardinality and syntax | Two answers produce the ordered collection 2, 3. Adding that collection raises `PathEngineException`. The incomplete `%requested +` raises `FHIRLexerException`. |

**Empty enablement depends on the guide.** The `missing-enable` check records the raw empty collection. In the [SDC 4.0.0 package](https://hl7.org/fhir/uv/sdc/STU4/package.tgz), `package/StructureDefinition-sdc-questionnaire-enableWhenExpression.json` explicitly interprets empty as false. The [3.0.0 package](https://hl7.org/fhir/uv/sdc/STU3/package.tgz) describes a non-Boolean result as a design error with undefined renderer behaviour and gives no explicit empty-set exception in that definition. Disabling the item for an empty result in 3.0.0 is a local bridge policy. Both package digests match the [release inventory](../../formats/sdc/inventory.json).

**The integer boundaries differ.** In this engine build, `2147483647 + 1` returns empty and `0 - 2147483647 - 1` returns integer −2147483648. The [bridge subset](../../core/src/main/java/org/openehr/bridge/SdcExpressionPath.java) rejects both as `SDC_INTEGER_RANGE` to keep values between −2147483647 and 2147483647. An overflow must remain distinguishable from a missing answer. These two probes document implementation behaviour and limit any equivalence claim.

## Sources and reproducibility

The [source register](evidence/fhir-sources.csv) records 2026-12-18 retrievals and digests for [R4 FHIRPath](https://hl7.org/fhir/R4/fhirpath.html), [R4 Expression](https://hl7.org/fhir/R4/metadatatypes.html#Expression), [SDC 3.0.0 expressions](https://hl7.org/fhir/uv/sdc/STU3/expressions.html), [SDC 4.0.0 expressions](https://hl7.org/fhir/uv/sdc/STU4/en/expressions.html) and [SDC 4.0.0 behaviour](https://hl7.org/fhir/uv/sdc/STU4/en/behavior.html). The [FHIRPath registry](https://hl7.org/fhirpath/package-list.json) distinguishes normative 2.0.0 and trial-use 3.0.0. The tests cover fixed examples of the bridge's selected syntax. They establish no general engine conformance to either language release. The R4 `SimpleWorkerContext` class is marked for removal in this build. Recheck the API and the observed outcomes before changing the validator pin.

Use Python 3.12 and JDK 21 from the repository root. The default cache is `.cache/hl7`. Set `POC_CACHE` to use another private cache. If the [pinned validator](../../scripts/hl7-validator.lock.json) is absent, the existing acquisition command `python3 scripts/validate-questionnaires.py --fetch-only` downloads it together with the shared packages. Acquisition is separate from the offline check.

```sh
set -eu
python3 validation/sdc/expressions/test_check.py -v
work=$(mktemp -d)
python3 validation/sdc/expressions/check.py > "$work/fhirpath.json"
cmp validation/sdc/expressions/evidence.json "$work/fhirpath.json"
```

The four [staging tests](../../validation/sdc/expressions/test_check.py) cover an edited expression, a linked fixture, a linked JAR and a changed JAR. The [runner](../../validation/sdc/expressions/check.py) accepts only a cache option. It verifies the fixed synthetic files and a private copy of the JAR before launching Java with a 256 MiB heap and a 60-second timeout. The probe sets HL7 managed web access to `PROHIBITED` and supplies no host services, terminology server or external resolver. These are application controls. They provide no operating-system network isolation. No SDC packages or live resources are loaded. The runner suppresses raw JVM diagnostics and reports the fixed cases only after all checked outcomes match.
