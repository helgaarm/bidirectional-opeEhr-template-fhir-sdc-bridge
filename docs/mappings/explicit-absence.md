# Family history with explicit absence

For complete synthetic records, use the [COMPOSITION procedure](family-composition.md). It requires an additional execution file and a different native data digest. The commands below continue to use an ITEM_TREE fragment.

Use `absence` to review a limited Boolean definition and synthetic sample in both directions. [ClinicalModel 0.3.0](../specifications/clinical-model.md) stays independent of the native artefacts. The [ordinary policy](scoped-review.md) continues to refuse the original family-history structure. This additional policy requires visible technical fields and separate, pinned evidence. **Never use the output for clinical care, automatic capture or a CDR write.**

## Interpret one group at a time

[The sample](../../examples/clinical-samples/family-history.json) contains a patient and two relatives. Both clinical fields say “Prior symptom”. The labels do not determine who the answers describe.

| Clinical occurrence | R4 native item and answer | openEHR ITEM_TREE under the indicated parent | Returned declaration |
|---|---|---|---|
| Patient | `history/personal` is false | `at0002/at0003` contains DV_BOOLEAN false | Explicit false for the patient |
| First relative | First `family` contains only `bridge-reason-1` true | First `at0004` has only `at0007` true | Details present, child occurrence `statement` carries `urn:example:synthetic-absence` version `1` code `withheld` |
| Second relative | Second `family` contains only `bridge-absent` true | Second `at0004` has only `at0006` true | Relative and event retained, `collectionPresent=false`, no child occurrence |
| Another allowed answer | `related` true or false alone | Only `at0005` with DV_BOOLEAN true or false | Details present, typed Boolean for that relative |

These shortened paths are for reading. The [SDC mapping](../../examples/absence-manifests/sdc.json) identifies link IDs. The [OPT mapping](../../examples/absence-manifests/opt.json) uses the full archetype and node path through `/value`. The occurrence chain scopes repeated paths. The bridge reads the actual answer or selected marker from each native occurrence. It never supplies a missing answer, guesses a person's role or interprets a false marker as a negative clinical answer.

Exactly one sibling alternative must be selected in each reviewed group. No answer, two alternatives, repeated answers to one question, an empty group or a marker carrying false all fail. A stated absence reason must match its exact authorized triple in this synthetic definition. There is no inferred `null_flavour`, FHIR absent-reason mapping or terminology approval.

## Contracts

- **Definition.** `absence-review/1.0.0` requires a validated clinical-only 0.3.0 source. Exactly one group may have an optional collection. It has a single Boolean child inheriting the parent scope. Both the collection and field have maximum one when details exist. Other groups require nonempty collections. Remaining fields require a typed Boolean when present and can occur at most once per parent. Group repetition and ancestry remain explicit. The branch can occur anywhere this grammar allows. A separately authored view or rule set is refused. The Questionnaire requires explicit `clinical-order` selection.
- **Structural mapping.** [AbsenceBranch](../../core/src/main/java/org/openehr/bridge/AbsenceBranch.java) preserves the original rules in the [manifest](../../schemas/absence-manifest.schema.json). The expanded group requires exactly one child. The real field and each technical alternative occur zero or one time. They require typed values on the OPT side. R4 permits each individual question to be unanswered. The exact-one and true-only policies require the bridge. The original group, field counts and absence declaration are restored only after re-reading the native structure and comparing a fresh expansion in full.
- **Identity.** The structural model uses `bridge-absence-` plus the first 24 hexadecimal characters of the full source definition digest. This prefix is a naming convention. Full SHA-256 values bind every pair. Technical IDs and the `[Bridge]` label prefix are reserved, including on ordinary scoped imports. The inner `structure` section is insufficient as a standalone manifest. The four source bindings are reported separately from the two technical nodes.
- **Further states.** `bridge-no-child` selects a present collection with no child only when both lower bounds permit zero. `bridge-empty` represents a present explicitly empty field only with `allowEmpty=true`. `bridge-reason-N` selects the Nth declared reason, starting at one. Its manifest `reasonIndex` starts at zero. Versions and systems remain significant even when codes agree. Labels use the language of the definition, with a short code token. The original family-history rules permit neither empty state.
- **Occurrence mapping.** `absence-sample/1.0.0` requires [context rows](../../schemas/absence-context.schema.json) in depth-first clinical occurrence order. Each row holds only the occurrence ID and optional declared context. The native tree determines parentage and selected states. A collection-level marker contributes no child row. A field-level marker contributes one. A pinned full-sample digest protects the binding of rows to their occurrences. Changes to the time, order, role or identity require new evidence.
- **Versions and limits.** FHIR R4 4.0.1 JSON Questionnaire, explicitly checked against the SDC STU4 4.0.0 Questionnaire profile, and a linked in-progress R4 QuestionnaireResponse. openEHR OPT XML v1 with a provisional EVALUATION wrapper and an ITS-XML 1.0.2 ITEM_TREE fragment. No patient reference, composer or commit time is invented. Only generated pairs under this policy can return. Limits include 64 expanded nodes, 16 tree levels, 1,024 native items, 1 MiB per input and 65,536 bytes per XML file. Other limits of the [scoped readers](scoped-review.md) still apply.

