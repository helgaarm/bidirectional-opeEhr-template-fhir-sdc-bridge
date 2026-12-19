# Check the warning and prepare a readable copy

Use this optional check when a host needs to verify the [bridge warning](../../contracts/conversion-warning.json) and show its meaning. Keep the complete conversion receipt unchanged for audit and replay. The extra files are draft validation artifacts. The bridge emits the same notice as before.

## Choose what to verify

| Input to the HL7 FHIR Validator | R4 | R4B | R5 | What the result means |
|---|---|---|---|---|
| Original notice, [base FHIR](../../validation/notice/evidence.json) | 2 warnings | 3 warnings | 2 warnings | Shape check. The project code and version can change without a new error. |
| Original notice, [original bridge profile](README.md) | 2 warnings | 3 warnings | 2 warnings | The issue, fields, wording and version are constrained. |
| Original notice, **bound profile** | 1 warning | 1 warning | 1 warning | The complete coding is checked. The input has no narrative, so `dom-6` remains. |
| [Separate narrative copy](../../examples/notice/narrative.json), **view profile** | 0 warnings | 0 warnings | 0 warnings | The same issue and the generated XHTML are checked together. |

There were zero errors on the positive cases in all four rows with HL7 Validator 7.0.10. The count is for the **validator's findings**. The bridge's own `issue.severity` stays `warning`, including in the last row.

## Integrate safely

1. Extract the standalone `OperationOutcome` from the [report location](../../docs/specifications/conversion-warning.md#read-the-result). Verify the complete original with a [host helper](../../examples/notice/README.md). Use the release from trusted configuration.
2. Load the [one-code ValueSet](ValueSet-bridge-conversion-notices.json), the original profile and the bound profile for that release. Select the bound profile explicitly. As a result of the required binding, the validator can check membership without asking a terminology server. The profile separately requires coding version `1.0.0`.
3. If a human-readable FHIR resource is useful, copy only the approved `text` element from the trusted [narrative example](../../examples/notice/narrative.json) onto a **separate copy** of the verified original. Keep the entire issue unchanged. Never accept arbitrary XHTML, insert returned markup into a web page or translate the machine-readable notice. For a translated display use the [host catalogue](../../contracts/conversion-warning-display.json).
4. Select the view profile for that separate copy. Check the exact narrative, compare its issue with the original and retain both validation results. A view submitted in place of a receipt fails. The receipt is also invalid as a view because it has no narrative.

| Release | Original parent | Bound receipt | Narrative view |
|---|---|---|---|
| R4 4.0.1 | [r4.json](r4.json) | [bound/r4.json](bound/r4.json) | [view/r4.json](view/r4.json) |
| R4B 4.3.0 | [r4b.json](r4b.json) | [bound/r4b.json](bound/r4b.json) | [view/r4b.json](view/r4b.json) |
| R5 5.0.0 | [r5.json](r5.json) | [bound/r5.json](bound/r5.json) | [view/r5.json](view/r5.json) |

The view derives from base `OperationOutcome` and repeats the original issue rules. The original profile intentionally forbids root narrative. Its child can strengthen the binding but cannot relax that restriction. Keep the profile files, ValueSet and checks from the same trusted revision. The logical URLs identify local artifacts. Do not resolve incoming canonicals over the network.

## Run the two checks directly

From the repository root, prepare `POC_CACHE` and the isolated R4 `home` following the [cache instructions](README.md#run-the-checks) and [direct R4 example](README.md#direct-r4-example). Use a private directory with synthetic inputs. These shell commands run the stock validator. The small Python command reads the chosen profile's URL from its local file.

```sh
set -eu
umask 077
work=$(mktemp -d)
defs="$work/definitions"
mkdir "$defs"
src=profiles/conversion-warning
cp "$src/r4.json" "$defs/StructureDefinition-source.json"
cp "$src/bound/r4.json" "$defs/StructureDefinition-bound.json"
cp "$src/view/r4.json" "$defs/StructureDefinition-view.json"
cp "$src/ValueSet-bridge-conversion-notices.json" "$defs/"

validate_synthetic_warning() {
  profile=$(python3 -IB -c 'import json,sys; print(json.load(open(sys.argv[1]))["url"])' \
      "$defs/StructureDefinition-$1.json")
  java -Xmx2g -Duser.home="$home" -Djava.io.tmpdir="$work" \
    -jar "$home/validator_cli.jar" -version 4.0.1 -tx n/a -no-http-access \
    -ig "$defs" -profile "$profile" -output "$work/$1-result.json" "$2"
}
validate_synthetic_warning bound contracts/conversion-warning.json
validate_synthetic_warning view examples/notice/narrative.json
```

Inspect `"$work/bound-result.json"` and `"$work/view-result.json"`. The bound result should contain only `DomainResource#dom-6` with the selected profile context. The view should return the informational `All OK` result. The CLI can return success even on validation errors. The clean result carries no profile context. Run the matching negative controls below to demonstrate the selected constraints actually ran. Loading `-ig` alone cannot establish this.

## Reproduce the evidence

For a separate test of dictionary resolution on R4 and R5, see the [local terminology server run](terminology.md). It also covers inline vocabularies and the limits of public services. The offline steps below remain independent of any server.

After cache preparation, run the [baseline checks](README.md#run-the-checks) first, then the following from the repository root.

```sh
set -eu
umask 077
proof=$(mktemp -d)
python3 -IB validation/notice/validate_review.py > "$proof/review.json"
cmp validation/notice/review-evidence.json "$proof/review.json"
python3 -IB validation/notice/test_review.py -v
```

The [evidence](../../validation/notice/review-evidence.json) records ten checks of the original notice across the three releases. These include the contract once per release and seven synthetic receipt examples covering both directions, blocked results and a data conversion. The test checks each derived copy, the standalone example and the exact original `issue` bytes. Each release rejects 32 receipt controls and 37 view controls. They cover altered or stripped fragments, incorrect versions and codes, unexpected fields, swapped representations and changed narrative content. The test fails on an expression evaluation exception even if the validator emits the expected invariant ID.

The separate binding-only experiment proves a limit of this validator. A changed system fragment or code fails ValueSet membership. A changed version alone passes membership. Keep the exact version rule and host checks. A stored expansion gives local membership evidence. It does not resolve a complete CodeSystem, authenticate the sender or validate a converted clinical model. See [ADR 0031](../../docs/adr/0031-warning-membership.md) for the R4B investigation and portability limits.
