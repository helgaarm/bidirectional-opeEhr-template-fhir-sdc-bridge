# ADR 0012 · A private workbench over the existing converters

Accepted for the synthetic Milestone 8 implementation on 2026-12-18. Production deployment remains undecided.

## Context

A modeller needs to follow a field from its original definition through projection, review, return conversion and preview. Browser numbers can round or normalize literals. A saved model can be stale, an optional field can have a mandatory value inside it, and a plausible control can hide the loss of its unit. A UI that silently rebuilds a target from displayed values would undermine reproducibility.

## Decision

Use [React and TypeScript](../../web/src/main.tsx) for interaction and presentation. Bundle fonts, icons and the UI for offline use. Serve the bundle and a closed command set from a single [Python standard library process](../../web/server/serve.py) on IPv4 loopback. The CLI already uses Python to coordinate locked JVMs. This keeps the default installation free of another HTTP framework. It also limits concurrency and provides no authentication or public API.

Use [the Java core](../../core/) for import, conversion, explanations, mapping evidence, reviews and the demonstrated SDC session. Keep the larger Archie and EHRbase classpaths behind the optional native operations. JavaScript/Node and .NET clients continue to use the existing [model](../../examples/integration/), [data](../../examples/data-clients/), [SDC](../../examples/sdc-clients/) and [review](../../examples/semantic-clients/) contracts. Do not introduce another mapping policy language.

```mermaid
flowchart LR
  User[Modeller with synthetic definitions] --> App[Local React session]
  App -->|Same origin| Host[Loopback server]
  Host -->|Fixed paths| Library[Built assets and examples]
  Host -->|One command| JVM[Isolated Java worker]
  Host -->|Optional| Native[Offline readers and Archie draft check]
  JVM --> Core[Existing canonical model and policies]
  Native --> Core
  App -->|Explicit downloads| Files[Drafts and review evidence]
  Files -->|Separate test process| HL7[Offline HL7 Validator]
```

Each run has an explicit release, date, mode and policy. The UI retains source and verified export strings, uses identifiers from the manifest for row joins and restricts field proposals to a separate review document. The date defaults to the UTC calendar day. A business version never selects a FHIR release. The user can explicitly select another supported release before conversion. A new workspace clears answers, unsaved edits, comparisons and semantic sessions.

```mermaid
sequenceDiagram
  participant M as Modeller
  participant W as Workbench
  participant C as Local converter
  participant R as Return converter
  M->>W: Choose file, release and mode
  W->>C: Original bytes in a UTF-8 text field
  C-->>W: Envelope, findings, exact target if available
  alt Output blocked
    W-->>M: Show findings and withhold target downloads
  else Review draft
    W-->>M: Show links, metadata-only nodes and lost constraints
    M->>W: Run round trip
    W->>R: First target plus settings
    R-->>W: Fresh result and returned draft if available
    W->>W: Verify three hashes and align by manifest
    W-->>M: Differences, scope and unresolved claims
  end
```

## Alternatives and consequences

- A browser-only converter would duplicate the established Java and native readers. A shared remote service would introduce account, access-control and retention decisions. This bounded host suits a single trusted workstation. Browser downloads outlive it.
- A general SDC renderer would need an evaluation of expression execution, number preservation, terminology resolution and unsupported controls. The [renderer assessment](../mappings/workbench-renderer.md) records the smaller supported set and why the session is separate.
- [Semantic review](../mappings/workbench-review.md) reproduces evidence under the existing rules. An edited structural link, a proposal, a local simulation or a trusted digest in isolation cannot confer clinical approval. There is no service account or provider.
- [Comparison](../mappings/workbench-comparison.md) verifies the first target and the return conversion. The openEHR side compares a proposed graph. The FHIR side can compare actual returned JSON when the OPT reader is enabled. Neither comparator infers behavioural or clinical equivalence.
- New command types must declare accepted fields, limits, safe diagnostic codes, refusal cases and byte identity tests. A future public API needs separate authorization, threat modelling and an independent versioned contract.

## Integrated mapping continuation

[ADR 0035](0035-integrated-workbench-mapping.md) and the [integrated mapping specification](../specifications/workbench-mapping.md) extend this same workbench with model-pair selection, independent forward/reverse registration and resumable mapping. The [implemented flow](../tutorials/workbench-mapping.md) shares the existing Workspace, core, transport and test pipeline, and reuses the two admitted synthetic data agreements. This continuation preserves the local synthetic-use boundary of this accepted decision.
