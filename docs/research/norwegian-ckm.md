# Norwegian openEHR variants from Arketyper.no

**Snapshot of 18 December 2026 UTC.** [Norway's CKM](https://arketyper.no/ckm/) lists **250 published archetypes in the national collection with a Bokmål term table**. Of these, 15 have Bokmål as the original language and 235 have English as the original. The one Nynorsk table found is incomplete. The 75 mirrored templates are drafts or under team review.

Use the [archetype index](../../validation/norway/archetypes.tsv) with `scope=national` and `status=PUBLISHED` for this selection. The [template index](../../validation/norway/templates.tsv) keeps OETs separate. The `ckmExport` column links to a specific public CKM asset. [Local review instructions](../../validation/norway/README.md) explain how to retrieve exact bytes and inspect a term table privately.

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

## Sources, reproducibility and limits

On 18 December we used the public [CKM REST API 1.8.0](https://arketyper.no/ckm/rest/v1/openapi.json) with JSON responses, offset 0 and size 1,000. The [archetype](https://arketyper.no/ckm/rest/v1/archetypes?offset=0&size=1000) and [template](https://arketyper.no/ckm/rest/v1/templates?offset=0&size=1000) totals were 746 and 373. The API defaults exclude rejected and deprecated resources. We separated 304 and 298 records marked `INITIAL` respectively. The remaining 442 and 75 identifiers matched the [Arketyper-no archive](https://github.com/Arketyper-no/ckm/tree/9750bd16075543bd12827b8ec79c1a171deebe78). The [38 source pins](../../validation/norway/sources.json) cover the archive, API evidence and selected versioned exports. The audit processed clinical models only.

For 441 ADLs we matched the model ID, revision and build UID. One remote record lacks both version fields. We joined OETs by template UUID and verified all 20 build UIDs exposed in the REST list. Ten direct ADL and five direct OET downloads matched the archive bytes. Other catalogue matches do not establish byte equality. No claim of complete historical, private or future holdings.

[Archie 3.13.0 results](../../validation/norway/archie.json) reproduced language and term checks for all 349 national files after removing one leading UTF-8 byte-order mark in the parser view only. There were 61 warnings across 55 files. Raw parsing rejected all 442 files. One remote file still failed after removing the marker. The unchanged bridge ADL reader refused all 442 in both passes. Indexing and retrieving source variants is supported independently of model conversion.

**Rights remain open.** Of the 250 published national ADLs, 216 declare CC BY-SA 4.0 and 33 declare 3.0. One has no observed grant. Licences, external terminology and instrument rights need separate review. Follow [Norway's modelling guide](https://openehr.atlassian.net/wiki/spaces/KLIM/pages/683016197) (revision 8, 29 June 2026) and the [rights review](../security/model-rights.md). Preserve original notices and attribution. The repository stores metadata, links, hashes and diagnostics only. Keep the sources and any derived material in a private review area.
