# Missing context in self-registration and SYSVAK

**Review result · 18 December 2026.** The two private Bokmål copies now show the constraints behind 18 missing-sibling warnings. Seven additional group notes account for 13 other omitted elements. The 29 original questions and their answer options are unchanged. **Clinical use and data conversion remain blocked.** A note can explain a restriction. It cannot supply the missing clinical data.

The [redacted evidence](../../validation/norway/context-evidence.json) records the comparison. See [ADR 0017](../adr/0017-ckm-question-context.md) for the decision, [local replay](../../validation/norway/README.md#review-question-context-privately) for the private outputs and [the earlier package](norwegian-ckm.md#private-r4-review-copies) for the original losses. This is an inspection of two Norwegian CKM drafts. It makes no Helsenorge, notification service or registry integration claim.

## Sources and scope

The national subdomain is `1078.66.3` in the [pinned CKM REST v1 snapshot](../../validation/norway/sources.json). Both entries have status `DRAFT`. The dates below are catalogue modification dates. We inspected the [locked mirror](https://github.com/Arketyper-no/ckm/tree/9750bd16075543bd12827b8ec79c1a171deebe78) authoring files and separate asset-specific OPT downloads. We verified SHA-256, template UUID, root, revision references and language evidence. The OET links identify the indexed exports. See the [template index](../../validation/norway/templates.tsv) and [schema results](../../validation/norway/validation.json).

| Source | Self-registration | SYSVAK |
|---|---|---|
| CKM identifier and asset | 1078.60.859 · 4 | 1078.60.900 · 1 |
| Modified | 31 March 2020 | 23 February 2021 |
| Source references | [OET](https://arketyper.no/ckm/rest/v1/templates/1078.60.859/oet?asset-version=4) · [OPT](https://arketyper.no/ckm/rest/v1/templates/1078.60.859/opt?asset-version=4) | [OET](https://arketyper.no/ckm/rest/v1/templates/1078.60.900/oet?asset-version=1) · [OPT](https://arketyper.no/ckm/rest/v1/templates/1078.60.900/opt?asset-version=1) |
| ELEMENTs / projected questions | 46 / 18 | 14 / 11 |
| Omitted beside a question in a required collection | 17 | 1 |
| Other omitted elements sharing an enclosing collection | 5 | 0 |
| Omitted in separate branches | 6 | 2 |
| Question notes / group notes | 17 / 6 | 1 / 1 |
| Unresolved archetype slots | 18 | 5 |

Both OPTs passed the existing XML and EHRbase SDK checks. Both OETs failed the available OET 1.0.1 schema. The [authoring diagnostic](../../validation/norway/context_authoring.py) tests literal agreement on these pinned inputs only. All 18 sibling restrictions have authoring text constraints, with no included-type hint there. All four single text literals and all 15 ordered external entries, including dictionary text, agree with the corresponding operational restrictions. The OPT provides the typed constraints.

Six of the 18 comparisons include all fixed names in the selector, five in self-registration and one in SYSVAK. Twelve self-registration selectors omit a higher name. Two of those also omit the immediate parent name. Separate declarations corroborate the names but cannot make those selectors safe clinical instance keys. The ten self-registration annotations form five duplicate pairs matching five OPT annotations. None addresses an affected question or its omitted element directly. No annotation supplied a value.

## Self-registration

The 18 choices have 36 answer options. Fifteen questions repeat wording. Keeping the complete projected group route distinguishes the 18 labels in this snapshot. Review links are bound to the particular OPT and XML occurrence. Group text, a bare clinical path or a code alone is insufficient to find the intended group in patient data.

| Location in the pinned OPT | What was missing | How to interpret it |
|---|---|---|
| 17 adjacent elements | 13 external-code restrictions with one entry each and 4 single text restrictions | Each element is required within its containing structure. Its value can be absent. Two fixed texts match the group title literally. Never derive a value from that title. |
| `opt-31` | `opt-32` and `opt-40` share an optional collection with `opt-35` and the branches containing ten further questions | The sole question without a direct warning still has surrounding context. Neither the omitted code nor date-time supplies an answer or event time. |
| `opt-174` | `opt-175` has one occurrence if the optional collection exists | Five questions share this broader context. The element has no global presence requirement. |
| `opt-235`, `opt-259` | `opt-236` and `opt-260` are omitted alongside branches containing `opt-243` and `opt-267` | Both code constraints need their original scope. Each also shares a literal system/code pair with `opt-32`. |
| `opt-270` | In this optional repeating branch, `opt-271` is locally required. `opt-274` and `opt-278` are optional | Keep all three separate from the direct sibling of `opt-267`. Shared code text does not identify a repetition. |
| Root content | Three omitted entries contain `opt-13`, `opt-22` and `opt-165` | Inspect duration, external options and ordinal constraints independently. The notes do not reproduce the excluded branches or implement scoring. |

### External assertions on answers

The [binding audit](../../validation/norway/context_bindings.py) distinguishes *allowed values on omitted elements* from *external assertions on the answers of projected questions*. Those are separate relationships. We compared each question and option with the earlier trace by exact scope, source pointer, link and one-based option position.

| Self-registration questions | External answer assertion | No external answer assertion |
|---|---:|---:|
| Omitted required sibling | 16 | 1 |
| No omitted required sibling | 1 | 0 |

The 34 bound option occurrences reference eight of 13 binding entries across three of the four answer scopes. They refer to one system and four distinct target pairs. No explicit target version appears. Two local codes each have differing targets depending on scope and also occur without a binding elsewhere. Two target pairs each have different local definitions despite matching displays. This establishes the need for review. It proves neither equivalence nor a clinical contradiction. Zero mappings were approved. Local dictionary identifiers are confined to the review package.

## SYSVAK

All 11 questions come from the description of the optional ACTION `opt-9`. Seven sit under repeating group `opt-40`. Keep `opt-47` together with `opt-50` in the **same occurrence** of `opt-46`. The omitted element has two allowed external codes. Neither was selected. The two projected Boolean answers may remain absent. Only question `opt-38` itself repeats. The integer projection at `opt-60` carries a domain warning.

The [ACTION trace](../../validation/norway/context_action.py) keeps the two alternatives in the single required transition attribute separate. Alternative `opt-10` has current state `opt-11` and optional step `opt-13`. Alternative `opt-17` has state `opt-18` and optional step `opt-20`. No transition was selected. There is no explicit ACTION time constraint in the inspected definition. That absence cannot provide a timestamp or waive the RM requirement.

The two other withheld elements are `opt-30` in a separate description branch, which permits text or an identifier, and `opt-63` in the optional protocol, which permits an identifier. Both can repeat. No response attests to administration, registration, timing or transmission.

## Language and rights

Both operational documents declare `nb`. Only SYSVAK declares an original language in the examined metadata. The [language and rights check](../../validation/norway/context_rights.py) found no marked or blank labels among 144 and 99 local entries and 21 and two external-pair entries, respectively. All 23 external-pair entries lack descriptions. The check examines explicit fields and placeholder patterns only. Wording, translation accuracy and terminology versions still require independent review.

The two self-registration files carry matching indications of CC BY-SA 4.0 in the template licence field. Neither SYSVAK file supplies that field. We found no separate terminology licence in the metadata and dictionary fields checked. These observations grant no rights to individual instruments, translations, terminology or derivatives. Retain attribution and follow the [model rights assessment](../security/model-rights.md). No distribution rights were cleared.

## What validation proves

The offline HL7 Validator 7.0.10 using FHIR 4.0.1 accepted the two exact context copies and the four original private CodeSystems individually, then both copies with those systems loaded. There were no errors or warnings on the positive cases. The earlier 42 warnings remain recorded against the original forms. Network access and the external terminology service were disabled for validation.

The five existing controls cover a duplicate link, an empty group, a bad code, a bad display and an unresolved system. The six new controls use invented data. The validator rejected a display carrying a required flag, a read-only flag, an initial answer, a code or a child. It **accepted a syntactically valid note moved to the wrong question**. The bridge rejected all six because it also checks the exact expected placement and content. None of these checks establishes clinical validity, SDC behaviour or a semantic round trip.

## What must be settled before a data mapping

1. Ask the model steward to verify the named branches, missing selector context, optional and repeated structures and how an absent value or explicit null should be handled. Confirm what must be collected separately.
2. Verify the exact external systems, releases, intended equivalence and rights with terminology and instrument owners. Review the Bokmål text in the context of each full branch.
3. For SYSVAK, obtain the intended transition, step, timing, protocol and repetition identity from an approved workflow. Require separate validation against the selected OPT before considering clinical use.

No owner decision on guessed values is needed. Chemistry remains [separately blocked](norwegian-chemistry-defaults.md).
