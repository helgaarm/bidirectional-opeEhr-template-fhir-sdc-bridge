# Project status

**Current milestone — 4, expanded model formats.** Ready for technical review in [draft PR #5](https://github.com/helgaarm/bidirectional-opeEhr-template-fhir-sdc-bridge/pull/5), stacked on [Milestone 3 draft PR #4](https://github.com/helgaarm/bidirectional-opeEhr-template-fhir-sdc-bridge/pull/4). Use synthetic definitions only. No merge, release, package publication or clinical approval has occurred.

## Completed work

| Milestone | Delivered |
|---|---|
| 0 | [Research](docs/research/), [architecture proposal](docs/architecture/overview.md), feasibility, mappings and a Node proof of concept with synthetic answers |
| 1 | [Java, TypeScript and .NET comparison](docs/comparison/decision.md), [canonical contracts](docs/specifications/canonical-model-v1.md), Java library, generated types and rule selection |
| 2 | [Web Template 2.3 → R4](docs/tutorials/milestone2-conversion.md), source replay, reports and [independent validation](docs/research/milestone2-validation.md) |
| 3 | [R4 JSON import](docs/mappings/questionnaire-import.md), [existing model review](docs/mappings/archetype-reuse.md), [draft OPT XML v1](docs/mappings/draft-opt.md), [ADL2 entry generation](validation/archetype/) and [three model round trips](docs/research/roundtrip-results.md) |
| 4 | [Definition adapters and CLI](docs/tutorials/milestone4-formats.md), [projection rules](docs/mappings/definition-forms.md), [R4B and R5 conversion](docs/mappings/fhir-versions.md), [SDC release inspection](docs/mappings/sdc-versions.md), [cross-language examples](examples/integration/) and [direct OPT readback](docs/research/milestone4-validation.md) |

## Current scope and clinical findings

- [OPT XML v1](docs/mappings/opt-import.md) keeps object occurrences, attribute existence and collection cardinality separate. The public temperature model has 32 constraint objects. Five contribute to four draft items. Two wrappers and 25 exclusions remain in the clinical graph. The differing template identifiers are recorded.
- [ADL 1.4 and ADL 2.0.6](docs/mappings/adl-import.md) admission covers selected standalone EVALUATION entries. Operational ADL2 text is experimental and limited to a component-free entry. [OET 1.0.1](docs/mappings/oet-import.md) supports unresolved authoring inventory and one explicit dependency binding. No general template compiler exists.
- Draft forms support selected terms, local coded options, English, Bokmål and Nynorsk labels and guarded repetition. A required 2..4 group emits both bounds. An optional 0..2 question preserves its cap in metadata and reports the missing enforcement. Unit-specific constraints remain in the graph. A quantity without explicit units remains visible in the graph and is excluded from the form across readers.
- The [three direct XML readbacks](formats/validation/evidence/readback.json) preserve required and repeat flags and text on 12 aligned questions and groups. All three lose a versioned code, add two groups and change link IDs. One string becomes text. This differs from the earlier Web Template path, which made two answers optional on the same R4 intake.
- Strict mode blocks these clinical projections. Extended output can be partial. Structural coverage counts contributing nodes, never verified clinical mappings. Semantic and behavioural equivalence remain unestablished. The [support matrix](docs/specifications/support-matrix.md) distinguishes each route.

## Test results

Local runs on 2026-12-18 used Java 21, Python 3.12, Node 24, TypeScript 5.9.3 and .NET SDK 10.0.405. The [expanded workflow](.github/workflows/formats.yml) reproduces the model and independent validator checks on GitHub alongside the earlier workflows.

- 1,835 Java core checks passed, including 450 versioned FHIR checks. Five canonical schema tests, two forward and six reverse tests passed. Java, Node and .NET produced matching conversion summaries and digests in all four integration examples.
- Six OPT, ten OET, 14 SDC, five validation-runner and eight projection tests passed. The ADL reader passed 287 checks. Independent Ehrtslib readback matched 40 objects and 35 labels across five inputs, with normalization and operational-text warnings.
- [HL7 Validator 7.0.10](docs/research/milestone4-validation.md) checked 13 projected forms and three readbacks with zero errors, 35 warnings and 20 information messages. [Eight source checks](docs/research/fhir-versions-validation.md) had zero errors, 12 warnings and seven information messages. All 39 controls produced expected results. Missing narratives, unverified language terminology and local codes without system URIs require review.
- The R4B and R5 appointment drafts passed source replay, ITS-XML 1.0.2, XMLBeans and EHRbase SDK projection. The SDK checked root identity and template ID. Full constraint equivalence remains outside that check.

## Decisions, open questions and risks

[ADR 0005](docs/adr/0005-milestone1-java-contract-core.md) selects the Java reference library, [0006](docs/adr/0006-guarded-web-template-r4-projection.md) covers the Web Template projection, [0007](docs/adr/0007-reverse-draft-boundary.md) separates import, reuse and generic draft storage and [0008](docs/adr/0008-expanded-formats.md) keeps source semantics and release guards at the adapter boundary.

The owner has delegated routine revisions to Bjartur within scope. This repository grants no account or thread access. Material decisions on clinical use, security, licensing and architecture remain with the owner. Who may approve a storage role, permissible missingness, time window, units and terminology for a production template remains open. The experimental drafts carry no such authorization.

No full SDC profile validation, expression execution, clinical instance engine, Helsenorge integration, REST service, CDR or web workbench is claimed. Replay cannot authenticate a reviewer. [Security hardening](docs/security/security.md), dependency scanning, a software bill of materials and [redistribution clearance](docs/research/licensing-analysis.md) remain future gates.

## Current tasks and next steps

Review the measured losses and [mapping policy](mappings/openehr/definition-forms.json) before selecting any storage model. Keep the generic drafts and reuse proposals unapproved. The proposed next step is [Milestone 5 DATA-1](docs/architecture/roadmap.md), a versioned item-to-path contract for typed values, repeated groups, absent values and explicitly supplied context. Start only with synthetic data and a pinned model. Milestone 5, merges, publication and releases require owner authorization.
