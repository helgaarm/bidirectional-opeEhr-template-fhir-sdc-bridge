# Extracting a patient report into two R4 resources

The [synthetic request](../../examples/sdc/statements/request.json) pairs one experimental Questionnaire with one completed QuestionnaireResponse. The [expected Bundle](../../examples/sdc/statements/resource.json) previews a MedicationStatement and an **unconfirmed, patient-reported Condition**. These are two independent assertions. Nothing links the reported problem to the medication as a cause or indication.

**Keep the Bundle offline.** It contains two actionable transaction requests. The [extractor](../../core/src/main/java/org/openehr/bridge/SdcStatements.java) never resolves a reference, reads a clinical record, transmits a request or writes a record. A reviewer must check the meaning of each assertion and the unresolved references. This example has no clinical approval.

## Local review

Use the repository's Java 21 setup and locked classpath. From the repository root, keep the compact result intact for replay.

```sh
request=examples/sdc/statements/request.json
result=$(mktemp)
python3 scripts/core.py sdc statements "$request" 2026-12-18 > "$result"
python3 scripts/core.py sdc-verify statements "$request" 2026-12-18 "$result"
python3 scripts/core.py sdc-explain statements "$request" 2026-12-18 "$result"
python3 scripts/core.py sdc-export statements "$request" 2026-12-18 "$result"
```

The exported JSON matches the expected Bundle when parsed. The review envelope retains evidence that a standalone export lacks. A caller must check the process exit status. Replacing the verification answer with `confirmed` returns a blocked result with code `STATEMENT_CODING` and no Bundle. Changing the form to add that answer option also fails because the form is pinned.

## Version and scope

The request accepts exactly `sdcVersion`, `questionnaire`, `response` and `context`. The version is **SDC 4.0.0 on FHIR R4 4.0.1**. The form carries `artifact-versionAlgorithm` with `semver`. The response must reference `https://example.org/fhir/Questionnaire/synthetic-statements|1.0.0`. The form's SHA-256 is `452dd1e89c44e3b658e3a9036eec40d6976797847748eae8a6c93beb397c3e80` over compact Jackson JSON with object keys sorted recursively and array order retained. This locks the extension parts, options, wording, item types, cardinalities and order. Changes require a separately reviewed agreement.

Each of the two required groups has one `definitionExtract` naming the base StructureDefinition. Each child item's `definition` uses that same canonical, a `#` and the element path below. The STU 4 guide permits continuing into a datatype such as `CodeableConcept.text` and resolving a choice from the answer's type. The extractor dispatches on the scoped element ID. It checks link IDs and text against the form to reject a changed response.

| R4 element path after the fragment separator | Required response value | Extracted value and limit |
|---|---|---|
| `MedicationStatement.medication[x]` | `valueReference` | `medicationReference` carries the exact relative synthetic Medication reference. Its existence and contents are unverified. |
| `MedicationStatement.status` | `valueCoding` | The complete Coding must match one option. Only its code, `active`, `stopped` or `unknown`, fits the primitive R4 status. Retain the source for system and version. |
| `MedicationStatement.effective[x]` | `valueDateTime` | `effectiveDateTime` carries the reported time of use. |
| `Condition.code.text` | `valueString` | Preserve a nonblank, single-line problem description of up to 256 UTF-16 code units. No diagnosis coding or category is generated. |
| `Condition.verificationStatus.coding` | `valueCoding` | Copy the explicit `unconfirmed` answer as the sole Coding. Omission, confirmation or another code blocks both creates. |
| `Condition.clinicalStatus.coding` | `valueCoding` | Copy the explicit `active` or `inactive` Coding. Clinical status is distinct from verification. |
| `Condition.onset[x]` | `valueDateTime` | `onsetDateTime` carries the reported onset. |

Each child requires exactly one answer. Missing or repeated groups, extra answers, wrong choice types, unknown fields, primitive metadata, unreviewed extensions and modifier extensions block the entire extraction. The only extensions accepted are those in the locked Questionnaire. No external mapping, arbitrary FHIRPath, launch context, template, sliced profile or update instruction is processed.

For this local agreement, the [answer text check](../../core/src/main/java/org/openehr/bridge/AnswerLedger.java) refuses a problem description made only of spaces, combining marks or blank fillers such as U+2800. Unicode format characters, including directional overrides and joiners, also block extraction. The single-line rule excludes tabs, control characters and Unicode line and paragraph separators. A refusal returns `STATEMENT_TEXT` without a Bundle. Accepted text retains its exact characters, including combining marks. These restrictions suit the fixed synthetic example. They can exclude legitimate writing in other scripts and do not establish that a description makes clinical sense.

