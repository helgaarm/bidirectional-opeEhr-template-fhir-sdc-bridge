# Connected pilot · Independent clinical models

**Two independently authored 0.3.0 definitions and three synthetic records passed an isolated storage and return test on 20 December 2026.** The bridge checked the returned clinical samples against the original identities, values and contexts. The [redacted report](../../validation/pilot/independent-evidence.json) records the checks and limitations. The [original Measurement notes test](connected-pilot.md) still runs separately.

> The openEHR–FHIR SDC Bridge is not intended for use as a medical device. Conversion may change or omit information. Check the result against the source before use.

## What was exchanged

| Input | What had to survive |
|---|---|
| [Family history 1.0.0](../../examples/clinical-models/family-history.json) and [neutral sample](../../examples/clinical-samples/family-history.json) | The patient said **No** for themselves, withheld the answer for one relative and supplied no details collection for another. The latter two states have different child counts. |
| [Independently written family response and Composition](../research/independent-records.md) | A second interview with a different patient, dates and relatives. Yes, No and Yes must stay in their own scopes. The patient is the respondent throughout. Both interviews share the same Questionnaire and OPT. |
| [Paired measurements 2.0.0](../../examples/clinical-models/paired-measurements.json) and [separately written R4 response](../../validation/pilot/measurement_review.py) | Three ordered events. Each event has its own identifier, observed time, recorded time and provenance. Two quantities retain their original units and precision. One local absence reason remains explicit. |

The definitions were authored independently of both target formats. The second interview additionally uses independent native instances on **both** sides. The mass test starts with a separately authored response and checks the generated openEHR events independently. These are experimental draft definitions. The harness accepts no other inputs.

```mermaid
sequenceDiagram
    participant C as ClinicalModel and ClinicalSample 0.3.0
    participant P as Isolated test harness
    participant B as Blaze R4
    participant E as EHRbase
    participant V as Offline validators
    C->>P: Authored definitions, sample pins and execution evidence
    P->>B: Two Questionnaires and three in-progress responses
    B-->>P: Latest and exact history versions
    P->>C: Read values and join checked occurrence context
    C-->>P: Ordered clinical facts for native transfer
    P->>E: Two OPTs and one Composition per synthetic EHR
    Note over P,E: One independent Composition enters directly
    P->>E: Restart EHRbase with temporary PostgreSQL still running
    E-->>P: Template, latest and version reads or wrong-EHR refusal
    P->>C: Check actual native values and timing against the model
    C-->>P: Re-encode each in-progress response
    P->>B: Store and read returned drafts and two Observation previews
    P->>C: Join measured events by identity and check third QR marker
    Note over P,E: Remove all services
    P->>V: Checked FHIR content, OPTs and raw plus normalized Compositions
    V-->>P: Native validation and separate minimum-count control
```

## Inspect the two readings at 02:30

These event times use different offsets on 27 October 2024. The first two readings are an hour apart. The later recording times are distinct facts.

| Effective time | Recorded time | In the source and after transfer | EHRbase representation |
|---|---|---|---|
| 02:30+02:00 | 03:00:00+01:00 | 72.500 kg | 72.5 with precision 3 |
| 02:30+01:00 | 03:00:01+01:00 | 72540 g | 72540.0 with precision 0 |
| 02:35+01:00 | 03:00:02+01:00 | Local reason `unknown`, version 1 | Positive technical marker in a separate ELEMENT |

The [explicit agreement](../../validation/pilot/observation-policy.json) supplies a synthetic composer, context start, history origin, patient, performer and status. The [reader](../../validation/pilot/observation_case.py) rebuilds all six rows from native alternatives and an answer-free context. It checks the full clinical digest and every supplied unit constraint. The two Blaze Observation previews are joined in reverse order to exercise identity matching. They carry the field label as text and have no assigned standard concept code. No FHIR Observation is issued for the third event. Its synthetic code has no approved binding to a clinical absence terminology. Reassembly requires the linked QuestionnaireResponse and exact context.

