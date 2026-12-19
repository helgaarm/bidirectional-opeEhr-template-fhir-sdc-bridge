# Clinical model projection review

**Warning.** The openEHR–FHIR SDC Bridge is not intended for use as a medical device. Conversion may change or omit information. Check the result against the source before use.

Run `definition-192d3e0c606afe829a842a6980c8852b` on 2026-12-18 with definition-forms-0.1.1 and policy 0.1.1.
Source oet (1.0.1) to FHIR 4.3.0.
Mode extended. Result **review**.
Source SHA-256 `e3876e0681c52ee835031ebd692919da45aebed937d4066cfba49a1628a77cb4`.

5 of 6 clinical nodes contributed to 3 form items.
Semantic equivalence remains unassessed. Validate the target separately and review clinical context,
entry role, units, terms, missingness and repetition before considering reuse.

| Clinical index | RM class | Disposition |
|---:|---|---|
| 0 | EVALUATION | projected |
| 1 | ITEM_TREE | metadata-only |
| 2 | ELEMENT | projected |
| 3 | DV_BOOLEAN | projected |
| 4 | ELEMENT | projected |
| 5 | DV_TEXT | projected |

| Diagnostic | Count |
|---|---:|
| ADL14_RM_UNDECLARED | 1 |
| ADL_SOURCE_METADATA | 1 |
| CLINICAL_INTENT_CONTEXT_AND_NULLS_UNVERIFIED | 1 |
| COLLECTION_ORDER_COUNTS_AND_UNIQUENESS_IN_GRAPH | 2 |
| DEPENDENCIES_NOT_EMBEDDED | 1 |
| FORM_ROOT_WRAPPER_ASSUMED | 1 |
| GROUP_ROLE_REQUIRES_REVIEW | 1 |
| NO_DIRECT_FORM_ITEM | 1 |
| OET_ENTRY_TITLE_FROM_DEPENDENCY | 1 |
| SOURCE_CONSTRUCTS_RETAINED | 1 |
| SOURCE_IDENTITY_AND_VERSION_IN_MANIFEST | 1 |
| SOURCE_TERMS_UNVERIFIED | 4 |
| STORAGE_WRAPPER_IN_GRAPH | 1 |
| VALUE_PRESENCE_IS_NOT_NULL_POLICY | 2 |
