# Architecture proposal — Milestone 0

This Milestone 0 proposal describes the long-term target. See [current status](../../PROJECT_STATUS.md), [forward projection](../adr/0006-guarded-web-template-r4-projection.md), [reverse architecture](../adr/0007-reverse-draft-boundary.md), [versioned readers](../adr/0008-expanded-formats.md), [clinical instance conversion](../adr/0009-clinical-data.md), [local SDC workflows](../adr/0010-sdc-runtime.md), [semantic review](../adr/0011-semantic-review.md), [the loopback workbench](../adr/0012-local-workbench.md) and [the optional Helsenorge profile](../adr/0013-helsenorge-review.md) for the experimental implementation through Milestone 9.

The [Milestone 11 authoring layer](../adr/0018-independent-authoring.md) accepts independently authored clinical definitions, an optional view and explicit bindings. The [implementation guide](../specifications/authoring-model.md) distinguishes this entry point from existing source adapters and lists the paired projection limits.

The [integrated workbench mapping flow](../tutorials/workbench-mapping.md) extends the same workbench and Java core. [ADR 0035](../adr/0035-integrated-workbench-mapping.md) keeps one Workspace across model selection, Mapping, Semantic review, preview, trial conversion and export. Directional route registration references the existing model and rule contracts. Plans and actual-target return tests reuse the two admitted synthetic data agreements; grouped batches keep explicit event scope and atomic output verification. Unsupported converters remain blocked. Schemas, generated types and checks belong to the existing project pipeline. See the [specification](../specifications/workbench-mapping.md) and WBMAP-1 through WBMAP-4 in the [roadmap](roadmap.md).

[Scoped clinical definitions](../adr/0019-scoped-clinical-model.md) add a second, target-independent validation path. The [0.3.0 checker](../specifications/clinical-model.md) follows explicit clinical parent occurrences and event scopes. The 0.2.0 draft adapters refuse these contracts.

[ADR 0020](../adr/0020-scoped-mappings.md) adds opt-in [bidirectional review](../mappings/scoped-review.md). Native readers consume a draft independently. A pinned manifest supplies the extra clinical declarations. Transfers traverse the validated 0.3.0 definition and re-read the output before returning it. [Independent validation](../research/scoped-validation.md) runs outside the conversion engine.

[ADR 0021](../adr/0021-explicit-absence.md) adds an opt-in [explicit absence mapping](../mappings/explicit-absence.md) for one optional details collection and a Boolean child. Technical alternatives carry absence decisions inside each repeat. A separate occurrence context retains identity, time and provenance. Native data and both kinds of evidence must agree before either direction returns a result.

[ADR 0022](../adr/0022-family-history-composition.md) extends review to [complete historical evaluations](../mappings/family-composition.md) in a synthetic COMPOSITION. The execution adapter checks the supplied header against the neutral model, sample and owning subject. Independent SDK, direct OPT and linked response checks stay outside the conversion library.

[ADR 0023](../adr/0023-family-validation-diagnostics.md) adds an opt-in response summary after clinical sample validation. The reverse path compares a fresh summary with the incoming text. Terminology fragments and the SDK exception probe stay in the [offline validation harness](../research/validation-diagnostics.md).

[ADR 0024](../adr/0024-independent-family-review.md) checks the same native bytes with different subject and event assignments. A separate R4 adapter offers one draft narrative on a copy. Independent checks compare both versions through the neutral model and verify visible paragraphs in a browser.

[ADR 0025](../adr/0025-sdc-publication-evidence.md) separates publication metadata from the neutral clinical model. The independent item check creates no publication identity. A [read-only review](../mappings/sdc-publication.md) checks two regular SDC profile requirements on the original or a separately pinned revision. Publication still requires independent evidence.

[ADR 0026](../adr/0026-family-interview.md) adds a synthetic interview around the existing neutral model. A reader cannot infer the exclusive alternatives from repeated native Boolean items alone. The [editor](../mappings/family-interview.md) preserves the submitted order and verifies the returned evidence before enabling download.

```mermaid
flowchart LR
  Editor[Exclusive choices] -->|Closed request| Review[Family interview]
  CLI[Local CLI] -->|Same request| Review
  Pins[Fixed model and execution header] --> Review
  Review --> Pair[ClinicalModel and ClinicalSample 0.3.0]
  Pair <--> R4[Questionnaire and in-progress response]
  Pair <--> RM[OPT and full COMPOSITION]
  R4 --> Check{Both transfers reproduce evidence?}
  RM --> Check
  Check -->|Yes| ReviewFile[Local review bundle]
  Check -->|No| Stop[Refuse without data]
  ReviewFile --> Compare[Independent expectations and validators]
  Upload[Imported marked Questionnaire] --> Inspect[Inspection only]
```

