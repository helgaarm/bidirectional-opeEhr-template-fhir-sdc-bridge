# Offline AQL source for synthetic population

The [AQL adapter](../../core/src/main/java/org/openehr/bridge/SdcAql.java) checks a simulated openEHR query result and returns candidate Compositions. The [population step](../../core/src/main/java/org/openehr/bridge/SdcPopulation.java) then validates every candidate against its execution context, exact Questionnaire, mapping and draft OPT before applying the age and conflict policy. The source adapter never opens a connection, accepts credentials, or executes input expressions.

## Reproduce the measurements example

Run from the checkout with JDK 21 and the [core dependencies](../../core/dependencies.sha256) available. For initial dependency acquisition use `python3 scripts/core.py --fetch classpath`. The commands below operate on local, synthetic files.

```sh
work=$(mktemp -d)
capture=examples/sdc/aql/request.json
python3 scripts/core.py sdc aql "$capture" 2026-12-18 > "$work/result.json"
python3 scripts/core.py sdc-verify aql "$capture" 2026-12-18 "$work/result.json"
python3 scripts/core.py sdc-export aql "$capture" 2026-12-18 "$work/result.json" > "$work/candidates.json"
python3 scripts/core.py sdc populate examples/sdc/population/measurements/request-aql.json 2026-12-18 > "$work/populated.json"
```

The [capture](../../examples/sdc/aql/request.json) produces [one candidate](../../examples/sdc/aql/resource.json) with both readings, a zero count, ordered notes and the original `171.20` scale. The [population request](../../examples/sdc/population/measurements/request-aql.json) embeds the entire capture at `source.aql` so that the bridge checks it again. Supply a separate context for each snapshot ID. The event starts at 10:00, the source response was authored at 10:30, and population occurs at 11:00 on 18 December 2026, all with offset +01:00. A Composition carries no FHIR response authored time.

## Fixed query and identity

The local `synthetic-compositions` agreement 1.0.0 uses this single ad hoc query. The [example](../../examples/sdc/aql/request.json) gives the exact one-line spelling. The Java method `SdcAql.query(caseName)` builds the expected body without concatenating any parameter into the query.

```sql
SELECT e/ehr_id/value AS ehr_id, c AS composition
FROM EHR e CONTAINS COMPOSITION c
WHERE e/ehr_id/value = $ehr_id AND c/archetype_details/template_id/value = $template_id
```

| Request field | Required value |
| --- | --- |
| `case` | `measurements` or `medicines`, selecting one [M5 agreement](clinical-data.md) |
| `sdcVersion`, `queryVersion` | `4.0.0` and `1.0.0` respectively. The second value identifies the local query revision. |
| `subject` | `Patient/synthetic-1`, assigned to the single fixture EHR `11111111-1111-4111-8111-111111111111` |
| `query` | Exact `q` string and `query_parameters` object with only `ehr_id` and `template_id`. The latter is `bridge-draft-8bfaf4238cd722a5.v0` for measurements or `bridge-draft-6ce605cf090dac92.v0` for medicines. |
| `resultSet` | Exact original `q`, `columns` and `rows`. The capture excludes optional server metadata, links and paging. |
| `snapshotIds` | One unique local ID per row in order, `snapshot-1` through `snapshot-99`, without leading zeros |

The two ordered column descriptions are `{"name":"ehr_id","path":"/ehr_id/value"}` and `{"name":"composition"}`. A bare variable projects the entire Composition. The second column therefore omits the optional path. Each row must be a two-cell array with the fixture EHR string and an RM 1.1.0 Composition. The adapter checks its template ID, both Composition and EVALUATION archetype identifiers and the single entry's exact `PARTY_SELF` subject. A mixed EHR, mismatched template, or malformed row rejects the whole capture. Every returned candidate still needs the complete M5 check, including all answer values and the event context.

An empty result preserves absence. Up to eight rows are retained including duplicates with distinct snapshot IDs. Nine or more fail without truncation. No `ORDER BY`, `DISTINCT` or `LIMIT` is applied. Row order is preserved for traceability and conveys no priority. An external source could omit a conflicting row. The adapter cannot establish completeness, a version history, access rights or patient identity. Snapshot IDs identify rows within the capture. Persisted Composition UIDs and versions are out of scope.

## Interpreting provenance

- `provenance` identifies the query, AQL and REST releases, template and row count. `querySha256` hashes the UTF-8 query text. `parametersSha256` and `resultSetSha256` hash compact JSON with sorted object properties, preserved array order and decimal scale.
- Each trace row binds the snapshot ID and Composition digest to two JSON pointers. For row zero, `/resultSet/rows/0/1` starts at the capture and `/sources/0/composition` starts at the candidate resource. Population carries these links under `aqlTrace` and `aqlProvenance`.
- The outer report binds the original request bytes and compact exported resource. Replay recomputes the envelope. Anyone can construct a synthetic capture with matching hashes. Neither a digest nor the `PARTY_SELF` role authenticates a patient, an EHR or an external execution.

Use `SdcBridge.run("aql", inputBytes, date)` for raw JSON. Its input limit is 512 KiB, and each compact Composition is limited to 256 KiB. Preserve decimal spelling when embedding the capture. The [adapter tests](../../core/src/test/java/org/openehr/bridge/SdcAqlTests.java) exercise both models, query widening, forged identifiers, result structure, size, row limits and decimal precision. No clinical equivalence, live retrieval, SDC expression execution through AQL, or write capability follows from these checks.

## Evidence and independent syntax check

Reviewed the published [AQL 1.1.0](https://specifications.openehr.org/releases/QUERY/Release-1.1.0/AQL.html) §§3.5 and 3.13 on parameters, projection and ordering, and [ITS-REST 1.1.0 Query API](https://specifications.openehr.org/releases/ITS-REST/Release-1.1.0/query.html) on single-EHR queries, ad hoc POST bodies and RESULT_SET. Both documents were retrieved on 2026-12-18. The [source register](../research/evidence/openehr-sources.tsv) records their hashes as `aql` and `aqlrest`. Requiring the echoed query and exact column metadata is a local restriction.

On 2026-12-18 the [independent parser probe](../../validation/sdc/aql/ValidateAql.java) passed with [EHRbase SDK AQL 2.37.0](https://repo.maven.apache.org/maven2/org/ehrbase/openehr/sdk/aql/2.37.0/aql-2.37.0.pom) and ANTLR 4.13.2. The SDK parsed the SELECT, preserved its tree after rendering and reparsing, and exposed both equality parameters joined by AND. An incomplete predicate failed. Replacing AND with OR parsed successfully but widened the query, which the bridge rejects. Parsing supplies no evidence of server execution, path evaluation or the origin of a returned row.

The [runner](../../validation/sdc/aql/validate.py) passes only the digest-pinned query text to the SDK. The [existing Java runtime lock](../../comparison/java/runtime.tsv) records dependency hashes and declared licences, including Apache 2.0 for the SDK and BSD-3-Clause for ANTLR. Use a private cache outside the checkout. Only the acquisition command requires network access.

```sh
export COMPARISON_CACHE="${COMPARISON_CACHE:-$(mktemp -d)}"
python3 scripts/comparison-java.py --fetch
python3 validation/sdc/aql/validate.py
```
