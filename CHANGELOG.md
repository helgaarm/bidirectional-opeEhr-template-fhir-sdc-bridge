# Changelog

## Unreleased

- Extended the [isolated pilot](docs/tutorials/independent-pilot.md) to two independently authored 0.3.0 models. Added two family interviews, a three-event OBSERVATION, two partial R4 Observation previews, explicit absence and timing checks and a separate HL7 group-minimum control. The generic converters and released preview are unchanged.

- Connected one [synthetic Measurement notes pair](docs/tutorials/connected-pilot.md) across the bridge API, Blaze R4 and EHRbase with temporary PostgreSQL storage. Added an isolated restart, version and wrong-EHR checks, explicit precision recovery, prefill checks and an automated comparison of [redacted evidence](validation/pilot/evidence.json).

- Recorded the [HAPI R4B trial](profiles/conversion-warning/terminology.md#hapi-r4b-trial). The server could not verify the unchanged vocabulary. Added offline checks for unknown dictionaries and processing failures.

- Tested the [unchanged warning vocabulary with HL7’s public R4 and R5 service](profiles/conversion-warning/terminology.md#public-trial). Added offline checks for the exact request bytes and results. The bridge still runs without a public service.

- Verified the unchanged conversion warning on [isolated R4 and R5 terminology endpoints](profiles/conversion-warning/terminology.md). Added installed and inline vocabulary checks, version fallback controls and guidance for hosted services.

- Added [optional warning verification with a local ValueSet](profiles/conversion-warning/review.md). The bound profile checks the original receipt without terminology warnings. A separate readable copy passes the view profile without narrative warnings. The original notice, host contract and generated clinical artifacts are unchanged.

- Added an [illustrated guide](docs/tutorials/using-the-bridge.md) for both model directions and a separate completed-response example.
- Added [draft R4, R4B and R5 warning profiles](profiles/conversion-warning/README.md) and offline HL7 checks. Each release rejected 30 altered notices. Conversion output and the local system URI are unchanged.

- The three host examples now reject incomplete and altered conversion warnings. The workbench uses an explicit language selection for Helsenorge projection messages. English, Bokmål and Nynorsk display strings are available to other hosts. The notice in the saved result is unchanged.

- Added a [machine-readable review warning](docs/specifications/conversion-warning.md) to cross-standard model and data reports in both directions. The workbench displays it and the Java, Node.js and .NET examples expose its code.
- The new field is mandatory on these reports. Keep historical receipts and replay them using their original code revision. Regenerate reports from source for the updated bridge. The native artifacts and existing review gates are unchanged.

## 0.1.0-preview.1 · 19 December 2026

First project-wide [source preview](docs/releases/v0.1.0-preview.1.md). The [clinical review](docs/clinical/disposition.md) records which coding and identity decisions apply to the synthetic examples and which workflows still require reconciliation.

- Reject conflicting coded options, withhold ambiguous reuse, check scoped UCUM displays and enforce the patient respondent on the full family record.
- Check event chronology, reject invisible answer text in the reviewed paths and correct the synthetic self-report participant. Keep the prior inconsistent sample as an executable control.
- Show coding identity, unit limitations and omitted repeat positions in the workbench. Check expression returns, source versions and Helsenorge associations before export.
- Recheck the private image, dependency inventory and Ubuntu findings. Runtime distribution, clinical deployment and independent clinical sign-off remain open.

### Milestone 11

Updated seven Ubuntu packages in the [synthetic container](docs/security/image-inventory.md) using a signed, dated snapshot. Added offline verification of the full installed package list and all 344 reviewed Ubuntu version comparisons. The earlier vulnerable versions still trigger all six notices in regression tests.

Added [exclusive family-history choices](docs/mappings/family-interview.md) to the local workbench, Java library and CLI. Review and download require explicit selections and a successful replay in both directions. The generic preview, expression engine and reverse projection reject marked forms. Added [independent record checks](docs/research/independent-records.md), [repeated measurement controls](docs/research/repeated-details.md) and a [review procedure for legacy imports](docs/specifications/import-migration-review.md). Clinical authority and publisher evidence remain outstanding.

Added [read-only SDC declaration checks](docs/mappings/sdc-publication.md). `scoped check-sdc` identifies the missing URL and version algorithm separately. `scoped compare-sdc` checks independently pinned files and refuses other changes. The activity interview remains blocked. Independent import now compares items without generating a temporary canonical or comparison rule.

Added [independent family-history checks](docs/research/independent-family-review.md) for repeated identities, events and explicit absence. Corrected the respondent in the review guide. Added `scoped narrate` and `scoped extract-narrative` for a separate review copy of one English activity draft. Verified its text and three response summaries in Chromium. The original draft keeps its warning and both versions still fail two SDC requirements.

Added a [ten-case SDK investigation and paired FHIR warning controls](docs/research/validation-diagnostics.md). The [opt-in family-history narrative](docs/mappings/family-composition.md#check-a-narrated-response) is checked in both directions. The original transfers, warnings and 18 altered records remain reproducible. A [separate scoped check](docs/research/validation-diagnostics.md#check-the-earlier-scoped-forms-separately) covers the exact UCUM 2.2 pair and four refusals.

Added [full COMPOSITION review](docs/mappings/family-composition.md) for the historical family interview. The new execution contract binds explicit header values to the reviewed patient, model and sample. The [offline checks](docs/research/composition-validation.md) validate three complete records and their linked responses. All 18 adverse changes were refused, including 11 that passed the SDK. The template remains a draft and clinical use is blocked.

Added [explicit absence review](docs/mappings/explicit-absence.md) for one optional details collection and a Boolean child. Transfer a pinned Questionnaire and in-progress response to an OPT draft and ITEM_TREE fragment, or return through the neutral model. The [original example and seven-state controls](docs/research/absence-validation.md) keep false, absence, explicit empty and versioned reasons separate. Strict mode and the original writer refusals remain in effect.

Added [bidirectional definition review](docs/mappings/scoped-review.md) between ClinicalModel 0.3.0, a constrained openEHR OPT XML v1 subset and FHIR R4 Questionnaires checked against SDC STU4. Inspect, import, project, transfer and replay exact pairs offline. [The results](docs/research/scoped-validation.md) cover four Questionnaires, four generated OPTs, two independent inputs and refusal of a family-history constraint in both formats. Extended mode requires a pinned companion for return. Strict mode refuses external dependencies.

Added [ClinicalModel and ClinicalSample 0.3.0](docs/specifications/clinical-model.md). Use `inspect-clinical` for the revision and structural row budget and `check-clinical` for typed synthetic occurrences. Three examples exercise event ownership, point and interval time, collection and value absence, count ranges and per-unit precision. Both original paired writers refuse this version and report the affected paths. Earlier versions retain their own checks.

Added [independent clinical authoring](docs/specifications/authoring-model.md) in Java with generated Java, TypeScript and .NET contracts. A clinical definition can supply a custom form or request a proposed layout. The review path generates paired R4 and OPT drafts, exposes losses and compares revisions directly. Three synthetic pairs passed structural checks with one offline language warning. The fourth case preserves its unsupported measurement constraints in the source and withholds both targets.

## Unreleased — Milestone 10

Added [private context notes](docs/research/norwegian-question-context.md) for self-registration and SYSVAK with two offline Bokmål pages. The notes account for all 31 omitted elements. All 29 questions and their options remain unchanged. The bridge detects a misplaced note that passes base R4 validation. Clinical use and redistribution remain blocked.

Traced [chemistry defaults 2 and 6](docs/research/norwegian-chemistry-defaults.md) across two CKM drafts and six archetype versions. Added offline XML and number-parsing checks for the possible tenfold discrepancy. The intended values remain unconfirmed. Conversion behaviour is unchanged.

Added an [offline chemistry comparison](docs/research/norwegian-ckm.md#clinical-chemistry-safety-review) and [private R4 review package](validation/norway/README.md#verify-the-private-review-package). Two source discrepancies keep chemistry blocked. Six separate copies and four scoped dictionaries passed base R4 checks without warnings. The package traces missing sibling context for 18 questions and preserves the original results.

Added [opt-review 0.1.0](docs/adr/0015-opt-review.md) for source-specific R4 drafts. Five more Bokmål templates yield partial drafts. Self-registration now shows 18 local choices. Chemistry defaults remain withheld. The default policy is unchanged.

Indexed [Norwegian CKM variants](docs/research/norwegian-ckm.md) with offline source review, independent Archie comparisons, seven operational template checks and a partial Bokmål R4 draft rehearsal. No change to conversion rules.

Added [licence and archive evidence](docs/security/licensing-follow-up.md), an [image inventory](docs/security/image-inventory.md), Node and project notices in the synthetic image and a separate distribution refusal. The expanded OSV check covers 421 current versions. The initial inspection found four Ubuntu security notices in the pinned base.

Corrected the runtime classification of six Python dependencies and generated separate [workbench inventories](docs/security/dependency-assessment.md#workbench-configurations) for the base and reader-enabled configurations.

Added [source-only clinical review sheets](docs/clinical/independent-inputs.md) for 13 synthetic scenarios. Independent approval remains outstanding.

Added the [production readiness assessment](docs/research/milestone10-readiness.md), safety counterexamples, clinical review packet, security controls, performance sample, CycloneDX inventory, licence and advisory checks, clean rebuild comparison and an offline [Docker rehearsal](docs/tutorials/runtime-assessment.md). Updated the Java core’s Jackson parser and databind from 2.22.1 to 2.22.4 and restricted launcher diagnostics and dependency acquisition. Refresh the locked core cache with `python3 scripts/core.py --fetch build`.

The [security follow-up](docs/security/milestone10-follow-up.md) updates the optional Java readers and TypeScript XML comparison, retires the Refero 24.1.2 test installation and gives the Helsenorge Structor mapper a separate lock. The launchers check cache files and JAR manifests. The workbench limits worker replies while reading them. Historical advisory controls remain in the evidence.

**No production release.** Use only synthetic data. Clinical and security reviews, operating controls and redistribution rights remain open.

## Unreleased — Milestone 9

Helsenorge policy 1.1.0 adds [Structor comparison](docs/mappings/helsenorge-authoring.md), replayable authoring examples, two Refero test versions and explicit Boolean intent findings. The checks are specific to Helsenorge. Generic Norwegian-language conversions run independently.

Added the isolated [Helsenorge R4 review profile](docs/tutorials/milestone9-helsenorge.md), trilingual drafts, CLI, local workbench panel, response and Task checks, replay, examples and [test evidence](docs/research/milestone9-validation.md). The profile withholds strict exports. Published source defects and public renderer behaviour leave NHN compatibility unresolved. No service connection or production use.

## Unreleased — Milestone 8

Added a [local React and TypeScript workbench](docs/tutorials/milestone8-workbench.md) with side-by-side mappings, draft change proposals, semantic review, form preview, model comparison and exact downloads. The loopback server uses existing bridge readers and replay policies. Optional native readers also support R4 candidate archetype export. Added Chromium, defensive transport and [independent R4 checks](docs/research/milestone8-validation.md). Unlinked responses carry no evidence that the answers belong to a particular Questionnaire.

## Milestone 7

Added [local archetype discovery and mapping review](docs/tutorials/milestone7-semantic.md) for independent R4 forms and supplied WT 2.3 definitions. The bridge checks versioned question codes and optional ConceptMap assertions, retains alternatives and compiles complete synthetic decisions to review-only references. The existing reuse checker now refuses inconsistent data containers within one entry or event. Added an optional local ranking interface with a test provider, three client examples and [independent validation evidence](docs/research/milestone7-validation.md).

## Milestone 6

Added [six local SDC operations](docs/tutorials/milestone6-sdc.md). The bridge checks captured AQL results, prepopulates synthetic R4 responses, protects submitted answers, evaluates bounded expressions and produces separate native openEHR or FHIR extraction previews. Added replay, field-level review, Java, Node.js and .NET examples and [independent validation](docs/research/milestone6-validation.md). No network endpoint, patient identity verification, clinical approval or repository write is included.

## Milestone 5

Added [two synthetic instance mappings](docs/mappings/clinical-data.md), FHIR R4 QuestionnaireResponse JSON and XML, openEHR Composition JSON and XML, restricted FLAT, explicit context, occurrence traces, replay checks and Java, Node.js and .NET integration examples. [Fourteen round trips](docs/research/milestone5-validation.md) matched the tested values and structure. Independent validators accepted some intentionally altered records, so the bridge also checks the exact model, units and numeric representation. Clinical approval remains open.

## Milestone 4

Added [versioned model readers and projectors](docs/tutorials/milestone4-formats.md) for bounded OPT XML v1, ADL 1.4, ADL 2.0.6, experimental single-entry OPT2 text and OET 1.0.1. Added R4B and R5 import and draft storage, explicit release controls, source replay, local coded options, translations, occurrence constraints and static R4 SDC 3.0.0 and 4.0.0 review. [Three direct OPT round trips](docs/research/milestone4-validation.md) retain required and repeat flags on the tested items. All three lose a versioned item code. No clinical approval or SDC runtime is included.

## Milestone 3

Added a bounded R4 Questionnaire importer, explicit review of references to existing clinical models and a draft answer storage strategy. The local CLI and Java library now produce review reports, loss manifests and unmanaged OPT XML v1 drafts. A separate tool generates draft ADL2 entries. Added [independent checks and round-trip results](docs/research/roundtrip-results.md), synthetic forms, tampering tests and Java, Node and .NET reverse examples. Strict generic conversion blocks. All clinical proposals remain unapproved.

## Milestone 2

Added separate Java Web Template 2.3 importer and base FHIR R4 exporter using the canonical clinical/form model, deterministic link IDs, an explicit mapping policy, structured and human-readable loss reports, source replay verification and guarded CLI commands. Strict mode blocks incomplete clinical conversion; extended output remains a review-required draft. Added synthetic regression fixtures, Java/Node/.NET integration examples, independent schema and HL7 validator checks. No SDC, reverse-conversion or clinical-equivalence claim.

## Milestone 1

Executed a 12-case Java/TypeScript/.NET parser comparison with independent XSD evidence. Added three experimental canonical/mapping/report schemas, a Java contract validation and selection library, generated Java/TypeScript/C# DTOs, synthetic fixtures, bounded assessment reports and reproducible tests. No new clinical conversion or production conformance is claimed.

## Milestone 0 — discovery

Initial standards and ecosystem research, architecture and mapping proposals, prioritized roadmap, and a deliberately limited local proof of concept. No production release or comprehensive standards-support claim.
