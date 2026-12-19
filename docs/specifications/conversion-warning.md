# Conversion warning for integrating applications

When the bridge converts between openEHR and FHIR in either direction, it returns a fixed [OperationOutcome](../../contracts/conversion-warning.json) with the report. The host decides whether to display, translate or route the notice for review. The workbench displays it once for a result.

> The openEHR–FHIR SDC Bridge is not intended for use as a medical device. Conversion may change or omit information. Check the result against the source before use.

This describes the intended use of this project. It provides no regulatory determination about any deployment or surrounding application. The [synthetic-use limits](../clinical/disposition.md) and all existing refusal rules still apply.

## Read the result

| Output | Location |
|---|---|
| Web Template, ADL, OPT or OET projection, or R4, R4B or R5 Questionnaire reverse conversion | `report.operationOutcome` on the complete result |
| QuestionnaireResponse ↔ Composition, including supported alternate serializations | `report.operationOutcome` |
| SDC `populate` from openEHR or `compose` to openEHR | `report.operationOutcome`. Use the outer notice when a child receipt is also present. |
| Scoped `transfer` of a definition or linked clinical data, or the synthetic family interview | `report.operationOutcome`. The transfer summary owns the notice. |
| Optional Helsenorge `project` | `operationOutcome` on the standalone report. Its underlying projection has its own notice when present. |
| Node discovery prototype | `report.operationOutcome` alongside the original artifacts and losses |
| Workbench `POST /api/v1/run` | Parse the `result` string first. Follow the applicable row above. Keep the string intact for exact replay. See the [transport guide](../../web/server/README.md#local-ui-transport). |

A completed report carries one warning even if its status is `blocked`. Check the status, validation, losses and unresolved items independently. A refused input that produces no conversion report still uses the existing error channel. There is no new exit code, HTTP status or automatic approval. A missing notice on an expected conversion result is a contract mismatch.

Inspection, assessment of a mapping, native validation, work solely in the intermediate representation, FHIR-only operations and same-standard localization do not cross this boundary. Raw export commands return just the original target format. Keep the verified conversion result with a standalone export, including any later ADL draft made from a reverse result.

## Detect the notice

FHIR defines `OperationOutcome.issue.severity` (`warning`) and `issue.code` (`informational`). The latter describes the type of message. The severity tells the caller how to treat it. The project defines the more specific identifier in `issue.details.coding`. Use the entire coding identity for routing.

| Field | Value |
|---|---|
| System | `https://github.com/helgaarm/bidirectional-opeEhr-template-fhir-sdc-bridge#conversion-notices` |
| Version | `1.0.0` |
| Code | `BRIDGE_CONVERSION_REVIEW` |

The system URI names the [project notice vocabulary](../../README.md#conversion-notices). Compare it locally without fetching it. This is a single administrative code. It expresses no clinical assertion, questionnaire answer, equivalence or absence reason.

For a parsed and verified conversion result, a Node.js or browser caller can select the warning and choose its own display policy. Here `report` is the report object from the table.

```js
function conversionNotice(report) {
  const outcome = report.operationOutcome
  const issue = outcome?.issue?.find(i =>
    i.severity === "warning" && i.code === "informational" &&
    i.details?.coding?.some(c =>
      c.system === "https://github.com/helgaarm/bidirectional-opeEhr-template-fhir-sdc-bridge#conversion-notices" &&
      c.version === "1.0.0" && c.code === "BRIDGE_CONVERSION_REVIEW"))
  if (outcome?.resourceType !== "OperationOutcome" || !issue)
    throw new Error("Unexpected bridge report")
  return issue.details.text
}

const text = conversionNotice(report)
if (showReviewNotice) messageElement.textContent = text
```

Use the returned text as plain text. For localization map the identifier to a reviewed translation in the host. Preserve the original field for replay. Avoid sending the rest of the report to logging or notification services. The warning contains only these fixed fields.

The [Java](../../examples/integration/JavaBridge.java), [Node](../../examples/integration/bridge.mjs) and [.NET](../../examples/integration/dotnet/Program.cs) quickstarts read a fresh local bridge reply. They expose `conversionWarningCode` on their successful summaries. See the [data clients](../../examples/data-clients/) and [SDC clients](../../examples/sdc-clients/) for instance conversion.

## Compatibility

This contract follows `v0.1.0-preview.1`. The six closed result schemas now require the notice on crossing operations. Their experimental envelope versions are unchanged. Pin the bridge source revision, schema set and client together. Older strict consumers can reject the added property. New exact-replay checks reject old crossing receipts. Keep the historical bytes and use the matching historical verifier to audit them. For a current result, convert again from the same authorized source and compare the native output, status and losses. Adding a field by hand invalidates the chain of evidence.

## Verification

The references are the published [R4](https://hl7.org/fhir/R4/operationoutcome.html), [R4B](https://hl7.org/fhir/R4B/operationoutcome.html) and [R5](https://hl7.org/fhir/R5/operationoutcome.html) specifications, recorded with versions and dates in the [source index](../research/evidence/fhir-sources.csv). See [ADR 0029](../adr/0029-conversion-warning.md) for the scope decision.

With the [locked Java and schema dependencies](../../README.md#run-the-reference-library) and the FHIR cache prepared for the [format checks](../tutorials/milestone4-formats.md), run from the repository root.

```bash
python3 -IB validation/notice/test_warning.py -v
python3 -IB validation/notice/validate.py
python3 -IB scripts/core.py test
python3 -IB scripts/helsenorge.py test
bash scripts/check-conversion-integrations.sh
bash scripts/check-data-clients.sh
bash scripts/check-sdc-clients.sh
```

HL7 Validator 7.0.10 checked the standalone notice offline. Every release reported zero errors. R4 and R5 each reported two warnings, `dom-6` for the absent narrative and an unrecognized project code system. R4B also could not resolve the example value set for issue details. The fixed plain text is in `details.text`. Removing either severity or issue code produced an error on each release. The validator establishes base FHIR shape within this scope. The bridge checks the exact local coding and text. No terminology service or clinical validation is implied.
