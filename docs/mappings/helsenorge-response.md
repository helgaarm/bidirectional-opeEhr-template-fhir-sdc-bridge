# Checking a Helsenorge form and response together

Use the [response checker](../../profiles/helsenorge/src/HelsenorgeResponse.java) for **synthetic FHIR R4 4.0.1** only. It compares a local QuestionnaireResponse (QR) with the exact Questionnaire (Q) supplied for review. It never resolves URLs or references, evaluates expressions, creates a subject, writes a profile claim or submits anything.

From the repository root, with the locked Java dependencies available, check the Bokmål pair.

```sh
python3 scripts/core.py build
python3 scripts/helsenorge.py response examples/helsenorge/nb/questionnaire.json \
  --response examples/helsenorge/nb/response.json \
  --release 4.0.1 --mode extended --date 2026-12-18
```

For [Nynorsk](../../examples/helsenorge/nn/) or [English](../../examples/helsenorge/en/), change **both** paths. All three [example pairs](../../examples/helsenorge/) have one Boolean answer under two groups. Look for `responseCheck.status` of `review`, `itemCount` of 3, `answerCount` of 1 and the warnings `QR_BOOLEAN_INTENT_UNVERIFIED` and `QR_SUBJECT_UNAVAILABLE`. Try the Nynorsk response against the Bokmål definition to see `QR_LANGUAGE` and `QR_QUESTIONNAIRE` block the pair, even though the link IDs agree.

The [entry point](../../profiles/helsenorge/src/Helsenorge.java) selects the release explicitly, binds each source by SHA-256 and runs the [form checks](../../profiles/helsenorge/src/HelsenorgeForms.java) first. A blocked form withholds the response check. An error in the pair check blocks the review and suppresses counts. Diagnostic pointers are relative to the response unless the document is marked `questionnaire`. The `QR_REQUIRED` and `QR_DISABLED` findings point to the containing item array. The checker reports fixed codes, array locations and counts without repeating answers, text, IDs, unknown field names or metadata. Keep the original inputs separately for replay. Treat even hashes and counts as sensitive.

## What does a checkbox establish?

In the [offline Refero checks](../research/helsenorge-refero.md), a new response could contain `valueBoolean: false` before anyone touched a required or optional checkbox. A displayed check mark can also come from a form's initial value while the stored item has no answer. These observations apply to the tested components. They cannot identify the origin of an answer in another response or establish how a deployed service behaves.

| Helsenorge review warning | What to check |
|---|---|
| `QR_BOOLEAN_INTENT_UNVERIFIED` | The QR contains at least one typed Boolean in an answer. Review **every** such value against separate evidence of deliberate entry. The same warning covers true and false, required and optional questions, and in-progress and completed responses. It can appear alongside a blocking reference mismatch because it describes only the supplied QR. |
| `QR_BOOLEAN_UNANSWERED` | The pair check encountered an omitted enabled Boolean in a scope it checked, or a supplied Boolean row with a missing or empty answer array. Preserve absence. A supplied blank row still blocks with `QR_ANSWERS`. Disabled or absent parent branches create no child answer requirement. |
| `QR_COMPLETED_AGAINST_DRAFT` | A completed QR passed the header checks against a draft Q. Verify the administered form separately. Completion cannot activate a draft or establish that someone confirmed the answers. The Boolean intent warning still applies when the Q is active. |

The two Boolean warnings each occur at most once at `/item`, including across repetitions. The checker leaves the QR untouched. The value alone cannot distinguish a renderer default, prefill or deliberate input. An explicit Q `initial` remains unsupported in this subset and blocks the form before pair checking. Keep the exact administered form, response and evidence of interaction separately. This diagnostic review cannot authorize extraction, clinical storage or delivery.

The [regression tests](../../profiles/helsenorge/test/HelsenorgeIntentTest.java) pair the [fresh response](../../examples/helsenorge/authoring/fresh-response.json) with the first form from the [regional input](../../examples/helsenorge/authoring/regional-input.json). It triggers the intent warning, `QR_LANGUAGE_UNAVAILABLE` and a blocking `QR_QUESTIONNAIRE` for the unversioned link. With the first form from the [Structor re-export](../../examples/helsenorge/authoring/regional-output.json), `ACCESS_POLICY_UNRESOLVED` blocks the form and `QR_CHECK_WITHHELD_FOR_FORM` explains why there are no answer diagnostics.

## Which rules apply?

