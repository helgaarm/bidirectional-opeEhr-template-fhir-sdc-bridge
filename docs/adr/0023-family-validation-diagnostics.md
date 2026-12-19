# ADR 0023 · Keep validator outcomes and narrative meaning separate

**Accepted for bounded, local synthetic review on 18 December 2026.** Extends [ADR 0022](0022-family-history-composition.md) without changing the original record or fragment policies.

## Context

The SDK can deserialize the wrong clinical value type and then fail during template validation. An offline FHIR language warning can reflect missing terminology content. HL7 Validator can accept a readable response that contradicts the answers. These require different checks.

## Decision

1. Keep the original inputs, 18 adverse records and linked FHIR warnings pinned. Record a separate [diagnostic matrix](../research/validation-diagnostics.md). Require a completed check before counting violations. A skip or exception has a null count. Recognize only the precise observed exception in the research harness. Any unexpected outcome fails reproduction. The production and clinical gates stay closed.
2. Require exact native Boolean values and the declared OPT type. Never repair a value from its text, change the reviewed OPT, or substitute a permissive validator result for independent comparison.
3. Offer `absence-narrative/1.0.0` as an explicit transfer policy on the pinned English synthetic model. Derive a FHIR `additional` summary from the checked neutral occurrences. The record retains the same data and pinned context. A return transfer reconstructs the summary from structured answers and independently bound context. Any disagreement blocks conversion. Never execute or display supplied markup.
4. Check the exact English code in a temporary validation-only fragment from locked public inputs. Preserve the run with unmodified packages, require a missing-code control, and keep terminology out of the conversion process. Keep the same profile, questionnaire resolution and validation severity settings.
5. For the earlier scoped unit examples, require the exact UCUM edition and mass checks before forming an isolated two-code fragment. Keep the model’s actual unit options and precision rules authoritative. Retain the independent input’s missing-narrative warning.

## Consequences

Readers can reproduce both original warnings, see which change affects each one and detect a misleading summary even when HL7 reports success. Exact reproduction intentionally rejects equivalent rewrites. A caller who only has an independently authored narrative must retain it outside this review policy. The fixed English text includes event dates and answer states. It is sensitive even without names. Use synthetic fixtures only. Wider language, clinical wording, independent record import and renderer behaviour need separate evidence and review.
