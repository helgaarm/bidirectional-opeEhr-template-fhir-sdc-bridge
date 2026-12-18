# Rights review for external models and XML schemas

**18 December 2026 UTC · Redistribution remains blocked.** The [evidence](../../validation/readiness/rights/models/evidence.json) identifies 23 external files by source, SHA-256, use and rights issue. They are content records outside the [299-component inventory](dependency-assessment.md). A schema can also occur in a JAR and a model in a source archive. Counting the file once here avoids treating each copy as a separate grant. The [project MIT licence](../../LICENSE) covers the bridge’s own work.

The 23 files comprise nine schemas used by readers or validators, three schemas inspected during research, two SDK models, two ADL archetypes, four OET examples, one Cistec sample and two ITCAdvies files. The scope covers specific external inputs and worked examples used in this project. It excludes unused files in private caches, complete upstream corpora, studies cited only as literature, and the separate package, profile and terminology reviews.

## XML schema terms need reconciliation

The [openEHR governance policy](https://openehr.org/governance/) lists XSD under recognised computable artefacts with CC BY-SA, without a version. The matching ITS-XML source trees carry Apache 2.0 at their roots. The schema files have no individual licence declaration. A schema element called `copyright` describes a field in a model. It supplies no terms for the schema itself.

| Sources checked | Role and attribution |
|---|---|
| [ITS-XML 1.0.2](https://specifications.openehr.org/releases/ITS-XML/Release-1.0.2), [source tree](https://github.com/openEHR/specifications-ITS-XML/tree/f7a937778bf9ea43b01b0f9d8a616e47f35017c1/components/ALL), [licence](https://github.com/openEHR/specifications-ITS-XML/blob/f7a937778bf9ea43b01b0f9d8a616e47f35017c1/LICENSE) | Eight files credit Ocean Informatics. The [OPT lock](../../comparison/fixtures/sources.lock.json) covers Template, OpenehrProfile, Archetype, Resource and BaseTypes. Template declares 1.0.1 internally. The [Composition lock](../../validation/instances/rmxml/schemas.lock.json) adds Composition, Content and Structure and shares BaseTypes. |
| [ITS-XML 2.0.0](https://specifications.openehr.org/releases/ITS-XML/Release-2.0.0), [source tree](https://github.com/openEHR/specifications-ITS-XML/tree/de8b37ba6c9a5e126623a063cafba3b58ebf1107/components), [licence](https://github.com/openEHR/specifications-ITS-XML/blob/de8b37ba6c9a5e126623a063cafba3b58ebf1107/LICENSE) | The [OET reader](../../formats/oet/reader.py) uses standalone CompositionTemplate 1.0.1, [credited to Ocean Health Systems](https://github.com/openEHR/specifications-ITS-XML/blob/de8b37ba6c9a5e126623a063cafba3b58ebf1107/components/OET/Release-1.0.1/README.adoc). The identical file occurs in `opt-1.4` 2.37.0 under `schemaorg_apache_xmlbeans/src/`. The [research ledger](../research/evidence/openehr-sources.tsv) also records v2 namespace AM 1.4 Template, OpenehrProfile and Archetype, credited to Ocean Informatics. The runtime OPT reader uses v1. |

All 12 files matched Git blob IDs in the listed source trees. Recheck each published file with `git hash-object --no-filters FILE` and compare with the corresponding entry in the [first](https://api.github.com/repos/openEHR/specifications-ITS-XML/git/trees/f7a937778bf9ea43b01b0f9d8a616e47f35017c1?recursive=1) or [second](https://api.github.com/repos/openEHR/specifications-ITS-XML/git/trees/de8b37ba6c9a5e126623a063cafba3b58ebf1107?recursive=1) tree. Preserve the separate SHA-256 checks. Confirm which terms and versions cover each XSD, generated binding and embedded copy before shipping. Retain authorship, applicable licences and NOTICE material and mark modifications. No licence option has been selected.

## Clinical content and copies

**EHRbase SDK.** The [OPT and Web Template 2.3 pair](../comparison/fixtures.md#provenance-version-choice-and-rights) at `53675f9` identifies `ehrbase_multi_occurrence.de.v1`. The [Apache 2.0 software notice](https://github.com/ehrbase/openEHR_SDK/blob/53675f9390e9de8e2e3ea06bddf72dac54c28c91/LICENSE.md) credits vitasystems GmbH and Hannover Medical School. The OPT names Ocean Template Designer 2.8.94Beta as generator and leaves owner and copyright empty. Its author is unspecified. The JSON has no separate licence. Resolve the exact encounter v1 and body-temperature v2 sources, model authors, localized text and LNC205 and SNOMED CT bindings. A shared template ID cannot establish the underlying archetype revisions or a full generation history.

The [comparison results](../../comparison/results/) and [manifest](../../comparison/fixtures/manifest.json) include selected constraint values, paths and IDs from case 01. Cases 02–12 are synthetic. The [reuse proposal](../../mappings/openehr/reuse-temperature.json), [catalogue](../../examples/semantic/temperature-catalog.json) and [synthetic answers](../../examples/poc/temperature-answers.json) retain selectors. The [PoC evidence](../research/evidence/poc-validator.json) and [conversion results](../research/evidence/milestone2-fhir-validation.json) record digests and outcomes. Keep the full sources, projections, reports containing model text and generated previews private. Check extracts, translations, adaptations and downstream forms independently before sharing them.

**Norwegian CKM.** The separate [national audit](../research/norwegian-ckm.md) indexes public models outside this 23-file assessment and the runtime inventories. Do not ship the downloaded files or derived forms. Inspect each source and all included instruments, translations and terminology before considering reuse.

**CKM.** The [Ehrtslib archive](../../comparison/typescript/source.json) has an Apache 2.0 software licence. Its [fixture script](https://github.com/ErikSundvall/ehrtslib/blob/3d75b280506523ce926076104754f9e2408a32c9/test_data/scripts/download_fixtures.ts#L83-L94) names four CKM templates from a moving branch. The archive contains four despite its [README](https://github.com/ErikSundvall/ehrtslib/blob/3d75b280506523ce926076104754f9e2408a32c9/test_data/oet14/README.md) saying five. The [June mirror](https://github.com/openEHR/CKM-mirror/blob/00d8c6f7c3cb5d6e6cd23f0c2db87df4a9a190a5/README.md) and [licence](https://github.com/openEHR/CKM-mirror/blob/00d8c6f7c3cb5d6e6cd23f0c2db87df4a9a190a5/LICENSE) state CC BY-SA 3.0. The [14 December change](https://github.com/openEHR/CKM-mirror/commit/1419bebbdb122d5367dadfe68af016f89ddb43d4) and [later snapshot](https://github.com/openEHR/CKM-mirror/blob/c93bac96e1176c2d63f7645e54d0ee0313d790bb/README.md) state 4.0. Matching bytes identify a comparison revision. They cannot prove which grant or acquisition date applies to an earlier copy.

| Model | Findings and use |
|---|---|
| Range of motion of a joint, ADL 1.4 revision 1.0.2 | Exact June mirror match. The file credits © openEHR Foundation and names Hanne Marte Sandal Bårholm as original author. Its CC BY-SA 4.0 differs from the mirror’s 3.0. The December copy differs by a blank line. The [optional language probe](../research/norwegian-modelling.md) checks counts and IDs only. Preserve author, contributor and translation credits. No national adoption, language selection or Helsenorge dependency follows. |
| Imaging examination result and Symptom/sign screening | Exact June matches. Both name openEHR Foundation as publisher and declare CC BY-SA 4.0. The former credits Heather Leslie, Atomica Informatics. The latter gives a date without a named author. Resolve the mirror discrepancy for both. |
| Imaging and Demo with hide-on-form | Imaging matches exactly, credits Heather Leslie and leaves its licence blank. Demo has empty copyright and owner fields and no licence. Its archive copy has LF in place of CRLF. All four OETs were used for [historical compatibility checks](../mappings/oet-import.md#evidence-and-dialect) only. Verify file coverage and attribution before reuse. |
| Medication screening questionnaire, ADL 1.4 revision 1.0.3 | The [December ADL](https://github.com/openEHR/CKM-mirror/blob/c93bac96e1176c2d63f7645e54d0ee0313d790bb/local/archetypes/entry/observation/openEHR-EHR-OBSERVATION.medication_screening.v1.adl) states © openEHR Foundation, Nasjonal IKT HF and CC BY-SA 4.0. Preserve its separate SNOMED CT acknowledgement. The [proposal](../../mappings/openehr/medication-review.json) retains identifiers, selected constraints and a path for review. It is non-executable. |

Confirm the applicable [3.0](https://creativecommons.org/licenses/by-sa/3.0/legalcode.en) or [4.0](https://creativecommons.org/licenses/by-sa/4.0/legalcode.en) terms and rights in translations and incorporated works. Preserve required credits, source, licence and notices, indicate changes and apply the applicable ShareAlike conditions to shared adaptations. Determine whether each generated output reproduces protected material. Check [terminology rights](../research/licensing-analysis.md#terminology) separately.

**Other worked examples.** The [Cistec run](../research/evidence/converters-cistec.md) used a demonstration Web Template with English and German text. The repository [MIT notice](https://github.com/cistec-com/openEHR2FHIRquestionnaire/blob/f801fa149005f1ac05c5ffe3ea809745510fc277/LICENSE) credits Cistec AG, 2025. Verify coverage of sample text and translations. The [ITCAdvies comparison](../research/existing-converters.md) cites VL-900 version 1 and a binding table. No grant was found in those files, the [README](https://github.com/ITCAdvies/sdc-oeb-examples/blob/0748886a0337727901c52662aa597aceaa0065b9/README.md) or a root licence file in the inspected tree. Retain observations only. Exclude forms, scoring logic and instrument text pending explicit rights review.

## Offline reproduction

Run from the checkout with Python 3.12. Nine controls passed. The default [checker](../../validation/readiness/rights/models/check.py) compares the reviewed digest and regenerated metadata with the snapshot. It uses no external files. The candidate command writes to standard output. Review changes and upstream terms before updating the snapshot and review digest.

```sh
python3 -B -m unittest discover -s validation/readiness/rights/models -v
python3 -B validation/readiness/rights/models/check.py
python3 -B validation/readiness/rights/models/check.py --emit | cmp - validation/readiness/rights/models/evidence.json
```

The following independent options passed together on private external caches. Each supplied directory must contain its complete set. The tool reads only the selected files and opens the archive in memory after verifying its hash.

```sh
python3 -B validation/readiness/rights/models/check.py \
  --comparison-cache "$COMPARISON_CACHE" --poc-cache "$POC_CACHE" --review-cache "$MODEL_REVIEW_CACHE"
```

* The [comparison cache](../comparison/fixtures.md#reproduce-the-corpus) holds the eleven `comparison` keys, the identical `cases/01-temperature.opt` copy and the [source archive](../../comparison/typescript/source.json) with five selected members. Include the Composition and OET schemas.
* The [PoC cache](../research/poc-validation.md) holds `multi_occurrence.json`, `preview-questionnaire.json` and `preview-response.json`. Check original bytes without reformatting.
* The review directory uses the JSON keys as filenames. Preserve raw responses from the 13 `notices` URLs, the seven `review` asset URLs and five `archive` counterpart URLs under `originUrl`. The demo’s two hashes preserve its line-ending difference. Inspect fixed sources separately during connected research. The governance page and legal-code HTML can change. Investigate drift before revising any digest.

A passing replay checks file identity and selected committed evidence. It cannot prove an exhaustive content inventory, clinical validity, rights ownership or permission to distribute.
