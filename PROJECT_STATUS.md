# Project status

**Norwegian video guide.** The [workbench demo](docs/media/workbench-demo-nb.mp4?raw=true) shows the synthetic mapping workflow in 6 minutes and 22 seconds with a Norwegian synthetic voice and visible Bokmål captions. The [chapter guide and subtitles](docs/media/README.md) accompany the [step-by-step walkthrough](docs/tutorials/workbench-demo.md). The recording uses the source from [`693325c`](https://github.com/helgaarm/bidirectional-opeEhr-template-fhir-sdc-bridge/commit/693325c326bdbe3ce59417948b2fb66ccbebba28). Converter scope and release status are unchanged.

**Mapping demo image · 20 December 2026.** The integrated Java mapping code changes the synthetic Docker application layer, so its exact image pins and linked inventory evidence have been refreshed after a private byte review. The previous `main` image was reproduced first. Two uncached builds of the updated source produced the same [verified archive](docs/tutorials/runtime-assessment.md#verify-the-image), preserving the first seven layers, dependencies and notices. The application adds four sources and 15 classes; only `Bridge` and `SchemaChecks` changed among existing sources and classes. The isolated SDK, SDC, HL7 and preview exercise retained zero validator errors and five known warnings. All 14 packaging controls, 82 rights checks and 11 readiness checks passed. Both production and distribution gates still refuse use. See the [image inventory](docs/security/image-inventory.md) for the unchanged package and security-review scope.

**Mapping demo and user guides.** The [Norwegian demo](docs/tutorials/workbench-demo.md) follows the integrated flow from **Help → Start mapping demo** through both instance directions, return comparison, one-way registration, batch outputs and package reopening. The [main user guide](docs/tutorials/using-the-bridge.md), [workbench guide](docs/tutorials/milestone8-workbench.md), [mapping guide](docs/tutorials/workbench-mapping.md), in-app Help and setup instructions now distinguish model projection from instance conversion and saved definitions from unsaved answers. Screenshots show the current synthetic mapping and trial views. Converter scope, dependencies and release status are unchanged.

**Integrated workbench mapping · implementation for PR #19.** The [mapping flow](docs/tutorials/workbench-mapping.md) now shares the existing Workspace, model readers, semantic review, preview, Java core, local API and exports. It registers independent forward/reverse routes, qualified field bindings and immutable revision locks; saves and revalidates definition-only packages; and plans, runs and return-tests the two existing synthetic agreements. Grouped batches require explicit event membership and verify every output before export. Unknown supported definitions can be inspected, registered and projected; a report alone supplies only observed structure. General split/merge and arbitrary instance adapters remain unavailable, with explicit blocked results. Seven schemas and generated Java/TypeScript/.NET contracts are in the normal build and CI pipeline. See [ADR 0035](docs/adr/0035-integrated-workbench-mapping.md), [implementation checks](docs/research/workbench-mapping-validation.md) and the [roadmap](docs/architecture/roadmap.md). Clinical decisions and release status remain unchanged.

**Norwegian guide · ClinicalModel 0.3.0.** The [Bokmål guide](docs/tutorials/mellommodellen.md) explains the model and sample with UML class and sequence diagrams. It follows two-way family-history transfers, measurement times and absence reasons, and two independent activity definitions. The examples were checked against the synthetic fixtures, both mapping replays and the connected 0.3.0 pilot. The guide documents the existing limits on clinical use and distinguishes the earlier Measurement notes agreement.

**Independent model pilot · 20 December 2026.** The [0.3.0 exchange](docs/tutorials/independent-pilot.md) covers family history and repeated measurements. [ADR 0034](docs/adr/0034-connected-clinical-models.md) records the closed test agreement and its limits. The [redacted results](validation/pilot/independent-evidence.json) preserve the distinction between complete sample returns and two limited Observation previews.

**Connected pilot · 20 December 2026.** The [one-pair pilot](docs/tutorials/connected-pilot.md) exercised real local Blaze R4, EHRbase and PostgreSQL with fixed synthetic data. [ADR 0033](docs/adr/0033-connected-measurements.md) limits all writes to ephemeral test services. The released preview, clinical review requirements and distribution limits remain unchanged.

**After preview 1 · 19 December 2026.** [Conversion notice 1.0.0](docs/specifications/conversion-warning.md) is in the current source. Both directions emit a FHIR `OperationOutcome` for the host to use. [ADR 0029](docs/adr/0029-conversion-warning.md) keeps the notice separate from clinical content and from loss, validation and approval decisions. The published preview remains unchanged.

**Source preview 0.1.0-preview.1 · 19 December 2026.** The owner approved synchronizing the whole reviewed project to main and publishing [the source preview with known issues](docs/releases/v0.1.0-preview.1.md). The [project-wide clinical review](docs/clinical/disposition.md) covers the [supported workflows](docs/specifications/support-matrix.md) through [Milestone 11](docs/research/milestone11-review.md). Only synthetic, offline evaluation is in scope. Independent clinical review, the activity publisher’s canonical URL and version algorithm, clinical writes, deployment and runtime redistribution remain open.

## Completed work

| Milestone | Delivered |
|---|---|
| 0 | [Research](docs/research/), [architecture proposal](docs/architecture/overview.md), feasibility, mappings and a Node proof of concept |
| 1 | [Java, TypeScript and .NET comparison](docs/comparison/decision.md), [canonical contracts](docs/specifications/canonical-model-v1.md), Java library, generated types and rule selection |
| 2 | [Web Template 2.3 → R4](docs/tutorials/milestone2-conversion.md), source replay, reports and [independent validation](docs/research/milestone2-validation.md) |
| 3 | [R4 JSON import](docs/mappings/questionnaire-import.md), [model reuse review](docs/mappings/archetype-reuse.md), [draft OPT XML v1](docs/mappings/draft-opt.md), [ADL2 entry generation](validation/archetype/) and [three model round trips](docs/research/roundtrip-results.md) |
| 4 | [Definition adapters and CLI](docs/tutorials/milestone4-formats.md), [R4B and R5 conversion](docs/mappings/fhir-versions.md), [SDC inspection](docs/mappings/sdc-versions.md) and [measured losses on OPT readback](docs/research/milestone4-validation.md) |
| 5 | [Local data conversion](docs/tutorials/milestone5-data.md), [versioned mappings and losses](docs/mappings/clinical-data.md), [Java, Node.js and .NET clients](examples/data-clients/) and [independent checks](docs/research/milestone5-validation.md) |
| 6 | [SDC walkthrough](docs/tutorials/milestone6-sdc.md), [population policy](docs/mappings/sdc-population.md), [AQL capture](docs/mappings/sdc-aql.md), [typed expressions](docs/mappings/sdc-expressions.md), [Observations](docs/mappings/sdc-observations.md), [MedicationStatement and Condition](docs/mappings/sdc-statements.md), [three clients](examples/sdc-clients/) and [validation evidence](docs/research/milestone6-validation.md) |
| 7 | [Semantic walkthrough](docs/tutorials/milestone7-semantic.md), [local archetype search](docs/mappings/semantic-index.md), [directional terminology](docs/mappings/semantic-terminology.md), [review and rule export](docs/mappings/semantic-review.md), [optional local suggestions](docs/mappings/semantic-advice.md), [three clients](examples/semantic-clients/) and [test evidence](docs/research/milestone7-validation.md) |
| 8 | [React workbench](docs/tutorials/milestone8-workbench.md), [local server](web/server/README.md), [form preview](docs/mappings/workbench-renderer.md), [mapping decisions](docs/mappings/workbench-review.md), [model comparison](docs/mappings/workbench-comparison.md), downloads and [validation](docs/research/milestone8-validation.md) |
| 9 | [Helsenorge R4 drafts](docs/tutorials/milestone9-helsenorge.md), [authoring comparisons](docs/mappings/helsenorge-authoring.md), [Norwegian terminology and translations](docs/research/norwegian-modelling.md), [workbench](docs/mappings/helsenorge-panel.md), [QR checks](docs/mappings/helsenorge-response.md), [Task inspection](docs/mappings/helsenorge-tasks.md), [three clients](examples/helsenorge-clients/) and [validation](docs/research/milestone9-validation.md) |
| 10 | [Readiness record](validation/readiness/assessment.json), [counterexamples](docs/clinical/review.md), [security](docs/security/engineering-assessment.md), [performance](docs/research/performance-assessment.md), [dependencies](docs/security/dependency-assessment.md), [advisories](docs/security/advisory-scan.md), [runtime](docs/tutorials/runtime-assessment.md) and [operations](docs/tutorials/operations.md) |
| 11 | [Independent authoring](schemas/authoring-model.schema.json), [two sibling projections](docs/adr/0018-independent-authoring.md), [direct revision comparison](core/src/main/java/org/openehr/bridge/AuthoringDiff.java), [four initial cases](examples/authoring/), [scoped clinical constraints](validation/authoring/constraints.json), [bidirectional mapping evidence](validation/authoring/scoped-evidence.json), [family-history return checks](validation/authoring/absence-evidence.json), [full COMPOSITION validation](docs/research/composition-validation.md), [optional English narrative review](docs/adr/0023-family-validation-diagnostics.md), [independent family and R4 copy review](docs/adr/0024-independent-family-review.md), [SDC publication evidence](docs/adr/0025-sdc-publication-evidence.md), [exclusive choice review](docs/adr/0026-family-interview.md) and [migration review protocol](docs/specifications/import-migration-review.md) |

## Test results

### Connected ClinicalModel and ClinicalSample 0.3.0 pilot on 20 December 2026

The independently written family pair and the original absence sample used the same definitions with different subject assignments. The third exchange used a separately written R4 measurement response. All three preserved the ordered 0.3.0 sample and both native payloads after checked normalization. EHRbase returned all three after an application restart and rejected six cross-EHR reads. The patient, relative, event identities and time precision require the linked context.

All 13 new test groups passed. The offline SDK reported zero RM and template violations. Seven distinct linked R4 resources produced zero errors and 16 warnings. The separate minimum-count control reproduced three errors and five warnings. The two measured events joined correctly in reverse order. No third preview was generated for the unmapped local absence code. The original pilot evidence still matches.

### Connected Measurement notes pilot on 20 December 2026

The bridge API reproduced the draft template, and the headless workbench model collected two readings. After an EHRbase restart, both retrieval paths matched the stored version. The reverse transfer preserved all six answers, eight trace entries and one missing count. EHRbase omitted five type markers and serialized one magnitude at scale one while preserving precision two. The pilot checked those differences before restoring the scale without rounding. The following day's FHIR draft matched the selected source, and changes to a protected height and count were rejected.

All seven [offline test groups](validation/pilot/test_pilot.py) passed. The [connected run](validation/pilot/evidence.json) recorded zero SDK RM or template violations and zero errors with eleven warnings across four R4 files. A [separate Chromium test](web/e2e/forms.spec.ts) produced the same draft digest before completion and coding. The trial uses a fixed synthetic Patient association. Clinical equivalence, live patient matching and operational access controls remain outside this result.

### HAPI R4B public terminology trial on 20 December 2026

[Seven vocabulary-only operations](validation/notice/hapi-r4b-evidence.json) on HAPI’s FHIR 4.3.0 test server left the unchanged warning **unverified**. Two reference requests reported an unknown CodeSystem. The inline dictionary and membership probes returned processing errors and both lookups failed. This does not establish an invalid code. [The trial](profiles/conversion-warning/terminology.md#hapi-r4b-trial) preserves the separate R4 and R5 findings and the R4B offline checks. Four new offline tests passed. No clinical data was sent or resource stored by the bridge.

### Public terminology trial on 19 December 2026

HL7’s public `tx.fhir.org` endpoints for R4 4.0.1 and R5 5.0.0 could not resolve the reference alone. With the bridge vocabulary supplied inline, both confirmed the original coding and ValueSet membership and returned the exact warning definition. [Eight observed operations](validation/notice/public-terminology-evidence.json) cover four requests per endpoint. The only data submitted was the public bridge vocabulary. The service flagged the experimental dictionary at information level. [The trial guide](profiles/conversion-warning/terminology.md#public-trial) distinguishes testing from operational use.

Four offline tests check the request boundaries and results. Neither CI nor conversion contacts the public terminology service. R4B remains unverified on a public server. There is no new clinical approval, public registration or version change.

### Local terminology verification on 19 December 2026

[FHIRsmith 1.2.1](profiles/conversion-warning/terminology.md) returned the original system, version, code and definition on R4 and R5. [The reproducible record](validation/notice/terminology-evidence.json) covers 64 operations in two isolated instances, with installed or request-supplied terminology. Exact validation succeeded, an unrelated code and a case change failed, and a different coding version or URI could not be resolved. Both releases accepted an omitted coding version and a request for ValueSet version `1.0.1`. Keep the original version rules. Both clean runs produced the same evidence. Eight new tests passed.

[ADR 0032](docs/adr/0032-warning-terminology.md) records the separate Blaze R4 result, the stored expansion error and the HL7 CLI refusal of loopback HTTP. The direct FHIR REST checks leave the existing offline results intact. No native R4B server result, public vocabulary availability or integrated CLI result is claimed. No clinical artifact, contract, host behavior or released version changed.

### Local warning vocabulary and narrative on 19 December 2026

[ADR 0031](docs/adr/0031-warning-membership.md) keeps the 1.0.0 issue and all emitted receipts intact. With [the optional binding](profiles/conversion-warning/review.md), only `dom-6` remains on original notices in R4, R4B and R5. A separate generated review copy passed all three view profiles with no errors or warnings. [The evidence](validation/notice/review-evidence.json) covers ten original checks and corresponding copies, 32 receipt refusals and 37 view refusals per release. The binding-only control still accepts an altered version. Every full profile rejects it. Each of the three host languages passed 30 checks, including refusal of a substituted view.

All eight pinned R4B packages lacked the referenced example ValueSet. No replacement HL7 definition was created. The required project binding verifies membership locally. The subsequent [server experiment](profiles/conversion-warning/terminology.md) tested the original URI on two implementations. The baseline and original profile evidence files reproduced unchanged.

### Illustration and independent notice profiles on 19 December 2026

The [illustrated guide](docs/tutorials/using-the-bridge.md) covers both model directions and the separate data workflow. The completed measurements example reproduced the expected review and the returned response XML, including the distinction between a zero and an absent count.

[ADR 0030](docs/adr/0030-warning-profiles.md) adds optional validation outside the conversion engine. [HL7 Validator 7.0.10](validation/notice/profile-evidence.json) accepted all three profile definitions and all ten original notice checks, including seven extracted from synthetic reports. It rejected all 30 changed notices per release. A second offline run matched the evidence byte for byte. All ten notice and profile tests, the 29 checks per host language and the 174 readiness tests passed. Production use and bundled distribution remain blocked.

### Host verification and display languages on 19 December 2026

The [Java, Node.js and .NET examples](examples/notice/) now check the full local notice before reporting its code. All three passed the same 29 cases, including changed coding identities, unexpected text, extra issues and missing fields. All model, data and SDC client comparison scripts passed. [Independent checks](validation/notice/evidence.json) confirmed that base FHIR validation with HL7 Validator 7.0.10 did not distinguish an altered local code or version in any of the three tested releases. The example value set is absent from the R4B core. Keep those findings visible.

The [workbench](docs/specifications/conversion-warning.md#choose-a-display-language) can show a verified projection notice in English, Bokmål or Nynorsk. The Helsenorge panel uses the explicit language tag and checks any nested projection. The generic view stays English. The translations are project examples, subject to language review before adoption. The result, clinical payload and status stay unchanged. Two clean builds reproduced the same workbench, with the previous Java classes and golden output. All 174 readiness tests, five notice contract tests and 35 workbench unit tests passed. All 15 loopback server tests passed with the optional offline readers enabled. The 36-case browser run passed before the final nested-report guard. All 11 Helsenorge browser cases passed after that change, including the additional tampering case.

### Conversion warning on 19 December 2026

The [notice contract](contracts/conversion-warning.json) and six result schemas cover cross-standard model and data conversions, prepopulation and composition extraction. The workbench presents the notice once, including blocked results. The local Java, Node.js and .NET clients demonstrate code-based handling. Keep older receipts with their source revision. Adapt strict readers before using the new result shape.

All 37 core suites, 174 offline readiness tests, 34 Node workbench tests, 35 Chromium scenarios and 984 ordered interview comparisons passed. All 14 instance round trips matched the previous results. Three JVMs reproduced all 4,200 expected benchmark outputs. Removing only the warning restored the previous digests of all six conversion cases. Inspection was unchanged. Two clean builds matched on 139 Java classes, six web files and the golden result. The image inventory and Ubuntu findings are unchanged apart from the new build identifiers. Both release gates still refused production and distribution.

HL7 Validator 7.0.10 found zero errors in the standalone notice for R4, R4B and R5. It flagged the missing narrative and local code system, plus an unresolved example value set for R4B. Removing the required severity or issue type failed in all three versions. The local EHRbase SDK and population rehearsal passed. The generated form and draft still have five separate R4 warnings. The 21 Norwegian CKM checks retained the prior native outputs. Only redacted evidence digests were updated for the private models. The new administrative notice brings the [coding inventory](docs/clinical/disposition.md) to 46 identities and three identifier namespaces.

The independent [workbench R4 check](docs/research/workbench-fhir-validation.md) initially caught a stale digest for the complete vital signs report. Rerunning the validator confirmed identical resource bytes and messages. Only the report digest and its evidence reference changed. All four staging tests passed.

### Project-wide clinical and coding review on 19 December 2026

The [decisions](docs/clinical/disposition.md) and [ADR 0028](docs/adr/0028-clinical-review-boundaries.md) cover both directions of model and data exchange, SDC behaviours and workbench presentation. The reviewed synthetic fixtures contain 45 distinct coded identities plus three identifier namespaces. The registry cross-check covers all twelve mapping files. No new terminology equivalences or clinical approvals were inferred.

The Java suites passed, including 714 full-record checks, 168 scoped FHIR checks, 204 population checks and 377 Observation checks. Five model safety tests, six definition controls and five coding controls passed. The [29 CLI calls](docs/clinical/review.md) produced 13 review outputs, three discovery reports and 13 refusals. The [29 SDC fixture checks](docs/clinical/sdc-coding-review.md) independently reproduced zero errors and 68 warnings. The host runtime passed RM, Web Template, replay and isolation checks. Its separate R4 example retained five warnings and zero errors. The two SDC publication errors belong to a different form.

All 174 offline readiness tests passed. Both product refusal gates returned exit 2. Two clean builds matched on 138 Java classes, six web files and the golden example. The [revised image](docs/security/image-inventory.md) has a new application layer and the same seven earlier layers. The package and Ubuntu assessments retain the same risk decisions. Historical Docker IDs below refer to prior builds. The [new tar and config](docs/tutorials/runtime-assessment.md#verify-the-image) are the current comparison points.

The 33 Node tests, 33 local Chromium scenarios and the web build passed. See the [browser review](docs/clinical/workbench-safety-review.md) for the tested behaviours and their limits. Use the GitHub workflow run on the exact source revision for hosted results.

### Draft PR #18 reproducible image and mitigation review on 2026-12-19

The [packaging step](docs/adr/0027-reproducible-synthetic-image.md) verifies the raw build and produces an untagged archive with a pinned digest. Both historical layouts reconstructed from the local save gave byte-identical output. The independent image reader reproduced the complete 245-component SBOM, and the resulting image reproduced all six historical Docker IDs. The offline suite passed 169 tests, including 14 wrapper and packaging controls. Both readiness refusals held. CI now requires two uncached builds and a verified Docker load before the isolated exercise.

Fresh Canonical responses matched all six prior records. The [mitigation review](docs/security/ubuntu-mitigations.md) prioritizes a separate runtime trial without the curl dependency chain. The current software and all six findings remain in place. Seven [readiness requirements](validation/readiness/assessment.json) remain open, including clinical review, mapping approval, secure operations, rights, capacity and two Ubuntu reviews. No production or distribution approval follows from reproducibility.

### Draft PR #18 package coverage and image identity on 2026-12-19

The [coverage review](docs/security/ubuntu-coverage.md) traced all 62 binaries without Ubuntu notice thresholds to 50 source versions and to signed archive indexes. Of these, 59 had no matching CVE test. Three matched presence tests for six medium-priority records. Canonical deferred four and marked two ignored for Noble. No fixed version was listed. Review remains mandatory before distribution.

All 150 local checks passed across the wrapper, security, advisory, inventory, rights, clinical and readiness suites. Both refusal gates held. The full source replay, private image and Node archive checks and local build fingerprint replay passed. The [build replay](docs/security/ubuntu-coverage.md#why-the-docker-ids-need-separate-evidence) reproduced six logged Docker IDs on `1b3b3f9`, `77145b9` and `9a5c4ab`. Five needed directory timestamp changes. The sixth also needed a different archive order and seven redundant directory headers. All measured file contents and the installed package database matched the local image. The build itself is unchanged. Cross-builder byte reproducibility remains open.

### Draft PR #18 Ubuntu remediation on 2026-12-19

The [patched synthetic image](docs/security/image-inventory.md) updates login, passwd, dpkg, perl-base and wget. The refreshed Noble feed added curl and libcurl4t64 and raised the Perl threshold. The old versions reproduced eight matches across six notices. The actual rebuilt image returned [zero candidates](validation/readiness/rights/image/usn.json) from 344 comparisons covering 83 of 145 binaries. The other 62 have no matching threshold. The [offline replay](validation/readiness/rights/image/notices.py) checks the recorded inventory against the full pinned set of applicable version limits.

Two uncached builds and one subsequent build agreed on image ID `d5b369260afb256123342b4fa7f8e0bf0c66598d28751d86855346d8fbf3d16a`. VFS ran out of space starting a container after the paired builds. The separate [isolated run](docs/tutorials/runtime-assessment.md) on the same ID passed SDK checks and HL7 validation with zero errors and five expected warnings. All 135 local tests across the wrapper, security, advisory, inventory, rights, clinical and readiness suites passed. The 245-component image inventory passed CycloneDX 1.6 schema validation. Distribution and production remain blocked. Recheck current advisories for the actual deployment image.

### Draft PR #18 workflow checks on 2026-12-19

An empty cache reproduced the missing OPT schema error. The [reverse workflow](.github/workflows/reverse-validation.yml) now runs the five [migration tests](validation/authoring/test_migration.py) with their [replay](validation/authoring/verify_migration.py) after it prepares the pinned schemas and SDK. Both passed locally. The [canonical workflow](.github/workflows/canonical.yml) schema and fixture step also passed locally without the validator cache. Migration remains blocked pending clinical review.

### Interview and remaining Milestone 11 engineering checks on 2026-12-19

The [Java and TypeScript matrix](validation/authoring/interview_matrix.mjs) matched all 984 complete ordered selections. It rejected a different patient answer for each and all 28 altered subject, source, composer or time headers even with renewed digests. [Seven specific interviews](validation/authoring/interview-evidence.json) passed linked R4 validation offline with the English fragment. Direct OPT inspection and SDK readback matched all seven with zero RM and Web Template violations. No validator ran inside the editor.

The [hand-authored record check](validation/authoring/independent-records.json) transferred in both directions and refused all 16 adverse transfers. Each of its five separate R4 controls retained only the missing-narrative warning. All five openEHR inputs passed the native checks, including the other patient. [Repeated detail checks](validation/authoring/repeated-details.json) verified 31 sample changes, both definition transfers and eight optional-group refusals. Both native validators accepted an altered repeat maximum. The comparison detected it. [Migration checks](validation/authoring/migration-review.json) matched two independent imports, two authored revisions and redacted Norwegian CKM receipts. There was no migration.

All 37 Java suites, 65 Python authoring tests, 11 schema checks, 27 cross-language contract cases, 32 web unit tests and 15 server tests passed. All 30 Chromium scenarios passed with the offline readers enabled. An earlier browser check overlapped a second client on the single-worker service and timed out. The isolated suite passed. A fresh browser download matched the reviewed two-relative bundle byte for byte. Seven widths from 320 through 1420 pixels showed no horizontal overflow. Separate Chromium checks reproduced four visible narratives and detected 11 changes.

The [older authoring](docs/research/authoring-validation.md), scoped, family, terminology and publisher controls reproduced, including the two unresolved SDC errors. The private CKM replay and 102 Norwegian tests passed. [Two clean builds](validation/readiness/rebuild-evidence.json) agreed on 137 Java class files, six web assets and the reference conversion. Security, dependency inventory, rights, smoke and readiness checks reproduced. Both release gates returned the expected refusal. These are local engineering results.

### SDC publication checks on 2026-12-19

[HL7 Validator 7.0.10](validation/authoring/publication-standards.json) checked six inputs under base R4 and the regular SDC 4.0.0 profile. The original and narrated activity draft kept both errors. On a separate control, removing either declaration isolated its error. The bridge agreed on all six. The [HL7 contact example](validation/authoring/publisher-evidence.json) exercised four checks and twelve comparisons, including eight refusals. No declaration was copied to another form.

All 36 Java suites passed, including 545 publication checks. The 52 authoring tests, 11 schema checks, 27 contract examples across Java, TypeScript with Node.js and .NET, private CKM replay and 102 Norwegian controls passed. Two clean local builds matched on 135 Java class files, six web files and the golden conversion. Security, inventory and readiness checks reproduced. Both release gates refused use as expected.

### Independent mapping and narrative review on 2026-12-19

[Five synthetic histories](validation/authoring/family-review.json) matched the expected data, identity, event and field assignments in both directions. The bridge rejected 22 additional transfers, including a swap with identical native bytes to a valid reordering. Separately, [reconstruction of 22 earlier changes](docs/research/family-refusal-review.md) confirmed that seven passed both SDK checks and direct OPT inspection. The earlier archive index incorrectly named the third relative as respondent. The patient answered about that relative. The data was unchanged.

The [R4 review copy](validation/authoring/activity-narrative.json) cleared `dom-6`. HL7 Validator 7.0.10 reported zero R4 errors or warnings with a temporary fragment for English. The copy and untouched input still lack the canonical and version algorithm required by the tested SDC 4.0.0 profile. [Chromium](validation/authoring/rendered-review.json) reproduced four summaries at both widths and detected 11 alterations. Structured checks caught a condition change invisible in the text.

All 35 Java suites passed, including 168 additional histories each way. All 48 authoring tests, 11 schema checks, 27 contract examples across Java, TypeScript with Node.js and .NET, the private CKM replay and 102 Norwegian controls passed. Two local builds agreed on 134 Java class files, six web files and the golden conversion. Both readiness gates still refused release.

### SDK exception and FHIR warning investigation on 2026-12-18

All four incompatible DV_TEXT substitutions reached `NoSuchElementException` in the SDK’s Web Template walk. Each preserved typed JSON and XML with zero Archie violations. The direct OPT comparison and bridge rejected each type. The [ten controls](validation/authoring/dv-text-evidence.json) separate a missing TEXT input, key ordering and a compatible test-only OPT. An interrupted SDK call has no verdict.

All [six transfers](validation/authoring/narrative-standards.json) preserved the neutral model, occurrences, structured answers and full COMPOSITION. The original language and `dom-6` warnings reproduced. HL7 Validator 7.0.10 returned zero errors and warnings on the form under R4 and SDC 4.0.0 and all three linked R4 responses with [opt-in English narratives](docs/mappings/family-composition.md#check-a-narrated-response) and the isolated `en` fragment. Replacing the fragment with `fr` restored a language warning. A false summary passed HL7 and failed the bridge. No general terminology or clinical validation follows.

The [earlier four projected forms](validation/authoring/scoped-terms.json) also reached zero R4 and SDC warnings with temporary English and verified UCUM 2.2 fragments. Both SDC slice messages and the independent input’s missing-narrative warning remain recorded. All four unit changes were refused, including a valid mass code outside the allowed pair.

All 33 Java suites, 40 authoring tests, 11 schema checks and 27 transport fixtures in Java, TypeScript with Node.js and .NET passed. The earlier authoring, scoped, absence and record controls reproduced. The private Norwegian CKM replay and 102 tests passed. Two local builds matched on 134 Java class files, six web files and the golden conversion. Both release gates still refuse.

### Full records and repeated family history on 2026-12-18

The [two-way replay](validation/authoring/composition-evidence.json) preserved the original definition and all five occurrences. The direct sample conversion and both transfers agreed on the exact target files. Two [additional histories](validation/authoring/family-repeats.json) preserved the patient’s false or true answer about a third relative after a withheld answer and missing details. A fourth relative exceeded the collection limit and was refused.

All three complete synthetic records passed Archie and EHRbase Web Template checks, direct OPT comparison, SDK readback and typed XML projection. Each linked R4 response retained offline language and missing narrative warnings. The [independent SDK](validation/authoring/composition-standards.json) reported zero violations for 11 of 18 altered records. The bridge rejected all 18. The separate DV_TEXT substitution raised an SDK exception and was excluded from that count. See the [follow-up investigation](docs/research/validation-diagnostics.md).

All 31 Java suites, 11 schema tests, five new validation tests and 27 contract examples in Java, TypeScript with Node.js and .NET passed. The earlier scoped and absence checks reproduced. The private Norwegian CKM replay and 102 tests passed. Two clean builds matched on 133 Java class files, six web files and one golden example. The offline assessment reproduced both release refusals.

### Family history and absence on 2026-12-18

Both [explicit transfers](docs/research/absence-validation.md) reproduced all 53 definition properties and five occurrences of the original synthetic family-history example. The index person's false answer, a relative's withheld answer with its exact code system and version, and another relative's missing details remained distinct. A separate definition exercised seven distinguishable states per format. Strict and ordinary conversion still refused the original case.

All 29 Java suites, nine schema tests, four new validator controls and 25 transport fixtures in Java, TypeScript with Node.js and .NET passed. The clean checkout also reproduced the pinned outputs and [standards checks](validation/authoring/absence-standards.json). The R4 and SDC 4.0.0 Questionnaire checks each reported one offline language warning. The linked R4 response had language and missing narrative warnings. No validation errors occurred on the expected outputs. The OPT passed XML and SDK checks. The ITEM_TREE passed XML and typed readback with zero Archie RM violations. Earlier draft and refusal tests remained green.

Structural validation accepted a false technical marker, two markers together and a swap between relatives. Direct checks caught all three in both formats. Two builds reproduced 130 Java class files, six web files and one golden file. Production and distribution gates remained closed.

### Bidirectional mappings on 2026-12-18

Three neutral definitions each produced a Questionnaire and an OPT. An independent R4 Questionnaire and an independent XML template each produced the opposite format via 0.3.0. [All eight drafts](docs/research/scoped-validation.md) returned the complete declaration tree with a pinned companion. The new direct transfers matched the two individual steps. Family history permits absent details in a required group and was withheld on both sides. Strict mode withheld all projections. No source reconstruction or clinical equivalence was claimed.

HL7 Validator 7.0.10 found no errors on the four outputs under R4 or the SDC 4.0.0 Questionnaire profile. Each run reported four offline terminology warnings. SDC added two informational slice messages. The independent R4 input had two warnings. All five OPTs passed ITS-XML and XMLBeans and produced SDK Web Templates. [Changed bounds, conditions, units and XML constraints](validation/authoring/scoped-standards.json) demonstrate the need for direct readback.

All 26 Java suites passed, including 1,190 mapping, 162 FHIR and 180 OPT checks for this policy. Eight schema tests, four validator controls and 21 transport fixtures passed across Java, TypeScript with Node and .NET as applicable. The earlier paired evidence, the private Norwegian replay and 102 Norwegian tests passed. The [readiness assessment](validation/readiness/assessment.json) reproduced. Both release refusal gates returned 2.

### Clinical context, time, absence and measurement constraints on 2026-12-18

The original three [synthetic examples](examples/clinical-models/) passed [direct sample checks](validation/authoring/constraints.json). A relative's event must fall inside its declared history period. False, zero, omitted fields, explicit empty fields and versioned absence codes remain distinct. A repeated reading can require a specific number of decimal places in one unit and a different range in another. [Both original paired writers withhold these definitions](docs/research/clinical-constraints.md).

All 23 Java suites passed, including 439 scoped model checks, 173 time checks and 247 quantity checks. Seven schema tests and seven Python comparisons passed. All 17 transport fixtures passed Java, TypeScript with Node and .NET. The three earlier R4 and OPT pairs reproduced with the same one offline English language warning. The 38-source Norwegian snapshot, 102 offline tests, readiness checks and two clean builds passed. Production and distribution safeguards each returned 2 as expected.

### Independent clinical authoring on 2026-12-18

Three [synthetic review pairs](validation/authoring/evidence.json) preserve 10 structural bindings. No clinical binding is verified. The fourth definition passes model validation. The writers refuse its finite count and per-unit constraints. Both outputs are withheld in strict mode. The [standards checks](validation/authoring/standards.json) found zero HL7 errors and one offline English language warning. All three OPTs passed XSD, XMLBeans and SDK projection. All 30 directed comparison controls detected the changes.

The 20 Java suites passed, including 183 authoring checks. Six independent schema tests and five validator harness tests passed. All 11 fixtures passed transport checks across Java, TypeScript with Node and .NET. Two clean local builds matched. The existing 38-source CKM snapshot, 102 Norwegian tests, the separate international ADL probe and the independent SDC fixture were rechecked. Clinical meaning and runtime behaviour remain unverified.

### Self-registration and SYSVAK on 2026-12-18

The [private replay](validation/norway/README.md#review-question-context-privately) accounts for all 60 elements in the two pinned OPTs. All 29 projected questions and their options are unchanged. Eighteen adjacent notes and seven group notes identify the 31 withheld elements. No answers, defaults, approved bindings or ACTION transitions were added. The prior package still reproduces, including the original 42 warnings.

All 102 Norwegian offline tests, nine OPT review tests, six reader tests and eight projection tests passed. HL7 Validator 7.0.10 accepted both new drafts and four local dictionaries in eight positive checks with no errors or warnings. Of 11 controls, a syntactically valid misplaced note passed HL7 and failed the bridge location check as expected. Both pages passed offline Chromium 156 desktop, mobile and print checks. The readiness suite and clean builds passed. Production and distribution refusal gates both returned 2. See [redacted results](validation/norway/context-evidence.json).

### Clinical chemistry history on 2026-12-18

Two independent captures of [22 public CKM responses](validation/norway/chemistry-sources.json) reproduced the [same redacted comparison](validation/norway/chemistry-history.json). The public files already diverge. The earlier draft has a different integer with no unit specified at the selector for 2. Earlier rule 4 resembles later 6 locally but differs in a higher named group. The earlier OPT returned HTTP 404. The six historical ADL files leave the clinical values and effective domains unresolved. No defaults applied, no chemistry Questionnaire generated.

All 62 Norwegian offline tests, nine OPT review tests, six reader tests and eight projection tests passed. Java, Node and .NET reproduced 84 synthetic parsing outcomes. JAXP and lxml agreed on 12 XML controls. The full Archie comparison, 38-source replay, seven OPTs and private review package reproduced. The offline readiness suite and clean builds passed. Both refusal gates returned 2. See [the history replay](validation/norway/README.md#compare-the-two-chemistry-revisions) and [ADR 0016](docs/adr/0016-ckm-review-package.md).

### Clinical chemistry and R4 warning review on 2026-12-18

The [comparison](validation/norway/package-evidence.json) traced eight chemistry defaults, nine result locations and two possible specimen date locations. The OET has a comma in magnitudes 2 and 6. Under a decimal-comma reading both OPT values are ten times larger. All defaults remain withheld and chemistry stays blocked. The seven strict refusals and original 42 warnings reproduced.

Six private copies retain 38 groups and 34 questions. Four versioned dictionaries separate ten scoped concepts. Eighteen questions now flag omitted sibling context. HL7 Validator 7.0.10 found no errors or warnings in the six copies or four CodeSystems. Five negative controls matched, including informational severity for a missing system. The [replay](validation/norway/README.md#verify-the-private-review-package) covers base R4 only.

All 47 Norwegian offline tests, nine OPT review tests, six reader tests and eight projection tests passed. The 38-source replay, 75 OET refusals, 13 projection examples, synthetic HL7 controls, offline readiness suite and two clean builds reproduced. Both release safeguards refused as expected with exit code 2.

### Norwegian CKM conversion follow-up on 2026-12-18

The [seven pinned OPT comparisons](validation/norway/review.json) reproduced the default results. The separate review policy produced six partial R4 drafts with 34 optional questions. Self-registration increased from two to 18 choices, 79 of 291 nodes. Seventeen choices need omitted sibling context. The chemistry template remains blocked. The eight default locations have candidate matches only. Strict mode withheld all seven.

The XML checker verified 67 fixed names, 37 displayed overrides, 36 scoped options and six unit entries. HL7 Validator 7.0.10 returned zero errors and 42 warnings. Both negative controls failed as intended. All 17 Norwegian evidence tests, three differential trace tests, nine synthetic review tests, six OPT reader tests and eight projection tests passed. The 13 prior projection examples, Java suite, two clean builds, offline readiness checks and both refusal gates reproduced. [Private review commands](validation/norway/README.md#replay-the-opt-review) require the external locked caches.

After CI download timeouts, all nine [openEHR release schemas](validation/reverse/README.md#verify-release-files-from-the-openehr-repository) matched the original locks byte for byte. Three [cache tests](validation/reverse/test_xml_cache.py) cover the allowed files, download failures and path safeguards. Existing readers still verify the incoming files.

### Norwegian CKM review on 2026-12-18

Matched 349 national and 93 remote ADL files and 75 national OETs to catalogue records. All 250 published national archetypes include Bokmål tables. One incomplete Nynorsk dictionary needs review. All 13 [regression tests](validation/norway/test_ckm.py) passed. The [Archie comparison](validation/norway/archie.json) verified national identifiers and selected language fields after BOM removal for inspection. All direct ADL and OET conversions remain refused for this selection.

Seven [Bokmål OPTs](validation/norway/validation.json) passed schema and SDK checks. Six projections were blocked. One partial R4 draft produced two questions, zero HL7 errors and five warnings. Resolve translation gaps, version conflicts and excluded constraints before considering reuse. The source indexes confer no new rights or deployment authority.

### Licensing and inventory follow-up on 2026-12-18

All 280 registry archive checks matched the lock inventory. All 64 [rights and image tests](scripts/check-rights.sh), 17 inventory tests, ten readiness tests and seven [clinical input checks](docs/clinical/independent-inputs.md) passed. The six targeted licence findings retain explicit actions. We reviewed 23 model and schema files separately. The expanded OSV scan matched zero current versions out of 421. Independent review is still required for all four counterexamples. A source-only index covers 13 scenarios.

The [local image](docs/security/image-inventory.md) contains 245 components. Two uncached builds matched a third single build, which passed the isolated SDK and HL7 exercise with zero errors and five warnings. All four CycloneDX inventories passed schema checks. The [two workbench configurations](docs/security/dependency-assessment.md#workbench-configurations) require 13 and 96 locked packages respectively. All 14 loopback tests passed in the isolated seven-wheel environment. Canonical published four security notices covering five installed package versions. The shadow notice is high severity. Both production and distribution gates return 2 on this reviewed snapshot.

### Security follow-up on 2026-12-18

[OSV](docs/security/advisory-scan.md) reported zero matches on 374 current public versions and reproduced 40 advisory IDs on nine historical controls. The optional Java and TypeScript readers reproduced all 12 comparison cases each. Helsenorge tests retained six Structor outputs and 36 Refero 26.0.14 browser scenarios. The Refero 24.1.2 replay is retired. The refreshed [readiness record](validation/readiness/assessment.json) covers 280 registry components in the 299-component inventory. All 15 inventory, six advisory, eight acquisition, ten security, 14 HTTP and seven assessment tests passed. The production check still refuses with exit 2.

### Milestone 10 baseline

On 2026-12-18 the original Milestone 10 checks passed locally. They include 10 inventory, six advisory, 10 security, eight clinical characterization, six benchmark, five runtime and six evidence tests. Two clean builds agreed. The host and Docker SDK rehearsal passed with zero HL7 errors and five warnings. The seven performance cases reproduced their expected bytes in 4,200 calls. All 14 data paths matched normalized values, six matched bytes. The 5,095 generic Java checks, 2,055 profile checks, eight profile integration tests and the instance, workbench, expression, SDC and discovery validator evidence replayed after the core Jackson update.

### Milestone 9 baseline

All 14 push and pull request workflow runs passed on revision `0d6bd0e`. Structor, Refero, [Skjema](docs/mappings/helsenorge-tasks.md#skjema-test-client) and Helsenorge repository conventions apply only to the optional service. Generic Norwegian processing requires none of them.

The [Skjema follow-up](validation/helsenorge/test_profile.py) adds a ninth integration test. Generic R4 inspection refuses both catalogue Tasks and the request Bundle. It retains the same `skjema-id` system as metadata on a standalone Nynorsk Questionnaire. Explicit Helsenorge review recognizes the Task route and leaves catalogue resolution open. No client code or access rules were imported.

On 2026-12-18 the [local profile](docs/research/milestone9-validation.md) passed 2,055 Java checks and eight schema, CLI, workflow and client tests. The 5,095 generic Java checks, 25 frontend tests, 12 loopback tests and eight Helsenorge Chromium scenarios passed. All three language variants reproduced the expected bytes. Client reports matched across Java, Node.js and .NET.

[HL7 Validator 7.0.10](docs/research/helsenorge-validation.md) found no instance errors across nine base R4 checks (15 warnings), six repeated draft-profile checks (eight warnings) and two further base R4 drafts (two warnings). **The published definitions themselves produced 15 errors in ten of eleven files.** Six [Structor results](docs/research/helsenorge-structor.md) and 36 [Refero scenarios](docs/research/helsenorge-refero.md) on each of two versions reproduced the observed losses, including skipped variants, unversioned answers and an unsolicited false Boolean. No NHN conformance claim.

### Milestone 8 baseline

On 2026-12-18 the local workbench passed 25 frontend tests, 16 Chromium scenarios with native readers, 10 loopback integration tests including 144 Java worker checks and all 5,095 core checks. Three validator staging tests passed. Browser downloads reproduced the two response fixtures. [HL7 Validator 7.0.10](docs/research/workbench-fhir-validation.md) reported zero errors, six warnings and one information message across four R4 resources. Only one response could be checked against its Questionnaire. The unlinked example also accepted a deliberately unknown item ID. See [reproduction steps](docs/research/milestone8-validation.md).

### Milestone 7 baseline

On 2026-12-18 all 5,095 Java checks passed, including 357 new checks. Seven [schema and CLI tests](validation/semantic/test_workflow.py), one [public template check](validation/semantic/test_temperature.py) and the three client examples passed. HL7 Validator 7.0.10 reported zero errors and nine warnings across four synthetic resources. Three malformed examples produced their expected errors. Two additional ConceptMaps passed HL7 checks but the bridge withheld proposals because of relationship or version differences.

The [history example](examples/semantic/history/review.md) has two identical labels and shapes with distinct meanings. Only the matching code yielded a proposal. A synthetic engineering review of equipment produced [two replayable references](mappings/openehr/semantic-equipment-test.json). No clinical approval was issued.

### Milestone 6 baseline

Local checks on 2026-12-18 used Java 21, Python 3.12, Node 24 and .NET SDK 10.0.405. The [instance](.github/workflows/instances.yml), [canonical](.github/workflows/canonical.yml) and [format](.github/workflows/formats.yml) workflows exercise the new routes.

- All 4,738 Java checks passed, including 1,679 new checks. Eleven local SDC requests matched expected outputs. The three clients agreed on nine successful SDC calls and six redacted refusals.
- [Independent FHIRPath results](docs/research/sdc-fhirpath-validation.md) reproduced 42 checks. EHRbase SDK 2.37.0 parsed the fixed AQL query. Its parser also accepted an unsafe widening that the bridge refuses.
- [HL7 R4 runtime results](docs/research/sdc-runtime-fhir-validation.md) showed zero errors, 68 warnings and 33 information messages in 29 fixture checks. All 18 malformed controls produced the expected errors. The two native submissions matched the independently checked M5 Compositions.

### Milestone 5 baseline
- [Fourteen round trips](validation/instances/roundtrip.json) matched the expected structure, repeated groups, typed values and decimal scale. Six XML returns matched the original bytes. The tests supply the same explicit context and mapping on both legs.
- [HL7 Validator 7.0.10](docs/research/instance-fhir-validation.md) checked two R4 forms and six responses with zero errors and 16 warnings about narratives and offline terminology. Seven negative controls failed as expected. A bare canonical and the wrong height unit passed the validator and failed the mapping checks.
- [EHRbase SDK 2.37.0 and Archie 3.13.0](docs/research/instance-openehr-validation.md) found zero RM or Web Template violations for both original Compositions. Additional checks caught eight altered records the SDK accepted. Both XML pairs passed schema and reader checks. All 27 Composition XML and 25 FLAT refusal controls passed.

## Decisions, risks and open questions

[ADR 0026](docs/adr/0026-family-interview.md) limits capture to fixed synthetic events tied to the patient respondent. [Independent records](docs/research/independent-records.md) show why a valid record and fresh transport digests cannot establish subject identity. [Repeated detail checks](docs/research/repeated-details.md) preserve written scale through companion constraints. Optional multi-field groups remain blocked. The [migration procedure](docs/specifications/import-migration-review.md) requires revision-specific evidence and retains every earlier refusal.

[ADR 0025](docs/adr/0025-sdc-publication-evidence.md) keeps publication identity out of clinical item comparison. The [regular profile](docs/research/sdc-publication-rules.md) requires the URL. Business version `1.2.0` triggers `sdc-2` but supplies no comparison rule. No publisher evidence was located for this draft. The checker never resolves a URL, executes a comparator, rewrites a form or grants approval.

[ADR 0024](docs/adr/0024-independent-family-review.md) keeps the ordered evidence mandatory. Identical native bytes can be attributed to different people. A missing trusted assignment cannot be reconstructed. The [standards comparison](docs/research/family-absence-standards.md) leaves both explicit markers in place. No clinical authority has verified the local meaning of `withheld`. The optional R4 copy has no publication metadata added.

[ADR 0023](docs/adr/0023-family-validation-diagnostics.md) keeps optional English summaries, narrowly scoped terminology inputs and explicit SDK exceptions separate from the original checks. A conforming XHTML summary can still be wrong. The bridge compares it against structured answers and pinned occurrence context. Clinical review of the language and the independent input remains open.

[ADR 0022](docs/adr/0022-family-history-composition.md) requires a separately pinned execution file and the complete native data digest. The clinical event scope stays independent of the record start. This route assumes one historical EVALUATION for the index patient, with relatives identified separately. External terminology and archetype resolution, template governance, independent clinical approval and CDR acceptance are outstanding.

[ADR 0021](docs/adr/0021-explicit-absence.md) limits the fragment route to an explicitly selected review policy, an eligible Boolean branch and two independently pinned companion files per format. Technical fields require a review of how forms display and enforce them. The response is in progress and the ITEM_TREE is a fragment. The separate record policy checks a full COMPOSITION only with additional evidence. Standalone conversion, clinical equivalence and authorization remain open.

[ADR 0020](docs/adr/0020-scoped-mappings.md) requires external declarations for the missing clinical meaning and independent readback of the native structure. A hash alone cannot establish the trustworthiness of supplied declarations. The fixed OPT EVALUATION wrapper is provisional. The ballot extension package is isolated to offline validation. Neither the mappings nor the reports authorize clinical records.

[ADR 0019](docs/adr/0019-scoped-clinical-model.md) keeps clinical scopes, interval boundaries and value policies in the intermediate model. Samples use a version and digest independent of form wording. Synthetic reference IDs cannot verify clinical provenance or identity. No migration, equivalence claim, timeline inference or clinical approval follows.

[ADR 0018](docs/adr/0018-independent-authoring.md) separates new neutral authoring from the previous 0.1.0 import contracts. A changed clinical subject can leave the Questionnaire unchanged. The OPT can detect a changed clinical digest without expressing the subject. Reviewers need the source and manifest. No implicit import migration or clinical write is authorized.

[ADR 0017](docs/adr/0017-ckm-question-context.md) limits the display notes to separate private copies. Twelve authoring selectors miss a higher name. One allowed value does not require a value to be present. All 34 external answer assertions remain unverified. No clinical data mapping or rights clearance follows.

[ADR 0016](docs/adr/0016-ckm-review-package.md) keeps private package identifiers independent of terminology mappings and limits narrative additions to separate copies. Clinical use, distribution and automatic correction remain blocked.

[ADR 0015](docs/adr/0015-opt-review.md) scopes review links to exact OPT bytes and XML locations. The original clinical paths stay visible. Names, links, unverified terms and candidate default matches convey no data mapping authority.

[ADR 0014](docs/adr/0014-readiness-evidence.md) separates evidence from approval. The clinical review packet documents conflicting history context, medicine answers, event timing and carried-forward provenance. The lock and image inventories remain incomplete. Host software, reachability, residual embedded code and independent security review remain open. The inventory still has three missing licence declarations, two file references and one conflict. SDK checks missed eight mutations. Retain independent checks and review all losses.

[ADR 0013](docs/adr/0013-helsenorge-review.md) isolates Structor, Refero and Helsenorge repository conventions within the selected Helsenorge profile and keeps version checks, language evidence and exact replay local. Current NHN acceptance rules, QR canonical and itemControl conflicts, published slicing defects, deployed renderer behaviour, terminology rights and bilingual review remain unresolved. Strict Helsenorge export, profile assertions, catalogue access, real submissions and automatic clinical mapping remain disabled.

[ADR 0012](docs/adr/0012-local-workbench.md) keeps the synthetic UI on loopback over existing converters. Review edits stay separate from generated output. Reader checks and hashes do not replace independent validation. The browser compares proposed clinical nodes on openEHR return and actual Questionnaire JSON on FHIR return. Full behavioural and clinical equivalence remain unresolved.

[ADR 0011](docs/adr/0011-semantic-review.md) keeps optional ranking separate from evidence and governance. Discovery uses supplied Web Templates and asserted catalogue bindings. No CKM search, terminology server, actual AI model or reviewer authentication is configured. Production adoption needs trusted model sources, licensing, reviewer identity, revocation and clinical governance. Identical codes can still describe different contexts.

[ADR 0005](docs/adr/0005-milestone1-java-contract-core.md) selects the Java library. [0006](docs/adr/0006-guarded-web-template-r4-projection.md), [0007](docs/adr/0007-reverse-draft-boundary.md) and [0008](docs/adr/0008-expanded-formats.md) cover model projection, reverse drafts and release-specific readers. [0009](docs/adr/0009-clinical-data.md) separates the ordered instance tree from definitions and binds conversion to a validated context. [0010](docs/adr/0010-sdc-runtime.md) keeps population, form behaviour, FHIR extraction and native openEHR submission separate.

The [two storage examples](examples/data/) store synthetic form answers in one draft EVALUATION. They make no claim of clinical or behavioural equivalence. Earlier model round trips lose terminology and alter structure. The instance agreements pin exact original forms and templates. They cannot infer an observation time, clinical role or EHR identity. The external context remains essential. Clinical adoption needs accountable decisions on entry roles, identity, permissible omissions, units, timing and provenance.

[SDC examples](examples/sdc/) use explicit context and test policies. They cover no authenticated data retrieval, general SDC operations or production semantics. Condition coding versions differ from the validator's terminology defaults. Synthetic observation codes and unresolved references need review. Keep all transaction previews offline. No label grants permission to create a clinical resource.

The [support matrix](docs/specifications/support-matrix.md) excludes arbitrary templates, multiple clinical entries or events in the storage examples, STRUCTURED, CDR exchange, full SDC execution, live Helsenorge integration and a production API. [Security hardening](docs/security/security.md), system-wide dependency review, a complete software bill of materials and [redistribution clearance](docs/research/licensing-analysis.md) remain future gates.

## Current tasks and next steps

Keep [both synthetic pilots](docs/tutorials/independent-pilot.md) reproducible. Review the validator's minimum-count behavior, the unresolved clinical absence binding and minute-level timing before any broader use. Investigate the EHRbase HTTP modification date anomaly and the PostgreSQL dialect warning before expanding the target stack. Independent clinical review of timing and interpretation remains necessary.

Keep the [server and profile checks](profiles/conversion-warning/terminology.md) separate on upgrades. Retain the R4B profile and host checks until an appropriate terminology deployment verifies the original dictionary. Any operational service needs its own vocabulary, access, licensing and privacy review. No external service is configured.

Hosts can choose how to display [the advisory](docs/specifications/conversion-warning.md#detect-the-notice). Use the [integration checks](examples/notice/) when adopting a new bridge revision. Keep translations outside the replayed result and have the intended audience review them. Do not assume the issuer or the absence of clinical risk from a matching notice.

For independent verification, [select the release and representation](profiles/conversion-warning/review.md). Keep the original base results and their warnings for comparison. Recheck the negative controls, profile context, stored expansion and XHTML behavior on any validator upgrade. The original code system has a fragment. Do not treat the base URL as an alias.

Handle routine revisions and evidence follow-up directly. Resolve the [G4, G5 and G8 cases](docs/clinical/disposition.md) with the responsible clinical reviewers before using those outputs. The [independent packet](docs/clinical/review.md) stays separate from these engineering decisions. This repository grants no account or task access. Material changes to intended use, clinical authority, security, licensing or architecture remain with the owner.

Track the two publisher declarations and review a separately supplied revision with [the comparison procedure](docs/mappings/sdc-publication.md#when-a-revision-is-available). Until then, preserve both errors and keep publication blocked. Continue independent clinical review of the [corrected assignments and absence distinctions](docs/research/independent-family-review.md). Review the [new interview evidence](validation/authoring/interview-evidence.json), including intact reordering, withheld answers and the absent collection. Retain the existing restrictions on unpinned records, precision and optional groups. No model migration or clinical deployment is authorized.

Keep the [Norwegian CKM follow-up](docs/research/norwegian-ckm.md#clinical-chemistry-safety-review) independent of Helsenorge. Use the [steward checklist](docs/research/norwegian-chemistry-defaults.md#evidence-needed-from-the-model-steward) to obtain versioned evidence on magnitudes 2 and 6, default intent and the changed ancestor. Recheck inherited constraints, permitted units, proportion subtypes and event identity before reconsidering chemistry.

Follow the [clinical review checklist](docs/research/norwegian-question-context.md#what-must-be-settled-before-a-data-mapping) before any data mapping. Confirm the named branches and absence rules, 34 external answer assertions, SYSVAK event identity, workflow and timing, translation quality and rights. Keep CKM derivatives private.

Follow the [prioritized review requirements](docs/research/milestone10-readiness.md). Resolve clinical hazards with qualified independent reviewers, refresh the deployment image notice checks, verify the exact deployment inventory and isolation, clear distribution rights and verify an operating boundary before considering an authorized CDR trial. For Helsenorge only, confirm [published defects](docs/research/helsenorge-validation.md), [renderer behaviour](docs/research/helsenorge-refero.md) and actual NHN acceptance. Any live integration, merge, release or package publication requires explicit approval.
