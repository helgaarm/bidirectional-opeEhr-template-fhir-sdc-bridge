# openEHR–FHIR SDC Bridge

A vendor-neutral research project for explicit, traceable conversion between openEHR clinical models and FHIR Structured Data Capture forms and data.

**Milestone 0: discovery and a bounded proof of concept.** Production architecture is proposed and requires owner approval. This repository is not a production clinical converter. openEHR and FHIR SDC are not assumed to be semantically equivalent.

## Start here

- [Project status and test results](PROJECT_STATUS.md)
- [Research reports and evidence](docs/research/references.md)
- [Feasibility assessment](docs/research/feasibility-assessment.md)
- [Architecture proposal and Mermaid diagrams](docs/architecture/overview.md)
- [Canonical model proposal](docs/specifications/canonical-model-proposal.md)
- [Bidirectional feature matrix](docs/mappings/feature-matrix.md) and [mapping specification](docs/mappings/mapping-specification.md)
- [Technology evaluation](docs/research/library-comparison.md) and [proposed ADR](docs/adr/0003-technology-evaluation.md)
- [Supported features and limitations](docs/specifications/support-matrix.md)
- [Prioritized backlog](docs/architecture/roadmap.md) and [owner decisions](docs/architecture/owner-decisions.md)

## Run the local experiment

Requires Node.js 22 or later. No production service, AI provider or patient credentials are needed.

```sh
node --test tests/poc.test.mjs
node poc/cli.mjs examples/poc/template.json --answers examples/poc/answers.json
```

See the [PoC guide](docs/tutorials/proof-of-concept.md) for the pinned public body-temperature model, synthetic answers, independent validation and Java/Node/.NET integration examples. Third-party source models are fetched out of tree to keep their provenance and redistribution questions explicit.

The experiment supports a narrow Questionnaire preview and source-path value projection. It does **not** generate a valid openEHR Composition or template, prove semantic round-trip equivalence, or claim SDC profile conformance. Preview losses and validation boundaries must be read with its output.

## Direction

The proposed architecture separates clinical constraints, form behaviour and explicit versioned bindings. A deterministic core should work without AI; optional suggestions require human review before becoming approved mappings. All conversions must account for information loss, version differences and unresolved clinical semantics.

The technology assessment covers Java, JavaScript/Node.js, .NET and Python. React/TypeScript is the preferred future frontend. A JVM standards-library spike is proposed; the small Node experiment does not commit the production backend.

## Contributing and licence

Read [AGENTS.md](AGENTS.md), [CONTRIBUTING.md](CONTRIBUTING.md), [security](SECURITY.md) and the [licensing assessment](docs/research/licensing-analysis.md). Only synthetic clinical data belongs in public examples. The existing project [MIT licence](LICENSE) remains unchanged; third-party software, clinical models and terminology have separate rights.

No full application, runtime CDR demo, merge, package publication or release is part of this milestone. Approval is required before proceeding to Milestone 1.
