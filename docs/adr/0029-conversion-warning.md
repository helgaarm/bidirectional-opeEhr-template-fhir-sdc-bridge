# 0029 · Give hosts a stable warning on cross-standard conversion

Accepted on 19 December 2026 for the local research bridge.

## Context

A conversion may preserve a value while losing a constraint, context or behavior. Integrators need the same signal in either direction, even when there are no specific losses to enumerate. They may want to translate or route it. Neither the clinical content nor the clinical meaning of a code should change to carry this message.

## Decision

Include the [fixed FHIR OperationOutcome](../../contracts/conversion-warning.json) in the conversion **report**. FHIR R4, R4B and R5 support this structure. `warning` represents the severity and `informational` the type of issue. The project owns the specific `details.coding` identifier. There is no claim that HL7 or a national authority supplies the project code. State the intended use and the need to check the result. Make no general legal classification.

Use the same notice for model conversion, data conversion, cross-standard population and extraction, including any blocked reports. Apply it once per report. When an operation contains a second complete receipt, preserve it and present the outer notice once. Keep FHIR-only and openEHR-only operations, source inspections and intermediate-model analysis outside the trigger. Use existing status and error channels.

## Consequences

A host can handle the warning without scraping prose, HTTP diagnostics or console output. Embedding it in a Questionnaire, Composition or answer could change hashes, break validation or change how a renderer interprets the form. Plain raw exports therefore need the report alongside them. Conversion reports carry no new source data in the notice.

The [contract and compatibility guide](../specifications/conversion-warning.md) documents replay boundaries for the pre-release schemas. Keep the notice independent of clinical mapping versions, per-property issues, severity of specific losses and conversion coverage. Require exact checks for missing or altered notices on replay. Protect prior privately held results and validator evidence.

## Integration checks

The [helpers](../../examples/notice/) compare the complete parsed notice against a trusted contract before exposing its code. The [validator checks](../../validation/notice/evidence.json) show why this matters. The base validator misses changes to the local version and code without a supporting terminology source. Keep the URI intact, including its fragment. Preserve the English text for replay. An explicit host language can select a [display translation](../../contracts/conversion-warning-display.json) without changing the notice identity, intended use, profile or result bytes.
