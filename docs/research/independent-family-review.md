# Who answered, whose history and which warning?

**19 December 2026 · Milestone 11 · synthetic engineering review.** The patient answered about themselves and every relative. The previous review archive incorrectly described the third relative as the respondent in two index captions. The samples and generated narratives identify the patient as the respondent. The corrections below apply to the reading guide. The [original evidence](family-refusal-review.md#evidence-and-limits) is unchanged.

The remaining `dom-6` warning in the scoped form tests belongs to a **different artefact**, an independently authored activity Questionnaire. The [new R4 review copy](#trace-the-narrative-warning) resolves that warning. Neither this copy nor the family tests establish clinical equivalence.

## Review the family history

The [independent expectations](../../validation/authoring/family_fixtures.py) start from a reviewed synthetic interview, its declared paths and explicit roles. The [comparison](../../validation/authoring/review_family.py) constructs the two native inputs separately. It checks the existing manifests against those expectations, requires the case with two relatives to reproduce exactly and runs each direction from its own input. The patient `index` reports no prior symptom for themselves in these five cases. The patient's answer is `own`. Each relative has a separate historical event.

| Subject of report | Effective date | ClinicalSample 0.3.0 | R4 child in `family` | OPT child in `at0004` |
|---|---|---|---|---|
| A | 2024-05-01 | Details present. Field `statement` has `withheld`, system `urn:example:synthetic-absence`, version `1` | `bridge-reason-1` true | `at0007` true |
| B | 2023-06-01 | Details absent. No field ID or reason | `bridge-absent` true | `at0006` true |
| C | 2025-06-12 | Patient reports no for C, `answer-c` | `related` false | `at0005` false |
| D | 2025-06-13 | Patient reports yes for D, `answer-d` | `related` true | `at0005` true |

The earlier [three narrated responses](../../validation/authoring/narrative-standards.json) use AB, ABC with “no” for C and ABC with “yes” for C. They do not contain D. The new [five-case comparison](../../validation/authoring/family-review.json) uses AB, ABC, CBA, ACD and ADC as defined above.

**Ten successful transfers.** Every output matched the independently expected target definition, manifest, data and context bytes. Each reconstituted model and ordered sample also matched. Regrouping the full rows by subject and event preserved the parent link, identity, date and state across intact reorderings. All five records passed Archie RM, the EHRbase Web Template walk and the direct OPT comparison. Their linked R4 responses passed with the expected plain-response narrative warning. Verified clinical bindings remain zero.

**The same bytes can describe the wrong people.** Swap just the two Boolean values in ACD. The resulting response and record are each byte-identical to their legitimate ADC counterpart. The native validators see the same input. Refreshing the native digest and occurrence file pin while retaining the ACD assignment produces `SAMPLE_LOCK` in both directions. Even the correct ADC occurrence file with the old execution produces `EXECUTION_BINDING`. Keep the trusted sample and execution independently. If all trusted inputs are replaced together, a consistency check cannot recover the original assignment.

### Where validators disagree

The [new controls](../../validation/authoring/family-review.json) blocked 12 transfers from R4 and 10 from openEHR. These are separate from [the 18 earlier record changes and four text substitutions](family-refusal-review.md). Seven of those earlier changes passed the two SDK checks and direct OPT comparison. An interrupted template walk has no violation count.

| New challenge | Independent result on the tested input | Bridge |
|---|---|---|
| Missing alternatives, unanswered item or false marker | The linked validator flagged the required group with no child. It did not flag the empty answer or false marker. Archie caught the two missing structures. The false marker passed both SDK checks and direct OPT comparison. | All refused, including `MARKER_MUST_BE_TRUE` |
| Standard FHIR data-absent-reason on item, answer or primitive | The literal `withheld` triggered two errors. `masked`, `asked-declined`, duplicate extensions and a competing false value did not produce errors in this run. | All refused. Neither the reason nor its scope is interchangeable with the local assertion. |
| openEHR `null_flavour` 272 with or without `null_reason` | Zero RM violations. One template violation and a direct OPT existence mismatch for each. | Both refused |
| `null_reason` alone, code 433 from another group, or a value plus null flavour | One RM violation per case. The template walk was skipped. | All refused |

All 16 plain response inputs retained `dom-6`. The [standards review](family-absence-standards.md) explains why substituting one standard code or dropping a group would change the meaning. The [Java tests](../../core/src/test/java/org/openehr/bridge/FamilyPermutationTests.java) independently enumerate both patient answers and four states for each of one to three entries. That gives 168 histories and 336 directional checks on the narrated route, including distinct events for one person, a leap day and date boundaries. Those generated cases exercise the bridge. Only the separately recorded native cases went through the external validators.

## Trace the narrative warning

The [publication follow-up](../mappings/sdc-publication.md) confirms the two outstanding profile errors independently and describes how to check an author-supplied revision.

The [independent input](../../examples/scoped-inputs/independent.json) is an English R4 draft, version 1.2.0. The new `scoped-narrative/1.0.0` operation accepts that narrowly defined interview with its verified independent [manifest](../../examples/scoped-manifests/independent-sdc.json) in extended mode. It adds `text.status = additional` and a readable XHTML `div`. The summary states the group and walking answer are required and location is optional and enabled only after yes. It supplies no patient answers.

The [driver](../../validation/authoring/validate_activity.py) removes the added text for a typed comparison, checks the manifest changed only at `nativeSha256` and independently reads both forms. Each produced the same 0.3.0 model, identical OPT bytes and the same OPT manifest. Compact JSON serialization can change whitespace. Preserve the original pair for exact source recovery. Existing narratives, strict mode, missing mappings, changed pins and departures from the supported interview are refused.

| HL7 Validator 7.0.10, HTTP and terminology server disabled | Untouched draft | Review copy |
|---|---|---|
| Base R4 4.0.1 | Language warning and `dom-6` | Language warning |
| Base R4 with the [one-code English fragment](validation-diagnostics.md#separate-language-narrative-and-clinical-consistency) | `dom-6` | Zero warnings and errors |
| Explicit SDC Questionnaire 4.0.0 with that fragment | Two errors and `dom-6` | Same two errors |

The SDC profile requires `Questionnaire.url`. Its `sdc-2` rule also requires a version algorithm when version is present. The author supplied neither. The bridge leaves those decisions to the publisher and makes no conformance claim. The [complete issue lists](../../validation/authoring/activity-narrative.json) preserve both profiles and both original baselines.

An empty `div` failed `txt-2`. HL7 base validation with the English fragment accepted both a false explanation of the condition and a reversed structured condition paired with unchanged text. The bridge rejected each mismatch with `FHIR_NARRATIVE` after refreshing the file pins. Text alone cannot detect the latter error.

### What a reader sees

The [browser check](../../validation/authoring/review_rendered.mjs) accepts only the four pinned resources in private, owner-controlled directories. It reconstructs the permitted paragraph markup, disables page scripts and network access and compares visible ordered paragraphs with a separately written English key. [Chromium results](../../validation/authoring/rendered-review.json) matched 22 paragraphs at each of 1280 × 850 and 360 × 850 and distinguished all 11 altered versions. The local run used Chromium 156.0.8078.79. The test covers prose only. It provides no user comprehension study, interactive SDC test, proof of relative identity or clinical sign-off.

## Reproduce the checks

Prepare the [pinned validator caches](absence-validation.md#standards-and-reproducibility), JDK 21, Python and Node dependencies as in [reverse validation](../../.github/workflows/reverse-validation.yml). Install Playwright from the web lock and its Chromium or set `BRIDGE_CHROMIUM` to a local executable. Use a private directory outside the checkout. Each destination must be new.

```bash
set -eu
umask 077
work=$(mktemp -d)
python3 -IB scripts/core.py test
python3 -IB validation/authoring/test_independent_review.py -v
python3 -IB validation/authoring/verify_absence.py --stage "$work/drafts"
python3 -IB validation/authoring/verify_composition.py --stage "$work/drafts"
python3 -IB validation/authoring/review_family.py --stage "$work/review" "$work/drafts"
python3 -IB validation/authoring/validate_narrative.py --stage "$work/narrated" "$work/drafts"
python3 -IB validation/authoring/verify_scoped.py --stage "$work/scoped"
python3 -IB validation/authoring/validate_activity.py --stage "$work/activity" "$work/scoped"
node validation/authoring/review_rendered.mjs --check "$work/narrated" --activity "$work/activity/questionnaire.json"
```

For a direct CLI reproduction in the same shell, compare the exported bytes with the validated Questionnaire. The library exposes [ScopedMappings.narrate and extractNarrative](../../core/src/main/java/org/openehr/bridge/ScopedMappings.java). Extraction replays the complete receipt. Select `manifest` instead of `native` for the revised mapping.

```bash
cp_bridge=".cache/core/classes:$(python3 -IB scripts/core.py classpath)"
bridge_scoped() { java -Xmx256m -cp "$cp_bridge" org.openehr.bridge.Main scoped "$@"; }
input=examples/scoped-inputs/independent.json
links=examples/scoped-manifests/independent-sdc.json
pin=8a153610495de0f0532b90c34921807186a44c5319deed177f2e2428b1b40935
bridge_scoped narrate sdc extended 2026-12-19 "$input" "$links" "$pin" > "$work/report.json"
bridge_scoped extract-narrative "$input" "$links" "$pin" "$work/report.json" native > "$work/copy.json"
cmp "$work/copy.json" "$work/activity/questionnaire.json"
```

### Sources and limits

Inspected the locked R4 4.0.1 and SDC 4.0.0 definitions offline on 19 December 2026. See the [release register](evidence/fhir-sources.csv), [validator and package inputs](../../validation/authoring/absence-standards.json), R4 [DomainResource](https://hl7.org/fhir/R4/domainresource.html) and [Narrative](https://hl7.org/fhir/R4/narrative.html), and the [SDC Questionnaire profile](https://hl7.org/fhir/uv/sdc/STU4/en/StructureDefinition-sdc-questionnaire.html). The selected extension inputs and temporary language fragment limit these runs. [ADR 0024](../adr/0024-independent-family-review.md) records the scope. Independent clinical review remains open.
