# Connected pilot · Measurement notes

For the separately authored 0.3.0 family-history and measurement cases see the [independent pilot](independent-pilot.md). The two tests share infrastructure and have separate agreements and evidence.

**One synthetic pair passed a local storage and retrieval test on 20 December 2026.** Two readings went from a FHIR R4 QuestionnaireResponse through an openEHR Composition and back. The [recorded evidence](../../validation/pilot/evidence.json) includes exact input digests, version pins, comparisons, rejected operations and validator warnings. Anyone rerunning this test should expect the same report, even though each database generates new identifiers.

> The openEHR–FHIR SDC Bridge is not intended for use as a medical device. Conversion may change or omit information. Check the result against the source before use.

## What travelled through the bridge

| Reading | Height | Steps | Notes | On the next form |
|---|---|---|---|---|
| First | 171.20 cm | 0 | Two separate answers | Height and the recorded zero are protected. Notes can be edited. |
| Second | 172.5 cm | No answer | One answer | Height is protected. The empty count is editable. |

A recorded zero must remain different from a missing count. After storage the first magnitude was `171.2` with explicit precision `2`. The pilot restored `171.20` without rounding, checked both records and reported the difference. It never uses the form label to infer a unit. This agreement requires UCUM `cm`. The generic storage draft alone cannot enforce that rule.

The [Questionnaire](../../examples/data/measurements/questionnaire.json) has business version 1.0.0. Its [mapping](../../examples/data/measurements/mapping.json) binds exact source and template digests, relative occurrence indices and unit policy. The [bridge result](../../examples/data/measurements/model.json) links a canonical clinical structure and a form hierarchy to one draft XML-v1 operational template. This is the established generic storage route. It does not migrate the pair into the separate 0.3.0 authoring model or infer a clinical observation archetype.

## How the pilot works

```mermaid
sequenceDiagram
    participant P as Pilot and form preview
    participant B as Bridge
    participant F as Blaze R4
    participant E as EHRbase
    participant D as PostgreSQL
    P->>B: Original R4 Questionnaire via loopback API
    B-->>P: Reviewed draft OPT and model report
    P->>F: Create and retrieve versioned Questionnaire
    F-->>P: Stored form and server metadata
    P->>P: Check identity and capture two synthetic readings
    P->>F: Create synthetic Patient and completed response
    F-->>P: Read latest and exact response revision
    P->>B: Verified answers, mapping and execution context
    B-->>P: Canonical Composition and trace
    P->>E: Upload OPT and create isolated test EHRs
    P->>E: Store one validated Composition in the first EHR
    E->>D: Persist version 1 in temporary database
    Note over E,D: Restart EHRbase with PostgreSQL still running
    P->>E: Read template, latest record and specific version
    E-->>P: Same stored version, other EHR refused
    P->>B: Verified retrieval plus original context
    B-->>P: Reconstructed answers and separate next-day draft
    P->>F: Store and retrieve the in-progress response
    P->>P: Check prefill, field locks and two rejected edits
    Note over P,B: Remove all containers and validate FHIR copies offline
```

The real HTTP calls use the workbench's loopback `POST /api/v1/run` for the model, FHIR REST for the form and responses, and openEHR REST for templates and records. The harness invokes the existing Java library through its data and SDC commands. The workbench preview model runs headlessly in Node. Its test adapter supplies completion details from the [synthetic context](../../examples/data/measurements/context.json) and unit coding from the agreement. The pilot uses no browser connection to the servers, interactive sign-in, FHIR server `$populate` or native openEHR `$extract` operation. The workbench cannot write a record.

The first event starts at 10:00 and the response was authored at 10:30 on 18 December 2026. A separate launch at 10:15 on 19 December selects the prior record at age 87,300 seconds, inside a 48-hour limit. All three times use offset +01:00. The event time is the start of the Composition context. There is no per-reading event time in this draft. The new response stays in progress. The pilot never writes a second clinical event from the carried-forward answers.

## Reproduce on a trusted machine

Use Linux amd64, a local Docker Engine on `/var/run/docker.sock`, Java 21 with the compiler, Node 24, Python 3.12 with venv, curl and GNU coreutils. Run these commands from the repository root. Use a new private directory **outside** the checkout. Reserve capacity for the database, two JVM services, validators and image layers. The four additional images are for testing only.

### 1. Acquire dependencies

The server pilot downloads its dependencies in this step from public software sources. The separate browser test has its own npm installation. No model, record, report or service credential is submitted to them.

```sh
set -eu
umask 077
work=$(mktemp -d)
export BRIDGE_M2="$work/m2" COMPARISON_CACHE="$work/sdk" POC_CACHE="$work/hl7"
python3 -m venv "$work/venv"
. "$work/venv/bin/activate"
python3 -m pip --isolated --disable-pip-version-check install --index-url https://pypi.org/simple \
  --only-binary=:all: --require-hashes -r scripts/schema-requirements.txt
python3 -IB scripts/prepare-xml-cache.py opt
python3 scripts/core.py --fetch build
python3 validation/instances/openehr/validate.py --fetch-only
python3 scripts/validate-questionnaires.py --cache "$POC_CACHE" --fetch-only
curl -qfsS --proto '=https' --retry 3 --max-time 45 \
  https://raw.githubusercontent.com/ehrbase/ehrbase/v2.40.0/createdb.sql -o "$COMPARISON_CACHE/pilot-createdb.sql"
python3 -IB validation/pilot/sandbox.py --pull
```

