# Why a text substitution aborted and two FHIR warnings appeared

**Milestone 11 · 18 December 2026 · synthetic family history.** Four text substitutions violate the reviewed OPT. Each reached the same SDK exception. On the FHIR side, the original responses lack narrative and the offline terminology package lacks language concepts. A generated English summary and an isolated one-code fragment address these independently. **HL7 Validator also accepted a summary that changed “Answer withheld” to “No”.** The bridge stopped that return transfer.

The [19 December independent review](independent-family-review.md) traces the other `dom-6` to a separately authored activity draft. It compares the untouched source with an opt-in review copy and tests the visible wording of all four narratives.

## Locate the DV_TEXT failure

The [original 18 controls](composition-validation.md#negative-controls) remain unchanged. The [ten-case investigation](../../validation/authoring/dv-text-evidence.json) starts with the exact record, tests object ordering separately, and runs the original again at the end. It uses EHRbase SDK 2.37.0, Archie 3.13.0, Web Template 2.3, XMLBeans 3.1.0 and ITS-XML 1.0.2. The tests update the native and context pins on each altered record. An old digest cannot explain the type refusals.

| Input | Archie RM violations on JSON | Web Template validation | Direct OPT and bridge |
|---|---:|---|---|
| Original Boolean before and after | 0 | Completed, 0 | Both match |
| Same Boolean with sorted JSON keys | 0 | Completed, 0 | OPT matches. Exact replay blocks with `NATIVE_REPLAY` |
| Patient `at0003` as `DV_TEXT` containing “false” in sorted and original order, then “demo” in sorted order | 0 each | Exception in all three | `rm-type` and `ABSENCE_COMPOSITION_BOOLEAN` |
| Relative’s `at0007` marker as `DV_TEXT` containing “true” | 0 | Same exception | Same two refusals |
| Same sorted “false” under a synthetic test OPT changing only `at0003` to `DV_TEXT` | 0 | Completed, 0 | Direct match. Altered OPT excluded from conversion |
| Duplicate entry | 0 | Completed, 1 | `cardinality` and header refusal |
| Missing composer | 1 | Skipped after RM violation | Narrow OPT walker does not check this header. XSD and bridge reject |

The four incompatible texts survived typed SDK JSON readback, XML schema validation and SDK XML readback with zero XML RM violations. The [RM](https://specifications.openehr.org/releases/RM/Release-1.1.0/data_types.html) permits text as a value type in general. Here the OPT requires a Boolean. The Web Template walk ran on the SDK object read from JSON. XML was an independent readback check.

The [probe](../../validation/authoring/DvTextProbe.java) captured the projected inputs. Both original leaves expose only `BOOLEAN`. The test OPT exposes `TEXT` on the patient leaf. In this [locked SDK](../../validation/instances/openehr/runtime.tsv), `ValidationWalker` dispatches by the supplied RM class. `DvTextValidator.validate` requests a text input and `WebTemplateValidationUtils.getInputWithType` calls `Optional.orElseThrow` on an empty result. This throws `java.util.NoSuchElementException` before the SDK returns a violation list. By contrast, the quantity validator can proceed with empty optional input lists, consistent with the earlier quantity substitution returning zero. These results describe this binary and fixture only.

The [driver](../../validation/authoring/validate_dv_text.py) requires the precise exception class and call sites and a null violation count. It fails on drift, including a future SDK that fixes the exception. Reinvestigate on upgrade. Never turn a failed call into a clinical verdict. The altered OPT is a diagnostic control only.

## Separate language, narrative and clinical consistency

The [offline evidence](../../validation/authoring/narrative-standards.json) uses HL7 Validator 7.0.10 with HTTP disabled, `-tx n/a`, example URLs allowed and the exact Questionnaire required in the response runs. The same form was also checked against the explicit SDC 4.0.0 **Questionnaire** profile in a separate process. The responses were checked against base R4 4.0.1 and their versioned form. No SDC response profile claim is made.

| Terminology available | Form | Each of three plain responses | Each of three responses with summary |
|---|---|---|---|
| Pinned packages alone | Language warning | Language and `dom-6` warnings | Language warning |
| Same packages plus temporary `en` fragment | All OK | `dom-6` warning | All OK |
| Replace `en` with `fr` only | Missing-code warning | Outside this control | Original interview again reports an unvalidated code |

**Language.** The preferred [Common Languages](https://hl7.org/fhir/R4/valueset-languages.html) binding lists 56 codes including `en`. The maximum binding is [All Languages](https://hl7.org/fhir/R4/valueset-all-languages.html). The [THO 6.2.0 entry](https://terminology.hl7.org/6.2.0/CodeSystem-v3-ietf3066.html) for `urn:ietf:bcp:47` has `content=not-present`. A resolved URI alone supplies no concepts. Both resource types received `TERMINOLOGY_TX_WARNING` on `language`.

The [validator harness](../../validation/authoring/validate_narrative.py) checks the package and member digests, then cross-checks the unique code and display against the validator’s bundled `lang.dat.txt`. Each private CodeSystem is experimental, contains one exact pair, declares `content=fragment` and uses a local version `R4-4.0.1` distinct from THO’s `2.0.1`. No dictionary is attached to the form or exported. When only French is present, `Code_found_in_expansion_however_` explicitly says the English code has not been validated. The invalid tag `en_US` produces errors. This check covers the selected English code only. It cannot establish general BCP 47 support or current IANA registry coverage.

**Narrative.** [DomainResource](https://hl7.org/fhir/R4/domainresource.html) recommends human-readable text through `dom-6`. The form already has text. The new [policy](../adr/0023-family-validation-diagnostics.md) adds [Narrative](https://hl7.org/fhir/R4/narrative.html) to the response with [status additional](https://hl7.org/fhir/R4/codesystem-narrative-status.html) because dates and roles come from the pinned context. An empty XHTML div fails `txt-2`. The false-summary control passes HL7 but receives `NARRATIVE_MISMATCH` after both pins are recomputed. A wrong answer type, a different Questionnaire version and omission of the form's version algorithm still trigger independent errors.

**What survived.** Six [transfers](../../validation/authoring/verify_narrative.py) compare the model, ordered sample, OPT, form, manifests, complete COMPOSITION, execution and record context. Removing the added `text` recovers the exact original response bytes, including all markers. Only the corresponding native digest changes in the response context. The three cases cover withheld and absent details, then an optional third relative with a false or true answer. No verified clinical binding, rendering guarantee, general text import or semantic equivalence follows.

## Check the earlier scoped forms separately

The [original scoped runs](scoped-validation.md) had four warnings per pass on the four outputs. Two concerned `en`. The other two were `Error_validating_code_running_without_terminology_services` on the `g` and `kg` Coding values under `questionnaire-unitOption`. The [additional runs](../../validation/authoring/scoped-terms.json) keep all four output files and the independent Questionnaire unchanged.

The locked validator includes two different UCUM files. The [probe](../../validation/authoring/UcumProbe.java) selects `/ucum-essence.xml`, version 2.2 dated 17 June 2024, by path, SHA-256 and reported version. The distinct `/ucum/ucum-essence.xml` declares 2.0.1. Only 2.2 matches the [measurement declaration](../../examples/clinical-models/paired-measurements.json). The bundled `org.fhir.ucum.UcumEssenceService` checks syntax, mass, canonical unit and display outside the FHIR validation pass. Both declared codes have canonical unit `g`. The [harness](../../validation/authoring/validate_scoped_terms.py) requires agreement with the original model and the generated Coding before constructing a temporary case-sensitive `content=fragment` for just these two UCUM 2.2 codes. There is no magnitude conversion. See [UCUM](https://ucum.org/ucum) and the [licensing assessment](licensing-analysis.md). No UCUM table is distributed.

With both temporary fragments, the four generated forms had zero errors and warnings under R4 and the selected SDC profile. The two SDC informational messages for `minOccurs` and `maxOccurs` remain. The independently authored input retains `dom-6` in base R4. Its author supplied no narrative. The bridge does not rewrite that source. No assertion is made about validating arbitrary language tags, Norwegian variants or other UCUM codes.

| Deliberate change | UCUM check | HL7 R4 and SDC with fragments | Import with a refreshed native pin |
|---|---|---|---|
| `kg` → `Kg` | Invalid case-sensitive code | Unknown code in fragment | `UNIT_KEY_MISMATCH` |
| `kg` → `s` | Valid time unit | Unknown code in fragment | `UNIT_KEY_MISMATCH` |
| `kg` → `mg` | Valid mass outside the two declared options | Unknown code in fragment | `UNIT_KEY_MISMATCH` |
| First unit version changed | No 2.2 evidence for another edition | No terminology service for that version | `MANIFEST_CONFLICT` |

The neutral declaration still determines allowed units, precision and limits. The fragment cannot distinguish an invalid unit from a valid code outside its scope. Run these checks in a fresh shell after preparing the [same offline dependencies](scoped-validation.md#reproduction).

```bash
set -eu
umask 077
work=$(mktemp -d)
python3 -IB scripts/core.py build
python3 -IB validation/authoring/verify_scoped.py --stage "$work/scoped"
python3 -IB validation/authoring/validate_scoped.py --check "$work/scoped"
python3 -IB validation/authoring/validate_scoped_terms.py --check "$work/scoped"
```

## Reproduction and sources

Follow the [record walkthrough](../mappings/family-composition.md#reproduce-both-transfers) and [diagnostic commands](../mappings/family-composition.md#check-a-narrated-response). A missing file, changed input or unexpected validator issue fails the check. The [workflow](../../.github/workflows/reverse-validation.yml) prepares the exact external dependencies. To inspect the validation methods with the same JDK 21 and cached binary, run the following offline.

```bash
sdk="$COMPARISON_CACHE/instance-sdk/org/ehrbase/openehr/sdk/validation/2.37.0/validation-2.37.0.jar"
sha256sum "$sdk"
java -m jdk.jdeps/com.sun.tools.javap.Main -classpath "$sdk" -p -c -l \
  org.ehrbase.openehr.sdk.validation.webtemplate.{ValidationWalker,DvTextValidator,WebTemplateValidationUtils,DvQuantityValidator}
```

Inspected the locked publications and binaries on 18 December 2026. See the [openEHR register](evidence/openehr-sources.tsv) for RM 1.1.0 of 29 September 2020, [FHIR register](evidence/fhir-sources.csv) for R4 of 1 November 2019 and SDC, and [selected SDC and extension dependencies](../../validation/authoring/absence-standards.json) including the limited 5.3.0-ballot-tc1 extension inputs. The THO 6.2.0 package is dated 22 January 2025. Its CodeSystem resource is dated 20 March 2019. The [SDK validation JAR](https://repo.maven.apache.org/maven2/org/ehrbase/openehr/sdk/validation/2.37.0/) has SHA-256 `9445413a9be78800c38a3312f9b2504d7b9f62bf73c52ffff152ad32cf4338bf`.
