# Security and privacy

## Milestone 10 assessment

Use the [engineering checks and threat boundaries](engineering-assessment.md), [dependency and licence inventory](dependency-assessment.md), [advisory results](advisory-scan.md), [image findings](image-inventory.md), [reader and workbench changes](milestone10-follow-up.md) and [local operations procedure](../tutorials/operations.md) together. Run untrusted readers only inside a separately reviewed isolation boundary. The current evidence covers synthetic engineering tests on trusted hosts. Patient use, network services and release remain blocked under [ADR 0014](../adr/0014-readiness-evidence.md).

## Milestone 9 Helsenorge boundary

Use only synthetic models, translations and responses. The optional [profile](../mappings/helsenorge.md) rejects access metadata and external prefill or routing endpoints for form generation. Task inspection checks local identifiers only. A Task finding confers no authority. Additional review files and the original form can contain private text or security metadata. Even a redacted report may have linkable hashes. Protect source files, local caches and downloads.

The engine pins policy and lock bytes. Changes to executable code or a compromised workstation defeat these checks. The [package verifier](../../validation/helsenorge/packages.py) acquires only named archives on explicit request and bounds archive members. The separate [Refero harness](../research/helsenorge-refero.md) runs third-party code only against fixed hash-checked synthetic files in offline contexts. Never run that harness with user-supplied forms. Browser tests found an unsolicited Boolean value on first render. Verify answer intent, version and provenance before interpreting any imported response.

The [Structor mapper replay](../../validation/helsenorge/structor/README.md) runs separately on a trusted development machine. The application compares supplied JSON without importing editor code. Treat editor-added service-area codes as unverified access changes. Keep editor bundles separate from Task messages.

## Milestone 8 workbench

Run [the synthetic workbench](../../web/server/README.md) on a trusted single-user Linux workstation. Use a private checkout, private caches and `umask 077`. Never expose the unauthenticated host through a proxy, tunnel or shared service. Any local process that can forge the HTTP headers is inside the trust boundary. Loopback is not user authentication.

| Boundary | Implemented controls | Residual risk |
|---|---|---|
| Browser | Same-origin static assets, no remote fonts or analytics, no credentialed fetches or redirects, restrictive CSP, text rendering, no application storage, no uploaded expression execution | Browser extensions, screen capture, clipboard, downloads, session recovery and local device access remain outside the app |
| HTTP | Exact IPv4 host and port, matching Origin on POST, request header, strict framing, no CORS grant, no request logging, fixed error codes, allowlisted files, no input-selected URLs or paths | Local interference or denial of service. Protect browser and OS accounts |
| Workers | A single active command, 6 MiB transport bound, smaller nested document limits, per-command processes, restricted environment, private working files, 90 s default or 180 s optional timeout and process-group termination | JVM heap bounds do not limit every native allocation. No OS sandbox or forensic erasure guarantee |
| Export | Original byte strings, separate evidence and unapproved proposals, replay before target emission, independent digest for review and no clinical submission | Editable output can be misused. Secure every original and download, including rejected decisions and reports |

The opt-in R4 candidate exporter uses short-lived source and result files for its existing file-based replay. A power failure or forced process termination can leave files behind. Clean up private temporary storage after an abnormal stop. No credentials, external identity, terminology requests or provider are needed. Deny outbound runtime traffic independently at the host boundary. Package acquisition and dependency scanning need separate network access. See [validation and refusal cases](../research/milestone8-validation.md).

The proof of concept is a local developer tool, not a clinical production service. Use synthetic data only. No production credentials are required. The proposed production design requires a separate security assessment.

| Threat | Milestone 0 rule / future acceptance gate |
|---|---|
| Patient data disclosure | No real records in fixtures or reports; local processing; no external AI by default; later redact operational logs rather than logging artefacts |
| Malicious model or expression | Treat model text as data; do not evaluate source expressions or import executable code |
| SSRF and reference retrieval | No automatic fetching of input canonical URLs; future acquisition service uses explicit hosts, schemes, redirects and private-address policy |
| XML entities / bombs | XML parsing is not a PoC capability; future parsers disable DTDs and external entities, cap expansion/depth/size and test attacks |
| Resource exhaustion | Bound input size, recursion, node and value counts; future API applies time/memory limits and worker cancellation |
| Dependency compromise | Pin resolved dependencies and validator/model digests; review licences; add SBOM and vulnerability gates before production |
| Mapping poisoning | Immutable mapping versions, evidence, approval history, conflict errors and review of clinically consequential changes |
| Prompt injection | Optional AI reads untrusted descriptions as content; no tools, approvals or data access delegated by source text |
| Persistent data leakage | No database by default; outputs are explicit files the operator controls; secure future temporary storage and retention policy |
| Authentication confusion | Clinical data adapters own auth and authorization; conversion library does not infer permission from clinical contents |