### 2. Run and compare

Keep the same shell and caches. Use the checked-out revision's compiled core. Rebuild with `python3 scripts/core.py build` after switching revisions.

```sh
python3 -IB validation/pilot/test_pilot.py -v
python3 -IB validation/pilot/run.py > "$work/pilot.json"
cmp validation/pilot/evidence.json "$work/pilot.json"
```

Successful runs exit zero. The comparison is silent. Progress goes to standard error. Only the redacted evidence goes to standard output. A failed stage stops the run. Do not accept a partial file or replace the baseline just because it differs. Check the printed stage, the caches, image digests and exact server versions. Review any new server fields or diagnostics explicitly.

### 3. Compare the browser draft

The [separate Chromium test](../../web/e2e/forms.spec.ts) enters the same two readings in the actual workbench and downloads the in-progress response. Its SHA-256 must match `transfer.formPreviewSha256`, the headless draft before enrichment. The same preview digest is required after loading the returned answers. The browser never connects to either data server. These commands need npm access during installation and a local Chromium executable.

```sh
npm ci --prefix web --ignore-scripts --no-fund --no-audit
npm run build --prefix web
export BRIDGE_CHROMIUM="$(command -v chromium)"
npm run e2e --prefix web -- forms.spec.ts -g 'two readings'
```

### 4. Check the results

| Check | Observed outcome |
|---|---|
| Model | Loopback API returned the exact reviewed envelope. The stored OPT used different XML serialization. Canonical XML was identical. |
| FHIR storage | Latest and history reads matched. An unresolved Patient reference gave HTTP 409. A stale conditional update gave 412. |
| openEHR storage | Anonymous template access gave 401. A missing composer gave 400. Both version and object lookups in the other synthetic EHR gave 404. The first EHR returned the original stored version after the application restart. |
| Native validation | Pinned OPT XSD and XMLBeans checks passed. EHRbase SDK 2.37.0 reported zero RM and template violations for the sent, stored and normalized records. Additional checks cover the OPT tree, units and explicit precision. |
| Data return | Eight ordered mapping entries match the prior trace. The normalized completed response matches byte for byte, including both groups, all six answers, their order and one missing optional value. Raw server envelopes differ. |
| Prefill | Source and context digests match the retrieval. The preview kept the zero protected and the missing count editable. Attempts to alter an existing height and the recorded zero were refused locally with `PROTECTED_ANSWER_CHANGED`. |
| HL7 validator 7.0.10 | FHIR R4 4.0.1 with the linked Questionnaire required. Four files, zero errors and eleven warnings. Four `dom-6` narrative warnings, one language terminology warning and six offline coding warnings. The returned response is validated separately from the stored completed response. |

The validator runs with HTTP and external terminology disabled. These are base R4 checks with the local form. SDC 4.0.0 identifies the bridge's population policy. Clinical equivalence, terminology-service verification and complete SDC conformance remain unassessed. Blaze accepted an unrecognized Questionnaire version in a separate disposable control. The bridge checks the exact canonical independently.

## Isolation and limits

- The [harness](../../validation/pilot/run.py) accepts no file, URL, patient, credential or form arguments. It checks the fixture bytes. EHRbase, Blaze, PostgreSQL and an HTTP client share a Docker network namespace containing only loopback. There are no published ports, host mounts or outbound services. The host API binds briefly to a random IPv4 loopback port. Use a trusted, single-user machine.
- EHRbase uses fresh Basic credentials, PostgreSQL uses temporary roles, and Blaze runs without application authentication. The current process associates an empty synthetic Patient with one newly created EHR. Real identity matching, clinical authorization, access auditing and TLS are outside this experiment. Do not redirect it to a real service.
- Data is temporary. Blaze uses memory, PostgreSQL uses tmpfs, and the application restart keeps the database alive. This does not demonstrate disaster recovery. Docker logging is disabled. People with Docker daemon access can inspect the generated environment. Temporary work files are private and removed after the run. Images and tool caches remain local.
- After an abrupt host or daemon failure inspect `docker ps -a --filter label=org.openehr.bridge.synthetic-pilot=true`. Remove only confirmed leftover containers from your own interrupted test. Never publish raw responses, logs or temporary credentials.
- The [EHRbase release instructions](https://github.com/ehrbase/ehrbase/tree/v2.40.0) recommend PostgreSQL 16. The startup probe reported a jOOQ dialect support warning on 16.16. EHRbase also returned implausible 1970 `Last-Modified` values. The pilot checks version UIDs and ETags and keeps clinical timestamps separate. Both findings need reconciliation before relying on that stack operationally.
- The [image and SQL pins](../../validation/pilot/sandbox.py) cover EHRbase 2.40.0 and its Apache-2.0 bootstrap, Blaze 1.14.0 (Apache-2.0), PostgreSQL 16 Alpine and a Python 3.12 Alpine client. The database and Python releases have their own [PostgreSQL](https://www.postgresql.org/about/licence/) and [Python](https://docs.python.org/3/license.html) terms. These upstream licences do not cover every component in the images. Their full package inventories, advisory review and redistribution rights are outside the released preview. No images are bundled.

See [ADR 0033](../adr/0033-connected-measurements.md) for the accepted serialization differences and [the readiness record](../../validation/readiness/assessment.json) for the remaining operational and clinical requirements.
