# Cistec comparison run

2026-12-18, Linux, CPython 3.12.14. This was a temporary research run outside the bridge repository. No Gradio service, uploaded form, live endpoint, CDR or FHIR validator was involved.

## Reproduce on synthetic content

Use a disposable environment and inspect [the pinned upstream project](https://github.com/cistec-com/openEHR2FHIRquestionnaire/blob/f801fa149005f1ac05c5ffe3ea809745510fc277/README.md) and its [MIT licence](https://github.com/cistec-com/openEHR2FHIRquestionnaire/blob/f801fa149005f1ac05c5ffe3ea809745510fc277/LICENSE) first. The files inspected here are the two CLI modules and `samples/sample_webtemplate.json` from commit `f801fa149005f1ac05c5ffe3ea809745510fc277`. The two Python Git blob IDs were `aa19c896e2caf924b40ad9a75cf518dfff9053a6` for the forward converter and `f10537c8e89829d1f6aa003d6804960826c2e6c3` for the response converter. In an isolated checkout at that revision, with an active disposable Python environment, use the following commands.

```sh
python3 -m pip install --only-binary=:all: pycountry==24.6.1 requests==2.32.5
python3 webtemplate_to_fhir_questionnaire_json.py --input samples/sample_webtemplate.json --languages en,de --fhir_version R4
python3 webtemplate_to_fhir_questionnaire_json.py --input samples/sample_webtemplate.json --output r5 --fhir_version R5
```

The [forward module](https://github.com/cistec-com/openEHR2FHIRquestionnaire/blob/f801fa149005f1ac05c5ffe3ea809745510fc277/webtemplate_to_fhir_questionnaire_json.py#L7-L18) imports `pycountry`. The [response module](https://github.com/cistec-com/openEHR2FHIRquestionnaire/blob/f801fa149005f1ac05c5ffe3ea809745510fc277/fill_composition_from_response.py#L1-L10) imports `requests`. The README's dependency-free CLI guidance did not match these imports. These are the direct dependency versions used for the smoke test. Their transitive dependencies were not locked. Installation required network access. Conversion used local files.

Run this independent probe in that checkout after those commands. It tests helper behaviour directly, deliberately omitting any claim that the response belongs to the upstream sample or was independently validated.

```python
import glob
import json
from pathlib import Path
from webtemplate_to_fhir_questionnaire_json import map_rmtype_to_fhir_type
from fill_composition_from_response import process_questionnaire_bundle

files = glob.glob("20*-sample_webtemplate-*.json") + glob.glob("20*-r5-*.json")
for filename in sorted(files):
    form = json.loads(Path(filename).read_text(encoding="utf-8"))
    question = form["item"][0]["item"][0]["item"][0]
    print(form["language"], question["type"], len(question["answerOption"]))

for kind in ["DV_URI", "DV_DURATION", "DV_PROPORTION", "DV_CODED_TEXT"]:
    node = {"rmType": kind, "inputs": [
        {"type": "CODED_TEXT", "list": [], "listOpen": True}
    ]}
    print(kind, map_rmtype_to_fhir_type(node, "R5"))

response = {
    "resourceType": "QuestionnaireResponse", "status": "completed",
    "item": [{"linkId": "g", "item": [
        {"linkId": "g/a", "answer": [{"valueString": "one", "item": [
            {"linkId": "g/a/b", "answer": [{"valueBoolean": False}]}
        ]}]},
        {"linkId": "g/c", "answer": [{"valueAttachment": {
            "contentType": "text/plain", "data": "SGk="
        }}]}
    ]}]
}
print(process_questionnaire_bundle(response, ctx_territory="GB"))
```

## Observations

| Check | Result |
| --- | --- |
| Upstream [sample](https://github.com/cistec-com/openEHR2FHIRquestionnaire/blob/f801fa149005f1ac05c5ffe3ea809745510fc277/samples/sample_webtemplate.json), R4 | English and German each had one `choice` leaf with two options. |
| Same sample, R5 | English had one `coding` leaf with two options. Dates and output filenames vary with time. |
| R5 helper, synthetic types above | Returned `uri`, `time`, `text`, `question` respectively. Compare the [R5 code system](https://hl7.org/fhir/R5/codesystem-item-type.html), where the selectable URL type is `url` and `question` is abstract. A duration is semantically distinct from a time of day. |
| Response helper | Only `g/a` = `one` reached the FLAT clinical fields. Context contained GB, en, Unknown Author and 238. The nested false answer and attachment were absent with no loss diagnostic. The wrapper's questionnaire reference was empty. |

The helper's default setting in this call need not match the CLI, which passes an explicit argument. These observations are revision-specific. This test checks code execution and observable loss only. It establishes neither FHIR validity nor openEHR acceptability.


## Same clinical model as the bridge proof of concept

For a second forward run we used the public, unpopulated [body temperature Web Template 2.3](https://github.com/ehrbase/openEHR_SDK/blob/53675f9390e9de8e2e3ea06bddf72dac54c28c91/test-data/src/main/resources/webtemplate/multi_occurrence.json) from the EHRbase SDK, checked against the same SHA-256 as [the bridge runner](../../../scripts/poc-real.sh). Keep the file and generated forms in temporary storage. See the [fixture rights review](../licensing-analysis.md).

```sh
set -e
echo "d14c4b011bdee846c5a5da173a7746e580c701a01b626af4a01866d12c690cef  multi_occurrence.json" | sha256sum -c -
python3 webtemplate_to_fhir_questionnaire_json.py --input multi_occurrence.json --fhir_version R4
```

The generated English Questionnaire contained three groups and five questions. Both the observation and event groups were repeatable. The required temperature question had two unit options. These constraints describe a test model and have no clinical authority.

| Source unit | Source validation | Generated temperature item |
| --- | --- | --- |
| `Cel` | 0 ≤ magnitude < 100, precision 1 | Single shared decimal minimum 0 and maximum 200 |
| `[degF]` | 30 ≤ magnitude < 200, precision 1 | Same shared minimum and maximum |

There were no per-unit bounds, upper exclusivity or precision constraints on that item. For example, the exported extrema alone would not exclude 100.0 Cel. The probe examined generated JSON and made no assumptions about renderer or validator behaviour.
