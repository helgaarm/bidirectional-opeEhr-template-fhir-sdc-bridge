# Security and privacy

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
