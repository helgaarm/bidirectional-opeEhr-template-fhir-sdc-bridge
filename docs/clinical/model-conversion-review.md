# Where a model conversion can change the question

**Engineering review · 2026-12-19 · synthetic definitions only.** Three pairs of source definitions with different meanings produced byte-identical Questionnaires after compact JSON serialization. A fourth changed the polarity of a Boolean without changing its identifier. Keep these forms out of clinical use. No independent clinical sign-off, terminology validation or permission to transfer answers follows from these tests.

## Forward conversion

The [six controls](../../validation/semantic/test_model_conversion.py) compare the source, canonical model, emitted resource and reported losses separately. The first three controls require different canonical digests, identical target bytes, `status=review` and semantic coverage `not-assessed`. These observations concern the tested extended projections only.

| Source change | What survives | Decision for a reviewer |
|---|---|---|
| [Web Template 2.3](../../examples/conversion/measurements.json) changes the unit symbol and label from `mg` to `g`. | Both canonical quantities retain their own symbol and the exact interval `[-0.0100, 1.000000000000000001)`. The same R4 draft reports `QUANTITY_CONSTRAINTS_NOT_EXPORTED`. | Withhold numeric transfer. Require the measured property, unit system and code, precision, bounds and endpoint inclusivity for each unit. The example supplies no authority to infer UCUM or rescale a value. |
| [OET 1.0.1](../../formats/oet/inspection.oet) uses the same `openEHR-EHR-EVALUATION.inspection.v0`. Only the [ADL 1.4 dependency](../../formats/adl/inspection.adl) changes the seal check from before transport to after transport. | The canonical description changes at `/data[at0001]/items[at0002]` with the same narrowed 1..1 occurrence. R4B cannot distinguish the two drafts here. Replaying the first receipt with the second dependency fails. | Bind the exact dependency bytes. Establish the event and timing independently before assigning an answer to that occurrence. |
| The synthetic [OPT XML v1 fixture generator](../../scripts/comparison-fixtures.py) gives `06-codes` option A the description “Only before service” or “Only after service”. | The source XML retains the description. Both R5 items use `coding` and `optionsOnly`, with `code=at0005`, `display=Option A` and no system. The canonical answer names `openEHR-EHR-OBSERVATION.bridge_sample.v1`. The report flags `LOCAL_ANSWER_SCOPE_IN_MANIFEST`. | Keep this answer local to the exact archetype, path, language and definition. Withhold standalone exchange or substitution by another `at0005`. |
| [ADL 2.0.6, RM 1.1.0](../../formats/adl/inspection.adls) changes Bokmål “Forseglingen er intakt” to “Forseglingen er ikke intakt” while leaving the description unchanged. | The R4B item keeps its `linkId` and Boolean type. Only its displayed text changes. A true answer now affirms the opposite proposition. | Require bilingual review against the original question, description and yes/no meanings. Withhold both direct reuse and automatic inversion of answers. |

## Reverse conversion and coding

In the [R4B](../../examples/formats/fhir/choices-r4b.json) and [R5](../../examples/formats/fhir/choices-r5.json) examples, assign both options the code `phone` in the same visit system at version `1.2.0`. The displays still say “In person” and “By phone”. The previous importer exposed both as canonical answers even though the storage writer withheld the coded question. A receiver storing that coding alone could never recover which label the respondent chose.

The [importer](../../core/src/main/java/org/openehr/bridge/FhirR4Importer.java) now checks each item's question codes and coded answer options as separate lists in R4, R4B and R5. Repeating the exact system, version and code raises `Q_DUPLICATE_CODING` at the source list, here `source` → `/item/0/answerOption`. The list stays in the original item evidence. The reader withholds it from canonical concepts or options and excludes the affected branch. These examples return no OPT. Elsewhere, unaffected siblings can still project.

Two absent versions compare alike. A different display or `userSelected` flag cannot create a new code. Distinct supplied versions or systems avoid this particular collision check, which performs no terminology lookup or case repair. **R4 answer options remain metadata only**, including collision-free lists. R4B and R5 imported options remain unresolved. A question concept cannot establish an answer binding.

The [three Questionnaire → OPT → Questionnaire comparisons](../../formats/validation/evidence/readback.json) also show coding loss without collisions. In R4, six items align but the question code `current-use` disappears and `medication-name` changes from `string` to `text`. In R4B and R5, three items align in each and the question code `needs-interpreter` disappears. All three returned forms add two groups and replace every link ID. Keep the original question identity, version and code alongside any comparison. Never attach an earlier response to the returned form by label or position.

## A strong match can omit essential context

Add the prefix “Before cleaning” and the coding display “Has the equipment been checked AFTER cleaning?” to the first [equipment question](../../mappings/openehr/reuse-demo-questionnaire.json) without editing the prompt. The generic R4 reverse draft still projects three of three items. The OPT omits both qualifiers, while `Q_PREFIX_METADATA_ONLY`, `CODES_NOT_BOUND_IN_OPT` and the retained item identify the gap. Withhold this draft from use.

