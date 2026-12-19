# 0028 · Keep the meaning of a clinical assertion attached to its evidence

Accepted for synthetic review on 19 December 2026.

## Why this matters

An R4 answer can retain its code while a prefix changes the question. A Boolean can keep its value while a new respondent changes who reported it. A quantity coded in kilograms can be presented as grams. These changes can survive a structural check. See the [clinical review](../clinical/disposition.md).

## Decision

1. Keep the original evidence and its version. Within one list, repeated coding identities with different displays cannot identify distinct options. Withhold automatic reuse when a prefix or a different coding display introduces wording outside the selector. Keep draft storage separate from reuse.
2. Preserve the neutral model's separate unit identity and display. For the scoped R4 exchange require exact, case-sensitive agreement of UCUM display and code. A new alias policy requires separately assessed evidence about the permitted code, symbol, dimension and displayed precision.
3. In the full family interview, require the index patient as respondent in each context, independently of the relative who is the subject. A proxy account needs a separate policy. Preserve the broader representation for other workflows.
4. In the two completed event agreements require event start at or before authorship by instant. Reject unreadable answers and invalid returned browser data before draft export. Preserve the source text verbatim on acceptance. Descriptions, scores, structured identifiers and labels do not authorize clinical inference.
5. Keep the [coding register](../../validation/readiness/clinical/decisions.json) and checks outside the runtime mapping engine. An observed synthetic code is evidence of a test case. The register gives no permission to assign a diagnosis, activate a mapping or distribute terminology.

## Consequences

These checks can withhold legitimate multilingual content, display aliases and numbering. Keep the original for human review. Neither a matching code string nor an accepted translation establishes clinical equivalence. [Independent review](../clinical/review.md) must consider wording, identity, use and timing. Reopen decisions when those change. The project owner's authorization covers the source preview with known limitations. Clinical use, record writes and bundled runtime distribution remain separate decisions.
