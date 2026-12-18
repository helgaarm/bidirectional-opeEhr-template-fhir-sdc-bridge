# openEHR–FHIR SDC Bridge

A vendor-neutral project for explicit, traceable conversion between openEHR clinical models and FHIR Structured Data Capture forms and data.

**Milestone 2: guarded Web Template 2.3 → canonical model → FHIR R4 form projection.** Extended mode produces review-required drafts with explicit losses. Strict mode blocks because Web Templates cannot establish full RM semantics. Java is the backend direction, supported by the [same-fixture comparison](docs/comparison/decision.md); Java, TypeScript and .NET share canonical contracts and executable integration examples. This is experimental, not a production clinical converter.

## Start here

- [Project status, tests and limitations](PROJECT_STATUS.md)
- [Conversion guide](docs/tutorials/milestone2-conversion.md), [mapping rules](docs/mappings/web-template-r4.md), [Java/Node/.NET examples](examples/integration/) and [independent R4 validation](docs/research/milestone2-validation.md)
- [Executed Java/TypeScript/.NET comparison](docs/comparison/decision.md) and [ADR 0005](docs/adr/0005-milestone1-java-contract-core.md)
- [Canonical model contract](docs/specifications/canonical-model-v1.md), [JSON Schemas](schemas/) and [generated types](contracts/)
- [Architecture and Mermaid diagrams](docs/architecture/overview.md)
- [Research and evidence](docs/research/references.md), [feasibility](docs/research/feasibility-assessment.md) and [mapping matrix](docs/mappings/feature-matrix.md)
- [Supported features](docs/specifications/support-matrix.md) and [roadmap](docs/architecture/roadmap.md)

## Run the reference library

Requires Java 21, Python 3 and curl for initial acquisition. The acquisition command downloads only seven pinned runtime JARs and verifies their SHA-256 values. Later runs use the local cache without network requests.

```sh
python3 scripts/core.py --fetch test
python3 scripts/core.py inspect examples/conversion/measurements.json
python3 scripts/core.py convert examples/conversion/measurements.json extended 2026-12-18 > result.json
python3 scripts/core.py validate-conversion examples/conversion/measurements.json result.json
python3 scripts/core.py explain examples/conversion/measurements.json result.json
python3 scripts/core.py validate model examples/canonical/temperature.json
python3 scripts/core.py validate registry examples/registry/draft.json
python3 scripts/core.py assess examples/canonical/temperature.json examples/registry/draft.json forward strict 2026-12-18
```

The assessment exits **3** with a `blocked` report in this example. It inventories canonical properties and records missing implementation; it does not convert them. No target, semantic or behavioural success is inferred from shape validation. See the [contract guide](docs/specifications/canonical-model-v1.md) for API, exact rule selection, generated types, validation layers, dependency locks and migration policy.

## Discovery experiment

The original dependency-free Node.js experiment remains separate:

```sh
node --test tests/poc.test.mjs
node poc/cli.mjs examples/poc/template.json --answers examples/poc/answers.json
```

See the [PoC guide](docs/tutorials/proof-of-concept.md) for the public temperature model, synthetic answers and independent R4 validation. The real-model preview retains only four of nineteen nodes. It does not create an openEHR Composition, prove semantic round-trip equivalence or claim SDC conformance.

## Principles and boundaries

Clinical structure and form presentation remain separate. Constraints, units, context, terminology, expressions and provenance must not disappear silently. A source attachment is not semantic equivalence. The deterministic core does not require AI; every AI clinical suggestion requires human approval before entering an approved mapping registry.

There is no production API, web workbench, generic bidirectional converter or CDR integration yet. No real patient data or production credentials are needed. Current work is authorized through Milestone 2; subsequent milestones, merges, releases and package publication require authorization. The owner has delegated routine revisions and decisions to Bjartur.

Read [AGENTS.md](AGENTS.md), [CONTRIBUTING.md](CONTRIBUTING.md), [security](SECURITY.md) and [licensing](docs/research/licensing-analysis.md). The existing [MIT licence](LICENSE) remains unchanged. Third-party software, clinical models and terminology have separate rights.
