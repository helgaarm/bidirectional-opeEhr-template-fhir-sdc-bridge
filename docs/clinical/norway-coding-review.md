# Norwegian coding and translation review

**19 December 2026 · engineering disposition for revision `1c124f2`.** Retain the six partial Norwegian CKM drafts for private structural review. Keep all seven strict conversions blocked. Withhold all chemistry defaults and any chemistry form. No clinical mapping, bilingual approval, registry submission, access decision or distribution is cleared. The Helsenorge findings below apply only to an explicitly selected integration. Neither Norwegian content nor national profile use selects that integration.

This review uses the source snapshots recorded on 18 December 2026. It covers definitions, projections and synthetic controls. The [clinical review record](review.md#proposed-acceptance-criteria-and-record) still needs independent, qualified reviewers and authenticated decisions for each proposed use.

## Norwegian CKM

Use the [national subdomain](https://arketyper.no/ckm/rest/v1/subdomains/1078.66.3), [pinned mirror](https://github.com/Arketyper-no/ckm/tree/9750bd16075543bd12827b8ec79c1a171deebe78) and [source digests](../../validation/norway/sources.json) together. Keep CKM asset version, model revision, owner scope and language separate. Matching names or declared CAM digests cannot identify a dependency uniquely.

The replay separated 349 national archetypes from 93 remote ones. All 250 published national files have Bokmål tables, 249 with the same keys as the original. Of 7,241 labels, 173 across 32 files match a possible placeholder pattern. There are 2,104 blank descriptions. The sole national Nynorsk table has six marked labels out of seven. These counts flag review needs. They cannot certify the remaining wording. None of the 75 template records has published status. See the [language and dependency audit](../research/norwegian-ckm.md#what-counts-as-a-norwegian-variant).

### Self-registration, asset 4

**Do not substitute a bare local code, display or external pair for a scoped answer.** The [pinned OPT](https://arketyper.no/ckm/rest/v1/templates/1078.60.859/opt?asset-version=4) has 18 projected choice questions, 36 option occurrences and ten local terms across four dictionary scopes. Of 36 occurrences, 34 carry an external assertion and two have none. The assertions name four distinct targets in one system without an explicit target version. No equivalence was established.

The [new regression](../../validation/norway/test_coding_scope.py) groups the actual XML occurrences by the proposed lookup key, then counts the groups containing more than one distinct result. The two unbound occurrences participate in the local-code test and are excluded from the external-pair lookup.

| Lookup key | What differs inside a group | Groups | Options affected | Questions affected |
|---|---|---:|---:|---:|
| Bare local code | External target or unbound state | 2 | 24 | 12 |
| Display alone | Local definition text | 2 | 32 | 16 |
| External system and code | Local definition text | 2 | 32 | 16 |
| Exact dictionary occurrence and local code | External target or unbound state | 0 | 0 | 0 |

The rows overlap. A textual difference warrants reconciliation, without establishing a clinical contradiction. Even the scoped key identifies only a term in this snapshot. Preserve the digest, XML occurrence, enclosing dictionary, ordered question and option position. A record also needs patient, event and repeat identity. Require the terminology steward to supply the intended system release, permitted value set, mapping direction and equivalence for each use before recoding.

The [authoring comparison](https://arketyper.no/ckm/rest/v1/templates/1078.60.859/oet?asset-version=4) and [context evidence](../../validation/norway/context-evidence.json) distinguish external answer assertions from restrictions on omitted siblings. Sixteen questions have both, one has only a sibling restriction and one has only an answer assertion. Twelve sibling selectors omit a higher fixed name. Keep the collection's existence, the element's occurrence count and its value's existence separate. A required element can lack a value. Never fill a code, fixed text or date from a group title or explanatory note.

### Clinical chemistry, asset 2

**Reject prefill and conversion.** At one-based constraint attributes 2 and 6 the [authoring strings](https://arketyper.no/ckm/rest/v1/templates/1078.60.678/oet?asset-version=2) contain a comma and the [operational magnitudes](https://arketyper.no/ckm/rest/v1/templates/1078.60.678/opt?asset-version=2) join the digits. If the comma is decimal, each operational magnitude is tenfold. A dotted decimal elsewhere survived. Neither syntax checks nor language headers establish the intended value or exporter locale.

The [earlier draft](https://arketyper.no/ckm/rest/v1/templates/1078.60.678/oet?asset-version=1) has a different integer without a unit at the full selector for 2. The earlier local match for 6 is rule 4 under a different higher named group. Its unit and precision cannot be inherited. Earlier rule 6 concerns a different path and type. The prior OPT request returned 404. No historical correction is justified. Require a reconciled, versioned source with full ancestry, allowed units, ranges, precision, dependency closure and explicit default intent. Keep all eight defaults unapplied. See the [history evidence](../../validation/norway/chemistry-history.json), [OET 1.0.1 schema](https://specifications.openehr.org/releases/ITS-XML/Release-2.0.0/components/OET/Release-1.0.1/CompositionTemplate.xsd) and [operational numeric type](https://specifications.openehr.org/releases/ITS-XML/Release-1.0.2/components/ALL/BaseTypes.xsd).

### SYSVAK, asset 1

**No administration or notification can be inferred.** The [OPT](https://arketyper.no/ckm/rest/v1/templates/1078.60.900/opt?asset-version=1) supplies 11 projected questions under the description of an optional ACTION. Seven lie within a repeating group. One question itself repeats. Keep the omitted two-code restriction in the same occurrence as its sibling. Neither code is selected. Both Boolean answers may remain absent. Review the narrowed integer domain before transfer.

Keep each of two transition alternatives paired with its own current state and optional local step. If an ACTION is recorded, the [RM 1.1.0 ACTION requirements](https://specifications.openehr.org/releases/RM/Release-1.1.0/ehr.html#_action_class) still apply. The missing explicit time constraint supplies no event time. Require a verified workflow, transition, actual time, repetition identity and applicable protocol identifiers. The [context review](../research/norwegian-question-context.md#sysvak) records no selected transition.

## Helsenorge only

| Review case | Disposition and remaining evidence |
|---|---|
| H1 · Translation and coding | Require every language variant, the exact form identity and business version, stable item references and ordered options. Compare system, version, code, display, initial selection and conditions independently. The [Structor mapper](https://github.com/helsenorge/structor/blob/d177a787cb1dd718094296f07e85e97526e3f55a/web/src/helpers/FhirToTreeStateMapper.ts#L145-L155) lost two variants in the short-tag case and merged translated displays for a shared code across systems. Distinct codes retained displays but still lost initial selection. Reconcile every change before reuse. Apply [language guidance, revision 3](https://helsenorge.atlassian.net/wiki/spaces/HELSENORGE/pages/1853784080) and [quality checklist, revision 5](https://helsenorge.atlassian.net/wiki/spaces/HELSENORGE/pages/2009890817) only in that workflow. Obtain bilingual sign-off on prompts, options, polarity, help and validation messages. |
| H2 · Intent | The [recorded Refero 26.0.14 checks](../research/helsenorge-refero.md#observations) showed an untouched Boolean becoming false and missing version and language in fresh responses. [Default handling](https://github.com/helsenorge/refero/blob/97cbc4080996cc1a965c61c2f257305fe1ac1ce1/src/util/createQuestionnaireResponseAnswer.ts#L77-L94) cannot attest to a deliberate answer. Require independent evidence of the exact administered form, language, respondent, prior state and interaction. Check hidden, cleared and switched-language state before acceptance. |
| H3 · Profiles | Keep the [application policy 1.1.0](../../profiles/helsenorge/policy.json), [SDF distribution 0.1.38](https://registry.npmjs.org/@helsenorge/fhir-sdf/-/fhir-sdf-0.1.38.tgz), [national package 2.2.2](https://packages.fhir.org/hl7.fhir.no.basis/2.2.2) and [NHN test package 2.5.40](https://packages.fhir.org/no.nhn.fhir.helsenorge.profiles/2.5.40) distinct. Six instance checks had no errors, while ten of eleven draft definitions had 15 errors. Resolve missing slicing rules, the response canonical and itemControl representation with NHN. No profile claim or endpoint use follows. See the [source and validation findings](../research/helsenorge-validation.md). |
| Access and service codes | Under [NHN metadata revision 92](https://helsenorge.atlassian.net/wiki/spaces/HELSENORGE/pages/743014401), Volven 7618 concerns service area and 9603 concerns access restrictions. Block unresolved security metadata, including changes added by an editor. Retain the conflicting performer identifiers literally. A Norwegian OID prefix cannot attest to code validity, diagnosis, consent, delegation or routing authority. |

## Reproduction and limits

Use the [offline CKM prerequisites](../../validation/norway/README.md#verify-the-private-review-package) and the [Helsenorge test environment](../research/milestone9-validation.md#replay). Set `sources` to the full private CKM source cache, `cache` to the locked archive and OPT directory, `package` to the completed private review package and `history` to the separate chemistry cache. Keep them outside the checkout.

```bash
set -eu
umask 077
python3 -IB validation/norway/ckm.py --replay "$sources"
python3 -IB -m unittest discover -s validation/norway
python3 -IB -m unittest discover -s formats/opt -p 'test_*_review.py'
python3 -IB validation/norway/test_coding_scope.py --cache "$cache" --package "$package"
python3 -IB validation/norway/chemistry_history.py --cache "$history"
python3 -IB validation/norway/locale/schema_probe.py
python3 -IB validation/norway/locale/check.py
python3 -IB scripts/helsenorge.py test
python3 -B validation/helsenorge/test_profile.py
python3 -B validation/helsenorge/test_packages.py
python3 -B validation/helsenorge/fhir/test_check.py
node validation/helsenorge/terminology.mjs
node validation/helsenorge/structor/replay.mjs
```

The focused run passed 105 Norwegian tests, nine OPT review tests, the CKM source replay, the two-revision chemistry check, 12 schema controls and 84 parser outcomes. The new regression verified every original private package member, reproduced the blocked chemistry trace and rebuilt the two context reviews in memory. The [original 42 warnings](../../validation/norway/review.json) remain separate from the later checks with four local dictionaries. No dictionary was promoted to an external terminology.

The isolated Helsenorge run passed 2,055 Java checks, nine profile and client tests, seven package tests, five validator evidence tests, the independent term-table comparison and six Structor comparisons. The HL7 validator and browser observations are from [existing evidence](../research/milestone9-validation.md), without a new validator or browser run. This review used no terminology server, registry operation or clinical records.
