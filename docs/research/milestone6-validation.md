# Milestone 6 validation

On 2026-12-18 the bridge reproduced eleven synthetic requests across six local operations. Every successful request generated a review envelope. Verification, Markdown review and export required the exact input and recomputed envelope. The [integration tests](../../validation/sdc/test_runtime.py) compared exported values and structure to the independently checked examples. Numeric spelling, Boolean type and array order were significant. Object order and whitespace were ignored for those comparisons. Input and exported byte hashes were checked separately.

## Results

| Layer | Result | Boundary |
|---|---|---|
| Java 21 reference library | 4,738 checks including 1,679 in the five new suites | 81 AQL, 182 population and submission, 798 expressions, 347 Observation and 271 statement checks. Includes expected refusals. |
| [CLI and contracts](../../validation/sdc/test_runtime.py) | Five integration tests passed, including 11 requests across the six routes | The [result schema](../../schemas/sdc-result.schema.json) checks shared invariants. Replay binds the full output and blocks tampering. |
| [Java, Node.js and .NET](../../examples/sdc-clients/) | Nine matching successes and six redacted refusals | Java embedding and two local process integrations on three selected cases |
| [AQL](../mappings/sdc-aql.md) | EHRbase SDK 2.37.0 parsed and re-rendered the fixed query, and two controls behaved as expected | The parser accepted a wider OR predicate. The bridge rejects it. No live query was run. |
| [Independent HL7 FHIRPath](sdc-fhirpath-validation.md) | 42 checks and four staging tests passed | The test supplies explicit variable bindings and session states. The bridge rejects integer overflow and the lowest signed 32-bit integer. |
| [HL7 Validator 7.0.10](sdc-runtime-fhir-validation.md) | 29 R4 fixture checks, zero errors, 68 warnings and 33 information messages. Eighteen malformed cases yielded all 24 expected errors. Six runner tests passed. | Selected STU 3 and STU 4 definitions. Warnings cover narratives, offline checks, synthetic coding and Condition terminology versions. |
| [Native openEHR](instance-openehr-validation.md) | Both newly submitted Compositions matched the original M5 fixtures under a typed JSON comparison | The separate SDK and XML checks run on those fixtures. No additional clinical roles, persistence or checkout from a CDR were tested. |

The [HL7 resource results](../../validation/sdc/fhir/evidence.json) and [independent expression results](../../validation/sdc/expressions/evidence.json) were reproduced byte for byte. Resource counts include individual entries as well as their Bundles and some repeated resources across editions. The independent checks use selected packages and explicit inputs. No complete SDC profile, HTTP operation, production terminology or clinical equivalence is claimed.

## What the examples establish

- The previous day's [measurement record](../../examples/sdc/population/measurements/request.json) produces two group occurrences and six answers. The [submission](../../examples/sdc/population/measurements/submit.json) supplies a new event time. Verification rejects changes to the prefill, source context or protected decimal scale. The [medicines example](../../examples/sdc/population/medicines/) preserves one absent note and a false answer.
- The [expression example](../mappings/sdc-expressions.md) preserves a changed initial answer. A missing dependency can clear a stale calculation with a warning. Both the bridge and HL7 reject an answer to a disabled item in the test case.
- [Observation extraction](../mappings/sdc-observations.md) reports three omitted remarks explicitly and preserves a count of zero. For the [self-report](../mappings/sdc-statements.md), changing the Condition to confirmed blocks the entire Bundle.
- The [M5 agreements](../mappings/clinical-data.md) do not contain the instructions needed by those two extractors. The extraction forms use different identifiers and rules. None of these tests converts a medicine label directly into a medication code.

## Repeat locally

Use Linux x86-64, Python 3.12 in a virtual environment with [the locked requirements](../../scripts/schema-requirements.txt), curl, JDK 21, Node.js 24 and .NET SDK 10.0.405. Reuse the private caches from the [data walkthrough](../tutorials/milestone5-data.md), or acquire dependencies once as follows.

```sh
set -eu
umask 077
work=$(mktemp -d)
export BRIDGE_M2="$work/m2" COMPARISON_CACHE="$work/sdk" POC_CACHE="$work/hl7"
python3 scripts/core.py --fetch classpath > /dev/null
python3 validation/instances/openehr/validate.py --fetch-only
python3 formats/validation/validate.py --fetch-only
```

The remaining commands run offline from the same shell.

```sh
python3 scripts/core.py test
python3 validation/sdc/test_runtime.py -v
bash scripts/check-sdc-clients.sh
python3 validation/sdc/aql/validate.py
python3 validation/instances/openehr/validate.py
python3 validation/sdc/expressions/test_check.py -v
python3 validation/sdc/expressions/check.py > "$work/path.json"
cmp "$work/path.json" validation/sdc/expressions/evidence.json
python3 validation/sdc/fhir/test_check.py -v
python3 validation/sdc/fhir/check.py > "$work/hl7.json"
cmp "$work/hl7.json" validation/sdc/fhir/evidence.json
```

GitHub Actions splits this work across [canonical](../../.github/workflows/canonical.yml), [instances](../../.github/workflows/instances.yml) and [formats](../../.github/workflows/formats.yml) workflows to reuse their existing dependency caches. Check [the security notes](../security/security.md) and [the licensing review](licensing-analysis.md) before changing the fixtures or distributing dependencies.
