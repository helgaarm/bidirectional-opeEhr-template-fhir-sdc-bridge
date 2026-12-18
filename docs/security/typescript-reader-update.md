# TypeScript XML reader update

The [TypeScript comparison](../comparison/typescript.md) now pins **fast-xml-parser 5.12.1**. The [2026-12-18 OSV scan](../../validation/readiness/advisories/osv.json) returned no matches for the eight locked comparison packages. The old 5.11.2 coordinate still detects [GHSA-7cfw-w2rf-f3jc](https://osv.dev/vulnerability/GHSA-7cfw-w2rf-f3jc) (XML validation, moderate) and [GHSA-474x-hrwr-fgx4](https://osv.dev/vulnerability/GHSA-474x-hrwr-fgx4) (stop-node parsing, low) as a historical control. Both concern CPU use. The [upstream changelog](https://github.com/NaturalIntelligence/fast-xml-parser/blob/88b816b30d8d41fd276c35afa267e84f2bf4ffb5/CHANGELOG.md) records stop-node changes in 5.12.0 and validator changes in 5.12.1. The seven transitive versions in the [npm lock](../../comparison/typescript/package-lock.json) stayed fixed.

## Which parser runs

Ehrtslib [v0.24](../../comparison/typescript/source.json) permits `^5.11.2` in its Node manifest. Its [OPT reader](https://github.com/ErikSundvall/ehrtslib/blob/3d75b280506523ce926076104754f9e2408a32c9/parser/legacy/opt_xml_parser.ts) delegates to [xml_aom_mapper.ts](https://github.com/ErikSundvall/ehrtslib/blob/3d75b280506523ce926076104754f9e2408a32c9/parser/legacy/xml_aom_mapper.ts). The mapper calls `XMLParser.parse(xml)` without requesting separate validation or configuring stop nodes. The comparison establishes neither exploitability nor a CPU bound.

The [runner](../../comparison/typescript/run.ts) observes the mapper's ES module import in the external installation. It requires `node_modules/fast-xml-parser/src/fxp.js` and records the relative paths in [the report](../../comparison/results/typescript.json). A CommonJS lookup would resolve a different export. Before importing any cached code, the [verifier](../../comparison/typescript/verify.mjs) checks the archive, npm manifest and lock, installed names and versions, and two content digests. This detects shadow copies under the source tree and stale code with current package metadata.

The [ADL comparison](../../formats/adl/check.mjs), [archetype readback](../../validation/archetype/check.mjs) and [terminology probe](../../validation/helsenorge/terminology.mjs) separately compile ADL entry points from the verified archive in fresh temporary directories. These checks ran without importing fast-xml-parser. They reproduced 40 objects and 35 labels across five files, 22 objects and 15 terms across two drafts, and 47 matching English and Bokmål term IDs, respectively.

## Replay evidence

All 12 case records matched the [prior observations](https://github.com/helgaarm/bidirectional-opeEhr-template-fhir-sdc-bridge/blob/0038b74fb0364858ad98e4e394d8eaf59e0b0a88/comparison/results/typescript.json) after excluding each `elapsedMs`. The report also changed the npm lock digest, parser version and integrity, import evidence and process peak RSS. Timing and memory are single-run observations.

**Four invalid inputs still produced Web Templates.** Cases 07, 08, 09 and 11 lack the template ID, use a wrong namespace, contain malformed XML or specify an unknown type. Case 11 still loses unit restrictions. The wrapper blocked case 10 before native parsing. All 29 selected source nodes matched across the seven valid fixtures. Keep the reader confined to this bounded comparison. Production use remains blocked.

## Reproduce in a private cache

Use the [comparison prerequisites](../comparison/typescript.md#reproduction). The replay used Linux x64, Node 24.22.3 and npm 11.19.1. Run from the repository root. The first two scripts acquire public pinned inputs and packages.

```sh
set -eu
umask 077
export COMPARISON_CACHE="$(mktemp -d)"
python3 scripts/comparison-fixtures.py --fetch > "$COMPARISON_CACHE/fixtures.json"
bash comparison/typescript/prepare.sh
```

The [bootstrap](../../comparison/typescript/prepare.sh) stages a fresh extraction and `npm ci --ignore-scripts` before publishing a verified local directory. A repeat invocation verifies the existing tree. On any mismatch, use a new private cache. To migrate an intact older cache, first move its `typescript` directory aside and rerun preparation. Offline installation requires the pinned archive and all eight package tarballs, including 5.12.1, in the cache.

```sh
npm_config_offline=true bash comparison/typescript/prepare.sh
node --experimental-transform-types comparison/typescript/run.ts > "$COMPARISON_CACHE/replay.json"
node comparison/typescript/check.mjs "$COMPARISON_CACHE/replay.json"
node comparison/typescript/check.mjs
node --test comparison/typescript/install.test.mjs
```

The [tests](../../comparison/typescript/install.test.mjs) replay a disposable copy, compare every case except timing and require refusal without a report for an old lock, old package version, changed parser bytes, nested parser, linked mapper or unexpected export. The runner still requires the exact fixture inventory, regular files of at most 1 MiB each, SHA-256 and valid UTF-8. It rejects DTDs, entity declarations and NULs.

For a future update, derive the two tree digests independently from a clean verified extraction and locked install. The 1,839 source files and 118 npm files were hashed separately in sorted relative path order. Each record contributes the UTF-8 path, NUL, lowercase hexadecimal SHA-256 of file bytes and LF to SHA-256. Only npm's top-level `.bin` and `.package-lock.json` are excluded from the package tree. Recheck the observed import and review all changed observations before changing the pins. Use a trusted cache with no concurrent writers. These preflight checks do not protect against a compromised runtime or replacement after verification.
