# ADR 0020 · Require explicit evidence on both sides of a definition mapping

**Accepted for Milestone 11 synthetic engineering on 18 December 2026.** The decision covers an opt-in review policy. It grants no clinical approval, production use or redistribution rights.

## Problem

[ClinicalModel 0.3.0](../specifications/clinical-model.md) can require two to four measurements with separate events. Each measurement can carry a quantity with versioned units and lexical precision or a permitted absence code. An optional R4 answer alone cannot express that requirement. An OPT can require the ELEMENT and make its value optional, yet the allowed absence codes and recording policy still need a mapping. Guessing the missing declarations during import would create clinical meaning.

## Decision

Keep [the original writer refusals](0019-scoped-clinical-model.md). Add [scoped-review/1.0.0](../mappings/scoped-review.md) as a separate Java library and CLI policy. Its two readers expose native facts without access to a source definition. The identity of the clinical definition stays independent of either format. An explicit binding joins each fact to a clinical node, with remaining declarations in a closed [companion](../../schemas/scoped-manifest.schema.json).

```mermaid
flowchart TB
    A[Independent native definition] --> R[Read native facts]
    B[Externally pinned declarations] --> J{Join and validate}
    R --> J
    J -->|complete| M[ClinicalModel 0.3.0 with optional view]
    D[Authored neutral definition] --> M
    M --> P{Policy and target checks}
    P -->|extended| W[Write one draft and split declarations]
    W --> V[Read draft afresh and rejoin]
    V --> E{Full definition and evidence agree}
    E -->|yes| O[Review pair and loss report]
    O --> T[Independent native validation and adversarial readback]
    P -->|strict or conflict| F[Withhold output and report cause]
    E -->|no| F
    J -->|missing or inconsistent| F
```

- Strict mode refuses both formats while an external declaration is necessary. Extended mode still refuses an incompatible mandatory structure. An opt-in presentation proposal cannot modify clinical structure.
- Check the native byte digest, independent companion pin, complete key coverage, declaration compatibility and model validity. Re-split after import. For generated pairs, check both model digests and reproduce the exact native bytes. On projection, compare all JSON values including array orders with the original definition.
- Preserve clinical scope, occurrence and timing requirements separately from the view. Report every property’s carrier, any external constraints and the unverified clinical binding count. Review links never authorize instance processing.
- Transfers compose import and projection and expose the intervening model and both reports. A new draft cannot take over an independent source’s wrapper identity. Keep the original evidence privately where applicable.

## Consequences

A single unaccompanied file yields inspection only. Using a copied source document as the return value would miss changed native constraints. Treating one format as authoritative would discard the other’s semantics. This policy instead requires the native tree for hierarchy, types, counts and applicable labels. A changed file requires a new review even if only whitespace changed. A compromised pin store could substitute a different model. Keep trusted digests separately.

[Independent checks](../research/scoped-validation.md) distinguish native validity, definition equality, reconstruction and clinical equivalence. The existing import, clinical-data, Norwegian and Helsenorge policies remain separate. Extending the accepted grammar requires explicit evidence and tests for both directions.
