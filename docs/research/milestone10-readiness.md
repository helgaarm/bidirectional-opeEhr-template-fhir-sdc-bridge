# Milestone 10 · Production readiness assessment

**Decision on 18 December 2026 — keep the bridge local, supervised and synthetic.** Do not use it for patient care, clinical storage, published forms, production services or external submissions. The implementation can demonstrate both directions for specific models. The [clinical review packet](../clinical/review.md) identifies four cases where accepted output could mislead a reader. The [independent input index](../clinical/independent-inputs.md) covers 13 scenarios without disclosing the observed outcomes. No qualified independent reviewer has signed off.

## What the checks establish

| Area | Reproduced evidence | Remaining limit |
|---|---|---|
| Definitions | Three [model round trips](roundtrip-results.md) used real target bytes. One aligned all six source nodes but lost a code and relaxed two requirements. Another lost eight of twelve nodes. | No semantic or behavioural equivalence claim. Review the loss report even when the target validates. |
| Instance conversion | [Two agreements](../mappings/clinical-data.md), 14 [round trips](../../validation/instances/roundtrip.json) across JSON, XML and restricted FLAT. Ordered structure and scaled values matched all 14. Six returns were byte-identical. No source restoration. | Each example uses one draft EVALUATION and external context. No arbitrary templates, general event model or STRUCTURED claim. |
| openEHR | [Archie 3.13.0 and EHRbase SDK 2.37.0](instance-openehr-validation.md) reported zero RM and template violations on both originals. XML, FLAT and AQL checks replayed. | Eight of 15 mutations escaped the SDK violation checks. Direct OPT, numeric and readback checks exposed these. Retain all checks. An SDK pass cannot certify a CDR commit. |
| FHIR R4 4.0.1 | HL7 Validator 7.0.10 checked [instances](instance-fhir-validation.md), [workbench output](milestone8-validation.md), [SDC 3.0.0 and 4.0.0 cases](sdc-runtime-fhir-validation.md) and [semantic examples](milestone7-validation.md). Across those runs, 45 positive fixture checks had zero errors and 99 warnings. All 31 expected negative checks returned errors. | Counts include repeated resources. Five additional probes illustrating validator limits passed. HTTP and terminology service disabled. Review warnings, declared profiles and unresolved references per case. |
| Behaviour | [42 expression observations](sdc-fhirpath-validation.md) from the independent R4 engine. [Eight generic review scenarios](../clinical/review.md) made 28 CLI calls including 11 refusals. | Chronology, provenance, a medicine answer conflict and a code that contradicts the enclosing history still need clinical decisions. No general expression translation or safety inference. |
| Operations | The [offline exercise](../tutorials/runtime-assessment.md) stored and retrieved an exact synthetic snapshot in memory, validated it with the SDK, generated a draft and checked the exported bytes with HL7 and the headless preview model. Zero errors, five warnings. | SQLite and the SDK leave EHRbase server access, identity, authorization, real AQL, versioning, write conflicts, recovery and audit untested. Browser evidence is separate. |
| Security | [Ten focused controls](../security/engineering-assessment.md) cover bounded reads, redaction, XML, expression restrictions and network probes. The [security follow-up](../security/milestone10-follow-up.md) also checks classpaths, cache integrity and worker output limits. | Independent security review, host isolation, authentication, privacy assessment, crash handling and abuse resistance in the intended environment are open. |
| Performance | [4,200 calls](performance-assessment.md) in three JVMs reproduced expected bytes. Forward and reverse medians were 15.25 and 17.12 ms on a contended machine. | One caller on small examples. Establish workload, resource limits, cancellation, concurrency and latency targets before sizing a service. |
| Build | [Two clean builds](../../validation/readiness/rebuild-evidence.json) agreed on 96 Java class files, six web files and one golden conversion. Two uncached local image builds returned one image ID. | Same toolchain and dependencies. No independent cross-host build, signed artefact, release container or distribution approval. |
| Dependencies | [CycloneDX 1.6](../security/dependency-assessment.md) records 299 locked components. [OSV](../security/advisory-scan.md) returned zero matches across 421 current versions and reproduced 40 IDs on nine controls. The [licensing follow-up](../security/licensing-follow-up.md) verified 280 registry archives. | Six primary licence findings remain, alongside embedded terms, schema and terminology rights. |
| Demo image | [245-component inventory](../security/image-inventory.md) covers the local build, including 145 Ubuntu packages. | Four Ubuntu notices across five packages, including one high severity notice. Sixty-two packages had no matching version threshold. Distribution remains blocked. |

See the [support matrix](../specifications/support-matrix.md) for earlier R4B, R5, ADL and OET experiments. The aggregated checks above cover the stated versions and cases only.

## Optional Helsenorge review

**Norwegian language, national profiles and terminology never select a service.** The [Milestone 9 evidence](milestone9-validation.md) covers Helsenorge only when explicitly selected. Generic Bokmål and Nynorsk imports run without that profile. Structor can change identity, translations and option displays on re-export. Refero 26.0.14 and the historical 24.1.2 comparison both set a fresh optional Boolean to false. Execution of the older harness is retired. Keep the complete source and reviewed change set. Ask for evidence of interaction before interpreting that answer.

The shared [Skjema sender](../mappings/helsenorge-tasks.md#skjema-test-client) is Helsenorge-specific reference material. We reviewed its source without running it. Its submission checks and acknowledgement flow establish no general Norwegian access, representation or delivery policy.

The [SDF definitions](helsenorge-validation.md) produced **15 errors in ten of eleven external drafts** even though the checked instances produced no errors. Count these separately from the editor round trips and generic validator cases. NHN acceptance, deploying renderer versions, language review, identity, access and delivery are unverified. These findings confer no national requirements and no authority to submit a Task.

## Work required before any deployment decision

| Priority | Responsible review | Evidence to obtain |
|---|---|---|
| P0 | Clinical authority independent of implementation | Specify intended use and exclusions for each direction. Resolve G3–G5 and G8, review all omissions and re-test counterexamples against a signed interpretation. Apply H1–H3 only for Helsenorge. |
| P0 | Security, privacy and system owners | Select a data boundary. Verify least privilege, identity, legal basis, logging, retention, network isolation, incident recovery and reader isolation independently. |
| P0 | Engineering and licence review | Keep optional readers isolated. Verify a patched base and recheck all Ubuntu findings. Review notices, remaining licence gaps and each model and code system. Complete an artefact-level SBOM and fresh scans for the proposed distribution. |
| P1 | Integration and operations | Exercise an authorized test CDR with rejection, replay, conflicts and rollback. Measure the actual workload and validate every supported profile, terminology binding and version independently. |
| Final | Project owner | Review residual risk and exact release contents. Merging, publishing packages and releasing remain separate decisions. |

Bjartur coordinates routine evidence updates. The [operations guide](../tutorials/operations.md) explains reproduction and recovery. [ADR 0014](../adr/0014-readiness-evidence.md) separates test results from approval. The [machine-readable record](../../validation/readiness/assessment.json) identifies checked inputs, test scopes and unresolved requirements. No script in this assessment grants clinical approval.
