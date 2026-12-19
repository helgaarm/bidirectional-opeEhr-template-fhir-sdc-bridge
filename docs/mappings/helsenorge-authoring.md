# Reviewing a Structor export for Helsenorge

Keep the exact definition sent to the editor and the exact file it returned. Even an export with no manual edits can lose a language, change a default or introduce access metadata. The [offline mapper observations](../research/helsenorge-structor.md) document the tested Structor revision and its limitations.

## Compare two files

Build the Java core as described in the [Helsenorge tutorial](../tutorials/milestone9-helsenorge.md). From the repository root, compare the [synthetic originals and exports](../../examples/helsenorge/authoring/).

```bash
forms=examples/helsenorge/authoring
python3 scripts/helsenorge.py authoring "$forms/short-input.json" \
  --re-export "$forms/short-output.json" --release 4.0.1 --mode extended --date 2026-12-18
```

Expect **blocked** and exit code 2. The source has three forms. The export has one. `AUTHORING_VARIANT_MISSING` points to the Nynorsk and English languages in the source. The surviving Bokmål form lost `experimental` and gained `meta.security`. The service-area coding also triggers `ACCESS_POLICY_UNRESOLVED`. Keep the entire report. Use `--verify` with the saved JSON file to check exact replay, or `--output markdown` to read the findings. For a control, give the same `regional-input.json` as both arguments. Expect **review** with warnings.

Both strict and extended modes run diagnostics only. A review never exports a replacement form, assigns access, establishes clinical equivalence or approves publication. The comparator neither runs Structor nor contacts an endpoint. Independent [FHIR checks](../research/helsenorge-validation.md), [Task review](helsenorge-tasks.md) and [response review](helsenorge-response.md) are separate.

## How to read the comparison

Each input can be one R4 Questionnaire or a Structor-style `Bundle` of type `searchset` with 1–16 Questionnaire entries. Each entry contains only `resource`. The sole optional wrapper field is `total`, which must equal the entry count. Other envelopes, paging links, entry controls and non-form resources block review. Each input is limited to 256 KiB. The [local form checks and limits](helsenorge.md) apply to each variant on both sides. A blocked form can still have useful comparison findings.

| Check | What blocks review |
|---|---|
| Language set and identity | Missing, extra or reordered variants, duplicate language tags ignoring case, absent or duplicate IDs, duplicate canonical URLs, mixed business versions, or changes to IDs, URLs, names, versions, status or experimental flags. Order matters because the first entry can become primary in Structor. |
| Within each language set | Inconsistent structure, metadata, conditions, constraints or defaults. When checking consistency between languages the comparator allows different IDs, URLs, names and languages, and masks existing titles, descriptions, purposes, item text, prefixes and supported coding displays. Reviewers must check those translations. |
| Same language before and after | The full Questionnaire must agree, including labels and their presence. Arrays retain scope and order. A move, loss or addition changes the item tree. Check `linkId`, type, requiredness, repetitions, read-only flags, length, enablement, extensions, initial answers and option selections. Missing and explicit false remain distinct. |
| Coded answers | A changed system, version, code, display, `userSelected`, `initialSelected` or option order. A shared code across systems or versions in one item's options triggers `AUTHORING_CODE_COLLISION` even in an unchanged source. The pinned editor indexes translations by code. The current form subset also blocks `initialSelected` independently. |
| Other differences | Added or removed wrappers or totals, security or other metadata changes, unsupported fields and unclassified differences. Unknown keys are reported at the enclosing object. No editor default is an access decision. |

Pairing uses the exact supplied language tag, including case. A change from `nn` to `nn-NO` reports a missing and an added variant. If explicit locale mapping is needed, first review the correspondence and preserve both identities in a separate [translation manifest](helsenorge.md#manifest-contract). Use the actual editor input for the comparison. Never rewrite the baseline or rebind a previous response to a new version.

The top-level `sourceSha256` and `reExportSha256` bind the original bytes. In `authoring.sourceVariants` and `authoring.reExportVariants`, each row records a document-relative pointer and `compactSha256` of the parsed Questionnaire serialized by the bridge. Compact serialization can change whitespace and escapes and retains object field order. Comparison ignores object member order and formatting but checks decimal value and scale. Only the six fixture language tags are printed. Retain the originals to inspect every identity and value. Diagnostic paths refer to `source` for losses and `reExport` for additions and replacements.

## Helsenorge publication checklist

The [policy](../../profiles/helsenorge/policy.json) pins the wiki revisions reviewed on 2026-12-18. These reminders apply to this authoring workflow only. Warnings remain human review tasks even when the compared files match.

* [Language instructions, revision 3](https://helsenorge.atlassian.net/wiki/spaces/HELSENORGE/pages/1853784080) require Nynorsk. The [quality checklist](https://helsenorge.atlassian.net/wiki/spaces/HELSENORGE/pages/2009890817) also encourages English. A file without `nn` or `nn-NO` raises `AUTHORING_NYNORSK_MISSING`. A standalone comparison cannot establish coverage of a separately held language set. Include all expected variants when checking for loss.
* Use the [quality checklist, revision 5](https://helsenorge.atlassian.net/wiki/spaces/HELSENORGE/pages/2009890817) to review help and validation texts, displays and translated clinical wording. `AUTHORING_TEXT_LIMIT_REVIEW` flags string, text and open-choice items without a positive integer maximum length. `AUTHORING_REPEAT_LIMIT_REVIEW` flags every repeating item for assessment. A modeller must set meaningful limits.
* Keep the [form settings, revision 13](https://helsenorge.atlassian.net/wiki/spaces/HELSENORGE/pages/1853194249) and bridge identity requirements distinct. Record each language's ID, canonical, technical name, business version and their origins. Confirm NHN publication versioning and service-area policy separately.
* Before copying a [subform, revision 5](https://helsenorge.atlassian.net/wiki/spaces/HELSENORGE/pages/3976593410), preserve the original bytes, URL, version, digest, languages, insertion paths, old and new item IDs, references and reviewed openEHR paths. The assembled export alone cannot establish module lineage. `AUTHORING_MODULE_PROVENANCE_REVIEW` reminds the reviewer to check that evidence outside this comparison.