## Reproduce locally

Follow the [prerequisites and dependency acquisition](connected-pilot.md#1-acquire-dependencies) first. Keep the same checkout, private working directory and shell. Acquisition uses only the named software sources. Add the existing pinned SDC and extension packages for offline validation.

```sh
set -eu
umask 077
python3 scripts/validate-questionnaires.py --cache "$POC_CACHE" --sdc-extensions --fetch-only
ballot="$POC_CACHE/hl7.fhir.uv.extensions.r4-5.3.0-ballot-tc1.tgz"
curl -qfsSL --proto '=https' --proto-redir '=https' --max-time 120 --max-filesize 2097152 --retry 3 \
  https://packages.fhir.org/hl7.fhir.uv.extensions.r4/5.3.0-ballot-tc1 -o "$ballot"
echo "5f5d1e88052d615453e6b7a1eb4f885df36590f14b52974e5860485d16819bd9  $ballot" | sha256sum -c -
```

The test accepts no paths, credentials or URLs. It uses the same four digest-pinned images and local Docker socket as the original pilot.

```sh
python3 -IB validation/pilot/test_clinical_validation.py -v
python3 -IB validation/pilot/test_independent.py -v
python3 -IB validation/pilot/independent.py > "$work/independent.json"
cmp validation/pilot/independent-evidence.json "$work/independent.json"
```

Expect exit zero and no comparison output. The [workflow](../../.github/workflows/instances.yml) also reruns the earlier pilot. Treat any mismatch as an investigation. Never update the reference solely to make a test pass.

## How to read the evidence

- **Storage.** The exact stored version and latest read matched after restarting the EHRbase application. All six wrong-EHR reads returned 404. Stale FHIR response updates returned 412. The two server-rendered XML templates matched canonical XML and pinned serialization digests.
- **Representation.** Each stored Composition acquired a version UID. EHRbase omitted five type markers on each family record and six on the observation record. Only the two documented decimal scales changed. The decoder checks every difference before recovering explicit scales without rounding and restoring the omitted type tags. Key ordering alone is adjusted for pinned Java documents. All three responses and Compositions matched their comparison bytes after these checks. No comparison substitutes the original clinical payload for retrieved data.
- **Native validation.** Both OPTs passed XSD and XMLBeans. The EHRbase SDK 2.37.0 reported zero RM or template violations on each submitted, stored and normalized Composition. The SDK received the unmodified server body including its UID. A separate direct OPT comparison supplied the omitted HISTORY type only after validating that omission. Equal normalized and submitted bytes share one validator result.
- **HL7.** Validator 7.0.10 checked seven distinct FHIR R4 4.0.1 resources offline with the matching forms required. It used the content verified against stored versions with server id and meta removed. The shared family Questionnaire counts once. Two Questionnaires, three responses and two Observation previews produced **zero errors and 16 warnings**. Six concern offline codes, three concern language terminology, five concern missing narratives and two concern absent effective times. Supplying FHIR seconds would add unsupported precision. Exact event times remain in openEHR and the linked context.
- **Minimum-count control.** A separate test form with the group minimum restored produced three expected errors and five warnings across the control pair. The validator counted answers directly on each group. The derivative used for the exchange keeps required, repeats and the upper limit. The exact 2–4 requirement is enforced by the clinical model, bridge and OPT. See [ADR 0034](../adr/0034-connected-clinical-models.md) for the trade-off. The original scoped form remains unchanged.
- **Boundaries.** Partial Observation previews, technical absence markers and external context require bridge-aware handling. Equal samples establish fidelity under these agreements only. The returned drafts remain in progress. They are never treated as new events. No renderer, real patient matching, SDC server population, clinical terminology equivalence, publisher approval or production authorization was tested here.

[Isolation and cleanup](connected-pilot.md#isolation-and-limits) also apply to this run. Keep raw captures, identifiers and generated forms private. Only the test sources, fixed agreements, digests and redacted diagnostics belong in version control.
