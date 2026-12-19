# Verify a conversion warning with the HL7 FHIR Validator

**[Verify project terminology or prepare a separate readable copy](review.md).** The optional bound profiles leave only `dom-6` on the original warning. The view profiles verify a separate XHTML copy. The checks below retain the original unbound baseline.

Select the profile for the FHIR release in use. These draft `StructureDefinition` resources check the bridge’s [standalone OperationOutcome](../../contracts/conversion-warning.json). A host can run the HL7 validator without running the conversion engine or any bridge client. The [decision record](../../docs/adr/0030-warning-profiles.md) explains the trade-offs.

| FHIR release | Profile file | Profile ID | Warnings on each original notice |
|---|---|---|---|
| R4 4.0.1 | [r4.json](r4.json) | `bridge-conversion-warning-r4` | 2 |
| R4B 4.3.0 | [r4b.json](r4b.json) | `bridge-conversion-warning-r4b` | 3 |
| R5 5.0.0 | [r5.json](r5.json) | `bridge-conversion-warning-r5` | 2 |

Each file has a separate logical `url` under the project's namespace and a profile version of `1.0.0`. The URLs identify local definitions. No hosted resolver or FHIR server is required. Use the files from a trusted, pinned bridge revision. Never let the submitted document choose a profile, validator option or network endpoint.

## What to send

1. Read the [conversion report](../../docs/specifications/conversion-warning.md#read-the-result) with a strict JSON reader that rejects duplicate keys. Preserve the complete result for replay. A missing notice on a crossing report fails the host check.
2. Extract only `report.operationOutcome`, or `operationOutcome` from a standalone report. Keep the original English wording and the complete system URI including `#conversion-notices`. Keep display translations separate. The surrounding receipt, Questionnaire and Composition each have their own validation rules.
3. Load just the trusted release profile via `-ig` and explicitly select its `url` via `-profile`. There is no `meta.profile` in the warning. Loading definitions alone leaves the intended check uncertain.
4. Read the **validator's** output `OperationOutcome`. It describes the **input** `OperationOutcome`. Reject a failure to run, absent or unexpected results, validation errors, or a profile context mismatch. Do not infer success from the Java exit code. Retain all reported warnings.

## Run the checks

Start in the repository root with Java 21, Python 3.12 and curl. Acquire the [pinned validator](../../scripts/hl7-validator.lock.json) and [additional packages](../../formats/validation/packages.lock.json) once in a private directory. Skip acquisition if `POC_CACHE` is already prepared.

```sh
set -eu
umask 077
export POC_CACHE="$(mktemp -d)"
python3 -IB formats/validation/validate.py --cache "$POC_CACHE" --fetch-only
```

Run the fixed synthetic suite offline. The script verifies the archives, isolates releases, checks the definitions themselves and compares every diagnostic by file, severity, identifier and path. For profiled notices it also verifies the profile URL and version from the validator’s issue context.

```sh
set -eu
umask 077
proof=$(mktemp -d)
python3 -IB validation/notice/validate.py > "$proof/base.json"
cmp validation/notice/evidence.json "$proof/base.json"
python3 -IB validation/notice/validate_profile.py > "$proof/profile.json"
cmp validation/notice/profile-evidence.json "$proof/profile.json"
python3 -IB validation/notice/test_profile.py -v
```

### Direct R4 example

To run a single example, prepare an isolated validator home with the locked JAR and R4 packages. This step just checks and unpacks the cache. An integrator with the same JAR and `.fhir/packages` layout can point `home` at that private directory instead.

```sh
set -eu
umask 077
home=$(mktemp -d)
python3 -IB - "$home" <<'PY'
import os, runpy, sys
from pathlib import Path
formats = runpy.run_path("formats/validation/validate.py")
formats["prepare"](Path(os.environ["POC_CACHE"]), Path(sys.argv[1]), formats["packages"]("4.0.1"), None)
PY
```

Run the HL7 CLI directly. The example copies the fixed synthetic warning into `notice.json`. Use trusted synthetic input only. Keep all temporary files and validator logs private.

```sh
work=$(mktemp -d)
mkdir "$work/profile"
cp profiles/conversion-warning/r4.json "$work/profile/StructureDefinition-warning.json"
cp contracts/conversion-warning.json "$work/notice.json"
profile='https://github.com/helgaarm/bidirectional-opeEhr-template-fhir-sdc-bridge/StructureDefinition/bridge-conversion-warning-r4'
java -Xmx2g -Duser.home="$home" -Djava.io.tmpdir="$work" \
  -jar "$home/validator_cli.jar" -version 4.0.1 -tx n/a -no-http-access \
  -ig "$work/profile" -profile "$profile" -output "$work/check.json" "$work/notice.json"
```

Inspect `"$work/check.json"`. With validator 7.0.10, the `operationoutcome-issue-context` extension on each finding has `valueString` equal to the selected profile URL followed by `|1.0.0`. The unaltered R4 example has two warnings and zero errors. A changed `details.coding[0].version` of `1.0.1` adds `_DT_Fixed_Wrong` at `OperationOutcome.issue[0].details.coding[0].version`. Repeat with a fresh home, matching version, matching profile file and its own URL for other releases. Dispose of the private working directories after review.

## Results and limits

On 19 December 2026 the pinned HL7 Validator 7.0.10 returned `All OK` for each of the three profile definitions. The [profile evidence](../../validation/notice/profile-evidence.json) records the exact profile and notice digests. The standalone contract passed once per release. Seven additional original notices came from synthetic receipts, including both model directions, strict blocked results, a completed response conversion and the R4B and R5 reverse examples. All ten positive checks had zero errors. The FHIR validator only saw the extracted notices. The test harness separately checked each receipt's status, direction and FHIR release.

| Experiment | Changed local code | Changed coding version |
|---|---|---|
| [Base FHIR](../../validation/notice/evidence.json) | No additional finding | No additional finding |
| Complete local `CodeSystem` at the original URI, no profile | System still unresolved | System still unresolved |
| Private control with a different, fragmentless system and matching dictionary | `Unknown_Code_in_Version` | No additional finding |
| Explicit warning profile, no dictionary | Error at the coding code | Error at the coding version |

Every release rejected all **30** altered notices. Controls include missing values, changed issue type or severity, a different URI fragment, case and invisible character changes, altered review text, duplicated issues or codings, extra fields and primitive metadata. These tests exercise the reported cases. They do not establish equivalence for every parser or malformed serialization. Keep the [host checks](../../examples/notice/) for the enclosing report, input limits and exact comparison.

R4 and R5 still report `dom-6` for no narrative and `UNKNOWN_CODESYSTEM_VERSION_NONE`. R4B additionally reports `Terminology_TX_ValueSet_NotFound` for an unavailable example value set. The separate R5 test dictionary at the original URI also triggers `CodeSystem#cnl-1`. That finding concerns the experimental dictionary. The test dictionaries are temporary, unapproved and never used in the profile run. Never substitute the fragmentless control for a real coding.

A passing check establishes conformity to the chosen notice profile in this validator. It cannot authenticate the sender, prove that the warning accompanied the right conversion, verify clinical equivalence, or declare a device classification. Check status, losses, source and target independently.
