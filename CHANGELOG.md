# Changelog

## Unreleased — Milestone 3

Added a bounded R4 Questionnaire importer, explicit review of references to existing clinical models and a draft answer storage strategy. The local CLI and Java library now produce review reports, loss manifests and unmanaged OPT XML v1 drafts. A separate tool generates draft ADL2 entries. Added [independent checks and round-trip results](docs/research/roundtrip-results.md), synthetic forms, tampering tests and Java, Node and .NET reverse examples. Strict generic conversion blocks. All clinical proposals remain unapproved.

## Milestone 2

Added separate Java Web Template 2.3 importer and base FHIR R4 exporter using the canonical clinical/form model, deterministic link IDs, an explicit mapping policy, structured and human-readable loss reports, source replay verification and guarded CLI commands. Strict mode blocks incomplete clinical conversion; extended output remains a review-required draft. Added synthetic regression fixtures, Java/Node/.NET integration examples, independent schema and HL7 validator checks. No SDC, reverse-conversion or clinical-equivalence claim.

## Milestone 1

Executed a 12-case Java/TypeScript/.NET parser comparison with independent XSD evidence. Added three experimental canonical/mapping/report schemas, a Java contract validation and selection library, generated Java/TypeScript/C# DTOs, synthetic fixtures, bounded assessment reports and reproducible tests. No new clinical conversion or production conformance is claimed.

## Milestone 0 — discovery

Initial standards and ecosystem research, architecture and mapping proposals, prioritized roadmap, and a deliberately limited local proof of concept. No production release or comprehensive standards-support claim.
