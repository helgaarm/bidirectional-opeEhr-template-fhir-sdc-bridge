# Replay the Helsenorge Structor mapper comparison

This optional developer test executes two public [Structor helpers](https://github.com/helsenorge/structor/tree/d177a787cb1dd718094296f07e85e97526e3f55a/web/src/helpers) on fixed synthetic inputs. The bridge has no runtime dependency on the editor. Its generic importer accepts Norwegian-language content without assuming any editor, renderer or service.

Use a trusted Linux checkout, Node 24, GNU tar and the [two public renderer test locks](../refero/). Prepare a private cache from the repository root.

```sh
set -eu
umask 077
export POC_CACHE="${POC_CACHE:-$PWD/.cache/hl7}"
mkdir -p "$POC_CACHE"
npm ci --ignore-scripts --no-audit --no-fund --prefix validation/helsenorge/refero
npm ci --ignore-scripts --no-audit --no-fund --prefix validation/helsenorge/refero/structor
curl -qfsS --proto '=https' --max-time 45 --max-filesize 4000000 \
  https://codeload.github.com/helsenorge/structor/tar.gz/d177a787cb1dd718094296f07e85e97526e3f55a \
  -o "$POC_CACHE/structor-d177a78.tar.gz"
```

Then run offline.

```sh
node validation/helsenorge/structor/replay.mjs
```

[The replay](replay.mjs) verifies the archive SHA-256 before extracting the fixed web source into a temporary directory. Review any change to that digest against the pinned commit. It compiles a local entry point for the mapper and generator using Vite with external configuration disabled, compares compact JSON output, then removes its workspace. No archive, generated bundle or third-party source is distributed here.

Expect two skipped-language diagnostics on the short-tag bundle and six comparisons. They cover standalone Bokmål, short and regional tags, mixed versions, a cross-system code collision and a distinct-code control. Each [recorded example](../../../examples/helsenorge/authoring/) is synthetic. The standalone result equals the short-tag output. These comparisons intentionally reproduce data loss in the observed version. See [interpretation](../../../docs/research/helsenorge-structor.md) and [bridge checks](../../../docs/mappings/helsenorge-authoring.md). The helper exercise omits UI operations, NHN services and publication. It uses the public core-utils 38.0.4 fallback documented in the [renderer record](../../../docs/research/helsenorge-refero.md).
