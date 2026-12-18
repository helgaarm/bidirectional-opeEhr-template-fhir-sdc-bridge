# Project status

**Current milestone — 7, semantic mapping.** Ready for engineering review on the [Milestone 7 branch](https://github.com/helgaarm/bidirectional-opeEhr-template-fhir-sdc-bridge/tree/milestone-7/semantic-mapping), based on [Milestone 6 draft PR #7](https://github.com/helgaarm/bidirectional-opeEhr-template-fhir-sdc-bridge/pull/7). No merge, publication, release, clinical approval or patient submission has occurred.

## Completed work

| Milestone | Delivered |
|---|---|
| 0 | [Research](docs/research/), [architecture proposal](docs/architecture/overview.md), feasibility, mappings and a Node proof of concept |
| 1 | [Java, TypeScript and .NET comparison](docs/comparison/decision.md), [canonical contracts](docs/specifications/canonical-model-v1.md), Java library, generated types and rule selection |
| 2 | [Web Template 2.3 → R4](docs/tutorials/milestone2-conversion.md), source replay, reports and [independent validation](docs/research/milestone2-validation.md) |
| 3 | [R4 JSON import](docs/mappings/questionnaire-import.md), [model reuse review](docs/mappings/archetype-reuse.md), [draft OPT XML v1](docs/mappings/draft-opt.md), [ADL2 entry generation](validation/archetype/) and [three model round trips](docs/research/roundtrip-results.md) |
| 4 | [Definition adapters and CLI](docs/tutorials/milestone4-formats.md), [R4B and R5 conversion](docs/mappings/fhir-versions.md), [SDC inspection](docs/mappings/sdc-versions.md) and [measured losses on OPT readback](docs/research/milestone4-validation.md) |
| 5 | [Local data conversion](docs/tutorials/milestone5-data.md), [versioned mappings and losses](docs/mappings/clinical-data.md), [Java, Node.js and .NET clients](examples/data-clients/) and [independent checks](docs/research/milestone5-validation.md) |
| 6 | [SDC walkthrough](docs/tutorials/milestone6-sdc.md), [population policy](docs/mappings/sdc-population.md), [AQL capture](docs/mappings/sdc-aql.md), [typed expressions](docs/mappings/sdc-expressions.md), [Observations](docs/mappings/sdc-observations.md), [MedicationStatement and Condition](docs/mappings/sdc-statements.md), [three clients](examples/sdc-clients/) and [validation evidence](docs/research/milestone6-validation.md) |
| 7 | [Semantic walkthrough](docs/tutorials/milestone7-semantic.md), [local archetype search](docs/mappings/semantic-index.md), [directional terminology](docs/mappings/semantic-terminology.md), [review and rule export](docs/mappings/semantic-review.md), [optional local suggestions](docs/mappings/semantic-advice.md), [three clients](examples/semantic-clients/) and [test evidence](docs/research/milestone7-validation.md) |

## Test results

On 2026-12-18 all 5,095 Java checks passed, including 357 new checks. Seven [schema and CLI tests](validation/semantic/test_workflow.py), one [public template check](validation/semantic/test_temperature.py) and the three client examples passed. HL7 Validator 7.0.10 reported zero errors and nine warnings across four synthetic resources. Three malformed examples produced their expected errors. Two additional ConceptMaps passed HL7 checks but the bridge withheld proposals because of relationship or version differences.

The [history example](examples/semantic/history/review.md) has two identical labels and shapes with distinct meanings. Only the matching code yielded a proposal. A synthetic engineering review of equipment produced [two replayable references](mappings/openehr/semantic-equipment-test.json). No clinical approval was issued.

### Milestone 6 baseline

Local checks on 2026-12-18 used Java 21, Python 3.12, Node 24 and .NET SDK 10.0.405. The [instance](.github/workflows/instances.yml), [canonical](.github/workflows/canonical.yml) and [format](.github/workflows/formats.yml) workflows exercise the new routes.

- All 4,738 Java checks passed, including 1,679 new checks. Eleven local SDC requests matched expected outputs. The three clients agreed on nine successful SDC calls and six redacted refusals.
- [Independent FHIRPath results](docs/research/sdc-fhirpath-validation.md) reproduced 42 checks. EHRbase SDK 2.37.0 parsed the fixed AQL query. Its parser also accepted an unsafe widening that the bridge refuses.
- [HL7 R4 runtime results](docs/research/sdc-runtime-fhir-validation.md) showed zero errors, 68 warnings and 33 information messages in 29 fixture checks. All 18 malformed controls produced the expected errors. The two native submissions matched the independently checked M5 Compositions.

### Milestone 5 baseline
- [Fourteen round trips](validation/instances/roundtrip.json) matched the expected structure, repeated groups, typed values and decimal scale. Six XML returns matched the original bytes. The tests supply the same explicit context and mapping on both legs.
- [HL7 Validator 7.0.10](docs/research/instance-fhir-validation.md) checked two R4 forms and six responses with zero errors and 16 warnings about narratives and offline terminology. Seven negative controls failed as expected. A bare canonical and the wrong height unit passed the validator and failed the mapping checks.
- [EHRbase SDK 2.37.0 and Archie 3.13.0](docs/research/instance-openehr-validation.md) found zero RM or Web Template violations for both original Compositions. Additional checks caught eight altered records the SDK accepted. Both XML pairs passed schema and reader checks. All 27 Composition XML and 25 FLAT refusal controls passed.

## Decisions, risks and open questions

[ADR 0011](docs/adr/0011-semantic-review.md) keeps optional ranking separate from evidence and governance. Discovery uses supplied Web Templates and asserted catalogue bindings. No CKM search, terminology server, actual AI model or reviewer authentication is configured. Production adoption needs trusted model sources, licensing, reviewer identity, revocation and clinical governance. Identical codes can still describe different contexts.

[ADR 0005](docs/adr/0005-milestone1-java-contract-core.md) selects the Java library. [0006](docs/adr/0006-guarded-web-template-r4-projection.md), [0007](docs/adr/0007-reverse-draft-boundary.md) and [0008](docs/adr/0008-expanded-formats.md) cover model projection, reverse drafts and release-specific readers. [0009](docs/adr/0009-clinical-data.md) separates the ordered instance tree from definitions and binds conversion to a validated context. [0010](docs/adr/0010-sdc-runtime.md) keeps population, form behaviour, FHIR extraction and native openEHR submission separate.

The [two storage examples](examples/data/) store synthetic form answers in one draft EVALUATION. They make no claim of clinical or behavioural equivalence. Earlier model round trips lose terminology and alter structure. The instance agreements pin exact original forms and templates. They cannot infer an observation time, clinical role or EHR identity. The external context remains essential. Clinical adoption needs accountable decisions on entry roles, identity, permissible omissions, units, timing and provenance.

[SDC examples](examples/sdc/) use explicit context and test policies. They cover no authenticated data retrieval, general SDC operations or production semantics. Condition coding versions differ from the validator's terminology defaults. Synthetic observation codes and unresolved references need review. Keep all transaction previews offline. No label grants permission to create a clinical resource.

The [support matrix](docs/specifications/support-matrix.md) excludes arbitrary templates, multiple clinical entries or events, STRUCTURED, CDR exchange, full SDC execution, Helsenorge integration, REST and the web workbench. [Security hardening](docs/security/security.md), dependency scanning, a software bill of materials and [redistribution clearance](docs/research/licensing-analysis.md) remain future gates.

## Current tasks and next steps

Review [candidate evidence](examples/semantic/review.md), competing template choices, the [approval boundary](docs/mappings/semantic-review.md) and [validator warnings](docs/research/semantic-fhir-validation.md). Bjartur coordinates routine revisions. This repository grants no account or task access. Material clinical, security, licensing and architecture decisions remain with the owner.

[Milestone 8](docs/architecture/roadmap.md) would start with a local React and TypeScript workbench for model import, hierarchy inspection, mapping review and export. It awaits authorization. Keep clinical mapping approval separate from engineering review. Merges, releases and package publication require explicit approval.
