# Developer onboarding

Read [AGENTS.md](../../AGENTS.md) and [current status](../../PROJECT_STATUS.md). Milestone 1 is approved; later milestones, merges and releases require authorization.

1. Check out the Milestone 1 branch or its reviewed successor. It is stacked on the discovery branch until those changes are merged separately.
2. Use Java 21, Python 3, Node 24 and .NET SDK 10.0.405 for the tested toolchain. Core acquisition also needs curl. The old PoC uses Node 22 or later.
3. Run `python3 scripts/core.py --fetch test` once to acquire seven pinned runtime JARs. Subsequent runs omit `--fetch`. Use `--m2 PATH` for an existing verified cache. The helper invokes the JDK compiler module directly and needs no Maven installation.
4. Follow the [canonical contract guide](../specifications/canonical-model-v1.md) to validate, assess, regenerate definitions and run independent schema and cross-language checks. Install the hash-locked Python test requirements in a Python 3.12 Linux x86-64 virtual environment; the supplied wheel hashes are platform-specific.
5. Run `node --test tests/poc.test.mjs`, `python3 scripts/check-docs.py` and `python3 scripts/generate-contracts.py --check` before submitting changes.
6. Follow the [comparison guide](../comparison/decision.md) and per-language instructions to reproduce parser observations. Keep public model downloads and generated derivatives in a private cache outside source control. The default canonical CI rechecks committed evidence and synthetic cases; it does not silently rerun the public clinical-model experiments.

The canonical CI workflow uses pinned action commits, a hashed Java runtime classpath, a locked TypeScript compiler and hash-locked Python dependencies. It compiles all three contract representations. The old PoC has a separate offline workflow. Independent HL7 validation is an explicit script described in the [PoC guide](proof-of-concept.md); it is not a canonical-model conformance check.

Repository layout reflects actual implementation: `core/` is the Java reference library; `schemas/` defines contracts; `contracts/` contains generated types and transport tests; `comparison/` contains runners and factual observations; `examples/` contains synthetic models and reports; `poc/` retains the discovery experiment; `scripts/` contains bounded acquisition/build/check helpers.

Keep contract validation, source-standard validation, graph invariants, target conformance, behaviour and clinical review distinct. Passing one layer cannot substitute for another. Do not log clinical documents, execute source expressions or infer clinical terms from labels.
