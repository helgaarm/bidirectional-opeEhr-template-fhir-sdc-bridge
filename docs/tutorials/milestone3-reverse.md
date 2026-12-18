# Review a FHIR Questionnaire as a draft openEHR model

Start with the synthetic [medication form](../../examples/reverse/inputs/medication-intake.json). It was written independently of the forward adapter. Its six items include a required Boolean question with a versioned local code and a repeating medicine group. No patient answers are required or accepted.

## Run the local CLI

From the repository root, use Python 3.12, Java 21 with the compiler module and curl. The first command downloads missing [pinned JARs](../../core/dependencies.sha256). Later commands run locally. `BRIDGE_M2` or `--m2 PATH` selects the Maven cache.

```sh
set -eu
python3 scripts/core.py --fetch test
work=$(mktemp -d)
form=examples/reverse/inputs/medication-intake.json
python3 scripts/core.py inspect-r4 "$form" > "$work/import.json"
python3 scripts/core.py reverse "$form" extended 2026-12-18 > "$work/result.json"
python3 scripts/core.py verify-reverse "$form" "$work/result.json"
python3 scripts/core.py explain-reverse "$form" "$work/result.json" > "$work/review.md"
python3 scripts/core.py export-opt "$form" "$work/result.json" > "$work/medicines.opt"
cmp "$work/result.json" examples/reverse/generated-intake.json
```

The date is a required run parameter used for reproducibility. It supplies no clinical timing or approval. The command explicitly selects **FHIR R4 4.0.1 JSON**. Confirm the release at the source. A business version cannot identify it. [Read the supported subset and limits](../mappings/questionnaire-import.md) before using another synthetic form.

`inspect-r4` outputs the canonical form, issues and excluded IDs. `reverse` emits a [versioned envelope](../../schemas/reverse-result.schema.json). Exit 0 for a reverse conversion means a draft awaits review. Exit 3 means conversion was blocked and stdout carries its report. Exit 2 means invalid input, options, failed verification or local configuration. The runner can also fail during setup. Check exit status before consuming outputs. The verification operation can verify a blocked report. Export requires an actual draft.

## Interpret the result

| Result field | How to review it |
|---|---|
| `canonical.form`, `constructs`, `expressions` | Compare labels, order, conditional behaviour and original fields with the input. Treat every payload and URL as untrusted data. |
| `canonical.clinical`, `bindings`, `context` | Review the proposed entry type, items and unresolved subject, respondent, timing, composer, missingness and provenance. A provisional node carries no verified clinical interpretation. |
| `manifest.items` | Follow the exact form pointer and link ID to the proposed RM type, owner node and path. Metadata-only items have no exported target. |
| `report` | Check source version and digest, engineering policy, run ID, coverage, losses and decision list. The independent validators run separately, so validation remains `not-run` in the conversion result. |
| `opt` | When present, this contains draft XML, template identity and SHA-256. Keep it with the full report. The XML omits unresolved form semantics. |

The [storage policy](../mappings/draft-opt.md) proposes one provisional EVALUATION within a COMPOSITION. It projects plain groups, Boolean, string, text, integer and quantity items under documented conditions. A source title and one supported language (`en`, `nb`, `nn`) are needed. Generated wrapper labels are localized. No translation or Helsenorge conformance is inferred. Unsupported or unsafe branches are withheld. Every conversion needs clinical review, including one with complete structural coverage.

Test the [constrained form](../../examples/reverse/inputs/intake-constraints.json) using the same session.

```sh
complex=examples/reverse/inputs/intake-constraints.json
python3 scripts/core.py reverse "$complex" extended 2026-12-18 > "$work/partial.json"
python3 scripts/core.py explain-reverse "$complex" "$work/partial.json" > "$work/partial.md"
cmp "$work/partial.md" examples/reverse/review.md
status=0
python3 scripts/core.py reverse "$complex" strict 2026-12-18 > "$work/refused.json" || status=$?
test "$status" -eq 3
cmp "$work/refused.json" examples/reverse/generated-strict.json
```

The [partial result](../../examples/reverse/generated-complex.json) projects five of twelve items. Its [review](../../examples/reverse/review.md) identifies the required omissions. The length-limited medicine name and the required completeness choice have no stored target. The surviving optional count becomes necessary whenever its CLUSTER is present. The strict result contains no clinical proposal or OPT. Generic storage always needs assumptions about clinical roles and missingness.

## Compare with an existing clinical model

Use [the reuse guide](../mappings/archetype-reuse.md) for the separate `reuse FORM WT RULES TRUSTED_SHA256` command. Both distributed examples must block. Reviewed references require independent configuration of the trusted digest. That digest authenticates no reviewer. The [medication screening candidate](../../mappings/openehr/medication-review.json) documents another possible clinical interpretation and its primary evidence. It is intentionally non-executable. No clinical archetype is selected automatically.

Clinical reviewers should decide whether to store a report of medicine use, a screening result, a medication order or another concept. Resolve the time window and event structure, subject and information provider, the distinction between “no” and “unknown”, reuse rights, terminology and all required omissions. Check acceptable answer domains, precision, units, round-trip differences and the effect of conditional groups. Reject any proposal that cannot preserve the intended meaning.

## Validate the drafts separately

Follow the [pinned setup](../../validation/reverse/README.md) to add the independent XSD and JVM tools. With the same `work` and `form` variables, run

```sh
python3 scripts/validate-reverse-opt.py --source "$form" "$work/result.json"
python3 scripts/reverse-archetype.py "$form" "$work/result.json" > "$work/entry.adls"
cmp "$work/entry.adls" validation/archetype/intake.adls
python3 scripts/check-reverse.py -v
```

The local XML check replays the exact source and checks XSD, XMLBeans and the SDK projection root. The [fixture suite](../../validation/reverse/) adds constraint and negative tests. The [ADL2 exporter and parser tests](../../validation/archetype/) cover the entry only. See [independent FHIR checks](../research/reverse-fhir-validation.md), [actual round trips](../research/roundtrip-results.md), [Java, Node and .NET clients](../../examples/integration/) and [ADR 0007](../adr/0007-reverse-draft-boundary.md). No check authorizes deployment to a clinical repository.
