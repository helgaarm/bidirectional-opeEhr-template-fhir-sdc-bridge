# Decisions for the project owner at the Milestone 0 boundary

These are proposals for review, not assumptions that have already been approved.

1. **Approve or amend the linked intermediate-model architecture.** Keep clinical constraints, form behaviour, mappings and data-instance conversion distinct, with versioned contracts and no silent losses.
2. **Approve the production library evaluation gate.** Validate Java's combined openEHR/FHIR library advantages against small .NET and Ehrtslib TypeScript spikes using the same fixtures; retain JavaScript/Node.js and .NET examples/integration paths. The Node PoC is an experiment, not a backend choice.
3. **Choose the initial conformance baseline.** Proposed: FHIR R4 4.0.1, a specifically locked Web Template format, and published SDC 4.0.0 where required, with its dependency maturity disclosed. SDC 3.0.0 compatibility is a separate test target. No R4B/R5 support by implication.
4. **Define the initial clinical review authority and reverse-conversion policy.** Who may approve archetype reuse, generic questionnaire storage and generated draft models? Unknown semantics must remain unresolved until reviewed.
5. **Approve the existing MIT project licence and third-party intake policy.** Keep software licences separate from model/terminology permissions. Do not redistribute source fixtures with unclear clinical-model rights or integrate licence-uncleared converter code.
6. **Select the first clinically meaningful production slice.** Proposed: a reviewed vital-sign template and explicit context, before arbitrary clinical models. This choice establishes test scope, not a claim that vital signs are semantically trivial.
7. **Prioritize Helsenorge access and profile scope.** Public-document research does not grant API access or establish rendering compatibility. Obtain exact implementation guides/package versions and non-production access only when needed.
8. **Approve the independent-validation gate.** Define required FHIR base/profile/terminology/behaviour checks and openEHR RM/AOM/OPT checks for each direction. Validators sharing a model/parser implementation are not independent evidence for that stage. Missing validators must block a conformance claim rather than be reported as passes.

Approval to proceed should explicitly name the accepted ADRs and milestone. No merge, package publication or public release is requested by these decisions.
