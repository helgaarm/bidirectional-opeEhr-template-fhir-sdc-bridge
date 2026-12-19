# Explore a conversion in the local workbench

Use synthetic models and answers on a trusted workstation. [Build and start the server](../../web/server/README.md), then open the exact loopback address it prints. Begin with the built-in vital signs example. Data stays in this browser session and local workers unless you explicitly save a file. **Download what you want to keep before switching models, converting again or refreshing.** The workbench cannot resume a saved editing session.

![Local workbench with Systolic pressure selected](images/workbench.png)

## Read a mapping

1. In **Mapping**, select **Systolic pressure**. The synthetic WT 2.3 source carries `DV_QUANTITY`, an occurrence of `1..1`, a single unit, an inclusive test range and integer precision. In the R4 Questionnaire, `quantity` is optional. The collapsed Web Template cannot prove value existence. Unit, range and precision are not enforced by this projection. Never treat the example ranges as clinical guidance.
2. Search by caption, RM class, path, node ID or `linkId`. Expand and collapse source branches. **Metadata only** locates Body position. Its coded text cannot be projected under the WT policy. The source remains available. Filtering flattens the list. The original hierarchy returns when you clear filters.
3. The tree follows **source** order. Each row pairs the source with its manifest target. Some native owners and values can share a form item. On reverse conversion the answer badge counts the containing ELEMENT when one exists. The inspector separates that count from value occurrences and existence. The FHIR badge summarizes only `required` and `repeats`. Check the loss report before relying on either badge.
4. Use the pencil beside a selected name to choose an existing target or leave it unassigned. Record a proposed rule or reason, save, revise or remove it. **Proposals** downloads `mapping-proposals.json`. Version 1.0 includes the conversion ID, input identity, target digest, policy, original binding, suggested target path or linkId, rationale and pending status. It cannot be executed or promoted. The original target stays byte-identical.
5. **Report** separates projected elements from semantic assessment, identifies the engine and policy, and lists source or canonical pointers. **Source & target** also shows the manifest, canonical model and reports. Code views can add whitespace. Copy and download actions use the actual worker strings. Keep the complete result and input for replay.

Try **Configure → Strict → Convert**. This model has unresolved constraints, so the engine withholds the Questionnaire. The previous response and target are unavailable. Switch back to extended mode for a review draft. A rejected file or transport error leaves the prior model intact.

## Try the form and a return conversion

Follow [four renderer examples](../mappings/workbench-renderer.md). In **Form preview**, enter synthetic values and save an in-progress QuestionnaireResponse. A missing answer differs from zero or false. Check the [unit and repetition warnings](../clinical/workbench-safety-review.md) before reading the draft. The generated vital signs Questionnaire has no canonical URL. Keep the pair together because a validator cannot check an unlinked response against that form.

**Round trip** runs a second conversion. The demonstration yields 13 aligned model nodes out of 14, one source-only node and 11 additional nodes in the proposed OPT graph. Look for changed `answerOccurrences` on the pressure question. Save differences and both reports. [Read the exact limits](../mappings/workbench-comparison.md) before interpreting any counts.

## Import an independent model

- Choose **Import** and select [medication-intake.json](../../examples/reverse/inputs/medication-intake.json). Confirm R4 4.0.1, use **Check input** to run the local reader, then convert. The input has no release declaration. Its business version is independent. An explicit base Questionnaire profile with a version can preset the release. The reader still checks compatibility.
- The target is a **draft OPT XML v1** for generic answer storage. Review the assumed entry role. In **Export**, save the template, manifest, reports, canonical model or full result. When optional readers are enabled, **Generate candidate archetype** replays an eligible R4 result and checks the ADL 2 EVALUATION with Archie. Download the candidate separately. It covers the entry only. The [draft constraints](../../validation/archetype/README.md) still apply.
- For a returned Questionnaire, enable `--formats` so **Round trip** can read the emitted OPT. In the medicines example six source items align, but group structure and identifiers change.
- The **Model library** is an allowlisted local repository. For **Measurement notes** on FHIR R4 4.0.1, **Export** offers a separate completed example with its own subject, date and answers. Changing the release removes that option. **Packet request** runs a synthetic SDC initialization and recalculation. The source Questionnaire can be previewed even if reverse storage conversion is blocked.

## Choose the right input

| Input | Selection and limits | Output |
|---|---|---|
| Web Template JSON | Supported 2.3 subset up to 256 KiB | Base R4 4.0.1 Questionnaire draft or blocked report |
| Questionnaire JSON | Explicit R4 4.0.1, R4B 4.3.0 or R5 5.0.0 up to 256 KiB | Draft OPT XML v1 or blocked report |
| ADL 1.4, ADL 2, OPT XML v1, OPT 2 text, OET | [Additional offline setup](milestone4-formats.md), `--formats`, 1 MiB per file, one optional ADL 1.4 OET dependency | Supported projection to selected release or report. Some formats are diagnostic only. |
| R4 form, WT files, catalogue and optional R4 ConceptMap | [Semantic review → Custom](../mappings/workbench-review.md) | Candidates, exclusions, decisions and verified review-only references |

Conversion uses the versioned generic policy for that pair. The optional native readers allow a supplied language tag. Try `nb` or `nn` with **Bench check**. A translator is never called. National profiles, arbitrary terminology ingestion, online repositories and live clinical data access are outside this workbench. The renderer does not execute uploaded expressions. Use the [separate CLI](milestone6-sdc.md) for the demonstrated native submission and extraction rules.

## Review a clinical decision

Open **Semantic review**. Compare the two **History** alternatives before trying **Equipment**. Record a human choice alongside evidence, export the decision file, and verify against a separately trusted review digest. The supplied test digest applies only to the fictional fixture. [The review guide](../mappings/workbench-review.md) explains why suggested matches and draft structural edits cannot authorize a clinical mapping.

## Troubleshooting

| Symptom | What to check |
|---|---|
| Initial conversion fails | Rebuild core and web assets, check the locked caches, restart the server and use the printed IPv4 address. |
| Input refused | Check UTF-8, file size, duplicate properties, selected version, dependencies and reader scope. Malformed inputs receive fixed diagnostics without parser text. |
| Disabled native operation | Prepare the optional caches and restart with `--formats`. A blocked first conversion cannot be sent back. |
| No draft response | Resolve marked fields or clear disabled answers. Unsupported rules can prevent export. A draft never asserts completion. |
| Cannot verify a combination | Keep the exact source, templates, map, catalogue, decisions and trusted digest together. Do not hash your own upload to bypass review. |

See [validation results](../research/milestone8-validation.md) and [security guidance](../security/security.md).
