# FHIR R4 QuestionnaireResponse XML

The [XML adapter](../../validation/instances/xml/adapter.py) reads and writes the [completed-response subset](instance-response.md) for FHIR **4.0.1**. It handles synthetic QuestionnaireResponse instances only. The openEHR Composition has its own [JSON mapping](instance-composition.md) and [separate XML adapter](../../validation/instances/rmxml/).

The [medicines XML](../../examples/data/medicines/response.xml) keeps two separate medication groups, with a note on the first only. The [measurements XML](../../examples/data/measurements/response.xml) keeps two readings, a zero count and two ordered remarks on the first reading. The second reading has no count. The first Quantity carries its decimal scale in the primitive attribute.

```xml
<valueQuantity xmlns="http://hl7.org/fhir">
  <value value="171.20"/>
  <unit value="cm"/>
  <system value="http://unitsofmeasure.org"/>
  <code value="cm"/>
</valueQuantity>
```

## Convert a synthetic response

Run the setup commands below first. From the repository root, convert the measurements response to a Composition and save the result envelope in a private directory.

```sh
umask 077
work=$(mktemp -d)
python3 scripts/data.py convert --case measurements --from response-xml --to composition \
  --context examples/data/measurements/context.json --date 2026-12-18 \
  examples/data/measurements/response.xml > "$work/result.json"
```

For the other direction, start with the [synthetic Composition](../../examples/data/measurements/composition.json). The export command replays the conversion and checks the saved envelope before writing XML.

```sh
python3 scripts/data.py convert --case measurements --from composition --to response-xml \
  --context examples/data/measurements/context.json --date 2026-12-18 \
  examples/data/measurements/composition.json > "$work/reverse.json"
python3 scripts/data.py export --case measurements --from composition --to response-xml \
  --context examples/data/measurements/context.json --date 2026-12-18 \
  --result "$work/reverse.json" examples/data/measurements/composition.json > "$work/returned.xml"
cmp "$work/returned.xml" examples/data/measurements/response.xml
```

Use the coordinator for conversion. The standalone Python functions `to_xml(data: bytes) -> bytes` and `from_xml(data: bytes) -> bytes` only change the representation. They return UTF-8 and raise `ValueError` on refusal. The [Java response reader](../../core/src/main/java/org/openehr/bridge/ResponseData.java) and [mapping plan](../../core/src/main/java/org/openehr/bridge/DataPlan.java) separately check the pinned form, subject, time, item identities, expected types and units. Wire conversion alone cannot establish these facts.

## What survives

- The root element represents `resourceType`. All elements use `http://hl7.org/fhir`. Children follow R4 order with one `value` attribute per primitive. A group repeats as sibling `item` elements. Multiple answers repeat as sibling `answer` elements inside their question. Order and parent scope survive both directions.
- Each answer carries exactly one of `valueBoolean`, `valueInteger`, `valueString` or `valueQuantity`. The adapter distinguishes `false` from `0`. It preserves signed 32-bit integers and plain decimal tokens with up to 12 significant digits and four decimal places. Both directions refuse negative zero, exponent notation and quoted JSON numbers. Quantity requires the UCUM system and matching unit and code.
- An optional item stays absent when omitted. Empty collections, placeholder items, explicit nulls, answer subitems, extensions, primitive metadata and unknown fields are refused. Optional `item.text` survives the wire conversion. The full clinical conversion can omit validated labels as described in the [response rules](instance-response.md).
- XML prefixes, declaration, indentation, character-reference spelling and JSON object key order can change. The bridge provides no byte reconstruction of arbitrary input. Literal tabs and line breaks in attributes would normalize to spaces in XML. Use numeric character references such as `&#10;` for line breaks.

The [shared answer checks](../../core/src/main/java/org/openehr/bridge/AnswerLedger.java) apply tighter limits during conversion. The measurements contract admits a step count from 0 to 2,147,483,647 and a strictly positive height in centimetres. Text answers must satisfy the bridge text rules, fit within 4,096 UTF-16 code units and contain no carriage return.

## Input limits and verification

The wire adapter limits input and output to **1 MiB** each, with at most 4,096 XML elements and 20 levels including the root. Each string is limited to 65,536 UTF-8 bytes. The [CLI](../../scripts/data.py) limits each submitted and exported resource to **256 KiB**. The [Java engine](../../core/src/main/java/org/openehr/bridge/ClinicalData.java) also applies this limit to the JSON representation.

The adapter accepts XML 1.0 in UTF-8. It refuses DTDs, entity declarations, comments, processing instructions, CDATA, unexpected attributes, non-whitespace element text and foreign elements including XInclude. The parser disables DTD loading, entity resolution, network access and recovery. No canonical, subject reference or coding system triggers a lookup. Use a protected checkout and synthetic data only.

Use CPython 3.12 with the [pinned lxml wheel](../../scripts/schema-requirements.txt) and JDK 21. Initial acquisition is separate from conversion. Set `POC_CACHE` to a private directory for the [pinned validator](../../scripts/hl7-validator.lock.json), or use the default `.cache/hl7`.

```sh
python3 -m pip install --only-binary=:all: --require-hashes -r scripts/schema-requirements.txt
python3 scripts/core.py --fetch classpath > /dev/null
python3 scripts/validate-questionnaires.py --fetch-only
```

Run the following offline checks after acquisition.

```sh
python3 validation/instances/xml/test_adapter.py -v
python3 validation/instances/xml/validate.py
```

On 2026-12-18 the [ten adapter tests](../../validation/instances/xml/test_adapter.py) passed, including 1,000 seeded string round trips. The [independent readback](../../validation/instances/xml/validate.py) verified the SHA-256 of the HL7 Validator 7.0.10 JAR and used its [R4 parser](../../validation/instances/xml/ReadResponse.java) to read both XML files and write JSON. Both matched the original JSON including numeric tokens and array order. An unknown element triggered the expected refusal. The [separate HL7 validation run](../research/instance-fhir-validation.md) checked both XML resources against their local Questionnaires. Missing narratives and unverified Quantity terminology remain warnings. The checks establish neither clinical equivalence nor SDC conformance.

The evidence comes from the published R4 [XML](https://hl7.org/fhir/R4/xml.html), [JSON](https://hl7.org/fhir/R4/json.html), [QuestionnaireResponse](https://hl7.org/fhir/R4/questionnaireresponse-definitions.html) and [datatype](https://hl7.org/fhir/R4/datatypes.html) specifications. Version 4.0.1 was published 2019-10-30 and retrieved 2026-12-18. See the [source register](../research/evidence/fhir-sources.csv) for hashes. The adapter also follows the element order in the QuestionnaireResponse, Reference and Quantity StructureDefinitions in the checksum-locked `hl7.fhir.r4.core#4.0.1` package.
