# Evidence for converting clinical forms

**Finding on 2026-12-18.** A directly relevant master's thesis addresses FHIR to openEHR questionnaires. Deployments and papers also document valuable work on clinical data exchange. None of the records examined establishes a general mapping that preserves both form definitions and the behaviour of an SDC renderer in both directions. This is a bounded discovery review. [Software and examples](existing-converters.md) are evaluated separately.

## Closest matches

| Source and publication date | Evidence inspected | What to carry forward |
| --- | --- | --- |
| José Daniel Cardoso Pereira, [Automatic mapping of HL7 FHIR to openEHR questionnaires for platform interoperability in the eHealth domain](https://hdl.handle.net/1822/104336), University of Minho, 2024-12-19 per [OpenAlex record](https://api.openalex.org/works/W7225222203) | Indexed master's thesis abstract. Describes a component for FHIR → openEHR questionnaire mapping in Portugal's HfPT work with CCG/ZGDV. The handle returned HTTP 500 and the university repository HTTP 503. | Highest priority for full-text follow-up. Check whether output is an editable template, OPT or answers, whether archetypes were preselected and what loss criteria were tested. No claim about SDC version, runnable code or evaluation from the abstract. The indexed licence is CC BY-NC-ND, which gives no general permission to reuse software. |
| Schulze et al., [Transferring Structured Medical Data from Hospital to Rehabilitation Facilities Using HL7 FHIR and openEHR](https://doi.org/10.3233/SHTI250217), May 2025 | Europe PMC abstract. The CAEHR project describes mapping hospital data to FHIR and openEHR, with questionnaires and assessments returned as follow-up. | Test provenance and workflow separately. The occurrence of questionnaires in this clinical exchange provides no proof of converted definitions. |
| Doods, Neuhaus and Dugas, [Converting ODM Metadata to FHIR Questionnaire Resources](https://doi.org/10.3233/978-1-61499-678-1-456), 2016 | Europe PMC abstract describes an implemented CDISC ODM form metadata converter and portal export to FHIR XML/JSON. | Useful precedent for a field-by-field crosswalk and export tests. Different source language and predates FHIR R4. |
| Gazzarata et al., [Standardizing Late-Effects Data Capture in Childhood Cancer Survivorship](https://doi.org/10.3233/SHTI260510), May 2026 | Europe PMC abstract describes PanCareSurPass modelling with Questionnaire and QuestionnaireResponse. | Use a paired definition and response as separate evaluation targets. No evidence here of openEHR conversion. |

## Related model and instance transformations

| Source | Reported scope and implication for this project |
| --- | --- |
| Fette, Ertl and Störk, [Translating openEHR Models to FHIR](https://doi.org/10.3233/SHTI200469), June 2020 | Abstract describes translating data models. A model match alone does not establish equivalent form controls, defaults or branches. |
| Rajput and Brakollari, [Mapping of OpenEHR Archetypes to FHIR Resources in Use Case Oncology](https://doi.org/10.3233/SHTI210616), October 2021 | Manually curated clinical crosswalk in development. Preserve explicit selection, reviewer and scope when several archetypes might apply. |
| Ladas et al., [openEHR-to-FHIR](https://doi.org/10.3233/SHTI210963), 2022 and [Reflective openEHR-to-FHIR](https://doi.org/10.1177/14604582261448775), July 2026 | The first abstract describes a REST converter from compositions into GECCO profiles. The second describes runtime-configurable mappings to FHIR resources or bundles. These support separately versioned mappings for known domains. Neither abstract demonstrates Questionnaire → template generation. |
| Zhang, Cornet and Benis, [Cross-Standard Health Data Harmonization using Semantics of Data Elements](https://doi.org/10.1038/s41597-024-04168-1), 2024-12-19 | Describes concept grouping and SSSOM/RDF mappings across five standards. Use related concepts as review candidates with evidence. A similar label cannot authorise a clinical binding. |
| Kohler et al., [FHIRconnect](https://doi.org/10.1038/s44482-026-00037-3), 2026-10-27 per Crossref, [earlier preprint](https://doi.org/10.48550/arXiv.2511.14618) | Journal abstract reports 24 archetypes mapped to 15 FHIR profiles in seven domains, with 67.3% mapping reuse across projects. This is an author-reported reuse measure. It does not measure round-trip accuracy. Evaluate its model and context mappings for **instances** before writing equivalent machinery. Count the preprint and article as one line of work. |

## Initiatives and evidence gaps

- [openEHR International and HL7 joint workshop](https://openehr.org/press-release-hl7-fhir-openehr-collaboration/), held 2–3 June 2025, posted 13 June. The announcement describes joint groups. The separate [datatype IG configuration](https://github.com/openehr-fhir/data-type-mapping-ig/blob/f2e891a38982466b2142f223017418a7223636a2/sushi-config.yaml#L7-L17) declares draft 0.1.0, CI build, FHIR R5. Track its mappings and [reference implementation](https://github.com/openehr-fhir/data-type-mapping-ri/blob/048cb618445eeaf1a4956554389fa5e578920cf3/README.md) as evolving inputs. This is insufficient authority for a production R4 profile.
- [Swiss PROM pilot](https://openehr.org/from-policy-to-practice-implementing-proms-with-openehr-in-switzerland/), 28 January 2026. The project account describes original wording, scoring, multilingual models and clinical collection in openEHR. Test language, scoring and instrument rights independently. This account does not establish an SDC converter.
- The [IHE QRPH index](https://profiles.ihe.net/QRPH/) lists SDC material, including a 2021 white paper on SDC on FHIR. The [SDC-OEB example repository](https://github.com/ITCAdvies/sdc-oeb-examples/blob/0748886a0337727901c52662aa597aceaa0065b9/README.md) provides a concrete proposed binding pattern. We could not confirm a published IHE SDC-OEB profile. See [converter review](existing-converters.md) before citing these examples.

## Search and screening

The [search record](evidence/converters-literature.json) stores exact GET URLs, result totals and returned identifiers in order. The [source ledger](evidence/converters-sources.tsv) includes initiative pages and retrieval failures. Queries ran on 2026-12-18 with no language or date restriction. Indexes, relevance ranks and repository availability can change. The named counts are search returns before overlap and exclusions.

| Source and query | Retrieved / reported |
| --- | --- |
| Europe PMC, title or abstract contains `openEHR` AND `FHIR` | 43 / 43 |
| Europe PMC, title or abstract contains `openEHR` AND (`questionnaire*` OR `"structured data capture"`) | 1 / 1 |
| Europe PMC, same form terms with `FHIR` | 47 / 47 |
| OpenAlex, `"openEHR" AND "FHIR"`, type `dissertation`, pages 1–2 | 117 / 117 |
| OpenAlex, `"openEHR" AND "FHIR" AND "Questionnaire"` | 50 / 235 |
| Crossref bibliographic search `openEHR FHIR Questionnaire`, then `openEHR FHIR` filtered to dissertations | 50 / 106,671 and 3 / 3 |
| DataCite `openEHR AND FHIR` | 71 / 71 |

Europe PMC and DataCite titles were screened for direct transformations, metadata crosswalks and related clinical cases. For broad OpenAlex and Crossref queries we filtered titles plus available abstract terms for both standards, then checked relevant records. Crossref bibliographic matching is approximate. Duplicate DOIs, alternate deposits and preprints were grouped when selecting examples. General comparisons, query translation and unrelated implementations were deprioritised. We read selected abstracts and initiative pages, without a full-text systematic review, independent duplicate screening or replication of the papers. Missing abstracts, repositories outside these indexes and local-language terminology can hide relevant work. In particular, one Europe PMC form search missed the directly relevant thesis found in OpenAlex.

**Next evidence needed.** Obtain the thesis and any licensed implementation, then compare an authored template against a reverse-generated candidate with a modeller. Separately measure preserved constraints, answer bindings, branch behaviour and presentation in independent tools. Count unresolved mappings and rejected inputs alongside successful fields.
