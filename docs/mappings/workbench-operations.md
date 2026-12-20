# Local workbench operations

The [Java worker](../../web/server/Workbench.java) handles one synthetic request per process. The [loopback server](../../web/server/serve.py) pipes in a UTF-8 JSON object and reads a single compact JSON reply. The worker takes no command-line arguments. Run it in a trusted checkout with the project’s locked schemas, policies and classpath. The server routes optional ADL, OPT and OET readers separately.

The workbench validates the [conversion warning](../specifications/conversion-warning.md) and displays it once for each cross-standard result. The complete result includes the structured notice. Standalone targets contain only native content.

## Command fields

Every request includes `op` and `source`. Provide each document as its complete UTF-8 **text** in a JSON string. Use an array of such strings for `templates`. The worker rejects extra fields, duplicate keys, trailing JSON, invalid UTF-8 and mismatched types. No Java command accepts a file path, URL to retrieve, saved result, provider or executable. The separate [optional archetype operation](../../web/server/README.md) requires the actual R4 reverse result for independent replay before Archie export.

| `op` | `source` | Other fields | Result and possible target |
| --- | --- | --- | --- |
| `inspect` | WT 2.3 or Questionnaire | `format`, `release` | WT summary with issues, or FHIR model with issues and excluded item IDs. No target. |
| `convert` | WT 2.3 or Questionnaire | `format`, `release`, `mode`, `date` | Conversion envelope with manifest, coverage and losses. A replayed draft may supply a Questionnaire or OPT XML. |
| `discover` | Independent R4 Questionnaire | `catalog`, `templates`, optional `conceptMap` | Complete discovery including alternatives and blockers. No target. |
| `suggest` | Independent R4 Questionnaire | Same as `discover` | Local synthetic suggestions and abstentions for a fresh discovery. No target. |
| `review` | Independent R4 Questionnaire | Same as `discover`, plus `decisions` and `pin` | Review receipt. Only a verified receipt supplies a review-only mapping. |
| `mapping-inspect` | Exact mapping workspace package | None | Verified model identities, qualified endpoints and coverage/capability for each route. No target. |
| `mapping-observe` | Synthetic COMPOSITION JSON | None | Supported observed structure, without instance values or inferred constraints. No target. |
| `mapping-plan` | Mapping request with exact package, route and direction | None | Exact plan string and lock when an adapter is available. Otherwise a blocked report and no plan. |
| `mapping-run` | Mapping request with exact plan, input(s) and context | None | Run receipt and exact native target or verified multiple-target package. Blocked runs have no target. |
| `mapping-roundtrip` | Run request plus exact return plan and separate return context | None | Actual-target return comparison, receipts and verified output(s). No replay from preserved source. |
| `expressions` | Complete synthetic SDC step request | `date` | Replayed calculation and enablement trace with an in-progress R4 QuestionnaireResponse. |
| `family` | [Fixed choice request](../../examples/family-interview/choices.json) as a JSON string, up to 4096 UTF-8 bytes | None | [Family history review](family-interview.md) with both definitions, both native records and the evidence needed to read them together. Download only the complete result. |
| `helsenorge` | R4 Q, Web Template 2.3, Task, collection or Structor searchset | `action`, `release` 4.0.1, `mode`, `date`. Supply `mapping` and `language` only for `project` and `localize`, `response` only for `response`, or `reExport` only for [`authoring`](helsenorge-authoring.md). | [Profile report](helsenorge.md) with readable explanation. Only extended `project` or `localize` can return a draft. `inspect`, `authoring`, `response` and `task` are diagnostic. |

For `format` **wt**, select `release` **4.0.1** for the target. The [WT projection](web-template-r4.md) issues an experimental base R4 draft without inventing a canonical URL or business version. For `format` **fhir**, select the actual source release [4.0.1](questionnaire-import.md), [4.3.0 or 5.0.0](fhir-versions.md). The [OPT proposal](draft-opt.md) uses generic storage. The selection never comes from a Questionnaire business version. Inspection runs the bridge reader and model checks. Independent standards validation remains separate.

Use `strict` to see why conversion must withhold a target, or `extended` to request a draft where possible. Provide a real calendar date in `YYYY-MM-DD` form. This date identifies a run and confers no clinical timing or authorization.

## Integrated mapping requests

The five mapping commands add no new transport fields: send only `op` and `source`. Their versioned [schemas](../../schemas/workbench-mapping-request.schema.json) and [generated contracts](../../contracts/) are part of the existing contract pipeline. `mapping-inspect` takes the package itself; `mapping-observe` takes the report itself. The other three take a JSON document encoded as the `source` string:

```json
{
  "schemaVersion": "1.0.0",
  "workspace": "<exact mapping package text>",
  "routeId": "forward",
  "direction": "forward",
  "date": "2026-12-18",
  "mode": "synthetic-only"
}
```

This six-field request creates a plan. For `mapping-run`, add `plan`, `input` and `context` as exact document strings. For `mapping-roundtrip`, also add `returnPlan` and `returnContext`. The core independently reconstructs each plan and rejects changed dates, locks, routes or directions. A saved inspection or review receipt never substitutes for a plan or authority.

