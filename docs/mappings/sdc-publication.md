# Review an SDC Questionnaire’s publication declarations

**The activity draft stays blocked for the regular SDC 4.0.0 Questionnaire profile.** The [source](../../examples/scoped-inputs/independent.json), its [independent companion](../../examples/scoped-manifests/independent-sdc.json) and the [readable R4 copy](../research/independent-family-review.md#trace-the-narrative-warning) provide no publisher-assigned canonical or version comparison policy. The bridge keeps the supplied version `1.2.0`. Both findings remain visible.

## What to obtain from the publisher

| Bridge issue | Evidence needed | Why |
|---|---|---|
| `SDC_URL_REQUIRED` at `/url` | The stable canonical URI assigned to this Questionnaire by its publisher, with confirmation that it identifies this artefact across releases | The regular profile requires exactly one `Questionnaire.url`. A filename, repository location, profile URL, local model ID or server resource ID cannot establish this identity. |
| `SDC_VERSION_ALGORITHM_REQUIRED` at `/extension` | The publisher’s explicit comparison rule as a root `artifact-versionAlgorithm` extension in R4, including the actual Coding or comparator expression | `sdc-2` applies because the business version exists. The preferred algorithm in `sdc-3` is a warning-level recommendation. Version formatting supplies no evidence of that choice. |

Ask for the exact revised Questionnaire and independent evidence of its origin. Keep the original and proposed revision together with trusted hashes, publisher correspondence and the review decision. A matching digest confirms the selected bytes. It cannot authenticate the publisher. No publisher decision is necessary to continue offline review of the current R4 draft.

The [source history](../../examples/scoped-inputs/) and companion first appeared in `484fae2`. At `60f9f32` both files still matched their original bytes. The earlier experimental projection policy uses an example namespace for **different, newly generated drafts**. Its output has no authority over this one. The [independent join](../../core/src/main/java/org/openehr/bridge/ScopedManifest.java) now compares only the regenerated item tree against the parsed native items, without building a replacement Questionnaire. The [activity checks](../../validation/authoring/validate_activity.py) verify that inspection, import, narration and incoming transfer reports retain only the supplied language, title and business version as native facts alongside the item tree.

## Run the read-only check

Use Bash and the [prepared Java 21 core](../tutorials/developer-onboarding.md) from the repository root. A complete report goes to standard output. The expected refusal on the unchanged example is exit 3.

```bash
set -eu
umask 077
work=$(mktemp -d)
python3 -IB scripts/core.py build
cp_bridge=".cache/core/classes:$(python3 -IB scripts/core.py classpath)"
bridge_scoped() { java -Xmx256m -cp "$cp_bridge" org.openehr.bridge.Main scoped "$@"; }
source_form=examples/scoped-inputs/independent.json
status=0
bridge_scoped check-sdc 2026-12-19 "$source_form" > "$work/report.json" || status=$?
test "$status" -eq 3
python3 -IB -c 'import json,sys; print(json.load(sys.stdin)["report"]["markdown"])' < "$work/report.json"
```

The Java library exposes [SdcPublication.check and compare](../../core/src/main/java/org/openehr/bridge/SdcPublication.java). Policy `sdc-publication-review/1.0.0` operates on bounded R4 Questionnaire JSON. Select the regular 4.0.0 profile deliberately. Neither command selects a profile from untrusted content, resolves identifiers, evaluates expressions, issues mappings or emits a resource.

### When a revision is available

Continue in the same shell with `candidate_file` and `candidate_pin` from a separately verified publisher delivery. Use the actual review date. The supplied pin below applies only to the original example.

```bash
source_pin=93e425ef51f973bdc9b29ea278feacf81a43e9c050a1b11862a0ee3258056696
bridge_scoped compare-sdc "$(date -u +%F)" "$source_form" "$source_pin" \
  "${candidate_file:?}" "${candidate_pin:?}" > "$work/comparison.json"
```

The comparison verifies both byte pins before reading content. It permits only the addition of a missing root URL and a missing matching extension. Pin each version of the source separately. Comparing a narrated revision with a plain source would also change the text and must fail. A change to version, existing identity, question order, enablement, terminology, precision or any other property fails with `SDC_CONTENT_CHANGED`. Object key order and whitespace outside strings may differ. Numbers are compared after parsing with decimal scale retained. Original numeric spellings require the original file.

| Exit | Meaning | Next action |
|---|---|---|
| 3 | Blocked. Missing or unsupported declarations, untrusted pins, changed content or another unsupported input | Read all issues. Correct provenance failures or obtain the publisher’s revision. Review intentional content changes as a new mapping. |
| 0 | Review only. The two checked declarations meet this limited structural check | Verify publisher authority, validate against the full appropriate packages, review the mapping again and pin a new companion for changed bytes. |
| 2 | Invalid invocation or unreadable input | Check the date, file limits, paths and command arguments. |

The report explicitly keeps `publicationAuthorized` and `clinicalApproval` false. It includes an opaque input hash, profile and declaration paths. It excludes prompts, supplied identifiers and comparator text. A review result gives no permission to replace the source, publish, write clinical records or claim SDC conformance.

## Deliberate limits

- This check inspects the two root declarations. Other profile requirements, terminology, expression correctness, publisher identity and control of a namespace require additional review.
- A genuinely unversioned form does not trigger `sdc-2`. Removing a supplied version in a comparison fails. A server’s `meta.versionId` or an extension on an item cannot satisfy the rule.
- The local subset accepts absolute HTTP(S) identifiers without credentials, query or fragment. Example namespaces are flagged for inspection and blocked in a proposed revision. The profile’s URI type is broader. The checker will not contact a URI.
- One top-level `http://hl7.org/fhir/StructureDefinition/artifact-versionAlgorithm` extension may contain a Coding with nonblank system and code or a nonblank string. The string stays opaque. The check does not validate FHIRPath, the Coding’s vocabulary or the publisher’s actual release practice. Alternate declarations receive a preference warning. Unsupported primitive metadata on URL or version, native R5 algorithm fields, duplicate matching extensions, nested values, ambiguous shapes and root modifier extensions are refused.
- These checks can inspect a wider range of headers than the existing [0.3.0 mapping grammar](scoped-review.md). A successful comparison cannot expand the importer, carry over an old manifest pin or resolve clinical meaning.

## Reproduce the independent evidence

Follow [the validation workflow](../../.github/workflows/reverse-validation.yml) for the exact packages, JDK and offline caches. After the core build above, run the following in the same shell.

```bash
python3 -IB validation/authoring/test_validate_publication.py -v
python3 -IB validation/authoring/verify_scoped.py --stage "$work/scoped"
python3 -IB validation/authoring/validate_activity.py --stage "$work/activity" "$work/scoped"
python3 -IB validation/authoring/validate_publication.py --check "$work/scoped" "$work/activity"
python3 -IB validation/authoring/verify_publisher.py --check
```

[HL7 Validator 7.0.10](../../validation/authoring/publication-standards.json) checked the same bytes against R4 4.0.1 and the explicit SDC 4.0.0 profile on 19 December 2026. HTTP and the terminology server were disabled. The run used the locked selected definitions, ballot extension inputs, the temporary English fragment and permission for example URLs. The [driver](../../validation/authoring/validate_publication.py) checks precise error messages because the generic minimum error at `Questionnaire` alone cannot identify the missing field.

| Input | Base R4 | Explicit SDC Questionnaire | Missing declarations reported by the bridge |
|---|---|---|---|
| Independent activity interview | `dom-6` warning | Both errors and `dom-6` | Both |
| Narrated interview | Clear | Both errors | Both |
| Separate synthetic activity window | Clear | Clear | Neither. Example namespace flagged. |
| Window without URL | Clear | URL minimum | URL |
| Window without root algorithm | Clear | `sdc-2` | Algorithm |
| Window without either | Clear | Both errors | Both |

The three omission controls delete declarations only from the separate window. All original version values remain. The [earlier baseline](../../validation/authoring/activity-narrative.json) also preserves the offline language warning without the English fragment.

The [second replay](../../validation/authoring/verify_publisher.py) uses the [HL7 modular contact example](https://hl7.org/fhir/uv/sdc/STU4/en/Questionnaire-sdc-modular-contact.html) from the locked SDC package as a separate source of existing declarations. It checks the intact example and three omissions, compares each to the published bytes and rejects eight adverse comparisons. The [redacted evidence](../../validation/authoring/publisher-evidence.json) contains hashes and outcomes. No value from that example is transferred into the activity form. These 16 CLI checks are separate from the 12 validator runs above.

See [published requirements and exact extension versions](../research/sdc-publication-rules.md) and [ADR 0025](../adr/0025-sdc-publication-evidence.md).
