# ADR 0006 — Guarded Web Template normalization and R4 form projection

Status: accepted for the owner-authorized experimental Milestone 2; not a production conformance claim.

Date: 2026-12-18.

## Context

The executed comparison selected Java for the backend. Web Template 2.3 is a useful initial input, but is an implementation projection rather than a complete RM/AOM/OPT representation. The public fixture demonstrates that a value's parent element can have 1..1 occurrences while its value attribute has 0..1 existence. Inferring `Questionnaire.required=true` from that count can change the clinical requirements. Conditional and context fields, per-unit limits and count domains also differ.

## Decision

Normalize a bounded, explicitly documented Web Template 2.3 subset into the existing linked clinical and form canonical contract. Keep source IDs, paths, occurrence counts, decimal constraints, translations and inert source constructs. A separate exporter consumes only the canonical contract and generates base FHIR R4 4.0.1 Questionnaire items. No direct source-to-target converter or expression execution is introduced.

Use a checksum-locked [engineering policy](../../mappings/openehr/web-template-r4.json). It documents the fixed implementation rules; it is neither a clinically approved mapping registry nor an interpreted expression language. The earlier approved-rule selection API remains independent. New rules must be implemented and tested, not inserted as executable text.

Strict mode emits no Questionnaire when any loss or unresolved meaning remains. Web Template incompleteness currently blocks every strict clinical-model conversion. Extended mode can emit a draft marked `experimental`, with review status and a complete node manifest. Unknown envelope fields withhold the Questionnaire while returning a blocked envelope with source evidence; unknown node syntax, unsupported inputs, context and dependent subtrees are retained but excluded from form projection. No constraint is silently treated as optional merely to obtain a successful conversion.

Questions remain `required=false`; source counts are retained separately with an explicit diagnostic. Group presentation counts and repeats are approximations reported as such. Text uses the R4 `text` item type. Quantity unit choices/ranges/precision stay in canonical constraints and reports; the base quantity question does not enforce them. No UCUM system or clinical coding is inferred.

A new conversion-result envelope is separate from the unchanged M1 planning-report schema. Coverage counts projected source nodes, not preserved constraints or verified clinical meaning. Validation remains `not-run` in the conversion result; independent validation evidence is a separate artefact. Replay verification recomputes from original source bytes and compares complete JSON trees. It does not reconstruct an openEHR template or establish semantic equivalence.

## Consequences

The core remains an embeddable Java library using the same seven locked dependencies. Node and .NET callers can invoke the local Java CLI with argument arrays; the canonical DTOs remain shared. No new server, mandatory cloud service, repository importer, renderer or AI provider is needed.

This increment produces reviewable drafts, not production-ready clinical forms. Complete strict conversion requires a richer source model and explicitly validated mappings. SDC profiles, reversible clinical model generation, clinical data conversion and production governance remain later milestones. The narrow boundary is documented in the [mapping guide](../mappings/web-template-r4.md).