Independent validators may normally retrieve packages and terminology. A reproducible offline validation profile must lock these dependencies and record unavailable checks. Do not treat network-disabled terminology validation as a successful terminology check.

Future API contract: versioned endpoints, bounded uploads, structured errors/OperationOutcome where appropriate, correlation IDs that contain no patient identifiers, synchronous limits and cancellable jobs. Authentication, tenant separation and deployment-specific audit retention remain owner decisions before production.

## Milestone 1 implemented boundary

The Java canonical reader accepts local regular UTF-8 files up to 1 MiB, rejects symlinks, duplicate keys, trailing tokens and floating-point JSON tokens, and limits nesting to 48, string length to 65,536 and numeric-token length to 128. Decimal quantities use strings. Schemas and graph checks add bounded arrays, exact versions and reference/invariant validation. Parser exception messages are not emitted by the CLI.

Only three trusted local schemas are loaded, at most 256 KiB each. External schema retrieval is blocked. Source URIs, preserved payloads, patterns and expressions stay inert. Acquisition of fixed, hashed dependencies is an explicit developer command separate from document processing.

Strict planning assessments cannot claim target or clinical success. Required or modifier source constructs remain blocking until a future adapter implements and validates their meaning. A registry approval field is an assertion: the library performs no reviewer authentication and runs no mapping code. Production identity, signatures, clinical governance and supply-chain scanning remain separate gates.

## Definition conversion through Milestone 3

The [forward](../tutorials/milestone2-conversion.md) and [reverse](../tutorials/milestone3-reverse.md) operations add two trusted result schemas. Source definition readers accept bounded decimal tokens with scale and precision checks. The canonical reader still treats decimals as strings. R4 input is limited to 256 KiB, 256 items and 16 levels. Reverse XML is limited to 65,536 UTF-8 bytes and the complete envelope to 1 MiB. Exceeding a limit may refuse the whole input. No source scripts, queries or expressions run. Canonical URLs, coding systems and evidence strings trigger no lookup.

Reverse output includes original fields and untrusted text. Treat the complete result as sensitive. Use private directories and never render raw payloads as HTML or run generated expressions. The CLI emits explicit results to stdout and generic diagnostics on invalid input. Keep real data out of these tools, test caches, continuous integration and version control.

Use verified export. The bridge snapshots source bytes, pins its engineering policy and compares a complete recomputed result before exposing raw XML through the CLI. Replaying a user-specified date or mode authenticates no identity or submission time. A SHA-256 in an incoming plan alone grants no trust. The [reuse planner](../mappings/archetype-reuse.md) requires a separate trusted digest and still grants no clinical authorization.

The [OPT validation runner](../../validation/reverse/) accepts only trusted synthetic fixtures or source-replayed output. It rejects DTDs, blocks external schema access, resolves the published includes from pinned bytes and separates the SDK classpath. The [ADL2 runner](../../validation/archetype/) works from the same private replay and checks its own readback before output. Temporary directories, subprocess timeouts and memory bounds limit exposure. Use trusted, private dependency caches and a protected checkout. These are local developer tools with no isolation for servicing hostile network clients. General XML input, production audit, penetration testing, dependency review and authenticated clinical review remain outside this milestone.

## Milestone 4 local definition processing

Use the [dedicated entry point](../../scripts/formats.py) in a protected checkout. It accepts local UTF-8 regular files up to 1 MiB per source and 4 MiB for replay. The final path component cannot be a symlink. Use a trusted parent directory. SDC review also enforces 256 KiB. Subprocesses run from controlled directories with a 90-second timeout per compiler or reader. Reader Java heaps are capped at 384 MiB. The shared projection limits the graph to 1,024 nodes, the form to 256 items and form depth to 16. Individual readers can be stricter. The JSON Schema registry uses only local resources.

The XML readers refuse DTDs, resolve schemas from pinned bytes and never dereference instance URLs. ADL repositories, expressions and OET dependencies cannot request network access. Use only the typed readers through the coordinator. Supplying a hand-built normalized graph or omitting exclusion flags from an embedded call bypasses reader checks. The projection library is for trusted adapter results.

Reports contain original evidence, hashes, identifiers and potentially identifying text. Keep them out of logs and public repositories. Use private temporary directories and `umask 077`. The fixed-source acquisition commands run separately. Java validator flags disable remote terminology and HTTP at the application level. They supply no system-level network isolation. Use dedicated offline processes for untrusted evaluation. The reference tools are unsuitable for serving arbitrary uploads or patient data.