Previously a matching [catalogue](../../examples/semantic/catalog.json) alias and a direct [draft R4 ConceptMap](../../examples/semantic/concept-map.json) claim could produce an eligible proposal with lexical score 100 despite that conflict. The claim runs from `https://example.org/bridge/CodeSystem/bridge-review`, version `v1`, code `at0002`, to `https://example.org/bridge/CodeSystem/equipment`, version `1.0.0`, code `inspected`. A local archetype node named `at0002` supplies no such assertion.

The [discovery](../mappings/semantic-index.md) and [reuse](../mappings/archetype-reuse.md) selectors cannot account for these fields. Any item or group prefix, or any question coding display differing from exact item text, now blocks the whole source with `UNSUPPORTED_SOURCE_CONTEXT`. Look in document `questionnaire` for `UNACCOUNTED_ITEM_PREFIX` at `/item/0/item/0/prefix` and `UNACCOUNTED_CODING_DISPLAY` at `/item/0/item/0/code/0/display`. All four pairs retain their evidence and scores. None can enter a decision request, optional advice or a manually refreshed reuse plan.

This conservative rule also withholds harmless numbering, punctuation differences and legitimate terminology synonyms. Preserve them for review. The check cannot understand negation, timing or subject in the remaining wording. [Case G8](review.md) demonstrates a residual subject error. An exact display match still needs review.

Only complete versioned identities or a single applicable, unconditional source-to-target `equal` or `equivalent` claim can support an untrusted proposal. Check the [scoped evidence](../mappings/semantic-terminology.md) for competing assertions, dependencies, products, negative or broader relations and wrong versions. Never reverse or chain the map or apply it to answers. The [decision workflow](../mappings/semantic-review.md) replays discovery and checks separately pinned decisions. Review the entire target path, ancestor occurrences, value domain, language and context under the [independent procedure](review.md#proposed-acceptance-criteria-and-record).

## Evidence and reproduction

On 2026-12-19 all six controls passed. The [release tests](../../core/src/test/java/org/openehr/bridge/VersionedFhirTests.java) also cover absent versions and distinct systems and versions. [Discovery](../../core/src/test/java/org/openehr/bridge/SemanticBridgeTests.java) and [reuse](../../core/src/test/java/org/openehr/bridge/ArchetypeReuseTests.java) test the guards separately. Use JDK 21, Python 3.12 and the [offline format setup](../tutorials/milestone4-formats.md) with `BRIDGE_M2` and `COMPARISON_CACHE` set. From the repository root run

```sh
python3 -IB scripts/core.py test
python3 -IB validation/semantic/test_model_conversion.py -v
python3 -B validation/semantic/test_workflow.py -v
python3 -IB scripts/check-reverse.py -v
python3 -IB formats/check_outputs.py
```

The duplicate and qualifier rules are local safety decisions. The published definitions distinguish presentation, coding and directional assertions. On 2026-12-19 the cached core package digests matched the [R4 lock](../../scripts/hl7-validator.lock.json) and [R4B and R5 locks](../../formats/validation/packages.lock.json). The review used the packaged Questionnaire and Coding definitions and R4 ConceptMap definition. The [separate HL7 validation record](../research/semantic-fhir-validation.md) covers its own fixtures.

- HL7 [R4 4.0.1 Questionnaire](https://hl7.org/fhir/R4/questionnaire-definitions.html#Questionnaire.item.prefix), [Coding](https://hl7.org/fhir/R4/datatypes.html#Coding), [ConceptMap](https://hl7.org/fhir/R4/conceptmap-definitions.html#ConceptMap.group.element.target.equivalence), [R4B 4.3.0 Questionnaire](https://hl7.org/fhir/R4B/questionnaire-definitions.html) and [R5 5.0.0 Questionnaire](https://hl7.org/fhir/R5/questionnaire-definitions.html). See the [FHIR retrieval record](../research/evidence/fhir-sources.csv).
- openEHR AM 2.3.0 [identification](https://specifications.openehr.org/releases/AM/Release-2.3.0/Identification.html), [ADL 1.4](https://specifications.openehr.org/releases/AM/Release-2.3.0/ADL1.4.html) and [ADL 2](https://specifications.openehr.org/releases/AM/Release-2.3.0/ADL2.html), [RM 1.1.0 data types](https://specifications.openehr.org/releases/RM/Release-1.1.0/data_types.html) and [OET 1.0.1 schema](https://specifications.openehr.org/releases/ITS-XML/Release-2.0.0/components/OET/Release-1.0.1/CompositionTemplate.xsd). See the [2026-12-18 retrieval record](../research/evidence/openehr-sources.tsv) and separate [Web Template producer evidence](../mappings/web-template-r4.md).
