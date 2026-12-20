# Dependency and licence assessment

**2026-12-18 UTC · Redistribution remains blocked.** The [CycloneDX 1.6 SBOM](../../validation/readiness/supply/bridge.cdx.json) lists 299 distinct locked components. The [licence report](../../validation/readiness/supply/licences.tsv) records each package URL, use, declaration and review finding. Seventeen [offline tests](../../validation/readiness/supply/test_inventory.py) passed. The lock and two workbench SBOMs passed the published JSON schema check. All three inventories and the licence report reproduced byte for byte. The [repository MIT licence](../../LICENSE) covers project code. It grants no rights to dependency bundles, instruments, terminology or external models.

The [licensing follow-up](licensing-follow-up.md) verified all 280 registry components against the pinned archives. The [image inventory](image-inventory.md) separately covers the offline demonstration. These checks retain the original manifest findings.

## Changes since the first assessment

Revision `0038b74fb0364858ad98e4e394d8eaf59e0b0a88` records the original 320-component inventory and licence findings. The new locks removed 33 package URLs and introduced 12. Removed packages retain their historical findings. In particular, retiring the Refero 24.1.2 test removed `emitter-component` 1.1.2 and two old licence-file references from this inventory. Their previous terms remain unresolved.

The Helsenorge test inputs now include a [143-entry Refero 26.0.14 lock](../../validation/helsenorge/refero/package-lock.json) and an independent [60-entry Structor mapper lock](../../validation/helsenorge/structor/package-lock.json). The mapper uses the same [pinned Structor source](../../validation/helsenorge/structor/replay.mjs). The MIT observation applies to its `web/LICENSE`. The [three profile packages](../../profiles/helsenorge/packages.lock.json) have separate terms. These Helsenorge-specific tests establish no generic form requirement or NHN acceptance.

## Scope and evidence

The inventory describes locked inputs for the Java library and local workbench, including optional readers and separate development tools. It marks the composition incomplete. A component used in multiple places keeps all its `bridge:use` values. Counts below use the highest runtime scope once per package URL. They include platform-specific npm options even on hosts where they are absent.

| CycloneDX scope | Count | What was checked locally |
|---|---:|---|
| Required | 13 | Seven [core JARs](../../core/dependencies.sha256) matched the ordered [tree](../../core/dependencies.json), direct [POM](../../core/pom.xml) dependencies and SHA-256 pins. Each embedded Maven identity matched its locked coordinates. Six packages in the [web lock](../../web/package-lock.json) supply React, React DOM, scheduler, Lucide and two font families. The scanner followed required dependencies and peers, checked SHA-512 tarballs and compared installed package files to archive members. |
| Optional | 83 | All 77 [reader JARs](../../comparison/java/runtime.tsv) matched SHA-256 pins. One is shared with the core. All seven [Python wheels](../../scripts/schema-requirements.txt) are used by format readers. |
| Excluded from runtime | 203 | Includes web tooling, type packages, [contract generation](../../contracts/typescript/package-lock.json), [comparison npm](../../comparison/typescript/package-lock.json), [Ehrtslib](../../comparison/typescript/source.json), [NuGet](../../comparison/dotnet/packages.lock.json), [four instance JARs](../../validation/instances/openehr/runtime.tsv), the [HL7 validator](../../scripts/hl7-validator.lock.json), [FHIR definitions](../../formats/validation/packages.lock.json), [SDC](../../scripts/hl7-sdc-extensions.lock.json) and the isolated Helsenorge checks. |

### Workbench configurations

| Locked inputs | Required packages | Files |
|---|---|---|
| [Base workbench](../../validation/readiness/supply/workbench-base.cdx.json) | 13 | 46 example routes serving 45 files on loopback |
| [Workbench with `--formats`](../../validation/readiness/supply/workbench-formats.cdx.json) | 96 including the 13 base packages | The same 46 routes and six [external XML schemas](model-rights.md) used on demand |

The [server](../../web/server/serve.py) uses the Python standard library in its base loader. The [optional loader](../../scripts/formats.py) imports jsonschema, referencing and lxml. In an isolated CPython 3.12 environment we observed all seven locked distributions at module load. The earlier inventory counted six of them only as test dependencies. All seven were already included in the OSV queries under `schema-checks`. Enabling the readers also brings in 76 additional Java archives. Jackson Annotations is shared and counted once. Core and reader classpaths stay separate.

Each inventory records a hash for every [static example route](../../web/server/examples.json). The mapping editor adds three synthetic packages and six separate composition, response and context routes. The `mapping-measurements-response` and `measures-data` routes serve the same bytes.

