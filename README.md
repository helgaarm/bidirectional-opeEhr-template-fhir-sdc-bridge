# openEHR–FHIR SDC Bridge

A vendor-neutral project for explicit, traceable conversion between openEHR clinical models and FHIR Structured Data Capture forms and data.

**[Se demoen med norsk tale og tekst (MP4, 6:22)](docs/media/workbench-demo-nb.mp4?raw=true)** · [Kapitler og undertekster](docs/media/README.md) · [Prøv selv steg for steg](docs/tutorials/workbench-demo.md)

Følg to målinger fra en openEHR-rapport til et utfylt FHIR-skjema og tilbake. Se hvordan null skritt skiller seg fra et manglende svar. Prøv med syntetiske data i **Help → Start mapping demo → Measurement notes**. Bruk koden fra `main`. Den eldre versjonen `v0.1.0-preview.1` mangler denne flyten.

**[Integrated workbench mapping](docs/tutorials/workbench-mapping.md).** Register template–Questionnaire relationships in the existing workbench, choose forward, reverse or two explicit routes, and save or resume a versioned mapping package. The same Workspace connects field editing, semantic review, preview, plans, trial conversion and verified exports. Native trials reuse the two existing synthetic agreements, including atomic batches and actual-target return tests. Other registered mappings report their missing execution capability. See the [specification](docs/specifications/workbench-mapping.md) and [ADR 0035](docs/adr/0035-integrated-workbench-mapping.md).

**[På norsk · Slik virker mellommodellen 0.3.0](docs/tutorials/mellommodellen.md)** · Følg familiehistorikk og kroppsvekt fra openEHR til FHIR SDC og tilbake. To UML-diagrammer viser hvordan broen knytter svarene til riktig person og hendelse.

**[Try the independent 0.3.0 pilot](docs/tutorials/independent-pilot.md)** · Follow two family interviews and three measurement events through Blaze R4 and EHRbase. The [redacted results](validation/pilot/independent-evidence.json) distinguish negative, withheld and absent answers, separate two readings at the same clock time and explain why only two Observation previews were produced.

**[Run the connected synthetic pilot](docs/tutorials/connected-pilot.md)** · Capture two readings, store a versioned Composition in EHRbase, restart the application and prefill a new R4 response in Blaze. Compare the [recorded results](validation/pilot/evidence.json) including all eleven validator warnings. The isolated test has no production write path.

**[See how to use the bridge](docs/tutorials/using-the-bridge.md)** · Choose model design or a registered mapping set, try a native data conversion in the workbench, compare the actual return and save the definitions for another session.

**[Source preview 0.1.0-preview.1](docs/releases/v0.1.0-preview.1.md) · synthetic research only.** Read the [clinical and coding decisions](docs/clinical/disposition.md) before interpreting a conversion. Never submit drafts or transaction Bundles, use patient records or deploy this preview for care.

