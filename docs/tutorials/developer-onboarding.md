# Developer onboarding

Read [AGENTS.md](../../AGENTS.md) and [current status](../../PROJECT_STATUS.md). Approval covers Milestone 9. Later milestones, merges and releases require authorization.

1. Check out `milestone-9/norwegian-interoperability` or its reviewed successor. This draft builds on Milestone 8.
2. Use Java 21, Python 3, Node 24 and .NET SDK 10.0.405 for the tested toolchain. Core acquisition also needs curl. The old PoC uses Node 22 or later.
3. Run `python3 scripts/core.py --fetch test` once to acquire seven pinned runtime JARs. Subsequent runs omit `--fetch`. Use `--m2 PATH` for an existing verified cache. The helper invokes the JDK compiler module directly and needs no Maven installation.
4. Follow the [canonical contract guide](../specifications/canonical-model-v1.md) to validate, assess, regenerate definitions and run independent schema and cross-language checks. Install the hash-locked Python test requirements in a Python 3.12 Linux x86-64 virtual environment; the supplied wheel hashes are platform-specific.
5. Run `node --test tests/poc.test.mjs`, `python3 scripts/check-docs.py` and `python3 scripts/generate-contracts.py --check` before submitting changes.
6. Follow the [comparison guide](../comparison/decision.md) and per-language instructions to reproduce parser observations. Keep public model downloads and generated derivatives in a private cache outside source control. The default canonical CI rechecks committed evidence and synthetic cases; it does not silently rerun the public clinical-model experiments.
7. [Build the workbench and serve it on loopback](../../web/server/README.md). Use [these checks](../research/milestone8-validation.md) for Java worker, TypeScript, Chromium and independent validator changes. Restart the server after rebuilding assets. The Vite development server cannot run the bridge operations.

8. Reproduce both the [forward](milestone2-conversion.md) and [reverse](milestone3-reverse.md) examples. Run `python3 scripts/check-reverse.py -v` and `bash scripts/check-conversion-integrations.sh` after building the Java classes and installing test tools.
9. Reproduce the [independent validation workflow](../../.github/workflows/reverse-validation.yml) with a dedicated `COMPARISON_CACHE` outside the checkout. Review [differences](../research/roundtrip-results.md) before changing a golden file or lock.
10. Run the [Milestone 4 guide](milestone4-formats.md) and [multi-release checks](../research/milestone4-validation.md). The [formats workflow](../../.github/workflows/formats.yml) explicitly downloads a pinned EHRbase temperature model into a private temporary directory for the reader tests. Keep that model and its derivatives outside the checkout.
11. Run the [synthetic data walkthrough](milestone5-data.md) and [instance checks](../research/milestone5-validation.md). Keep the exact mapping, context, model and decimal-preserving data bytes together. Never substitute patient records.
12. Run the [SDC walkthrough](milestone6-sdc.md), [cross-language examples](../../examples/sdc-clients/) and [validator checks](../research/milestone6-validation.md). Keep FHIR transaction previews in private temporary storage. Never submit them to a server.
13. Run the [semantic mapping walkthrough](milestone7-semantic.md) and [offline checks](../research/milestone7-validation.md). Review the exact definitions, competing alternatives, decision digest and existing consumer before changing a test mapping. Keep the synthetic approval fixture separate from any governance process.
14. Run the [Norwegian review walkthrough](milestone9-helsenorge.md) and [test matrix](../research/milestone9-validation.md). Preserve the separation between the offline Java module, operator-facing panel and independent validation packages.
15. Reproduce [paired authoring evidence](../research/authoring-validation.md#reproduction) and [clinical constraint checks](../specifications/clinical-model.md#reproduce-the-engineering-checks). Use the exact model and sample versions. Keep both writer refusals for scoped definitions.

The canonical CI workflow uses pinned action commits, a hashed Java runtime classpath, a locked TypeScript compiler and hash-locked Python dependencies. It compiles all three contract representations. Separate workflows exercise the discovery PoC, independent base R4 validation and reverse model checks.

Repository layout reflects actual implementation: `core/` is the Java reference library; `schemas/` defines contracts; `contracts/` contains generated types and transport tests; `comparison/` contains runners and factual observations; `examples/` contains synthetic models and reports; `poc/` retains the discovery experiment; `scripts/` contains bounded acquisition/build/check helpers.

Keep contract validation, source-standard validation, graph invariants, target conformance, behaviour and clinical review distinct. Passing one layer cannot substitute for another. Do not log clinical documents, execute arbitrary source expressions or infer clinical terms from labels.
