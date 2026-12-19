# Conversion report

**Warning.** The openEHR–FHIR SDC Bridge is not intended for use as a medical device. Conversion may change or omit information. Check the result against the source before use.

Conversion: conversion-db19f11342377a8237c56af5919a61b9

Status: **review**; mode: extended; date: 2026-12-18.

Web Template 2.3 → base FHIR R4 4.0.1. Engine: web-template-r4-0.1.0.

Source SHA-256: `c95abe5710e003ec4dbe976f20e8a84752fea72bca59c9338e25c64b0f8cc308`.

Mapping policy: web-template-r4 0.1.0; SHA-256: `31f5857aae3037e9ca33bfae82c88a6e220c940cd703aa7d71cef6dab5e89519`.

Projected source nodes: 6/7; metadata only: 1. These counts do not measure clinical equivalence.

Semantic equivalence is not assessed. Independent validation is not run by conversion.

Loss/unresolved-information entries: 13; required-source or safety entries: 7.

| Diagnostic | Entries |
|---|---:|
| CANONICAL_METADATA_ONLY | 1 |
| COUNT_DOMAIN_NARROWER | 1 |
| FINITE_OCCURRENCES_NOT_EXPORTED | 1 |
| NO_FORM_BINDING | 1 |
| QUANTITY_CONSTRAINTS_NOT_EXPORTED | 1 |
| WEB_TEMPLATE_RM_INCOMPLETE | 1 |
| WT_GROUP_STRUCTURE_ONLY | 2 |
| WT_OCCURRENCE_NOT_VALUE_EXISTENCE | 4 |
| WT_UNSUPPORTED_RM_CLASS | 1 |

The JSON envelope provides the source or canonical pointer for each entry, retained constructs and mapping manifest. A draft requires review; strict mode emits no Questionnaire.