| Source | Scope |
|---|---|
| [R4 QR definitions](https://hl7.org/fhir/R4/questionnaireresponse-definitions.html) and [usage notes](https://hl7.org/fhir/R4/questionnaireresponse.html#notes) | Status is mandatory. Questionnaire reference, subject and item text are optional in base R4. When linked, retain order and hierarchy, match by linkId and use the question's answer datatype. Groups contain items. Questions carry answers, with child items inside each answer. The QR language can identify the language used when filling the form. |
| [R4 Q definitions](https://hl7.org/fhir/R4/questionnaire-definitions.html) | Requiredness applies to enabled items at completion. Repeating groups produce separate group occurrences. Repeating answers stay together on one question. An item disabled by a condition disables its descendants. |
| [NHN SDF QR, revision 2](https://helsenorge.atlassian.net/wiki/spaces/HELSENORGE/pages/2051506267) and [SDF Q, revision 7](https://helsenorge.atlassian.net/wiki/spaces/HELSENORGE/pages/2045444105) | Limit QR status to `in-progress` or `completed`. Support the definition reference, subject and answered items when available. Match linkId and text. Exclude URL and reference answers, including R4 `valueUri` for a URL question. The prose on answered items leaves group-only rows unclear. |
| Bridge policy | Require an exact versioned Q link, exact administered text even on groups, and a matching language when supplied. Apply the narrower shapes, limits and safety checks below. An unblocked result still needs human review. |

The public QR page names `http://hl7.org/fhir/StructureDefinition/sdf-QuestionnaireResponse`. The [locked draft](../research/helsenorge-packages.md) names `http://ehelse.no/fhir/StructureDefinition/sdf-QuestionnaireResponse`. Either single unversioned input claim triggers `QR_SDF_NAMESPACE_UNRESOLVED`. The checker blocks multiple SDF claims and invented business versions, including a suffix derived from npm release 0.1.38. Only the core QR canonical, optionally qualified with `|4.0.1`, is otherwise recognized. No input claim becomes a conformance finding.

## Additional bridge safeguards

- **Context.** The reference must equal the supplied Q's `url|version` exactly. The Q and QR language tags must match exactly, including region and case. Language families outside `nb`, `nn` and `en` need extra review. A draft QR may omit language with `QR_LANGUAGE_UNAVAILABLE`, as the workbench renderer does. Completion requires it. A matching tag cannot verify a translation.
- **Subject and access.** A missing subject warns even at completion, since the public page conditions support on availability. A supplied subject must contain only a relative `Patient/id` reference. The check cannot establish identity, authorship, consent, permitted performer or representation. Security labels and the SDF discretion extension block for access review. Neither their absence nor an unblocked report authorizes delivery.
- **Wire shape.** Beyond resourceType, status, reference, language and subject, the QR header permits only an R4 resource ID, `authored` dateTime and a `meta` object containing up to eight profile entries. Unsupported fields block, including extensions, modifiers, implicit rules, tags, narratives, contained resources, primitive companions and additional authorship or workflow metadata. Keep these in the original resource for separate assessment.
- **Occurrences.** Resolve each linkId among the current parent's children. Each group occurrence must contain an answered descendant. A supplied display row carries only linkId and text. Omit unanswered questions and disabled branches. A supplied question requires a nonempty answer array with exactly one typed value per answer. Optional omitted parents introduce no required children. Missing required answers and a response with no answers warn in progress and block on completion. The checker never treats false or zero as missing.
- **Conditions.** The pair checker tests one `enableWhen` against an unconditional, non-repeating sibling in that same group or answer occurrence. It accepts `exists` with a Boolean test and `=` with a Boolean, integer or listed closed-choice Coding. It checks definitions even in omitted branches. Chains, cross-scope tests, multiple tests, read-only behavior, defaults, expressions, hidden controls, external value sets and unsupported extensions block. No answer flows between group repetitions.
- **Bounds.** The entry point accepts at most 256 KiB per document. The pair check limits the definition to 128 items, eight levels and 100 options per question, with up to 256 response items and 256 answer entries. A 65th finding blocks with `QR_ISSUE_LIMIT`. The form preflight and workbench preview each have their own limits.

## Answer types

| R4 Q type | Accepted QR value and local restriction |
|---|---|
| `boolean`, `integer` | JSON `valueBoolean` or integer-token `valueInteger` from −2,147,483,648 through 2,147,483,647. |
| `decimal` | Numeric `valueDecimal`, read as an integer or exact decimal. The local parser retains fractional zeroes and bounds precision and absolute scale to 128. |
| `date`, `dateTime`, `time` | `valueDate` and `valueDateTime` accept a valid year, year-month or full date. A clock on dateTime requires a full date, seconds and an offset up to ±14:00 or Z. `valueTime` requires seconds and forbids a zone. This subset allows up to nine fractional digits and excludes leap seconds. |
| `string`, `text` | Nonblank `valueString` of at most 4,096 UTF-16 units. A smaller positive `maxLength` counts Unicode code points. Unsupported length constraints block. |
| `choice`, `open-choice` | Distinct inline `answerOption.valueCoding` entries. Match `valueCoding` by system, version including absence, and code. A supplied display must agree with the listed display. Open choice also permits free `valueString`. No expansion, synonym substitution or terminology validation. |
| `quantity` | `valueQuantity` with numeric value, UCUM system, code and unit. No comparator or conversion. Match a supplied `questionnaire-unitOption` by system and code with unit equal to its display or, absent display, its code. Without options require identical unit and code and warn `QR_UNIT_UNCONSTRAINED`. A display-only workbench quantity lacks this evidence. |
| Other types | Unsupported, including attachments. The bridge excludes attachments independently of the SDF URL and reference restrictions. |

Follow the R4 extension contexts. [unit](https://hl7.org/fhir/R4/extension-questionnaire-unit.html) supplies a computable unit for an integer or decimal question whose answer stays numeric. [unitOption](https://hl7.org/fhir/R4/extension-questionnaire-unitoption.html) supplies alternatives for a Quantity. This checker accepts unversioned UCUM unit codings only. Matching a code does not establish its validity in UCUM.

The [Java tests](../../profiles/helsenorge/test/HelsenorgeResponseTest.java) exercise these local boundaries. The [independent HL7 validation](../research/helsenorge-validation.md) separately tested the three example pairs. Its draft-profile probes accepted an unversioned link, a changed language and an amended status, illustrating the need for local checks. The [completed-response adapter](instance-response.md) uses separate clinical mapping agreements. This review does not enable that conversion.

Published sources checked 2026-12-18 UTC include [R4 item types](https://hl7.org/fhir/R4/valueset-item-type.html), [datatypes](https://hl7.org/fhir/R4/datatypes.html) and [JSON](https://hl7.org/fhir/R4/json.html). The [HL7 evidence ledger](../research/evidence/fhir-sources.csv) and [NHN evidence ledger](../research/evidence/fhir-helsenorge-sources.csv) record versions, retrieval times and hashes.
