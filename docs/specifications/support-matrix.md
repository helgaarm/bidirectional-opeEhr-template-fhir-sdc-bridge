# Support matrix

Discovery status: the research evaluates a broad target scope. Only the small local PoC is executable. See [PoC guide](../tutorials/proof-of-concept.md) and [validation results](../research/poc-validation.md) for its exact limits.

| Capability | Current status | Future gate |
|---|---|---|
| Web Template → R4 Questionnaire | Narrow preview PoC; not generic clinical equivalence | Reviewed importer/exporter and per-construct constraints |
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
| CLI | Narrow local PoC command | Versioned production commands |
| REST/OpenAPI and web workbench | Not implemented | Approved stable core contracts |
| Java/Node/.NET | Node executable PoC; Java/.NET integration examples | Native production SDK strategy after approval |
| Docker/CDR integration | Not implemented | Supported Composition path and synthetic full-stack demonstration |

## Version distinctions

The FHIR R4 resource baseline is **4.0.1**. Published SDC **3.0.0** and **4.0.0** are researched separately; their capabilities and dependency maturity are recorded in the FHIR report. FHIR R4B **4.3.0** and R5 **5.0.0** are research targets, not implicitly supported outputs.

openEHR RM, ADL/AM, ITS-REST, ITS-XML and Web Template versions are separate identifiers. The PoC's exact source fixture/version is locked in its provenance. Research of a standard or a library supporting it does not establish bridge support.

## Not a production product

There is no claim of complete openEHR, FHIR, SDC, Helsenorge or clinical conformance, no real patient data validation, and no evidence yet of arbitrary semantic round-trip equivalence. Unimplemented API, renderer, authentication and deployment documentation remain backlog items rather than fictitious working interfaces.
