# ADR 0008 — Keep source constraints and version checks at the adapter boundary

**Accepted for Milestone 4 experiments on 2026-12-18.** Clinical adoption, production library distribution and instance conversion remain separate decisions.

## Evidence

The [initial round trips](../research/roundtrip-results.md) changed two required answers after Web Template projection. A simplified form cannot reliably recover the difference between attribute existence, collection cardinality and object occurrences. The same problem affects OET rules that refer to an absent archetype. The [library comparison](../comparison/decision.md) established complementary strengths in the Java, TypeScript and .NET ecosystems. The [version probes](../research/fhir-versions-validation.md) show that a legal item type or extension in one release may fail under another.

## Decision

1. Preserve the canonical 0.1.0 contract and the existing Web Template path. Admit [typed OPT XML](../mappings/opt-import.md), [standalone ADL](../mappings/adl-import.md) and [OET authoring constraints](../mappings/oet-import.md) through separate readers. Preserve their reported exclusions and original source digests. Isolate Archie and the EHRbase SDK from the core classpath. Python handles local acquisition, XML guards, OET binding, validation and process limits. Java owns shared clinical-to-form mapping. TypeScript provides a second ADL parse. Node and .NET integrations use the same conversion policy.
2. Keep explicit versions. Select the input grammar and requested FHIR release separately. Never use a business version or extension as a release detector. Use native R4B and R5 choices on import and export. Inspect R4 SDC with a separately selected guide. Leave expressions inert.
3. Keep unbound authoring structure reviewable. Bind only one explicit matching EVALUATION dependency under the tested rule set. Block incompatible dependencies and unsupported mandatory rules. OPT2 support is a standalone text experiment. No generic template compiler or automated archetype selection is authorized.
4. Issue draft forms in extended mode with one ledger entry per clinical node and a list of losses. Withhold quantity questions that lack a defined unit list. Preserve quantity limits per unit and keep optional items optional when the pinned extension context disallows their upper bound. Strict mode withholds the form. Require source replay for export, including the exact dependency bytes. Independent validators run separately.
5. Re-read actual OPT XML without the source Questionnaire. Align the returned items by path only after conversion. Count new groups, changed identifiers and lost item properties separately from behavioural and clinical review.

```mermaid
flowchart LR
  OPT[OPT XML v1] --> Guard[Local XSD and XMLBeans]
  Guard --> G[Clinical graph and exclusions]
  ADL[ADL and experimental OPT2 text] --> Archie[Archie validation]
  Archie --> G
  O[OET XML] --> Bind[Guarded binding or unresolved inventory]
  Archie -->|Explicit ADL 1.4 dependency| Bind
  Bind --> G
  G --> P[Shared Java projection]
  P --> F[Form graph and draft bindings]
  F --> Q[Release-specific Questionnaire]
  P --> L[Loss report and source evidence]
  Q --> HL7[Independent release validation]
  Other[Independently authored Questionnaire] --> Read[Release-specific import]
  Read --> Storage[Reviewable draft OPT or refusal]
  Storage -->|XML only| Guard
  Other -->|R4| Review[Static STU 3 or STU 4 review]
```

## Consequences

There is one form projection policy for the five new reader selections. It cannot reconstruct authoring intent lost during flattening. [Direct readback](../research/milestone4-validation.md) preserves more required flags in the tested R4 case but still loses a code and changes a type. A standalone draft cannot enforce all storage constraints. Consumers need the manifest, the original versions and the review report. Runtime support for prepopulation, extraction, clinical answers and remote repositories remains outside this decision.
