# Licensing assessment

**Keep the repository's [MIT licence](../../LICENSE) unchanged.** Copyright © 2026 Armann Helgason. Preserve its copyright and permission notice in copies or substantial portions. A licence for a conversion program does not settle the rights to the models, questionnaire text, terminology, logos or examples it reads or writes.

## Milestone 10 distribution review

The [inventory and licence queue](../security/dependency-assessment.md) covers 299 locked components across three scopes. Three have missing declarations, two require a referenced licence file and one NuGet package has conflicting terms. Resolve notices, bundled dependencies, content and terminology rights for the exact artefacts under consideration. Keep the assessment image and dependencies local. Distribution is unapproved.

The [archive review](../security/licensing-follow-up.md) records the evidence supporting each of those six findings and the [external model review](../security/model-rights.md) identifies schema and clinical content questions. The [offline demonstration](../security/image-inventory.md) includes components outside the base runtime. Its inventory needs a separate distribution decision.

## Milestone 9 Helsenorge review

The [profile](../../profiles/helsenorge/) adds no runtime dependency. Keep the [package inventory](helsenorge-packages.md) separate from distributed software. The npm SDF manifest states MIT. The two context package manifests do not establish redistribution rights. Do not distribute the downloaded archives or assume a clinical terminology licence. The [public ADL 1.4 sample](norwegian-modelling.md) states CC BY-SA 4.0. Tests report only counts and identity metadata. All committed localized form examples are original synthetic material.

[Refero 24.1.2 and 26.0.14](helsenorge-refero.md) and the reviewed [Structor web source](helsenorge-structor.md) declare MIT. Keep them isolated to Helsenorge validation. Their dependencies include libraries with separate terminology notices. Any distribution of the harness dependencies or reused content needs a separate review. Keep third-party bundles out of the workbench and obtain rights before translating licensed displays.

## Milestone 8 browser build

Checked installed package metadata and licence files on 2026-12-18 against the [npm lock](../../web/package-lock.json). The [build](../../web/vite.config.ts) checks runtime versions and licence identifiers and embeds the applicable texts in **Help → Third-party notices**. Keep these notices and the project licence with copies.

