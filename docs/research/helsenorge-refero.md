# Offline Helsenorge Refero browser checks

**Refero 26.0.14 renders the three synthetic Questionnaires, but a new response loses version and language and can introduce a Boolean answer before any interaction.** The [test](../../validation/helsenorge/refero/test.mjs) checks those differences explicitly. On 2026-12-18 UTC all 33 scenarios reproduced the observations below, eleven each for [Bokmål](../../examples/helsenorge/nb/), [Nynorsk](../../examples/helsenorge/nn/) and [English](../../examples/helsenorge/en/).

## Observations

Each original Questionnaire (Q) has two nested groups, an optional Boolean and an optional comment. Each supplied in-progress QuestionnaireResponse (QR) has the Boolean answered and omits the comment item. The [React host](../../validation/helsenorge/refero/mount.jsx) mounts the released Refero component with its own exported Redux store. Playwright checks the localized headings at levels 2 and 3, exact accessible control names, visibility and input values. It reads the in-memory QR using Refero's `getFormData` before and after keyboard toggles and text entry. Checks cover resource type, status, canonical, language, both levels of group nesting, link IDs, text, item order and typed answers.

| Input | Default rendering and initial QR | With `syncQuestionnaireResponse` enabled |
| --- | --- | --- |
| Original Q alone | Both controls. The unchecked Boolean already has `valueBoolean: false`. The QR uses the unversioned Q URL and omits language. | Untested |
| Original Q and supplied QR | Checked Boolean. The omitted comment is unavailable for entry. | Both controls, checked Boolean and blank comment |
| QR with only the comment answered, Boolean item omitted | Only the populated comment | Both controls. Refero inserts `false` for the omitted Boolean. |
| QR with Boolean item present but no answer, comment item omitted | Unchecked Boolean with **no answer**. Comment unavailable. | Both controls. Boolean remains unanswered. |
| QR without any items | Neither control | Both controls. Refero inserts `false`. |
| Q alone with Boolean changed to required | The same initial `false` and missing language and version as for the optional Boolean | Untested |
| Q alone with comment enabled only when the Boolean is true | Initially hidden. Checking reveals the field. Unchecking removes the entered answer from QR state. Checking again reveals a blank field. | Untested |

The first two rows use the checked-in resources unchanged. The remaining controls use in-memory copies. Each changed Q gets a distinct URL and no resource ID. Every supplied QR retained `language` and `url|version` in these tests. Every observed QR remained `in-progress`. The sync option can restore omitted fields but does not reliably preserve missingness. In particular, the identical unchecked appearance covers both an unanswered item and an explicit negative answer. Keep the source bytes and require independent evidence of user intent before accepting answers from a filler.

## Reproduce

The environment used Linux, Node 24.22.3, npm 11.19.1, React 19.3.1, Playwright Core 1.66.1 and system Chromium 156.0.8078.79. Use a trusted checkout. From the repository root prepare a private npm cache once, with network access only for package acquisition.

```sh
cache=$(mktemp -d)
npm ci --prefix validation/helsenorge/refero --cache "$cache" --ignore-scripts --no-audit --no-fund
```

Reuse that cache on the same platform. The first command below repeats the clean install offline. Set `BRIDGE_CHROMIUM` to another installed Chromium executable if needed.

```sh
npm ci --prefix validation/helsenorge/refero --cache "$cache" --offline --ignore-scripts --no-audit --no-fund
BRIDGE_CHROMIUM=/usr/bin/chromium npm test --prefix validation/helsenorge/refero --cache "$cache" --offline
```

A passing run ends with `33 Refero scenarios passed`. The runner checks SHA-256 for all six input files before passing each pair to the browser. Vite bundles in memory. Playwright fulfils the document, JavaScript and CSS once each from memory at a synthetic `.invalid` origin. Each language has a fresh offline browser context with service workers blocked. All other routed requests are rejected and fail the test. The local worker uses a blob URL. Form submission is blocked by content security policy, action buttons are omitted and save, cancel and submit callbacks fail the run. The component's `authorized` flag selects interactive mode locally. No login, server, credentials, model-supplied URL resolution, response files or screenshots are involved.

## Versions and limits

The public [npm registry](https://registry.npmjs.org/@helsenorge%2frefero) dates [26.0.14](https://registry.npmjs.org/@helsenorge/refero/-/refero-26.0.14.tgz) to 2026-12-15. On 2026-12-18 the archive matched registry integrity and SHA-256 `27fdd62a437382dbd5aeb9059cc02109be9c1500ed8f0b7c91e454dc4b1453f5`. Its `LICENSE.md` states MIT, copyright 2017–2022 Norsk Helsenett SF. The [standalone npm lock](../../validation/helsenorge/refero/package-lock.json) records versions and integrity for the test dependencies. Other Helsenorge packages in the lock declare MIT. The transitive `fhirpath` and `@lhncbc/ucum-lhc` packages carry separate licence notices, including potential [UCUM](https://ucum.org/license) and [LOINC](https://loinc.org/terms-of-use) content terms. npm warns about deprecated transitive `lodash.get` 4.4.2. No third-party packages, fonts, terminology tables or generated bundles are redistributed here.

This exercise concerns the public component, with an empty host resource dictionary and no host-supplied date locale. It checks form labels. Translation quality, host messages, date formatting, required-field enforcement on submission and final QR serialization remain untested. The [examined Structor snapshot](helsenorge.md#tools-and-multilingual-exchange) uses Refero 24.1.2. Neither that build nor NHN's deployed filler, importer, assignment or delivery services were exercised. See the [separate HL7 validation results](helsenorge-validation.md) for the exact checked-in instances and problems with the draft SDF profiles. Browser success establishes no national conformance or acceptance.
