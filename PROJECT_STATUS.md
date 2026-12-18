# Project status

**Milestone 3 — reverse model conversion, ready for technical review.** The owner approved this milestone and delegated routine revisions and decisions to Bjartur. [Draft PR #4](https://github.com/helgaarm/bidirectional-opeEhr-template-fhir-sdc-bridge/pull/4) builds on the unmerged [Milestone 2 draft](https://github.com/helgaarm/bidirectional-opeEhr-template-fhir-sdc-bridge/pull/3). No merge, release, package publication or clinical approval has occurred.

## Completed work

| Milestone | Delivered |
|---|---|
| 0 | [Research](docs/research/), [architecture proposal](docs/architecture/overview.md), feasibility, mappings and a separate Node proof of concept using a public model with synthetic answers |
| 1 | [Same-fixture comparison](docs/comparison/decision.md) across Java, TypeScript and .NET, Java reference library, [canonical contracts](docs/specifications/canonical-model-v1.md), generated types and rule selection |
| 2 | [Web Template 2.3 → R4 4.0.1](docs/tutorials/milestone2-conversion.md), guarded draft projection, exact source replay, loss reports and [independent validation](docs/research/milestone2-validation.md) |
| 3 | [R4 JSON import](docs/mappings/questionnaire-import.md), [existing model review](docs/mappings/archetype-reuse.md), [draft OPT XML v1](docs/mappings/draft-opt.md), [candidate ADL2 entries](validation/archetype/), CLI, schema, manifests, [integration examples](examples/integration/) and [measured model round trips](docs/research/roundtrip-results.md) |

## Current scope and clinical findings

[Run the reverse example](docs/tutorials/milestone3-reverse.md). Strict mode blocks generic storage. Extended mode can propose one unmanaged EVALUATION for selected answers. The source form cannot establish that clinical role. A provisional graph carries unresolved context and draft bindings. The [policy](mappings/openehr/r4-generic-storage.json) includes groups, Boolean, string, text, integer and quantity items with exclusions. The importer inventories all 16 R4 item types. It never executes expressions or derives clinical meaning from labels.

| Synthetic model | Draft result | Returned definition |
|---|---|---|
| Medicines you take | 6 of 6 items projected | 6 aligned, 2 extra groups. A code disappeared, two answers became optional, a string became text. |
| Medicines taken in the past week | 5 of 12 projected. Two required items omitted. A surviving optional count becomes necessary inside a present group. | 4 aligned, 8 dropped, 2 extra groups. The forward guard excluded the unconstrained quantity. |
| Equipment inspection WT | 4 of 4 nodes projected to R4 | 4 aligned, 12 additions. Two storage roles changed and a mandatory value became optional. |

No source bytes were restored to create a returned definition. All three differ in their constraints. No clinical or behavioural equivalence has been established. The [review report](examples/reverse/review.md) and [field differences](docs/research/evidence/model-roundtrips.json) show why technical validation alone is insufficient.

The reuse planner checks scoped mappings against a supplied WT and a separately trusted rule digest. Both bundled proposals block. Only tests use a mock review record. The [published medication screening candidate](mappings/openehr/medication-review.json) is separate, non-executable review evidence. No production archetype, code crosswalk, template restriction or storage strategy has clinical approval.

## Tests and validation

Executed locally on 2026-12-18 with Java 21.0.13, Python 3.12.14, Node 24.22.3, TypeScript 5.9.3 and .NET SDK 10.0.405.

- **1,385 Java checks passed** across contract (236), forward (387), R4 import (352), OPT (44), reuse (65) and reverse integration (301). The optional external temperature test added two checks. The public WT and original three-case R4 evidence also replayed successfully.
- Six [independent reverse evidence tests](scripts/check-reverse.py) passed, including 15 invalid shape/claim variants, source field and hash checks, and a same-label terminology mutation. Five earlier schema tests, two forward envelope tests, six comparison fixture tests and eight Node discovery tests passed.
- Java, Node and .NET produced matching hashes and summaries in both directions. Invalid inputs and strict reverse requests were refused. Seven canonical trees survived the three-language transport checks.
- [HL7 CLI 7.0.10](docs/research/reverse-fhir-validation.md) checked four synthetic R4 inputs and [two returned forms](docs/research/evidence/returned-fhir-validation.json) with zero errors and twelve warnings in total. Each lacked narrative and could not verify language terminology offline. Duplicate link and empty group controls failed as expected. Two pinned SDC 4.0.0 extension definitions were loaded for the inputs.
- [Three OPTs](validation/reverse/) passed the ITS-XML 1.0.2 XSD, XMLBeans 3.1.0, EHRbase SDK 2.37.0 projection and synthetic graph checks. Twelve negative controls and five refusal tests passed. Nine deliberately changed structures still passed XSD and were caught by the graph checks.
- [Two ADL2 entries](validation/archetype/) passed Archie 3.13.0 syntax, AOM and RM validation with four negative controls each. Separate Ehrtslib 0.24.0 readback matched 22 objects and 15 local terms. These are entry-only projections.
- The [reverse workflow](.github/workflows/reverse-validation.yml) repeats the synthetic checks. A hosted download hit HTTP 429 before validation. Maven acquisition now retries temporary failures with bounded delays. Three [offline acquisition tests](validation/reverse/test_acquisition.py) passed, including rejection of changed bytes. See [hosted results](https://github.com/helgaarm/bidirectional-opeEhr-template-fhir-sdc-bridge/pull/4/checks) separately from the local results above.

## Decisions, open questions and risks

[ADR 0005](docs/adr/0005-milestone1-java-contract-core.md) records the Java choice, [ADR 0006](docs/adr/0006-guarded-web-template-r4-projection.md) covers the guarded forward subset and [ADR 0007](docs/adr/0007-reverse-draft-boundary.md) separates import, reuse and draft storage. Clinical, architecture, security and licensing decisions remain with the owner. Routine revisions can continue through Bjartur within the approved scope.

- Clinical reviewers must decide the correct entry class, subject, event and time window, permissible narrowing, missingness and terminology before adopting any candidate. No decision on those issues is needed to run the experiment.
- General OPT/ADL/OET input, actual template assembly, instance conversion, SDC execution, R4B/R5, Helsenorge, CDR integration, REST and web workbench remain outside this implementation. See the [support matrix](docs/specifications/support-matrix.md).
- Review evidence is unauthenticated. Local replay binds exact source bytes and the pinned policy. Production review, signatures, access control, security assessment, vulnerability checks, SBOM and [redistribution clearance](docs/research/licensing-analysis.md) remain future gates. Use synthetic data only.

## Current tasks and next steps

Review the Milestone 3 draft, especially mandatory omissions and changed constraints. Maintain the [backlog](docs/architecture/roadmap.md) and keep the existing proposals inactive. The recommended next milestone starts with guarded OPT XML v1 import so that original existence, cardinality and occurrence constraints can be compared before Web Template projection. Milestone 4, merges and publication await owner authorization.
