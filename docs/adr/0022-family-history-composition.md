# ADR 0022 · Validate the complete family-history COMPOSITION

**Accepted on 18 December 2026 for local synthetic review only.** This extends [ADR 0021](0021-explicit-absence.md) with a separate `absence-record/1.0.0` policy. It leaves the ITEM_TREE path, independent authoring contracts and strict-mode refusals unchanged.

## Why a separate record policy

The original ITEM_TREE proves which alternative was selected within each repeat. It says nothing about the composer, entry subject, event context or owning template. An in-progress R4 response cannot supply those facts either. Embedding an unexamined source header in the return path could hide changes to the original clinical meaning.

## Decision

1. Convert through the same standards-independent ClinicalModel and ClinicalSample 0.3.0. Keep storage metadata outside both contracts. Require an [execution file](../../schemas/absence-execution.schema.json) bound to the complete definition, sample and index subject. A required value with no evidence stops conversion.
2. Reuse the RM header builder and the reviewed OPT dictionary. Check one historical evaluation of a patient’s history with relative-specific child scopes. The explicit `PARTY_SELF` on the EVALUATION applies to the index patient. Relative identities, event dates and the identity of the respondent remain in the occurrence context. This is a synthetic modelling assumption.
3. Decode the full header and tree. Verify type, value, ancestry, order, counts and the selected alternative at each parent. Recompute the pinned sample after joining the identities. Require exact re-encoding of the native instance. Preserve the execution file externally when returning to FHIR. Do not infer response completion, encounter identity, clinical status or a terminology mapping.
4. Keep [independent validation](../research/composition-validation.md) separate from deterministic conversion. XSD, XMLBeans, SDK readback, Archie invariants, the Web Template walk and a direct OPT comparison detect different problems. A successful CLI transfer still requires independent validation of its exact output.

```mermaid
flowchart TD
    F[Linked R4 response and Questionnaire] <--> S[SDC adapter]
    S <--> C[ClinicalModel and ClinicalSample 0.3.0]
    C <--> O[Scoped OPT and COMPOSITION adapter]
    O <--> R[OPT XML v1 and canonical JSON record]
    M[Pinned manifests and occurrence contexts] --> S
    M --> O
    E[Pinned execution context] --> O
    R --> V[Archie RM and SDK Web Template validation]
    R --> D[Direct OPT check and typed XML readback]
    F --> H[HL7 form and linked response checks]
    H --> A[Compare original and returned declarations]
    V --> A
    D --> A
    C --> A
    A --> B[Report differences and refuse unsafe transfers]
```

## Consequences

- [A mixed family history](../../validation/authoring/family-repeats.json) can preserve a withheld answer, no details for a second person and a typed answer for a third. A true technical marker is never evidence of a positive finding.
- The native response cannot retain the source record header. Reviewers need the exact execution file, both manifests and occurrence evidence. A new set of trusted pins describes a new review. File hashes cannot verify a person's identity or attest to authorship.
- Independently authored records, other header profiles, multi-field details, clinical code equivalences and repository acceptance remain outside this decision. Clinical review and authorization are required before using these assumptions for care.
