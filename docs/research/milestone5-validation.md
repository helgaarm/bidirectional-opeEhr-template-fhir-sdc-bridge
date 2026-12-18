# Clinical instance validation, 2026-12-18

**Fourteen round trips matched the expected ordered structure and typed values.** Six returned the exact XML bytes. All used the same two synthetic form agreements and explicit context on both legs. The converter received the generated target as its second input. It could not recover the original answers from a source attachment.

## What survived

| Case | Answers | Group occurrences | Missing optional items | Specific comparison |
|---|---:|---:|---:|---|
| [Medicines](../../examples/data/medicines/review.md) | 5 | 3 | 1 | The first medicine retained its note, the second still lacked one. The follow-up answer remained false. |
| [Measurements](../../examples/data/measurements/review.md) | 6 | 2 | 1 | The first reading retained `171.20` cm, a count of zero and two ordered notes. The second retained one note and no count. |

The [comparison script](../../validation/instances/roundtrip.py) runs seven trips per case. It starts from both JSON and XML QuestionnaireResponse and uses three intermediate formats for each, canonical Composition JSON, canonical Composition XML and FLAT. A seventh trip starts with independently supplied Composition JSON and returns through a JSON response. Both legs check the expected resource, ordered occurrence trace and counts. JSON comparisons ignore object order, escapes and whitespace but retain primitive types, array order and decimal scale. XML comparisons require literal equality for these fixtures. The [evidence](../../validation/instances/roundtrip.json) records the hashes for each leg. All eight JSON starts differed at the byte level because of serialization. None of these checks measures clinical or behavioural equivalence.

## Independent results and counterexamples

| Check | Result | Why the bridge checks more |
|---|---|---|
| [HL7 7.0.10, R4 4.0.1](instance-fhir-validation.md) | Two forms and six responses passed with 16 warnings and no errors. Seven malformed variants raised the expected errors. | A bare canonical and `kg` for height also passed. Missing narratives and unavailable offline terminology checks remain visible. |
| [EHRbase SDK 2.37.0 and Archie 3.13.0](instance-openehr-validation.md) | Both canonical compositions passed RM and matching Web Template checks. Both OPTs passed ITS-XML 1.0.2 and XMLBeans. | The SDK rejected seven of 15 altered instances. Additional XML traversal, numeric checks and exact readback caught the remaining eight, including an altered template ID and number coercion. |
| [Composition XML](../mappings/instance-composition-xml.md) | Both pairs passed the published v1 XSD, SDK readback and RM checks. All 27 refusal controls passed. | The SDK writer produced invalid XML for these drafts. The restricted writer uses XSD order and checks the decoded result. |
| [Response XML](../mappings/instance-xml.md) | Both pairs passed the HL7 parser checks. Ten adapter tests include 1,000 seeded string cases. | Explicit release, extension, encoding, size and entity controls restrict accepted input. |
| [FLAT](../mappings/instance-flat.md) | Both pairs and an edited repeated answer matched. All 25 refusal controls passed. | SDK writing and reading share an implementation. Context paths need adjustment. Independent FLAT server interoperability remains untested. |

The [Java tests](../../core/src/test/java/org/openehr/bridge/) passed 3,059 checks across all milestones. The new suites account for 96 response, 854 Composition and 274 integration checks. They include generated group variations and rejection of changed context, binding and values. Nine schema tests, five CLI tests, six SDK harness tests and five HL7 harness tests passed. [Java, Node.js and .NET clients](../../examples/data-clients/) matched 12 successful results and refused 15 negative calls without echoing the inputs. These are engineering observations for synthetic examples. No patient identity, terminology server, CDR persistence, SDC profile validation or clinical sign-off was involved.

## Reproduce

Use the [walkthrough setup](../tutorials/milestone5-data.md) including both optional acquisition steps, then run the checks from the repository root. The client check additionally needs Node 24 and .NET SDK 10.0.405. CI separates [clinical validators](../../.github/workflows/instances.yml) from [core and client checks](../../.github/workflows/canonical.yml).

```sh
set -eu
python3 scripts/core.py test
bash scripts/check-data-clients.sh
python3 validation/instances/test_contracts.py -v
python3 validation/instances/test_cli.py -v
python3 validation/instances/xml/test_adapter.py -v
python3 validation/instances/xml/validate.py
python3 validation/instances/fhir/test_check.py -v
work=$(mktemp -d)
python3 validation/instances/fhir/check.py > "$work/fhir.json"
cmp "$work/fhir.json" validation/instances/fhir/evidence.json
python3 validation/instances/openehr/test_validation.py -v
python3 validation/instances/openehr/validate.py
python3 validation/instances/rmxml/check.py
python3 validation/instances/flat/check.py
python3 validation/instances/roundtrip.py
```

The CLI and Java integration tests change values before converting back. This guards against replaying a known original. For a new clinical model, repeat the [binding review](../mappings/clinical-data.md), tests and independent validation. Do not reuse these results for differently versioned forms, other units, other entry structures or clinical use.
