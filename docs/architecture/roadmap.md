# Prioritized backlog and milestone gates

The [Milestone 11 review](../research/milestone11-review.md) records the engineering outcomes for IR-4 through IR-7, including retained refusals and open external decisions. See [current status](../../PROJECT_STATUS.md) and [verified limits](../specifications/support-matrix.md). The [optional Helsenorge profile](../tutorials/milestone9-helsenorge.md) covers local synthetic review. Production NHN contracts, terminology rights, bilingual review and authorized testing remain open. A release or live integration requires separate approval.

| Priority / ID | Milestone | Deliverable and acceptance criteria | Dependencies |
|---|---|---|---|
| P0 DISC-1 | 0 | Review source evidence, licences, standards dates and unverified claims; independent review of feasibility | Research documents |
| P0 DISC-2 | 0 | Agree initial formats and version locks, actual clinical scope and validator strategy; approve proposed ADRs | DISC-1 |
| P0 DISC-3 | 0 | Resolve reuse strategy for existing converters and openEHR/FHIR joint work before implementing overlapping production code | Prior-art review |
| P0 TECH-1 | 1, before IR contracts | Compare SDK-managed JVM stack, .NET alternatives and Ehrtslib TypeScript on the same model/constraint fixtures; verify licence, dependency resolution, parser errors and independent validation; record pass/fail per format | Owner approval of spike |
| P0 IR-1 | 1 | Typed clinical graph + form model + binding manifest JSON Schemas; equivalent Java/TypeScript/.NET types; representative positive and invalid instances | Architecture approval; TECH-1 |
| P0 IR-2 | 1 | Registry rule schema, deterministic selection/conflict detection, immutable versions and approval record; no ambiguous default rule | IR-1 |
| P0 IR-3 | 1 | Typed diagnostics/loss taxonomy, source coverage ledger, structural and semantic coverage separately; strict rejects unhandled mandatory semantics | IR-1 |
| P0 FW-1 | 2 | One pinned Web Template variant importer; distinguish metadata, constraints and clinical semantics; boundary and adversarial tests | IR-1/2/3 |
| P0 FW-2 | 2 | R4 Questionnaire exporter with deterministic linkIds and formally defined extensions or manifest; official validator plus model-derived constraint tests | FW-1 |
| P0 FW-3 | 2 | CLI inspect/validate/convert with safe local IO, limits, reproducible artefacts and complete reports | FW-2 |
| P0 REV-1 | 3 | Import independently authored R4 Questionnaire; unresolved clinical semantics remain unresolved; no label-derived clinical archetypes | FW-2 |
| P0 REV-2 | 3 | Check reuse against supplied models, require reviewed mappings, evaluate generic answer storage, generate draft templates and entries and check them independently. Actual adoption requires clinical approval. | REV-1, TECH-1 and clinical review |
| P0 REV-3 | 3 | Semantic comparison independent of preserved source, presentation and behaviour comparisons separately; adversarial same-label cases | REV-2 |
| P1 FORMAT-1 | 4 | Typed OPT XML v1 import, independent XSD checks and direct XML readback. Output remains the scoped generic draft. | REV-3 |
| P1 FORMAT-2 | 4 | Standalone ADL, one OET binding, diagnostic OPT2 text, explicit FHIR releases, static R4 SDC checks, translated labels and reported constraint losses. Revisit general compilation when component resolution is validated. | FORMAT-1 |
| P0 DATA-1 | 5 | [Two versioned item-to-path mappings](../mappings/clinical-data.md), ordered repeats, typed values, missing optional items and explicit rejection of nulls | IR-2, FW-2 |
| P0 DATA-2 | 5 | [Composition ↔ QuestionnaireResponse](../tutorials/milestone5-data.md) with explicit context, [independent model checks and counterexamples](../research/milestone5-validation.md) | DATA-1, supported OPT |
| P1 DATA-3 | 5 | Canonical JSON and guarded XML for both standards, restricted FLAT and [round trips](../../validation/instances/roundtrip.json). STRUCTURED and retrieval remain separate work. | DATA-2 |
| P1 SDC-1 | 6 | [Population policy](../mappings/sdc-population.md), edit checks, stale and conflicting records, [offline AQL capture](../mappings/sdc-aql.md) and explicit contexts | DATA-2 |
| P1 SDC-2 | 6 | Native openEHR submission, [SDC 3 and 4 Observations](../mappings/sdc-observations.md), [SDC 4 MedicationStatement and unconfirmed Condition](../mappings/sdc-statements.md), provenance and checks | DATA-2 |
| P1 SDC-3 | 6 | [Typed expression subset](../mappings/sdc-expressions.md), scoped bindings, session tests and [independent behavioural probes](../research/sdc-fhirpath-validation.md). Unsupported expressions stop the step. | FW-2 |
| P1 SEM-1 | 7 | [Supplied WT discovery and terminology evidence](../mappings/semantic-review.md), unresolved and ambiguous alternatives, explicit decisions and replayable engineering rules | Existing reuse planner and synthetic assertions |
| P2 SEM-2 | 7 | [Optional local ranking](../mappings/semantic-advice.md), minimized features, injection controls and [provider-independent replay](../research/milestone7-validation.md) | SEM-1 |
| P1 WEB-1 | 8 | [Local host](../../web/server/README.md), [model and identifier inspection](../tutorials/milestone8-workbench.md), [semantic review](../mappings/workbench-review.md), reports and exact downloads | M2–M7 contracts |
| P1 WEB-2 | 8 | [Bounded renderer](../mappings/workbench-renderer.md), [fresh return comparison](../mappings/workbench-comparison.md) and [browser and independent checks](../research/milestone8-validation.md) | SDC-1/2/3 |
| P1 HN-1 | 9 | [Isolated policy and package locks](../research/helsenorge-packages.md), [Norwegian evidence](../research/norwegian-modelling.md) and [translation checks](../mappings/helsenorge.md) | Generic R4 projection, form identities and source evidence |
| P1 HN-2 | 9 | [Bokmål, Nynorsk and English demo](../mappings/helsenorge-panel.md), versioned response checks, Task inspection, [authoring comparisons](../mappings/helsenorge-authoring.md) and [independent tests](../research/milestone9-validation.md) | HN-1, WEB-1/2 |
| P0 HN-GATE | Before any NHN delivery | Confirm accepted profiles, reconcile defects, check actual filler, access, transport, clinical wording and terminology rights. No delivery approved. | Owner and NHN |
| P0 PROD-1 | 10 | [Security](../security/engineering-assessment.md), [performance](../research/performance-assessment.md), [inventory](../security/dependency-assessment.md), [advisories](../security/advisory-scan.md) and local rebuilds measured. Remediation and independent review pending. | Supported feature matrix |
| P0 PROD-2 | 10 | [Synthetic Docker prefill](../tutorials/runtime-assessment.md) uses SQLite, EHRbase SDK, HL7 and preview checks. [Clinical review packet](../clinical/review.md) prepared. Live CDR testing and qualified review pending. | DATA/SDC/WEB |
| P0 PROD-3 | 10 | [Operational guide](../tutorials/operations.md) and [scoped assessment](../research/milestone10-readiness.md) available. Deployment and release blocked. | PROD-1/2 and owner approval |
| P0 IR-4 | 11 | [Neutral authoring](../specifications/authoring-model.md) with explicit role, timing, units, constraints, separate view and typed condition, additive language contracts and independent editing | IR-1 |
| P0 IR-5 | 11 | [Generate and re-read both review drafts](../research/authoring-validation.md). Confirm target identity, report every scoped loss and withhold unsafe pairs. | IR-4 |
| P0 IR-6 | 11 | [Check scoped clinical definitions and samples](../specifications/clinical-model.md) with explicit absence, time, per-unit bounds and finite counts. [Three synthetic controls](../../validation/authoring/constraints.json) remain blocked by the original paired writers. | IR-5 |
| P0 IR-6a | 11 | [Review bidirectional 0.3.0 mappings](../mappings/scoped-review.md) through independently supplied declarations. [Reproduce eight drafts](../research/scoped-validation.md), both independent transfers and refusal of absent relative details. | IR-6 |
| P0 IR-6b | 11 | [Map an optional collection and Boolean child](../mappings/explicit-absence.md). [Reproduce the two family-history transfers](../research/absence-validation.md), explicit reason and collection markers, unchanged false values and original refusals. | IR-6a |
| P0 IR-6c | 11 | [Transfer the full family-history COMPOSITION](../mappings/family-composition.md) and [validate the record and repeat limit](../research/composition-validation.md) against the OPT and linked response. | IR-6b |
| P0 IR-6d | 11 | [Reproduce the SDK exception and FHIR warnings](../research/validation-diagnostics.md). Check the optional English narrative against the neutral sample in both directions, including a clinically misleading summary. | IR-6c |
| P0 IR-6e | 11 | [Review family identity, absence alternatives and visible prose](../research/independent-family-review.md). Test an R4 narrative copy with two outstanding SDC requirements. | IR-6d |
| P0 IR-6f | 11 | [Isolate two SDC 4.0.0 errors](../mappings/sdc-publication.md) and verify a supplied revision without changing identity or version. Both publisher declarations remain outstanding for the activity draft. | IR-6e |
| P0 IR-6g | 11 | [Render exclusive family choices](../mappings/family-interview.md) and assess [independent records](../research/independent-records.md) and [repeated details and precision](../research/repeated-details.md). Engineering checks cover synthetic use. Clinical sign-off remains external. | IR-6f |
| P1 IR-7 | 11 | [Define a reviewed migration procedure](../specifications/import-migration-review.md) from 0.1.0 evidence. Compare revision-specific references, constraints, behaviour and losses on international formats, synthetic Norwegian revisions and redacted national receipts. No automatic migration. | IR-6 |

