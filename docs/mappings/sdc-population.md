# Populating and submitting synthetic answers

The [population adapter](../../core/src/main/java/org/openehr/bridge/SdcPopulation.java) starts a new FHIR R4 4.0.1 response for either the [measurements](../../examples/sdc/population/measurements/) or [medicines](../../examples/sdc/population/medicines/) form. An application must retain the population request, its ID and its field policies. A QuestionnaireResponse alone lacks those controls.

The bridge applies the published [STU 3](https://hl7.org/fhir/uv/sdc/STU3/populate.html) and [STU 4](https://hl7.org/fhir/uv/sdc/STU4/en/populate.html) guidance on verifiable links between questions and data, repeated source values and a partially answered response. The [source register](../research/evidence/fhir-sources.csv) records retrieval on 2026-12-18. The release archives for [3.0.0 and 4.0.0](sdc-versions.md) contain distinct operation signatures. This **local direct adapter** uses the existing openEHR mappings in place of a FHIR server. The unchanged forms have no embedded query or SDC conformance claim. No HTTP operation, Observation lookup or AQL expression inside a Questionnaire is implied.

## Population request

See the [contract](../../schemas/sdc-population.schema.json) and the referenced [instance context](../../schemas/instance-context.schema.json). Register both by their local `$id`. The Java checks also verify exact numeric tokens, hashes, temporal relationships and each entire clinical instance.

| Input | Rule |
|---|---|
| `sdcVersion` and `case` | Select `3.0.0` or `4.0.0` and the exact M5 agreement. Each binds a form business version to a specific template and path set. |
| `launch` | Require `Patient/synthetic-1` and a timestamp with seconds and a known offset. This is the authored time of the draft. The command's date identifies the technical run only. |
| `source.records` | Zero to eight ordered local entries with distinct snapshot IDs and canonical RM 1.1.0 Compositions. |
| `source.aql` | Alternative for 4.0.0 only. Check the [fixed AQL capture](sdc-aql.md), template, EHR, row IDs, case, subject and release. No arbitrary queries or interactive server calls. |
| `contexts` | One complete historical execution context per snapshot ID. Revalidate the corresponding Composition, even if stale. The fixture binding cannot prove patient identity. |
| `policy` | Explicit event-age window, stale action, conflict rule and one mode for every mapped question. There are no implicit defaults. |

The [measurement example](../../examples/sdc/population/measurements/request.json) carries a historical event on December 17 at 10:00 +01:00. Its original response was authored at 10:30. The draft is created on December 18 at 10:15, **87,300 seconds after the event**. The example's 48-hour limit is a test value. Permissible clinical windows require a separate review.

1. Require `startTime` ≤ source `authored` ≤ launch `authored` by instant for **every** source, including those later excluded. An event after its source response blocks with `EXECUTION_CONTEXT_REFUSED`. A source authored after launch blocks with `FUTURE_SOURCE`. Evaluate age from `startTime` with no rounding. The upper bound of `maxAgeHours` is inclusive and the configured interval must be 0–8,760 hours.
2. `stale: reject` stops on any stale record. `stale: exclude` records its digest and exclusion. If none remain, the output is an in-progress response without items and with `NO_ELIGIBLE_SOURCE`.
3. With two or more eligible records, `conflict: reject` stops even if the answers look alike. `conflict: newest` requires a unique latest event. Ties stop the run. The selected whole record supplies every answer. The adapter never combines records or treats row order as recency.
4. Preserve repeated groups, answer order, units, explicit zero, false, optional absence and decimal precision using the [M5 rules](clinical-data.md). Review `sources` for the decisions and `trace` for the source ID, scoped paths, occurrence indices and edit flags. Any AQL provenance refers to the nested capture. The original request holds the clinical timestamps.

## Field policy and completion

| Mode | Existing answer | Missing answer |
|---|---|---|
| `editable` | Allow edits and removal of optional answers | Allow entry |
| `read-only` | Require all values and their order and scale to stay unchanged | Keep absent |
| `when-absent` | Protect the entire answer list in this occurrence | Allow entry here only |

These policies belong to the local workflow. They do not modify the Questionnaire, and an unrelated renderer cannot derive them from the response. A read-only required field without source data cannot be completed. Use an explicitly authorized fallback policy before starting a new session.

The [submission](../../examples/sdc/population/measurements/submit.json) repeats the exact population inputs with their `populationId`. The ID binds the engine version, mapping digest and the sorted, compact population request and prefilled resource. Array order and decimal scale remain significant. Submit a separate completed response plus a validated execution context for **the new event**. Its response time must be at or after both launch and the supplied event start. The event may have begun before launch. Freshness is checked at launch. A later completion needs separate review for stale or misattributed answers. The bridge checks all answers against the exact form and the generated Composition against its constrained source representation. The independent SDK and template checks are a separate fixture test.

The edit comparison uses the link ID under each parent group occurrence. Inserting an absent step count leaves the later remark attached to the same reading. Altering `171.20` to `171.2` changes the protected answer's precision and stops the run. An optional editable answer can disappear, with the change reported in `edits`. The M5 shapes have no stable persistent row IDs. Ordinal position identifies an occurrence within this isolated submission. This cannot reconcile concurrent changes, track identity across reordered equal-valued groups or provide database update keys.

`compose` returns a local draft EVALUATION inside an event COMPOSITION. It carries a fresh submission trace, the source decisions, edit summary and M5 report. It does not update the previous Composition. The bridge accepts caller-supplied synthetic assertions. It cannot authenticate a policy, verify a clinical review or prove capture completeness. Treat both inputs and results as sensitive. See [the walkthrough](../tutorials/milestone6-sdc.md) and [refusal tests](../../core/src/test/java/org/openehr/bridge/SdcPopulationTests.java).
