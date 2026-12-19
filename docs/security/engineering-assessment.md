# Milestone 10 security and privacy assessment

**Assessment on 2026-12-18 UTC — keep the bridge local and synthetic.** The tested readers, Java operations and workbench can support a supervised demonstration on a trusted single-user Linux host. There is no production security sign-off. An unauthenticated process on the same machine can act as the workbench user. A form, digest, review file or Task cannot establish identity, consent or authority to read or write a record.

## Trust boundaries

Treat every definition, answer, query capture, expression, mapping proposal and review as untrusted data. The operator must trust the checkout, compiled classes, local tools, dependency locks, parent directories, OS account and browser. Check dependencies before processing documents. Use private temporary storage, file permissions restricted to the operator and a runtime environment that denies outbound connections. Keep acquisition and independent validation separate from conversion.

| Boundary | Control in this checkout | Remaining exposure |
|---|---|---|
| Browser to [workbench](../../web/server/serve.py) | IPv4 loopback only. Exact host and port, matching POST origin, a request header, bounded framing, no CORS grant and a fixed file table. [Client requests](../../web/src/api.ts) are same-origin, omit credentials, reject redirects and bypass the browser cache. | Local processes can set those headers. Browser extensions, history, downloads and screenshots are outside application control. Do not expose the listener through a proxy, tunnel or shared service. |
| Files to readers | [Java](../../core/src/main/java/org/openehr/bridge/JsonIO.java) limits local JSON to 1 MiB and 48 nested levels. [Definition](../../scripts/formats.py) and [instance](../../scripts/data.py) entry points take bounded snapshots. The OPT [Java reader](../../formats/java/OptReader.java) also disables DTDs, external DTD and schema access, XInclude and entity expansion. | Smaller limits vary by route. Use the documented raw input entry points. Internal adapters can assume an already checked tree. Trusted caches and parent directories remain essential. |
| Documents to execution | To limit server-side request forgery (SSRF), the generic converters treat model URLs as identifiers without fetching them. [SDC expressions](../../core/src/main/java/org/openehr/bridge/SdcExpressionPath.java) have a typed grammar with length, token and nesting limits. [Optional advice](../../core/src/main/java/org/openehr/bridge/SemanticAdvice.java) projects eligible targets to scoped tokens, evidence classes and scores. The demonstration uses a local test double. | Tokens and hashes can be linkable. A custom provider would execute trusted code in the caller's process. No external AI, tool delegation or automatic approval was tested or authorized. Keep downloaded text inert in downstream viewers. |
| Inputs to results | The HTTP handler suppresses request logs. The [core launcher](../../scripts/core.py) now suppresses invalid argument text and command details in timeout and launch exceptions. The [worker](../../web/server/Workbench.java) maps failures to named codes. | A successfully produced report can contain original text, answers, identifiers, paths, raw XML or proposed decisions, **including when the report says blocked**. Shell history, process arguments, JVM crash output and redirected files need separate protection. Never log bodies or put sensitive values in filenames. |
| Local data to clinical systems | [AQL](../../core/src/main/java/org/openehr/bridge/SdcAql.java) checks a supplied capture for a fixed synthetic subject, query and template. [SDC](../../core/src/main/java/org/openehr/bridge/SdcBridge.java) produces local drafts and previews. | A transaction Bundle contains actual create instructions. Never forward it. A local store rehearsal or SDK check cannot establish live CDR retrieval, patient matching, record-level authorization, consent or safe writes. |

The [optional Helsenorge profile](../mappings/helsenorge.md) has its own explicit checks. Its Task inspection does not authenticate a sender, grant access, resolve a recipient or deliver anything. [Profile-specific observations](../research/milestone9-validation.md) do not determine generic FHIR or openEHR policy.

## Executed controls

**All 10 focused tests passed** on Linux with OpenJDK 21.0.13, Python 3.12.14, lxml 6.1.1 and the [locked Java classpath](../../core/dependencies.sha256) including Jackson core and databind 2.22.4. The existing [10 QuestionnaireResponse XML tests](../../validation/instances/xml/test_adapter.py) also passed. Inputs were synthetic. These were local engineering checks without a live endpoint, patient data or an external provider.

