# ADR 0017 · Show omitted context without creating answers

**Adopted 18 December 2026 for the two pinned Norwegian CKM drafts.** This decision covers a local review tool. It grants no clinical, distribution or production approval.

## Problem

In [the first private copies](0016-ckm-review-package.md), a warning says a neighbouring element is missing. Reviewers need to see which restriction belongs at that location and which other information was omitted from the branch. A single permitted value can be absent. Several clinical paths and question texts repeat. A collection, an element and its value each have different presence rules. In SYSVAK two alternative transitions belong to one action.

## Decision

Keep [opt-review](0015-opt-review.md), its outputs, the earlier dictionary package and every recorded loss intact. A separate, opt-in [offline replay](../../validation/norway/verify_context.py) produces two private review copies and two static Bokmål pages. Require the previous manifest and every file hash, the archive members, OPT pins, asset and language checks and the exact question links before use.

- Inside a particular XML collection, place one non-answerable note immediately before a question with a co-required omitted sibling. Retain the containing collection limits, owner occurrences and value existence separately in the private trace.
- At the beginning of the nearest visible group, distinguish context omitted from a shared collection from a separate, unprojected branch. Grouping records the location for inspection. It grants no clinical dependency, answer rule or instance mapping.
- Use an R4 `display` item with only `type`, `linkId` and `text`. Derive `ctx-` plus the first 32 lowercase SHA-256 hex digits from the compact UTF-8 JSON array of policy `ckm-context-review/0.1.0`, source OPT SHA-256, containing group link, following question link or null, and ordered owner XML pointers. Reject collisions, altered adjacency or missing notes.
- Put dictionary wording in plain text with its uncertainty. Keep exact constraints, unverified target references and the source names in the private evidence. No new answer options, external URI, inferred code, language translation, default, hidden item, calculation or action state. A display item creates no response or storage key.
- Rebuild the additional XHTML narrative safely. Verify it against the item tree. Remove exactly the permitted display items from a comparison copy, restore the previous narrative and require byte equality with the pinned compact JSON. This proves edit scope only.
- Keep the full review outside Git. The screen and print versions escape all source content and have no controls, scripts, external resources or network dependencies. Treat them as review material subject to the source rights.

```mermaid
flowchart TD
  P[Pinned OET and OPT plus prior private package] --> V{Verify bytes, identity and occurrence links}
  V -->|Fail| X[Stop without export]
  V -->|Pass| C[Separate sibling, collection and branch context]
  C --> T[Inspect authoring, terminology, language and ACTION evidence]
  T --> D[Add scoped display notes to separate drafts]
  D --> R[Check unchanged questions, scope, narrative and placement]
  R --> H[Run offline R4 validator with synthetic controls]
  H --> E{Evidence matches reviewed hashes}
  E -->|No| X
  E -->|Yes| F[Private review pages and files]
  F --> M[Steward and clinical review]
```

## Consequences and alternatives

A clinician can inspect omitted information in context. A renderer can suppress a display or lose its position. The [misplacement experiment](../research/norwegian-question-context.md#what-validation-proves) demonstrates why schema and terminology validation alone are insufficient. Automatically filling singleton values could fabricate clinical data. Treating a repeat as one global group could attach information to the wrong instance. Creating new editable fields would require a reviewed data contract, null policy, terminology and workflow decisions. No change to the workbench, clinical conversion engine or Helsenorge profile follows.

## References

Checked [FHIR R4 Questionnaire.item](https://hl7.org/fhir/R4/questionnaire-definitions.html#Questionnaire.item), [item types](https://hl7.org/fhir/R4/codesystem-item-type.html), [QuestionnaireResponse.item](https://hl7.org/fhir/R4/questionnaireresponse-definitions.html#QuestionnaireResponse.item) and [narrative](https://hl7.org/fhir/R4/narrative.html) against the [4.0.1 package](../../scripts/hl7-validator.lock.json). The relevant invariants are que-1, que-2, que-3, que-6, que-8 and que-9. See [AM 2.3.0 AOM 1.4](https://specifications.openehr.org/releases/AM/Release-2.3.0/AOM1.4.html), [RM 1.1.0 data structures](https://specifications.openehr.org/releases/RM/Release-1.1.0/data_structures.html), [ACTION and ISM_TRANSITION](https://specifications.openehr.org/releases/RM/Release-1.1.0/ehr.html) and the [openEHR source register](../research/evidence/openehr-sources.tsv). The OET comparison remains a literal inspection of two schema-refused documents.
