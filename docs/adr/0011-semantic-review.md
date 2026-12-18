# ADR 0011 · Discover candidates locally and require review before reuse

**Accepted for Milestone 7 on 2026-12-18.** Scope is synthetic definition review. Clinical authorization, terminology service integration and access to a clinical repository remain outside this decision.

## Context

[Questionnaire.item.code](https://hl7.org/fhir/R4/questionnaire-definitions.html#Questionnaire.item.code) identifies the question. It cannot identify an answer vocabulary or establish what an openEHR author meant by an element. A local `at` identifier has meaning in its [archetype context](https://specifications.openehr.org/releases/AM/Release-2.3.0/Identification.html). A [ConceptMap](https://hl7.org/fhir/R4/conceptmap.html) assertion has a direction and may have additional conditions. See the [dated evidence register](../research/evidence/mapping-standards.tsv). Even a good code match leaves group identity, value existence, time and clinical intent to check.

## Decision

Use the existing R4 and Web Template importers and search a bounded library of supplied Web Templates. A separate catalogue attaches synthetic example concepts and aliases to exact paths and file digests. Keep the question, the target binding and the directional terminology evidence distinct. Record lexical similarity for navigation. Only compatible structures with applicable versioned code evidence can enter the review queue.

A caller supplies a separate digest for the human decisions. Recompute the candidate list from the original inputs before accepting decisions. Require explicit disposition of competing candidates, one target template for the whole form and a complete set of consistent writers. Compile successful selections to the existing [Milestone 3 review rules](../mappings/archetype-reuse.md) and run that checker on the exact originals. Keep the input files, review, report and exported rules together in version control. No reviewed reference creates a clinical record.

```mermaid
flowchart TD
    Q[R4 Questionnaire] --> I[Build canonical indexes]
    W[Local Web Templates] --> I
    I --> D[Compare each question and element]
    C[Versioned catalogue] --> D
    M[Optional R4 ConceptMap] --> D
    D --> E[Evidence and alternatives]
    E --> R[Human review]
    E --> P[Minimized features]
    P --> A[Optional local suggestion provider]
    A --> V[Validate untrusted rankings]
    V --> R
    R --> H[Decisions and independent digest]
    H --> G[Recompute discovery and check all decisions]
    D --> G
    G -->|Missing or conflicting| B[Withhold rule set]
    G -->|Complete| T[Check existing reuse rules]
    T -->|Conflict| B
    T -->|Pass| O[Versioned review references]
```

## Alternatives and consequences

A full text search alone is inexpensive but cannot distinguish identically worded questions about different subjects. A general terminology server would require governed releases, licensing and network access. Reusing the existing scoped checker keeps occurrence and ancestor checks consistent and makes the output usable without a provider. This also limits the export to a single template and the entry shapes that checker recognizes.

A review digest establishes byte identity given a trusted reference. Reviewer authentication, clinical sign-off, entitlement, revocation, audit storage and mandatory version increments across a registry history require external governance. The optional local provider is trusted code with untrusted output. Running arbitrary provider code in process cannot provide isolation. No provider is needed for discovery, review, export or replay.
