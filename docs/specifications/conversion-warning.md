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

The same short code can exist in different systems. The [host examples](../../examples/notice/) check the entire parsed notice, including issue count, text and coding identity. On a mismatch they refuse the result before exposing the short code. A successful check gives no assurance about the rest of the report. Verify the original result separately by replay.

## Choose a display language

Use a trusted [message catalogue](../../contracts/conversion-warning-display.json) and render plain text. The [workbench](../../web/src/results.ts) uses the selected project language for Helsenorge projections. Ordinary conversions use English. A host can make an independent language choice without enabling a national or service profile.

| Requested tag, ignoring case | Display |
|---|---|
| `nb` or `nb-NO` | Norwegian Bokmål |
| `nn` or `nn-NO` | Norwegian Nynorsk |
| `en`, absent or unrecognized | English |

The Norwegian strings are project translations for this synthetic demonstration. They have no publisher or regulatory approval. The standard notice in the result stays in English. Localizing the original JSON would break replay. On a project report with a nested projection, the workbench verifies both notices and renders one. An early blocked source can have no nested projection.

A browser host using the [TypeScript helper](../../web/src/results.ts) can keep display optional. Here `report` is the verified report object from the table.

```ts
import { requireConversionWarning, conversionWarningDisplay } from "./results"

requireConversionWarning(report.operationOutcome)
if (showReviewNotice) {
  const message = conversionWarningDisplay(requestedLanguage)
  messageElement.lang = message.lang
  messageElement.textContent = message.text
}
```

Clear the old notice and downloads when inputs change or a reply fails verification. Preserve the original result for replay. Avoid sending the full report to logging or notification services.

The [Java](../../examples/integration/JavaBridge.java), [Node](../../examples/integration/bridge.mjs) and [.NET](../../examples/integration/dotnet/Program.cs) quickstarts read a fresh local bridge reply. They expose `conversionWarningCode` on their successful summaries. See the [data clients](../../examples/data-clients/) and [SDC clients](../../examples/sdc-clients/) for instance conversion.

## Compatibility

This contract follows `v0.1.0-preview.1`. The six closed result schemas now require the notice on crossing operations. Their experimental envelope versions are unchanged. Pin the bridge source revision, schema set and client together. Older strict consumers can reject the added property. New exact-replay checks reject old crossing receipts. Keep the historical bytes and use the matching historical verifier to audit them. For a current result, convert again from the same authorized source and compare the native output, status and losses. Adding a field by hand invalidates the chain of evidence.

## Verification

For an independent check of the dictionary and membership, [run the isolated terminology replay](../../profiles/conversion-warning/terminology.md). It compares the full coding and definition on R4 and R5 and includes an inline dictionary experiment. Keep the exact host and profile checks, including R4B. A terminology response can supply an omitted version and cannot check the wording in a particular receipt. The replay is separate from the offline HL7 CLI results below.

**[Optional membership and narrative checks](../../profiles/conversion-warning/review.md)** keep the original receipt intact. A pinned one-code ValueSet and profile verify the system, code and version with one remaining warning for the absent narrative. For a readable FHIR view, copy the trusted generated narrative onto a separately verified copy. The original issue stays byte-identical. The host helpers reject the view as a receipt. [ADR 0031](../adr/0031-warning-membership.md) documents the offline terminology boundary.

To check the bridge-specific code, version and wording with HL7 Validator 7.0.10, [select the matching warning profile](../../profiles/conversion-warning/README.md). The [profile checks](../../validation/notice/profile-evidence.json) are separate from the base FHIR results below. Each release rejected all 30 altered notices. The original terminology and narrative warnings remain visible. See [ADR 0030](../adr/0030-warning-profiles.md).

The references are the published [R4](https://hl7.org/fhir/R4/operationoutcome.html), [R4B](https://hl7.org/fhir/R4B/operationoutcome.html) and [R5](https://hl7.org/fhir/R5/operationoutcome.html) specifications, recorded with versions and dates in the [source index](../research/evidence/fhir-sources.csv). See [ADR 0029](../adr/0029-conversion-warning.md) for the scope decision.

With the [locked Java and schema dependencies](../../README.md#run-the-reference-library) and the FHIR cache prepared for the [format checks](../tutorials/milestone4-formats.md), run from the repository root.

```bash
python3 -IB validation/notice/test_warning.py -v
python3 -IB validation/notice/test_profile.py -v
python3 -IB validation/notice/validate.py
python3 -IB validation/notice/validate_profile.py
python3 -IB validation/notice/validate_review.py
python3 -IB validation/notice/test_review.py -v
python3 -IB scripts/core.py test
python3 -IB validation/notice/check_clients.py
python3 -IB scripts/helsenorge.py test
bash scripts/check-conversion-integrations.sh
bash scripts/check-data-clients.sh
bash scripts/check-sdc-clients.sh
```

HL7 Validator 7.0.10 checked the standalone notice offline. Every release reported zero errors. R4 and R5 each reported two warnings, `dom-6` for the absent narrative and an unrecognized project code system. R4B also could not resolve the example value set for issue details. The fixed plain text is in `details.text`. Removing either severity or issue code produced an error on each release. The validator establishes base FHIR shape within this scope. The bridge checks the exact local coding and text. No terminology service or clinical validation is implied.

The [release checks](../../validation/notice/evidence.json) also compare the locked core definitions for `OperationOutcome.issue.details`. The binding is `example` in every release. Its example value set is `http://hl7.org/fhir/ValueSet/operation-outcome`. The R4 core includes the terminology.hl7.org system, the R4B core lacks that example value set and the R5 core includes the hl7.org/fhir system. These examples do not assign the bridge code to either HL7 vocabulary.

The [base-only test](../../validation/notice/validate.py) changes the project coding version to `1.0.1` and the project code to `OTHER` in separate controls. Neither change produced an additional HL7 finding. Both are refused by the [client tests](../../validation/notice/check_clients.py). Keep the existing URI, including its fragment, and report the unresolved system. A local R4 test with a draft CodeSystem loaded via `-ig` also left that warning in place. No substitution or terminology equivalence is assumed.
