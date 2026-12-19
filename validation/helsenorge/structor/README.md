# Replay the Helsenorge Structor mapper comparison

This optional developer test executes two public [Structor helpers](https://github.com/helsenorge/structor/tree/d177a787cb1dd718094296f07e85e97526e3f55a/web/src/helpers) on fixed synthetic inputs. The bridge has no runtime dependency on the editor. Its generic importer accepts Norwegian-language content without assuming any editor, renderer or service.

Use a trusted Linux checkout, Node 24, GNU tar and the [mapper lock](package-lock.json). The mapper uses its own Vite, Lexical, Immer and Helsenorge language constants. It does not require Refero or an editor installation. The [historical renderer comparison](../../../docs/research/helsenorge-refero.md#retired-browser-comparison) is preserved for inspection only.

Prepare a private cache from the repository root. Use an absolute path for `POC_CACHE` so npm and Node resolve the same archive.

```sh
set -eu
umask 077
export POC_CACHE="${POC_CACHE:-$PWD/.cache/hl7}"
testdir=validation/helsenorge/structor
cache=$(mktemp -d)
mkdir -p "$POC_CACHE"
npm ci --prefix "$testdir" --cache "$cache" --strict-peer-deps --ignore-scripts --no-audit --no-fund
curl -qfsS --proto '=https' --max-time 45 --max-filesize 4000000 \
  https://codeload.github.com/helsenorge/structor/tar.gz/d177a787cb1dd718094296f07e85e97526e3f55a \
  -o "$POC_CACHE/structor-d177a78.tar.gz"
```

Then run offline with the same cache.

```sh
npm ci --prefix "$testdir" --cache "$cache" --offline --strict-peer-deps --ignore-scripts --no-audit --no-fund
npm test --prefix "$testdir" --cache "$cache" --offline --ignore-scripts
```

[The replay](replay.mjs) verifies the archive SHA-256 before extracting only the fixed `web/src` tree into a temporary directory. Review any change to that digest against the pinned commit. It compiles a local entry point for the mapper and generator with external Vite configuration disabled. It rejects external imports and dependencies resolved outside the local mapper installation before running the bundle. It then compares compact JSON output and removes its workspace. No archive, generated bundle or third-party source is distributed here.

Expect two skipped-language diagnostics on the short-tag bundle and six comparisons. They cover standalone Bokmål, short and regional tags, mixed versions, a cross-system code collision and a distinct-code control. Each [recorded example](../../../examples/helsenorge/authoring/) is synthetic. The standalone result equals the short-tag output. These comparisons intentionally reproduce data loss in the observed version. See [interpretation](../../../docs/research/helsenorge-structor.md) and [bridge checks](../../../docs/mappings/helsenorge-authoring.md). The helper exercise omits UI operations, NHN services and publication.