The [import review procedure](../specifications/import-migration-review.md) separates 0.1.0 reader evidence, independently reviewed 0.3.0 declarations and future migration decisions.

## Design boundary

openEHR clinical storage models and FHIR Questionnaire form definitions are not equivalent. A Questionnaire often lacks event semantics, clinical entry classification, subject relationships, protocol, state and contextual requirements needed by an openEHR template. An openEHR template often lacks intentional screen navigation and interaction design. Conversion must expose these gaps rather than infer meaning from labels.

Use separate, linked intermediate models: a clinical constraint graph (CCG), a form and behaviour model (FBM), and a versioned binding manifest. A clinical data instance model refers to the same bindings but has a separate validation lifecycle. A single generic tree would blur clinical semantics, form ordering and answer-instance repetition.

The deterministic engine reads explicit mappings and immutable version locks. External terminology, model discovery and AI are optional services. Approved suggestions enter the ordinary mapping registry; suggestions never bypass validation or approval. An importer may preserve unknown constructs, but a target cannot be called semantically equivalent unless those constructs are represented and validated in the target's execution environment.

## System context

```mermaid
flowchart LR
  Modeler[Clinical modeller] --> Workbench[Bridge workbench]
  Developer[Integrating system] --> API[Bridge API or library]
  Workbench --> Core[Deterministic bridge]
  API --> Core
  Repo[Approved model and mapping repositories] --> Core
  Terminology[Configured terminology service] --> Core
  Core --> Validators[Independent validators]
  Core --> Artifacts[Models, data, manifests and reports]
  CDR[openEHR CDR] <--> Adapter[Authenticated data adapter]
  FHIR[FHIR endpoint] <--> Adapter
  Adapter <--> Core
```

## Logical architecture

```mermaid
flowchart TB
  In[Versioned source artefact] --> Detect[Detect, bound and validate]
  Detect --> Import[Format-specific import adapter]
  Import --> CCG[Clinical constraint graph]
  Import --> FBM[Form and behaviour model]
  Import --> Bind[Binding and preservation manifest]
  CCG <--> Bind
  FBM <--> Bind
  CCG --> Transform[Structural and semantic mapping]
  FBM --> Transform
  Bind --> Transform
  Registry[Approved mapping registry] --> Transform
  Transform --> Export[Version-specific export adapter]
  Export --> Validate[Target validators]
  Validate --> Result[Artefacts plus loss and validation reports]
```

## Component architecture

```mermaid
flowchart LR
  Interfaces[CLI / API / Web] --> Orchestrator[Conversion orchestration]
  Orchestrator --> Imports[openEHR and FHIR importers]
  Imports --> IR[Linked intermediate models]
  Orchestrator --> Mapping[Semantic mapping engine]
  Mapping --> Registry[Versioned mapping repository]
  Mapping --> Discovery[Archetype discovery service]
  Mapping --> Terminology[Terminology service]
  Mapping --> Profiles[Profile management]
  Mapping --> Structural[Structural transformation]
  Mapping --> Expressions[Typed expression transformation]
  IR --> Mapping
  Mapping --> Exports[openEHR and FHIR exporters]
  Orchestrator --> Data[Clinical data conversion engine]
  Data --> Registry
  Orchestrator --> Validation[Validation engine]
  Orchestrator --> Comparison[Round-trip comparison engine]
  Orchestrator --> Loss[Information-loss reporting engine]
  Suggestions[Optional AI suggestions] --> Review[Human approval]
  Review --> Registry
```

These are logical responsibilities, not a demand for twenty deployed microservices. Begin with an embeddable modular library and CLI; introduce worker isolation where independent validators or parsers justify it. Do not create empty packages for future responsibilities.

## Deployment proposal

```mermaid
flowchart TB
  Browser[Local React / TypeScript workbench] --> API[Local API host]
  CLI[CLI] --> Library[Embedded deterministic library]
  API --> Library
  Library --> Worker[Bounded parser and validation worker]
  Library --> Files[Read-only locked profiles and mappings]
  Worker --> Validator[Java FHIR / openEHR validators]
  API --> Reports[Explicit user-requested export]
  Library -. explicit allowlist .-> External[Terminology or clinical data adapter]
```

No persistent clinical data store by default. Separate model acquisition from offline conversion. A future production deployment must define identity, tenancy, audit retention, secrets and network policies; none is established by the PoC.

## Import and export flows

