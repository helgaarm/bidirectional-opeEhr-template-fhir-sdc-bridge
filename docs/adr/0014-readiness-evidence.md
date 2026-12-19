# ADR 0014 · Keep evidence and authorization separate

**Status** Adopted for the Milestone 10 assessment on 2026-12-18. Production use remains blocked.

A valid resource can contain an unreviewed clinical inference. Validators can also overlook malformed instances. A single green status or aggregate coverage figure would hide the difference.

## Decision

Record model, data, validator, security, dependency and operational results by scope. Keep negative controls and accepted counterexamples visible. Keep optional Helsenorge evidence apart from generic Norwegian processing. The offline [assessment](../../validation/readiness/assess.py) checks selected source and evidence digests, versions, validator settings, mutation counts and exact input bindings. A changed record fails review. A matching record leaves production, clinical approval and release authorization false.

```mermaid
flowchart LR
    A[Locked sources and synthetic cases] --> B[Conversion and readback]
    B --> C[Independent validators and negative controls]
    B --> D[Clinical counterexamples]
    E[Build, security, performance and licences] --> F[Scoped engineering record]
    C --> F
    D --> F
    H[Optional Helsenorge tests] -->|separate findings| F
    F --> G[Production blocked]
    G -.-> I[Independent reviews and remediation]
    I -.-> J[Separate owner decision]
```

The [local Docker run](../tutorials/runtime-assessment.md) uses in-memory storage with a fixed synthetic snapshot. This makes retrieval repeatable without credentials or a remote route. A real CDR will need a separate assessment. Builds use fixed inputs and compare output bytes within one toolchain. The [security follow-up](../security/milestone10-follow-up.md) retires execution of the older Refero harness. Its results stay in version history. The Helsenorge mapper has an independent dependency lock. Historical vulnerable package versions serve as positive OSV controls without installing them. A version present in any active scope always counts there, even when a control matches the same advisory.

### Licence and distribution evidence

Keep the [manifest inventory](../security/dependency-assessment.md) separate from [observed image contents](../security/image-inventory.md). Record the [base and reader-enabled workbenches](../security/dependency-assessment.md#workbench-configurations) separately. Treat Python libraries imported by the optional readers as runtime dependencies when enabled. A comparison-only dependency can appear in an exercise image. Validate embedded identifiers in their own scopes, reconcile the six original priority findings against their exact package versions and retain governing files in local builds. An archive digest can verify bytes but cannot establish permission to redistribute. Use separate explicit refusals for production and distribution. The [review inputs](../clinical/independent-inputs.md) omit observed results so independent reviewers can record expectations first.

## Consequences

Renew evidence when the implementation, dependencies, contracts, platform or intended use change. A digest detects changes against a trusted revision. It cannot authenticate a reviewer. Consult the [assessment](../research/milestone10-readiness.md) before proposing a deployment. There is no automatic release path.
