# Convert a completed synthetic form

Use this guide to move a completed FHIR R4 QuestionnaireResponse into an openEHR Composition and back. Two test cases have explicit item-to-path mappings. Use synthetic values only. Keep the original context with both records. A Composition alone cannot supply the patient reference and authored time needed for the return trip.

## Prepare the local tools

Start in the repository root on Linux x86-64 with JDK 21, Python 3.12 including venv, and curl. These commands acquire pinned dependencies. The private directories must be outside the checkout. Keep the shell open for subsequent steps.

```sh
set -eu
umask 077
tools=$(mktemp -d)
python3 -m venv "$tools/venv"
. "$tools/venv/bin/activate"
python3 -m pip --isolated --disable-pip-version-check install --only-binary=:all: \
  --require-hashes -r scripts/schema-requirements.txt
export BRIDGE_M2="$tools/m2"
export COMPARISON_CACHE="$tools/sdk"
export POC_CACHE="$tools/hl7"
python3 scripts/core.py --fetch classpath > /dev/null
```

For FLAT, openEHR XML and independent checks, also acquire the locked SDK, published schemas and HL7 packages.

```sh
python3 validation/instances/openehr/validate.py --fetch-only
python3 validation/instances/rmxml/check.py --fetch-only
python3 scripts/validate-questionnaires.py --cache "$POC_CACHE" --fetch-only
```

## Inspect a round trip

The first reading has a height of `171.20` cm, a zero count and two notes. The second reading omits the count. The [execution context](../../examples/data/measurements/context.json) puts the start of the event at 10:00 and the last answer change at 10:30. The date argument records the conversion run. It cannot supply either clinical time.

```sh
set -eu
umask 077
work=$(mktemp -d)
folder=examples/data/measurements
forward_data() {
  action=$1
  shift
  python3 scripts/data.py "$action" --case measurements --from response --to composition \
    --context "$folder/context.json" --date 2026-12-18 "$@" "$folder/response.json"
}
forward_data convert > "$work/result.json"
forward_data verify --result "$work/result.json"
forward_data explain --result "$work/result.json" > "$work/review.md"
forward_data export --result "$work/result.json" > "$work/composition.json"
cmp "$work/review.md" "$folder/review.md"

python3 scripts/data.py convert --case measurements --from composition --to response-xml \
  --context "$folder/context.json" --date 2026-12-18 \
  "$work/composition.json" > "$work/back.json"
python3 scripts/data.py export --case measurements --from composition --to response-xml \
  --context "$folder/context.json" --date 2026-12-18 --result "$work/back.json" \
  "$work/composition.json" > "$work/back.xml"
cmp "$work/back.xml" "$folder/response.xml"
```

Verification prints `{"replayVerified":true,"clinicalEquivalence":"not-assessed"}`. Both `cmp` commands should exit silently. Inspect the [human review](../../examples/data/measurements/review.md) alongside the [mapping](../../examples/data/measurements/mapping.json). The two `remark` rows in the first group point to different ELEMENT values. The first magnitude retains its two decimal places. Keep JSON numbers intact when passing bytes between clients.

## Choose another route

Use `--case medicines` with [the medicines files](../../examples/data/medicines/) or `--case measurements` with [the measurements files](../../examples/data/measurements/). The CLI selects the exact Questionnaire and model locally. Choose one format on each side in either direction.

| Side | Arguments and fixture file |
|---|---|
| FHIR R4 4.0.1 | `response` for `response.json` or `response-xml` for `response.xml` |
| openEHR RM 1.1.0 | `composition` for `composition.json`, `composition-xml` for `composition.xml` or `flat` for `flat.json` |

```sh
python3 scripts/data.py convert --case medicines --from flat --to response \
  --context examples/data/medicines/context.json --date 2026-12-18 \
  examples/data/medicines/flat.json > "$work/medicines.json"
```

`convert` returns one JSON envelope with a report, trace, transport digests and resource. XML is a string in that envelope. `verify`, `explain` and `export` repeat the request with the original input and the exact saved `--result`. They refuse a changed result, including reformatting. Only `export` emits the resource alone. Use a private location for all outputs and check exit status before consuming them.

## Try a refusal

Change the units in both readings from `cm` to `kg`. The example below edits a private copy while preserving numeric tokens.

```sh
sed 's/"cm"/"kg"/g' "$folder/response.json" > "$work/wrong-unit.json"
if python3 scripts/data.py convert --case measurements --from response --to composition \
  --context "$folder/context.json" --date 2026-12-18 "$work/wrong-unit.json"
then
  exit 1
else
  test "$?" = 3
fi
```

The bridge returns a short `blocked` JSON diagnostic and no partial record. The [independent HL7 run](../research/instance-fhir-validation.md) accepted the changed unit in a separate probe. The versioned agreement enforces centimetres. Neither a label nor a Quantity type establishes that rule.

See [Java, Node.js and .NET examples](../../examples/data-clients/), [mapping and losses](../mappings/clinical-data.md), [reproducible validation](../research/milestone5-validation.md) and [local security](../security/security.md). The CLI performs local conversion. It provides no patient matching, CDR write, general SDC extraction or clinical authorization.
