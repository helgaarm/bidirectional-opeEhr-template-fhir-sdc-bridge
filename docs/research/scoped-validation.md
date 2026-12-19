# Independent checks of the 0.3.0 definition mappings

**18 December 2026 · Local synthetic engineering.** Four generated Questionnaires and four generated OPTs passed the specified native checks. Each generated pair rejoined to its complete intermediate definition. No clinical binding has been verified. The result depends on the companion. Neither native format can enforce all the declared rules alone.

[A separate follow-up](absence-validation.md) uses explicit alternatives to preserve the family-history case. The original checks and refusals below remain unchanged.

## What was tested

| Starting point | R4 Questionnaire | OPT XML v1 | Decisive check |
|---|---|---|---|
| [Episode review, nb](../../examples/clinical-models/episode-review.json) | Authored | Generated | Presentation and clinical order differ. Preserve the Boolean condition on false and integer limits 0 through 12. |
| [Paired measurements, nn](../../examples/clinical-models/paired-measurements.json) | Authored | Generated | Two to four groups. A required child can have coded absence. Reapply the per-unit lexical precision to the returned definition. |
| [Activity window, en](../../examples/clinical-models/activity-window.json) | Proposed explicitly | Generated | Nested mandatory collections, a repeating event and a point inside a half-open interval. The end date itself fails. |
| [Family history, en](../../examples/clinical-models/family-history.json) | Refused | Refused | A relative may have no details. Requiring a child would exclude a valid occurrence. No output retained for either target. |
| [Independent R4, en](../../examples/scoped-inputs/independent.json) | Input, base validation | Generated | Manual links bind a group, Boolean and dependent text question. Exact rule survives return through the OPT companion. |
| [Independent OPT, en](../../examples/scoped-inputs/independent.opt) | Proposed explicitly | Input | A different template family with its own `at0042` key. The mapping declares the subject, time and context. |

These are hand-written synthetic controls. Both independent examples intentionally fit narrow grammars. They do not establish support for arbitrary templates or published SDC forms. The [evidence](../../validation/authoring/scoped-evidence.json) contains source, companion, import, transfer and native hashes and counts for each carrier. The [Python comparison](../../validation/authoring/verify_scoped.py) rebuilds the allowed companion from native facts and the clinical model, checks the property ledger, compares all declarations as typed JSON including order and checks the direct transfer against the two separate commands. It detects altered conditions, unmatched paths and unreviewed declarations. Strict mode withheld every projection.

## Native validation and counterexamples

The [full results](../../validation/authoring/scoped-standards.json) include validator and dependency hashes, matching paths and every warning and information message. [The validator harness](../../validation/authoring/validate_scoped.py) accepts only the exact eight files pinned by the comparison and two repository inputs. It reads the native files separately from the Java adapters.

- HL7 Validator 7.0.10 ran first against FHIR 4.0.1 and then against `http://hl7.org/fhir/uv/sdc/StructureDefinition/sdc-questionnaire|4.0.0` for the four outputs. There were no errors. In each pass two warnings concerned English language terminology and two concerned UCUM coding validation without a terminology service. The SDC run also emitted two informational slice-matching messages for `minOccurs` and `maxOccurs` on the repeated group. The independent input Questionnaire was checked against base R4 only. It had an English language warning and a missing narrative warning (`dom-6`).
- The profile check uses selected definitions and terminology from pinned packages. It permits example URLs, disables HTTP and remote terminology services and makes no `meta.profile` claim. An omitted canonical URL and omitted version algorithm each passed the base check and failed the explicit profile check. Duplicate `linkId` and the wrong extension value type failed validation. Changed and contradictory bounds, an inverted condition and a changed unit version evaded structural error detection. Direct comparison rejected all four.
- All five XML files passed ITS-XML 1.0.2 schema and XMLBeans 3.1.0 validation. EHRbase SDK 2.37.0 projected all five into Web Template 2.3. Removing the template ID failed both XML checks in all five cases. Three changes to occurrences, collection cardinality and value existence remained schema-valid. The latter two even produced identical SDK projections. Direct XML comparison caught all three.

The [constraint analysis](clinical-constraints.md) covers [RM 1.1.0 CLUSTER and ELEMENT](https://specifications.openehr.org/releases/RM/Release-1.1.0/data_structures.html#_cluster_class), [AOM 1.4](https://specifications.openehr.org/releases/AM/Release-2.3.0/AOM1.4.html#_c_attribute_class) and the [R4 required-group rule](https://hl7.org/fhir/R4/questionnaire-definitions.html#Questionnaire.item.required). The [SDC STU4 profile](https://hl7.org/fhir/uv/sdc/STU4/en/StructureDefinition-sdc-questionnaire.html) and [versioned source register](evidence/mapping-standards.tsv) inform this experiment. A required group needs a child element. A QuestionnaireResponse child can have zero answers. Interpretation by renderers and validation of coded absence in a response remain untested here.

The [separate terminology checks](validation-diagnostics.md#check-the-earlier-scoped-forms-separately) retain this baseline. They verify the English code and UCUM 2.2 mass options locally and test four altered codings. The independent input remains unchanged.

## Reproduction

Use the [workflow acquisition steps](../../.github/workflows/reverse-validation.yml) and [locked setup](authoring-validation.md#reproduction). In addition to the prepared SDK, R4 and SDC STU4 caches, place [hl7.fhir.uv.extensions.r4 5.3.0-ballot-tc1](https://packages.fhir.org/hl7.fhir.uv.extensions.r4/5.3.0-ballot-tc1) at `$POC_CACHE/hl7.fhir.uv.extensions.r4-5.3.0-ballot-tc1.tgz` or set `SCOPED_EXTENSIONS` to the archive path. This ballot is an experimental validation dependency. It supplies five extension definitions and the version-algorithm code system and value set. The harness checks the archive SHA-256 `5f5d1e88052d615453e6b7a1eb4f885df36590f14b52974e5860485d16819bd9` before reading named members. No package or dependency tree is fetched by the conversion engine.

```bash
set -eu
umask 077
work=$(mktemp -d)
python3 -IB scripts/core.py test
python3 -IB scripts/check-schemas.py -v
bash scripts/check-contracts.sh
python3 -IB validation/authoring/test_constraints.py -v
python3 -IB validation/authoring/test_validate_scoped.py -v
python3 -IB validation/authoring/verify_scoped.py --stage "$work/targets"
python3 -IB validation/authoring/validate_scoped.py --check "$work/targets"
```

Use `--report` instead of `--stage` or `--check` to inspect proposed evidence. The standards command still needs the directory. Review every difference before changing pins. Run the [earlier independent controls](authoring-validation.md#reproduction) as well. [Mapping and CLI guide](../mappings/scoped-review.md) and [decision record](../adr/0020-scoped-mappings.md).

No Composition, QuestionnaireResponse, population, extraction, endpoint call or clinical validation is involved. The fixed EVALUATION wrapper is a provisional engineering choice. Entry classification, terminology validity, acceptable null flavours and event mapping require specific clinical evidence before any such use.
