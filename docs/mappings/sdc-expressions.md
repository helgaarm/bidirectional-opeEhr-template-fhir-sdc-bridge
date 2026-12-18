# Evaluating a synthetic Questionnaire while it is being filled in

The [expression evaluator](../../core/src/main/java/org/openehr/bridge/SdcExpressions.java) runs one step of an **unpersisted, in-progress** FHIR R4 4.0.1 form session. The [SDC 3.0.0 request](../../examples/sdc/expressions/request-stu3.json) and [SDC 4.0.0 request](../../examples/sdc/expressions/request.json) produce the same [expected draft](../../examples/sdc/expressions/resource.json). The two forms share the test canonical and business version. Keep the selected release and exact source with each result. The STU 4 form additionally declares the semantic version algorithm.

| Test rule | Result on initialization |
| --- | --- |
| `initialExpression` reads `%patient.active` | The editable answer is Boolean false. Confirm the supplied value. |
| Questionnaire-level `variable` reads the packets answer | `%requested` holds integer 2. |
| `calculatedExpression` adds the spare packets | The read-only total is 2. Zero spares is a supplied answer. |
| `enableWhenExpression` tests total greater than 1 | The combined-packets question is enabled and unanswered. |
| Core `enableWhen` tests active equal to false | The review question is enabled and unanswered. |

The output leaves absent, unanswered questions out of the response. Their enablement decisions appear in the trace. No answer is inferred from a label.

## Replay and edit

From the repository root with Java 21 and the [locked classpath](../../scripts/core.py) available, run the following commands. The date identifies this run. It does not supply an answer or change the response's authored time.

```sh
set -eu
work=$(mktemp -d)
src=examples/sdc/expressions/request.json
python3 scripts/core.py sdc expressions "$src" 2026-12-18 > "$work/step.json"
python3 scripts/core.py sdc-verify expressions "$src" 2026-12-18 "$work/step.json"
python3 scripts/core.py sdc-explain expressions "$src" 2026-12-18 "$work/step.json"
python3 scripts/core.py sdc-export expressions "$src" 2026-12-18 "$work/step.json" > "$work/draft.json"
python3 scripts/core.py sdc expressions examples/sdc/expressions/request-stu3.json 2026-12-18
```

To try changing an initial answer and a dependency within that session, continue in the same shell.

```sh
python3 - "$src" "$work" <<'PY'
import json, sys
from pathlib import Path
folder = Path(sys.argv[2])
request = json.loads(Path(sys.argv[1]).read_text())
request["phase"] = "recalculate"
request["response"] = json.loads((folder / "draft.json").read_text())
items = {i["linkId"]: i for i in request["response"]["item"]}
items["active"]["answer"][0]["valueBoolean"] = True
items["packets"]["answer"][0]["valueInteger"] = 1
(folder / "edit.json").write_text(json.dumps(request))
PY
python3 scripts/core.py sdc expressions "$work/edit.json" 2026-12-18
```

The edited active answer remains true, the total becomes 1 and both follow-ups become disabled. An existing answer to either disabled question blocks the step with `SDC_DISABLED_ANSWER`. Review the conflict before changing the response.

## Session contract

The caller supplies `sdcVersion`, `phase`, `launch`, `questionnaire` and `response` on each call. [SdcBridge](../../core/src/main/java/org/openehr/bridge/SdcBridge.java) checks the original UTF-8 bytes, duplicate fields, number tokens and size limits. Use its raw byte interface for external input. The internal tree evaluator assumes those checks have already run.

