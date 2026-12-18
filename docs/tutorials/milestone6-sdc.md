# Use the synthetic SDC workflow

A measurement can arrive with two decimal places, repeated notes, a zero step count and a later missing count. This walkthrough follows those values from a previous openEHR Composition into a new draft, then reviews a separately completed response. No server or production credential is needed. Keep all data synthetic.

## Prepare

Run at the repository root with JDK 21, curl and Python 3.12. On a fresh checkout use `python3 scripts/core.py --fetch build` to acquire the seven locked JARs. Subsequent commands use the verified local cache. Set `BRIDGE_M2` if you keep it elsewhere. Each `core.py` invocation recompiles the reference library. See [Java, Node.js and .NET](../../examples/sdc-clients/) for repeated local calls.

## 1. Start an in-progress response

```sh
set -eu
umask 077
work=$(mktemp -d)
folder=examples/sdc/population/measurements
req="$folder/request.json"
day=2026-12-18
python3 scripts/core.py sdc populate "$req" "$day" > "$work/prefill.json"
python3 scripts/core.py sdc-verify populate "$req" "$day" "$work/prefill.json"
python3 scripts/core.py sdc-explain populate "$req" "$day" "$work/prefill.json" > "$work/review.md"
cmp "$work/review.md" "$folder/review.md"
python3 scripts/core.py sdc-export populate "$req" "$day" "$work/prefill.json" > "$work/draft.json"
```

Verification reports `replayVerified` true and clinical equivalence unassessed. Compare the [review](../../examples/sdc/population/measurements/review.md) and [expected QuestionnaireResponse](../../examples/sdc/population/measurements/resource.json). Each height is read-only. A missing count can be entered and an existing count stays protected. Remarks remain editable. The age window and field policies are synthetic test settings. A renderer must apply these policies separately.

## 2. Check an explicit submission

The supplied [submission](../../examples/sdc/population/measurements/submit.json) contains the original population request, corresponding `populationId`, a separate completed response and a new execution context. The bridge never marks a draft complete for the respondent. In a local client, copy the ID from the issued envelope, retain the original population object and supply the reviewed answers and context. Use decimal-preserving JSON.

```sh
submit="$folder/submit.json"
python3 scripts/core.py sdc compose "$submit" "$day" > "$work/composed.json"
python3 scripts/core.py sdc-export compose "$submit" "$day" "$work/composed.json" > "$work/composition.json"
python3 - "$work" <<'PY'
import json, sys
from pathlib import Path
work = Path(sys.argv[1])
def tokens(f):
    return json.loads(f.read_bytes(), parse_int=lambda x: ("integer", x), parse_float=lambda x: ("decimal", x))
assert tokens(work / "composition.json") == tokens(Path("examples/data/measurements/composition.json"))
print("Composition matches with the original array order, types and decimal scale.")
PY
```

The [submission review](../../examples/sdc/population/measurements/submission-review.md) identifies retained, added, removed and changed question occurrences. Here the answers are unchanged. The new event has its own explicitly supplied start time. Keeping the historical event time in its place would change the resulting record.

## 3. Check that a protected edit fails

Shorten the last `171.20` token in a private copy of the submission. Only the completed response changes. This keeps the numeric value but loses a recorded decimal place.

```sh
python3 - "$submit" "$work" <<'PY'
from pathlib import Path
import sys
source = Path(sys.argv[1]).read_bytes()
head, token, tail = source.rpartition(b'171.20')
assert token and token in head
(Path(sys.argv[2]) / "changed.json").write_bytes(head + b'171.2' + tail)
PY
if python3 scripts/core.py sdc compose "$work/changed.json" "$day"
then
  exit 1
else
  test "$?" -eq 3
fi
```

Expect `PROTECTED_ANSWER_CHANGED` and exit 3. No partial Composition is returned. The [population tests](../../core/src/test/java/org/openehr/bridge/SdcPopulationTests.java) also insert an absent count, edit an allowed note, reject changing the protected zero and check both sides of the freshness boundary.

## Other local operations

The commands are `python3 scripts/core.py sdc OPERATION INPUT DATE` and `python3 scripts/core.py sdc-verify OPERATION INPUT DATE RESULT`. Use `sdc-explain` or `sdc-export` with the same four arguments as verification. Supply an ISO run date and the exact saved JSON envelope as `RESULT`. All output goes to standard output. Check the exit code before consuming it. Keep response bodies, traces and hashes out of application logs.

| Operation | Example input | Review output |
|---|---|---|
| `aql` | [Captured result](../../examples/sdc/aql/request.json) | [Check fixed query and identity](../mappings/sdc-aql.md) before considering any candidate |
| `populate` | [AQL-backed workflow](../../examples/sdc/population/measurements/request-aql.json) or [local medicines](../../examples/sdc/population/medicines/request.json) | [In-progress response](../mappings/sdc-population.md) and edit policy |
| `compose` | [Medicines submission](../../examples/sdc/population/medicines/submit.json) | A draft native openEHR Composition for one explicitly completed form |
| `expressions` | [Packet request](../../examples/sdc/expressions/request.json) | [Initial answer, calculated total and conditions](../mappings/sdc-expressions.md) in a separate R4 form |
| `observations` | [STU 3](../../examples/sdc/observations/request-stu3.json) or [STU 4 readings](../../examples/sdc/observations/request.json) | [Three Observations](../mappings/sdc-observations.md), with omitted or excluded answers in the trace |
| `statements` | [STU 4 self-report](../../examples/sdc/statements/request.json) | [MedicationStatement and unconfirmed Condition](../mappings/sdc-statements.md) |

The last two operations produce **transaction previews with actionable POST entries**. Keep them offline. Their forms have distinct instructions and identities. Do not change the canonical of an M5 response to pass it through another extractor.

These are local operations. They expose no remote `$populate` or `$extract` service. See [ADR 0010](../adr/0010-sdc-runtime.md), [the independent checks](../research/milestone6-validation.md) and [security limits](../security/security.md) before integrating a client.
