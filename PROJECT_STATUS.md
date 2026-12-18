# Project status

**Current milestone — 5, synthetic clinical data conversion.** Ready for engineering review on the [Milestone 5 branch](https://github.com/helgaarm/bidirectional-opeEhr-template-fhir-sdc-bridge/tree/milestone-5/clinical-data), based on [Milestone 4 draft PR #5](https://github.com/helgaarm/bidirectional-opeEhr-template-fhir-sdc-bridge/pull/5). No merge, publication, release, clinical approval or patient submission has occurred.

## Completed work

| Milestone | Delivered |
|---|---|
| 0 | [Research](docs/research/), [architecture proposal](docs/architecture/overview.md), feasibility, mappings and a Node proof of concept |
| 1 | [Java, TypeScript and .NET comparison](docs/comparison/decision.md), [canonical contracts](docs/specifications/canonical-model-v1.md), Java library, generated types and rule selection |
| 2 | [Web Template 2.3 → R4](docs/tutorials/milestone2-conversion.md), source replay, reports and [independent validation](docs/research/milestone2-validation.md) |
| 3 | [R4 JSON import](docs/mappings/questionnaire-import.md), [model reuse review](docs/mappings/archetype-reuse.md), [draft OPT XML v1](docs/mappings/draft-opt.md), [ADL2 entry generation](validation/archetype/) and [three model round trips](docs/research/roundtrip-results.md) |
| 4 | [Definition adapters and CLI](docs/tutorials/milestone4-formats.md), [R4B and R5 conversion](docs/mappings/fhir-versions.md), [SDC inspection](docs/mappings/sdc-versions.md) and [measured losses on OPT readback](docs/research/milestone4-validation.md) |
| 5 | [Local data conversion](docs/tutorials/milestone5-data.md), [versioned mappings and losses](docs/mappings/clinical-data.md), [Java, Node.js and .NET clients](examples/data-clients/) and [independent checks](docs/research/milestone5-validation.md) |

## Test results

Local checks on 2026-12-18 used Java 21, Python 3.12, Node 24 and .NET SDK 10.0.405. The [instance workflow](.github/workflows/instances.yml) and [canonical workflow](.github/workflows/canonical.yml) reproduce the tests.

- All 3,059 Java checks passed. Three clients agreed on 12 successful runs and rejected 15 invalid calls without echoing their contents.
- [Fourteen round trips](validation/instances/roundtrip.json) matched the expected structure, repeated groups, typed values and decimal scale. Six XML returns matched the original bytes. The tests supply the same explicit context and mapping on both legs.
- [HL7 Validator 7.0.10](docs/research/instance-fhir-validation.md) checked two R4 forms and six responses with zero errors and 16 warnings about narratives and offline terminology. Seven negative controls failed as expected. A bare canonical and the wrong height unit passed the validator and failed the mapping checks.
- [EHRbase SDK 2.37.0 and Archie 3.13.0](docs/research/instance-openehr-validation.md) found zero RM or Web Template violations for both original Compositions. Additional checks caught eight altered records the SDK accepted. Both XML pairs passed schema and reader checks. All 27 Composition XML and 25 FLAT refusal controls passed.

## Decisions, risks and open questions

[ADR 0005](docs/adr/0005-milestone1-java-contract-core.md) selects the Java library. [0006](docs/adr/0006-guarded-web-template-r4-projection.md), [0007](docs/adr/0007-reverse-draft-boundary.md) and [0008](docs/adr/0008-expanded-formats.md) cover model projection, reverse drafts and release-specific readers. [0009](docs/adr/0009-clinical-data.md) separates the ordered instance tree from definitions and binds conversion to a validated context.

The [two examples](examples/data/) store synthetic form answers in one draft EVALUATION. They make no claim of clinical or behavioural equivalence. Earlier model round trips lose terminology and alter structure. The instance agreements pin exact original forms and templates. They cannot infer an observation time, clinical role or EHR identity. The external context remains essential. Clinical adoption needs accountable decisions on entry roles, identity, permissible omissions, units, timing and provenance.

The [support matrix](docs/specifications/support-matrix.md) excludes arbitrary templates, multiple clinical entries or events, STRUCTURED, CDR exchange, full SDC execution, Helsenorge integration, REST and the web workbench. [Security hardening](docs/security/security.md), dependency scanning, a software bill of materials and [redistribution clearance](docs/research/licensing-analysis.md) remain future gates.

## Current tasks and next steps

Review the [medicines](examples/data/medicines/review.md) and [measurements](examples/data/measurements/review.md) traces and validator counterexamples. The owner delegates routine revisions to Bjartur. This repository grants no account or task access. Material clinical, security, licensing and architecture decisions remain with the owner.

[Milestone 6](docs/architecture/roadmap.md) would start with synthetic prepopulation, explicit source provenance, staleness and conflict policies. It awaits authorization. Keep data access and credentials outside the converter. Merges, releases and package publication require explicit approval.