- **initialize** is for first generation only. Apply each unconditional initial expression once, only for an absent item. Preserve an existing answer or an explicitly empty item. Return `SDC_INITIAL_REVIEW` for a prefill. A conflicting previously supplied calculated value stops initialization.
- **recalculate** is for the same open session after an edit. Keep the exact form, launch and release. Do not rerun initials, including after an answer was removed. Recompute all read-only calculations in dependency order. Report a changed answer as `SDC_CALCULATION_UPDATED`. An empty result clears any stale calculated answer with `SDC_STALE_CALCULATION_CLEARED`. Removing an empty disabled item gives `SDC_DISABLED_EMPTY_ITEM_REMOVED`.
- **Session history** belongs to the caller. This stateless demo cannot prove a previous phase, detect a forged edit to a calculated value or distinguish a persisted override from a stale value. Only computed items have `readOnly: true`. It excludes editable calculations, reopening stored responses and defaults on conditionally enabled questions. Reopening requires separate override detection as described in the [STU 4 expressions guidance](https://hl7.org/fhir/uv/sdc/STU4/en/expressions.html).
- **Trace** records source JSON Pointers, roles, statuses and SHA-256 over compact Jackson UTF-8 JSON at each pointer, retaining field order. Inputs include the complete definition, launch, incoming response, phase and guide. Each expression pointer addresses its original `valueExpression`. The report separately hashes the exact request bytes. Retain them privately for replay. Even digests and enablement can disclose information. Use synthetic inputs only.

## Allowed data and expressions

The request shapes are closed. Supply one draft Questionnaire with an ID, a URL under `https://example.org/fhir/Questionnaire/` ending in that ID, a three-part numeric version and 1–64 flat, non-repeating Boolean or integer questions. Each question requires printable ASCII text of 1–256 characters and a unique link ID matching `[A-Za-z][A-Za-z0-9_-]{0,63}`. Provide the exact `url|version`, response ID, subject and an authored timestamp through seconds with known offset. Each supplied response item must follow form order with matching text if present and zero or one answer of the correct type. Omit the answer array for an unanswered item. Repeated or nested content, unsupported fields, static defaults, modifier extensions, mismatched metadata and extra answers stop the step.

The first root extension declares a single `patient` launch context of type Patient, using the SDC launchContext CodeSystem. Its supplied resource needs a `synthetic-` ID matching the response subject. Only `active` is optional. STU 4 requires `artifact-versionAlgorithm` with `semver` Coding here. STU 3 omits it. Up to eight [R4 variable](https://hl7.org/fhir/R4/extension-variable.html) declarations may refer to earlier declarations or form answers. Names match `[a-z][a-zA-Z0-9_]{0,31}` and cannot collide with reserved names or one another. Variables are scoped to the supplied Questionnaire. Enablement and calculations use launch information only through answers, preventing direct or aliased reads of a changing launch environment.

The [typed parser](../../core/src/main/java/org/openehr/bridge/SdcExpressionPath.java) accepts only inline `text/fhirpath` using selected FHIRPath 2.0.0 constructs on the R4 model.

| Construct | Meaning |
| --- | --- |
| `%resource.item.where(linkId = 'packets').answer.value` | Read the answer for one known link ID in the working root response. The only permitted string literal is the link ID in this path. |
| `%patient.active`, `%requested` | Read the declared launch field or a bound root variable. No implicit context lookup. |
| `true`, `false`, unsigned integer literals, parentheses | Negative values can come from answers or subtraction. Unary signs are outside this grammar. |
| `.exists()`, `*`, `+`, `-`, `>`, `>=`, `<`, `<=`, `=`, `!=` | Presence, integer arithmetic, integer ordering and like-typed equality in descending precedence groups. No coercion. |
| One core `enableWhen` or one `enableWhenExpression` | Core admits `exists` with a Boolean, equality and integer ordering. Expression results must be Boolean or empty. |

Absence is an empty collection. Binary operations propagate it. Both false and zero satisfy `.exists()`. An empty enablement expression disables the item. [STU 4](https://hl7.org/fhir/uv/sdc/STU4/en/StructureDefinition-sdc-questionnaire-enableWhenExpression.html) states this explicitly. [STU 3](https://hl7.org/fhir/uv/sdc/STU3/StructureDefinition-sdc-questionnaire-enableWhenExpression.html) leaves non-Boolean renderer behaviour undefined, so this local policy emits `SDC_STU3_EMPTY_ENABLEMENT`.

The parser limits each expression to 512 characters, 128 tokens and 16 nested parentheses. Integer inputs and every intermediate result must lie between −2147483647 and 2147483647. Overflow refuses the entire operation. Compilation checks all references, target types and dependency cycles before evaluating any branch, including skipped defaults. Each variable or question is evaluated at most once per step. There is no text substitution, host-language evaluation, network access, reference resolution, terminology lookup, CQL or FHIR query execution.

## Evidence and limits

The [source register](../research/evidence/fhir-sources.csv) records HL7 release URLs, retrieval times on 2026-12-18 UTC and hashes. This implementation uses the published [R4 4.0.1](https://hl7.org/fhir/R4/fhirpath.html), [SDC 3.0.0](https://hl7.org/fhir/uv/sdc/STU3/expressions.html) and [SDC 4.0.0](https://hl7.org/fhir/uv/sdc/STU4/en/expressions.html) guidance and the extension definitions from both locked [guide archives](sdc-versions.md). The [FHIRPath registry](https://hl7.org/fhirpath/package-list.json) identifies the normative language release separately.

Run `python3 scripts/core.py test` for the [session, boundary, equivalence and refusal tests](../../core/src/test/java/org/openehr/bridge/SdcExpressionTests.java). Separate [HL7 FHIRPath checks](../research/sdc-fhirpath-validation.md) reproduced the example results and found differing behaviour at both integer boundaries. [Offline FHIR validation](../research/sdc-runtime-fhir-validation.md) checked the supplied resources against R4 and selected extensions. Neither check establishes full SDC profile, language, renderer or clinical equivalence. Every run carries `SDC_EXPRESSION_SUBSET`.
