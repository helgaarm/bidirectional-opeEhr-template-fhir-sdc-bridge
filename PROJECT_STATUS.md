# Project status

Current milestone: **2 — guarded Web Template import and base R4 form projection**. The owner authorized continuing after Milestone 1 and delegated routine revisions and decisions to Bjartur. Astra ultra was retained for implementation, research and review. The experimental implementation is complete locally. No merge, release or package publication has been performed.

## Completed work

- Milestone 0 research, source evidence, feasibility, architecture and mapping proposals remain under [docs/research](docs/research/) and [docs/architecture](docs/architecture/). Its Node PoC remains a separate historical experiment.
- Milestone 1 compared the same 12 OPT XML v1 fixtures through Java, TypeScript and .NET, selected Java against observed library behaviour, and established three canonical/mapping/planning-report schemas and generated contracts. See the [comparison](docs/comparison/decision.md) and [canonical contract](docs/specifications/canonical-model-v1.md).
- Added separate Java Web Template importer and R4 exporter adapters. The importer retains all clinical nodes, paths, counts, translations, exact decimal constraints and inert field fragments. The exporter consumes the canonical model without reading source payloads.
- Added deterministic links, a per-source-node manifest, a checksum-locked engineering policy, strict blocking, extended review drafts, structured and human-readable losses, and original-source replay verification.
- Added local inspect, convert, validate-conversion and explain commands. The Java library remains embeddable. Java, Node and .NET examples exercise the same engine through library/process interfaces.
- Added synthetic fixtures, golden outputs, adversarial tests, independent schema/content checks, and an offline HL7 validator runner with pinned tools/packages and invariant-specific negative controls.
- Extended CI with conversion reproduction, schema checks, three-language integration and independent R4 validation.

## Clinical outcome and limits

The source is a **guarded subset of Web Template 2.3**, evidenced initially by a pinned EHRbase SDK fixture. It is not generic OPT/ADL or universal Web Template support. The target is **base FHIR R4 4.0.1**, draft and experimental, without an SDC profile claim.

The public temperature fixture retains all 19 source nodes canonically and emits four Questionnaire items: three groups and one quantity. The synthetic measurement fixture emits six of seven nodes; an unsupported mandatory coded question is explicitly omitted. The earlier synthetic source emits four of four nodes. These counts do not measure constraint preservation or clinical equivalence.

**Strict conversion blocks all three inputs.** Web Template occurrence counts do not establish RM value existence/cardinality. Clinical context is incomplete and basic Questionnaire items cannot preserve all source constraints. Questions remain optional in the review draft, with source counts and consequences reported. Quantity ranges, precision and unresolved terminology remain canonical metadata with explicit losses. No clinical approval or semantic equivalence is claimed.

## Tests and validation

Executed 2026-12-18 using Java 21.0.13, Node 24.22.3, TypeScript 5.9.3, .NET SDK 10.0.405 / runtime 10.0.16 and Python 3.12.14:

- **236 existing Java contract checks and 387 new conversion checks passed.** Cases cover constraints, unsupported mandatory/optional nodes, contextual/dependent subtrees, duplicate paths, finite repetition, exact decimals, malformed/resource-limited inputs, stable links, policy tampering and replay tampering.
- Three synthetic envelopes and their human report reproduced exactly. The public fixture replayed in strict and extended modes.
- Two independent Python conversion tests passed, covering all three goldens, canonical schemas, source/target/policy hashes, retained source fields, links and **24 invalid shape mutations**. Five existing independent schema tests also passed.
- Java, Node and .NET conversion clients returned identical summaries and hashes and refused invalid input without disclosing its values or filename. Existing DTO transport checks retained all seven trees; TypeScript checked their literals. .NET builds had zero warnings/errors.
- **HL7 validator 7.0.10 checked three generated base R4 Questionnaires: zero errors and six warnings.** Each lacked a narrative (dom-6) and had unavailable offline language terminology. Duplicate-link (que-2) and empty-group (que-1) controls failed at expected paths. Two runs produced identical evidence. See the [validation report](docs/research/milestone2-validation.md).
- The original eight Node PoC tests passed. Their subprocess runner required ordinary process permissions outside the execution sandbox; no clinical data or production privileges were used.
- Independent bounded adversarial review found no outstanding high-risk conversion bypass. This is not a completed security audit or clinical validation.

Hosted CI results are tracked on the branch/PR separately from local checks. Workflow presence alone does not establish execution.

## Decisions and authorization

[ADR 0005](docs/adr/0005-milestone1-java-contract-core.md) selects Java with shared TypeScript/.NET contracts from comparison evidence. [ADR 0006](docs/adr/0006-guarded-web-template-r4-projection.md) records canonical adapters, guarded draft projection, strict blocking, fixed engineering policy and a separate conversion envelope. M1 planning-report semantics remain unchanged.

Bjartur may handle routine revisions and decisions relayed here. No external account or communication channel is assumed. The owner retains decisions materially affecting clinical meaning, security, licensing or architecture. Merges, releases, publication and Milestone 3 remain subject to owner approval.

## Current tasks and next steps

Review the Milestone 2 draft PR, stacked on the unmerged Milestone 1 branch. The next proposed scope is independently authored R4 Questionnaire import with explicit reverse strategies. It must not infer clinically authoritative archetypes from labels or count reconstruction metadata as independent conversion. The [roadmap](docs/architecture/roadmap.md) preserves clinical governance, archetype reuse, richer RM/OPT fidelity and independent reverse validation as prerequisites.

## Known limitations and risks

- No production converter, reverse archetype/template authoring, Composition engine, SDC runtime, renderer, web application, REST API, CDR integration or Helsenorge adapter.
- Direct exporter calls return diagnostics; the orchestrator is the supported complete reporting path. Schema validity and replay are not clinical truth or independent standards conformance.
- Engineering policy is fixed implementation metadata, not a clinically approved executable registry. Reviewer authentication/signatures and production governance remain future work.
- No source reconstruction, behavioural equivalence proof, semantic round trip, automatic terminology verification or expression execution.
- Public source models and generated derivatives remain outside version control pending attribution/redistribution clearance. Committed fixtures are synthetic.
- Dependencies and validator packages are checksum-locked; full vulnerability scanning, release SBOM/licence clearance and production security/performance assessment remain outstanding.
- The M1 comparison covered ADL 1.4-era OPT XML namespace v1. It did not establish arbitrary ADL/OET/OPT2 support. Helsenorge compatibility remains unverified research.
