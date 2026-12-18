# Support matrix

These are review-only definition conversions. Follow the [Web Template](../tutorials/milestone2-conversion.md), [R4 reverse](../tutorials/milestone3-reverse.md) and [expanded formats](../tutorials/milestone4-formats.md) guides. The Node PoC remains a separate historical experiment.

| Capability | Current status | Future gate |
|---|---|---|
| Web Template → R4 Questionnaire | Java WT 2.3 subset via canonical model; extended review drafts, strict blocked, independent base R4 validation | Richer RM semantics, clinical review and constraint-preserving mappings |
| Synthetic answers → QuestionnaireResponse | PoC subset only | Full QuestionnaireResponse/model conformance and repeat semantics |
| QuestionnaireResponse → source-path values | PoC projection, not canonical Composition | Explicit instance mapping, execution context and OPT validation |
| R4 Questionnaire JSON → canonical form | [Guarded R4 4.0.1 import](../mappings/questionnaire-import.md), all 16 item types inventoried, behaviour retained without execution | Custom profiles, release detection and XML |
| R4 → proposed generic answer storage | [Draft OPT XML v1](../../validation/reverse/) checked with ITS-XML 1.0.2, XMLBeans and EHRbase. English, Bokmål or Nynorsk wrappers for a single-language source. Strict blocked. | Clinical entry role, missingness, units, semantics and full authoring validation |
| R4 → draft ADL2 entry | [ADL 2.0.6, RM 1.1.0](../../validation/archetype/), EVALUATION subtree via Archie with separate Ehrtslib readback | Clinical review, governance and compilation of a complete model |
| Reuse existing archetypes | [Explicit scoped references](../mappings/archetype-reuse.md) to supplied WT 2.3. Example proposals blocked. | Approved mappings, discovery, assembly and complete template validation |
| OPT XML v1 → R4/R4B/R5 | [ITS-XML 1.0.2 and typed bindings](../mappings/opt-import.md). Separate existence, occurrences, collection counts, per-unit limits and local options. | Broader RM roles, constraints and clinical validation |
| Standalone ADL and OPT2 → R4/R4B/R5 | [EVALUATION subset](../mappings/adl-import.md) for ADL 1.4 and 2.0.6. Experimental single-entry operational text. | Component resolution, specialisation, slots, overlays and XML v2 |
| OET authoring → clinical graph and draft form | [OET 1.0.1](../mappings/oet-import.md) dependency inventory. One explicit ADL 1.4 entry and constrained narrowing. | Other dialects, verified editor round trips and general compilation |
| Translation, terminology and constraints | [Definition projection](../mappings/definition-forms.md) uses available label translations, local coded options and guarded occurrence extensions. English, Bokmål and Nynorsk tested. | External terminology validation, full unit/range enforcement and clinical approval |
| R4B/R5 JSON → draft OPT XML v1 | [Explicit releases](../mappings/fhir-versions.md), native coding differences and guarded reverse policy. Complex answers excluded. | Profile conformance, broader expression and answer support, ADL2 candidate export beyond R4 |
| R4 SDC 3.0.0 and 4.0.0 | [Static inspection](../mappings/sdc-versions.md) plus [three selected validator definitions per release](../research/fhir-versions-validation.md). No SDC conformance claim. | Complete dependency closure, profiles, operations and behavioural tests |
| Composition JSON/XML, FLAT, STRUCTURED | Research only | Model-bound instance conversion and independent validation |
| Clinical resource extraction | Research only | Resource-specific clinical mappings and profiles |
| Prepopulation, calculations, conditions | Architecture only | Safe runtime and behaviour equivalence evidence |
| Model round trips | [Three earlier trips](../research/roundtrip-results.md) and [three direct OPT readbacks](../research/milestone4-validation.md) show structural and semantic losses | No equivalence established. Clinical and behavioural verification needed. |
| AI suggestions and approval workflow | Proposed only | Opt-in provider and accountable clinical review |
| Helsenorge profile | Public research only | Pinned implementation baseline and integration validation |
| CLI | `scripts/core.py` for canonical, WT, FHIR and reuse commands. `scripts/formats.py` for additional definition formats, SDC review and replay-verified export. | Stable production interface |
| REST/OpenAPI and web workbench | Not implemented | Approved stable core contracts |
| Java/Node/.NET | Executed native comparison, canonical DTOs, Java embedded conversion and Node/.NET process examples | Production SDK packaging and application integration |
| Docker/CDR integration | Not implemented | Supported Composition path and synthetic full-stack demonstration |

## Version distinctions

The base Questionnaire targets are R4 **4.0.1**, R4B **4.3.0** and R5 **5.0.0** for the new definition path. The Web Template projection remains R4 only. SDC **3.0.0** and **4.0.0** inspection is limited to R4 4.0.1. Questionnaire business versions cannot select the FHIR release.

openEHR RM, ADL/AM, ITS-REST, ITS-XML and Web Template versions are separate identifiers. The PoC's exact source fixture/version is locked in its provenance. Research of a standard or a library supporting it does not establish bridge support.

## Not a production product

There is no claim of complete openEHR, FHIR, SDC, Helsenorge or clinical conformance, no real patient data validation, and no evidence yet of arbitrary semantic round-trip equivalence. Unimplemented API, renderer, authentication and deployment documentation remain backlog items rather than fictitious working interfaces.
