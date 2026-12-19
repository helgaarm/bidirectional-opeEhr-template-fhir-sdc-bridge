# Native openEHR draft from reviewed answers

**Warning.** The openEHR–FHIR SDC Bridge is not intended for use as a medical device. Conversion may change or omit information. Check the result against the source before use.

Run `sdc-8a4245bb93e0ec66ff41410b2f41e5ee` on 2026-12-18 using sdc-0.1.0, FHIR 4.0.1 and SDC 4.0.0.

Synthetic review only. No record was saved. Clinical equivalence is unassessed. Independent validation runs separately.

Input SHA-256 `60ffc4df0ea440a63a354f31d0f536ed43433a62dbc83a75f83e9576329178a4`.

Export SHA-256 `43c75be778fb95ddc8037658f1882ed405ebce0d3b329ee5795aa2ff450ec6c6`.

The trace contains 8 entries.

Questionnaire `https://example.org/fhir/Questionnaire/medication-intake|1.0.0`.

Template `bridge-draft-6ce605cf090dac92.v0`.

## Source selection

- `snapshot-1` was selected at an age of 87300 seconds.

## Answer review

- `/review[0]/current-use` was retained.
- `/review[0]/medication[0]/medication-name` was retained.
- `/review[0]/medication[0]/medication-notes` was retained.
- `/review[0]/medication[1]/medication-name` was retained.
- `/follow-up` was retained.

Keep the separately supplied context to recover subject and authored time.

## Review flags

- draft composition only
- context required for return
- replay does not authenticate submission
- synthetic mapping only
- confirm prefilled answers
- party self requires external identity
- edit policy requires bridge
- draft evaluation requires review
- no patient identity verification
- form semantics require mapping
- parent scoped occurrences only
- composer and event from context
- subject and authored not stored in composition
