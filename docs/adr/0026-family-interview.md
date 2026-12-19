# 0026 · Keep family-history choices exclusive and tied to one event

**Accepted for local synthetic engineering review on 19 December 2026.** This decision extends [explicit absence](0021-explicit-absence.md), [record transfer](0022-family-history-composition.md) and [independent review](0024-independent-family-review.md). It changes neither the 0.3.0 schema nor the [publisher evidence gate](0025-sdc-publication-evidence.md).

## Problem

One Boolean symptom question and two optional technical markers can be structurally valid as three separate questions. Such a display invites contradictions. Rendering a missing response as false would also invent an answer. The same leaf paths occur for several relatives. Even a valid record can attribute an answer to the wrong person.

## Decision

Offer a separate local [synthetic interview](../mappings/family-interview.md). Keep its fixed roles, dates, execution header, reason and definition outside the generic renderer. The patient is the respondent. Each relative has one exclusive answer group keyed by identity. Starting blank, clearing an answer, and selecting “Details absent” have different effects. Render no imported markup. An edit invalidates the last review, including any pending reply. A new person starts blank even after removal and re-addition.

Use one bounded, versioned request for the CLI, Java library and workbench worker. Resolve only pinned checkout fixtures. Bind a fresh execution copy to a **new** sample. Reuse both existing transfer directions through ClinicalModel and ClinicalSample. Each must reproduce its opposite definition, data, manifest and occurrence context. The UI checks the typed result and original section digests before making the entire evidence bundle available. There is no standalone data download or write operation on this route.

Preserve uploaded definitions for inspection. Exclude the entire marked Questionnaire from generic clinical projection, interactive capture and expression evaluation. The reserved namespace is a refusal signal only. A link ID, caption or URL cannot prove that an upload belongs to the example. Ordinary questions using similar words retain their existing semantics.

## Consequences

The [tests](../mappings/family-interview.md#what-the-evidence-establishes) can distinguish identities, missing collections, local reasons, false and affirmative answers without a clinical equivalence claim. A trusted local worker and unchanged fixtures are prerequisites. Digests do not authenticate a reviewer. Clinical use, an optional group with multiple detail fields and arbitrary incoming records still require separate evidence.

Keep [independently authored records](../research/independent-records.md), [repeated measurements](../research/repeated-details.md) and the [import migration procedure](../specifications/import-migration-review.md) distinct. Neither a successful definition transfer nor this small editor justifies widening the native data readers or reinterpreting 0.1.0 imports.
