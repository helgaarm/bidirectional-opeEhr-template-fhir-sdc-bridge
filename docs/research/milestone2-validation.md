# Milestone 2 · Independent FHIR R4 checks

On 2026-12-18 the HL7 FHIR Validator CLI checked three Java-generated Questionnaire drafts against FHIR R4 4.0.1. **All three produced zero errors and two warnings each.** Both deliberately invalid resources produced the expected error. See the [machine-readable evidence](evidence/milestone2-fhir-validation.json) for input and resource digests, validator and package hashes, issue counts and control outcomes.

| Case in execution order | Source | WT nodes projected | Errors | Warnings |
| --- | --- | ---: | ---: | ---: |
| input-1 | [Simple synthetic review](../../examples/poc/template.json) | 4 of 4 | 0 | 2 |
| input-2 | [Synthetic measurements](../../examples/conversion/measurements.json) | 6 of 7 | 0 | 2 |
| input-3 | [EHRbase SDK multi-occurrence WT](../../comparison/fixtures/sources.lock.json) | 4 of 19 | 0 | 2 |
| duplicate-link | Added a top-level Boolean with the first item's linkId | — | 1 | 2 |
| empty-group | Replaced the items with a group without children | — | 1 | 2 |

Each resource lacks a human-readable narrative (`dom-6`). With the terminology server disabled, the CLI could not verify `Questionnaire.language` against BCP 47. The [R4 Questionnaire constraints](https://hl7.org/fhir/R4/questionnaire.html#invs) require unique link identifiers (`que-2`, reported at `Questionnaire`) and children for a group (`que-1`, reported at `Questionnaire.item[0]`). The runner derives both controls from the first input and requires exactly one error with the expected identifier and expression for each.

**Scope.** The local validator reads only the embedded Questionnaire. No resource is uploaded. Source completeness, loss accounting, exchange of answers, SDC or national profiles, unit validation and clinical safety remain outside this check. The accepted measurements draft omits a mandatory coded question. The public example excludes fifteen nodes from the form. Its quantity item cannot enforce the original unit-specific ranges. Read the [mapping and loss rules](../mappings/web-template-r4.md) before using either result. A strict conversion without a Questionnaire cannot be submitted to this check.

## Reproduce the checks

Use Python 3.12, a JDK 21, curl and GNU coreutils. The recorded run used Python 3.12.14, OpenJDK 21.0.13 and [Validator CLI 7.0.10](https://github.com/hapifhir/org.hl7.fhir.core/releases/tag/7.0.10) (build `a483447cc40f`, 2026-12-09). Allow disk space for the downloaded cache and temporary expanded packages, and a Java heap of up to 2 GiB. From the repository root, acquire dependencies once with the following commands.

```sh
python3 scripts/core.py --fetch build
python3 scripts/validate-questionnaires.py --fetch-only
```

The [runner](../../scripts/validate-questionnaires.py) uses `.cache/hl7`, or a private directory selected with `--cache` or `POC_CACHE`. The [lock](../../scripts/hl7-validator.lock.json) reuses the Milestone 0 validator and package archives retrieved on 2026-12-18. A populated cache can be reused offline. Acquisition takes no clinical inputs and fetches only missing files from the fixed GitHub release, the [R4 core package](https://hl7.org/fhir/R4/hl7.fhir.r4.core.tgz) and the HL7 package registry at `https://packages2.fhir.org/packages/{name}/{version}`. The R5 support packages in this cache are CLI dependencies. The validation target remains R4.

For a fully local run with the two synthetic examples, execute the following.

```sh
python3 scripts/validate-questionnaires.py \
  examples/conversion/generated-simple.json \
  examples/conversion/generated-measurements.json
```

For the exact five cases, use a copy of the [locked public model](../../comparison/fixtures/sources.lock.json) outside the repository. The [comparison fixture instructions](../comparison/fixtures.md) describe acquisition. Set `COMPARISON_CACHE` to its cache directory. The public source and its derived envelope are excluded from version control.

```sh
set -eu
wt="${COMPARISON_CACHE:?Set the comparison cache directory}/inputs/multi_occurrence.json"
printf '%s  %s\n' d14c4b011bdee846c5a5da173a7746e580c701a01b626af4a01866d12c690cef "$wt" | sha256sum --check
work=$(mktemp -d)
python3 scripts/core.py convert "$wt" extended 2026-12-18 > "$work/sdk.json"
python3 scripts/core.py validate-conversion "$wt" "$work/sdk.json"
python3 scripts/core.py validate-conversion examples/poc/template.json examples/conversion/generated-simple.json
python3 scripts/core.py validate-conversion examples/conversion/measurements.json examples/conversion/generated-measurements.json
python3 scripts/validate-questionnaires.py \
  examples/conversion/generated-simple.json \
  examples/conversion/generated-measurements.json \
  "$work/sdk.json" > "$work/validation.json"
cmp docs/research/evidence/milestone2-fhir-validation.json "$work/validation.json"
```

The bridge's `validate-conversion` command separately replays the given Web Template bytes. The evidence records the declared source digest, input file digest and digest of the exact bytes submitted to HL7. The latter uses compact UTF-8 JSON in input key order, with no trailing newline. All three submitted digests matched `report.target.sha256` for this run. This serialization is specific to these fixtures.

## Validation boundaries

- Use trusted synthetic or public definition fixtures only. Supply 1–16 local UTF-8 envelopes or standalone Questionnaire objects up to 1 MiB each. The runner requires a first item with a linkId and accepts only integer JSON number tokens for these fixtures. It refuses duplicate keys and symlink inputs.
- In validation mode the runner copies and verifies all pinned artifacts before unpacking in a temporary home. It invokes `-version 4.0.1 -tx n/a -no-http-access -allow-example-urls true` with a 180-second process limit. The CLI uses cached packages and has HTTP and remote terminology disabled. These are application settings, independent of any network sandbox.
- The CLI can return exit code zero despite producing validation errors in its output file. The runner matches one OperationOutcome per file from the result Bundle. Missing, duplicate or unexpected results fail the check. Positive cases must be free of errors and fatal issues. Warnings remain visible in counts. The runner suppresses raw diagnostic text, resource contents and input paths.

## Why the drafts use no extensions

Separate synthetic probes on the same package set illustrate a version dependency. An item with `type=group`, `required=true`, `repeats=true`, four children and integer `questionnaire-minOccurs=2` and `questionnaire-maxOccurs=4` passed. An optional repeating group with `required=false` and only `questionnaire-maxOccurs=4` triggered an extension-context error. Compare `package/StructureDefinition-questionnaire-maxOccurs.json` in the locked archives. The version 4.0.1 context allows a repeating item, while `hl7.fhir.uv.extensions.r4#5.2.0` checks requiredness. Do not change a question's requiredness to make a constraint validate.

The [R4 unit extension](https://hl7.org/fhir/R4/extension-questionnaire-unit.html) targets integers and decimals. Applying it to a quantity triggered a context error. A [unit option](https://hl7.org/fhir/R4/extension-questionnaire-unitoption.html) with a UCUM Coding was accepted on a quantity with a terminology warning. This cannot establish the original unit identity, precision or conditional range. The exporter leaves these restrictions in the canonical model and reports the losses. These exploratory probes are separate from the five-case evidence. The [FHIR source register](evidence/fhir-sources.csv) records release and retrieval details.
