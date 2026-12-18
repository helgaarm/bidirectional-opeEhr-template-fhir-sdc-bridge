# Milestone 7 · Independent FHIR R4 checks for mapping inputs

On 2026-12-18 the [HL7 Validator CLI 7.0.10](https://github.com/hapifhir/org.hl7.fhir.core/releases/tag/7.0.10) reported **zero errors and nine warnings** on four synthetic resources against FHIR R4 4.0.1. It also accepted a broader relationship and a source version that no longer matched the form. The [execution record](../../validation/semantic/fhir/evidence.json) separates fixture checks, malformed controls and these two probes.

| Input | Errors | Warnings |
| --- | ---: | --- |
| [Equipment ConceptMap](../../examples/semantic/concept-map.json) | 0 | Missing narrative, unknown source system and unknown target system |
| [Equipment Questionnaire](../../mappings/openehr/reuse-demo-questionnaire.json) | 0 | Missing narrative and offline language check |
| [Temperature Questionnaire](../../mappings/openehr/reuse-temperature-questionnaire.json) | 0 | Missing narrative and offline language check |
| [Personal history Questionnaire](../../examples/semantic/history/questionnaire.json) | 0 | Missing narrative and offline language check |

The run reused the [published R4 package](https://hl7.org/fhir/R4/hl7.fhir.r4.core.tgz) and [locked dependencies](../../scripts/hl7-validator.lock.json) retrieved on [2026-12-18](milestone2-validation.md#reproduce-the-checks). See the [source register](evidence/fhir-sources.csv) for the published [ConceptMap](https://hl7.org/fhir/R4/conceptmap.html) and [Questionnaire](https://hl7.org/fhir/R4/questionnaire.html) specifications. The checks use base R4 with no SDC profiles or terminology service.

## What the controls show

The R4 `StructureDefinition-ConceptMap.json` permits zero or more targets per source element. Each supplied target requires exactly one `equivalence`. The `cmd-1` invariant requires a comment for `narrower` or `inexact`. Each malformed resource produced one expected error, with eight warnings across the three cases.

| Independent mutation | HL7 result |
| --- | --- |
| Drop the first target's `equivalence` | `Validation_VAL_Profile_Minimum` at `ConceptMap.group[0].element[0].target[0]` |
| Set it to `narrower` without a comment | `cmd-1` at the same target |
| Give the first equipment question its parent group's `linkId` | `que-2` at `Questionnaire` |

Two further maps each produced zero errors and the same three warnings as the original. Both retained the original map URL and business version.

- Changing the first target's `equivalent` to `wider` says the **target** has broader meaning than the source, per the R4 package's `CodeSystem-concept-map-equivalence.json`. That relationship cannot demonstrate equivalence.
- Changing `group.sourceVersion` to `v2` leaves the equipment form's item codes at `v1`. R4 permits a source version string. Validating each resource separately cannot establish that the string matches the form.

The separate [bridge terminology tests](../../core/src/test/java/org/openehr/bridge/SemanticTerminologyTests.java) classify the first change as `related` and the second as `unresolved` with a version mismatch. The synthetic code systems were unavailable to the HL7 validator. No code membership, mapping accuracy, openEHR path, reviewer identity or clinical approval follows from these checks.

The temperature and history forms were checked independently of the equipment map. The history question says “Asthma” under “Personal history” and carries the synthetic code `personal-asthma`. Both the [personal](../../examples/semantic/history/personal.json) and [family](../../examples/semantic/history/family.json) templates use the same label, local node ID and Boolean type. HL7 checks the form alone. Matching the subject and the [versioned catalogue codes](../../examples/semantic/history/catalog.json) is a separate [discovery and review decision](../adr/0011-semantic-review.md).

## Reproduce the checks

Run from the repository root with Python 3.12, JDK 21 and a private `POC_CACHE` (default `.cache/hl7`). The recorded Linux runs used Python 3.12.14 and OpenJDK 21.0.13. If the cache is empty, acquire the pinned files once with `python3 scripts/validate-questionnaires.py --fetch-only` and curl. A populated [formats cache](../../formats/validation/validate.py) also suffices.

```sh
set -eu
umask 077
work=$(mktemp -d)
python3 validation/semantic/fhir/test_check.py -v
python3 validation/semantic/fhir/check.py > "$work/semantic-fhir.json"
cmp "$work/semantic-fhir.json" validation/semantic/fhir/evidence.json
```

Three [staging tests](../../validation/semantic/fhir/test_check.py) passed. Two offline runs took about 24 seconds each and reproduced the same evidence bytes. The [runner](../../validation/semantic/fhir/check.py) checks the original resource bytes in a temporary home with hash-verified local dependencies. Only the fixed synthetic fixtures in a trusted checkout are supported. The shared reader rejects final path symlinks, duplicate keys and files larger than 1 MiB. Java runs with a 2 GiB heap limit, a 180-second timeout and `-tx n/a -no-http-access -allow-example-urls true`. These flags provide application-level controls.

The [shared outcome checker](../../validation/sdc/fhir/check.py) requires one OperationOutcome per case and compares exact error IDs, locations and counts. Missing, duplicate or unexpected outcomes, unknown message categories and fatal issues fail the run. The evidence records digests and message counts without validator diagnostics or resource text.
