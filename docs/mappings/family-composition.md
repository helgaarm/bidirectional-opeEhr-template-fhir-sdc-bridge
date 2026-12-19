# Transfer a family history through a full openEHR COMPOSITION

**Synthetic review only.** The opt-in `absence-record/1.0.0` policy pairs a generated OPT XML v1 with a complete RM 1.1.0 canonical JSON COMPOSITION. The other side is a generated R4 Questionnaire checked against SDC 4.0.0 and a linked **in-progress** R4 QuestionnaireResponse. The bridge transfers both ways through [ClinicalModel and ClinicalSample 0.3.0](../specifications/clinical-model.md). The existing [fragment policy](explicit-absence.md) is separate.

The [independent review](../research/independent-family-review.md#review-the-family-history) demonstrates why the verified identity context is essential even when all native checks pass. The patient answers every question, including those about relatives.

The full record requires the respondent key on the patient and every relative's context to match the execution file's index patient. `RECORD_RESPONDENT` stops a proxy or mixed-reporter interview even if a new digest matches the altered sample. Keep the original, identify the actual reporter and use a separately reviewed agreement for proxy histories. Never relabel the reporter to pass this check. The general fragment and the neutral model can still describe other reporters.

## Inspect the original history

All three states occur in the [original interview](../../examples/clinical-samples/family-history.json). Names and dates below are synthetic. The two fields share the wording “Prior symptom”. The parent and occurrence identify whose history the answer describes.

| Scope | R4 answer | COMPOSITION under `content[0].data.items[0]` | Meaning on return |
|---|---|---|---|
| Patient `index` | `personal` false | `at0003` DV_BOOLEAN false | A recorded negative answer |
| Relative A on 2024-05-01 | First `family` has `bridge-reason-1` true | First `at0004` contains `at0007` true | Details present. A field occurrence carries `urn:example:synthetic-absence` version `1`, code `withheld`. |
| Relative B on 2023-06-01 | Second `family` has `bridge-absent` true | Second `at0004` contains `at0006` true | Details collection absent. The relative and event remain, without a field occurrence. |
| Optional third relative in [boundary tests](../../validation/authoring/family-repeats.json) | Third `family` has `related` false or true | Third `at0004` contains `at0005` with the same Boolean | Actual clinical answer for that relative. Neither marker consumes this answer. |

Exactly one alternative must occur in each relative group. A true marker selects a state. A false marker, a missing alternative or two choices stop conversion. Keep the original code triple. This policy defines no mapping to a standard FHIR data-absent reason or openEHR null flavour.

## Keep the evidence together

| Evidence | What it establishes | What to retain |
|---|---|---|
| Definition | Template, archetype, element IDs and paths, clinical scopes, optionality and reason table | Exact definition plus [SDC manifest](../../examples/absence-manifests/sdc.json) or [OPT manifest](../../examples/absence-manifests/opt.json) |
| Instance | Ordered occurrences, subject, event identity, effective dates, respondent and provenance | Exact data plus [response context](../../examples/absence-contexts/sdc.json) or [full-record context](../../examples/absence-contexts/composition.json). The fragment has a different native hash. |
| Execution | Which patient owns the evaluation, who composed it, event start, territory, language, category, setting, encoding and RM version | Same [synthetic execution file](../../examples/absence-execution/family-history.json) in both directions. Its [schema](../../schemas/absence-execution.schema.json) requires every field. |
| Verification | File identities, intermediate declarations, review findings and independent outcomes | Transfer receipts and the [separate validation record](../research/composition-validation.md) for the exact bytes |

The execution file binds the whole neutral definition and ordered sample by canonical digest. Its `indexSubjectId` must match the single historical patient root. The record is a provisional EVALUATION of that patient's history, with `PARTY_SELF` as its subject. The relatives retain their own scopes. The event start with an offset does not stand in for a historical date, an authored time in FHIR or the commit time in a repository. The English language, territory NO, category 433 and setting 238 are explicit inputs to this synthetic profile. No national or Helsenorge requirement follows.

The response cannot supply or retain the full header on its own. Preserve the execution file and check `executionSha256` in the receipt. Replacing it with newly trusted values would create a different review. A digest from the same untrusted upload cannot establish who authorized the data. The commands below derive example pins only from the trusted repository fixtures.

## Reproduce both transfers

Use Bash, JDK 21, the [prepared core](../tutorials/developer-onboarding.md) and the [offline validator caches](../research/absence-validation.md#standards-and-reproducibility). The first two checks stage and validate the earlier four files. The next check adds the fifth, `composition.json`, to this exact directory. Run in a new directory each time. No records leave the machine.

```bash
set -eu
umask 077
work=$(mktemp -d)
day=2026-12-18
drafts="$work/drafts"
python3 -IB scripts/core.py build
python3 -IB validation/authoring/verify_absence.py --stage "$drafts"
python3 -IB validation/authoring/validate_absence.py --check "$drafts"
python3 -IB validation/authoring/verify_composition.py --stage "$drafts"
python3 -IB validation/authoring/validate_composition.py --check "$drafts"
python3 -IB validation/authoring/validate_family_repeats.py --check "$drafts"

cp_bridge=".cache/core/classes:$(python3 -IB scripts/core.py classpath)"
bridge_absence() { java -Xmx256m -cp "$cp_bridge" org.openehr.bridge.Main absence "$@"; }
fixture_pin() { sha256sum "$1" | cut -d' ' -f1; }

execution=examples/absence-execution/family-history.json
header=("$execution" "$(fixture_pin "$execution")")
opt_manifest=examples/absence-manifests/opt.json
sdc_manifest=examples/absence-manifests/sdc.json
opt_context=examples/absence-contexts/composition.json
sdc_context=examples/absence-contexts/sdc.json
opt=("$drafts/family-history.opt" "$opt_manifest" "$(fixture_pin "$opt_manifest")")
sdc=("$drafts/family-history.json" "$sdc_manifest" "$(fixture_pin "$sdc_manifest")")
record=("${opt[@]}" "$drafts/composition.json" "$opt_context" "$(fixture_pin "$opt_context")")
response=("${sdc[@]}" "$drafts/response.json" "$sdc_context" "$(fixture_pin "$sdc_context")")

bridge_absence record-transfer sdc extended "$day" "${response[@]}" "${header[@]}" > "$work/to-opt.json"
bridge_absence record-transfer opt extended "$day" "${record[@]}" "${header[@]}" clinical-order > "$work/to-sdc.json"
for part in definition manifest data context; do
  bridge_absence extract-record-transfer "${response[@]}" "${header[@]}" "$work/to-opt.json" "$part" > "$work/opt.$part"
  bridge_absence extract-record-transfer "${record[@]}" "${header[@]}" "$work/to-sdc.json" "$part" > "$work/sdc.$part"
done
cmp "$work/opt.definition" "$drafts/family-history.opt"
cmp "$work/opt.manifest" "$opt_manifest"
cmp "$work/opt.data" "$drafts/composition.json"
cmp "$work/opt.context" "$opt_context"
cmp "$work/sdc.definition" "$drafts/family-history.json"
cmp "$work/sdc.manifest" "$sdc_manifest"
cmp "$work/sdc.data" "$drafts/response.json"
cmp "$work/sdc.context" "$sdc_context"
```

The first argument after `record-transfer` identifies the source. Choose `clinical-order` explicitly for the proposed target form. The model has no authored layout. The eight byte comparisons cover both definitions, both instances and their corresponding manifests and occurrence contexts. The receipts also expose the intervening model and sample, four operation reports and a Markdown summary. Extraction reruns the whole transfer before emitting one part.

## Start from the intermediate model

The sample can be encoded and decoded against the checked OPT without running an SDC transfer. Continue in the same shell.

```bash
sample=examples/clinical-samples/family-history.json
encode=("${opt[@]}" "$sample" "${header[@]}")
bridge_absence record-encode "$day" "${encode[@]}" > "$work/encoded.json"
bridge_absence extract-record "${encode[@]}" "$work/encoded.json" native > "$work/direct.json"
bridge_absence extract-record "${encode[@]}" "$work/encoded.json" context > "$work/direct-context.json"
cmp "$work/direct.json" "$drafts/composition.json"
cmp "$work/direct-context.json" "$opt_context"
bridge_absence record-decode "$day" "${record[@]}" "${header[@]}" > "$work/decoded.json"
python3 -IB - "$sample" "$work/decoded.json" <<'PY'
import json, sys
from pathlib import Path
original, result = [json.loads(Path(p).read_bytes()) for p in sys.argv[1:]]
assert json.dumps(original, sort_keys=True) == json.dumps(result["sample"], sort_keys=True)
PY
```

The embedded API offers [encodeRecord, decodeRecord and extractRecord](../../core/src/main/java/org/openehr/bridge/AbsenceSamples.java) and [transferRecord and extractRecord](../../core/src/main/java/org/openehr/bridge/AbsenceTransfer.java). The Python launcher `python3 -IB scripts/core.py absence` exposes the same operations as the Java CLI. Java, TypeScript with Node.js and .NET have generated execution and occurrence types. Cross-language checks cover contract transport. The conversion engine is Java.

## Check a narrated response

Continue in the same shell with the five unmodified staged files. The [diagnostic study](../research/validation-diagnostics.md) distinguishes the incomplete SDK verdict from a returned violation. The second command checks all six transfers and four HL7 runs, then writes only verified synthetic pairs and receipts to a new private directory. Use `--check` instead of `--stage "$work/narrated"` for evidence comparison without writing examples.

```bash
python3 -IB validation/authoring/validate_dv_text.py --check "$drafts"
python3 -IB validation/authoring/validate_narrative.py --stage "$work/narrated" "$drafts"
case_dir="$work/narrated/original"
bridge_absence narrative-transfer opt extended "$day" "${record[@]}" "${header[@]}" clinical-order > "$work/with-text.json"
bridge_absence extract-narrative-transfer "${record[@]}" "${header[@]}" "$work/with-text.json" data > "$work/qr.json"
cmp "$work/qr.json" "$case_dir/response.json"
cmp "$work/with-text.json" "$case_dir/to-sdc.json"
narrated_context="$case_dir/sdc-context.json"
with_text=("${sdc[@]}" "$work/qr.json" "$narrated_context" "$(fixture_pin "$narrated_context")")
bridge_absence narrative-transfer sdc extended "$day" "${with_text[@]}" "${header[@]}" > "$work/returned.json"
bridge_absence extract-narrative-transfer "${with_text[@]}" "${header[@]}" "$work/returned.json" data > "$work/returned-record.json"
cmp "$work/returned-record.json" "$drafts/composition.json"
cmp "$work/returned.json" "$case_dir/to-opt.json"
```

The embedded methods are `AbsenceTransfer.transferNarrative` and `extractNarrative`. The policy `absence-narrative/1.0.0` requires the exact English family-history model and checked patient interview. It labels relative entries in occurrence order, including their historical dates. Repeated entries need not be distinct people. The FHIR narrative says “No” for a false answer, “Answer withheld” for the exact reason and “Details absent” for an absent collection. The status is `additional` because the prose also uses the pinned context. It exposes dates and answers. Treat it like the structured data.

The response context binds the entire new resource. The plain response still requires `record-transfer`. The narrated route requires `text`, regenerates it from the checked sample, rejects changes even with updated pins, then checks the complete native bytes. It never parses incoming XHTML for clinical values. See [ADR 0023](../adr/0023-family-validation-diagnostics.md) for refusal boundaries and the scope of the offline English fragment.

## Safety and refusal

- Exit 0 returns a review or a verified part. Exit 3 withholds conversion and returns a report. Invalid CLI arguments, unreadable files and changed extraction receipts fail without a usable part. Strict mode refuses external dependencies.
- The JSON grammar accepts only the generated records with exact bytes, one EVALUATION, a nonempty ITEM_TREE, Boolean answers and the reviewed historical scope pattern. The context checks bind all people and times. No standalone arbitrary-record import, full XML input/output service, clinical storage, completion or independent clinical equivalence is implied.
- Limits include 4 KiB of execution input, 64 KiB of canonical record JSON, 64 expanded definition nodes, 16 levels of items, 1,024 items and 1 MiB per CLI input. No extra RM fields are discarded. Keep generated clinical material private.
- `recordValidation=independent-check-required` on the receipt means that the deterministic core has checked the policy. Independent validation is a separate operation. The supplied harness accepts only the pinned synthetic examples and documented controls. Read [ADR 0022](../adr/0022-family-history-composition.md) before widening the scope.
