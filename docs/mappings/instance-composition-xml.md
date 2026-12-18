# Canonical XML for the two synthetic compositions

The bridge reads and writes a restricted openEHR XML representation of the [RM 1.1.0 composition profile](instance-composition.md). Both [medicines](../../examples/data/medicines/composition.xml) and [measurements](../../examples/data/measurements/composition.xml) passed the published v1 composition schema and the EHRbase SDK 2.37.0 XML reader with RM checks enabled. The measurements round trip retained the zero step count, the order of notes in each reading and the exact `171.20` magnitude with precision 2.

The CLI uses the same Questionnaire, draft OPT, test mapping and explicit context as the JSON conversion. For example, convert the measurements XML into an R4 response after preparing the local caches.

```sh
python3 scripts/data.py convert --case measurements --from composition-xml --to response \
  --context examples/data/measurements/context.json --date 2026-12-18 \
  examples/data/measurements/composition.xml
```

For the other direction use `--from response --to composition-xml` with [response.json](../../examples/data/measurements/response.json). The result envelope carries XML as a UTF-8 string in `resource`. The wire digests refer to the input and output bytes. Answer pointers refer to the JSON representations. Replaying the conversion checks the complete envelope. The caller still needs the clinical context to supply subject reference and response authored time when reconstructing a response.

## Representation and guards

| Canonical JSON | Restricted XML |
| --- | --- |
| COMPOSITION with one EVALUATION | `composition` in the default namespace `http://schemas.openehr.org/v1`, with one `content` child bearing `xsi:type="EVALUATION"` |
| `archetype_node_id` on a LOCATABLE | Unqualified attribute on the corresponding element |
| `_type` | `xsi:type` for polymorphic composer, subject, content, data, items and ELEMENT values. Other types follow from the declared field. |
| Ordered `items` arrays | Consecutive `items` elements within each ITEM_TREE or CLUSTER, in the original order |
| DV_BOOLEAN, DV_TEXT and DV_COUNT | Lowercase `true` or `false`, nonblank Unicode text and nonnegative 32-bit signed integer magnitudes |
| DV_QUANTITY | Positive plain decimal magnitude, `cm` and explicit integer precision. At most 12 significant digits and four decimal places. |

The [adapter](../../validation/instances/rmxml/adapter.py) accepts the two fixed template and archetype ID pairs only. It requires the default namespace and the `xsi` binding for XML Schema Instance. It bounds input and output to 256 KiB, the XML tree to 16 levels and 4,096 elements, node text to 4,096 characters and node IDs to 128 characters. It rejects DTDs, entity declarations, comments, CDATA, processing instructions, alternate encodings, unknown fields and schema hints. Normal XML escapes such as `&amp;` work. Network and entity resolution are disabled. Schema includes resolve only to four verified in-memory byte strings.

The [SDK reader](../../validation/instances/rmxml/ReadComposition.java) receives a fresh serialization of the restricted, schema-valid tree through a private pipe. It checks the decoded RM object and returns canonical JSON. The adapter restores the five concrete type discriminators that the SDK omits and uses the explicit precision to restore any lost trailing zeroes only when no rounding occurs. It preserves an explicit `+00:00` if the SDK returns the same timestamp ending in `Z`. Every XML element, attribute, ordered child and scalar must match a re-encoding of the result. Export also requires exact JSON equality after normalizing object key order and whitespace. Formatting, entity spelling and XML declarations are outside this comparison.

The XSD permits a wider domain, including double precision magnitudes, optional precision and other clinical content. The centimetre restriction comes from the [measurement mapping](../../examples/data/measurements/mapping.json). The Java bridge still checks context, item identity, occurrence order and the selected plan. RM checks alone cannot establish template or clinical equivalence. The [separate validation report](../research/instance-openehr-validation.md) covers OPT and SDK Web Template checks on the two saved compositions.

## Why the adapter writes XML itself

In a direct trial, the SDK's `RMDataFormat.canonicalXML().marshal` produced an unqualified `composition` root for both examples. Both failed the published XSD. Setting the namespace alone exposed additional Java properties such as `qualifiedRmEntity` within `archetype_id`, which also failed. The bridge emits only the declared fields in XSD order. It uses the SDK to independently read the result and refuses data it cannot reproduce. This is a local interoperability check. No repository import, persistence or clinical approval was tested.

## Reproduce

Use Python 3.12, JDK 21, curl and [pinned lxml](../../scripts/schema-requirements.txt). Choose a private `COMPARISON_CACHE` outside the checkout. The first two commands acquire and verify dependencies without instance data. The last runs offline.

```sh
python3 validation/instances/openehr/validate.py --fetch-only
python3 validation/instances/rmxml/check.py --fetch-only
python3 validation/instances/rmxml/check.py
```

The [check](../../validation/instances/rmxml/check.py) regenerates both XML files and compares the full decoded JSON including decimal scale. An edited second note in the first reading exercises Unicode, XML escapes, parent scope and the explicit UTC offset. Of 27 refusal controls, 24 XML mutations and two JSON mutations are blocked before SDK entry. One simulated SDK readback alteration must fail the final comparison. The XML cases include an inert external entity reference and excessive depth and size. A separate pass of the XSD alone rejects a duplicate precision field and a fractional count. It accepts eight other tested mutations, including an extra location, changed units and missing precision.

The published [ITS-REST 1.1.0 representation rules](https://specifications.openehr.org/releases/ITS-REST/Release-1.1.0/overview.html) and [RM 1.1.0](https://specifications.openehr.org/releases/RM/Release-1.1.0) are recorded in the [source register](../research/evidence/openehr-sources.tsv). The XML syntax tested here uses [ITS-XML 1.0.2 Composition.xsd](https://specifications.openehr.org/releases/ITS-XML/Release-1.0.2/components/ALL/Composition.xsd) and its includes. All four files were verified against the published release on 2026-12-18 UTC. The [additional hashes](../../validation/instances/rmxml/schemas.lock.json) cover Composition, Content and Structure. BaseTypes uses the [existing lock](../../comparison/fixtures/sources.lock.json). These are separate versioned components. This check makes no claim for later XML schema families. No schemas or SDK binaries are redistributed.
