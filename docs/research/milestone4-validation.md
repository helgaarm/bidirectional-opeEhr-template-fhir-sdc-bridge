# Milestone 4 · What survived model conversion

**All 16 generated and returned forms passed the selected HL7 base checks with 35 warnings. Each of the three round trips lost a versioned item code.** These results from 2026-12-18 apply to the [listed fixtures](../../formats/check_outputs.py) and pinned tooling. Every target remains a draft. None establishes clinical equivalence.

## Direct XML readback

The experiment started from three independently authored Questionnaires. Reverse conversion produced one generic OPT XML v1 draft per intake. The new forward reader consumed **only XML bytes** and projected to the original FHIR release. The comparator then joined the reverse manifest to the forward manifest by exact clinical path. It compared text, type, required, repeats and code on aligned items. Absent Booleans count as false. It also counted new group wrappers and changed identifiers. No original labels, codes, constraints or link IDs were supplied to the forward reader. Review the [digests and differences](../../formats/validation/evidence/readback.json).

| Source and returned form | Aligned | Required or repeat changes | Type and coding differences |
|---|---:|---:|---|
| [Medicines R4](../../examples/reverse/inputs/medication-intake.json) → [R4](../../examples/formats/generated/returned-r4.json) | 6 of 6 | 0 | `medication-name` changed from string to text. `current-use` lost its code. |
| [Appointment R4B](../../examples/formats/fhir/intake-r4b.json) → [R4B](../../examples/formats/generated/returned-r4b.json) | 3 of 3 | 0 | `interpreter` lost its code. |
| [Appointment R5](../../examples/formats/fhir/intake-r5.json) → [R5](../../examples/formats/generated/returned-r5.json) | 3 of 3 | 0 | `interpreter` lost its code. |

Each returned form has two additional groups for COMPOSITION and EVALUATION, new link IDs and unchanged text on aligned items. The [earlier Web Template path](roundtrip-results.md) made two answers optional on the R4 medicines example. Reading object constraints directly avoids that change on this input. Equal flags alone do not establish equal missingness behaviour. In particular, a required question inside an optional group depends on whether that group is present. No submitted data, terminology expansion, behaviour or presentation engine was tested here.

## Independent HL7 results

[HL7 Validator CLI 7.0.10](fhir-versions-validation.md) ran with remote HTTP and terminology disabled, example URLs enabled and separate release caches. The [projection inventory](../../formats/validation/evidence/projections.json) records 13 original drafts. The three readbacks above bring the total to 16. Each validated byte hash must match its saved form. Each run also checked five release controls. Expected errors on controls are excluded from the table.

| Evidence | Drafts plus readbacks | Errors | Warnings | Information |
|---|---:|---:|---:|---:|
| [R4 4.0.1](../../formats/validation/evidence/projected-r4.json) | 8 + 1 | 0 | 20 | 8 |
| [R4B 4.3.0](../../formats/validation/evidence/projected-r4b.json) | 2 + 1 | 0 | 9 | 4 |
| [R5 5.0.0](../../formats/validation/evidence/projected-r5.json) | 3 + 1 | 0 | 6 | 8 |

Twelve warnings concern absent narratives, 19 concern offline terminology checks and four flag local answer codes with no FHIR system. The last four correspond to two coded options in each of the [R4](../../examples/formats/generated/coded.json) and [R5](../../examples/formats/generated/coded-r5.json) projections. A source-local `at` identifier needs its archetype scope. No equivalent URI has been established. Keep these answers under review. Adding an arbitrary system would change the meaning.

Separately, [eight input checks](fhir-versions-validation.md) had zero errors, 12 warnings and seven information messages. Seven distinct inputs were used. One ran under both R4 SDC selections. All 39 controls across the seven runs matched expectations, including differences in coding and empty groups between releases. The R4 SDC runs loaded three selected definitions per release. No full IG validation took place.

### Why the optional upper bound stays outside the form

Initially the multilingual ADL2 example emitted `questionnaire-maxOccurs=2` on its optional repeating note. All three releases returned `Profile_EXT_Not_Here`. Removing title translations left the error. Removing the extension resolved it. Making the note mandatory also resolved it but contradicted the source.

