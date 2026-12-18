# ADR 0007 — Separate form import, model reuse and draft answer storage

Adopted for the Milestone 3 experiment on 2026-12-18. Clinical approval and production adoption remain open.

## Problem

A FHIR R4 Questionnaire prescribes what a form asks. Even an explicit item code may leave the clinical entry class, event, subject, protocol, precision, missingness and context unknown. Repetition can describe multiple answers or multiple groups. A form section need not be an openEHR CLUSTER. [Medication screening](../../mappings/openehr/medication-review.json) illustrates the ambiguity. A published archetype permits Boolean, text and coded responses inside repeating events. A required Boolean question supplies too little evidence to select and constrain that archetype.

## Decision

Use three separate operations on the [linked canonical model](../specifications/canonical-model-v1.md).

1. [Import](../mappings/questionnaire-import.md) explicitly identified R4 4.0.1 JSON into an ordered form with source locations, inert evidence and exclusions. Leave the clinical graph empty. Keep clinical concepts unresolved and never execute extension content.
2. [Check reuse](../mappings/archetype-reuse.md) against a separately supplied Web Template 2.3 with explicit item and path rules. Bind review evidence to model bytes, canonical graph hashes, rule scope and a trusted external digest. Return candidate or reviewed references. Never manufacture approval, silently switch to a generic draft or claim that a review authenticates a clinician.
3. [Propose storage](../mappings/draft-opt.md) only on an explicit request. Strict mode always withholds generic storage because the source cannot authorize an entry role. In extended mode the [fixed policy](../../mappings/openehr/r4-generic-storage.json) permits an unmanaged draft with a single provisional EVALUATION and explicit losses. This is one possible way to review answer storage. Clinical modellers may reject the entire structure. No code or extracted value becomes a patient assertion.

```mermaid
flowchart LR
  Q[R4 Questionnaire JSON] --> I[Form import and exclusions]
  I --> C[Canonical form]
  C --> P{Selected operation}
  P -->|Reuse| R[Check scope and evidence]
  W[Existing Web Template] --> R
  M[Rules and trusted digest] --> R
  R --> L[Blocked plan or reviewed references]
  P -->|Generic strict| B[Blocked report without XML]
  P -->|Generic extended| G[Proposed clinical graph]
  G --> O[OPT XML v1 writer]
  O --> V[Source-bound envelope and losses]
  V --> X[Replay and independent OPT checks]
  V --> A[Replay and Archie entry projection]
  A --> T[ADL2 parser and tree comparison]
```

Keep the seven-JAR core. The internal XML writer consumes the candidate graph and has no access to the original form bytes. It supports a narrow, fixed grammar. The complete [reverse envelope](../../schemas/reverse-result.schema.json) binds source evidence, manifest, review report and any XML draft. Export replays the complete result from the source bytes. A hash alone cannot authorize an edited document. Output remains a draft after verification.

Use the existing, separately locked SDK process to check the XML and produce an independent Web Template. Also use Archie to serialize and validate a candidate ADL2 entry from the replayed graph, then compare it through a separate TypeScript parser. The entry omits the COMPOSITION. The OPT uses local `at` codes, while the ADL uses independent `id` codes. Neither output was compiled from the other. This avoids claiming an authoring round trip or introducing two competing production model libraries.

## Alternatives and consequences

- Restoring saved source fields could reproduce a form exactly while hiding changes in constraints. The [round-trip experiment](../research/roundtrip-results.md) reads returned structures from serialized artefacts alone. Manifests align identities for comparison.
- Matching by captions or by a single code could assign the wrong time window, parent or value domain. Reuse stays blocked on the bundled proposals. Clinical acceptance requires governed mappings and template-level review.
- Generating strings for unsupported values would weaken answer sets, conditional logic and quantity semantics. Excluded branches retain evidence and diagnostics. Incomplete drafts can omit required questions and change the effective minimum for surviving children. A draft is unsuitable for collecting or storing data.
- General-purpose OPT import, compiling differential templates, CDR acceptance, expression translation, signed review and data conversion need independent future work. This decision authorizes none of those uses.
