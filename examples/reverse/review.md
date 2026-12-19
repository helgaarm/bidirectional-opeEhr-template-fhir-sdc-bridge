# Draft storage review

**Warning.** The openEHR–FHIR SDC Bridge is not intended for use as a medical device. Conversion may change or omit information. Check the result against the source before use.

The extended conversion on 2026-12-18 returned **review**. It projected 5/12 form items.

FHIR R4 4.0.1 source SHA-256 `faf8f5b182d4e4e79aebc3e02077cfe7948b964859d041d96a9630e775148333`. Engine `r4-generic-storage-0.1.0`.

The unmanaged XML v1 OPT `bridge-draft-faf8f5b182d4e4e7.v0` stores answers in a proposed EVALUATION. The entry role, subject, timing, missingness, terminology and repetition rules need clinical review.

Semantic equivalence remains unassessed. Independent validation is a separate step. The following source locations require review.

| Source item | Required | Draft value or group | Review |
|---|---|---|---|
| /item/0 | no | withheld | metadata |
| /item/1 | no | CLUSTER | structural |
| /item/1/item/0 | yes | DV_TEXT | approximate |
| /item/1/item/1 | no | DV_QUANTITY | approximate |
| /item/2 | no | CLUSTER | structural |
| /item/2/item/0 | yes | withheld | metadata |
| /item/2/item/1 | no | DV_COUNT | approximate |
| /item/3 | yes | withheld | metadata |
| /item/4 | no | withheld | metadata |
| /item/4/item/0 | no | withheld | metadata |
| /item/5 | no | withheld | metadata |
| /item/6 | no | withheld | metadata |

**Review the change at /item/2/item/1.** This optional item is the only one left in its group. The draft requires it whenever the parent CLUSTER is present.

| Diagnostic | Count |
|---|---:|
| ANCESTOR_EXCLUDED | 1 |
| ANSWER_PRESENCE_ASSUMPTION | 3 |
| AT_LEAST_ONE_OPTIONAL_ITEM_NEEDED_IN_CLUSTER | 1 |
| CLINICAL_CONCEPT_UNRESOLVED | 5 |
| CLUSTER_MUST_CONTAIN_ITEMS | 2 |
| CODES_NOT_BOUND_IN_OPT | 1 |
| COUNT_DOMAIN_AND_INTENT | 1 |
| GENERIC_STORAGE_NEEDS_CLINICAL_REVIEW | 1 |
| ITEM_NOT_EMITTED | 5 |
| NO_SAFE_STORAGE_RULE | 6 |
| OPTIONAL_ITEM_REQUIRED_IF_CLUSTER_PRESENT | 1 |
| QUANTITY_UNIT_AND_PRECISION_REVIEW | 1 |
| Q_ANCESTOR_EXCLUDED | 1 |
| Q_ANSWER_OPTIONS | 1 |
| Q_CONDITIONAL | 1 |
| Q_DISPLAY_ONLY | 1 |
| Q_EXPRESSION_INERT | 2 |
| Q_EXTENSION_UNRESOLVED | 2 |
| Q_HIDDEN | 1 |
| Q_MAX_LENGTH | 1 |
| Q_METADATA_ONLY | 1 |
| Q_READ_ONLY | 2 |
| Q_UNSUPPORTED_TYPE | 2 |
| REPETITION_IDENTITY_REVIEW | 2 |
| SUBJECT_TIMING_AND_AUTHOR_UNRESOLVED | 1 |
| TEXT_PRESENTATION_AND_DOMAIN | 1 |
| UNMAPPED_REQUIRED_ITEM | 2 |
