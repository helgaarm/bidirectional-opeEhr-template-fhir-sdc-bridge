# 0025 · Keep SDC publication identity with the publisher

**Accepted for Milestone 11 engineering review on 19 December 2026.** Extends [0024](0024-independent-family-review.md) without changing the ClinicalModel 0.3.0 contract.

## Problem

The independently authored activity Questionnaire and its readable copy both lack two declarations required by the regular SDC 4.0.0 profile. The business version `1.2.0` identifies the revision. It cannot establish how the publisher orders revisions. A generated canonical could collide with a different form or cause a response to resolve to the wrong definition.

## Decision

Keep both files and the original validator findings intact. Compare independent item trees without constructing a temporary publication identity. Reserve the earlier experimental writer for new projections and their exact replay. A separate, read-only [declaration review](../mappings/sdc-publication.md) reports every missing field. It cannot emit a Questionnaire, update the manifest or authorize publication.

A publisher may provide another complete file. Check both independent file pins and compare all content after excluding only newly supplied root declarations. Reject changes to an existing declaration, the version, any answer rule, item, narrative, other extension or unrelated metadata. A human must still establish who controls the identifier and comparison policy. No network retrieval or expression evaluation is needed.

```mermaid
flowchart LR
    A[Original Questionnaire] --> B[Check root declarations]
    B -->|Missing| C[Report each omission]
    C --> D[Await publisher evidence]
    E[Separately supplied revision] --> F{Check both file pins and compare}
    A --> F
    F -->|Other changes| G[Block and require fresh mapping review]
    F -->|Only missing declarations supplied| H[Check candidate declarations]
    H -->|Incomplete| C
    H -->|Present| I[Review authority and run independent validation]
```

## Consequences

The original remains available for the tested base R4 and intermediate-model workflows. The publication check stays blocked until there is evidence for both declarations. Neither a successful comparison nor a validator result establishes publisher authority. The review accepts a limited URI and extension grammar and keeps unsupported shapes explicit. Changing a publisher's identity, version scheme, template or clinical content requires separate review.

See the [standards analysis](../research/sdc-publication-rules.md), [isolated validator results](../../validation/authoring/publication-standards.json) and [published example controls](../../validation/authoring/publisher-evidence.json).