**Milestone 11 · [Review a synthetic family history](docs/mappings/family-interview.md).** Open **Family history** in the [local workbench](web/server/README.md#build-and-start). Review one to three relatives without confusing a negative answer, a withheld answer and missing details. Both outputs pass through the same 0.3.0 clinical model. The download keeps the data, event assignments and evidence together.

The [record comparison](docs/research/independent-records.md) shows why native validation alone cannot establish who answered. The [measurement experiment](docs/research/repeated-details.md) tests repeated groups, offsets and precision. The [migration procedure](docs/specifications/import-migration-review.md) keeps older imports under review. The [Milestone 11 review](docs/research/milestone11-review.md) traces the engineering results and outstanding decisions. Clinical use and publication remain blocked.

**[Check SDC publication declarations](docs/mappings/sdc-publication.md).** The independent activity interview lacks a publisher-assigned canonical URL and version algorithm. The bridge reports both omissions, preserves the source and can compare a separately supplied revision. Both the original and its readable R4 copy remain blocked for the regular SDC 4.0.0 profile.

**[Check who answered and whose history was recorded](docs/research/independent-family-review.md).** Five synthetic histories transferred in both directions. The same record bytes can assign answers to different relatives if the identity context changes. The bridge blocked the swap.

**[Validate full family-history records in both directions](docs/mappings/family-composition.md).** The opt-in review path transfers a linked in-progress R4 response to a full canonical openEHR COMPOSITION and back through ClinicalModel and ClinicalSample 0.3.0. The [independent checks](docs/research/composition-validation.md) cover three synthetic records and 18 deliberate alterations. Keep the pinned execution file, mapping and ordered occurrence context. The conversion command alone cannot establish clinical validity.

**[Investigate the SDK exception and FHIR warnings](docs/research/validation-diagnostics.md).** A text value at a Boolean field stops the SDK template walk. The bridge rejects it. The [optional English response summary](docs/mappings/family-composition.md#check-a-narrated-response) distinguishes “No”, “Answer withheld” and “Details absent”. A false summary passed HL7 validation and failed the bridge’s independent comparison.

**[Review the ITEM_TREE fragment](docs/mappings/explicit-absence.md).** The [family-history sample](examples/clinical-samples/family-history.json) distinguishes a patient’s false answer, a withheld answer about one relative and absent details for another. A separate opt-in policy transfers the model and synthetic occurrences through 0.3.0 using a linked R4 QuestionnaireResponse and an openEHR ITEM_TREE. [Independent checks](docs/research/absence-validation.md) cover the drafts, the response and the XML fragment. Keep the manifests and occurrence context with each output. No clinical approval or complete record is implied.

**[Map through ClinicalModel 0.3.0](docs/mappings/scoped-review.md).** Start with a [clinical definition](examples/clinical-models/) or a supported [independent OPT or R4 Questionnaire](examples/scoped-inputs/) with explicit declarations. Transfer in either direction and inspect what the native format carries, which rules need a companion and why the ordinary policy refuses a [family-history example](examples/clinical-models/family-history.json). [Eight synthetic drafts passed native checks](docs/research/scoped-validation.md). Clinical and behavioural equivalence remain unverified.

[Check synthetic occurrences directly](docs/specifications/clinical-model.md) to test event identity, time, absence and unit constraints independently of a form or storage format. Strict mode and the earlier paired writers withhold both 0.3.0 targets.

For **[paired draft generation with 0.2.0](docs/specifications/authoring-model.md)**, request a proposed view from the [clinical-only example](examples/authoring/clinical-only.json) or [author a separate form](examples/authoring/symptom-history.json). [Three pairs passed structural checks](docs/research/authoring-validation.md). A fourth definition retains unsupported measurement constraints. No automatic migration or clinical approval.

**Milestone 10 [readiness assessment](docs/research/milestone10-readiness.md) — local synthetic use only.** The [security follow-up](docs/security/milestone10-follow-up.md) addressed the 40 recorded package advisories. The [licensing review](docs/security/licensing-follow-up.md) verified all 280 registry archives. The [patched container](docs/security/image-inventory.md) passed 344 Ubuntu version comparisons. The feed contained no threshold for 62 installed packages. Distribution and production remain blocked. See the [clinical counterexamples](docs/clinical/review.md), [operations guide](docs/tutorials/operations.md), [offline Docker demonstration](docs/tutorials/runtime-assessment.md) and [machine-readable findings](validation/readiness/assessment.json).

**[Norwegian CKM variants](docs/research/norwegian-ckm.md)** include 250 published national archetypes with Bokmål terms. Use the [versioned index](validation/norway/archetypes.tsv) and [private review commands](validation/norway/README.md) to check the actual wording. Nynorsk coverage remains incomplete. The [opt-in R4 review](docs/research/norwegian-ckm.md#opt-in-review-results) produced six partial drafts from seven templates. The [private review copies](docs/research/norwegian-ckm.md#private-r4-review-copies) address all 42 validator warnings. [Private Bokmål pages](docs/research/norwegian-question-context.md) show what was omitted around self-registration and SYSVAK questions. [Clinical chemistry remains blocked](docs/research/norwegian-chemistry-defaults.md). Two defaults could be ten times too large. Neither draft establishes the intended values.

**Milestone 9 adds [Helsenorge review](docs/tutorials/milestone9-helsenorge.md).** Select this optional service explicitly. Structor, Refero, the [Skjema test client](docs/mappings/helsenorge-tasks.md#skjema-test-client) and Helsenorge repository conventions apply only here. Generic Norwegian models remain independent. Prepare synthetic FHIR R4 drafts in Bokmål, Nynorsk and English and [compare editor exports](docs/mappings/helsenorge-authoring.md). Compare a response with its exact form and inspect a Task or attached variants. All operations run locally. [Published draft errors and renderer differences](docs/research/milestone9-validation.md) prevent a production compatibility claim.

**Try the [local conversion workbench](docs/tutorials/milestone8-workbench.md).** Inspect a synthetic vital-signs template alongside its generated Questionnaire. Select a measurement to see which constraints survived, fill in a draft response and compare a fresh return conversion. Import an independently authored Questionnaire to examine a proposed openEHR model.

[![Bridge showing the systolic pressure mapping and unenforced constraints](docs/tutorials/images/workbench.png)](docs/tutorials/milestone8-workbench.md)

Run from a trusted Linux checkout with Java 21, Python 3.12, Node 24, npm and curl. The first two commands acquire dependencies.

```sh
python3 scripts/core.py --fetch build
npm ci --prefix web --ignore-scripts --no-fund --no-audit
npm run build --prefix web
python3 web/server/serve.py
```

Open **http://127.0.0.1:4173/** on the same workstation. Keep it private and use synthetic data only. See [optional readers and local API](web/server/README.md), [design decisions](docs/adr/0012-local-workbench.md) and [browser and validator results](docs/research/milestone8-validation.md).

**Local semantic mapping.** [Compare two “Asthma” items](docs/tutorials/milestone7-semantic.md) from personal and family history. Both match the label and structure. Only one has the matching question code. Review the evidence, reproduce a synthetic approval and check the exported rules with the existing reuse planner. Clinical meaning still requires human assessment.

**Local SDC workflows.** [Follow the walkthrough](docs/tutorials/milestone6-sdc.md) to prefill an R4 response from synthetic openEHR data, check edits and produce a new draft Composition. Separate forms demonstrate initial and calculated answers, enablement and review-only FHIR extraction. Keep the transaction previews offline.

**Clinical data conversion.** Two versioned mappings connect completed FHIR R4 QuestionnaireResponses to draft openEHR Compositions. Try [the walkthrough](docs/tutorials/milestone5-data.md) to see how repeated answers, a missing value and decimal precision survive conversion. Keep the execution context with each result. These examples have no clinical approval.

**Definition conversion.** Inspect selected OPT, ADL and OET models, project review drafts to FHIR R4, R4B or R5 and read independently authored forms from those releases. A separate inspector checks selected STU 3 and STU 4 SDC extensions on R4. Strict mode blocks conversion where clinical equivalence is unproved. Extended drafts can lose codes and constraints even when they pass independent validation. Use synthetic definitions only.

## Conversion notices

Conversion reports between openEHR and FHIR include a [FHIR OperationOutcome](contracts/conversion-warning.json). A host application can display this warning or use the code in its own review policy.

> The openEHR–FHIR SDC Bridge is not intended for use as a medical device. Conversion may change or omit information. Check the result against the source before use.

Read `report.operationOutcome` on the conversion result. Match `issue[].details.coding[]` by system `https://github.com/helgaarm/bidirectional-opeEhr-template-fhir-sdc-bridge#conversion-notices`, version `1.0.0` and code `BRIDGE_CONVERSION_REVIEW`. This project code is carried in a standard FHIR issue with severity `warning` and issue type `informational`. It contains no patient data. Always check the result status, losses and validation findings separately.

The [Java, Node.js and .NET clients](examples/notice/) check the exact notice, including the coding system, version and text. The [display catalogue](contracts/conversion-warning-display.json) provides English, Norwegian Bokmål and Norwegian Nynorsk. Only the host presentation changes. The downloadable result keeps its original English notice.

To check the warning independently, [run the HL7 FHIR Validator with the matching R4, R4B or R5 profile](profiles/conversion-warning/README.md). The optional profile checks the exact coding, version and review text. Verify the converted artifact separately.

For hosts that need terminology verification or a readable FHIR copy, [use the optional ValueSet and profiles](profiles/conversion-warning/review.md). The original receipt retains one narrative warning. The separate review copy preserves its entire issue and passed the selected profiles with zero findings beyond `All OK`.

[Verify the code with a local terminology server](profiles/conversion-warning/terminology.md) or review [external service options](profiles/conversion-warning/terminology.md#can-i-use-an-external-service). In a [public design-time test](profiles/conversion-warning/terminology.md#public-trial), HL7’s R4 and R5 endpoints accepted the unchanged code when supplied with the bridge dictionary. The code alone was unresolved. Keep the host version check, since a server can accept an omitted version.

The [HAPI R4B trial](profiles/conversion-warning/terminology.md#hapi-r4b-trial) left the code unverified. Keep the local profile and host checks. See [how to handle the warning](docs/specifications/conversion-warning.md) for the standalone Helsenorge report, code examples and replay of older results. The notice was added after the first source preview.

## Start here

- [Norwegian modelling evidence](docs/research/norwegian-modelling.md), [profile rules](docs/mappings/helsenorge.md) and [validator results](docs/research/helsenorge-validation.md)
- [Helsenorge panel](docs/mappings/helsenorge-panel.md) and [local Java, Node.js and .NET clients](examples/helsenorge-clients/)

- [Project status, tests and limitations](PROJECT_STATUS.md)
- [Discovery and review contract](docs/mappings/semantic-review.md), [ConceptMap evidence](docs/mappings/semantic-terminology.md), [optional suggestion interface](docs/mappings/semantic-advice.md), [Java, Node.js and .NET clients](examples/semantic-clients/) and [validation results](docs/research/milestone7-validation.md)
- [SDC operations](docs/adr/0010-sdc-runtime.md), [source and edit policies](docs/mappings/sdc-population.md), [expression examples](docs/mappings/sdc-expressions.md), [Java, Node.js and .NET clients](examples/sdc-clients/) and [validation results](docs/research/milestone6-validation.md)
- [Clinical data mapping](docs/mappings/clinical-data.md), [validation and limitations](docs/research/milestone5-validation.md), [two synthetic cases](examples/data/) and [Java, Node.js and .NET clients](examples/data-clients/)
- [Milestone 4 walkthrough](docs/tutorials/milestone4-formats.md), [mapping rules](docs/mappings/definition-forms.md), [SDC checks](docs/mappings/sdc-versions.md) and [measured results](docs/research/milestone4-validation.md)
- [Reverse guide](docs/tutorials/milestone3-reverse.md), [existing model review](docs/mappings/archetype-reuse.md), [independent OPT checks](validation/reverse/), [candidate archetypes](validation/archetype/) and [round-trip differences](docs/research/roundtrip-results.md)
- [Conversion guide](docs/tutorials/milestone2-conversion.md), [mapping rules](docs/mappings/web-template-r4.md), [Java/Node/.NET examples](examples/integration/) and [independent R4 validation](docs/research/milestone2-validation.md)
- [Executed Java/TypeScript/.NET comparison](docs/comparison/decision.md) and [ADR 0005](docs/adr/0005-milestone1-java-contract-core.md)
- [Canonical model contract](docs/specifications/canonical-model-v1.md), [JSON Schemas](schemas/) and [generated types](contracts/)
- [Architecture and Mermaid diagrams](docs/architecture/overview.md)
- [Research and evidence](docs/research/references.md), [feasibility](docs/research/feasibility-assessment.md) and [mapping matrix](docs/mappings/feature-matrix.md)
- [Supported features](docs/specifications/support-matrix.md) and [roadmap](docs/architecture/roadmap.md)

## Run the reference library

Requires Java 21, Python 3 and curl for initial acquisition. The acquisition command downloads only seven pinned runtime JARs and verifies their SHA-256 values. Later runs use the local cache without network requests.

```sh
python3 scripts/core.py --fetch test
form=examples/reverse/inputs/medication-intake.json
python3 scripts/core.py reverse "$form" extended 2026-12-18 > draft.json
python3 scripts/core.py explain-reverse "$form" draft.json
python3 scripts/core.py export-opt "$form" draft.json > draft.opt
python3 scripts/core.py inspect examples/conversion/measurements.json
python3 scripts/core.py convert examples/conversion/measurements.json extended 2026-12-18 > result.json
python3 scripts/core.py validate-conversion examples/conversion/measurements.json result.json
python3 scripts/core.py explain examples/conversion/measurements.json result.json
python3 scripts/core.py validate model examples/canonical/temperature.json
python3 scripts/core.py validate registry examples/registry/draft.json
python3 scripts/core.py assess examples/canonical/temperature.json examples/registry/draft.json forward strict 2026-12-18
```

The assessment exits **3** with a `blocked` report in this example. It inventories canonical properties and records missing implementation; it does not convert them. No target, semantic or behavioural success is inferred from shape validation. See the [contract guide](docs/specifications/canonical-model-v1.md) for API, exact rule selection, generated types, validation layers, dependency locks and migration policy.

## Discovery experiment

The original dependency-free Node.js experiment remains separate:

```sh
node --test tests/poc.test.mjs
node poc/cli.mjs examples/poc/template.json --answers examples/poc/answers.json
```

See the [PoC guide](docs/tutorials/proof-of-concept.md) for the public temperature model, synthetic answers and independent R4 validation. The real-model preview retains only four of nineteen nodes. It does not create an openEHR Composition, prove semantic round-trip equivalence or claim SDC conformance.

## Principles and boundaries

Clinical structure and form presentation remain separate. Constraints, units, context, terminology, expressions and provenance must not disappear silently. A source attachment is not semantic equivalence. The deterministic core does not require AI; every AI clinical suggestion requires human approval before entering an approved mapping registry.

The local workbench has no production API, general-purpose bidirectional converter or CDR integration. It has no authentication. Never supply real patient data or production credentials. The owner authorized synchronization to main and this source prerelease with known issues. Clinical use, bundled distribution and future releases require separate decisions.

Read [AGENTS.md](AGENTS.md), [CONTRIBUTING.md](CONTRIBUTING.md), [security](SECURITY.md) and [licensing](docs/research/licensing-analysis.md). The existing [MIT licence](LICENSE) remains unchanged. Third-party software, clinical models and terminology have separate rights.
