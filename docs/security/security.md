# Security and privacy — discovery baseline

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
