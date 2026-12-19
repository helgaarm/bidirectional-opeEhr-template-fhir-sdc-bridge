# ADR 0001 — Separate clinical constraints from form presentation

Status: **Accepted for Milestone 1 following owner approval to proceed.** See [ADR 0005](0005-milestone1-java-contract-core.md) for the executed stack decision and current implementation boundary.

Context: openEHR entry/event/context semantics and Questionnaire presentation/behaviour are different dimensions. A generic tree cannot safely conflate occurrence constraints, form order and clinical instance repetition. See the research feature matrix and architecture overview.

Proposal: define a clinical constraint graph and a form/behaviour model linked by a versioned binding manifest. Keep instance mappings separate but referentially linked. Preserve unknown source constructs explicitly and classify their target impact.

Alternatives: direct point-to-point converters multiply adapters and inconsistent loss policies; one tree is simpler but hides semantic distinctions; source-blob-only reconstruction fails independent semantic round-trip requirements.

Consequences: more explicit contracts and validation, but new importers/exporters do not require pairwise converters. Metadata preservation remains separate from executable target semantics. Milestone 1 must test whether the proposed graph can represent real model constraints before freezing its schema.
