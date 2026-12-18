# Developer onboarding

Read [AGENTS.md](../../AGENTS.md) and [current status](../../PROJECT_STATUS.md) before changing scope. Milestone 0 is a local experiment and research package. Proposed library versions are not installed production dependencies.

1. Clone the repository and check out the discovery branch or its reviewed successor.
2. Use Node.js 22+ for the PoC and Python 3 for documentation checks. The external validation script also needs Java 17+, Bash, curl, tar, SHA-256 tooling and GNU timeout; see the PoC guide for the exact environment tested.
3. Run `node --test tests/poc.test.mjs` and `python3 scripts/check-docs.py` from the repository root.
4. Follow the [PoC guide](proof-of-concept.md) for the synthetic example, real-source acquisition and independent FHIR checks. Use a private local cache outside source control for downloaded models and validator packages.
5. Review reports and losses before inspecting values. A valid R4 resource is not evidence that all source constraints survived.

The offline GitHub Actions job runs unit/CLI/security-boundary tests and local documentation checks. Independent validation is an explicit script using pinned downloads; it is not silently represented as part of offline CI. Future conformance, container, SBOM, vulnerability, licence, UI and CDR jobs are tracked in the [backlog](../architecture/roadmap.md).

Repository layout reflects actual work: `poc/` contains the experiment, `examples/poc/` contains original synthetic inputs and expected output, `tests/` contains executable tests, `scripts/` contains reproduction tools, `mappings/` contains draft rule records and `docs/` contains evidence and proposals. No production API, web application or SDK is implied by these directories.

Java, JavaScript/Node.js and .NET integration examples consume the same local PoC contract. Native production implementations require the approved comparison spike and independent fixtures; do not fork the mapping semantics into three inconsistent engines.
