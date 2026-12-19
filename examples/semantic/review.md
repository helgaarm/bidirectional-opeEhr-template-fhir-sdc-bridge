# Semantic mapping review

Discovery `9e3a22d59640034de8d7bf3337abadd7a60157f23f5b9d0db5f34204c5ce6e3a` is **proposed**.

| Review measure | Count |
|---|---|
| Indexed questions | 2 |
| With matching type and repeat scopes | 2 |
| Passing index checks | 2 |
| With compatible code evidence | 2 |

Clinical equivalence remains unassessed. A lexical score measures word overlap only.

## Question `/item/0/item/0`

Status **proposed** with 1 eligible candidate.

- **Review** `6653e4ad7af89d9a1bfee1ea43e4911829775988ee56112d1f736142194ba56a`
  - Template `a1b8ae5dd95b4a366abf7a3471c44db91c2d797d02431df2bbe78839bc9d32cf`
  - Path `/content[openEHR-EHR-EVALUATION.bridge_review.v1]/data[at0001]/items[at0002]/value`
  - Code evidence `DIRECT_EQUIVALENCE`, lexical score 100/100

- **Withheld** `707a69682e563bcc6a4eb2a2a19d3c7f8f0d12f97d83454e3bba5a946e05e47c`
  - Template `a1b8ae5dd95b4a366abf7a3471c44db91c2d797d02431df2bbe78839bc9d32cf`
  - Path `/content[openEHR-EHR-EVALUATION.bridge_review.v1]/data[at0001]/items[at0003]/value`
  - Code evidence `OTHER_TARGET`, lexical score 20/100
  - Blocked by `DATATYPE_MISMATCH`
  - Blocked by `OCCURRENCE_MISMATCH`
  - Blocked by `OTHER_TARGET`

## Question `/item/0/item/1`

Status **proposed** with 1 eligible candidate.

- **Review** `e693ac72d7859fffa1bac2c00768e2978b2f1fa026190f8aad3a20cab68b015f`
  - Template `a1b8ae5dd95b4a366abf7a3471c44db91c2d797d02431df2bbe78839bc9d32cf`
  - Path `/content[openEHR-EHR-EVALUATION.bridge_review.v1]/data[at0001]/items[at0003]/value`
  - Code evidence `DIRECT_EQUIVALENCE`, lexical score 100/100

- **Withheld** `871aeefac75cf7f8813400d26a3f79a18917a8d01db3d4c319fdacb7aca010bf`
  - Template `a1b8ae5dd95b4a366abf7a3471c44db91c2d797d02431df2bbe78839bc9d32cf`
  - Path `/content[openEHR-EHR-EVALUATION.bridge_review.v1]/data[at0001]/items[at0002]/value`
  - Code evidence `OTHER_TARGET`, lexical score 28/100
  - Blocked by `DATATYPE_MISMATCH`
  - Blocked by `OCCURRENCE_MISMATCH`
  - Blocked by `OTHER_TARGET`

## Remaining checks

Review all eligible alternatives and check the complete template. Inspect the JSON evidence before signing off.

### Questionnaire

- `Q_METADATA_ONLY`
### Template `a1b8ae5dd95b4a366abf7a3471c44db91c2d797d02431df2bbe78839bc9d32cf`

- `WEB_TEMPLATE_RM_INCOMPLETE` at `/tree`
- `WT_DESCRIPTION_METADATA_ONLY` at `/tree/localizedDescriptions`
- `WT_OCCURRENCE_NOT_VALUE_EXISTENCE` at `/tree/children/0/children/0`
- `WT_OCCURRENCE_NOT_VALUE_EXISTENCE` at `/tree/children/0/children/1`
- `WT_GROUP_STRUCTURE_ONLY` at `/tree/children/0`
- `WT_GROUP_STRUCTURE_ONLY` at `/tree`
- `CLINICAL_INTENT_UNVERIFIED`
- `TERMINOLOGY_UNVERIFIED`
- `SUBJECT_AND_EVENT_CONTEXT_UNRESOLVED`
- `VALUE_EXISTENCE_AND_MISSINGNESS_UNRESOLVED`
