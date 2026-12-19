# Offline Helsenorge Refero browser checks

**Refero 24.1.2 and 26.0.14 both inserted `false` before any interaction. Each fresh response omitted the form version and language.** The [Structor snapshot](https://github.com/helsenorge/structor/blob/d177a787cb1dd718094296f07e85e97526e3f55a/web/package.json#L29-L33) pins 24.1.2 and [enables sync in preview](https://github.com/helsenorge/structor/blob/d177a787cb1dd718094296f07e85e97526e3f55a/web/src/components/Refero/FormFillerPreview.tsx#L140-L165). Only **26.0.14** remains available for browser checks.

The original comparison on 2026-12-18 UTC recorded 36 of 36 scenarios on each release, twelve each for [Bokmål](../../examples/helsenorge/nb/), [Nynorsk](../../examples/helsenorge/nn/) and [English](../../examples/helsenorge/en/). The Milestone 10 security follow-up repeated all 36 and the additional checks with the [26.0.14 test](../../validation/helsenorge/refero/test.mjs) on the same date. Passing includes reproducing unsafe defaults. The 24.1.2 results below are historical.

## Retired browser comparison

Do not install or run the 24.1.2 replay. Its exact DOMPurify 3.3.2 peer and transitive csv-parse 4.16.3 dependency accounted for [20 advisory matches](../security/advisory-scan.md). The latter came through `@lhncbc/ucum-lhc` 5.0.4, which requires csv-parse 4.x. Forcing the patched versions would violate those requirements. The active 26.0.14 lock resolves DOMPurify 3.5.1 and csv-parse 7.0.3 through compatible dependencies. The runner rejects the former `--structor` option. A [separate mapper check](../../validation/helsenorge/structor/README.md) exercises the pinned Structor helpers without a renderer.

For inspection only, Git revision `0038b74fb0364858ad98e4e394d8eaf59e0b0a88` preserves the [original comparison](https://github.com/helgaarm/bidirectional-opeEhr-template-fhir-sdc-bridge/blob/0038b74fb0364858ad98e4e394d8eaf59e0b0a88/docs/research/helsenorge-refero.md), harness and both locks. The retired `validation/helsenorge/refero/structor/package-lock.json` has SHA-256 `2f59195868189bf53bdd347f1a62a37a3f695e38972069924597ac0b5fece515`.

## Observations

Each original Questionnaire (Q) has two nested groups, an optional Boolean and an optional comment. Each supplied in-progress QuestionnaireResponse (QR) has the Boolean answered and omits the comment item. The [React host](../../validation/helsenorge/refero/mount.jsx) mounts the released Refero component with its own exported Redux store. Playwright checks the localized headings at levels 2 and 3, exact accessible control names, visibility and input values. It reads the in-memory QR using Refero's `getFormData` before and after keyboard toggles and text entry. Checks cover resource type, status, canonical, language, both levels of group nesting, link IDs, text, item order and typed answers.

| Input | Default rendering and initial QR | With `syncQuestionnaireResponse` enabled |
| --- | --- | --- |
| Original Q alone | Both controls. The unchecked Boolean already has `valueBoolean: false`. The QR uses the unversioned Q URL and omits language. | Same initial `false`, unversioned URL and missing language |
| Original Q and supplied QR | Checked Boolean. The omitted comment is unavailable for entry. | Both controls, checked Boolean and blank comment |
| QR with only the comment answered, Boolean item omitted | Only the populated comment | Both controls. Refero inserts `false` for the omitted Boolean. |
| QR with Boolean item present but no answer, comment item omitted | Unchecked Boolean with **no answer**. Comment unavailable. | Both controls. Boolean remains unanswered. |
| QR without any items | Neither control | Both controls. Refero inserts `false`. |
| Q alone with Boolean changed to required | The same initial `false` and missing language and version as for the optional Boolean | Untested |
| Q alone with comment enabled only when the Boolean is true | Initially hidden. Checking reveals the field. Unchecking removes the entered answer from QR state. Checking again reveals a blank field. | Untested |

The first two rows use the checked-in resources unchanged. The remaining controls use in-memory copies. Each changed Q gets a distinct URL and no resource ID. Every supplied QR in this table retained `language` and `url|version`. Every observed QR remained `in-progress`. See the 26.0.14 source for [QR generation](https://github.com/helsenorge/refero/blob/97cbc4080996cc1a965c61c2f257305fe1ac1ce1/src/actions/generateQuestionnaireResponse.ts#L16-L45), [Boolean defaults](https://github.com/helsenorge/refero/blob/97cbc4080996cc1a965c61c2f257305fe1ac1ce1/src/util/createQuestionnaireResponseAnswer.ts#L77-L94) and [sync](https://github.com/helsenorge/refero/blob/97cbc4080996cc1a965c61c2f257305fe1ac1ce1/src/actions/syncQuestionnaireResponse.ts#L34-L61).

## Extra checks on each release

With sync enabled, the original Bokmål Q and the first `nb-NO` Q in the [Structor re-export](../../examples/helsenorge/authoring/regional-output.json) produced the same [fresh QR](../../examples/helsenorge/authoring/fresh-response.json) byte for byte under `JSON.stringify`. That QR cannot identify which definition was displayed. The [mapper replay](helsenorge-structor.md) checks the changes to access and language metadata separately.

With `initial.valueBoolean` set to `true` on a copy of the Bokmål Q, the [display fallback](https://github.com/helsenorge/refero/blob/97cbc4080996cc1a965c61c2f257305fe1ac1ce1/src/components/formcomponents/boolean/boolean.tsx#L57-L79) can make a blank answer look affirmative. The test asserts the checkbox and the stored value separately before editing.

| Input | Checkbox | Stored Boolean |
| --- | --- | --- |
| Fresh response, default settings | Checked | `true` |
| Supplied QR with explicit `false`, sync enabled | Unchecked | `false` |
| Supplied QR without items, sync enabled | Checked | `true` |
| Supplied QR with the item but no answer, sync enabled | Checked | **No answer** |

Only the language check reuses a mounted component and store. Replacing just the Bokmål Q and QR props with the English pair retained the entire Bokmål QR. Setting the host's `language` prop to `en-GB` loaded the English pair. Sync stayed off throughout. See the [initialization effect](https://github.com/helsenorge/refero/blob/97cbc4080996cc1a965c61c2f257305fe1ac1ce1/src/components/index.tsx#L71-L83). Remount with a fresh store for every change of form, version, language or respondent. Retain the original bytes and require evidence of the administered form and deliberate answers.

In the original comparison, 24.1.2 had zero workers before editing and one after the first edit scenario. Version 26.0.14 had one at both points. The current runner checks the 26.0.14 counts and requires a local blob worker before closing each context.

## Reproduce

The 26.0.14 test used Linux, Node 24.22.3, npm 11.19.1, Vite 8.4.4, Playwright Core 1.66.1 and system Chromium 156.0.8078.79. From the root of a trusted checkout prepare a private npm cache once. Only package acquisition needs network access.

```sh
cache=$(mktemp -d)
testdir=validation/helsenorge/refero
npm ci --prefix "$testdir" --cache "$cache" --strict-peer-deps --ignore-scripts --no-audit --no-fund
```

Reuse that cache on the same platform. Set `BRIDGE_CHROMIUM` to another installed Chromium executable if needed.

```sh
export BRIDGE_CHROMIUM=/usr/bin/chromium
npm ci --prefix "$testdir" --cache "$cache" --offline --strict-peer-deps --ignore-scripts --no-audit --no-fund
npm test --prefix "$testdir" --cache "$cache" --offline --ignore-scripts
```

A passing run reports the renderer and Chromium versions, the extra check results and `36 Refero scenarios passed`. The runner verifies the installed Refero version, the module bundled by Vite and SHA-256 for the six language inputs and two authoring fixtures. Playwright serves the document, JavaScript and CSS once each from memory at a synthetic `.invalid` origin. Each language has a fresh offline browser context with service workers blocked. All other routed requests are rejected and fail the test. Content security policy blocks submission, action buttons are omitted and save, cancel and submit callbacks fail the run. The component's `authorized` flag selects interactive mode locally. The tests use no login, server, credentials or model-supplied URL resolution and write no responses or screenshots.

## Versions and limits

The [public npm registry](https://registry.npmjs.org/@helsenorge%2frefero) dates the releases below. On 2026-12-18 both cached archives matched the npm integrity pins.

| Archive | Published | React and lock | Archive SHA-256 |
| --- | --- | --- | --- |
| [26.0.14](https://registry.npmjs.org/@helsenorge/refero/-/refero-26.0.14.tgz) | 2026-12-15 | [19.3.1](../../validation/helsenorge/refero/package-lock.json) | `27fdd62a437382dbd5aeb9059cc02109be9c1500ed8f0b7c91e454dc4b1453f5` |
| 24.1.2 (retired) | 2026-06-01 | [19.2.4, archived lock](https://github.com/helgaarm/bidirectional-opeEhr-template-fhir-sdc-bridge/blob/0038b74fb0364858ad98e4e394d8eaf59e0b0a88/validation/helsenorge/refero/structor/package-lock.json) | `c6e654812808637e069a468c778e413f659e72412cedce80959f6c558ad59525` |

The public registry lacked Structor's Azure-feed autosuggest 38.3.0. The historical replay pinned `@helsenorge/autosuggest`, `@helsenorge/core-utils` and `@helsenorge/file-upload` to 38.0.4, with `@helsenorge/datepicker` and `@helsenorge/designsystem-react` at 14.2.1. A Vite alias removed the trailing slash on one DatePicker import in 24.1.2. These tests do not reproduce the complete Structor build.

Both archives' `LICENSE.md` files state MIT, copyright 2017–2022 Norsk Helsenett SF. Other Helsenorge packages in the locks declare MIT. The transitive `fhirpath` and `@lhncbc/ucum-lhc` packages carry separate licence notices, including potential [UCUM](https://ucum.org/license) and [LOINC](https://loinc.org/terms-of-use) content terms. npm warns about deprecated transitive `lodash.get` 4.4.2. No third-party packages, fonts, terminology tables or generated bundles are redistributed here.

The host supplies an empty resource dictionary. The tests check form labels. Translation quality, host messages, date formatting, enforcement on submission and final QR serialization remain untested. These observations apply to the tested Helsenorge components and synthetic inputs only. No deployed NHN filler, importer, assignment or delivery service was exercised. See the [separate HL7 validation results](helsenorge-validation.md) for the checked-in instances and problems with the draft SDF profiles. Browser success establishes no NHN acceptance.
