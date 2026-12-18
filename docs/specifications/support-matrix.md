# Support matrix

Milestone 2 status: a guarded Web Template 2.3 importer normalizes into the linked canonical model, then a separate exporter produces base R4 drafts with losses. See [conversion guide](../tutorials/milestone2-conversion.md), [mapping scope](../mappings/web-template-r4.md) and [independent validation](../research/milestone2-validation.md). The earlier Node PoC remains a separate historical experiment.

| Capability | Current status | Future gate |
|---|---|---|
| Web Template → R4 Questionnaire | Java WT 2.3 subset via canonical model; extended review drafts, strict blocked, independent base R4 validation | Richer RM semantics, clinical review and constraint-preserving mappings |
| Synthetic answers → QuestionnaireResponse | PoC subset only | Full QuestionnaireResponse/model conformance and repeat semantics |
| QuestionnaireResponse → source-path values | PoC projection, not canonical Composition | Explicit instance mapping, execution context and OPT validation |
| FHIR → valid openEHR template/archetype | Not implemented | Existing archetype selection or reviewed draft generation |
| ADL1.4/2, OET, OPT1.4/2 conversion | Research only | Version-specific parsers, licences, fixtures and validators |
| R4B/R5 conversion | Research only | Separate version-specific mapping tests |
| SDC3/4 conformance | Research only; base R4 validity is not SDC conformance | Published profiles, locked extensions and behaviour validation |
| Composition JSON/XML, FLAT, STRUCTURED | Research only | Model-bound instance conversion and independent validation |
| Clinical resource extraction | Research only | Resource-specific clinical mappings and profiles |
| Prepopulation, calculations, conditions | Architecture only | Safe runtime and behaviour equivalence evidence |
| Semantic round trips | Not demonstrated | Independent comparison beyond source metadata |
| AI suggestions and approval workflow | Proposed only | Opt-in provider and accountable clinical review |
| Helsenorge profile | Public research only | Pinned implementation baseline and integration validation |
| CLI | Local inspect, convert, validate-conversion, explain plus canonical validate/assess | Stable production commands and broader formats |
| REST/OpenAPI and web workbench | Not implemented | Approved stable core contracts |
| Java/Node/.NET | Executed native comparison, canonical DTOs, Java embedded conversion and Node/.NET process examples | Production SDK packaging and application integration |
| Docker/CDR integration | Not implemented | Supported Composition path and synthetic full-stack demonstration |

## Version distinctions

The FHIR R4 resource baseline is **4.0.1**. Published SDC **3.0.0** and **4.0.0** are researched separately; their capabilities and dependency maturity are recorded in the FHIR report. FHIR R4B **4.3.0** and R5 **5.0.0** are research targets, not implicitly supported outputs.

openEHR RM, ADL/AM, ITS-REST, ITS-XML and Web Template versions are separate identifiers. The PoC's exact source fixture/version is locked in its provenance. Research of a standard or a library supporting it does not establish bridge support.

## Not a production product

There is no claim of complete openEHR, FHIR, SDC, Helsenorge or clinical conformance, no real patient data validation, and no evidence yet of arbitrary semantic round-trip equivalence. Unimplemented API, renderer, authentication and deployment documentation remain backlog items rather than fictitious working interfaces.
