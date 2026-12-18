# Milestone 9 validation record

**Local result, 2026-12-18 UTC.** The [profile](../mappings/helsenorge.md) reproduced synthetic R4 review drafts and detected [Structor authoring losses](helsenorge-structor.md). These observations apply only to the Helsenorge integration. The published draft profiles and extensions contain structural errors. A fresh response in the tested public renderer can silently turn absence into a negative Boolean. Neither the example results nor a successful workflow establish acceptance by NHN.

| Check | Observed evidence |
|---|---|
| Java 21 generic core | 5,095 existing checks passed without including the Helsenorge profile in the build. |
| [Isolated Java profile](../../profiles/helsenorge/test/) | 2,055 checks passed across projection, locale and replay (448), authoring (186), typed response (1,161), Boolean and lifecycle checks (171) and Task (89). All three extended projections and independent localizations reproduced the follow-up fixture bytes. The six cross-language pairs were blocked. A numeric digest and five invalid code whitespace patterns failed without normalization.
| [CLI and client contracts](../../validation/helsenorge/test_profile.py) | Nine tests passed, including the [Skjema regression](../mappings/helsenorge-tasks.md#skjema-test-client). Without the profile, generic R4 inspection accepted Bokmål and Nynorsk forms and preserved an identifier without invoking Task routing. Both catalogue Tasks and the request Bundle were refused as Questionnaire inputs. A modified re-export digest blocked replay. Three manifests passed Draft 2020-12 schema checks. Java, Node and .NET returned identical report bytes for each matching pair and redacted a mismatch. A stale Task focus failed before a corrected local reference located Nynorsk. |
| [Package acquisition](helsenorge-packages.md) and [validator tests](helsenorge-validation.md) | Seven lock, archive and safety tests and five validator staging and evidence tests passed. Offline HL7 evidence matched the recorded JSON. |
| [R4 and explicit SDF checks](helsenorge-validation.md) | Nine base resources had zero errors and 15 warnings. Six of the same resources under the explicit drafts had zero errors and eight warnings. Eight malformed controls failed. Seven probes showed gaps in the checks. |
| **Definitions checked separately** | **15 errors in ten of eleven StructureDefinitions**, all missing slicing rules, plus 11 warnings and one information message. CI expects these exact source findings. No profile repair or deployment inference. |
| [Two additional R4 outputs](../../validation/helsenorge/fhir/extra-evidence.json) | Nynorsk conditional contact Q from independent input and Bokmål equipment Q from a multilingual ADL2 projection. Each exact file had no errors and one missing narrative warning. Duplicate links and an empty group were rejected. Base R4 only. |
| [Public ADL snapshot](norwegian-modelling.md) | 47 matching English and Bokmål term IDs. No Nynorsk. Four parser conversion warnings. No translated model redistribution. |
| [Structor and response checks](../../validation/helsenorge/fhir/authoring-evidence.json) | Six [editor results](../../validation/helsenorge/structor/) reproduced. Base R4 accepted a fresh response without version and language linked to the original and the re-exported form (two and four warnings per pair respectively). Both wrong-type controls failed. The local profile blocked identity loss and added security metadata. |
| [Workbench](../mappings/helsenorge-panel.md) | TypeScript build, 25 frontend tests, 12 HTTP/worker tests and 24 Chromium scenarios with optional readers passed, including eight specific to Helsenorge. They cover uploads, mobile preview, changing languages, exact download bytes, blocked results, response invalidation, model changes, Task inspection and comparison of the original and edited forms. |
| [Helsenorge Refero 24.1.2 and 26.0.14](helsenorge-refero.md) | Milestone 9 recorded 36 browser cases on each version. The [security follow-up](../security/milestone10-follow-up.md) retired execution of 24.1.2 and repeated 26.0.14. Additional checks exposed initial values, visual versus stored answers and stale state on a language switch. The tests verify the observed behaviour, including unsafe defaults. They cover the isolated components with public dependencies. |

## Replay

Use the [development prerequisites](../tutorials/developer-onboarding.md) including the locked Python schema dependencies, JDK 21, Node 24, .NET 10.0.405, Python 3.12 and Chromium. Build from the repository root on a trusted Linux host. The [canonical](../../.github/workflows/canonical.yml), [formats](../../.github/workflows/formats.yml), [FHIR](../../.github/workflows/fhir-validation.yml) and [workbench](../../.github/workflows/workbench.yml) workflows separate package acquisition and execution.

```bash
python3 scripts/core.py --fetch test
python3 scripts/helsenorge.py test
python3 -B validation/helsenorge/test_profile.py -v
python3 scripts/check-docs.py

# Acquire pinned validation inputs before offline checks.
python3 scripts/validate-questionnaires.py --fetch-only
python3 validation/helsenorge/packages.py --fetch
python3 -B validation/helsenorge/test_packages.py -v
python3 -B validation/helsenorge/fhir/test_check.py -v
work="$(mktemp -d)"
python3 -B validation/helsenorge/fhir/check.py > "$work/result.json"
cmp "$work/result.json" validation/helsenorge/fhir/evidence.json
bash validation/helsenorge/fhir/check-extra.sh

# Independent ADL parser and model snapshot in a private external cache.
export COMPARISON_CACHE="${COMPARISON_CACHE:-$PWD/../bridge-comparison-cache}"
npm ci --prefix contracts/typescript --ignore-scripts --no-fund --no-audit
bash comparison/typescript/prepare.sh
node validation/helsenorge/terminology.mjs
```

Follow the [workbench test instructions](milestone8-validation.md) with `BRIDGE_TEST_FORMATS=1` for all readers. Without the optional reader cache, HTTP tests skip two cases and browser tests omit the candidate scenario. The [Structor replay](../../validation/helsenorge/structor/) and [Refero reproduction](helsenorge-refero.md#reproduce) use separate test dependencies and fixed synthetic inputs. No live Structor import, NHN integration, clinical or bilingual approval, terminology expansion, patient identity or safety assessment was performed.