Priority is relative within a milestone; it does not authorize skipping prerequisites or implementing future milestones now.

## Planned integrated workbench mapping

The [internal project specification](../specifications/workbench-mapping.md) and [proposed ADR 0035](../adr/0035-integrated-workbench-mapping.md) define the next workbench capability within Bridge. All items below are planned, not completed. They extend the existing workspace, library and delivery pipeline. Registering a model relationship does not claim an available execution adapter.

| ID | Planned deliverable | Dependencies and acceptance |
|---|---|---|
| WBMAP-1 | Extend the existing Workspace and views with versioned model selection, routes, direction registration and mapping package import/export. | WEB-1/2, SEM-1 and IR-1/2. Preserve one session across Mapping and Semantic review; resume drafts without saving answers. Specification A01–A07, A11–A12, A15–A16 and A21–A23. |
| WBMAP-2 | Add closed plan/run operations to the current Java worker and adapters for the admitted synthetic instance agreements. | WBMAP-1 and DATA-1/2. Enforce directions in the core, explicit context, exact exports and separate instance round-trip evidence. A02, A09–A10, A13–A18 and A20. |
| WBMAP-3 | Integrate unknown-model inspection and supported Questionnaire generation into the same model-selection flow. | WBMAP-1/2, existing format and scoped-model readers. Preserve declarations, target identity and explicit refusal of unsupported input. A05–A06, A19 and the four-case workflow. |
| WBMAP-4 | Add explicit split/merge/N:M execution policies and the versioned multiple-target export contract. | WBMAP-2/3 and separately implemented, tested adapters. Preserve person/event scope, reject ambiguous joins and conflicting writers, and verify every output before export. A07–A10, A13–A14 and A24. |