| Component | Pinned version | Licence and scope |
|---|---|---|
| [React and React DOM](https://github.com/facebook/react) | 19.3.1, scheduler 0.28.0 | MIT, UI runtime |
| [Lucide React](https://lucide.dev/license) | 1.94.0 | ISC with additional MIT attribution for derived Feather icons. Preserve the complete file. |
| [Inter](https://github.com/rsms/inter) and [IBM Plex Mono](https://github.com/IBM/plex) | Fontsource packages 5.3.2 each | SIL OFL 1.1. Bundle supplied Latin WOFF2 files without modification. Preserve copyright, licence and reserved name conditions. |
| TypeScript, Vite, Playwright | 5.9.3, 8.4.4, 1.66.1 | Apache 2.0, MIT and Apache 2.0 respectively. Build and test tools stay out of the runtime bundle. Review transitive tooling such as MPL-2.0 Lightning CSS separately before redistributing a toolchain. |

The browser code and vital-signs fixture are project work. No clinical terminology dataset, national profile, browser binary or external form renderer is bundled in the repository. The host uses Python's standard library and the existing core and optional reader dependencies under their existing conditions. A package identifier check and a production npm SBOM cover only part of distribution review.

This is an engineering assessment dated 2026-12-18. The dates and links in the [repository snapshots](evidence/converters-repositories.json), [library comparison](library-comparison.md) and [standards review](fhir-sdc-ecosystem.md) identify the material inspected. The [source ledger](evidence/converters-sources.tsv) records URLs, retrieval dates and response digests for the live terms. Record the terms again for the exact distributed versions and territories. This review does not clear a product release.

## Software and mappings

| Evidence reviewed | Implication for proposed reuse |
| --- | --- |
| Cistec AG [MIT, 2025](https://github.com/cistec-com/openEHR2FHIRquestionnaire/blob/f801fa149005f1ac05c5ffe3ea809745510fc277/LICENSE) | The [comparison run](evidence/converters-cistec.md) used temporary upstream files. No Cistec code is bundled. Keep its copyright and complete licence with any later copied or substantially adapted code. Audit dependencies and hosted services separately. |
| [EHRbase SDK](https://github.com/ehrbase/openEHR_SDK/blob/53675f9390e9de8e2e3ea06bddf72dac54c28c91/LICENSE.md), [Medblocks](https://github.com/medblocks/openehr-questionnaire/blob/a7a94853907474fc0340b6d39c6109dd71e04217/LICENSE), [NUM](https://github.com/NUM-Forschungsdatenplattform/num-fhir-bridge/blob/90b59335e1b629d9b1e124d8f82d36428551bf85/LICENSE), [openFHIR](https://github.com/openFHIR/openfhir/blob/2b0a45c1f1129188fdac0dd4a5a53f156fb24fb4/LICENSE), [FHIRconnect spec](https://github.com/SevKohler/FHIRconnect-spec/blob/5046a6dd9ee34f5a1de152301778f302c55e3b7b/LICENSE), [mapping library](https://github.com/SevKohler/FHIRconnect-mapping-lib/blob/2ba7cf5dc9c37d135e06571ae0a8e58b702b3471/LICENSE) and [TypeScript engine](https://github.com/erik-sundvalls-bots/fhirconnect-ts/blob/7b93c8d739180c8ef3fa8708a79e69bd914de752/LICENSE) | [Apache-2.0](https://www.apache.org/licenses/LICENSE-2.0) permits reuse subject to its conditions. On redistribution supply the licence, preserve applicable notices, identify changed files prominently and carry applicable NOTICE attribution. Review patent terms. Keep Apache components identifiable within an MIT project. Inspect nested FHIR packages and clinical examples separately. |
| [Archived EHRbase bridge](https://github.com/ehrbase/fhir-bridge/blob/8324ca803ec3f866b64ebdfdbf97c646af6225e3/README.md) | No root licence file in the inspected tree and no licensing declaration found in its POM. Do not transfer the NUM fork's grant to the archived original by inference. Review provenance of inherited files before reuse. |
| HL7 Ireland [MIT code](https://github.com/hl7-ie/FhirOpenEhrBridge/blob/87ff2636f15571e3357e0fc4243a3f774fa37489/LICENSE-MIT.txt) and [CC BY 4.0 documentation and mapping models](https://github.com/hl7-ie/FhirOpenEhrBridge/blob/87ff2636f15571e3357e0fc4243a3f774fa37489/LICENSE-CC-BY.txt) | Attribute model authors, link the licence and indicate modifications for reused CC BY material. Confirm scope for files outside the directories named in the notices. |
| [Datatype guide](https://github.com/openehr-fhir/data-type-mapping-ig/blob/f2e891a38982466b2142f223017418a7223636a2/LICENSE) and [reference implementation](https://github.com/openehr-fhir/data-type-mapping-ri/blob/048cb618445eeaf1a4956554389fa5e578920cf3/LICENSE) | CC0-1.0. Retain provenance for traceability. Check third-party definitions, terminology and package dependencies independently. |
| [Other integration candidates](library-comparison.md) | Apache-2.0 HAPI/Archie/Smart Forms and BSD-3-Clause Firely have different notice requirements. For BSD-3-Clause retain copyright, conditions and disclaimer in source or accompanying binary materials and respect non-endorsement. Check custom LForms terms and embedded schemas before packaging. A package manifest alone may omit nested rights. |
| [Aidbox licensing](https://www.health-samurai.io/docs/aidbox/overview/licensing-and-support.md) and [UI source licence](https://github.com/HealthSamurai/aidbox-ui/blob/c82c28e1c677f35ea00f759f5c97bfcce11d19f2/LICENSE) | The MIT UI licence does not grant rights to the conversion service. The vendor distinguishes free development and paid production licences. Confirm entitlement to the operations, hosting and output rights before integration. |
| [Better product description](https://www.better.care/blog-en/introducing-fhir-connect/), [ITC Advies examples](https://github.com/ITCAdvies/sdc-oeb-examples/blob/0748886a0337727901c52662aa597aceaa0065b9/README.md) | Public descriptions and accessible files do not by themselves grant redistribution rights. Obtain terms for any SDK, service, model or example to be bundled. |

## Clinical and standards content

- [openEHR governance, intellectual property and licensing](https://openehr.org/governance/) distinguishes official specification text (CC BY-ND), recognised computable artefacts (CC BY-SA), community CKM clinical models and specialisations (CC BY-SA), and software. Link to the specifications. Avoid distributing edited specification text. Check the actual licence, revision and attribution on each artefact. For an adapted model under ShareAlike, record changes and release the adaptation on the applicable compatible terms. The policy separately permits commercial forms and software using models. Determine whether a specific generated output reproduces or adapts protected content before deciding how to license it.
- **Clinical proof of concept.** The [Web Template 2.3 fixture](https://github.com/ehrbase/openEHR_SDK/blob/53675f9390e9de8e2e3ea06bddf72dac54c28c91/test-data/src/main/resources/webtemplate/multi_occurrence.json) and [corresponding OPT](https://github.com/ehrbase/openEHR_SDK/blob/53675f9390e9de8e2e3ea06bddf72dac54c28c91/test-data/src/main/resources/operationaltemplate/ehrbase_multi_occurrence.de.opt) are from SDK commit `53675f9`, 2026-12-17. The OPT copyright field is empty. The SDK software notice alone cannot confirm the full clinical attribution chain. Use a pinned external test input, synthetic answers and minimal evidence of results. Keep complete source models and generated copies outside the repository pending rights review.
- [FHIR R4 4.0.1 legal terms](https://hl7.org/fhir/R4/license.html) state CC0 for the specification while retaining trademark protections and recognising third-party rights. The [SDC 4.0.0 IG resource](https://hl7.org/fhir/uv/sdc/STU4/en/ImplementationGuide-hl7.fhir.uv.sdc.json) dated 2026-03-24 declares CC0-1.0. Verify all additional IGs and extensions individually. A local profile or [Helsenorge package](helsenorge.md) has its own publication terms and service access rules.
- **Questionnaire instruments.** Verify the rights to reproduce, translate, modify, score and redistribute each instrument, including images and patient instructions. The [Dutch review package](https://github.com/ITCAdvies/openehr-questionnaires-review/blob/2a7b4e34c9c90b46b7e7345b0773926163ccc89e/README.md) describes instrument exclusions. Its author's distribution choices cannot establish a sublicence for this project. Preserve instrument version and translation attribution. Use independently authored synthetic prompts when permissions are unclear.

## Terminology

| Content | Use and redistribution check |
| --- | --- |
| [SNOMED CT](https://www.snomed.org/get-snomed) | Check territory, edition, affiliate agreement, national release centre or MLDS registration and any redistribution conditions. Use in member territories may be free of charge. In non-member territories annual licensing and usage reporting apply and fees may be due. Do not bundle terminology tables, descriptions or expansions by default. |
| [LOINC](https://loinc.org/license/) | Commercial and non-commercial use is allowed under specific conditions. Distinguish codes carried in clinical messages from distributed tables and answer lists. Check copyright, licence, version/release information, permitted modifications, fields and third-party notices for the actual material. |
| [UCUM](https://ucum.org/license) | Use reviewed standard unit codes and preserve case. The licence allows interoperating applications but restricts changes, competing standards and derivative works. Distribution of the whole work carries specific attribution, licence and warranty disclaimer obligations under section 3(b). A unit display string alone does not establish a valid UCUM mapping. |
| Local archetype codes, value sets, translations and crosswalks | Store scope, author, release and licence for source, target and mapping independently. An approved server query does not establish a right to cache or publish its results. Keep restricted expansions out of source control, test snapshots and logs. |
| ICD-10, ICD-11, national and vendor-specific code systems | No release-specific grant or national modification rights were cleared in this milestone. Verify the authoritative publisher's terms for the exact edition, translation, API and redistribution use before enabling or bundling content. A generic coding adapter is not a terminology licence or a verified crosswalk. |

## Before distributing an integration

Inventory the exact package, commit or model revision, provenance, hash, owner, licence text, embedded content and transitive dependencies. Record separately what runs locally, what is redistributed and what is obtained under a service contract. Produce notices and record attribution, changes, permitted territories and expiry or reporting requirements where applicable. If a grant is unclear, exclude that material from the bundle and obtain clarification before sharing it. Recheck generated files, browser assets and example archives as well as the executable.

## Milestone 1 intake update

The [executed comparison](../comparison/decision.md) and per-language notices extend this historical discovery review. The implemented canonical core has a separate [seven-JAR inventory](../../core/NOTICES.md), with exact digests and nested licence notes. The standards comparison dependencies are not its runtime dependencies. Generated DTOs and synthetic examples are original project outputs. No clinical model or third-party binary is vendored.

The .NET comparison identified conflicting terminology-package notices, recorded in [its notice inventory](../../comparison/dotnet/NOTICES.md). Treat redistribution of that candidate as blocked pending clarification. Successful local testing does not clear embedded data or grant a software/terminology sublicence.

## Milestone 3 draft generation and validation

The Java core still uses its seven locked JARs and the JDK XML writer. The [77-JAR comparison lock](../../comparison/java/runtime.tsv) records versions, hashes and POM licence declarations for the separate validation and ADL generation processes. The direct EHRbase SDK 2.37.0 and Archie 3.13.0 libraries declare Apache-2.0. Check all transitive terms, including JAXB, activation and embedded resources, before packaging. The independent [Ehrtslib 0.24.0 source pin](../../comparison/typescript/source.json) records Apache-2.0. Obtain and verify the archive locally. No third-party parser source or binaries are bundled.

The [FHIR validation lock](../../scripts/hl7-validator.lock.json), [SDC 4.0.0 extension lock](../../scripts/hl7-sdc-extensions.lock.json) and [ITS-XML pins](../../comparison/fixtures/sources.lock.json) identify external tools and standards content used for local checks. Review their respective notices and embedded material before redistribution. The clinical examples, test codes under `example.org` and generated drafts in this milestone are synthetic.

## Milestone 4 intake

The isolated [OPT](../mappings/opt-import.md) and [ADL](../mappings/adl-import.md) readers now use the existing locked 77-JAR set during model import. The core retains the seven-JAR classpath. This changes the scope of the dependency review for anyone packaging the full CLI. The [OET](../mappings/oet-import.md) reader uses the locked lxml wheel and downloads the standalone XSD externally. Retain its library and native dependency notices before distributing a runtime. Neither the OET schema nor the public temperature model and its derivatives are included.

The [additional HL7 package lock](../../formats/validation/packages.lock.json) pins downloaded release packages. The [SDC inventory](../mappings/sdc-versions.md) contains extracted structural facts from the R4, STU 3 and STU 4 archives, each declaring CC0-1.0. No terminology expansion, licensed crosswalk or vendor model is bundled. All new checked-in forms, model inputs, XML drafts and review outputs are project-generated synthetic material. These findings cover local experiments. Redistribution of dependencies or clinical content still requires separate review.

The [medication screening review record](../../mappings/openehr/medication-review.json) references a published CKM archetype, revision 1.0.3, © openEHR Foundation and Nasjonal IKT HF, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). It records source identity and proposed paths only. No archetype file, translation, SNOMED CT description or terminology expansion is bundled. Before deriving and sharing a model, check attribution, share-alike, separate terminology terms and exact revision. The public temperature test input remains in the external comparison cache under the original restrictions.

## Milestone 5 runtime scope

The Java JSON core retains its existing dependency set. The [additional lock](../../validation/instances/openehr/runtime.tsv) adds EHRbase SDK validation, serialisation and generator-commons 2.37.0 plus Archie test-rm 3.13.0 to the external comparison runtime. All four declare Apache 2.0 through the listed POMs. See the [dependency evidence](instance-openehr-validation.md). Retain applicable licences, notices and modification information if distributing any of these components. The base dependencies retain their separate terms.

The [three additional ITS-XML 1.0.2 schema digests](../../validation/instances/rmxml/schemas.lock.json) complete the local Composition schema set with the existing BaseTypes lock. Both the schemas and HL7 packages remain in private caches. No JARs, schema files, code lists or terminology expansions are bundled. The two instance examples and their data are synthetic. The openEHR event and setting codes and UCUM centimetre identifier are used only in the explicit test context and mapping. This review does not clear redistribution of a packaged runtime or licensed terminology.

## Milestone 6 local SDC checks

The Java runtime retains its locked dependencies. No general-purpose expression interpreter or terminology client is linked into it. The independent checks reuse the existing [EHRbase and ANTLR lock](../../comparison/java/runtime.tsv), [HL7 CLI lock](../../scripts/hl7-validator.lock.json) and [release packages](../../formats/validation/packages.lock.json). The test clients add no npm or NuGet packages. No validator, package archive or compiled dependency is vendored.

The [HL7 check](sdc-runtime-fhir-validation.md) reads two version-algorithm vocabulary files from the pinned R5 archive for R4 backport validation. The Condition and MedicationStatement examples use selected R4 core identifiers and status codes. The example.org reading codes are project-defined synthetic test identifiers. They supply no mapping to a licensed clinical system. Preserve separate notices and obtain redistribution clearance before bundling software or terminology content.

## Milestone 7 discovery and terminology evidence

The [history definitions](../../examples/semantic/history/), equipment catalogue, ConceptMap, decision fixture, generated test rules and simulated provider response are synthetic project examples. Their example.org systems express no licensed clinical crosswalk. The public EHRbase test template remains in a private cache. The temperature catalogue identifies the same path and digest as the earlier proposal. No external model file, derived report, licensed vocabulary, provider SDK or model weights are bundled.

The reference implementation retains the locked Java dependencies. The [offline checks](semantic-fhir-validation.md) use the existing R4 lock. The Java, Node.js and .NET examples add no packages. A concept identifier, digest or approval record cannot convey redistribution rights. Before adding an external catalogue, synonyms or ConceptMap, confirm provenance, permitted versions, territory, usage, attribution and distribution rights for each system and source model.
