# ADR 0002 — Fail explicitly and separate equivalence dimensions

Status: **Accepted for Milestone 1 following owner approval to proceed.** See [ADR 0005](0005-milestone1-java-contract-core.md) for the executed stack decision and current implementation boundary.

Proposal: each conversion produces per-construct classifications, version locks, source and target identities, validation tool evidence, manual decisions and loss reports. Strict mode rejects any relevant unsupported meaning or constraint. Extended mode names required extensions/manifests and execution requirements. Semantic mode proposes candidates but requires clinical approval where ambiguous. Reconstruction mode reports only what reconstruction proves.

Coverage: structural coverage and clinically verified semantic coverage have independent denominators. A source-preserved construct is not an exactly mapped construct. Invalid or unvalidated output cannot be presented as standards-conformant.

All AI-generated clinical mappings require human approval, including suggestions that appear unambiguous. Model confidence cannot grant approval.

Alternatives rejected: silent string coercion, guessed clinical context, conflating schema validity with clinical correctness, and counting restored source bytes as a successful semantic round trip.

Validation: source and target syntax/schema, standard/profile constraints, mapping preconditions, model-specific instance constraints and behavioural/clinical evidence remain separate results. An unavailable validator produces an explicit blocker. Tests must include independently authored models as well as generated models.
