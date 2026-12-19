# ADR 0018 · Author a clinical definition before choosing a representation

**Accepted for the Milestone 11 experiment on 18 December 2026.** The owner approved continuing the canonical model work. Production architecture, terminology, clinical mappings and distribution still require separate review.

## Evidence

[ADR 0001](0001-linked-intermediate-models.md) separates clinical constraints from presentation. The [0.1.0 contract](../specifications/canonical-model-v1.md) requires a source, an RM class on every clinical node and a linkId on every form item. Those requirements help when importing. They also require an independent author to choose details of the target formats too early. The [definition round trips](../research/roundtrip-results.md) changed constraints in all three cases. [Norwegian CKM](../research/norwegian-question-context.md) demonstrates why a shared prompt, a single allowed value or an adjacent item cannot establish identity.

## Decision

Add a separately versioned [AuthoringModel 0.2.0](../../schemas/authoring-model.schema.json) to the canonical family. Retain 0.1.0 ModelPackage as the evidence-bearing interchange for the existing readers. No implicit upgrade, invented source or rewrite of earlier model hashes. Keep Java 21 as reference with the same local checks and generated types for Java, TypeScript and .NET.

Define clinical meaning locally, including subject, time, domain and occurrences. Define the view separately, including ordering and a constrained Boolean condition. Connect nodes explicitly. Preserve the ordered chain of bound ancestors on both sides. Require a binding for every field, question and non-singleton clinical group. The two independent projections share the checked definition. Neither projection may parse the other target.

- With no view, require explicit selection of clinical-order to propose one. Copy only authored labels and identities. Never replace a supplied layout. The R4 adapter uses the chosen view, bindings, answer domains and occurrence bounds. A display creates no clinical assertion. Only controlled Boolean equality becomes enableWhen.
- The OPT adapter receives only the clinical subset and its digest. It lowers that subset into the existing typed clinical package and reuses the checked [draft OPT writer](../mappings/draft-opt.md). The EVALUATION wrapper is an explicit storage assumption. It has no authority to classify an independently modelled clinical event.
- Publish both drafts together only in a local extended review result. Refuse both if either target cannot carry a supported structural constraint. Always refuse strict equivalence. Keep the complete authoring input separately, tie it to the result by hash and replay it before export.
- Read each target back independently. Compare the declared intersection and enumerate missing dimensions. Byte hashes and valid files alone cannot establish clinical or behavioural equivalence.

```mermaid
flowchart LR
    C[Clinical tree and context] --> G[Check identifiers, scopes and domains]
    V[Presentation tree and conditions] --> G
    B[Explicit bindings] --> G
    G -->|Clinical subset only| O[Clinical graph for draft storage]
    G -->|Bound view| F[R4 item adapter]
    O --> X[Draft OPT XML v1]
    F --> Q[Draft Questionnaire]
    X --> R[Read back independently]
    Q --> R
    G --> M[Manifest and losses]
    R --> T[Compare against definition]
    M --> T
```

## Consequences

Prompt-only changes should leave the OPT byte-identical, while a clinical-only definition change can leave a form identical. The manifest is therefore necessary for safe identity. A source-independent model can express more than this pair of writers. Review-only terminology, clinical context, unbounded repetitions, alternative units and finite bounds require explicit accounting. A form-first detour through a Questionnaire would make the screen hierarchy determine storage. Widening the frozen 0.1.0 schema in place would weaken earlier replay guarantees.

Reference points are the [R4 Questionnaire definition](https://hl7.org/fhir/R4/questionnaire-definitions.html), [R4 narrative](https://hl7.org/fhir/R4/narrative.html), [AM 2.3.0 AOM 1.4](https://specifications.openehr.org/releases/AM/Release-2.3.0/AOM1.4.html), [RM 1.1.0 Data Structures](https://specifications.openehr.org/releases/RM/Release-1.1.0/data_structures.html) and [locked ITS-XML and SDK evidence](../comparison/fixtures.md). See the [authoring specification](../specifications/authoring-model.md) for operational limits and migration rules.
