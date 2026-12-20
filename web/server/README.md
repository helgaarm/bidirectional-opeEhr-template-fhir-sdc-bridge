# Run the local workbench

Use synthetic data only, in a private checkout on a trusted Linux workstation. The [server](serve.py) runs the built UI and a single local conversion or review at a time. It has no authentication, clinical write path or remote provider. Keep it on loopback. Do not proxy it, expose it through port forwarding or submit patient records.

## Build and start

Use JDK 21, Python 3.12, Node 24 and npm. Run from the repository root. Initial dependency acquisition requires network access to the configured package sources and curl for Maven Central. Omit the two acquisition commands when the locked dependencies are already available. Set `BRIDGE_M2` to a private Maven cache if using a location other than `.cache/m2`.

```sh
umask 077

# Acquire once
python3 scripts/core.py --fetch classpath >/dev/null
npm ci --prefix web --ignore-scripts --no-audit --no-fund

# Build and run offline
python3 scripts/core.py build
npm run build --prefix web
python3 web/server/serve.py
```

Open **http://127.0.0.1:4173/** using the exact host shown. Use `--port 4174` for a different port. Stop with Ctrl+C. Restart after rebuilding the UI or changing examples. Rebuild the core after changing Java library sources.

For a guided demonstration, use **Help → Start mapping demo → Measurement notes** and follow the [Norwegian demo](../../docs/tutorials/workbench-demo.md) or [main user guide](../../docs/tutorials/using-the-bridge.md). The included mapping trials work in the base server; `--formats` and external clinical services are not needed. The source must include the mapping implementation from [PR #19](https://github.com/helgaarm/bidirectional-opeEhr-template-fhir-sdc-bridge/pull/19); the older published source preview predates this flow.

The server snapshots the built index, bundled assets and only the synthetic examples named in [examples.json](examples.json). It checks the locked classpath through [core.py](../../scripts/core.py) and compiles [Workbench.java](Workbench.java) and the [Helsenorge module](../../profiles/helsenorge/src/) once into a private temporary directory against the prebuilt core. Each command starts a fresh JVM. The base server needs only Python's standard library.

## Integrated mapping sets

Open **Mapping set** to create a versioned template–Questionnaire relationship or load Measurement notes, Medicines or Batch. The [walkthrough](../../docs/tutorials/workbench-mapping.md) covers registration in either direction, existing semantic review, saved packages and exact trial exports. It uses the same Workspace and worker; no extra service or database is needed.

The five `mapping-*` [commands](../../docs/mappings/workbench-operations.md#integrated-mapping-requests) accept only `op` and `source` through the existing endpoint. The source is an exact package, report or versioned request string. The core verifies schemas, document locks, direction, plan and explicit execution context. Only the existing two synthetic instance agreements and grouped batches of those pairs can run. Other registered routes remain inspectable and return explicit capability blockers.

Mapping requests and replies use the existing 6 MiB outer ceiling including string escaping. Individual JSON definitions and records are limited to 256 KiB and contexts to 4 KiB. Package downloads contain definitions and references, never trial answers or context. Multiple native outputs require a verified whole target package and per-output receipts; one failure withholds the entire target.

## Optional Helsenorge review

The [panel](../../docs/mappings/helsenorge-panel.md) and `op=helsenorge` need no server flag or external package downloads beyond the base build. The worker checks the version-locked local files and runs the [Helsenorge review actions](../../docs/tutorials/milestone9-helsenorge.md). Supply explicit R4 4.0.1. Each Q, QR, Web Template or manifest is limited to 256 KiB. The `authoring` action compares the original `source` and edited `reExport` as exact JSON strings, each limited to 256 KiB even for a searchset Bundle. It returns a report and an empty target. The separate `task` input and complete report each allow 1 MiB. No routing, authentication or submission is available.

## Optional definition readers and candidate archetype export

Follow the [Milestone 4 preparation steps](../../docs/tutorials/milestone4-formats.md) in the same Python environment, with the locked Python wheels and `COMPARISON_CACHE` outside the checkout. Keep the cache variables set. Then run the server with the additional flag.

```sh
python3 web/server/serve.py --formats
```

This enables `convert` for `opt14`, `adl14`, `adl2`, `opt2` and `oet`. Supply the definition as `source` text and choose `release` 4.0.1, 4.3.0 or 5.0.0, `mode` strict or extended, and `date` YYYY-MM-DD. The optional `language` uses up to 64 ASCII letters, digits or hyphens. Only OET accepts `dependency`, the text of one ADL 1.4 entry. An unbound OET returns a blocked report. Each run uses the offline [formats coordinator](../../scripts/formats.py) in a separate process. It compiles the additional readers in a private temporary directory. It never invokes acquisition.

The same flag enables `op` **archetype**. The only other fields are `source`, the exact R4 Questionnaire text, and `result`, the complete reverse conversion result string. The [draft generator](../../scripts/reverse-archetype.py) replays the conversion as FHIR 4.0.1. Only extended generic storage proposals with a review result and draft OPT are eligible. After successful Archie validation, readback and comparison to the proposed entry, `target` contains the exact ADL2 text. The reply's `result` and `explanation` are empty. A mismatch, blocked proposal or failed Archie check returns `ARCHETYPE_REFUSED` without any draft.

The [candidate EVALUATION archetype](../../validation/archetype/README.md) represents only the entry subtree. Retain the source, reverse result and loss report alongside it. The checks establish structural properties of this draft. They confer no clinical approval and do not test a deployment or template compilation.

## Local UI transport

For conversions, parse the `result` string and read the [standard warning](../../docs/specifications/conversion-warning.md) from `report.operationOutcome`. The Helsenorge project operation returns a standalone report with `operationOutcome` at the top level. Use the result status for the export decision. Retain the original result string for replay.

The three routes below are internal to this UI. See [operations and byte identity](../../docs/mappings/workbench-operations.md) for the Java commands and result semantics.

| Route | Response |
| --- | --- |
| `GET /api/v1/health` | JSON with the boolean `formats` flag. It reports configuration. Reader dependencies are checked on use. |
| `GET /api/v1/examples/{key}` | An exact UTF-8 example as plain text. Unknown keys, query strings and unlisted files are refused. |
| `POST /api/v1/run` | One UTF-8 JSON object. The reply contains three strings named `result`, `target` and `explanation`. |

Use the exact loopback host and port. The POST requires a matching HTTP Origin, `X-Bridge-Request: 1`, `Content-Type: application/json` and one positive Content-Length. Compressed and chunked requests are refused. GET permits a missing Origin, checks any supplied Origin and rejects cross-site fetch metadata. No CORS policy grants access. The content security policy permits local scripts, styles, fonts, images and same-origin requests. Inline styles are allowed. Responses use `no-store`.

**HTTP 200 can include a blocked report.** Inspect the status in the parsed result. An empty target means there is no export. Preserve the original strings for downloads. A conversion or verified mapping remains subject to human review. Independent conformance checks are separate.

| HTTP status | Meaning |
| --- | --- |
| 400, 411, 413, 415 | Invalid framing or command, missing length, oversized body or unsupported content type |
| 403, 404, 405 | Refused origin or header, unknown route or unsupported method |
| 422 | Worker refusal, optional readers disabled or optional conversion failed. Check the selected format, release and local caches. |
| 503 | A command is already running |
| 500, 504 | Worker failure or timeout. Discard the run. |

Errors use a fixed JSON code such as `{"error":"INVALID_REQUEST"}`. A malformed or abandoned connection may simply close. The server suppresses request logs, tracebacks and worker diagnostics.

The [family interview](../../docs/mappings/family-interview.md) accepts only `op` equal to `family` and `source`, a string with at most 4096 UTF-8 bytes. Use the [synthetic choices](../../examples/family-interview/choices.json). The worker reads two pinned files from the checkout. Only the complete `result` carries the review, with empty `target` and `explanation`. An unavailable example, incomplete choice or failed replay yields no record.

## Limits and privacy

- Eight HTTP connections, one active command, 10 seconds to read the request and a 10-second socket timeout. Excess connections may close. Closing the tab does not cancel a running worker.
- 6 MiB per request and reply including JSON escaping. The Java worker limits each definition to 256 KiB, expressions input to 512 KiB, and each catalogue, decision file or result to 1 MiB. It runs with a 256 MiB heap and a 90-second timeout.
- The server reads worker output while writing the request. At 6 MiB it accepts only end of stream. An extra byte triggers HTTP 500 `WORKER_FAILED`. One deadline covers both pipes and worker exit. A timeout yields HTTP 504 `TIMEOUT`. In either case the server kills the private worker process group, waits for its direct child and discards partial output.
- The optional readers allow 1 MiB per input, 4 MiB per result before wrapping, 384 MiB Java heaps and 180 seconds including compilation, with shorter internal timeouts. The total reply limit still applies. Reader-specific checks may be stricter.
- Candidate archetype export accepts at most 256 KiB of source and 1 MiB of reverse result. ADL2 output is limited to 1 MiB. Replay has a 256 MiB Java heap, Archie has a 512 MiB heap and the whole operation has a 180-second timeout.
- Commands travel through pipes. **Only archetype export stages documents on disk.** It writes two UTF-8 snapshots under fixed names in a private temporary directory with `umask 077`. The worker removes them after the run. The server also cleans the run directory after worker failure or timeout. A forced shutdown or host crash can leave files behind. There is no secure erasure. Use private temporary storage, caches and downloads. Browser history, clipboard, process memory, swap and crash recovery remain outside this boundary.
- Loopback and browser checks cannot authenticate a local process or reviewer. The worker receives a restricted environment. It has no OS-level network or filesystem sandbox. Review the [security notes](../../docs/security/security.md) before use.

## Test

With the core built, run the [loopback suite](test_server.py) from the repository root. It uses a private worker build, an ephemeral loopback port, synthetic static assets and the real example allowlist. It also runs [WorkbenchTests](WorkbenchTests.java). Synthetic subprocesses exercise simultaneous input and output, the exact reply limit, overflow, timeout, redaction and cleanup.

The optional mode needs the prepared caches. It checks all five readers, compares two candidate archetypes byte for byte with saved drafts and checks refusals for malformed, mismatched, strict and R5 submissions.

```sh
python3 -B web/server/test_server.py -v
BRIDGE_TEST_FORMATS=1 python3 -B web/server/test_server.py -v
```
