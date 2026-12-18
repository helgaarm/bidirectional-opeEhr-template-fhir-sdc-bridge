# ADR 0021 · Keep absence explicit inside each repeated group

**Accepted for local synthetic review on 18 December 2026.** This decision extends [ADR 0020](0020-scoped-mappings.md) with separate opt-in commands. The original policies, model and example remain unchanged.

## Clinical problem

The [family-history definition](../../examples/clinical-models/family-history.json) allows a relative to be recorded without a details collection. If the collection exists, it requires one field. That field must supply a Boolean or an authorized reason. An empty R4 required group and an empty openEHR CLUSTER cannot reliably carry the absent collection. Dropping the entire relative loses the person and event. Making details mandatory changes the admissible histories. A false clinical answer describes a finding. It cannot serve as a placeholder.

## Decision

Use a constrained, reversible structural projection. In both formats a repeat carries **one selected entry**. A real Boolean carries either truth value. A technical entry accepts true only. It identifies one precise absence state under the pinned definition mapping. An absent collection consumes no child occurrence. A withheld answer consumes a field occurrence with a specific system, version and code.

```mermaid
flowchart TD
    M[ClinicalModel 0.3.0] --> P{Explicit alternative policy}
    P -->|Supported| A[Checked structural projection and pinned manifest]
    P -->|Strict or unsupported| B[Withhold output and explain]
    A --> Q[R4 draft Questionnaire]
    A --> O[OPT XML v1 draft]
    S[Validated ClinicalSample] --> D[Encode each repeat separately]
    Q --> D
    O --> D
    D --> X[QuestionnaireResponse or ITEM_TREE and pinned context]
    X --> V{Exactly one entry per reviewed group}
    V -->|Boolean| T[Retain true or false]
    V -->|True technical marker| R[Resolve exact declared state]
    V -->|Missing or conflicting| B
    R --> J[Join occurrence context and verify whole sample]
    T --> J
    J -->|Mismatch| B
    J -->|Exact declarations| C[Return for review or transfer through 0.3.0]
```

The OPT constrains the total to one child and each alternative to at most one occurrence. The FHIR group uses separate optional Boolean questions. Its individual flags cannot enforce the exclusive choice. The bridge must enforce exclusivity and marker truth. Never preselect a Boolean. Never rely on an unmodified general-purpose renderer to enforce this policy.

## Evidence and limits

- Require one explicit extension policy, a closed [definition companion](../../schemas/absence-manifest.schema.json) and a separately pinned [occurrence context](../../schemas/absence-context.schema.json). The former supplies the mapping, the latter supplies occurrence identities and context. Neither contains a copy of the answered tree.
- Preserve the source model and sample digests. Verify the native structure and all relations before contracting the projection. Refuse changes to the marker mapping, identities, revision or the declared states. Keep the technical namespace out of ordinary scoped imports.
- No correspondence to a standard openEHR null flavour or FHIR data-absent reason has been clinically authorized. Technical markers are bridge-specific. The synthetic code stays in its original namespace.
- The [independent controls](../research/absence-validation.md) include validator-accepted contradictions. XSD, reference-model and Questionnaire checks each cover only part of the mapping. No general form processing, record creation, clinical approval or upgrade of the original writers follows.

The [mapping rules and commands](../mappings/explicit-absence.md) define the supported shapes. A broader policy requires target-specific evidence, independent tests and clinical review of any changed meaning.
