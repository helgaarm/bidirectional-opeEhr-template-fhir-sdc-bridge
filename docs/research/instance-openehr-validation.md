# Milestone 5 · Independent checks on synthetic openEHR compositions

**EHRbase SDK 2.37.0 reported zero RM or Web Template violations for both compositions. It also accepted eight of 15 deliberately altered cases.** A different template ID, a changed value type and a fractional count all passed the SDK checks. The separate XML comparison, numeric checks and canonical JSON readback detected all eight. See the [execution record](../../validation/instances/openehr/evidence.json) for the exact file hashes and results per mutation.

| Synthetic composition | Matching draft OPT in `opt.xml` | RM violations | Template violations | SDK readback |
| --- | --- | ---: | ---: | --- |
| [Medicines](../../examples/data/medicines/composition.json) | [Medicines intake](../../examples/reverse/generated-intake.json) | 0 | 0 | Two medicine groups stayed distinct, including the absent optional note on the second. |
| [Measurements](../../examples/data/measurements/composition.json) | [Measurement notes](../../examples/data/measurements/model.json) | 0 | 0 | Two readings, the zero count and ordered notes survived. `171.20` became `171.2` with `precision` still 2. |

Both compositions declare RM 1.1.0. The SDK omitted five concrete `_type` markers per composition when serialising. They identify two `ARCHETYPED` objects, their two `ARCHETYPE_ID` objects and one `TEMPLATE_ID`. The comparator verifies these exact source tags before excluding them from the comparison. It checks every remaining key, JSON scalar type, value and array position. Decimal numbers are compared by exact value, with changes of scale counted separately. A missing or changed precision fails. The originals remain the basis for lexical fidelity.

## Which check caught the change?

| Mutation | SDK result | Additional finding |
| --- | --- | --- |
| Delete composer, remove a Boolean ELEMENT's value without a null flavour, or omit quantity units | One RM violation each, template walk skipped | The XML walk catches the missing value through attribute existence. The measurement policy requires units. |
| Delete the required name in just the first medicine, duplicate the Boolean answer, duplicate EVALUATION, or insert a child with an unknown local ID | One Web Template violation each | The XML walk checks occurrences separately within each parent, collection cardinality and local IDs. |
| Change the template ID or substitute DV_QUANTITY for DV_BOOLEAN | No violation | The XML checks for template identity and constrained RM type fail. |
| Change `cm` to `kg` or declare precision 0 for `171.20` | No violation | The [synthetic measurement rule](../../examples/data/measurements/mapping.json) requires centimetres. The fixture policy requires precision to match the input scale. |
| Send a fractional count, a string magnitude or fractional precision | No violation | The SDK read back `1.25` as count `1`, a numeric string as a number and precision `2.1` as `2`. Type checks on the original JSON detect all three. |
| Use magnitude `171.20999999999999991` and precision 17 | No violation | Readback changed the number to `171.21`. Exact decimal comparison catches this loss even though source scale and precision agree. |

The units control has the same limitation as the [FHIR response check](instance-fhir-validation.md). Neither source model constrains the quantity to centimetres. No terminology service, unit conversion or inference from a label was used. The high-precision input is a stress test of the SDK outside the conversion subset.

## Scope and independence

The [runner](../../validation/instances/openehr/validate.py) reads the two checked-in composition files and the corresponding XML strings directly. It does not run the bridge converter or use the bridge graph to infer the expected clinical structure. Reproducing the conversion is a separate test.

1. Both OPTs passed the [ITS-XML 1.0.2 v1 schema](https://specifications.openehr.org/releases/ITS-XML/Release-1.0.2/components/ALL/Template.xsd) using lxml and the SDK's XMLBeans 3.1.0 validation. These schema checks apply to the templates.
2. The [Java probe](../../validation/instances/openehr/ValidateComposition.java) builds unfiltered Web Templates 2.3 with `OPTParser`. It decodes and re-encodes each composition using `RMDataFormat.canonicalJSON()`. The SDK's `LocatableValidator` uses the Archie 3.13.0 model with invariants enabled and checks for children outside the Web Template. The RM check runs first. A null `templateViolations` means the template walk was skipped. No external terminology or archetype provider is configured. This SDK configuration suppresses missing-archetype messages.
3. The [fixture comparator](../../validation/instances/openehr/checks.py) also walks the XML definition directly. It joins children by archetype ID or local node ID within each attribute, checks types and tests existence, cardinality and occurrences independently. This local comparison covers only the two fixed drafts. It does not implement general OPT validation. `numericPolicy` tests source number types, scale and the fixture's explicit unit, independently of the XML checks.

These results establish tool compatibility on two synthetic examples. They leave external archetype resolution, full RM and terminology conformance, clinical equivalence, approval and acceptance by a repository unverified. No server write or patient submission took place.

## Releases, licences and reproduction

The run on 2026-12-18 UTC used Python 3.12.14, lxml 6.1.1, libxml2 2.14.6 and OpenJDK 21.0.13. The [source register](evidence/openehr-sources.tsv) records the published [RM composition model](https://specifications.openehr.org/releases/RM/Release-1.1.0/ehr.html), [RM data types](https://specifications.openehr.org/releases/RM/Release-1.1.0/data_types.html) and [ITS-REST 1.1.0 representation rules](https://specifications.openehr.org/releases/ITS-REST/Release-1.1.0/overview.html), retrieved on that date.

The [additional runtime lock](../../validation/instances/openehr/runtime.tsv) lists SHA-256 hashes and the licence source POMs for four Maven Central JARs retrieved on 2026-12-18. The EHRbase [validation](https://repo.maven.apache.org/maven2/org/ehrbase/openehr/sdk/validation/2.37.0/validation-2.37.0-sources.jar), [serialisation](https://repo.maven.apache.org/maven2/org/ehrbase/openehr/sdk/serialisation/2.37.0/serialisation-2.37.0-sources.jar) and generator-commons modules inherit Apache 2.0 through sdk-parent from the [2.37.0 BOM](https://repo.maven.apache.org/maven2/org/ehrbase/openehr/sdk/bom/2.37.0/bom-2.37.0.pom). The [Archie test-rm POM](https://repo.maven.apache.org/maven2/com/nedap/healthcare/archie/test-rm/3.13.0/test-rm-3.13.0.pom) also declares Apache 2.0. The tested classpath extends the [comparison lock](../../comparison/java/runtime.tsv) only for these JSON and Web Template code paths. It excludes additional SDK HTTP and XML serialisation dependencies. Existing dependencies and [schema pins](../../comparison/fixtures/sources.lock.json) retain separate terms. No binaries are vendored.

Use Python 3.12 with [the pinned schema requirements](../../scripts/schema-requirements.txt), curl and JDK 21. Use the same private cache outside the checkout for the dependency fetch and offline run.

```sh
export COMPARISON_CACHE="${COMPARISON_CACHE:-$(mktemp -d)}"
python3 validation/instances/openehr/validate.py --fetch-only
python3 validation/instances/openehr/test_validation.py -v
python3 validation/instances/openehr/validate.py
```

Only `--fetch-only` acquires dependencies. The runner checks the local file paths, bounds and SHA-256 digests before sending the originals and their in-memory mutations to Java through a private pipe. It accepts no other records. The SDK can fall back to Java class resolution for unfamiliar `_type` strings, so keep the hash checks in front of deserialisation. The runner suppresses Java diagnostics and compares the complete result with the saved evidence. Use `--write` only to update reviewed expectations. It still requires both original compositions to pass and every control to fail at least one check.