```mermaid
flowchart LR
  ADL[ADL / OPT / OET adapters] --> Clinical[Clinical graph]
  WT[Web Template adapter] --> Clinical
  Q[Questionnaire adapter] --> Form[Form model]
  Clinical <--> Bindings[Mapping manifest]
  Form <--> Bindings
  Clinical --> OE[openEHR exporter]
  Form --> FQ[FHIR Questionnaire exporter]
  Bindings --> Loss[Per-construct loss accounting]
  OE --> Loss
  FQ --> Loss
```

## Model conversion sequence

```mermaid
sequenceDiagram
  actor User
  participant Bridge
  participant Adapter
  participant Registry
  participant Validator
  User->>Bridge: Source, versions, mode and profile lock
  Bridge->>Adapter: Detect and validate source
  Adapter-->>Bridge: Linked IR and unsupported constructs
  Bridge->>Registry: Resolve approved versioned rules
  Registry-->>Bridge: Rules or conflict / missing mapping
  Bridge->>Bridge: Check preconditions, transform, account for losses
  alt Blocking construct or unresolved clinical decision
    Bridge-->>User: Failed report, no successful target
  else Permitted transformation
    Bridge->>Adapter: Export target
    Bridge->>Validator: Independently validate target
    Validator-->>Bridge: Result with tool and package versions
    Bridge-->>User: Artefacts, manifest and qualified report
  end
```

## Clinical data conversion sequence

```mermaid
sequenceDiagram
  participant Client
  participant Engine
  participant Context
  participant Validator
  Client->>Engine: Response / Composition + model and mapping lock
  Engine->>Validator: Source structure and model conformance
  Engine->>Context: Validate supplied subject, timing and composition context
  Context-->>Engine: Valid context or missing requirements
  Engine->>Engine: Resolve repeated instances and typed values
  Engine->>Engine: Apply approved paths and terminology rules
  Engine->>Validator: Target RM / OPT or FHIR profile validation
  Validator-->>Engine: Findings
  Engine-->>Client: Target only if valid, plus provenance and report
```

Mapping an individual quantity is not equivalent to creating a Composition. CDR persistence belongs to a separately authorized adapter. Preserve missing vs null vs absent vs openEHR null flavour; never use a default timestamp, composer or subject to disguise missing context.

## Mapping lifecycle

```mermaid
stateDiagram-v2
  [*] --> Draft
  Draft --> Proposed: Evidence and tests
  Proposed --> Reviewed: Clinical and technical review
  Reviewed --> Approved: Named accountable approval
  Proposed --> Rejected
  Reviewed --> Draft: Required changes
  Approved --> Released: Immutable version and dependencies
  Released --> Deprecated: Replacement or withdrawn evidence
  Released --> Draft: New version only
```

Conflicting active rules are errors unless a profile explicitly selects a rule/version and the override is recorded. Rule priority must not silently choose a clinical interpretation.

## Validation flow

```mermaid
flowchart LR
  Bytes[Bounded bytes] --> Syntax[Syntax and format version]
  Syntax --> Source[Source standard and profile]
  Source --> IR[IR invariants]
  IR --> Preconditions[Mapping preconditions and approvals]
  Preconditions --> Target[Target schema and standard invariants]
  Target --> Model[Template / QuestionnaireResponse constraints]
  Model --> Clinical[Clinical review when required]
  Clinical --> Report[Evidence-bearing validation report]
```

A JSON Schema pass is necessary where applicable but cannot prove clinical correctness, all FHIR invariants, terminology resolution or SDC behaviour. Validator unavailability produces `not-run` or `blocked`, never `passed`.

## Round-trip comparison

```mermaid
flowchart TB
  A[Source A] --> B[Convert to B]
  B --> A2[Independently convert to A prime]
  A --> Compare[Compare canonical meanings and observable behaviours]
  A2 --> Compare
  Compare --> Diff[Typed differences by equivalence dimension]
  SourceBlob[Preserved source] --> Rebuild[Reconstruction test only]
  Rebuild --> Bytes[Separate byte / source reconstruction result]
```

Compare clinical structure, identifiers, types, occurrence and cardinality, concepts, units, terminology versions, defaults, expressions, ordering, values, provenance and temporal precision independently. A dimension may be `equivalent`, `different`, `not-assessed` or `not-applicable`. Equivalence requires an explicit tested definition; lack of a difference detector is not proof.

## Optional AI workflow

```mermaid
flowchart LR
  Model[De-identified model metadata] --> Policy[Opt-in and data policy]
  Policy --> AI[Optional model provider]
  AI --> Proposal[Evidence, candidates, uncertainty and rationale]
  Proposal --> Tests[Deterministic checks]
  Tests --> Review[Accountable clinical review]
  Review --> Registry[Approved immutable mapping]
  Registry --> Core[AI-independent conversion]
```

Retrieved documents and model descriptions are untrusted content. They cannot modify system policy, execute commands, approve a mapping or authorize data disclosure.
