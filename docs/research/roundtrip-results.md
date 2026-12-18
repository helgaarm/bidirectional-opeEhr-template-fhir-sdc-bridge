# What survived the model round trips

On 2026-12-18 we ran three synthetic definition round trips with the [Java bridge](../../core/), [external OPT checks](../../validation/reverse/) and EHRbase SDK 2.37.0. **Every trip changed constraints.** None reproduced the input bytes. Semantic equivalence is unproven and behavioural equivalence was not tested. These experiments concern models only.

| Source | Route | Source nodes aligned | Dropped | Added | Review finding |
|---|---|---:|---:|---:|---|
| [Medicines you take](../../examples/reverse/inputs/medication-intake.json) | R4 → OPT → WT → R4 | 6/6 | 0 | 2 | The code on current use disappeared. Two required answers became optional. The medicine name changed from string to text. |
| [Medicines taken in the past week](../../examples/reverse/inputs/intake-constraints.json) | R4 → OPT → WT → R4 | 4/12 | 8 | 2 | Five items reached the OPT. The forward guard excluded the unconstrained quantity. Two required items, conditional behaviour and both expressions were already absent from the OPT. |
| [Equipment inspection](../../examples/poc/template.json) | WT → R4 → OPT → WT | 4/4 | 0 | 12 | The original COMPOSITION and EVALUATION groups came back as CLUSTERs under a new COMPOSITION and EVALUATION. The SDK added ten technical nodes. A mandatory value became optional. |

WT denotes Web Template 2.3. Counts include groups. [The detailed record](evidence/model-roundtrips.json) contains document digests, node locations and field-level differences. The two added groups in each returned form represent storage wrappers. The return path generated new link IDs and changed resource identity and version information. Identity changes may be appropriate for a new draft if the mapping manifest stays with it. They prevent treating a returned form as the original version or automatically attaching previous responses.

## How we checked

```mermaid
sequenceDiagram
  participant S as Independent R4 form
  participant B as Bridge
  participant V as XSD and XMLBeans
  participant E as EHRbase SDK
  participant D as Difference checker
  S->>B: R4 4.0.1 JSON
  B->>V: Draft OPT XML v1
  V->>E: Checked template
  E->>B: Web Template 2.3 from XML
  B->>D: Newly projected R4 form
  S->>D: Original form
  B->>D: Identity pairs from both manifests
  D->>D: Compare actual fields and missing nodes
```

The [runner](../../scripts/roundtrip.py) invokes the same two adapters in opposite order for the WT-first case. Only the generated Questionnaire is passed to the reverse operation. Only the OPT supplies the SDK's projected tree. The harness separately checks the synthetic graph against expected constraints. No preserved source fields are read to populate returned documents.

To align nodes, join the forward manifest's WT JSON Pointer and generated `linkId` with the reverse manifest's `linkId` and OPT path. Resolve WT pointers against the actual WT. Reject ambiguous identities and many-to-one matches. Never pair nodes by label. Compare parents through the same alignment, sibling positions and each remaining JSON field. Missing and extra nodes are differences. Only a present R4 item receives the comparison defaults for absent `required`, `repeats` and `readOnly`. Expressions and extensions are compared as fields, without execution. Differences in arrays such as `inputs` are reported as one changed field, without attempting unit conversion or semantic normalization. The record intentionally omits free-text before/after values.

The [adversarial check](../../scripts/check-reverse.py) replaces one of two identically worded medicine-name questions' codes with the other code and changes a calculation. All twelve identities still align. The checker detects a terminology change and a behaviour change. A second check refuses an ambiguous join.

## Validation and interpretation

[HL7 CLI 7.0.10](reverse-fhir-validation.md) found zero errors on the four input forms. On the [two returned forms](evidence/returned-fhir-validation.json) it found zero errors and four warnings in total, one missing narrative and one offline language terminology warning per form. Duplicate IDs and empty groups failed the intended controls. The [three OPTs](../../validation/reverse/evidence.json) passed the ITS-XML 1.0.2 schema, XMLBeans and SDK projection. The [two ADL2 entries](../../validation/archetype/) were checked separately and play no role in reconstructing the forms.

A reviewer can expect new document IDs, order changes caused by wrappers and additional technical fields. They must still check referential integrity and rendering. Missing required questions, changed applicability, lost codes, unconstrained quantities and changed entry roles rule out relying on these drafts as clinical equivalents. For example, a present as-needed group effectively requires its surviving count in the OPT. The forward representation can lose that collection constraint again. Comparing only the starting and ending form can miss an intermediate change. Always inspect the [individual loss report](../../examples/reverse/review.md) as well.

## Reproduce

Follow the [OPT setup](../../validation/reverse/README.md) and [HL7 acquisition](reverse-fhir-validation.md) once. From the repository root, with the same cache variables, run the following offline.

```sh
set -eu
work=$(mktemp -d)
python3 scripts/roundtrip.py --returned "$work/returned"
python3 scripts/validate-questionnaires.py \
  "$work/returned/returned-intake.json" "$work/returned/returned-complex.json" > "$work/check.json"
cmp "$work/check.json" docs/research/evidence/returned-fhir-validation.json
python3 scripts/check-reverse.py -v
```

The default run compares against the tracked difference record. Use `--write` only after inspecting and explaining changes to the returned definitions and validation evidence. The comparator is a synthetic regression test limited to these three model fixtures.
