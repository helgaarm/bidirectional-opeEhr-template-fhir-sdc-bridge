# FLAT instances for the two synthetic templates

The [adapter](../../validation/instances/flat/adapter.py) exchanges a restricted `application/openehr.wt.flat+json` object with the bridge's [RM 1.1.0 COMPOSITION profile](instance-composition.md). The [Java codec](../../validation/instances/flat/FlatCodec.java) uses EHRbase openEHR SDK **2.37.0** to project each OPT, marshal the clinical values into FLAT paths, and unmarshal those paths back to a COMPOSITION.

Only the [medicines](../../examples/data/medicines/flat.json) and [measurements](../../examples/data/measurements/flat.json) profiles are enabled. The CLI selects the local Questionnaire, reviewed mapping and draft OPT together. The adapter checks the exact OPT XML digest before parsing. A FLAT path alone cannot establish the template revision, the patient's identity, the Questionnaire or the intended meaning of an answer.

For example, use this command to reconstruct the completed R4 response from synthetic measurements.

```sh
python3 scripts/data.py convert --case measurements --from flat --to response \
  --context examples/data/measurements/context.json --date 2026-12-18 \
  examples/data/measurements/flat.json
```

## Reading the paths

The SDK derives the root and field identifiers from each template. The path omits the ITEM_TREE and ELEMENT wrapper levels. Repeated groups and repeated leaf values have separate, zero-based indices scoped to their parent. The second note in the first reading has the key `measurement_notes/questionnaire_responses/one_reading:0/notes_on_the_reading:1`. A missing note creates no field. An absent step count remains distinct from a count of zero.

| RM value | Accepted FLAT representation |
|---|---|
| DV_BOOLEAN | JSON Boolean at the field path, including `false` |
| DV_TEXT | Nonblank string at the field path |
| DV_COUNT | Nonnegative 32-bit signed integer token at the field path |
| DV_QUANTITY | Three fields sharing a path with suffixes `\|magnitude`, `\|unit` and `\|precision` |

The measurement agreement fixes the unit to `cm` and requires a positive magnitude. The first reading has magnitude `171.20` and precision `2`. The SDK uses a binary floating-point magnitude and emits `171.2`. The adapter restores the declared decimal scale only if the numeric value stays equal. It compares the result with the original input including scale. Use a decimal-preserving JSON reader. Exponents, more than 12 significant digits, more than four fractional places, implicit precision, rounded values and unit conversions are refused.

## Context and replay checks

1. Supply the synthetic [execution context](../../examples/data/measurements/context.json) separately. The core derives an empty COMPOSITION header from it and the selected model. The header carries the template ID, RM version and PARTY_SELF role. The FLAT payload carries the event start time and setting, composer name, category, territory, language and entry encoding. The subject reference, response status and authored time needed for a [QuestionnaireResponse](instance-response.md) come from the execution context.
2. The SDK writer elides the `context/` level for these OPTs. Its reader rejects those emitted start and setting paths. The codec emits the published `<root>/context/start_time` and `<root>/context/setting` fields. It supplies the explicit time and setting code as private SDK `ctx/time` and `ctx/setting` inputs. It requires the setting value and terminology too, and compares both on replay. External `ctx/` keys and clock defaults are excluded.
3. The SDK reader builds a skeleton marked RM 1.0.4. Its canonical writer omits type tags on ARCHETYPED, ARCHETYPE_ID and TEMPLATE_ID and adds a zero fraction to a whole-second timestamp. The bridge requires the supplied RM 1.1.0 header, restores those tags, removes the added fraction and checks every header field. The SDK spells a zero offset as `Z`. The adapter preserves the header's explicit `+00:00` spelling when all other timestamp characters match. These adjustments are limited to the two tested shapes.
4. The SDK runs its RM and template checks on the decoded object. The bridge requires an exact FLAT replay, comparing all keys, values, types and decimal scales. For canonical input it also compares the complete decoded COMPOSITION with that input, including ordered arrays. For FLAT input only the decoded answer tree may populate the empty header. The core checks the resulting instance against the versioned mapping.

A mismatch blocks the conversion. The profile excludes unknown fields, raw subtrees, nulls, duplicate keys, sparse indices and nested JSON in FLAT. The adapter limits input to 256 KiB, 512 FLAT fields, indices 0–99 per repeating path, 512 characters per key and 4096 characters per string. The core applies additional limits across the complete instance. JSON object ordering, whitespace and escape spelling may change. Keep the input separately if its exact bytes are needed.

## Evidence and limits

With JDK 21, Python 3 and the repository's lxml dependency, prepare the locked cache once and run the offline checks.

```sh
python3 validation/instances/openehr/validate.py --fetch-only
python3 validation/instances/flat/check.py
```

Both commands accept `--cache` or `COMPARISON_CACHE` for a directory outside the repository. Only the first downloads dependencies. See the [base runtime lock](../../comparison/java/runtime.tsv), [additional SDK lock](../../validation/instances/openehr/runtime.tsv) and [synthetic checks](../../validation/instances/flat/check.py). The checks compare both directions, edit a repeated answer, and exercise rejection cases including a missing mandatory measurement, a Boolean substituted for a count, conflicting context and altered indices. The SDK performs both serializations. These results cover this local profile and establish neither independent FLAT conformance nor clinical approval. No CDR, server-side defaults or STRUCTURED exchange were tested.

The published [ITS-REST 1.1.0 Simplified Formats](https://specifications.openehr.org/releases/ITS-REST/Release-1.1.0/simplified_formats.html) was checked on 2026-12-18 against the [source register](../research/evidence/openehr-sources.tsv), entry `flat`. Sections 4.2 and 4.6 cover paths, indices and collapsed levels. Sections 5.1, 5.5, 5.15, 5.24, 5.29, 5.33 and 5.35 cover the relevant RM fields. Section 5.33 shows a numeric magnitude in examples but labels it String in the table. This profile uses the JSON number emitted by the pinned SDK.
