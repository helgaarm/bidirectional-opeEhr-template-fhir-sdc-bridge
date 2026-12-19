# Synthetic instance review

**Warning.** The openEHR–FHIR SDC Bridge is not intended for use as a medical device. Conversion may change or omit information. Check the result against the source before use.

Run `wire-942334d39fb7764012289d07fa4279ce` on 2026-12-18 using clinical-data-0.1.0 and synthetic-medicines 1.0.0.
From response to composition.
FHIR 4.0.1 Questionnaire `https://example.org/fhir/Questionnaire/medication-intake|1.0.0`.
openEHR RM 1.1.0 with XML-v1 OPT `bridge-draft-6ce605cf090dac92.v0`.
Mapping SHA-256 `0c2c2b3de80e67efab3f11b7a9cda2bb07512ba2ba8f297ffa17660549e2f5c1`.
Input SHA-256 `778364207e5fbf61621694e455a99b9d21ee329eb25d59bb9b30109b394781ae`.
Output SHA-256 `09982eeb4dcc1783130a0c32d6a7528c4b580b77e7bc910bbd3bf8ea8f76872c`.

Readback matched the ordered answers and groups.
Counts include 5 answers, 3 group occurrences and 1 absent optional item.
Review the synthetic context and mapping. Clinical equivalence is unassessed. Independent validation is separate.

## Review findings

- The draft EVALUATION stores form answers. A clinical modeller must review its use.
- The bridge cannot verify a patient's identity.
- Keep the mapping with the data to interpret the original form items.
- Match each repeated answer within its own parent group.
- The execution context supplied the composer and event details.
- Retain the context for the patient reference, completion status and authored time. The Composition lacks these fields.
- JSON object order, spacing and escape spelling may change.

## Answer and group locations in the JSON views

| Link ID | Response | Composition |
|---|---|---|
| review | `/item/0` | `/content/0/data/items/0` |
| current-use | `/item/0/item/0/answer/0` | `/content/0/data/items/0/items/0/value` |
| medication | `/item/0/item/1` | `/content/0/data/items/0/items/1` |
| medication-name | `/item/0/item/1/item/0/answer/0` | `/content/0/data/items/0/items/1/items/0/value` |
| medication-notes | `/item/0/item/1/item/1/answer/0` | `/content/0/data/items/0/items/1/items/1/value` |
| medication | `/item/0/item/2` | `/content/0/data/items/0/items/2` |
| medication-name | `/item/0/item/2/item/0/answer/0` | `/content/0/data/items/0/items/2/items/0/value` |
| follow-up | `/item/1/answer/0` | `/content/0/data/items/1/value` |