For batches, replace `input` and `context` with `inputs`, an array of `{inputId, eventId, alias, input, context}`. Each return-test row also supplies `returnContext`. Every declared source alias must appear once per explicit event group with a matching subject and event time. Inputs are never joined by timestamp alone. Current execution reuses the two pinned data agreements; generic split/merge and other mappings report unavailable. See the [mapping walkthrough](../tutorials/workbench-mapping.md).

`result.report.operationOutcome` carries the fixed warning, including blocked mapping results. A successful single output is the exact native `target` string. Multiple outputs use [MappingTargetPackage](../../schemas/workbench-mapping-target.schema.json); verify the whole target lock, ordered output identities and every document digest against the receipt before exposing any output. An empty target always disables native export. Mapping commands leave `explanation` empty; their structured report carries the findings.

## Reply and byte identity

Exit 0 returns three strings. Read `result` as compact JSON, `target` as the exact export and `explanation` as the core conversion report in Markdown. An absent target or explanation is the empty string. Only `convert` returns Markdown. Treat everything as untrusted text. Display it with text nodes and never execute markup or expressions from a result.

**Check the result’s status even after exit 0.** A valid blocked conversion or review returns its complete report with an empty target. This lets the reviewer see the losses or conflicting decisions. Exit 3 returns only a fixed error such as `{"error":"STALE_REVIEW"}`. A failed request supplies no partial export, exception text or user data. Discard output after a timeout, process failure or malformed reply.

Keep each exact source and the three returned strings. Encode the original strings as UTF-8 when exporting. Parse separate copies for display. Reformatting JSON, normalizing line endings or passing a decimal through JavaScript numbers can change the evidence. The [measurement fixture](../../examples/conversion/measurements.json) exercises scale and precision. Conversion explanations replay the source and envelope, and OPT release also uses the verified XML exporter. The expressions operation compares the whole regenerated result byte for byte.

## Review boundaries

[Semantic review](semantic-review.md) rebuilds discovery from the Questionnaire, locked WT library, catalogue and optional ConceptMap. The [local suggestion test double](semantic-advice.md) only ranks eligible candidates. It cannot approve a rule. To review, supply the exact human decision file and an **independently trusted** lowercase 64-digit SHA-256 hex value in `pin`. Obtain that value through the reviewing process. The worker never fills it in. The transport carries both fields in one command and cannot establish the independence of their origin or authenticate a reviewer.

A changed decision file fails with `UNTRUSTED_REVIEW`. A change to the input definitions can trigger `STALE_REVIEW` or `TEMPLATE_LOCK_MISMATCH`. Complete but conflicting or rejected selections can produce a blocked receipt. A verified engineering mapping remains scoped to review. It grants no authority to create a record.

The [expressions subset](sdc-expressions.md) accepts a complete SDC 3.0.0 or 4.0.0 request for R4. The [initial request](../../examples/sdc/expressions/request.json) shows how to supply the phase, launch context, Questionnaire and response. Only the bounded grammar runs. The caller retains responsibility for the edit history. The worker has no session store, general expression host, network resolver or clinical write operation.

## Limits and tests

Use only synthetic data. Keep definitions, decisions, results and hashes private. Follow the [security notes](../security/security.md). The outer command and reply each have a 6 MiB limit including JSON escaping. The command allows two levels and 32 tokens. Each definition, template or ConceptMap has a 256 KiB UTF-8 limit. Supply 1–8 templates. The catalogue, decisions and result each have a 1 MiB limit. An expressions request has a 512 KiB limit. Core readers can refuse smaller inputs on structural, token or value limits.

Mapping `source` and complete replies share the 6 MiB transport ceiling, including nested string escaping. The package permits up to 256 documents, 8 templates, 8 Questionnaires, 16 routes and 512 binding uses. Native JSON definitions and instances have a 256 KiB limit, each execution context 4 KiB, and a batch at most 256 inputs. The mapping reader limits depth to 32 and tokens to 200,000. Individual readers can impose stricter limits. Saved packages reject answer, instance and context documents; responses and trial inputs remain separate in memory.

Run the [worker tests](../../web/server/WorkbenchTests.java) from the repository root with Java 21, Python 3, the prebuilt core and the checksum-locked dependency cache. Set `BRIDGE_M2` when using a separate cache. The tests need no web server or network access.

```sh
set -eu
umask 077
out=$(mktemp -d)
classpath=".cache/core/classes:$(python3 scripts/core.py classpath)"
java -m jdk.compiler/com.sun.tools.javac.Main -proc:none -encoding UTF-8 \
  -source 21 -target 21 -cp "$classpath" -d "$out" \
  profiles/helsenorge/src/*.java web/server/Workbench.java web/server/WorkbenchTests.java
java -Xmx256m -cp "$out:$classpath" org.openehr.bridge.WorkbenchTests
```

The tests compare the forward result and all three reverse results with saved fixtures. They also check target digests, blocked reports, semantic review pins, expression traces, byte limits and refusals. The worker tests establish local reproducibility only.
