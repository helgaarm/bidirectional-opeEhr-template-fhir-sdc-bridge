# Workbench validation record

On 2026-12-18 the synthetic workbench was built from the locked npm installation on Linux with OpenJDK 21.0.13, Python 3.12.14, Node 24.22.3 and npm 11.19.1. Playwright 1.66.1 controlled headless Chromium 156.0.8078.79. Browser tests used the built React bundle, a real loopback server and actual conversion workers.

| Layer | Observed results | Scope |
|---|---|---|
| [Java reference library](../../core/) | 5,095 checks passed | Existing M1–M7 contracts and regressions |
| [Java command worker](../../web/server/WorkbenchTests.java) | 144 checks passed | Byte identity, refusals, typed commands, expressions and review trust |
| [HTTP and optional readers](../../web/server/test_server.py) | 10 tests passed including the worker suite | Headers, redaction, paths, limits, timeouts, all five reader modes and two exact candidate exports |
| [TypeScript](../../web/src/) | Strict build and 25 tests passed | Mapping joins, exact numeric text, UTF-8, previews, semantic reviews and return comparisons |
| [Chromium](../../web/e2e/) | 16 scenarios passed with `BRIDGE_TEST_FORMATS=1` | Form behaviour, UI access controls, keyboard use, phone widths, file import, real downloads and round trips |
| [HL7 checks](workbench-fhir-validation.md) | Three staging tests passed and the published [evidence](../../validation/workbench/fhir/evidence.json) reproduced byte for byte | Four R4 resources, zero errors, six warnings and one information message. Three malformed controls failed as expected. |
| [npm lock](../../web/package-lock.json) | Clean offline install reproduced the JS and CSS filenames. Full npm audit reported zero known vulnerabilities at check time. Production CycloneDX generation succeeded. | Package metadata at that time. This does not cover all languages, browsers or platform dependencies. |

The bundler warns about two Lucide `use client` directives. All rendering here is client-side. Neither SSR nor React Server Components are used. The notice bundle includes the installed licence texts. The [screenshots and walkthrough](../tutorials/milestone8-workbench.md) use synthetic fixtures. Desktop inspection at 1280, 1400 and 1440 pixels and mobile inspection at 390 pixels complement the tests. These checks are limited to Chromium. No formal accessibility, production security or clinical audit is implied.

## Positive and negative observations

- The [vital signs model](../../web/examples/vital-signs.json) produced a draft with SHA-256 `e8faf6fb8beeccdfff861800cc97f014d834673b385046b10c9e330af7a8e719`. The manifest projects 13 of 14 nodes. The 22 findings include the coded body-position omission and lost unit constraints. Editing a proposal left the verified Questionnaire hash unchanged. Strict conversion removed target and response access.
- On a fresh return trip, 13 nodes aligned, one had no target and 11 appeared only in the proposed graph. The reader did not reimport the returned XML on that path. On the medicines path, the optional reader reimported draft OPT XML and a new Questionnaire aligned with six original items. Neither result proves clinical equivalence.
- The medicines browser export reproduced [the independently checked ADL2 candidate](../../validation/archetype/intake.adls). Server tests reproduced the [second candidate](../../validation/archetype/complex.adls) too. Strict, stale, malformed and R5 inputs to the candidate operation were rejected. A translated ADL 2 definition produced a Bokmål R4B draft. These cases do not establish national profile compliance.
- Both downloaded response drafts matched the exact validator inputs. The unlinked vital signs case passed a base-resource check even with a deliberately incorrect group ID. The linked measurements case preserved `171.20` and integer zero. The validator rejected the linked wrong-type control. Warnings concern missing narratives and offline language checks. See [individual findings](workbench-fhir-validation.md).
- The SDC session calculated the read-only total, rejected stale disabled answers and recovered after an explicit correction. Other tests checked read-only inheritance, repeat limits, zero, false, unsupported controls, catalogue versions, withheld proposals and refusal to re-export with a changed review digest.

## Repeat the checks

Use the [server prerequisites](../../web/server/README.md). From the repository root with the dependency caches available, run the following commands.

```sh
python3 scripts/core.py test
npm ci --prefix web --ignore-scripts --no-fund --no-audit
npm run build --prefix web
npm test --prefix web
python3 -B web/server/test_server.py -v
# Acquire Playwright Chromium in advance or set BRIDGE_CHROMIUM to an installed executable.
(cd web && npx playwright install chromium)
npm run e2e --prefix web
python3 scripts/check-docs.py
```

The [browser workflow](../../.github/workflows/workbench.yml) uses the default server, checks the optional controls are disabled and runs 15 scenarios. To repeat the complete local path, prepare the [native reader prerequisites](../tutorials/milestone4-formats.md) first. Keep the cache environment variables set and run one browser suite at a time. Playwright starts a private server on `127.0.0.1:4184`.

```sh
BRIDGE_TEST_FORMATS=1 python3 -B web/server/test_server.py -v
BRIDGE_TEST_FORMATS=1 npm run e2e --prefix web
python3 validation/workbench/fhir/test_check.py -v
# Prepare the pinned validator cache first, then compare the deterministic evidence.
python3 scripts/validate-questionnaires.py --fetch-only
python3 validation/workbench/fhir/check.py > .cache/workbench-fhir.json
cmp .cache/workbench-fhir.json validation/workbench/fhir/evidence.json
(cd web && npm sbom --omit=dev --sbom-format=cyclonedx) > .cache/workbench.cdx.json
npm audit --prefix web --audit-level=high
```

Do not use private definitions or clinical data in CI. The [independent R4 workflow](../../.github/workflows/fhir-validation.yml) runs validation separately from the browser. The checked-in goldens couple the two tests. A new export requires a deliberate review of both the exact bytes and the independent findings.
