# ADR 0005 — Java reference core and shared generated contracts

Status: **Accepted for Milestone 1 under the owner's approval to proceed**, subject to the documented comparison limitations. No production release or later milestone is authorized.

Context: [the executed comparison](../comparison/decision.md) found all candidates retained the selected valid constraints, but their invalid-input handling, slot expressions and projected representations differed. Java's explicit XMLBeans check stopped invalid source models before projection. Native parsing alone was inadequate in every candidate.

Decision: use Java 21 for the canonical reference library and the next standards-backend increment. Define JSON Schema 2020-12 as the neutral contract; generate Java, TypeScript and .NET DTOs from it and test the same examples. The reference library performs schema checks, graph/reference/bounds checks, exact approved-rule selection and non-converting planning assessments. It does not evaluate expressions, authenticate clinical review claims, create clinical resources or certify semantic equivalence.

Keep `core/` isolated from standards adapters. Its pinned networknt 2.0.8/Jackson 2.22.1 dependency graph is deliberately separate from the experimental EHRbase/HAPI graph. Do not assume upgrading one graph is safe for another. Seven runtime JARs are hashed; source/build and licence metadata accompany the lock.

Consequences: shared contracts avoid three independent conversion engines. JavaScript/TypeScript supports the later React workbench and executable client examples; .NET has compiled contract and integration examples. Future adapters need independent version-specific conformance checks, guarded XML parsing and explicit loss accounting. The TypeScript parser's invalid-input acceptance and .NET slot/licence gaps remain tracked findings, not claims that those platforms are unsuitable for all uses.

Revisit for namespace v2/ADL2/OET coverage, fixed candidate defects, licence clarification or deployment evidence. The historical ADR 0003 comparison proposal is now fulfilled by this decision and its evidence.
