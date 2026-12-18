# ADR 0016 · Keep the Norwegian CKM review package separate from conversion

**Adopted 18 December 2026 for the locked local assessment only.** This decision grants no clinical, terminology or distribution authority.

## Problem

[ADR 0015](0015-opt-review.md) identifies individual constraint occurrences in partial R4 drafts. Six drafts lack a narrative. The 36 local answers carry six code strings. Two strings each denote three different displays across the participating dictionaries. Treating all local codes as one vocabulary can change the answer meaning. In chemistry, matching a default to a definition still leaves uncertainty about the instance and even the magnitude.

## Decision

Keep both original policies, their hashes and their diagnostics. The [offline verifier](../../validation/norway/verify_package.py) accepts only the seven reviewed source pins and the matching archive. Reproduce the original evidence before creating separate review copies. Leave all loss, status, strict refusal, approval and behaviour decisions in force.

1. Bind one private dictionary to one scope. Hash the compact UTF-8 JSON array of policy identifier `ckm-review-package/0.1.0`, lowercase source SHA-256, indexed XML pointer of the nearest archetype root, archetype ID and language. Preserve order and non-ASCII characters. Use the lowercase SHA-256 hex as the resource ID and append it to `https://bridge.invalid/CodeSystem/`. Never fetch this identifier. The private file supplies its definition. Version `0.1.0` identifies the review dictionary policy. It conveys no archetype or terminology release.
2. Create a draft, experimental, case-sensitive CodeSystem containing exactly the scoped answers in first-use order. Include their source codes, displays and definitions. Here `complete` describes all concepts defined by **this derived list**. It says nothing about coverage of the original archetype or an external terminology. Keep external assertions unresolved in the private trace. Reject inconsistent labels, missing entries or scope changes. Do not use these systems in clinical data or downstream mappings.
3. Generate inert Bokmål XHTML using text nodes only for source content. Choose `Narrative.status = additional` because the warnings add context from the envelope. Show the tree, multiplicity, options and relevant omissions. The new text has no independent language or clinical approval.
4. Strip the added narrative and the paired coding system and version in a comparison copy. Require the original compact Questionnaire bytes, exact option positions and original losses. Keep the original and new digests separate. This check verifies the exact edits. It establishes no semantic round trip.
5. Keep clinical chemistry out of the FHIR output. Trace all competing occurrences and require the original ordered refusals. Compare matching OET and OPT locations lexically. Record conflicting evidence without selecting a locale, normalizing a value or applying a default. The failed OET schema check remains in force.
6. Repeat base R4 validation with and without loading the local definitions. Require exact outcomes for positive inputs and separate failing controls. Treat unresolved-system information as a failure on a real input. Keep generated resources and full traces outside Git. Only redacted, reproducible metadata can enter the repository.

```mermaid
flowchart TD
    A[Pinned archive and seven OPTs] --> B[Replay both policies and original validation]
    B --> C{Exact evidence match}
    C -->|No| X[Stop before export]
    C -->|Yes| D[Trace chemistry without applying defaults]
    C -->|Yes| E[Check omitted siblings and every warning location]
    E --> F[Create separate review copies and scoped lists]
    F --> G[Compare bytes and validate with local controls]
    D --> H{Match reviewed evidence}
    G --> H
    H -->|No| X
    H -->|Yes| I[Write new private directory and manifest]
```

## Chemistry history clarification · 18 December 2026

The [history investigation](../research/norwegian-chemistry-defaults.md) uses an independent request inventory. Bind its redacted findings to the previous package evidence by hash. Allow only row reordering in the two dependency lists, preserving their original bytes privately. Refuse changed input, unexpected success on a previously unavailable export and changes to selector or annotation evidence. A matching local rule can occur under a different named ancestor. Keep earlier constraints, number-parsing hypotheses and later defaults out of active mappings. Reconsider the block only with versioned steward evidence and separate clinical review.

## Consequences and sources

The reserved domain deliberately has no public resolution. Software needs the exact bundled definitions. Outside the package a validator may emit only an informational message for a missing system. Source revisions require new identifiers and review. We rejected invented external terminology bindings, merged local lists, guessed global URNs, replacing coded answers with strings, and suppressing diagnostics. No Helsenorge policy, production path, clinical engine or external service selects this procedure.

Checked the [pinned R4 4.0.1 package](../../scripts/hl7-validator.lock.json) on 18 December 2026, including the StructureDefinition snapshots and narrative and content-mode code systems. See [Coding.system and version](https://hl7.org/fhir/R4/datatypes-definitions.html#Coding.system), [CodeSystem.url and content](https://hl7.org/fhir/R4/codesystem-definitions.html#CodeSystem.url), [DomainResource.text](https://hl7.org/fhir/R4/domainresource-definitions.html#DomainResource.text), [Narrative](https://hl7.org/fhir/R4/narrative.html), [answer options](https://hl7.org/fhir/R4/questionnaire-definitions.html#Questionnaire.item.answerOption.value_x_) and [RFC 6761 §6.4](https://www.rfc-editor.org/rfc/rfc6761#section-6.4). R4 prefers an authoritative publication address. Private identifiers cannot meet that preference. For openEHR see [the OPT interpretation limits](../mappings/opt-import.md), [OET evidence](../mappings/oet-import.md) and [the exact source comparison](../research/norwegian-ckm.md#clinical-chemistry-safety-review).
