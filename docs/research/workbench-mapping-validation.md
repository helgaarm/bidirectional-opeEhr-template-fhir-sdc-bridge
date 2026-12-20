# Integrated mapping implementation checks

PR #19 implements the [mapping specification](../specifications/workbench-mapping.md) within the existing workbench. The [walkthrough](../tutorials/workbench-mapping.md) describes the supported user flow. These checks establish local synthetic behaviour, not clinical approval or independent native conformance.

## Implementation and acceptance scope

| Specification | Implementation and checks |
|---|---|
| A01, A03, A07, A21–A23 | One Workspace, independently imported definitions, model aliases, separate directional routes, qualified binding uses and existing `Binding`/registry references. Browser cases exercise exact source retention, independent imports, semantic-review handoff and navigation. |
| A02, A04–A05, A11–A12, A16 | Core direction enforcement, model identity and revision locks, per-route coverage, separate capability/review, definition-only packages and evidence tied to immutable revisions. Core and browser controls reject stale locks and one-way reversal. Frontend controls distinguish partial field coverage and a failed return. |
| A06, A19 | Supported unknown definitions, existing generated pairs and Questionnaire projection. Report-only observation returns structural occurrences without values, defaults or inferred constraints. Browser checks preserve missing publisher identity and avoid a conformance claim. |
| A08–A10, A13, A20 | Both existing Measurement notes and Medicines agreements, changed synthetic answers, typed values, scale, repeated parents/order, missing context, completed-only response policy and actual-target return tests. Grouped batches require all aliases in each explicit event and reject conflicting subjects or event times. |
| A14–A15, A17–A18 | Bounded closed requests, redacted refusals, fixed warnings, unavailable capabilities, empty target, invalid nested warning, stale asynchronous replies and existing workbench regression tests. Optional independent readers are separate from base browser tests. |
| A24 | Atomic multiple-output package, complete receipt and per-output verification. Tests remove, reorder, replace and swap outputs, including byte-identical outputs from different events. One failure withholds all exports. General clinical split/merge execution is unavailable. |
| A25 | Seven closed Draft 2020-12 schemas, Java runtime checks and generated Java/TypeScript/.NET types. Schema generator, fixtures and example reproduction run through the existing workflows. Legacy schemas and admitted data policies remain unchanged. |

The core tests are in [MappingWorkbenchTests](../../core/src/test/java/org/openehr/bridge/MappingWorkbenchTests.java), the transport tests in [test_server.py](../../web/server/test_server.py), the frontend checks in [model.test.mts](../../web/src/mapping/model.test.mts) and the end-to-end cases in [mapping.spec.ts](../../web/e2e/mapping.spec.ts). Imported canonical bindings can be referenced and checked. Editing a binding use does not author a new executable transformation or confer review authority.

## Reproduce locally

Use the toolchain and prepared caches in the [server guide](../../web/server/README.md). No external data service is involved. Run from the repository root:

```sh
python3 scripts/workbench-mapping-schemas.py --check
python3 scripts/workbench-mapping-examples.py --check
python3 scripts/generate-contracts.py --check
python3 -IB scripts/check-schemas.py -v
bash scripts/check-contracts.sh
python3 scripts/core.py test
npm run build --prefix web
npm test --prefix web
python3 -B web/server/test_server.py -v
npm run e2e --prefix web
python3 -IB validation/notice/test_warning.py -v
python3 -IB validation/notice/check_clients.py
python3 -IB validation/readiness/clinical/test_coding.py -v
python3 scripts/check-docs.py
```

The contract checks need .NET 10 as well as Java and Node. Playwright needs an installed Chromium; `BRIDGE_CHROMIUM` can select its executable. The server and browser tests bind only local loopback ports. `BRIDGE_TEST_FORMATS=1` additionally requires the separately prepared native-reader caches.

## Verified results and limits

All **38 Java suites** pass, including **377 mapping assertions**. The full frontend unit suite passes **41 tests**, and all **48 Chromium end-to-end cases** pass, including 11 new mapping cases. The full browser run used the standard timeout and completed in 11.3 minutes with no skips; an initial abbreviated 30-second test run timed out under concurrent load. The schema suite passes **13 tests**, and transport round trips cover **34 fixtures per language** in Java, TypeScript/Node and .NET. The normal worker/server suite runs **19 tests: 17 pass and two optional-reader cases are skipped**; the updated incomplete-batch and conflicting-context case also passes independently. The fixed-warning suite passes five tests, and each of the three notice helpers passes 30 checks.

An additional **26 notice tests** pass. HL7 Validator **7.0.10** replays the base notice, explicit profile, and membership/narrative checks for R4, R4B and R5 using the checksum-locked cache, without outbound terminology requests. All three generated evidence documents match the existing references byte for byte. The base notice retains zero errors and the documented two warnings in R4/R5 and three in R4B; the profile controls reject all 30 altered notices per release. This verifies the unchanged notice separately from native clinical-instance conformance. No notice profile or evidence file was changed.

Two clean builds reproduce **154 Java class files**, **six browser files** and the unchanged reference conversion. All **174 offline readiness and related tests** pass; bundle verification, isolated reader-import checks and seven benchmark cases also pass. The reviewed [readiness assessment](../../validation/readiness/assessment.json) retains the existing production and redistribution refusals, and both refusal commands return the expected exit code 2. No external terminology, optional native conversion, connected CDR or independent native-instance conformance result is newly claimed for this mapping layer. The adapters reuse the existing native conversion agreements without changing their model or clinical scope.

The synthetic packages are regenerated from the locked inputs by [workbench-mapping-examples.py](../../scripts/workbench-mapping-examples.py). They contain definitions, mapping agreements and directional registrations. Trial records and execution context are served separately from the existing fixtures; they are not embedded in resumable packages. Dependencies, compiler outputs and browser traces are excluded from source control.

## Demo and guide refresh

The [guided demo](../tutorials/workbench-demo.md), expanded Help and example chooser reuse the existing mapping flow. The 41 frontend unit tests and all 20 mapping/workbench Chromium cases pass after this update. The Help case uses a 390 px viewport and verifies keyboard navigation, saving the current package, cancellation and a failed import while preserving the active route and unsaved answers.

A separate browser walkthrough checks the documented filenames and native output, package reopening, both directions, actual-target return, one-way revision, batch outputs and report-only inspection followed by definition generation. The guide screenshots use synthetic inputs and report date `2026-12-18`. Help, the chooser, Mapping and Report also fit a 390 px viewport.

The server suite again reports 17 passes and two optional-reader skips. All 11 assessment tests and both expected refusal gates pass. Two clean builds match the tested browser bundle; all 154 Java classes and the reference conversion remain byte-identical. Only the index, JavaScript and CSS outputs changed. The reviewed readiness refresh changes only the source digest and build evidence. Local links in 225 Markdown documents and all 311 JSON files pass the documentation check.
