# Evidence from the Web Template experiment

Recorded 2026-12-18 UTC. [Run the experiment](../tutorials/proof-of-concept.md) or inspect the [machine-readable validation summary](evidence/poc-validator.json).

## Model choice and evidence

The [openEHR ITS-REST 1.1.0 Definition API](https://specifications.openehr.org/releases/ITS-REST/Release-1.1.0/definition.html) describes the `application/openehr.wt+json` representation. Its WebTemplate, Tree and Child shapes informed the input envelope. The version string `2.3` comes from the actual fixture. We did not infer general conformance or a complete recursive grammar from the REST schema. The EHRbase SDK [node](https://github.com/ehrbase/openEHR_SDK/blob/53675f9390e9de8e2e3ea06bddf72dac54c28c91/web-template/src/main/java/org/ehrbase/openehr/sdk/webtemplate/model/WebTemplateNode.java) and [input](https://github.com/ehrbase/openEHR_SDK/blob/53675f9390e9de8e2e3ea06bddf72dac54c28c91/web-template/src/main/java/org/ehrbase/openehr/sdk/webtemplate/model/WebTemplateInput.java) sources confirm that dependencies, annotations, cardinalities, bindings, lists and validations can matter. Unsupported features trigger refusal or explicit losses.

The public [EHRbase SDK body-temperature fixture](https://github.com/ehrbase/openEHR_SDK/blob/53675f9390e9de8e2e3ea06bddf72dac54c28c91/test-data/src/main/resources/webtemplate/multi_occurrence.json) at commit `53675f9390e9de8e2e3ea06bddf72dac54c28c91` exercises repeated observations and events, required temperature, two unit-specific limits, terminology and dependent fields. Template ID is `ehrbase_multi_occurrence.de.v1`, default language `en`. Raw SHA-256 is `d14c4b011bdee846c5a5da173a7746e580c701a01b626af4a01866d12c690cef`. This is a real public test model. Clinical deployment or endorsement has not been established.

The [repository licence](https://github.com/ehrbase/openEHR_SDK/blob/53675f9390e9de8e2e3ea06bddf72dac54c28c91/LICENSE.md) covers software under Apache-2.0. The [associated OPT](https://github.com/ehrbase/openEHR_SDK/blob/53675f9390e9de8e2e3ea06bddf72dac54c28c91/test-data/src/main/resources/operationaltemplate/ehrbase_multi_occurrence.de.opt) has an empty Copyright detail. That leaves upstream model, text and terminology reuse rights unresolved. Neither this model nor its generated resources are redistributed here. The committed fictional fixture and all answer data were authored for this experiment.

Output decisions follow the published FHIR R4 4.0.1 [Questionnaire](https://hl7.org/fhir/R4/questionnaire.html), [item definitions](https://hl7.org/fhir/R4/questionnaire-definitions.html) and [QuestionnaireResponse](https://hl7.org/fhir/R4/questionnaireresponse.html). The converter emits a draft experimental Questionnaire and a completed synthetic QuestionnaireResponse, both without `meta.profile`. No SDC implementation guide, national profile or extraction behaviour was validated.

## Conversion observations

| Input | Default policy | Nodes projected | Loss findings | Synthetic answer projection |
| --- | --- | --- | --- | --- |
| Local fictional template | Subset emitted | 2 groups + 2 questions of 4 nodes | 1 omitted description | Boolean false and a short string |
| EHRbase temperature | Rejected, exit 2 | Only explicit preview emits 3 groups + 1 question of 19 nodes | 17 errors and 8 warnings | One decimal magnitude and literal unit in preview |

In preview, 15 source nodes are omitted. Each has a manifest entry. The other two error findings cover the quantity limits enforced only by the local checker and the unmapped terminology bindings. Eight source descriptions are omitted. These counts describe converter decisions and must be interpreted separately from validation errors. A completed response means all required **projected** items in this example are answered. It leaves clinical requirements unmet.

## Independent check

Using OpenJDK 21.0.13 and Node 24.22.3, the [HL7 FHIR Validator CLI 7.0.10](https://github.com/hapifhir/org.hl7.fhir.core/releases/tag/7.0.10) checked all four generated resources against R4 core 4.0.1. Each Questionnaire was also loaded through `-ig`. The switch `-questionnaire required` required each response to reference a loaded Questionnaire. `-allow-example-urls true` permitted synthetic example.org canonicals. HTTP was disabled inside the validator with `-no-http-access` and remote terminology with `-tx n/a`. Registry version lookups report blocked requests before falling back to explicitly seeded packages. The validator loads additional R5 dependencies internally. The validation target remained 4.0.1.

| Resource | Errors | Warnings | Notes |
| --- | ---: | ---: | ---: |
| Local Questionnaire | 0 | 2 | 0 |
| Local QuestionnaireResponse | 0 | 1 | 0 |
| Temperature preview Questionnaire | 0 | 2 | 0 |
| Temperature preview QuestionnaireResponse | 0 | 1 | 0 |
| Negative control, wrong answer type | 1 | 1 | 0 |

The four positive results have six warnings. Each resource lacks a narrative (`dom-6`) and both Questionnaires have an offline BCP 47 language check unavailable. Replacing the temperature answer with a Boolean produced the expected type error. This confirms response checking was active. Offline validation cannot verify terminology bindings, unit semantics, rendering, behavioural equivalence or clinical fitness. No openEHR template or Composition was generated for independent openEHR validation. Internal tests exercise only this implementation.

## Replay

Use Bash, GNU coreutils including sha256sum, realpath and timeout, tar, curl, Node 22+ and Java 21. The [runner](../../scripts/poc-validate.sh) lists each source URL, version and SHA-256, including the validator JAR and eight package archives. Allow about 230 MB of downloads, temporary disk space for extracted packages and up to 2 GiB of Java heap. Each validator invocation has a 180-second timeout.

```sh
bash scripts/poc-validate.sh
```

The public package endpoint returned transient HTTP 502 and 403 responses during a repeat download. Retrying the affected official URL for `hl7.fhir.uv.extensions.r4/5.2.0` returned the pinned bytes. The successful full-script replay used a local cache of verified downloads. A failed fetch or checksum stops the script. To reproduce without network access, set `POC_CACHE` to an absolute directory containing `multi_occurrence.json`, `validator_cli.jar` and the eight archives named `<package-name>.tgz` using the names in the runner. Cached files undergo the same hash checks. The script uses a disposable package cache, checks four successes and requires the specific negative control error. Output hashes in the evidence summary use UTF-8 JSON with two-space indentation, original key order and no trailing newline. The per-conversion `validation.status` stays `not-run` because this external script is separate.

```sh
POC_CACHE=/absolute/path/to/cache bash scripts/poc-validate.sh
```