## Source, time and provenance

Two `definitionExtractValue` extensions per group supply the references. Only the following exact `text/fhirpath` selectors are implemented, by direct lookup in the root response.

| Selector | MedicationStatement | Condition |
|---|---|---|
| `%resource.subject` | `subject` | `subject` |
| `%resource.source` | `informationSource` | `asserter` |

The supplied `context` must match the response's subject, source, author, authored time, ID and `meta.versionId` exactly. Subject and source must name the same synthetic Patient. The author must separately name a synthetic Practitioner. This establishes internal consistency only. No identity or source authenticity is verified. References use a relative resource type and an ID beginning with `synthetic-`, followed by 1–54 ASCII letters, digits or hyphens. The response ID uses the same pattern, and the version ID is a positive decimal string of up to 16 digits without leading zeros.

Use full dates and clock times including seconds, an optional 1–9 fractional digits and an explicit offset or `Z`. Unknown offset `-00:00`, offsets beyond 14 hours, invalid calendar dates and event times later than the response's authored instant fail. The original lexical precision and offsets survive. Authored time and the run date never supply a clinical event time. The author and authored time remain in the source. They do not imply verification, an assertion timestamp or a diagnosis date.

The result records sorted fingerprints of form, response and context under `metadata`, along with pointers to the response ID, version, author and authored time. Its eleven trace rows cover seven answers and four references. Resolve `definitionPointer` and `sourcePointer` against the request and `targetPointer` against the Bundle. Each selected source value equals its target. The medication status pointer selects only the code after checking the entire Coding. Retain the request and result together. These pointers and fingerprints provide local replay evidence, with no FHIR Provenance resource, attestation or digital signature.

Both Bundle entries omit resource IDs and use `POST` with the resource type as the relative URL. Each preview `fullUrl` uses a deterministic UUIDv8 from the first 128 bits of SHA-256 of the UTF-8 string `sdc-statements/1.0.0/{responseSha256}/{resourceType}`, with version and variant bits set. This reproducible local allocation is specific to the preview. Never use these names for deduplication, server identity or updates. Replaying a transaction on a server could create duplicates.

## Published evidence and checks

Checked on 2026-12-18 UTC against the published [STU 4 extraction rules](https://hl7.org/fhir/uv/sdc/STU4/en/extraction.html), [STU 4 archive](https://hl7.org/fhir/uv/sdc/STU4/package.tgz), [STU 3 archive](https://hl7.org/fhir/uv/sdc/STU3/package.tgz) and [locked R4 core](../../scripts/hl7-validator.lock.json). The extraction page and both archive hashes match the [retrieval ledger](../research/evidence/fhir-sources.csv). STU 4's [definitionExtract](https://hl7.org/fhir/uv/sdc/STU4/en/StructureDefinition-sdc-questionnaire-definitionExtract.html) and [definitionExtractValue](https://hl7.org/fhir/uv/sdc/STU4/en/StructureDefinition-sdc-questionnaire-definitionExtractValue.html) are draft extensions. The STU 3.0.0 package uses `itemExtractionContext`, retired in STU 4. The [Java tests](../../core/src/test/java/org/openehr/bridge/SdcStatementTests.java) reject that substitution and release selector, altered instructions, unsafe references, reordered or incomplete items, invalid timing and unreviewed codes. They also compare the expected resources, every trace path and deterministic replay.

The exact option systems and versions come from `hl7.fhir.r4.core#4.0.1` for [MedicationStatement](https://hl7.org/fhir/R4/medicationstatement.html) and [Condition](https://hl7.org/fhir/R4/condition.html). The core CodeSystems `medication-statement-status`, `condition-ver-status` and `condition-clinical` each declare version `4.0.1`. The [separate validation run](../../validation/sdc/fhir/) also loads `hl7.terminology.r4#6.2.0`, with default versions `2.0.1` for verification and `3.0.0` for clinical status. This produces version mismatch warnings for the two Condition codings. The agreement keeps the explicit R4 source versions and checks exact option equality. It cannot establish current terminology membership or clinical correctness.

The [validator evidence](../../validation/sdc/fhir/evidence.json) records zero errors for the Questionnaire, response, transaction and both resources checked individually. HL7 Validator 7.0.10 reported six missing-narrative warnings across those five runs and the same two version warnings on the Condition both within the Bundle and separately. It also reported draft artifacts and unresolved relative references as information. The validator did not perform the extraction.

The forms assert no SDC profile. This subset implements one local preview. It makes no claim of general definition extraction, a conformant server-side `$extract` operation, reverse reconstruction or conversion to an openEHR clinical entry.
