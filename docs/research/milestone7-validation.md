# Milestone 7 validation

On 2026-12-18, [local discovery](../tutorials/milestone7-semantic.md) distinguished two identically labelled history items, found two equipment references and withheld an unbound temperature reading. A synthetic review produced a [versioned rule set](../../mappings/openehr/semantic-equipment-test.json) that the earlier reuse planner consumed without a provider. This tests engineering controls. It cannot establish clinical equivalence.

## Observations

| Case | Structural match | Question-code evidence | Outcome |
|---|---|---|---|
| [Personal and family history](../../examples/semantic/history/review.md) | Both targets have the same label, type, occurrences and local node ID | Only the personal-history triple matches | One proposal. The other target cannot be approved. |
| [Equipment](../../examples/semantic/review.md) | Two questions, four pairs, two compatible pairs | Two unconditional scoped R4 ConceptMap assertions | Two proposals and two withheld pairs. The simulated human decision produces two conditional review references. |
| Equipment with no map | The same two compatible pairs | None | Zero eligible pairs. Reusing the earlier decision file fails. |
| [Real WT and synthetic temperature log](../mappings/archetype-reuse.md#temperature-log) | One quantity with the same two repeat scopes | No reviewed target coding | Score 100/100 from an explicit alias. Unresolved. Both unit constraints remain visible and the provider request has no candidates. |

[HL7 Validator 7.0.10](semantic-fhir-validation.md) found zero errors and nine warnings on four R4 resources. Warnings cover missing narratives, offline language checks and unavailable synthetic systems. Three malformed inputs yielded the three expected errors. The validator also accepted a broader target and a different source version. The bridge tested the **exact same probe bytes** against their recorded digests. The broader target removed the first equipment proposal. Changing the source version removed both. Neither probe could reuse the original decision record.

## Checks run

| Layer | Result |
|---|---|
| `python3 scripts/core.py test` | 5,095 Java checks passed, including 357 new checks across the index (58), terminology (121), optional provider (88) and review workflow (90). |
| [Independent schema and CLI checks](../../validation/semantic/test_workflow.py) | Seven tests passed. Includes Python Draft 2020-12 checks, both Markdown reports, three decision and replay commands, the older consumer and the captured provider example. |
| [Public template](../../validation/semantic/test_temperature.py) | One additional integration test passed. The optional Java index run adds seven checks for the cache-only model. |
| [Client harness](../../scripts/check-semantic-clients.sh) | Six successful calls and six redacted refusals across Java, Node.js and .NET. A separate CLI check recomputed the discovery ID on both integer-only cases. |
| [Independent R4 evidence](../../validation/semantic/fhir/evidence.json) | Three staging tests passed and offline regeneration matched the recorded bytes. No live terminology service. |

The integration tests include a deliberately conflicting library, stale and incomplete reviews, multiple approved writers, identical labels with different subjects, altered scope, unsupported coding and a provider reply presented as a review. Two individually valid paths that assign different data containers to one EVALUATION failed the whole-template check. A rejected question or a one-byte change to an exported mapping prevents successful verification.

No real patient data, external AI model, authenticated reviewer, CDR, CKM search or terminology expansion participated. The independent validator checks FHIR syntax and selected invariants. The reuse planner shares code with the index. No OPT was generated, no new openEHR clinical model was validated and no independent clinical interpretation was tested.

## Repeat locally

Use a protected checkout on Linux x86-64 with JDK 21, Python 3.12 in a virtual environment with [locked requirements](../../scripts/schema-requirements.txt), Node.js 24, .NET SDK 10.0.405 and curl. Reuse verified caches or run this acquisition block once. Keep all third-party inputs outside the repository.

```sh
set -eu
umask 077
work=$(mktemp -d)
export BRIDGE_M2="$work/m2" POC_CACHE="$work/hl7" COMPARISON_CACHE="$work/comparison"
python3 scripts/core.py --fetch classpath > /dev/null
python3 scripts/validate-questionnaires.py --fetch-only
python3 scripts/comparison-fixtures.py --fetch
```

The remaining checks use the populated local caches. The [canonical workflow](../../.github/workflows/canonical.yml) checks the core and clients. The [format workflow](../../.github/workflows/formats.yml) uses the SDK fixture and the independent validator.

```sh
python3 scripts/core.py test
python3 validation/semantic/test_workflow.py -v
python3 validation/semantic/test_temperature.py -v
java -Xmx256m -cp ".cache/core/classes:$(python3 scripts/core.py classpath)" \
  org.openehr.bridge.SemanticIndexTests "$COMPARISON_CACHE/inputs/multi_occurrence.json"
bash scripts/check-semantic-clients.sh
python3 validation/semantic/fhir/test_check.py -v
python3 validation/semantic/fhir/check.py > "$work/evidence.json"
cmp "$work/evidence.json" validation/semantic/fhir/evidence.json
python3 scripts/check-docs.py
```

For the actual policy and limits read [ADR 0011](../adr/0011-semantic-review.md), the [mapping contract](../mappings/semantic-review.md), [security notes](../security/security.md) and [licensing assessment](licensing-analysis.md).
