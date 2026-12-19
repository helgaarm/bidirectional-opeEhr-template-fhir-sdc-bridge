# Synthetic instance review

**Warning.** The openEHR–FHIR SDC Bridge is not intended for use as a medical device. Conversion may change or omit information. Check the result against the source before use.

Run `wire-af5227c33cf013114327c3ae25259fbf` on 2026-12-18 using clinical-data-0.1.0 and synthetic-measurements 1.0.0.
From response to composition.
FHIR 4.0.1 Questionnaire `https://example.org/fhir/Questionnaire/measurement-notes|1.0.0`.
openEHR RM 1.1.0 with XML-v1 OPT `bridge-draft-8bfaf4238cd722a5.v0`.
Mapping SHA-256 `a85e8add528042e900ec4cd0ec730a5682db7f0f4d3d6f29ee9837d1be29d18c`.
Input SHA-256 `cab43024fa22989ba9c202c1d0d86927d59780771bcf2d3141ab5c86d40e463a`.
Output SHA-256 `38df7f31fb8921c0dcc149bafb00b0b13cd51d3669aa44199ad0a3fc33b4d7c1`.

Readback matched the ordered answers and groups.
Counts include 6 answers, 2 group occurrences and 1 absent optional item.
Review the synthetic context and mapping. Clinical equivalence is unassessed. Independent validation is separate.

## Review findings

- The draft EVALUATION stores form answers. A clinical modeller must review its use.
- The bridge cannot verify a patient's identity.
- Keep the mapping with the data to interpret the original form items.
- Match each repeated answer within its own parent group.
- The execution context supplied the composer and event details.
- Retain the context for the patient reference, completion status and authored time. The Composition lacks these fields.
- Only the mapping restricts height to centimetres.
- JSON object order, spacing and escape spelling may change.

## Answer and group locations in the JSON views

| Link ID | Response | Composition |
|---|---|---|
| reading | `/item/0` | `/content/0/data/items/0` |
| height | `/item/0/item/0/answer/0` | `/content/0/data/items/0/items/0/value` |
| steps | `/item/0/item/1/answer/0` | `/content/0/data/items/0/items/1/value` |
| remark | `/item/0/item/2/answer/0` | `/content/0/data/items/0/items/2/value` |
| remark | `/item/0/item/2/answer/1` | `/content/0/data/items/0/items/3/value` |
| reading | `/item/1` | `/content/0/data/items/1` |
| height | `/item/1/item/0/answer/0` | `/content/0/data/items/1/items/0/value` |
| remark | `/item/1/item/1/answer/0` | `/content/0/data/items/1/items/1/value` |