## Milestone 5 clinical instances

Use the [local CLI](../tutorials/milestone5-data.md) in a trusted checkout with private parent directories, caches, temporary storage and `umask 077`. Only synthetic data is permitted. A fixed patient reference cannot prevent sensitive free text. The envelope contains all answers and identifiers. Treat hashes, review files and traces as sensitive too. Redirect successful output privately and check the exit status. A refusal returns a code and no partial record. Avoid shell tracing, shared directories and CI output containing instance bodies.

- The CLI snapshots local UTF-8 regular files. It rejects final symlinks, duplicate JSON keys, nonfinite numbers, unexpected fields and unsupported structures. Instance and exported resource limits are 256 KiB each. Context is limited to 4 KiB and replay envelopes to 1 MiB. The Java conversion process has a 256 MiB heap and a 45-second subprocess timeout.
- The Java core requires a pinned mapping and replayed model before reading answers. No input selects a network location, classpath or expression. Only selected SDK paths need the additional dependencies. The SDK can attempt class resolution for unexpected type names. Keep type checks, known model hashes and the independent fixture guards in front of deserialization.
- [Response XML](../mappings/instance-xml.md) and [Composition XML](../mappings/instance-composition-xml.md) reject DTDs and unauthorized structures. The Composition reader sends a regenerated restricted tree through a private pipe to the SDK. Schema resolution uses fixed local bytes.
- Verification replays the full request. It cannot authenticate the operator, attest to identity or establish consent. The CLI creates temporary local files and removes them on normal exit. It provides no secure erasure, network sandbox, audit service or host-level isolation. Keep acquisition separate from offline conversion and dispose of the private workspace after use.

## Milestone 6 synthetic SDC operations

The [Java entry point](../../core/src/main/java/org/openehr/bridge/SdcBridge.java) accepts at most 512 KiB per request and per exported resource, 50,000 tokens, a 48-level JSON nesting bound and a 1 MiB result. It checks duplicates, UTF-8, numeric spelling, nulls and supported releases before dispatch. Use this raw-byte boundary. Internal adapters expect previously checked trees. The Java CLI has a 256 MiB heap and a 90-second process timeout. A rejection includes no input text or partial output.

- The [AQL adapter](../mappings/sdc-aql.md) accepts one parameterized read as captured evidence only. Its synthetic EHR binding neither fetches nor authenticates data. It must never be used as an authorization check. The engine has no network configuration, credential store, URL resolver or external expression host.
- The [expression parser](../mappings/sdc-expressions.md) accepts a finite grammar with type, depth, length, cardinality, reference and cycle checks. Preserve rejected sources for review in a private location. Never pass unchecked expression text or a user-supplied classpath to the independent validator.
- A population ID can be recomputed by a caller changing the inputs. Hold the original request and approved policy independently if integrating a trusted session. The demonstration supplies no authenticated session boundary, signature, consent, audit or persistent edit locks.
- FHIR Bundles contain actual transaction instructions. Never submit the examples. Treat exported data, references, hashes, timestamps and expression traces as sensitive. Avoid shell and application logging. Use private files and check process exit codes before use. Only synthetic fixtures belong in CI.

## Milestone 7 semantic review

Use the [raw definition entry point](../../core/src/main/java/org/openehr/bridge/SemanticBridge.java) with synthetic models only. It snapshots 1–8 WT files, one form and an optional ConceptMap at up to 256 KiB each. The catalogue, human decisions and serialized results are limited to 1 MiB each. Exports are limited to 256 KiB. At most 512 pairs enter a discovery. The local CLI applies a 256 MiB heap and a 90-second process timeout. The two input schemas and discovery output schema resolve locally.

Identifiers and paths never request network access. Do not include credentials, private URLs, patient information or real reviewer details in files. Keep model definitions, reports, hashes, catalogue entries and reviewer statements in private storage. CLI refusal codes omit parser text. Detailed review receipts, including blocked receipts, can contain submitted decision text. Check the exit code before using any redirected output. Never render an unescaped JSON string as markup.

The [optional local suggestion interface](../mappings/semantic-advice.md) passes a restricted projection to trusted code. It withholds captions, codes, source paths and identifiers. Its tokens can still be linked to an input by a party with matching data. No outbound service or model is configured. Do not load untrusted provider code. The engine bounds the response to 128 KiB, rejects extra fields and checks the exact request and candidate set. Advice cannot serve as a decision file.

Review requires a separately trusted digest of the exact human decisions and replays discovery against the original definitions. Keep the trust channel separate from incoming files. The synthetic fixture includes a test digest for reproducibility. It grants no clinical authority. Review authentication, signed provenance, revocation and clinical governance remain external.
