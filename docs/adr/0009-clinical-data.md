# ADR 0009 · Bind clinical instances to a versioned form, template and context

**Accepted for the Milestone 5 synthetic experiment on 2026-12-18.** This decision authorizes no clinical model or storage.

## Problem

A link ID identifies a form item. A path identifies a location allowed by an openEHR template. Neither identifies an individual repeated answer. Neither gives a recorder, an event time or an EHR subject. For example, a response's authored time can occur after the clinical event. Deriving one from the other would change the record.

## Decision

Keep the [definition converters](0008-expanded-formats.md) separate. Bind two explicit, versioned agreements to their R4 source Questionnaires and replayed [draft storage models](0007-reverse-draft-boundary.md). Compile the item rules in the Java library. Use a typed ordered instance tree with parent-local repetition, plus a separate context and occurrence trace. Match both complete records to this contract in memory. Empty, unknown, conflicting or unrepresentable values stop the conversion. A successful result still requires review.

```mermaid
flowchart LR
    M[Locked mapping and source form] --> P[Replay draft OPT and check paths]
    P --> V[Validate ordered answers and context]
    C[Explicit synthetic context] --> V
    F[Response JSON or XML] <--> R[R4 adapter]
    R <--> V
    O[Composition JSON or XML or FLAT] <--> A[RM adapter]
    A <--> V
    V --> T[Read target back and compare]
    T --> E[Resource, warnings and occurrence trace]
    E --> X[Verify by replay before export]
    X -. synthetic examples .-> H[HL7 with local Questionnaires]
    X -. synthetic examples .-> S[RM and template checks]
```

The JSON path uses the existing seven-JAR Java 21 core. The local CLI keeps the SDK, XML and FLAT codecs outside that classpath. Its JSON and XML checks cover the actual wire bytes. The [independent validation suite](../research/milestone5-validation.md) runs separately from conversion. Neither the converter's internal readback nor a successful validator grants clinical approval.

## Alternatives and consequences

- A flat dictionary keyed by link ID would merge the notes of two medicines. A global counter would confuse the same child under two readings. The trace therefore records a separate location for each occurrence.
- Generating an OBSERVATION from a measured-looking label would require a clinical role and event model the form lacks. The single EVALUATION keeps answers for testing. It cannot support clinical measurement queries as if those roles had been reviewed.
- A source attachment could recover original bytes after losing an answer. The return converter receives only the new target, definition pair, mapping and context. Tests change answers before a return trip.
- Using a validator as the only admission rule would admit changed units and coerced numbers. The [mapping checks](../mappings/clinical-data.md) enforce exact local limits even when independent tools permit a broader domain.

Expanding to other templates needs a new explicit agreement, independent evidence and a clinical decision on each role, identity, missingness, timing, units and provenance. Keep data access and authentication outside the converter.