These inventories cover locked runtime inputs and exclude test-only packages, including the Helsenorge renderer and mapper. The presence of Helsenorge examples confers no service access or national requirement. Neither inventory describes an entire deployed host. Check the actual binaries, generated [build outputs](../../validation/readiness/rebuild-evidence.json), browser, compiled dependencies and Python environment before distribution. A shared Python installation loaded two extra optional packages, idna and webcolors, during the local check. Use the dedicated environment below to avoid relying on additional packages.

The [import probe](../../validation/readiness/supply/probe_readers.py) checks the loader boundaries in a fresh environment. It does not open a server, convert data or enumerate every possible dynamic import. Prepare `wheels` as in the [wheel audit](licensing-follow-up.md#verification-and-handoff) and run offline with a recent pip supporting `--python`.

```sh
set -eu
umask 077
probe=$(mktemp -d)
python3 -m venv --without-pip "$probe"
python3 -m pip --python "$probe/bin/python" --isolated --disable-pip-version-check \
  install --no-index --find-links "$wheels" --only-binary=:all: --require-hashes \
  -r scripts/schema-requirements.txt
"$probe/bin/python" -IB validation/readiness/supply/probe_readers.py
```

All 14 loopback tests passed with the optional readers in that environment. Use the [server instructions](../../web/server/README.md) for the cache preparation and tests. The [image inventory](image-inventory.md) covers a different program, the one-shot SDK and validator demonstration. Do not add together the counts from these overlapping scopes.

### Identity and verification limits

- **Java.** The core and readers share exactly the same SHA-256 for Jackson Annotations 2.22. The SBOM preserves both declaration strings under `bridge:declared-license:core` and `bridge:declared-license:reader-java`. Only the exact Maven label `The Apache Software License, Version 2.0` is accepted as an alias for `Apache-2.0` on an overlap. Different hashes or incompatible terms stop generation. Jackson Core and Databind remain distinct at 2.22.4 in the core and 2.18.13 and 3.1.8 in the readers. Among the 77 reader and four instance archives, 55 included matching Maven identity properties and 20 included a direct POM licence declaration that the scanner compared to the lock. The remaining declarations rely on [Maven resolution evidence](../../comparison/java/lock.py).
- **npm.** The original cache check covered 139 of 177 archives. The [extended check](npm-rights.md) verified all 177, including 38 platform-specific options, without installing the foreign binaries. It checks the two governing licence files and records unresolved terminology rights.
- **Other inputs.** The optional check verified Ehrtslib and Structor source digests, the validator digest and 16 distinct FHIR tarballs and their manifest declarations. It compared all seven installed Python distributions to the selected versions and declarations. The nine NuGet entries use [observed declarations](../../comparison/results/dotnet.json). NuGet's `contentHash` differs from the digest of the signed archive. The SBOM carries it as a separate property. The [NuGet inspection](nuget-rights.md) separately verified signed archive bytes and reconstructed content hashes. The [Python review](licensing-follow-up.md) checked the pinned wheels and their RECORD manifests.

## Licence findings and required review

These are review categories, with one primary finding per component. A passing replay checks integrity and the expected evidence. It issues no legal determination.

| Finding | Count | Review before distribution |
|---|---:|---|
| Missing declaration | 3 | Obtain terms for the exact [Norwegian and NHN context packages](../research/helsenorge-packages.md) and the complete validator CLI bundle. The CLI contains many embedded notices. A root licence file for one embedded library cannot establish coverage of the bundle. |
| Conflict | 1 | The [DotnetOpenEhr.Terminology notices](../../comparison/dotnet/NOTICES.md) conflict with the package declaration and underlying terminology terms. Keep the comparison package out of shipments pending clarification. |
| File reference | 2 | Preserve the full `LICENSE.md` for fhirpath 5.2.3 and the prominent owner notice, conditions and disclaimer for @lhncbc/ucum-lhc 7.1.10. Review endorsement limits and any included [LOINC or UCUM content](../research/licensing-analysis.md) separately. |
| Embedded material | 7 | Check all three Jackson Core versions, repackaged Apache Commons Validator, Lucide's MIT Feather subset alongside ISC, lxml native libraries and bundled resources, and DotnetOpenEhr.Bmm.Rm schemas. Follow the [core notice inventory](../../core/NOTICES.md) for numerical code, licence text and attribution. |
| Font | 2 | Preserve OFL 1.1 terms and copyright notices. The built Inter and IBM Plex Mono WOFF2 files matched the installed originals. |
| Content | 14 | Thirteen HL7 tarball manifests declare CC0-1.0 and the draft SDF package declares MIT. Check third-party resources, territorial restrictions and [terminology rights](../research/licensing-analysis.md) individually. |
| Other terms | 37 | Review the precise text, including MPL, CDDL, GPL with exceptions, EPL, ambiguous BSD labels and multi-licence strings. No licence option was selected automatically. |
| Notices | 233 | Preserve applicable copyright, permission, licence, change and NOTICE files. The itu and networknt scans used embedded POM declarations. Jackson JSR310 2.18.13 includes only a short Apache licence reference. Obtain the full applicable texts before bundling. |

The [Vite notice builder](../../web/vite.config.ts) includes two `devOptional` type packages, @types/react and csstype, alongside the six production packages. The scanner verified all eight installed trees and the complete ordered licence block in the built JavaScript. This cannot establish coverage of additional code injected by build tools.

## Repeat the checks

Run from the repository root using Python 3.12. These commands need only the standard library and the checkout.

```sh
python3 -B validation/readiness/supply/test_inventory.py -v
python3 -B validation/readiness/supply/inventory.py --check
```

Use private caches on a trusted Linux host. A connected acquisition step for the required inputs uses `python3 scripts/core.py --fetch classpath` and `npm ci --prefix web --ignore-scripts --no-audit --no-fund` with Node 24 and npm 11. Preserve `BRIDGE_M2` and `npm_config_cache` if supplied. Defaults are `.cache/m2` and `~/.npm`. The scanner reads npm's content-v2 cache. Replay offline as follows.

```sh
python3 -B validation/readiness/supply/inventory.py --check --verify-runtime
npm run build --prefix web
python3 -B validation/readiness/supply/inventory.py --check --verify-bundle
```

For the complete assessment, prepare the [reader prerequisites](../tutorials/milestone4-formats.md) including the locked Python environment. Retain the external `COMPARISON_CACHE` and `POC_CACHE`. Acquire the pinned [Structor source archive](../../validation/helsenorge/structor/README.md) in the latter. Run the following during connected acquisition.

```sh
python3 validation/instances/openehr/validate.py --fetch-only
bash comparison/typescript/prepare.sh
python3 formats/validation/validate.py --fetch-only
python3 validation/helsenorge/packages.py --fetch
npm ci --prefix contracts/typescript --ignore-scripts --no-audit --no-fund
npm ci --prefix validation/helsenorge/refero --ignore-scripts --no-audit --no-fund
npm ci --prefix validation/helsenorge/structor --ignore-scripts --no-audit --no-fund
```

Download the official [CycloneDX 1.6 schema](https://raw.githubusercontent.com/CycloneDX/specification/1.6/schema/bom-1.6.schema.json) and [SPDX vocabulary](https://raw.githubusercontent.com/CycloneDX/specification/1.6/schema/spdx.schema.json) into a private directory named by `CDX_SCHEMA_DIR`. The [verifier](../../validation/readiness/supply/verify.py) pins both files by SHA-256 from the 2026-12-18 retrieval. The schema check uses the existing locked jsonschema and referencing packages with a local registry. Then run offline.

```sh
python3 -B validation/readiness/supply/inventory.py --check --verify-bundle --verify-optional \
  --schema "$CDX_SCHEMA_DIR" --npm-archives "${npm_config_cache:-$HOME/.npm}" "$COMPARISON_CACHE/npm-cache"
```

If the renderer or mapper uses a separate private npm cache, append its directory to `--npm-archives`. This mode checks the first cached copy of each package and fails on a missing tarball unless npm marks it optional with an OS or CPU restriction.

After reviewing a lock change, replace `--check` with `--write` to regenerate the three inventories and licence report. Review their diffs and any new obligations. The [generator](../../validation/readiness/supply/inventory.py) refuses inconsistent runtime locks, unexpected runtime declarations, malformed hashes and conflicting identities. The default check detects stale reports without opening external caches.

## Remaining release gates

There is no shipped distribution or complete dependency graph. The [new evidence](licensing-follow-up.md) adds selected embedded identities, model and schema provenance, system packages and a separate demonstration inventory. Unversioned code, host, toolchain, browser and CI internals, transitive content and the exact release candidate remain open. Recheck deployed assets, rights and [security notices](image-inventory.md) before seeking owner approval. Keep downloaded dependencies and clinical content out of version control.
