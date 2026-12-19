# Native openEHR draft from reviewed answers

**Warning.** The openEHR–FHIR SDC Bridge is not intended for use as a medical device. Conversion may change or omit information. Check the result against the source before use.

Run `sdc-2bbb0506656e9c1ee242dcda15fe8646` on 2026-12-18 using sdc-0.1.0, FHIR 4.0.1 and SDC 4.0.0.

Synthetic review only. No record was saved. Clinical equivalence is unassessed. Independent validation runs separately.

Input SHA-256 `b6929ce853eaf365003355553e499a09223c4525e5ed2db0915f9dcb1f11a034`.

Export SHA-256 `8ad3efcd84a3d1a4fc8063e20a119f0b9b8c6248502c419840a83dbfa38c8823`.

The trace contains 8 entries.

Questionnaire `https://example.org/fhir/Questionnaire/measurement-notes|1.0.0`.

Template `bridge-draft-8bfaf4238cd722a5.v0`.

## Source selection

- `snapshot-1` was selected at an age of 87300 seconds.

## Answer review

- `/reading[0]/height` was retained.
- `/reading[0]/steps` was retained.
- `/reading[0]/remark` was retained.
- `/reading[1]/height` was retained.
- `/reading[1]/remark` was retained.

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
- unit restricted by mapping only
