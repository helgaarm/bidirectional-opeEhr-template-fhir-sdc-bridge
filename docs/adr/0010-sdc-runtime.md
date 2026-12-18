# ADR 0010 · Separate population, form behaviour and extraction

**Accepted for the Milestone 6 experiment, 2026-12-18.** The implementation handles local synthetic examples on FHIR R4 4.0.1. It has no authority to make clinical assertions or submit transactions.

## Why there are separate operations

An existing openEHR EVALUATION can provide initial answers without authorizing an Observation. A form can calculate a total while a user is editing it. A completed response may need review before it can enter another record. These steps require different evidence and have different failure conditions.

The [R4 and SDC research](../research/fhir-sdc-ecosystem.md) distinguishes observation, expression and StructureMap population from four extraction mechanisms. The published OperationDefinitions for SDC [3.0.0](https://hl7.org/fhir/uv/sdc/STU3/OperationDefinition-Questionnaire-populate.html) and [4.0.0](https://hl7.org/fhir/uv/sdc/STU4/en/OperationDefinition-Questionnaire-populate.html) differ in how they accept a form and source data. Neither supplies a mapping to an openEHR Composition. Keep these differences explicit.

## Decision

Use [SdcBridge](../../core/src/main/java/org/openehr/bridge/SdcBridge.java) as a common Java entry point. It checks original tokens, release, request limits and date, dispatches one operation, then binds the input, target, trace and review metadata for replay. Operations keep their own agreement and typed inputs.

```mermaid
flowchart TD
    Local[Local synthetic Compositions] --> Validate
    Capture[Captured AQL result] --> Query[Check fixed query, EHR and template]
    Query --> Validate[Validate each record with its M5 context]
    Validate --> Select[Apply source age and conflict policy]
    Select --> Draft[In-progress response with per-field policy]
    Draft --> Review[Review answers, supply completed response and new context]
    Review --> Locks[Replay source selection and check edits]
    Locks --> Native[Draft native openEHR Composition]
    Q[Separate form with launch data and in-progress response] --> Rules[Compile typed expressions and check dependencies]
    Rules --> Step[One form session step]
    Completed[Separate coded forms and completed responses] --> Obs[STU 3 or 4 Observation extraction]
    Completed --> Def[STU 4 definition extraction]
    Obs --> Preview[Local review of proposed FHIR creates]
    Def --> Preview
    Native --> Checks[Replay and independent fixture checks]
    Step --> Checks
    Preview --> Checks
```

- **Population** uses the [two pinned storage agreements](0009-clinical-data.md). The optional AQL adapter reads a local result set. It cannot execute a query, supply credentials or infer identity. All candidate records pass model checks before selection. The unit of selection is one complete Composition. Merging fields from different events could fabricate a reading.
- **Form behaviour** admits typed singleton Boolean and integer expressions on separate flat forms. The implementation compiles the supported FHIRPath grammar and core conditions to typed operations. It rejects cycles and unsupported logic. No AQL or FHIRPath is rewritten into another language.
- **Extraction** requires explicit completion, versioned model identity and known semantics. Native storage replays population and applies edit policy. Observation and definition extraction use their own annotated forms, controls and clinical context. The bridge never tags an unrelated response with another Questionnaire's canonical.
- **Integration** keeps the existing Java core and locked dependencies. Java clients embed the engine. Node.js and .NET clients use a local process boundary. SDK query parsing and HL7 evaluators run independently on controlled examples outside the conversion process.

## Consequences

A renderer outside the bridge must enforce the supplied edit policy. A hash identifies a replay but cannot authenticate an operator, prove that data came from a repository or prevent a caller changing a policy and starting a new run. A production service would require separately trusted configuration and identity, access and consent controls. The FHIR transaction Bundles contain actionable POST entries, so keep them offline. The CLI exposes no remote operation or write path.

The [support matrix](../specifications/support-matrix.md) and [validation results](../research/milestone6-validation.md) set the implementation boundary. General `$populate` and `$extract` endpoints, arbitrary AQL, StructureMap, template extraction and unrestricted expressions remain outside this decision.
