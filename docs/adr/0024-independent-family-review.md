# 0024 · Verify the person and event separately from the native history

**Accepted for synthetic engineering review on 19 December 2026.** Extends [0022](0022-family-history-composition.md) and [0023](0023-family-validation-diagnostics.md). No clinical mapping was approved.

## Problem

Two opposite answers use the same relative path and question. Assigning those answers to the wrong people can produce exactly the bytes of another valid history. A second ambiguity concerns the reason for missing data. The local label “withheld” does not identify who declined or why information is unavailable. The independently authored R4 activity questionnaire also has no readable summary. Its author supplied neither a canonical URL nor a rule for comparing versions.

## Decision

1. Keep the independently verified model, ordered sample, occurrence context and execution binding mandatory. Compare complete records and linked responses in both directions against [separately constructed expectations](../../validation/authoring/family_fixtures.py). Compare intact reordered groups by subject and event as well as checking the expected order for each transfer.
2. Keep the two true-only markers private to the explicit absence policy. [Standard absence mechanisms](../research/family-absence-standards.md) have different scopes and preconditions. Require a clinical definition and a reviewed reversible rule before any substitution.
3. Offer `scoped-narrative/1.0.0` solely for a review copy of the tested independent English activity draft. Check the input with the existing companion, derive the text from the constrained item tree, join the new pair again and compare the full intermediate model. Preserve existing text by refusing to overwrite it. Report the two SDC profile errors separately. Leave publisher metadata to the author.
4. Validate the structured data and the visible prose separately. Use an independent reading key, real browser layout and deliberately misleading controls. Keep base R4, explicit profile validation, bridge checks and clinical review distinct.

## Consequences

A recipient who loses the verified context cannot recover relative identity from the native file, order or narrative alone. Replacing all trusted inputs together defeats a consistency check. No digest authenticates a reviewer. Rendered text cannot establish the underlying condition or the identity of a relative. A successful [engineering review](../research/independent-family-review.md) authorizes neither clinical reuse nor writing to a repository. This decision leaves the 0.3.0 contracts, previous evidence and original fixtures unchanged.
