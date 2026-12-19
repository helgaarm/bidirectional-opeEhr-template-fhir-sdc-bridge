# ADR 0019 · Define clinical constraints independently of the target

**Accepted for Milestone 11 synthetic engineering on 18 December 2026.** Clinical mappings, clinical use, distribution and production architecture remain subject to independent review.

[ADR 0020](0020-scoped-mappings.md) adds a separate review policy after these refusals. The original `author` entry point retains the behaviour below.

The [context review](../research/norwegian-question-context.md) found repeated entries where a mandatory owner and its value had different existence requirements. The [chemistry history](../research/norwegian-chemistry-defaults.md) exposed conflicting magnitudes and missing unit domains. The [standards comparison](../research/clinical-constraints.md) shows how a form, a stored entry and an observation can assign time and participants differently. Neither a label nor a neighbouring code resolves these choices.

## Decision

Extend [independent authoring](0018-independent-authoring.md) with a separately versioned [ClinicalModel](../../schemas/clinical-model.schema.json) and [ClinicalSample](../../schemas/clinical-sample.schema.json). The definition declares the policies. The sample explicitly instantiates them. One definition can be checked without a form, an OPT, a Questionnaire, a terminology service or a source document. Keep the clinical digest distinct from the source hash. Preserve the 0.1.0 imports and the 0.2.0 paired review contracts unchanged.

```mermaid
flowchart LR
    A[Clinical nodes and scopes] --> V[Validate definition]
    B[Optional view and bindings] --> V
    V --> L[Compute clinical digest]
    V --> D[Compare named revisions]
    S[Bound synthetic occurrences] --> C[Verify revision and ancestry]
    L --> C
    C --> T[Check roles, time and values]
    T --> G[Check each present collection]
    G --> R[Diagnostics without sample values]
    V --> P[Review writer capabilities]
    P -->|0.3.0| W[Withhold both drafts and identify losses]
    P -->|0.2.0| X[Existing paired review policy]
```

- Bind each node to its own scope or inherit the parent's scope explicitly. Resolve event identity along the exact occurrence chain. Treat subject, reporter and performer as separate declarations. Keep encounter, protocol, state and provenance local.
- Separate effective time from recording. Model interval inclusivity and precision directly. Compare nested times only when containment is declared, against the enclosing occurrence with the same granularity.
- Check collection existence, aggregate counts, child occurrences and allowed field states independently. A Boolean view condition cannot remove the last possible way to satisfy a collection minimum.
- Apply bounds and lexical precision after selecting a unit by system, version and code. Require an explicit bounded domain for counts. Never infer units from magnitude or normalize decimal commas.
- Require a new policy, reviewed mappings, positive cases and independent negative controls before either writer can consume 0.3.0. Refuse both outputs even in extended mode. A receipt or a form extension alone cannot establish preservation.

## Consequences

Keeping only a sidecar of extra properties would allow a caller to send a weaker definition to the old writers. A new version with mandatory declarations prevents such accidental downgrade. Keeping sample validation separate from visibility lets a modeller compare a new view against an unchanged clinical definition. Form submission, conditional answer behaviour and migration still require their own checks. An exact digest protects revision identity under replay. It authenticates neither the author nor a clinical judgement.

The experiment introduces no new runtime dependencies, external data access or clinical terminology mappings. The [contract and executable examples](../specifications/clinical-model.md) document the deliberately bounded sample language, refusal policy and evidence.