| Test group | Observed result |
|---|---|
| Reference handling | A private copy of the canonical schema validated the Boolean fixture. Adding an HTTPS reference to the copy returned `schema:model:unavailable`. A synthetic Questionnaire retained its HTTPS canonical in discovery. A query parameter in that identifier caused `UNSAFE_IDENTIFIER`. |
| Advice and prompt injection | A caption asking to approve the family-history alternative reached the [history discovery](../../examples/semantic/history/) intact. The projected request withheld the caption marker and canonical. Only the personal-history candidate remained eligible and the result required human review. |
| SDC and CDR isolation | Captured AQL, population, Composition creation, expression evaluation and both transaction previews reported synthetic mode, no persistence and no clinical approval. An added AQL endpoint and a changed subject were refused. The expression engine refused `resolve()`, excessive nesting and an unsupported language. Repeating the clean request returned the original result. |
| Input limits | The valid expression request padded to 512 KiB produced the same resource. One byte more failed. At depth 48 and 50,000 tokens the parser passed deliberately incomplete objects to release checks. At 49 and 50,001 it refused them. Duplicate keys, 128 seeded truncations and 128 seeded invalid UTF-8 edits also failed at parsing. |
| XML and acquisition | Harmless internal entities and an inert external URN in DTD declarations were refused before the observed lxml document parse in all four Python paths for OPT, OET, Composition and QuestionnaireResponse. A valid OET with no cached schema reached the parser and failed with `OET_SCHEMA_UNAVAILABLE`. The acquisition opener was never built. |
| Diagnostics and temporary files | An invalid core argument was withheld. Simulated child timeout, launch failure and nonzero checked exit produced fixed messages. Test doubles wrote synthetic input inside six distinct restricted work directories across the default and optional worker paths. Success, refusal and simulated timeout all removed those directories. The parent environment marker stayed out of the child environment. |

The [Java harness](../../validation/readiness/security/BoundaryChecks.java) installs a name resolver and a proxy selector only inside private test JVMs. They fail on use. Neither reported an attempt during the exercised operations. These hooks observe selected Java APIs. They cannot detect every socket, numeric address, native library, child process or browser request. They provide no operating-system egress control.

The [Python tests](../../validation/readiness/security/test_controls.py) instrument the XML parse boundary and simulate specific worker failures. Files can survive a host crash. Per-command work directories also differ from the private compiler directory that can live as long as the server. See the separate [workbench and browser checks](../research/milestone8-validation.md), [instance checks](../research/milestone5-validation.md) and [semantic controls](../research/milestone7-validation.md) for wider coverage.

### Workbench worker output

The original supervisor checked the reply size only after buffering all worker output. A faulty worker could exhaust server memory before the check. The [server](../../web/server/serve.py) now feeds stdin and drains stdout concurrently using nonblocking pipes. It accepts at most 6 MiB and reads at most one extra byte to detect overflow. One monotonic deadline covers the transfer and process exit. On overflow or timeout it sends `SIGKILL` to the private process group and waits for the direct child.

The [default loopback suite](../../web/server/test_server.py) passed 12 tests and skipped two optional reader tests. A second run with the patched readers enabled passed all 14 tests. A synthetic worker wrote 5 MiB before consuming 1 MiB of binary input and returned the combined 6 MiB exactly. A worker holding stdout open after one excess byte produced HTTP 500. Another closed stdout and stayed alive until the deadline, producing HTTP 504. In both cases the tests confirmed a group termination signal, a reaped direct child, an available command slot, removal of the private run directory and a fixed error without partial output or request logs.

The pipe limit bounds the bytes read by the supervisor. Nested readers, decoded objects and native allocations still consume memory. These tests establish neither a system-wide memory ceiling nor recovery after an abrupt server shutdown.

### Reproduce offline

Use the [development prerequisites](../tutorials/developer-onboarding.md), including the [locked Python packages](../../scripts/schema-requirements.txt) and previously acquired Java dependencies in `.cache/m2` or `BRIDGE_M2`. Use a private temporary directory outside the checkout. Run from the repository root.

```sh
umask 077
python3 scripts/core.py build
python3 -B validation/readiness/security/test_controls.py -v
python3 -B validation/instances/xml/test_adapter.py -v
python3 -B web/server/test_server.py -v
```

The focused runner compiles only its probe against the prebuilt core. Missing dependencies or a missing core build must fail the run. The separate server suite starts an ephemeral loopback listener. Neither check requires cache acquisition or an SDK service.

## Evidence required before expanding access

1. **Clinical system owner and privacy lead** must define permitted data, purpose, legal basis, identity matching, consent, retention and deletion. Require explicit, auditable record access and separate authorization for submission. Demonstrate denial for the wrong user, patient, tenant, role and expired authorization on separately approved infrastructure.
2. **Security and operations teams** must verify isolation of untrusted readers and caches, denied runtime egress, memory and CPU ceilings, cancellation, cleanup after abnormal termination and audit redaction under real deployment conditions. Demonstrate that logs, backups, telemetry and crash artefacts cannot expose submitted values. Review browser controls and client storage on the target platform.
3. **Engineering and model governance** must authenticate reviewers, bind decisions to immutable source and policy versions and exercise revocation and rollback. Require independent security review, dependency remediation and licence checks for the actual release. Keep [existing safeguards](security.md) and the synthetic-only boundary until the owner approves a change.

Passing these regressions alone provides no penetration-test result, compliance certification, clinical validation or permission to deploy.
