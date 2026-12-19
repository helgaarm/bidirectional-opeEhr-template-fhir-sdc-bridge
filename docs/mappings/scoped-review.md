# ClinicalModel 0.3.0 ↔ openEHR OPT and FHIR SDC

**Use this policy for local definition review with synthetic inputs.** A successful transfer produces a draft, a mandatory companion and a report. The draft alone cannot enforce all the [clinical constraints](../specifications/clinical-model.md). Strict mode refuses both directions. The original `author` command still withholds both outputs for 0.3.0.

For the independent activity Questionnaire, [check the two SDC publication declarations](sdc-publication.md) separately. A complete clinical mapping cannot provide a publisher-assigned canonical or version algorithm.

## Try a complete transfer

Run these commands in one Bash shell in a [prepared checkout](../tutorials/developer-onboarding.md) with Java 21. Use `python3 -IB scripts/core.py --fetch build` once if the locked dependencies are missing. Each subsequent command can run offline. Use an empty private directory. Keep exact bytes, including the absence of a final newline in extracted files.

```bash
set -eu
umask 077
work=$(mktemp -d)
bridge_scoped() { python3 -IB scripts/core.py scoped "$@"; }
day=2026-12-18
form=examples/scoped-inputs/independent.json
links=examples/scoped-manifests/independent-sdc.json
pin=8a153610495de0f0532b90c34921807186a44c5319deed177f2e2428b1b40935
bridge_scoped inspect sdc "$day" "$form" > "$work/facts.json"
bridge_scoped transfer sdc extended "$day" "$form" "$links" "$pin" > "$work/to-opt.json"
for part in model native manifest; do
  bridge_scoped extract-transfer "$form" "$links" "$pin" "$work/to-opt.json" "$part" > "$work/opt.$part"
done
python3 -IB scripts/core.py inspect-clinical "$work/opt.model"
```

The [independent R4 questionnaire](../../examples/scoped-inputs/independent.json) has a Boolean controlling a text item. Its [companion](../../examples/scoped-manifests/independent-sdc.json) declares who is being asked about, the reporting day and the collection policy. The OPT keeps typed fields and their hierarchy. Its companion preserves the conditional behaviour. The Boolean is never answered by the bridge.

For the other direction an [independent XML template](../../examples/scoped-inputs/independent.opt) supplies a Boolean at `at0042` and a [mapping](../../examples/scoped-manifests/independent-opt.json) supplies the clinical definition. This definition has no authored form. Request a layout explicitly.

```bash
opt=examples/scoped-inputs/independent.opt
binding=examples/scoped-manifests/independent-opt.json
reviewed=19f265c17a26a8d0e30c7e67c1795a290a6df592b4f08f60873d9bfb48060449
bridge_scoped transfer opt extended "$day" "$opt" "$binding" "$reviewed" clinical-order > "$work/to-sdc.json"
bridge_scoped extract-transfer "$opt" "$binding" "$reviewed" "$work/to-sdc.json" native > "$work/form.json"
bridge_scoped extract-transfer "$opt" "$binding" "$reviewed" "$work/to-sdc.json" manifest > "$work/links.json"
python3 -IB -c 'import json,sys; print(json.load(open(sys.argv[1]))["report"]["markdown"])' "$work/to-sdc.json"
```

The source format comes first. `sdc` selects the R4 JSON subset under review against SDC STU4. `opt` selects the openEHR OPT XML v1 subset. A transfer from either format produces the other format. The result includes `model`, `native`, `manifest` and both legs under `report.incoming` and `report.outgoing`. The outer `manifestSha256` identifies the input mapping. Use `targetManifestSha256` for the target. `extract-transfer` reruns the transfer before releasing a part.

## Start in the middle and return

```bash
model=examples/clinical-models/paired-measurements.json
for fmt in sdc opt; do
  result="$work/$fmt.json"
  bridge_scoped project "$fmt" extended "$day" "$model" > "$result"
  bridge_scoped verify "$model" "$result"
  bridge_scoped extract "$model" "$result" native > "$work/$fmt.draft"
  bridge_scoped extract "$model" "$result" manifest > "$work/$fmt.mapping"
  expected=$(python3 -IB -c 'import json,sys; print(json.load(open(sys.argv[1]))["report"]["manifestSha256"])' "$result")
  bridge_scoped import "$fmt" extended "$day" "$work/$fmt.draft" "$work/$fmt.mapping" "$expected" > "$work/$fmt.return.json"
done
```

