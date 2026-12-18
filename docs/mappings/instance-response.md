# Completed QuestionnaireResponse instances in FHIR R4

The [Java adapter](../../core/src/main/java/org/openehr/bridge/ResponseData.java) reads and writes a restricted **FHIR 4.0.1 QuestionnaireResponse**. The [mapping loader](../../core/src/main/java/org/openehr/bridge/DataPlan.java) accepts two pinned synthetic contracts. Each binds the Questionnaire bytes and its versioned canonical to a replayed draft OPT. The business version identifies the form revision. The contract selects the FHIR release separately. No reference is dereferenced and no terminology, translation or SDC expression is evaluated.

The [synthetic medicines response](../../examples/data/medicines/response.json) has two medicines. Only the first has a note. The [measurement response](../../examples/data/measurements/response.json) has two readings. The first includes a zero step count and two remarks. The second omits the count and includes one remark. Both examples show why the position of a repeated group matters.

## Matching the resource to its context

The bridge requires all six top-level fields below. Base R4 permits omission of several of them. An additional field anywhere in the response blocks conversion, including an identifier, metadata, narrative, extension, modifier extension or primitive companion such as `_valueString`. A more expressive resource requires a separate mapping decision. The adapter never drops an unsupported branch to emit a partial record.

| Field | Bridge check |
|---|---|
| `resourceType` | Exactly `QuestionnaireResponse` |
| `questionnaire` | Exact local Questionnaire URL, a literal `\|` and its version |
| `status` | `completed` in both response and context |
| `subject` | Only `reference`, equal to the context's subject string |
| `authored` | Exactly the timestamp supplied by the context, including the offset |
| `item` | Nonempty ordered array matching the local form hierarchy |

The supplied [context](../../examples/data/measurements/context.json) distinguishes the time of the last answer change (`authored`) from the openEHR event context start (`startTime`). The response carries no assertion about who composed the openEHR record. A subject reference alone cannot establish the author, recorder or respondent.

## Groups and typed answers

Resolve `linkId` among the current parent's children. The common checks enforce item order, requiredness and repetition for each occurrence. A group holds a nonempty `item` array. A question holds a nonempty `answer` array. Each entry contains exactly one value of the expected type. The subset excludes nested questions inside answers, mixed branches, explicit nulls and unanswered placeholders. An absent optional item stays absent.

| Questionnaire type | Response representation | Internal representation |
|---|---|---|
| `group` | One `item` object for each group occurrence | One object with `linkId` and ordered `items` per occurrence |
| `boolean` | `valueBoolean` | JSON Boolean, preserving `false` |
| `integer` | `valueInteger` | The form uses the signed 32-bit FHIR type. The count agreement admits only 0 through 2,147,483,647. |
| `string`, `text` | `valueString` | Nonblank original text up to 4,096 UTF-16 code units without carriage returns |
| `quantity` | `valueQuantity` | Positive decimal `magnitude` with the original scale and agreed UCUM `cm` unit |

A repeated question occupies one response item. For example, the two answers to `remark` in the first reading yield this single internal question within that reading.

```json
{"linkId":"remark","values":["Indoor measurement","Synthetic record"]}
```

The first height becomes `{"magnitude":"171.20","unit":"cm"}`. The response uses a JSON number for `value`, with `system` equal to `http://unitsofmeasure.org` and both `unit` and `code` equal to the unit in the mapping. Different display spellings, comparators, alternative systems and unit conversions are outside this subset. The bridge limits a plain decimal to 12 significant digits and zero to four fractional places. Trailing fractional zeroes count toward precision. Read the JSON with a decimal-preserving parser. A binary floating-point conversion can lose the distinction between `171.20` and `171.2` before the bridge receives the data.

## Normalization and evidence

An optional `item.text` must exactly match the label on the corresponding form item. The writer omits this repeated label. The conversion reports `MATCHING_ITEM_TEXT_NORMALIZED` when text was supplied. Different wording or translations block conversion. JSON member order, spacing and escape spelling can change. Keep the original source separately for exact recovery. Use synthetic inputs only and keep responses and answer values out of logs.

The [adapter tests](../../core/src/test/java/org/openehr/bridge/ResponseDataTests.java) check both fixtures through serialization and re-reading, including decimal scale, and exercise malformed and unsupported records. The [independent HL7 checks](../research/instance-fhir-validation.md) illustrate the role of the local contract. A bare canonical can resolve when only one form version is available. A height in kilograms can still match the form's Quantity type. The bridge rejects both changes. Only the [measurement mapping](../../examples/data/measurements/mapping.json) supplies the machine-readable centimetre restriction. These tests establish no clinical equivalence, external terminology validation or SDC profile conformance.

The [R4 QuestionnaireResponse definitions](https://hl7.org/fhir/R4/questionnaireresponse-definitions.html), [Questionnaire repetition rules](https://hl7.org/fhir/R4/questionnaire-definitions.html#Questionnaire.item.repeats), [Quantity and primitive definitions](https://hl7.org/fhir/R4/datatypes.html) and [JSON representation](https://hl7.org/fhir/R4/json.html) were retrieved on 2026-12-18 for release 4.0.1, published 2019-10-30. See the [source register](../research/evidence/fhir-sources.csv) for hashes. The review also checked the StructureDefinitions in the [locked](../../scripts/hl7-validator.lock.json) `hl7.fhir.r4.core#4.0.1` package. The SHA-256 of `package/StructureDefinition-QuestionnaireResponse.json` is `afd2f6266651a4e4a21580b6acba4b42985dd1eb2957e5ad93789722c8fa7dc6`.
