# Project status

Current milestone: **0 — discovery review package**. Stop at this boundary for owner review.

Production architecture: **proposed, not approved**. No subsequent milestone, merge, release or package publication is authorized by this work.

## Completed work

- Located and cloned the requested GitHub repository; retained its existing MIT licence and prepared a separate discovery branch.
- Produced the nine requested research reports, additional Helsenorge findings, source/evidence ledgers, version-specific comparisons and reproducible search methods. This is bounded initial discovery, not an exhaustive inventory or certification.
- Inspected and ran Cistec comparisons, including the same public temperature model. Documented its unit-specific constraint loss and other reuse limitations. Reviewed additional open-source, academic and commercial approaches.
- Proposed linked clinical/form intermediate models, eleven Mermaid architecture diagrams, four proposed ADRs, a detailed bidirectional feature matrix, initial declarative mapping records and a prioritized backlog.
- Implemented a narrow local Node.js PoC with synthetic examples, public-model fetch by immutable commit/hash, explicit loss accounting, stable IDs, strict refusal and opt-in lossy preview, and supported response-to-path projection.
- Added Java, JavaScript/Node.js and .NET integration examples, independent FHIR validation reproduction, tests, local documentation checks and a minimal offline CI workflow.
- Used GPT-6.3 Astra with ultra reasoning for parallel research, PoC and independent review as requested.

## Test and validation results

Executed 2026-12-18 on Node 24.22.3 and OpenJDK 21.0.13:

- **8/8 local automated tests pass**, covering deterministic golden output, identity/version binding, unsupported constraints, malformed paths, answer/type/cardinality checks, quantity limits, bounded parsing, duplicate keys, precision refusal, error redaction and no source expression execution.
- **HL7 FHIR Validator CLI 7.0.10, R4 4.0.1: four generated resources, zero errors, six warnings.** Four warnings are absent narrative (dom-6); two are unavailable offline BCP 47 language checks. Local Questionnaire-aware response checks were enabled. HTTP and terminology-server access were disabled for validation.
- **Negative independent-validation control passed:** replacing a quantity answer with a Boolean produces the expected type error.
- The Java process-integration snippet ran through OpenJDK 21.0.13 JShell and produced the exact golden result. The .NET sketch was not compiled because the SDK is unavailable.
- Real public Web Template: **19 source nodes, three projected groups and one quantity question, 15 omitted nodes, 17 error-level loss records and eight warnings**. Strict conversion rejects it. The explicit preview emits a narrow form, synthetic response and value projection. These loss counts are separate from FHIR validator diagnostics.
- Independent review found and corrected ambiguous AQL paths, conflicting localized labels, multiline answers for single-line questions and unsafe cache fallback. The source AQL path checks are deliberately narrow, not a full AQL parser.
- Documentation check passed: local links in **33 Markdown files** and parsing of **eight JSON files**. Mermaid sources are supplied; no diagram-rendering compatibility claim is made.

See [validation report](docs/research/poc-validation.md) and [machine evidence](docs/research/evidence/poc-validator.json). Download hosts returned transient errors during fresh package retrieval; a later check returned HTTP 200. The checksum-verified cached validation replay passed. This is not an SDC profile, terminology, openEHR RM/OPT or clinical validation pass.

## Architectural decisions

All [ADRs](docs/adr/0001-linked-intermediate-models.md) remain proposed. Central proposals: linked clinical/form models, explicit loss and equivalence dimensions, version-locked adapters, AI-independent deterministic mapping, and a common-fixture Java/.NET/TypeScript library comparison before production backend selection.

## Current tasks and owner decisions

The next task is owner review of the [decision list](docs/architecture/owner-decisions.md), including version baseline, validation gates, initial clinical scope, mapping review authority and library-comparison scope. The review branch is not approval of any architecture or clinical mapping.

GitHub delivery is blocked: pushing `milestone-0/discovery` to `helgaarm/bidirectional-opeEhr-template-fhir-sdc-bridge` returned HTTP 403, permission denied to `helgaarm`. The environment's repository-access check returned an installation-management link for selection recovery. Work is committed locally; no draft pull request was created. Update connector repository access and request a retry before another push attempt.

## Open questions and risks

- Who approves clinical mappings and generated draft archetypes?
- Which initial model/profile and SDC dependency baseline should become production scope?
- Can selected clinical artefacts and instrument translations be redistributed under their own rights?
- Which Helsenorge computable profiles resolve the documented canonical/datatype discrepancies, and which exact deployed renderer/API versions apply?
- How will independent openEHR validation avoid relying on the same parser/model implementation twice?
- Which native library stack best preserves constraints on the same clinical fixtures?

## Known limitations

No full reverse template/archetype generation, canonical Composition conversion, semantic round-trip proof, production API, web workbench, CDR integration, XML parser, expression execution, AI mapping service or Helsenorge adapter is implemented. No clinical metadata or terminology crosswalk is invented. Source-path value projection is not a Composition. The synthetic Web Template is a test fixture, not a clinically approved archetype. Syntactically valid FHIR output can still have substantial source information loss.

No real patient data or production credentials were used. Downloaded third-party models and generated derivatives remain outside source control while clinical attribution/redistribution questions remain open. New application dependencies, native Java/.NET conversion engines, SBOM, deployment containers and comprehensive production scanning are not claimed as complete.

## Next recommended steps

Approve or amend the Milestone 0 proposals, then run the bounded common-fixture technology spike before freezing Milestone 1 schemas and public SDK contracts. Do not proceed automatically.
