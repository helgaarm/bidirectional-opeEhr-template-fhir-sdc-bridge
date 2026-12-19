# Versioned instance mapping

Milestone 5 implements two test agreements. A successful conversion produces a review record. It does not establish that either form is an authoritative clinical information model.

| Agreement 1.0.0 | Source Questionnaire, R4 4.0.1 | Replayed OPT XML v1 | Test case |
|---|---|---|---|
| [Synthetic medicines](../../examples/data/medicines/mapping.json) | [medication-intake 1.0.0](../../examples/reverse/inputs/medication-intake.json) | [bridge-draft-6ce605cf090dac92.v0](../../examples/reverse/generated-intake.json) | Two medicines, a note on the first only, a false Boolean |
| [Synthetic measurements](../../examples/data/measurements/mapping.json) | [measurement-notes 1.0.0](../../examples/data/measurements/questionnaire.json) | [bridge-draft-8bfaf4238cd722a5.v0](../../examples/data/measurements/model.json) | Two readings, three notes and one zero count |

## Admission and release identity

[DataPlan](../../core/src/main/java/org/openehr/bridge/DataPlan.java) accepts the two locked mapping digests. Each [mapping](../../schemas/instance-mapping.schema.json) has status `test-only` and approval `unapproved`. The loader checks the complete source form hash and canonical with business version. It replays draft generation from that form, then checks the template ID and XML hash. Every item needs one rule with the original link ID, parent path, node ID, RM class, form type and matching required and repeat flags. A missing, duplicate, extra, unprojected or conflicting item stops the run. No lookup by label, remote canonical or caller-supplied trust flag occurs.

Version the mapping again when changing a model or rule. Review the source changes, update both digest bindings, add positive and refusal tests and rerun both validators before admitting a replacement lock. Schema version `0.1.0` is separate from the agreement, business version, FHIR release, template revision and RM version. There is no automatic migration from another agreement.

## Bidirectional rules

These conditions apply to both readers and writers. Exact preservation below concerns the admitted **values**. The broader relationship between a clinical entry and a form remains unassessed.

| Form and response | RM 1.1.0 | Classification and limits |
|---|---|---|
| Completed response | COMPOSITION with one EVALUATION and ITEM_TREE | Structural storage only. The form and role decisions remain external. |
| Group occurrence | One CLUSTER | Structural. Same parent, same order, up to 100 occurrences per repeating group per parent. |
| Repeating answers on one question | Consecutive ELEMENTs with the same ID | Conditional. Preserve answer order within each occurrence, up to 100 values per question. |
| `valueBoolean` | DV_BOOLEAN | Exact Boolean. False is present. |
| `valueInteger` | DV_COUNT | Conditional. Accept integer tokens from zero through 2,147,483,647. |
| `valueString` for string or text | DV_TEXT | Conditional. Preserve up to 4,096 UTF-16 code units without normalization. The [answer guard](../../core/src/main/java/org/openehr/bridge/AnswerLedger.java) rejects carriage returns, Unicode format controls and answers made only of whitespace, combining marks or the listed blank fillers. The form supplies the original question type. |
| `valueQuantity` | DV_QUANTITY | Conditional. Positive plain decimal, up to 12 significant digits and four decimal places. Require exact UCUM system, unit and code `cm`. Keep precision equal to the fractional digit count. Never convert units. |
| Optional absence | Absent node | Exact for omission. Omission gives no reason. Neither nulls, empty placeholders nor RM null flavours are admitted. |
| Matching question label | Form metadata | Normalized with a warning. Conflicting text, extensions, extra metadata, coded answers and unknown structures block the entire conversion. |

The two agreements store form content under a draft EVALUATION. A recorded height has no separate observation time, protocol or state in this structure. A medicine name gives no medication code or order. The converter generates no OBSERVATION, prescription, diagnosis, history, encounter or clinical resource from these answers.

## Execution context and trace

The [context contract](../../schemas/instance-context.schema.json) requires every field, including `Patient/synthetic-1`, `completed`, authored time, a synthetic composer, separate event start, language, territory, encoding, RM release, category, setting and subject role. Date-times include seconds and an explicit offset. Where the source carries a value it must agree with the context. The bridge never copies answer time into event time.

Both synthetic agreements concern events that have begun by the time of the completed response. In both directions [ClinicalData](../../core/src/main/java/org/openehr/bridge/ClinicalData.java) compares `startTime` and `authored` as instants. A later event start blocks conversion with `EXECUTION_CONTEXT_REFUSED`. Equal instants with different offsets are allowed. Each field keeps its spelling. This local rule also applies to SDC historical sources and submissions. It does not constrain unrelated forms or establish when any particular reading was taken.

- On conversion to openEHR, the composer and event come from the context. PARTY_SELF does not encode the patient reference, completion status or authored time. Keep this context for the return trip.
- On conversion to FHIR, the context supplies those response fields. The response omits the composer and event details. A different context can change a new conversion where the source lacks those facts. Replay of an existing result binds the original context bytes.
- The context cannot authenticate a person or an EHR. Identity linkage, provenance signatures, clinical entry roles, event interpretation, permissible nulls and unit or terminology policies require review before any clinical adoption.

[AnswerLedger](../../core/src/main/java/org/openehr/bridge/AnswerLedger.java) validates the ordered answer tree. It counts optional omissions only in present parents and limits answers plus groups to 256. A template path can have many occurrences. Each trace row adds a zero-based occurrence within its parent and JSON pointers into both records. For example, the first reading's second remark at `/item/0/item/2/answer/1` maps to `/content/0/data/items/0/items/3/value`. The second reading starts a fresh answer index. The trace uses the decoded JSON views for XML and FLAT too.

## Reading the result

[ClinicalData](../../core/src/main/java/org/openehr/bridge/ClinicalData.java) reads the generated target again and compares typed answers. The [CLI](../../scripts/data.py) adds wire evidence. The [result schema](../../schemas/instance-result.schema.json) requires a resource, report, occurrence trace and wire block. See [example JSON](../../examples/data/measurements/result.json) and [review](../../examples/data/measurements/review.md).

- `report` binds the Java JSON representations, date, engine, mapping, form, template and context. It separates counts from semantic assessment. The validation field reports only the in-process check. Independent results are [separate evidence](../research/milestone5-validation.md).
- `wire` hashes the actual input and exported bytes. Its ID includes the Java run ID, both formats, digests and normalizations. JSON object ordering, whitespace and escape spelling may change. The CLI sorts JSON object keys, so this digest can differ from the Java digest. Both preserve array order and numeric scale.
- Replaying a request verifies every byte of the saved CLI envelope. This protects against editing an answer and recomputing only the target hash. It provides no signature or clinical authorization. Conversion back uses the target record itself, never a copy of a source response embedded in a report.
- A refusal returns a diagnostic code without answers or a partial resource. Detailed decoder errors are withheld to avoid disclosure.

See [R4 JSON](instance-response.md), [R4 XML](instance-xml.md), [canonical RM JSON](instance-composition.md), [canonical RM XML](instance-composition-xml.md), [FLAT](instance-flat.md) and the [walkthrough](../tutorials/milestone5-data.md).
