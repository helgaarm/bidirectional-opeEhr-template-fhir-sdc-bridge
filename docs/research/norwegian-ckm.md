# Norwegian openEHR variants from Arketyper.no

**Snapshot of 18 December 2026 UTC.** [Norway's CKM](https://arketyper.no/ckm/) lists **250 published archetypes in the national collection with a Bokmål term table**. Of these, 15 have Bokmål as the original language and 235 have English as the original. The one Nynorsk table found is incomplete. The 75 mirrored templates are drafts or under team review.

Use the [archetype index](../../validation/norway/archetypes.tsv) with `scope=national` and `status=PUBLISHED` for this selection. The [template index](../../validation/norway/templates.tsv) keeps OETs separate. The `ckmExport` column links to a specific public CKM asset. [Local review instructions](../../validation/norway/README.md) explain how to retrieve exact bytes and inspect a term table privately.

**Conversion follow-up.** The [opt-in review](#opt-in-review-results) produces six partial R4 drafts from seven selected Bokmål operational templates. The chemistry template remains blocked. These drafts are for structural inspection only.

## Examples to start with

All rows below are in the national subdomain with CKM status `PUBLISHED`. Links download the ADL 1.4 source. Term counts include group names, technical terms and answers. They do not measure the number of questions or clinical coverage.

| Concept and source | Revision | Original | Bokmål terms | Suspected untranslated labels |
|---|---|---|---:|---:|
| [Blood pressure](https://arketyper.no/ckm/rest/v1/archetypes/1078.36.2165/adl?asset-version=3) | 2.0.2 | en | 60 | 2 |
| [Temperature](https://arketyper.no/ckm/rest/v1/archetypes/1078.36.1855/adl?asset-version=5) | 2.1.0 | en | 35 | 3 |
| [Body weight](https://arketyper.no/ckm/rest/v1/archetypes/1078.36.2273/adl?asset-version=2) | 2.0.1 | en | 18 | 0 |
| [Height or length](https://arketyper.no/ckm/rest/v1/archetypes/1078.36.2274/adl?asset-version=2) | 2.0.1 | en | 15 | 0 |
| [BMI](https://arketyper.no/ckm/rest/v1/archetypes/1078.36.2276/adl?asset-version=2) | 2.0.1 | en | 15 | 1 |
| [Medication screening](https://arketyper.no/ckm/rest/v1/archetypes/1078.36.2379/adl?asset-version=14) | 1.0.1 | en | 23 | 1 |
| [Adverse reaction risk](https://arketyper.no/ckm/rest/v1/archetypes/1078.36.3076/adl?asset-version=1) | 2.0.0 | en | 30 | 0 |
| [Family history](https://arketyper.no/ckm/rest/v1/archetypes/1078.36.3136/adl?asset-version=1) | 2.0.0 | en | 40 | 0 |
| [Norwegian encounter details](https://arketyper.no/ckm/rest/v1/archetypes/1078.36.3331/adl?asset-version=9) | 1.0.0 | en | 14 | 0 |
| [SYSVAK vaccination details](https://arketyper.no/ckm/rest/v1/archetypes/1078.36.2445/adl?asset-version=4) | 1.0.0 | nb | 12 | 0 |
| [Norwegian laboratory result supplement](https://arketyper.no/ckm/rest/v1/archetypes/1078.36.3379/adl?asset-version=3) | 1.0.0 | nb | 3 | 0 |

## What counts as a Norwegian variant

The [governance description](https://openehr.atlassian.net/wiki/spaces/KLIM/pages/595427358) (revision 6, 1 July 2026) describes openEHR Norway and NRUA's review process. The [translation guidance](https://openehr.atlassian.net/wiki/spaces/KLIM/pages/595427398) (revision 11, 23 June 2026) supports international reuse, Bokmål translations and Norwegian originals for national needs. [Version guidance](https://openehr.atlassian.net/wiki/spaces/KLIM/pages/595427363) (revision 15, 25 June 2026) includes adding a language as a patch change. Keep the full revision and CKM asset number beside the archetype ID.

- The national selection is based on [Nasjonale ressurser](https://arketyper.no/ckm/rest/v1/subdomains/1078.66.3), matched to the mirror's `local` folder. The `remote` folder contains 93 international records, 35 with Bokmål terms. One remote entry has published status. Counting by language or publication alone would mix the collections.
- Across 349 national ADL files we found 317 `nb`, one `nn` and one `no` dictionary. These sets overlap. The generic `no` table occurs in a draft. No fallback between the three tags is applied.
- Among 250 published national files, 249 Bokmål dictionaries have the same keys as the original. We counted 7,241 Bokmål labels. Of these, 173 across 32 archetypes have a leading star and trailing language in parentheses. This heuristic can miss untranslated terms. Even when keys match, 2,104 Bokmål descriptions are blank. Review each label, description, binding and intended clinical context before reuse.
- [Self-reported data, asset 8](https://arketyper.no/ckm/rest/v1/archetypes/1078.36.2798/adl?asset-version=8) contains seven English terms, five Bokmål and seven Nynorsk entries. Six Nynorsk labels have English placeholder markers and the remaining label equals the English text. The [Nynorsk metadata request](https://arketyper.no/ckm/rest/v1/archetypes/1078.36.2798?asset-version=8&language=nn) returns a marked English title. Do not claim a reviewed Nynorsk version.
- A shared identifier may select different revisions. The Norwegian [range-of-motion source](https://arketyper.no/ckm/rest/v1/archetypes/1078.36.3103/adl?asset-version=4) is 1.0.0. The earlier [international sample](norwegian-modelling.md) is 1.0.2. Both have 47 Bokmål terms. One national specialisation, `CLUSTER.imaging_exam-abnormality-adnexal_mass.v0`, references a parent absent from the archive. Retain that unresolved reference.

The national review adds no Helsenorge requirements. Structor, Refero, Skjema and the Helsenorge profile stay specific to that service. A CKM term is a modeller's label. Using it as patient-facing text requires separate language and clinical review.

## Template compatibility

The 75 OETs include 69 drafts and six under team review. Only 39 contain an explicit `original_language` value in template description metadata, all `nb`. All 75 failed the [pinned OET 1.0.1 schema](../mappings/oet-import.md) and were refused by the reader. The blood pressure export includes an unexpected `concept_name` attribute and `integrity_checks` element and lacks the expected `misuse` element. These are compatibility findings for this schema. No fields were stripped.

Of 310 OET integrity declarations, 156 matched the current model's declared MD5-CAM value, 71 differed, and 83 referenced an absent archetype ID. This compares source declarations only. SHA-256 identifies the actual files. The [eight older versions](../../validation/norway/history.tsv) show why selecting the latest file by name can lose meaning.

| Draft OET | Same declared CAM among available earlier assets | Bokmål operational export |
|---|---|---|
| [Blood pressure](https://arketyper.no/ckm/rest/v1/templates/1078.60.848/oet?asset-version=1) | 2.0.1 | [OPT](https://arketyper.no/ckm/rest/v1/templates/1078.60.848/opt?asset-version=1) |
| [Temperature](https://arketyper.no/ckm/rest/v1/templates/1078.60.824/oet?asset-version=2) | Both 2.0.0 and 2.0.1, different bytes | [OPT](https://arketyper.no/ckm/rest/v1/templates/1078.60.824/opt?asset-version=2) |
| [Weight](https://arketyper.no/ckm/rest/v1/templates/1078.60.865/oet?asset-version=2) | 2.0.0 | [OPT](https://arketyper.no/ckm/rest/v1/templates/1078.60.865/opt?asset-version=2) |
| [Height](https://arketyper.no/ckm/rest/v1/templates/1078.60.868/oet?asset-version=1) | 2.0.0 | [OPT](https://arketyper.no/ckm/rest/v1/templates/1078.60.868/opt?asset-version=1) |

### Operational templates and R4

We also checked the [self-registration](https://arketyper.no/ckm/rest/v1/templates/1078.60.859/opt?asset-version=4), [SYSVAK](https://arketyper.no/ckm/rest/v1/templates/1078.60.900/opt?asset-version=1) and [clinical chemistry](https://arketyper.no/ckm/rest/v1/templates/1078.60.678/opt?asset-version=2) drafts. All seven OPTs declare `nb`. Their template UUIDs and root archetype IDs match the OETs. They passed the pinned ITS-XML 1.0.2 schema, XMLBeans validation and EHRbase SDK parsing to Web Template 2.3. This does not prove authoring-source equivalence or data validity.

The [actual conversion checks](../../validation/norway/validation.json) used extended mode, R4 4.0.1 and explicit `nb`. Six produced no Questionnaire. The vital signs have OBSERVATION roots, outside the supported COMPOSITION projection. The self-registration template produced an experimental draft with seven groups and two choices. Only **13 of 291 clinical nodes projected**. The other 278 remained metadata. The report includes 778 loss entries. HL7 Validator 7.0.10 found zero errors and five warnings, including one missing narrative warning. Both negative controls triggered the expected errors. Terminology service access was disabled. There is no semantic equivalence, SDC profile or clinical use claim.

### Opt-in review results

On 18 December 2026 we compared [the original results](../../validation/norway/validation.json) with the [review run](../../validation/norway/review.json) on the same seven versioned exports. The default policy reproduced the six refusals and one partial draft. Under [opt-review 0.1.0](../adr/0015-opt-review.md), strict mode withheld all seven targets. Extended mode recovered **five additional drafts**. All six are partial. Each question is optional because the value can be absent, even where its ELEMENT must exist.

| CKM template and asset | Groups | Questions before → after | Contributing nodes / total | Metadata only | Loss entries |
|---|---:|---:|---:|---:|---:|
| Blood pressure 1078.60.848 v1 | 2 | 0 → 2 | 6 / 18 | 12 | 56 |
| Temperature 1078.60.824 v2 | 2 | 0 → 1 | 4 / 17 | 13 | 46 |
| Weight 1078.60.865 v2 | 2 | 0 → 1 | 4 / 14 | 10 | 41 |
| Height 1078.60.868 v1 | 2 | 0 → 1 | 4 / 14 | 10 | 41 |
| SYSVAK 1078.60.900 v1 | 5 | 0 → 11 | 27 / 67 | 40 | 151 |
| Self-registration 1078.60.859 v4 | 25 | 2 → 18 | 79 / 291 | 212 | 687 |
| Clinical chemistry 1078.60.678 v2 | 0 | Blocked both times | 0 / 407 | 407 | 642 |

The counts cover 34 questions and 38 groups. Multiple diagnostics can apply to one object. No clinical equivalence was assessed. Repeating events, exact occurrence limits, null handling, context and behaviour need separate decisions before reuse.

**Vital signs.** Each standalone OBSERVATION has an optional repeating EVENT. The graph retains both blood pressure quantities with `mm[Hg]`, the temperature with `Cel`, weight options `kg` and `g`, and height with `cm`. Both pressure intervals include 0 and exclude 1000 with precision 0. Temperature includes 0 and excludes 100 with precision 1. Weight and height omit precision. R4 quantity questions do not enforce these constraints. The pressure OPT contains four version-qualified terminology assertions. Three occur on projected nodes. We preserved the stated version `2003` separately and verified no correspondence to a modern edition.

**SYSVAK.** Only the ACTION description contributes questions. Eight text, two Boolean and one integer item survive. The `opt-50` question lacks the co-required external-code owner `opt-47`. The review omits the protocol, two transition alternatives and clinical workflow. A response cannot establish administration, registration, timing or submission.

**Self-registration.** All 13 previously contributing nodes remain traceable. One new choice comes from an ELEMENT with a constrained name. Fifteen come from two colliding sets of ten and five named CLUSTERs. They still share storage paths. The review links use source bytes and XML positions. Of 42 fixed names, 26 supply form labels. The original dictionaries remain on clinical nodes. All 36 answer options carry their archetype scopes in the accompanying graph. Identical local codes in different archetypes can have different displays.

Only 18 of 46 ELEMENTs supply questions. Of the 28 withheld, 19 have external code sets, six have constrained text, and one each has a duration, date-time or ordinal constraint. **Seventeen of the 18 choices have a missing sibling owner** with mandatory existence and positive occurrences. Its value can be optional. Check `OPT_OMITTED_SIBLING_OWNER` for each affected question. The draft cannot stand alone as a screening instrument.

**Clinical chemistry.** The specialized root `at0000.1`, two laboratory OBSERVATION occurrences at one path and template differential constraints prevent projection. The independent snapshot trace matched 13 literal name conditions to eight candidate locations. Seven selectors share one bare path with nine possible owners without name tests. The remaining path matches two. The [trace](../../validation/norway/review.json) records one candidate per path after the name tests and applies none of the five quantity, two proportion or one date-time defaults. All five quantity constraints lack explicit unit lists. A unit in a default does not establish an allowed domain. Review specialization, effective constraints and the intended use of defaults before considering a mapping.

**Validation.** The [XML comparison](../../validation/norway/review_items.py) independently reconstructed the expected form hierarchy, links, labels, scoped options and quantity domains from these pinned sources. [HL7 Validator 7.0.10](../../scripts/hl7-validator.lock.json) examined each exact R4 4.0.1 Questionnaire. There were **zero errors and 42 warnings**, six for missing narrative and 36 `TERMINOLOGY_TX_SYSTEM_NO_CODE` warnings on local answer options. No code system URI was invented. The duplicate link and empty group controls failed with `que-2` and `que-1` respectively. These checks cover base structure with HTTP and the terminology server disabled. SDC conformance, clinical interpretation, Norwegian language quality and data round trips remain unverified. Follow the [offline procedure](../../validation/norway/README.md#replay-the-opt-review) for the private envelopes.

### Clinical chemistry safety review

**Keep 1078.60.678 asset 2 blocked.** Two defaults could differ by a factor of ten. We compared the [national OET mirror member](../../validation/norway/templates.tsv) identified by the [asset 2 OET record](https://arketyper.no/ckm/rest/v1/templates/1078.60.678/oet?asset-version=2) with the [asset 2 OPT](https://arketyper.no/ckm/rest/v1/templates/1078.60.678/opt?asset-version=2). We checked the archive hash, individual file hashes, template UUID and root. The OET still fails the available schema. Its declared original language is absent. The OPT declares Bokmål. Neither fact establishes a numeric locale.

The [authoring check](../../validation/norway/chemistry_oet.py) compares the roles, declared archetypes, fixed names and rule paths literally, including the named sibling and clone order. Each of the eight OET defaults has one OPT differential at a matching location. Seven have explicit type hints in the OET. Numbering follows the OPT constraint attributes in document order. The results below give the candidate ELEMENT and value nodes in that exact OPT.

| Ordinal | Candidate nodes | Type | Comparison and remaining risk |
|---|---|---|---|
| 1 | opt-79 → opt-80 | Quantity | Magnitude and unit text agree. Allowed units remain unspecified. |
| **2** | **opt-94 → opt-95** | Quantity | **The OPT has the OET digits without the comma.** |
| 3 | opt-128 → opt-129 | Proportion | Percentage token agrees with the numerator only. |
| 4 | opt-143 → opt-144 | Proportion | Same limitation. Neither result constrains a proportion subtype. |
| 5 | opt-179 → opt-180 | Quantity | Magnitude and unit text agree. Allowed units remain unspecified. |
| **6** | **opt-194 → opt-195** | Quantity | **The OPT has the OET digits without the comma.** |
| 7 | opt-270 → opt-271 | Date-time | Text agrees. The field belongs to a repeating specimen cluster. Another possible occurrence lacks a fixed ancestor name. |
| 8 | opt-360 → opt-361 | Quantity | Magnitude and unit text agree. Allowed units remain unspecified. |

For 2 and 6 the OET token has one digit after a comma. Exact decimal arithmetic gives an OPT magnitude **ten times** the OET magnitude **if** the comma marks a decimal place. Neither intent nor the cause of the discrepancy is established. All five quantity suffixes agree with the OPT default units, but no candidate quantity lists allowed units or bounds. No value was selected, corrected or applied.

The [occurrence check](../../validation/norway/chemistry.py) accounts for 407 objects on 145 distinct paths. Of these objects, 393 share a path with another object. The specialized root `at0000.1` has a different label from `at0000`. Only one of five dependency IDs has a corresponding declared integrity digest in the archive. Parent constraints and specialization remain unverified.

The two OBSERVATION occurrences share a path. The unnamed `opt-11` allows 0..* occurrences and the named `opt-259` allows 0..1. Each has separate event data, state and protocol. The `events` attribute can be absent. When present its collection count is 1..*, while the EVENT object permits 0..*. For ordinal 7 the name test matches `opt-270` exactly. The missing name restriction on the other branch leaves `opt-22` possible in instance data. Neither identifies event time. The trace covers both specimen dates and all nine result owners, including the two constrained text answers without defaults. Required ELEMENTs `opt-15` and `opt-263` in the respective data trees allow absent values.

**[History of defaults 2 and 6](norwegian-chemistry-defaults.md).** The earlier revision gives a different integer without a unit for 2. Its closest local match for 6 is rule 4 under a different named ancestor. The versioned CKM dependency lists add evidence beyond the archive, including five matching identifiers and declared digests for asset 2. The specialization parent remains unresolved. A parser that permits digit grouping can reproduce the pattern. We cannot establish which exporter or settings produced these files.

**Evidence needed to reconsider conversion.** Obtain a reconciled, versioned source pair or a documented decision from the responsible model steward on the two magnitudes and intended default behaviour. Establish effective specialization, unit and proportion domains, repeated result identity and timing with qualified clinical review. A matching literal path alone cannot answer these questions. Keep every default and all chemistry questions withheld until re-evaluation.

### Private R4 review copies

A [separate follow-up](norwegian-question-context.md) shows the missing context for self-registration and SYSVAK in private Bokmål pages. The original six copies, validator results and loss reports below remain unchanged.

On 18 December 2026 the [private package replay](../../validation/norway/README.md#verify-the-private-review-package) matched all original hashes. It generated six separate partial drafts and four local CodeSystems. There is no change to either converter policy. See [ADR 0016](../adr/0016-ckm-review-package.md) for identity and scope. The [redacted evidence](../../validation/norway/package-evidence.json) contains file hashes, affected question IDs, comparison flags and independent validator outcomes.

| Check on the same six drafts | Original opt-review | Private copies |
|---|---:|---:|
| Groups / questions | 38 / 34 | 38 / 34 |
| Missing narrative warnings | 6 | 0 |
| Missing answer coding system warnings | 36 | 0 |
| Base R4 errors | 0 | 0 |
| Clinical equivalence | Unassessed | Unassessed |

- **Narratives.** Each draft has a Bokmål review warning, the tree and answer choices, mandatory or optional status, repetition and applicable cautions about the source. Each list includes the source displays and definitions. Clinical wording needs independent approval.
- **Local answers.** Self-registration uses 36 options, six distinct code strings and ten scoped concepts across four dictionaries. Two strings each have three different displays. The package supplies one private, versioned list per contributing archetype occurrence. All 34 option occurrences with external assertions retain unresolved source pointers. No approved external or national terminology mapping follows.
- **Missing context.** The [sibling comparison](../../validation/norway/owner_context.py) found 13 omitted external-code owners and four omitted constrained-text owners beside 17 self-registration questions. The affected SYSVAK question has a sibling with two external options. All 18 owners are required in their respective structures, with optional values. Private traces include dictionary pointers for all 15 external code occurrences. No value or default was populated.
- **Independent validation.** HL7 Validator 7.0.10 checked the six exact R4 4.0.1 copies and four CodeSystems individually, then all six copies with just the four derived systems loaded locally. The only message for each positive case was the validator's success information. The duplicate link, empty group, invalid code and incorrect display controls each produced the expected error. An absent dictionary produced only `UNKNOWN_CODESYSTEM` information. The verifier rejects it on any positive case. HTTP and the external terminology server were disabled throughout. A clean R4 check cannot establish SDC behaviour, clinical equivalence, external terminology validity or rights.

## Sources, reproducibility and limits

On 18 December we used the public [CKM REST API 1.8.0](https://arketyper.no/ckm/rest/v1/openapi.json) with JSON responses, offset 0 and size 1,000. The [archetype](https://arketyper.no/ckm/rest/v1/archetypes?offset=0&size=1000) and [template](https://arketyper.no/ckm/rest/v1/templates?offset=0&size=1000) totals were 746 and 373. The API defaults exclude rejected and deprecated resources. We separated 304 and 298 records marked `INITIAL` respectively. The remaining 442 and 75 identifiers matched the [Arketyper-no archive](https://github.com/Arketyper-no/ckm/tree/9750bd16075543bd12827b8ec79c1a171deebe78). The [38 source pins](../../validation/norway/sources.json) cover the archive, API evidence and selected versioned exports. The audit processed clinical models only.

For 441 ADLs we matched the model ID, revision and build UID. One remote record lacks both version fields. We joined OETs by template UUID and verified all 20 build UIDs exposed in the REST list. Ten direct ADL and five direct OET downloads matched the archive bytes. Other catalogue matches do not establish byte equality. No claim of complete historical, private or future holdings.

[Archie 3.13.0 results](../../validation/norway/archie.json) reproduced language and term checks for all 349 national files after removing one leading UTF-8 byte-order mark in the parser view only. There were 61 warnings across 55 files. Raw parsing rejected all 442 files. One remote file still failed after removing the marker. The unchanged bridge ADL reader refused all 442 in both passes. Indexing and retrieving source variants is supported independently of model conversion.

**Rights remain open.** Of the 250 published national ADLs, 216 declare CC BY-SA 4.0 and 33 declare 3.0. One has no observed grant. Licences, external terminology and instrument rights need separate review. Follow [Norway's modelling guide](https://openehr.atlassian.net/wiki/spaces/KLIM/pages/683016197) (revision 8, 29 June 2026) and the [rights review](../security/model-rights.md). Preserve original notices and attribution. The repository stores metadata, links, hashes and diagnostics only. Keep the sources and any derived material in a private review area.