In this demonstration the projection is local and trusted. For other inputs obtain the expected lowercase SHA-256 from a separately reviewed record. Computing it from an untrusted companion would defeat the check. A pin proves byte identity only. No signature verification, access control, permission to reuse terms or clinical approval is implied.

`inspect` returns facts, never an inferred model. `import` without a mapping reports `MAPPING_REQUIRED`. Use `clinical-order` after the model path only for an SDC proposal without a view. Omitting it in that case blocks generation. An authored view takes precedence and cannot be replaced. `verify` checks an exact project receipt, including reproducible refusals. Exit 0 means review or successful replay, 3 means a reported refusal and 2 means invalid invocation, I/O or replay failure. Discard redirected files from unsuccessful extracts.

## Bidirectional mapping rules

Policy `scoped-review/1.0.0` uses [ScopedManifest 1.0.0](../../schemas/scoped-manifest.schema.json) with [0.3.0 definitions](../../schemas/clinical-model.schema.json). For each row, the native reader supplies the indicated facts on return. Missing declarations must come from a conforming companion. An unrecognized input construct blocks the whole mapping.

| Declaration | R4 4.0.1 Questionnaire ↔ 0.3.0 | OPT XML v1 ↔ 0.3.0 | Conditions and losses |
|---|---|---|---|
| Identity, status, language, title | Draft with title, language and version. Generated experimental URL and version algorithm | Unmanaged draft, concept and language. Generated template and archetype IDs | Keep clinical ID in both companions and model version in the OPT companion. Draft status and schema are fixed. Retain native IDs and wrapper evidence separately. |
| Clinical ancestry and order | One explicit `linkId` per bound group and field. Child item supplies its parent. | CLUSTER or ELEMENT with dictionary ID. Resolve every full path including the EVALUATION archetype, ITEM_TREE and ancestors. | Link rows follow clinical array order. Parent identity uses both facts and links. A label match has no authority. Missing, duplicated, moved or extra nodes fail rejoin. |
| Presentation | Group, question and display hierarchy, wording and one Boolean equality condition per supported dependent item | No native view. Presentation, bindings and rules stay in the companion. | Preserve authored item, binding and rule order. A proposed clinical-order view uses clinical labels and IDs. Re-import restores an empty authored view. A differing hierarchy that cannot rejoin exactly is refused. |
| Field types | `boolean`, `text`, `integer`, `quantity` | `DV_BOOLEAN`, `DV_TEXT`, `DV_COUNT`, `DV_QUANTITY` under ELEMENT.value | Structural correspondence only. Counts require inclusive integer bounds. Unsupported types and extensions fail. |
| Element or group occurrences | `required`, `repeats` and supported `questionnaire-minOccurs` or `questionnaire-maxOccurs` for required finite repeats | C_OBJECT.occurrences for each child | Answer counts apply to enabled items. The subset refuses an optional repeat with finite maximum above one. A nullable question has a zero minimum for answers and retains the field minimum in `presentMin`. |
| Collection existence and total | Companion holds both. A required group needs a child. | CLUSTER.items existence and ordered, non-unique cardinality independent of child occurrences | Refuse optional or potentially empty CLUSTER collections. Refuse required R4 groups allowing an absent or empty collection and required children forcing optional collections. No strengthening. |
| Value existence and absence | No inference from a skipped answer | ELEMENT.value existence is separate from ELEMENT.occurrences | Preserve empty permission and exact allowed reasons externally. Optional value existence supplies no null flavour. A missing occurrence, explicit empty, coded absence, zero and false are distinct. |
| Point, interval, boundaries, recording time, identity, subject, respondent, participation, encounter, protocol, state and provenance | Companion only | Companion only | Keep context inventory, owner, role, timing, precision, offset policy and parent containment. No substitution of form completion time, audit time or EVALUATION for event semantics. |
| Count domain | `minValue` and `maxValue` as integers | Companion only | Reject absent or contradictory R4 ranges. No default or rounding. |
| Measurement | `questionnaire-unitOption` carries system, version, code and symbol | Companion holds units and limits | R4 requires unambiguous UCUM codes. Match limits by code and order. Preserve decimal strings, endpoint inclusions and exact or maximum precision in the companion. Quantity answers lack a unit version. No conversion or inferred range. |
| Unit display | For this subset the UCUM code and display must be identical, including case | Preserve the authored symbol separately | `FHIR_UNIT` blocks projection and native read when they differ. This local policy withholds legitimate aliases too. The neutral model permits shared symbols. A display match alone proves neither UCUM validity nor dimension. |
| Clinical definition and terms | Companion holds definition, clinical label for authored views and proposed or unresolved terms | Native node label. Definition and terms stay external. | No generated clinical coding or approved terminology binding. No lookup or external execution. |

