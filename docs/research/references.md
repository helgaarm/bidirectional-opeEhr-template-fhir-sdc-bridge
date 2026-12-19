# Research index and reproducibility

Research session date: **2026-12-18**, as reported by the execution environment. Source publication dates and versions are recorded separately; retrieval time is not a publication date. The reports below and their evidence ledgers are the reference register for this milestone.

## Reports

| Report | Evidence and purpose |
|---|---|
| [openEHR ecosystem](openehr-ecosystem.md) | Official release maturity, format semantics and interoperability boundaries |
| [Template authoring](template-authoring-tools.md) | Tools, formats, validation, API, licence, maintenance and integration evidence |
| [Norwegian CKM](norwegian-ckm.md) | Public REST asset versions, national and remote records, language evidence and [replay instructions](../../validation/norway/README.md) |
| [FHIR and SDC](fhir-sdc-ecosystem.md) | Version-specific official capabilities, extensions and validation |
| [Existing converters](existing-converters.md) | Source inspections, reusable components and limitations |
| [Academic research](academic-research.md) | Search strategy, screened publications and access limits |
| [Library comparison](library-comparison.md) | Technology, licence and dependency compatibility evidence |
| [Licensing](licensing-analysis.md) | Project/software/model/terminology rights distinguished |
| [Helsenorge](helsenorge.md) | Public Norwegian implementation evidence and access/profile gaps |
| [Milestone 9](milestone9-validation.md) | [Additional source ledger](evidence/helsenorge-m9.csv), [Norwegian evidence](norwegian-modelling.md), [packages](helsenorge-packages.md), [draft profile validation](helsenorge-validation.md) and [Refero](helsenorge-refero.md) |
| [Feasibility](feasibility-assessment.md) | Consolidated conclusions, risks and automation boundaries |
| [PoC validation](poc-validation.md) | Exact executed checks, results and remaining blockers |

Evidence ledgers and bounded research inventories are in [evidence/](evidence/). Each research stream records the actual URLs, retrieval outcomes and relevant versions/commits. A linked repository is not proof its claims were independently validated.

## Method

1. Start with official published standard release indexes, versioned specification pages and package manifests. Record maturity per component rather than assigning one status to the entire ecosystem.
2. Inspect official product documentation, repositories, tagged source and package metadata. Separate documented support from functionality executed in this milestone.
3. Search for converters and academic work using combinations of `openEHR`, `FHIR`, `Questionnaire`, `QuestionnaireResponse`, `SDC`, `template`, `archetype`, `mapping`, `transformation`, `bidirectional`, and named products. Actual endpoints/queries and screening limitations appear in the research streams.
4. Review licences before proposing source reuse. Record clinical-model and terminology rights separately from repository licences.
5. Cross-check findings between the openEHR, FHIR, converter and library streams; resolve conflicting release assumptions against published evidence.
6. Test a narrowly defined real public model experiment with synthetic values and independent tooling. Preserve source/validator digests and actual results.

## Reproduction

Use immutable source URLs and tagged package versions from the evidence ledgers. Download into a local research cache outside the tracked repository, retain original bytes for hashing, and compare SHA-256 values where supplied. Re-run the reported queries knowing indexes and vendor pages can change. The PoC guide supplies executable download/conversion/validation commands with pinned resources.

Evidence may include a source's own capability claims. Such claims are marked as documentation or source inspection, not runtime conformance. A changing `latest` page is weaker evidence than a published release or immutable commit. Do not upgrade dependency versions during reproduction without recording a new experiment.

## Limitations

No general web-search connector was available in this session. Research used official HTTP sources, GitHub discovery/source inspection, package registries and scholarly API/index searches as documented. Search indexing, query limits, inaccessible full texts, vendor accounts and private APIs prevent an exhaustive inventory. The project does not claim that all existing implementations, tools, papers or national repositories have been identified.

Academic abstract/index access is not full-text verification. Repository activity is an observation, not a support commitment. A package's existence is not proof of compatibility with other chosen versions. No production clinical system, patient record or private Helsenorge integration was accessed.
