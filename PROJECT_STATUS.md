# Project status

Current milestone: **1 — canonical contracts and executed technology comparison**. The owner approved proceeding from Milestone 0 and requested continued Astra ultra. This milestone's experimental foundation is implemented. Milestone 2, merges, package publication and releases remain outside the authorization.

## Completed work

- Executed the same 12 OPT XML v1 fixtures through Java EHRbase SDK 2.37.0, Ehrtslib 0.24.0 on Node and DotnetOpenEhr 2026.623.26-beta.0 on .NET 10. Independent XSD checks and 29 targeted source-node observations underpin the [comparison](docs/comparison/decision.md).
- Selected Java for the backend direction in [ADR 0005](docs/adr/0005-milestone1-java-contract-core.md), with an isolated Java 21 canonical reference library and shared Java/TypeScript/C# contracts. No candidate's native parsing alone is trusted as validation.
- Added version 0.1.0 JSON Schemas for linked clinical/form models, mapping registries and assessment reports; explicit metadata, units, decimal text, bounds, source provenance, context, terminology states and inert expressions.
- Implemented schema, graph, reference, bounds, Unicode, payload-integrity and registry-conflict checks. Mapping selection requires an exact approved selector and caller-verified preconditions; it does not execute a transformation or authenticate review authority.
- Added deterministic planning assessments with raw-byte model/registry locks, separate coverage dimensions, per-property loss records and conservative strict blocking. No target conversion or semantic success is claimed.
- Generated and compiled 41 contract definitions for Java, TypeScript and .NET. Added synthetic temperature, independent Questionnaire and Boolean models, a draft registry, source evidence and three assessment reports.
- Added reproducible fixture acquisition, pinned dependency locks, runtime licence inventory, independent schema tests, cross-language transport checks and CI.
- Preserved the Milestone 0 research, evidence and bounded Node PoC. All research/implementation/review agents continued using GPT-6.3 Astra with ultra reasoning.

## Comparison findings

All three candidates matched the 29 selected node observations on seven valid inputs. These results do not establish full model fidelity.

- Java native parsing accepted two invalid models, but its explicit XMLBeans check rejected them before projection. Its Web Template generator failed on an XSD-valid model without a description; the failure is retained as a regression.
- TypeScript native parsing accepted all four attempted invalid non-DTD models, including malformed XML and an unknown constraint type. Generated Web Template paths differ from the paired SDK representation.
- .NET accepted a missing template ID and exposed six empty slot assertions. Conflicting embedded-terminology licence notices remain a redistribution gate.
- Every runner's wrapper refused the DTD sentinel before native parsing. That is wrapper evidence, not a native-library security claim.

The corpus covers **ADL 1.4-era OPT XML namespace v1**, not namespace v2, arbitrary ADL/OET, clinical correctness or semantic round trips. Detailed version/digest/licence evidence is in [comparison/](comparison/) and [docs/comparison/](docs/comparison/).

## Test and validation results

Executed 2026-12-18 with Java 21.0.13, Node 24.22.3, TypeScript 5.9.3, .NET SDK 10.0.405 / runtime 10.0.16 and Python 3.12.14:

- **236 Java contract assertions passed**, including adversarial graph, reference, bounds, source-lock, mapping-conflict, strict-loss, coverage, input-limit, Unicode and redaction cases.
- **Five independent Python JSON Schema tests passed**, including 24 deliberately invalid mutations, schema meta-validation, evidence hashes/pointers and seven example documents.
- **All seven model/registry/report JSON trees were preserved** by compiled Java and .NET DTOs; TypeScript checked the same literals and Node preserved their trees. .NET contract build: zero errors and warnings.
- **Six synthetic comparison-fixture tests passed**. Fresh and cached fixture acquisition and candidate replays matched the recorded observations apart from timing/resource metrics.
- Verified all three recorded result manifests and 29 targeted node probes per candidate through the common summary checker.
- A clean acquisition of the seven checksum-locked canonical-core dependencies and its test run passed. The complete CI command sequence also passed in a clean local checkout and environment; hosted CI is a separate result.
- The original eight Node PoC tests and their earlier independent HL7 R4 results remain a separate baseline. The canonical schemas are bridge contracts, not FHIR or openEHR conformance profiles.

Java shape checking uses networknt 2.0.8; independent schema checks use Python jsonschema 4.26.0. Agreement on shape does not establish clinical meaning. The existing Milestone 0 HL7 validator evidence remains four resources, zero errors and six warnings, with the wrong-answer-type negative control rejected.

## Implementation and scope

The current wire contract is [canonical-model-v1.md](docs/specifications/canonical-model-v1.md). Unknown schema versions are rejected; no silent migration from the historical `0.1.0-draft` example or old generic mapping review records occurs. Generic review records in `mappings/generic/rules.json` remain non-executable historical material.

`validate` establishes contract consistency. `assess` inventories selected canonical properties and emits `blocked` or `review`, with structural coverage zero and semantic coverage unassessed because no target conversion is performed. M1 rejects fabricated target, behavioural, reconstruction and clinical success claims. Approval fields record assertions; the future application must authenticate reviewers and evidence.

## Current tasks and next step

Review the Milestone 1 branch and comparison decision. The review is stacked on the unmerged Milestone 0 branch. No merge or release has been performed. The recommended next authorized increment is Milestone 2: guarded Web Template normalization into this canonical contract and explicit R4 export with independent validation.

## Known limitations and risks

- No production converter, reverse template/archetype authoring, canonical Composition engine, SDC runtime, web workbench, API, CDR integration or Helsenorge adapter.
- No clinical approval, terminology mapping verification or automatic expression execution. Structural agreement never counts as semantic equivalence.
- Static generated DTOs do not replace schema and invariant checks; JSON decimals use lexical strings, counts use integer tokens.
- Source hashes and pointers are checked on the synthetic fixture bundle; generic validation does not fetch or authenticate arbitrary sources.
- The comparison's optional real source and generated derivatives remain outside version control because clinical attribution/redistribution questions persist.
- Runtime inventories and hashes are not a completed vulnerability audit, release SBOM or blanket licence clearance. Native library upgrades and other platform combinations need new evidence.
- Production registry signatures, clinical-review authority, namespaces/profile dependencies and Helsenorge discrepancies remain governance/integration work.
