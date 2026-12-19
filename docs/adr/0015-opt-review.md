# ADR 0015 · Identify OPT review items by source occurrence

**Status** Adopted for the offline Milestone 10 Norwegian CKM follow-up on 18 December 2026. Clinical use and production architecture remain outside this decision.

## Evidence

The original [definition policy](../mappings/definition-forms.md) projected two questions from seven Norwegian drafts. In one template, fifteen more choices have distinct fixed names on their containing clusters but share clinical paths. A path-derived link would collide. Two local at-codes also occur in different archetype dictionaries with different meanings. Four templates begin with an OBSERVATION. One contains an ACTION whose workflow cannot be represented by a group.

The [openEHR RM 1.1.0 EHR specification](https://specifications.openehr.org/releases/RM/Release-1.1.0/ehr.html) describes OBSERVATION history and ACTION description, time and state. [Common](https://specifications.openehr.org/releases/RM/Release-1.1.0/common.html) describes LOCATABLE names and paths. See the [AOM and XML sources](../mappings/opt-import.md), [source register](../research/evidence/openehr-sources.tsv) and [FHIR R4 Questionnaire](https://hl7.org/fhir/R4/questionnaire.html) for constraints and item identity. The following limits are bridge policy. The XML namespace alone does not establish an RM release.

## Decision

Keep the existing policy and its evidence reproducible. Enable [opt-review 0.1.0](../../mappings/openehr/opt-review.json) only through the full `--opt-review` option on `convert opt14`, R4 4.0.1, in the declared language. Replay verifies the recorded choice. The workbench, storage rules, national indexes and Helsenorge profile never select it automatically. The review contract binds the engine, policy digest, source representation and release. Both policies withhold all strict projections.

- A single OBSERVATION with occurrences 1..1 may become a group. Require review of the absent COMPOSITION context. Only the existing observation data path can contribute answers.
- A scoped ACTION under COMPOSITION content or SECTION items can contribute its single description ITEM_TREE. Keep protocol, time, transition alternatives and state outside the proposed questions. Completion cannot attest that an action happened.
- Use an exact, mandatory, singleton `name → DV_TEXT → value → STRING` chain with one closed C_STRING literal for display. Refuse patterns, open lists and assumed values. Store its source pointer with the form label and retain the dictionary label on the clinical owner. An identical restriction on an answer stays excluded.
- A collision among sibling `items` can proceed only for ordinary CLUSTERs with nonempty node IDs, occurrences 1..1, and distinct fixed names throughout the colliding set. Check compatibility normalization, case and whitespace and reject control and format characters. These checks do not detect all visually confusing text. Preserve every original path and report each affected cluster. Review missing sibling owners explicitly.
- Each review link is `oe-` followed by 32 hexadecimal digits of SHA-256 over UTF-8 `opt-review|sourceSha256|ownerXmlPointer`. The first digest covers the original bytes. The indexed XML pointer identifies a constraint in one document. It cannot identify an occurrence in patient data. A byte change requires fresh review of every link.
- Accept the narrow system spelling `base(YYYY)` when the outer identifier is exactly the same ASCII base and the suffix contains four digits. Keep the version as text, equivalence unknown and status unresolved. Preserve unit lists and per-unit limits in the graph. No system URI, UCUM conversion or prior answer is inferred.
- A template differential still blocks the document. Record each path and default location. The separate [snapshot checker](../../validation/norway/review_items.py) counts literal matches on the pinned definitions only. It never evaluates an expression or applies a default.

```mermaid
flowchart LR
    A[Verified OPT XML v1] --> B{Policy}
    B -->|Default| C[Original projection and evidence]
    B -->|Explicit R4 review| D[Scoped graph and source pointers]
    D --> E{Strict or blocked}
    E -->|Yes| F[Loss report only]
    E -->|No| G[Draft and complete review envelope]
    G --> H[Compare items against XML]
    G --> I[HL7 validator and controls]
    F --> J[Inspect withheld constraints]
    H --> K[Clinical and language review]
    I --> K
    J --> K
```

## Consequences

This recovers display structure for review and prevents link reuse between source revisions. We rejected deriving identity from translated labels, merging repeated paths and assigning a vocabulary URI to local codes. A standalone draft omits important constraints. Keep the private envelope and the [validation record](../../validation/norway/review.json) together. The [results](../research/norwegian-ckm.md#opt-in-review-results) give the measured limits. No consent to redistribute a model, executable data rule or clinical approval follows from these tests.
