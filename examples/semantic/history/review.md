# Semantic mapping review

Discovery `b3a8d827f699a98e84e68085d9ff9b2f425ef0b17acede065211e7a7a17858ce` is **proposed**.

| Review measure | Count |
|---|---|
| Indexed questions | 1 |
| With matching type and repeat scopes | 1 |
| Passing index checks | 1 |
| With compatible code evidence | 1 |

Clinical equivalence remains unassessed. A lexical score measures word overlap only.

## Question `/item/0/item/0`

Status **proposed** with 1 eligible candidate.

- **Review** `3528080ed3dd1cd51224483d0e6acfd63b7ac56c69e1af7011e697fc5c7e3940`
  - Template `a9a0e8d7b5b4356c1e5371d435043d50139f78dbefe5899270b2692ecd11daaf`
  - Path `/content[openEHR-EHR-EVALUATION.synthetic_personal_history.v1]/data[at0001]/items[at0002]/value`
  - Code evidence `EXACT_CODING`, lexical score 100/100

- **Withheld** `9b46136bf91e9d966d9714ddd340d5466d3893513f8e7768d717d259137b81e1`
  - Template `643d987495792bf335ce33b4bd77d59f356e422f1292de21826b2b4f4e0d153b`
  - Path `/content[openEHR-EHR-EVALUATION.synthetic_family_history.v1]/data[at0001]/items[at0002]/value`
  - Code evidence `NO_MAP`, lexical score 100/100
  - Blocked by `NO_MAP`

## Remaining checks

Review all eligible alternatives and check the complete template. Inspect the JSON evidence before signing off.

### Questionnaire

- `Q_METADATA_ONLY`
### Template `643d987495792bf335ce33b4bd77d59f356e422f1292de21826b2b4f4e0d153b`

- `WEB_TEMPLATE_RM_INCOMPLETE` at `/tree`
- `WT_OCCURRENCE_NOT_VALUE_EXISTENCE` at `/tree/children/0/children/0`
- `WT_GROUP_STRUCTURE_ONLY` at `/tree/children/0`
- `WT_GROUP_STRUCTURE_ONLY` at `/tree`
- `CLINICAL_INTENT_UNVERIFIED`
- `TERMINOLOGY_UNVERIFIED`
- `SUBJECT_AND_EVENT_CONTEXT_UNRESOLVED`
- `VALUE_EXISTENCE_AND_MISSINGNESS_UNRESOLVED`
### Template `a9a0e8d7b5b4356c1e5371d435043d50139f78dbefe5899270b2692ecd11daaf`

- `WEB_TEMPLATE_RM_INCOMPLETE` at `/tree`
- `WT_OCCURRENCE_NOT_VALUE_EXISTENCE` at `/tree/children/0/children/0`
- `WT_GROUP_STRUCTURE_ONLY` at `/tree/children/0`
- `WT_GROUP_STRUCTURE_ONLY` at `/tree`
- `CLINICAL_INTENT_UNVERIFIED`
- `TERMINOLOGY_UNVERIFIED`
- `SUBJECT_AND_EVENT_CONTEXT_UNRESOLVED`
- `VALUE_EXISTENCE_AND_MISSINGNESS_UNRESOLVED`
