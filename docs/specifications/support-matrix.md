# Support matrix

Use synthetic examples only. Follow the [Web Template](../tutorials/milestone2-conversion.md), [R4 reverse](../tutorials/milestone3-reverse.md), [expanded formats](../tutorials/milestone4-formats.md), [data conversion](../tutorials/milestone5-data.md), [SDC](../tutorials/milestone6-sdc.md) and [semantic review](../tutorials/milestone7-semantic.md) guides. The Node PoC remains a separate historical experiment.

| Capability | Current status | Future gate |
|---|---|---|
| Web Template → R4 Questionnaire | Java WT 2.3 subset via canonical model; extended review drafts, strict blocked, independent base R4 validation | Richer RM semantics, clinical review and constraint-preserving mappings |
| Completed R4 4.0.1 QuestionnaireResponse | [JSON](../mappings/instance-response.md) and [XML](../mappings/instance-xml.md) in both directions. Two pinned agreements, typed answers, nested groups and repeated values. | Other forms, versions, answer types, profiles, behaviours and identity checks |
| QuestionnaireResponse ↔ Composition | [Mapping and occurrence trace](../mappings/clinical-data.md) with explicit execution context. One draft EVALUATION, independent fixture checks and [14 trips](../research/milestone5-validation.md). | Clinical roles, additional entries, observation history, null flavours and terminology |
| R4 Questionnaire JSON → canonical form | [Guarded R4 4.0.1 import](../mappings/questionnaire-import.md), all 16 item types inventoried, behaviour retained without execution | Custom profiles, release detection and XML |
| R4 → proposed generic answer storage | [Draft OPT XML v1](../../validation/reverse/) checked with ITS-XML 1.0.2, XMLBeans and EHRbase. English, Bokmål or Nynorsk wrappers for a single-language source. Strict blocked. | Clinical entry role, missingness, units, semantics and full authoring validation |
| R4 → draft ADL2 entry | [ADL 2.0.6, RM 1.1.0](../../validation/archetype/), EVALUATION subtree via Archie with separate Ehrtslib readback | Clinical review, governance and compilation of a complete model |
| Reuse existing archetypes | [Local discovery](../mappings/semantic-index.md) of selected archetype paths in 1–8 WT 2.3 files. [Review-only rules](../mappings/semantic-review.md) with a single target template and separate digest. | Direct CKM or ADL library search, template assembly, clinical authorization and validation |
| Question code evidence | [R4 4.0.1 ConceptMap subset](../mappings/semantic-terminology.md), case-sensitive versioned identity, directional evidence, withheld conflicts | Reviewed clinical crosswalks, answer binding validation, terminology service and licensing |
| OPT XML v1 → R4/R4B/R5 | [ITS-XML 1.0.2 and typed bindings](../mappings/opt-import.md). Separate existence, occurrences, collection counts, per-unit limits and local options. | Broader RM roles, constraints and clinical validation |
| Standalone ADL and OPT2 → R4/R4B/R5 | [EVALUATION subset](../mappings/adl-import.md) for ADL 1.4 and 2.0.6. Experimental single-entry operational text. | Component resolution, specialisation, slots, overlays and XML v2 |
| OET authoring → clinical graph and draft form | [OET 1.0.1](../mappings/oet-import.md) dependency inventory. One explicit ADL 1.4 entry and constrained narrowing. | Other dialects, verified editor round trips and general compilation |
| Translation, terminology and constraints | [Definition projection](../mappings/definition-forms.md) uses available label translations, local coded options and guarded occurrence extensions. English, Bokmål and Nynorsk tested. | External terminology validation, full unit/range enforcement and clinical approval |
| R4B/R5 JSON → draft OPT XML v1 | [Explicit releases](../mappings/fhir-versions.md), native coding differences and guarded reverse policy. Complex answers excluded. | Profile conformance, broader expression and answer support, ADL2 candidate export beyond R4 |
| R4 SDC 3.0.0 and 4.0.0 | [Static inspection](../mappings/sdc-versions.md) and [validation with selected definitions](../research/sdc-runtime-fhir-validation.md). Explicit guide on each request. | Complete dependency closure, profiles, general operations and server interoperability |
| openEHR RM 1.1.0 Composition | [Canonical JSON](../mappings/instance-composition.md), [v1 XML](../mappings/instance-composition-xml.md) and [restricted FLAT](../mappings/instance-flat.md). SDK 2.37.0, ITS-XML 1.0.2. | STRUCTURED, other templates, independent FLAT implementation and CDR testing |
| FHIR extraction | R4 [Observations](../mappings/sdc-observations.md) on SDC 3 and 4, [MedicationStatement and unconfirmed Condition](../mappings/sdc-statements.md) on SDC 4. Separate annotated forms. Local transaction previews only. | Other models, full definition, StructureMap or template extraction, clinical review and storage |
| Direct population and native extraction | [Synthetic R4 responses and draft submission](../mappings/sdc-population.md) with context, policy and [AQL capture](../mappings/sdc-aql.md) for the 4.0.0 route | Authenticated data access, persistent identity, consent, EHR and form server integration |
| Form behaviour | [Typed FHIRPath subset](../mappings/sdc-expressions.md), launch Patient, root variables, initial values, read-only calculations and conditional enablement for flat Boolean and integer items on both editions | Other types, nesting, renderer, general FHIRPath, CQL, queries and expression translation |
| Model round trips | [Three earlier trips](../research/roundtrip-results.md) and [three direct OPT readbacks](../research/milestone4-validation.md) show structural and semantic losses | No equivalence established. Clinical and behavioural verification needed. |
| AI suggestions and approval workflow | [Local opt-in ranking interface](../mappings/semantic-advice.md), synthetic provider, checked replies and separate human decision record. No external model call. | Evaluated provider, isolation, reviewer identity and clinical sign-off |
| Helsenorge profile | Public research only | Pinned implementation baseline and integration validation |
| CLI | `scripts/core.py` for canonical, WT, FHIR reuse, local SDC and semantic commands. `scripts/formats.py` for additional definition formats, SDC review and replay-verified export. `scripts/data.py` for synthetic data and verified export. | Stable production interface |
| REST/OpenAPI and web workbench | Not implemented | Approved stable core contracts |
| Java/Node/.NET | Executed native comparison, canonical DTOs, Java embedded conversion and Node/.NET process examples | Production SDK packaging and application integration |
| Docker/CDR integration | Not implemented | Supported Composition path and synthetic full-stack demonstration |

## Version distinctions

The base Questionnaire targets are R4 **4.0.1**, R4B **4.3.0** and R5 **5.0.0** for the new definition path. The Web Template projection remains R4 only. SDC **3.0.0** and **4.0.0** inspection and runtime examples are limited to R4 4.0.1. Questionnaire business versions cannot select the FHIR release.

openEHR RM, ADL/AM, ITS-REST, ITS-XML and Web Template versions are separate identifiers. The PoC's exact source fixture/version is locked in its provenance. Research of a standard or a library supporting it does not establish bridge support.

## Not a production product

There is no claim of complete openEHR, FHIR, SDC, Helsenorge or clinical conformance, no real patient data validation, and no evidence yet of arbitrary semantic round-trip equivalence. Unimplemented API, renderer, authentication and deployment documentation remain backlog items rather than fictitious working interfaces.
