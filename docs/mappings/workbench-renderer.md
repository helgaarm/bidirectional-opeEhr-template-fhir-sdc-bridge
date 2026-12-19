# Previewing a synthetic Questionnaire

The [workbench preview](../../web/src/preview/QuestionnairePreview.tsx) renders the imported Questionnaire or the actual Questionnaire emitted by a conversion. **Use synthetic answers only.** The screen shows the form as supplied to the renderer. An omitted Web Template node, range or unit constraint cannot be recovered from that screen. Consult the conversion report and keep the form, FHIR release, conversion result and downloaded draft together.

## Try four examples

Open **Form preview** for the current model or open a different sample in **Model library**. Replacing or reconverting the model ends the session. **View response JSON** shows the latest available draft. **Download response** saves `questionnaire-response.json` locally. A draft is always `in-progress`. There is no clinical submission, identity lookup or record storage.

| Model | Action | Expected result |
|---|---|---|
| Vital signs | Enter 120 and 80 with `mm[Hg]` for each pressure, 72 with `/min` for pulse rate, and **No** for irregular pulse. | The [unlinked draft](../../validation/workbench/fhir/vitals-response.json) contains two groups, three quantities and an explicit false. Unanswered groups are absent. |
| Measurement notes | Enter `171.20` with unit `cm`, enter `0` for steps and leave the note blank. Add another reading to see the separate controls. | The [first reading](../../validation/workbench/fhir/measurements-response.json) preserves the trailing zero, the supplied unit and the integer zero. A blank second entry contributes no answers. |
| Intake constraints | Choose **No (missing)**, enter a synthetic note, then choose **Yes (all)**. | The notes group disables. Clear its earlier answers explicitly or restore the condition. Unsupported extension markers still block export of this form. |
| Packet request | Inspect **Expression trace**. Choose **Yes** for the active record and change requested packets to 1. | The launch value can be edited. The read-only total changes from 2 to 1. Both follow-ups disable. An existing answer to a disabled question blocks the step until corrected. |

Try filling only the second reading. The first says **Omitted while blank** and the second shows **Draft position 1**. Compare the JSON before and after filling the first reading. An ordinal can change each time a row is edited. The unit warning also applies when the label names a unit. The renderer saves the entered text without conversion. For coded choices, check the selected system and version alongside the code. A missing system or version is marked as unspecified.

## Renderer choice and evidence

For this workbench, use the small React renderer with native controls, a [typed draft builder](../../web/src/preview/model.ts) and an [adapter](../../web/src/preview/expressions.ts) to the existing Java evaluator. The selection criteria were preservation of decimal tokens, empty answers, repetition boundaries, exact release and explicit refusal on unsupported behaviour. The SDC example also requires the Java engine's initial and recalculation phases, trace and protected answers. This choice keeps one implementation of expression semantics and avoids adding a second expression interpreter or terminology resolver.

