# Family-history validation · 18 December 2026

This record covers the original ITEM_TREE fragment. See [whole-record validation](composition-validation.md) for the additional COMPOSITION and three-relative checks.

**The two blocked definitions now have a separate review route.** Both routes returned the original [0.3.0 model](../../examples/clinical-models/family-history.json) and [five occurrences](../../examples/clinical-samples/family-history.json) with all declared context. The earlier [refusals](scoped-validation.md) still reproduce. Only the explicit [alternative mapping](../mappings/explicit-absence.md) adds technical fields. These are synthetic engineering checks. No clinical interpretation, distribution or production use is approved.

## Evidence

The [replay](../../validation/authoring/verify_absence.py) builds an independent expectation for both manifests from the clinical source and actual native keys. It checks all 53 source properties on each projection, four structural bindings and two additional technical nodes. It compares every occurrence including false, the code triple and the relative without a child. Re-encoding a returned model and sample reproduced the same definition, manifest, data and context as the direct transfer in both directions. The [exact digests](../../validation/authoring/absence-evidence.json) distinguish file bytes from normalized declarations. Reproducible generation from these constrained pairs does not establish general semantic equivalence.

| Exact artefact | Independent checks | Limits |
|---|---|---|
| FHIR R4 4.0.1 Questionnaire | HL7 Validator 7.0.10, base and explicit SDC `sdc-questionnaire\|4.0.0` profile. No errors. One offline language warning in each pass. | No profile assertion, terminology service or rendering test. The missing-version-algorithm control fails the profile. |
| In-progress QuestionnaireResponse | HL7 Validator with the exact generated Questionnaire loaded and `-questionnaire required`. No errors. Offline language and missing narrative (`dom-6`) warnings. | Base R4 response against the linked definition. No SDC response profile or completion claim. Wrong questionnaire version, wrong answer type and missing required group content failed. |
| Unmanaged OPT XML v1 | ITS-XML 1.0.2, XMLBeans 3.1.0 and EHRbase SDK 2.37.0 Web Template 2.3 readback of six paths. | Removing the template ID failed both XML checks. Wider collection cardinality passed XSD and failed direct comparison. |
| ITEM_TREE XML | Published RM schemas, XMLBeans, SDK typed readback and Archie 3.13.0 RM checks. Zero RM violations on the example. | An empty CLUSTER failed XSD and XMLBeans. No COMPOSITION was created or checked against the full template. |

[Machine-readable standards results](../../validation/authoring/absence-standards.json) record the exact package and runtime hashes, issue paths and controls. The [independent harness](../../validation/authoring/validate_absence.py) checks the pinned files before passing any bytes to external libraries. It rebuilds expected item paths and branch choices from the original synthetic declarations without relying on the Java receipt.

## Why separate comparisons matter

The validators accepted **swapped relative states, two technical markers in the same occurrence and a false technical marker** as structurally valid response or RM content. A direct comparison caught all three in each format. Testing an ITEM_TREE against the RM alone does not apply the OPT cardinality. The bridge checks each parent separately and compares the returned sample with the pinned digest. Even after recalculating the native byte hash and context pin, a false marker fails `MARKER_MUST_BE_TRUE`. Replacing every trusted declaration and digest would constitute a new mapping. Trust in the reference store is separate from these checks.

The [Java tests](../../core/src/test/java/org/openehr/bridge/AbsenceTests.java) also exercise a distinct, more permissive laboratory definition. Missing collection, present collection with no child, empty field, each of two versions of the same reason code, typed true and typed false produced seven distinct native data files per format. The original source still refuses an empty field and a present collection with no child. Only the original four native files underwent the independent standards checks above.

## Standards and reproducibility

Reviewed against the [previous standards investigation](clinical-constraints.md), [openEHR evidence](evidence/openehr-sources.tsv), [ITS-XML release pins](../../comparison/fixtures/sources.lock.json) and [FHIR and SDC register](evidence/mapping-standards.tsv). The [R4 required-group rule](https://hl7.org/fhir/R4/questionnaire-definitions.html#Questionnaire.item.required) and [response item and answer structure](https://hl7.org/fhir/R4/questionnaireresponse-definitions.html#QuestionnaireResponse.item) motivate the nonempty repeat and explicit Boolean. [RM 1.1.0 CLUSTER and ELEMENT](https://specifications.openehr.org/releases/RM/Release-1.1.0/data_structures.html#_cluster_class) distinguish a collection of items from the value of each leaf. [AOM 1.4](https://specifications.openehr.org/releases/AM/Release-2.3.0/AOM1.4.html#_c_attribute_class) separates occurrences, attribute existence and aggregate cardinality. The exact state convention is a project mapping, with no inferred cross-terminology correspondence.

Use the [pinned dependencies](scoped-validation.md#reproduction) and the [reverse workflow](../../.github/workflows/reverse-validation.yml). For fresh acquisition select `scripts/prepare-xml-cache.py instances` in a new external cache. Prepare the locked [instance SDK](../../validation/instances/openehr/validate.py) and [RM XML schemas](../../validation/instances/rmxml/check.py) with `--fetch-only` alongside the existing validators. With caches prepared, run offline from the repository root.

```bash
set -eu
umask 077
work=$(mktemp -d)
python3 -IB scripts/core.py test
python3 -IB scripts/check-schemas.py -v
bash scripts/check-contracts.sh
python3 -IB validation/authoring/test_validate_absence.py -v
python3 -IB validation/authoring/verify_absence.py --stage "$work/family"
python3 -IB validation/authoring/validate_absence.py --check "$work/family"
```

Reproduce the [earlier eight outputs and refusal controls](scoped-validation.md#reproduction) too. Use `--report` to compare proposed evidence before any pin update. [ADR 0021](../adr/0021-explicit-absence.md) covers the policy boundary. Clinical review must settle the interpretation of absence, permitted terminology, workflow, rendering and record-level context before wider use.