## What makes a pair reviewable

[ScopedMappings](../../core/src/main/java/org/openehr/bridge/ScopedMappings.java) validates the definition and both trees. [ScopedManifest](../../core/src/main/java/org/openehr/bridge/ScopedManifest.java) splits only the declarations needed by that format. The mapping cannot carry a source blob, arbitrary JSON, an alternative native hierarchy or field types. Inspection consumes native data before any join. A projection must rejoin to the same complete JSON tree. All accepted keys, order arrays, paths, native facts and supplemental declarations must agree when split again.

- `clinicalSha256` identifies the clinical part in clinical tree order. `definitionSha256` includes the view and every array order. These use UTF-8 compact JSON with sorted object keys. Byte hashes for source, artifact and companion are separate.
- `origin=projection` requires both definition digests and exact native regeneration. `origin=independent` requires supplied clinical decisions. It makes no claim to an earlier model hash. The generated example URL prefix and the bridge OPT naming and digest convention are reserved provenance markers. They cannot authenticate an author.
- `report.properties` lists every root property outside the clinical array and every populated property of each clinical node. Nested values are compared in full. `native` is read directly, `combined` needs native and mapping information, `companion` travels externally and `contract` follows from the constrained format. `report.nativeBindings` traces keys and `report.nativeMetadata` identifies the native document. Structural coverage and verified clinical bindings are separate.
- Keep the source, both reports and both pairs. New identifiers, the fixed OPT wrapper, dictionary and form narrative are review artefacts. Original wrappers and conventions cannot be recovered solely from a transferred definition. There is no guarantee of byte reconstruction, semantic equivalence or runtime behaviour.

The [FHIR reader](../../core/src/main/java/org/openehr/bridge/ScopedFhir.java) accepts a closed draft subset with English, Bokmål or Nynorsk and a three-part version for projection. Display-only items cannot supply clinical fields. Conditions use an earlier mandatory single Boolean sibling. No arbitrary narrative, modifier extensions, profile assertions, expressions or launch queries are executed. The [XML reader](../../core/src/main/java/org/openehr/bridge/ScopedOpt.java) requires a specific unmanaged draft skeleton with one COMPOSITION, EVALUATION and ITEM_TREE, checked metadata and local dictionary. It excludes general OPTs, slots, arbitrary entry classification and unconstrained XML. Local regular files are limited to 1 MiB each. The OPT reader has a stricter 65,536-byte ceiling. Both readers bound nesting and the JSON reader limits individual strings. No more than 64 clinical nodes are accepted. Retain reports privately. No clinical instances are emitted.

## A deliberate refusal

A [separate explicit absence policy](explicit-absence.md) now covers this example with additional technical fields and occurrence context. The ordinary policy refuses the reserved technical IDs and labels to prevent a marker being reclassified as a clinical question.

[Family history](../../examples/clinical-models/family-history.json) permits a relative with no details collection. The [sample](../../examples/clinical-samples/family-history.json) exercises that case. The required R4 group and the OPT CLUSTER would each demand a child. With `clinical-order` selected for SDC, the two paths report `FHIR_EMPTY_GROUP` and `OPT_COLLECTION` at `/clinical/2/collection`. Neither returns a draft or companion. [Activity window](../../examples/clinical-models/activity-window.json) is a separate positive control with mandatory nested collections and a leap day inside a half-open interval.

See [ADR 0020](../adr/0020-scoped-mappings.md), [replay and independent validation](../research/scoped-validation.md) and the [adversarial tests](../../core/src/test/java/org/openehr/bridge/ScopedMappingTests.java).
