# Recognize a bridge conversion warning

Use these local helpers when a conversion between openEHR and FHIR is expected. They check the entire parsed [version 1.0.0 notice](../../contracts/conversion-warning.json) before returning `BRIDGE_CONVERSION_REVIEW`. A host may show the message, route the code to a reviewer or keep its existing presentation. The host still needs to check the result status, losses and required decisions.

| Host | Example call with a verified report | Trusted reference |
|---|---|---|
| [Java 21](BridgeNotice.java) | `BridgeNotice.requireCode(report.get("operationOutcome"))` | Fresh `ConversionWarning.outcome()` from the linked core |
| [Node.js 24](bridge-notice.mjs) | `requireCode(report.operationOutcome)` | Repository contract loaded relative to this module |
| [.NET 10](BridgeNotice.cs) | `BridgeNotice.RequireCode(report.GetProperty("operationOutcome"))` | Contract embedded in the application at build time |

All three compare fields and values, including the code system, version, severity, text and number of issues and codings. They accept different JSON member order and equivalent escapes. A mismatch throws. Handle it as an invalid result. Never display unverified text or infer approval from a missing warning.

All three reject the [standalone narrative example](narrative.json) in place of a receipt. When a host needs a readable FHIR copy, verify the original first and follow the [separate view instructions](../../profiles/conversion-warning/review.md). The host decides whether to display the message.

## Try both directions

After [building the Java core](../../README.md#run-the-reference-library), use the [model clients](../integration/), [clinical data clients](../data-clients/) and [SDC clients](../sdc-clients/). This shorter Node example uses only the repository's synthetic reports. Run it from the repository root.

```bash
node --input-type=module <<'JS'
import { readFileSync } from 'node:fs'
import { requireCode } from './examples/notice/bridge-notice.mjs'
import messages from './contracts/conversion-warning-display.json' with { type: 'json' }

for (const file of ['conversion/generated-measurements', 'reverse/generated-intake', 'reverse/generated-strict']) {
  const { report } = JSON.parse(readFileSync('examples/' + file + '.json', 'utf8'))
  const code = requireCode(report.operationOutcome)
  console.log(report.status, code)
  // For display, use a trusted string in the explicitly selected language.
  if (process.env.SHOW_REVIEW_NOTICE === 'yes') console.log(messages.nn)
}
JS
```

The first two statuses are `review`. The last is `blocked`. All three have the same notice. None of the calls writes clinical content or submits data. Selecting a language changes the display only. See the [host contract](../../docs/specifications/conversion-warning.md) for the standalone Helsenorge report and English fallback.

## Limits and checks

These examples consume fresh local bridge replies or trusted synthetic fixtures. A matching notice alone cannot authenticate a report or verify the clinical payload. For an external file use the matching bridge replay operation on the original inputs first. Parse untrusted JSON with size limits and duplicate-key detection before passing a value to a helper. Node's ordinary `JSON.parse` collapses duplicate keys. The small test reader checks raw notice tokens separately and is unsuitable for complete clinical data.

Run `python3 -IB validation/notice/check_clients.py` with the core built and the same local tools. The probes receive one object containing only `operationOutcome`, limited to 8,192 bytes. This is a test input limit, independent of the conversion APIs. They write only the recognized code on success and nothing on refusal. They never fetch the coding system URL.
