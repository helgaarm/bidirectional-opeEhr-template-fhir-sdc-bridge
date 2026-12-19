# ADR 0003 — Evaluate a JVM standards core with cross-language contracts

Status: **Completed by the approved Milestone 1 comparison; superseded by [ADR 0005](0005-milestone1-java-contract-core.md).** The text below records the original comparison proposal.

Evidence: [library comparison](../research/library-comparison.md), [prior art](../research/existing-converters.md) and [licensing](../research/licensing-analysis.md).

Proposal: run a small Java feasibility spike after Milestone 0 approval, using the EHRbase SDK-managed dependency graph for OPT/Web Template work and an isolated official HL7 validator. Evaluate Archie separately where ADL2 coverage is required. Do not assume the latest Archie is compatible with a given SDK release. Use a modular embeddable core, not mandatory microservices.

Keep neutral JSON contracts, CLI and eventual OpenAPI contracts usable from Java, JavaScript/Node.js and .NET. Use React with TypeScript for the later workbench. Compare a Firely-based .NET integration using the same fixtures and validation evidence before locking the production backend. Java/.NET/Node examples do not mean three independent conversion implementations.

Alternatives:

| Option | Benefit | Key uncertainty / cost |
|---|---|---|
| Java | Combined openEHR parser/model/validation and FHIR ecosystem | Dependency alignment, packaging and ADL/OPT version gaps |
| .NET | Strong Firely FHIR ecosystem and native integration | openEHR template authoring/parser completeness needs evidence and spike |
| TypeScript/Node | Frontend consistency, JSON tooling and small local CLI | Comprehensive openEHR authoring/validation coverage not established |
| Python | Research, test tooling and schema validation | Does not establish a comparably complete openEHR authoring stack here |
| Mixed services | Isolate indispensable validators | More operational contracts and deployment complexity; use only when justified |

The dependency-free Node PoC is chosen for experiment size and inspectability, not as a production stack commitment. Its external Java validator is a bounded development tool, not a required production service. Include Ehrtslib TypeScript in the same-fixture comparison before selecting the backend. Any proposed library version must pass licence and compatibility gates before incorporation.