The [R4 core definition](https://hl7.org/fhir/R4/extension-questionnaire-maxoccurs.html) and R4B core archive allow a repeating item in the extension context. The pinned [R4](https://packages.fhir.org/hl7.fhir.uv.extensions.r4/5.2.0) and [R5](https://packages.fhir.org/hl7.fhir.uv.extensions.r5/5.2.0) extension packages impose a different context invariant on `questionnaire-maxOccurs`. For an ordinary Boolean primitive they require `required=true`. The separate [locks](../../formats/validation/packages.lock.json) and [base lock](../../scripts/hl7-validator.lock.json) identify the precise packages used. This is a limitation of the tested dependency set. Other validators and package versions may differ.

The [writer](../../core/src/main/java/org/openehr/bridge/DefinitionQuestionnaire.java) now leaves the note optional and repeating. The graph keeps 0..2 and `OPTIONAL_FINITE_MAXIMUM_METADATA_ONLY` records the missing enforcement. The [positive fixture](../../examples/formats/generated/finite.json) emits both bounds for a required 2..4 group. The [negative control](../../formats/validation/validate.py) requires the exact error on an optional item at `Questionnaire.item[0]`. Validation does not prove that a renderer honours either extension.

### One medication entry in two syntaxes

The same synthetic medicines entry from Milestone 3 contains an unrestricted dose quantity and a count. An initial check found that the XML reader excluded the dose, while an ADL projection presented a quantity without a unit list. Both versions passed base FHIR validation. The projection policy now requires explicit units on all input paths. The [OPT projection](../../examples/formats/generated/medicines-opt.json) and [ADL projection](../../examples/formats/generated/medicines-adl.json) both keep the quantity as metadata and offer only the name and count questions. The count receives a narrower integer domain warning. These two partial forms test source consistency. They are excluded from the three full-intake comparisons above.

## Independent openEHR evidence

- [OPT XML](../mappings/opt-import.md) passed the separate pinned XSD and XMLBeans checks for the admitted examples. Six reader tests covered published and synthetic input, including malformed variants and three previous draft imports. The public temperature model yielded 32 constraint objects, 25 reader exclusions and two collapsed storage wrappers. Five nodes contributed to four items. Neither the public model nor its projected form is distributed or counted in the 16 HL7 checks.
- [ADL](../mappings/adl-import.md) passed 287 reader checks. Ehrtslib agreed on 40 objects and 35 labels across five files. ADL 1.4 required parser normalization and RM validation of a converted copy. The experimental operational text produced a component warning. No general OPT2 compilation or independent component validation has been established.
- [OET](../mappings/oet-import.md) passed ten tests including independent JDK schema checks. Four other editor samples were incompatible with this schema. A matching ADL dependency permits one guarded entry narrowing. Full authoring semantics lack independent confirmation.
- [R4B and R5 OPT drafts](fhir-versions-validation.md) passed replay, XSD, XMLBeans and EHRbase SDK projection. The independent SDK check on these two drafts covers root identity and template ID. It cannot certify each field.

## Reproduce

Complete the [setup and comparison fixture acquisition](../tutorials/milestone4-formats.md) first. Node 24 and GNU tar are needed for the second ADL parser. Acquisition needs network access. Use only protected temporary caches. The [workflow](../../.github/workflows/formats.yml) reproduces the stages including exact comparisons of the source validator records and SDC inventory.

```sh
npm ci --prefix contracts/typescript --ignore-scripts --no-audit --no-fund
bash comparison/typescript/prepare.sh
python3 formats/validation/validate.py --fetch-only

python3 scripts/core.py test
python3 formats/opt/test_reader.py -v
python3 formats/oet/test_reader.py --cache "$COMPARISON_CACHE" -v
python3 formats/adl/check.py --independent
python3 -m unittest formats.sdc.test_reader
python3 formats/validation/test_runner.py -v
python3 formats/test_projection.py -v
python3 formats/check_outputs.py
python3 formats/check_outputs.py --hl7
```

The final two commands regenerate comparison data in memory and compare to the checked-in bytes. Use `--write` only when deliberately updating reviewed expectations. The separate [input validation guide](fhir-versions-validation.md) includes the two reverse OPT checks. All time, heap and local acquisition guards remain experimental.
