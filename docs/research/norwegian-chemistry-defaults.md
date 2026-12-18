# Clinical chemistry defaults 2 and 6

**Keep the Norwegian CKM template 1078.60.678, asset 2, blocked.** The discrepancy is already present in the public authoring and operational downloads of this draft. In each case the authoring template (OET) has one digit after a comma. The operational template (OPT) has the same digits joined together. **If that comma is decimal, the OPT magnitude is ten times larger.** The intended value, reason for the difference and intended use of each default remain unknown. The bridge applies none of the eight defaults and produces no chemistry Questionnaire.

This is a Norwegian CKM investigation, independent of Helsenorge. Checked on 18 December 2026 UTC. See the [redacted findings](../../validation/norway/chemistry-history.json), [request inventory](../../validation/norway/chemistry-sources.json), [original eight comparisons](norwegian-ckm.md#clinical-chemistry-safety-review) and [replay instructions](../../validation/norway/README.md#compare-the-two-chemistry-revisions).

## What changed between drafts

CKM identifies [asset 1](https://arketyper.no/ckm/rest/v1/templates/1078.60.678?asset-version=1) and [asset 2](https://arketyper.no/ckm/rest/v1/templates/1078.60.678?asset-version=2) as drafts with the same template UUID and root. The modification times on 16 February 2017 were 14:06:15 and 14:42:43 at UTC+01:00, 36 minutes 28 seconds apart. They give no compilation time. Asset 2 was the latest listed revision at retrieval.

The numbers below count OPT constraint attributes from one. Earlier OET ordinals count only rules with defaults. We matched paths before comparing positions. Each current differential has one exact definition match after applying all fixed names. Dropping those names leaves nine candidate result locations. These comparisons cannot identify a particular event or patient result.

| Asset 2 location | Earlier authoring evidence | Interpretation |
|---|---|---|
| **2** · `opt-94 → opt-95` · one fixed name | Earlier rule 2 has the same full selector. It specifies a different integer, with a quantity hint and no unit. It agrees with neither reading of the later digits. | High confidence in the definition match. No historical confirmation of a scale or unit. |
| **6** · `opt-194 → opt-195` · two fixed names | Earlier rule **4** shares the local path and named parent. A higher named group differs. Its comma token differs, and its constraint lists a unit whose spelling matches the later suffix, with precision 1. Earlier rule **6** has a proportion hint on another path. | The earlier unit and precision belong to a different context. Carrying them forward or joining by row number would misattribute evidence. |

**Control within the same group.** Current quantity 5 has a decimal point that survives unchanged in its OPT magnitude. It shares the enclosing OET group with 6 and has a different named result and unit. Only 2 and 6 among the five quantities use commas. Both refer to clones, as do unaffected defaults. All five suffixes match the corresponding OPT unit text. None supplies an explicit allowed-unit list, per-unit bounds or OPT default precision. Literal agreement alone cannot establish permitted units.

**Annotations.** The 21 ordered key/value pairs stayed the same across drafts. Selectors 1 and 12 changed. All 21 asset 2 annotations match its OPT, with none directly on either selected result element. Annotation 1 matched the parent of earlier 2. That match disappeared. Annotation 3 leaves a higher name unresolved. Annotation 14 matches the parent of earlier 4 and conflicts with an ancestor of later 6. These observations provide no authority to restore a prior value.

## Source and dependency checks

Using the public [CKM REST description](https://arketyper.no/ckm/rest/v1/openapi.json) (1.8.0), we captured 22 GET responses twice. Nineteen succeeded. The [earlier OPT](https://arketyper.no/ckm/rest/v1/templates/1078.60.678/opt?asset-version=1) returned HTTP 404. Both file-set URL requests returned HTTP 400. These results limit the comparison. They cannot establish whether another historical export exists.

- The current [OET](https://arketyper.no/ckm/rest/v1/templates/1078.60.678/oet?asset-version=2) and [OPT](https://arketyper.no/ckm/rest/v1/templates/1078.60.678/opt?asset-version=2) match the earlier [review pins](../../validation/norway/package-evidence.json). For each format the default request and requests with `Accept-Language` set to `nb-NO` and `en-US` returned identical bytes. These tests cover delivery only. They reveal no authoring or compilation locale.
- Both [earlier](https://arketyper.no/ckm/rest/v1/templates/1078.60.678/oet?asset-version=1) and later OETs fail the pinned OET 1.0.1 schema with an element-content error. Analysis uses literal XML only. The later OPT passes the [existing schema and SDK checks](../../validation/norway/validation.json). A valid number can still be clinically wrong.
- Each revision lists five dependencies, yielding six distinct ADL assets. The earlier [archive-only comparison](norwegian-ckm.md#clinical-chemistry-safety-review) found one matching declared digest. The version-specific lists for [asset 1](https://arketyper.no/ckm/rest/v1/templates/1078.60.678/required-archetypes?asset-version=1) and [asset 2](https://arketyper.no/ckm/rest/v1/templates/1078.60.678/required-archetypes?asset-version=2) resolve all five declared CAM digest strings in each draft. The bridge checked the file bytes independently with SHA-256. It did not recompute CAM.
- Four of five archetype identifiers agree for asset 1. Its OET and CKM list point to a root ending in `.v0`, while the [returned root ADL](https://arketyper.no/ckm/rest/v1/archetypes/1078.36.1533/adl?asset-version=1) declares `.v1`. All five agree for asset 2. Neither list supplies a versioned source for the specialization parent. A matching declared digest cannot close that gap.
- The shared [result archetype, asset 4](https://arketyper.no/ckm/rest/v1/archetypes/1078.36.895/adl?asset-version=4) leaves the value of the selected element unconstrained in the inspected declaration. It supplies no scale for the two numbers. This is a narrow check of one declaration, without flattening or proving the inherited domain.
- Archie 3.13.0 rejected the six original ADL files. With a single leading UTF-8 byte-order mark removed **only in a diagnostic copy**, all six parsed without warnings and matched the independent identifier and term-table checks. The bridge reader still refuses both views. The dependency responses lack individual subdomain evidence. We count these as dependencies only.

## Can number parsing reproduce this pattern?

Yes. We used **invented** tokens with one and two digits after a comma. The [offline probes](../../validation/norway/locale/check.py) checked 84 outcomes across 14 settings, including dotted, integer and trailing-text controls on Linux.

| Parser and settings | `7,3` | `7,35` | Consequence |
|---|---|---|---|
| Java 21 and .NET 10, `nb-NO`, grouping on or off | 7.3 | 7.35 | Decimal interpretation |
| Java and .NET, `en-US`, grouping on, also .NET invariant with grouping | 73 | 735 | Both parsers consume the whole token. Scale error depends on the number of fractional digits. |
| Java and .NET `en-US` and .NET invariant with grouping off, Java `BigDecimal(String)`, Node 24 `JSON.parse` | rejected | rejected | No locale inference |
| Node `Number` | NaN | NaN | Invalid number |
| Node `parseFloat` | 7 | 7 | Stops at the comma and also accepts numeric prefixes before stray text |

Java checked the final parse position. .NET used `decimal.TryParse` with `NumberStyles.Number`, toggling `AllowThousands`. A grouping-enabled parser is one plausible mechanism. Other explanations include separate edits or different generation inputs. The [openEHR tooling catalogue](https://developer.openehr.org/tooling/template-authoring/) and [Ocean product description](https://oceanhealthsystems.com/software/template-designer) give no build record for these downloads. Attribution to a particular tool, version or vendor would be speculative. Neither a blanket comma replacement nor dividing by ten is justified.

## What the standards establish

The [OET 1.0.1 schema](https://specifications.openehr.org/releases/ITS-XML/Release-2.0.0/components/OET/Release-1.0.1/CompositionTemplate.xsd) types `Rule/@default` as a string. The [operational schema](https://specifications.openehr.org/releases/ITS-XML/Release-1.0.2/components/ALL/Template.xsd) defines a typed `default_value`. In [BaseTypes.xsd](https://specifications.openehr.org/releases/ITS-XML/Release-1.0.2/components/ALL/BaseTypes.xsd), `DV_QUANTITY.magnitude` is an XML Schema double. The [W3C lexical rules](https://www.w3.org/TR/2004/REC-xmlschema-2-20041028/#double-lexical-representation) of 28 October 2004 allow a decimal point and exclude a grouping comma. Omitted [RM precision](https://github.com/openEHR/specifications-RM/blob/Release-1.1.0/docs/UML/classes/dv_quantity.adoc#L21-L27) supplies no implicit divisor. The [ADL 1.4 dADL rules](https://github.com/openEHR/specifications-AM/blob/Release-2.3.0/docs/ADL1.4/master04-dadl.adoc#L520-L529) govern a different syntax. See the [release register](evidence/openehr-sources.tsv) and [schema pins](../../comparison/fixtures/sources.lock.json). The later releases describe our validation context. They cannot establish the 2017 exporter behaviour.

The [synthetic schema experiment](../../validation/norway/locale/schema_probe.py) used lxml 6.1.1 with libxml2 2.14.6 and JDK 21 JAXP. Both agreed on all 12 documents. Four authoring strings passed, including arbitrary text. The two operational languages, `nb` and `en`, each accepted an integer and a dotted decimal and rejected a comma token and arbitrary text. These controls isolate the field syntax from the actual OET document failures.

## Evidence needed from the model steward

Before reconsidering conversion, obtain a versioned, reconciled OET and OPT or a documented decision on the exact two selectors. Verify the units, precision, permitted ranges, intended default behaviour, original export settings if available and complete dependency chain. Recheck the named group for 6 and distinguish example content from initial clinical data. The [other chemistry blockers](norwegian-ckm.md#clinical-chemistry-safety-review) still require independent clinical review.

**Suggested Bokmål request for review.** This text has not been sent.

> For malen 1078.60.678, versjon 2, ber vi om en avklaring av standardverdiene i posisjon 2 og 6 i OPT-filen. OET-filen bruker komma, mens OPT-filen har de samme sifrene uten komma. Hvilke tallverdier, enheter, intervaller og hvilken presisjon er tilsiktet? Er verdiene eksempler, eller skal de forhåndsutfylles? Bekreft også hvilken gruppe posisjon 6 tilhører. Vi ber om samsvarende versjoner av OET, OPT og tilhørende arketyper, og om mulig opplysninger om eksportverktøy, versjon og regionale innstillinger.