Every item must satisfy A25: schemas, generated Java/TypeScript/.NET contracts, Java validation, worker/browser tests and the existing workbench CI pipeline evolve together. Keep PROJECT_STATUS and the support matrix aligned with actual delivered evidence rather than these planned capabilities.

## Test expansion plan

| Layer | Required evidence before claiming completion |
|---|---|
| Mapping | Positive and negative/boundary fixtures for every supported rule; terminology/version mismatches and constraint failures |
| Structural | Unit, contract, golden/regression, schema and property tests for identifiers, hierarchy, occurrences and deterministic output |
| Semantic | Clinically reviewed expected interpretations; same-label/different-concept adversaries; explicit unknown results |
| Behaviour | Expression truth tables, missing/repeated values, temporal precision, enablement and calculation dependency tests |
| Data | Both round-trip directions; multiple events/entries, repeated groups/answers, units/nulls, context and provenance |
| Security | Fuzz malformed inputs, excessive depth/size, XML entities, malicious URLs/expressions, prompt injection in optional AI |
| Runtime | Independent FHIR/openEHR validators with pinned versions; CDR integration and synthetic retrieval/prepopulation |
| UI | Browser end-to-end accessibility, upload/export, mapping approval, unsupported-feature disclosure and limits |
| Operations | Performance budgets, cancellation, reproducible builds, SBOM/licence/vulnerability scans and offline validation |

Clinical fixture roadmap: blood pressure, temperature, height/weight/BMI, medication, allergies, symptoms, family/medical history, pregnancy/maternity, repeating observations, multilingual forms, terminology bindings, nested groups, conditional/calculated/populated/extracted values and malformed/unsupported artefacts. Only fixtures actually present in the repository count as implemented coverage.
