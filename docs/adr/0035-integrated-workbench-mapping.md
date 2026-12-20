# ADR 0035 · Integrated mapping in the existing workbench

Status: proposed. This ADR defines a planned continuation of [ADR 0012](0012-local-workbench.md). It does not claim new executable mappings, schema support or test results.

## Context

The workbench already exposes model inspection, mapping proposals, semantic review, form preview, return comparison and reports. These views currently start from one conversion workspace. A modeller also needs to select two existing definitions, register one or both instance-conversion directions, retain several model relationships and resume the work later.

These capabilities belong to the existing Bridge workbench. The [project specification](../specifications/workbench-mapping.md) defines the data model, user flow, direction registration and acceptance criteria.

## Proposed decision

Extend the single Workspace owned by `web/src/main.tsx` and `web/src/workspace.ts`. It carries the selected model revisions, route, direction and mapping revision lock. Existing Mapping, Semantic review, Form preview, Source & target, Round trip, Report and Files views consume that state. Navigation preserves draft work. A model or route change invalidates dependent results and prevents stale exports.

Use the existing Binding and MappingRegistry.Rule contracts. Add qualified references for relationships across model packages and project-owned orchestration documents for saving a workspace and planning one direction. Each executable route has an admitted, versioned implementation. Registry assertions and review-only references do not authorize data conversion. Keep the current DataPlan agreements and scoped policies unchanged.

Represent two-way support with two explicit directional routes. Keep registration, verified review, technical capability and round-trip evidence separate. References to models and rules use exact revision locks. Attach subsequent review, test and retirement evidence outside the immutable mapping revision to avoid circular locks.

Use the existing Java core, loopback worker, `POST /api/v1/run` and three-string reply. Add closed commands rather than another transport. An empty target continues to prevent target export. Multiple outputs use a versioned target package, verified as a whole and per output before download. No instance values are saved in a mapping workspace package.

Register added schemas in the existing schema checks, contract generator and Java validation entry points. Generate Java, TypeScript and .NET types in the current contracts tree. Extend the existing worker, browser and CI tests. The capability is built and delivered as part of Bridge, with the current local synthetic-use boundary.

## Consequences

The work can be delivered incrementally through WBMAP-1 to WBMAP-4 in the [roadmap](../architecture/roadmap.md). Model-pair registration can precede a general execution adapter, but the UI must state the missing capability. N:M relationships alone do not supply data-assembly semantics. Generating a Questionnaire does not establish reverse mapping or SDC conformance.

The [acceptance criteria](../specifications/workbench-mapping.md) require continuity across views, independent direction checks, exact exports, preserved repeats and context, and no automatic promotion of review evidence. [Project status](../../PROJECT_STATUS.md) records specification work separately from delivered runtime features. Existing accepted ADRs and the published preview are unchanged.