## Reproduce the two directions

Run from a [prepared checkout](../tutorials/developer-onboarding.md) using Bash and Java 21. Use `python3 -IB scripts/core.py --fetch build` once if dependencies are missing. Keep the full receipt and both companions. The commands below use only the synthetic repository evidence. Set `day` to the evidence date for deterministic replay.

```bash
set -eu
umask 077
work=$(mktemp -d)
day=2026-12-18
model=examples/clinical-models/family-history.json
sample=examples/clinical-samples/family-history.json
python3 -IB scripts/core.py build
classpath=".cache/core/classes:$(python3 -IB scripts/core.py classpath)"
bridge_absence() { java -Xmx256m -cp "$classpath" org.openehr.bridge.Main absence "$@"; }

for fmt in sdc opt; do
  args=()
  if [ "$fmt" = sdc ]; then args=(clinical-order); fi
  out="$work/$fmt"
  bridge_absence project "$fmt" extended "$day" "$model" "${args[@]}" > "$out.project"
  bridge_absence extract "$model" "$out.project" native > "$out.definition"
  bridge_absence extract "$model" "$out.project" manifest > "$out.manifest"
  cmp "$out.manifest" "examples/absence-manifests/$fmt.json"
  pin=$(sha256sum "examples/absence-manifests/$fmt.json" | cut -d' ' -f1)
  pair=("$out.definition" "$out.manifest" "$pin")
  bridge_absence import "$fmt" extended "$day" "${pair[@]}" > "$out.return-model"
  bridge_absence encode "$fmt" "$day" "${pair[@]}" "$sample" > "$out.encode"
  bridge_absence extract-sample "${pair[@]}" "$sample" "$out.encode" native > "$out.data"
  bridge_absence extract-sample "${pair[@]}" "$sample" "$out.encode" context > "$out.context"
  cmp "$out.context" "examples/absence-contexts/$fmt.json"
  lock=$(sha256sum "examples/absence-contexts/$fmt.json" | cut -d' ' -f1)
  files=("${pair[@]}" "$out.data" "$out.context" "$lock")
  bridge_absence decode "$fmt" "$day" "${files[@]}" > "$out.return-sample"
  args=()
  if [ "$fmt" = opt ]; then args=(clinical-order); fi
  bridge_absence transfer "$fmt" extended "$day" "${files[@]}" "${args[@]}" > "$out.transfer"
  for part in definition manifest data context; do
    bridge_absence extract-transfer "${files[@]}" "$out.transfer" "$part" > "$out.to-other.$part"
  done
done

for part in definition manifest data context; do
  cmp "$work/opt.to-other.$part" "$work/sdc.$part"
  cmp "$work/sdc.to-other.$part" "$work/opt.$part"
done
```

`transfer` takes the source format. It imports the native definition, decodes the sample, projects the opposite definition and encodes its data. Each pair must survive fresh readback. [The library](../../core/src/main/java/org/openehr/bridge/AbsenceTransfer.java) returns the intervening model and sample, both output pairs and the four reports. An extraction replays its receipt. The CLI wrapper `python3 -IB scripts/core.py absence` accepts the same arguments.

Exit 0 means the review or extraction succeeded. Exit 3 returns a blocked report with no artefact. Exit 2 indicates usage, file or replay failure. Delete empty redirected files on failure. `strict` always withholds these outputs because they require extra semantics. Sample commands operate only with the explicit reviewed mapping. Use the trusted example files for the local exercise. In any other setting, obtain approved pin values independently of the supplied files. A checksum cannot authenticate the issuer. Treat contexts, reports and both pairs as sensitive.

See [ADR 0021](../adr/0021-explicit-absence.md) and [independent checks and counterexamples](../research/absence-validation.md).