| Candidate | Evidence used | Limits of that evidence |
|---|---|---|
| Workbench preview | Local tests of two ordered group occurrences, repeated answers, versioned coding identity, omitted optional groups, malformed inputs and exact quantity JSON. A Java CLI replay on 2026-12-18 reproduced false, zero, a calculated total of 2, the update to 1 and clearance of the stale total after removing an input. | These are synthetic behaviour checks for the implemented subset. They establish neither visual equivalence with another renderer nor clinical suitability. |
| Smart Forms renderer 1.6.0 | Its [R4 checklist](https://github.com/aehrc/smart-forms/blob/f34addfacdf547ed80597fd86bd2374a7b7e860d/Conformance.md) lists initial, calculated and enablement expressions and describes partial URL and reference support. The package declares Apache-2.0. | No local run established preservation of the bridge's exact serialized values, phase rules or R4B and R5 behaviour. |
| LForms 44.4.0 | Its [README](https://github.com/lhncbc/lforms/blob/87a1945e6b3fb0d37884b24972ac2a112e5f734f/README.md) describes partial SDC support and release-specific FHIR libraries. | Candidate for a future interoperability trial. Review [custom terms](https://github.com/lhncbc/lforms/blob/87a1945e6b3fb0d37884b24972ac2a112e5f734f/LICENSE.md), including LOINC and UCUM content, before packaging. |

The two external candidates were reviewed through published materials only. Neither package was installed or benchmarked for this decision. The [library register](../research/evidence/mapping-libraries.tsv) records version, URL, retrieval date and digest under SMART and LHC. See the [original comparison](../research/library-comparison.md) for licensing and uncertainty.

## Ordinary drafts

- **Identity.** Select FHIR R4 4.0.1, R4B 4.3.0 or R5 5.0.0 explicitly. Supply a draft or active Questionnaire. The builder copies `url|version` when available and flags an unversioned reference. R4 and R4B allow omission of `QuestionnaireResponse.questionnaire`. A projection without a canonical therefore carries a visible unlinked warning. R5 requires the canonical in this preview. The builder supplies no subject, authored time, author, identifier or clinical context.
- **Structure.** Up to 128 definition items, 8 levels, 10 rows per repeating item and 256 rows including groups. A group repetition becomes a separate response item. Repeated answers stay on one question in entry order. An empty row or group contributes nothing. A read-only group protects its descendants. Display text produces no answer. The gap list applies required descendants to present parents and checks required groups for an answered descendant. Missing required items can remain in a draft.
- **Types.** Boolean has distinct Yes, No and Unset states. Integers span −2147483647 through 2147483647. Decimal and quantity inputs accept up to 64 characters in plain JSON number notation without exponents or leading plus. The serializer emits validated tokens directly. Neither precision nor trailing zeros pass through JavaScript floating point. Quantities require a user-entered unit up to 64 characters. It is copied as display text without a code or inferred UCUM system. Strings and multiline text enforce a 4,096 UTF-16 unit limit and any smaller declared character limit. Dates require a valid full `YYYY-MM-DD` without a time zone.
- **Options and conditions.** R4 and R4B `choice` and R5 closed `coding` support 1–100 simple inline Coding options. One `enableWhen` can test presence or Boolean, integer or Coding equality against a single unconditional, non-repeating sibling in the current occurrence. Coding identity uses system, version and code. Disabled items cannot produce answers. An already-filled disabled branch blocks export pending explicit clearance or re-enablement.
- **Refusals.** Invalid entries, unsupported items even under a disabled parent, or an empty form with no answers prevent ordinary export. Examples include custom profiles, item extensions, static defaults, external value sets, open choices, question children, translated primitive metadata and conditions spanning groups. Source labels are rendered as text. No reference is dereferenced. The Java definition reader is still required before preview. These UI checks do not validate profiles, terminology or equivalence to the source template.

## SDC session

Only the [bundled packet request](../../examples/sdc/expressions/request.json) enters the [R4 and SDC 4.0.0 expression workflow](sdc-expressions.md). Uploading a Questionnaire containing expressions does not enter that workflow. The first evaluation sends the original request to the local bridge. Edits use `recalculate`, the original launch and response metadata, and the previously calculated answer for stale-value detection. The report date never becomes an authored time. The Java engine owns calculations and enablement. The browser checks the request and response digests, metadata, enablement decisions and preservation of editable answers, including cleared values. The exported bytes are the engine's response. Pending, rejected and superseded steps cannot supply a new export. A failed step keeps editable values available for correction.

## Replay and sources

With the workbench dependencies installed, run from `web/` with the prepared local Java classpath and a Playwright Chromium installation.

```sh
node --experimental-strip-types --test src/preview/model.test.mts
npm run build
npm run e2e -- forms.spec.ts
```

The [browser tests](../../web/e2e/forms.spec.ts) compare downloaded bytes with the two R4 fixtures, exercise add and remove at 390 px, test a conditional branch and recover from a disabled SDC answer. The [offline validator evidence](../../validation/workbench/fhir/evidence.json) reports six warnings, one information message and zero errors across two R4 forms and two drafts. An unknown group in an unlinked response passed the separate limit probe. Keep the exact source alongside any unlinked response. The tests use labelled controls, grouped radios, explicit focus styles and live status updates. They do not establish WCAG conformance or screen-reader usability.

Published HL7 sources retrieved on 2026-12-18 UTC and checked against the [FHIR register](../research/evidence/fhir-sources.csv) informed this subset.

| Release | Guidance reviewed |
|---|---|
| R4 4.0.1 | [Questionnaire](https://hl7.org/fhir/R4/questionnaire-definitions.html), [QuestionnaireResponse](https://hl7.org/fhir/R4/questionnaireresponse-definitions.html), [JSON precision](https://hl7.org/fhir/R4/json.html), [data types](https://hl7.org/fhir/R4/datatypes.html) and [quantity unit options](https://hl7.org/fhir/R4/extension-questionnaire-unitoption.html) |
| R4B 4.3.0 | [Questionnaire](https://hl7.org/fhir/R4B/questionnaire-definitions.html) and [QuestionnaireResponse](https://hl7.org/fhir/R4B/questionnaireresponse-definitions.html) |
| R5 5.0.0 | [Questionnaire](https://hl7.org/fhir/R5/questionnaire-definitions.html) and [QuestionnaireResponse](https://hl7.org/fhir/R5/questionnaireresponse-definitions.html), including closed options, parent scope and the required questionnaire reference |
| SDC 4.0.0 | [Expression guidance](https://hl7.org/fhir/uv/sdc/STU4/en/expressions.html) on initialization, dependencies, calculation and enablement |
