# Dependency and licence assessment

**2026-12-18 UTC · Redistribution remains blocked.** The [CycloneDX 1.6 SBOM](../../validation/readiness/supply/bridge.cdx.json) lists 320 distinct locked components. The [licence report](../../validation/readiness/supply/licences.tsv) records each package URL, use, declaration and review finding. Ten [offline tests](../../validation/readiness/supply/test_inventory.py) passed. The generated SBOM passed the published JSON schema check and both reports reproduced byte for byte. The [repository MIT licence](../../LICENSE) covers project code. It grants no rights to dependency bundles, instruments, terminology or external models.

## Scope and evidence

The inventory describes locked inputs for the Java library and local workbench, including optional readers and separate development tools. It marks the composition incomplete. A component used in multiple places keeps all its `bridge:use` values. Counts below use the highest runtime scope once per package URL. They include platform-specific npm options even on hosts where they are absent.

| CycloneDX scope | Count | What was checked locally |
|---|---:|---|
| Required | 13 | Seven [core JARs](../../core/dependencies.sha256) matched the ordered [tree](../../core/dependencies.json), direct [POM](../../core/pom.xml) dependencies and SHA-256 pins. Each embedded Maven identity matched its locked coordinates. Six packages in the [web lock](../../web/package-lock.json) supply React, React DOM, scheduler, Lucide and two font families. The scanner followed required dependencies and peers, checked SHA-512 tarballs and compared installed package files to archive members. |
| Optional | 78 | All 77 [reader JARs](../../comparison/java/runtime.tsv) matched SHA-256 pins. The report retains their POM licence strings. The OET reader uses lxml 6.1.1. Its installed version and licence metadata matched, with the wheel digest taken from the [Python lock](../../scripts/schema-requirements.txt). Treat enabled reader stacks as runtime dependencies for any deployment assessment. |
| Excluded from runtime | 229 | Includes web tooling, type packages, [contract generation](../../contracts/typescript/package-lock.json), [comparison npm](../../comparison/typescript/package-lock.json), [Ehrtslib](../../comparison/typescript/source.json), [NuGet](../../comparison/dotnet/packages.lock.json), six further Python packages, [four instance JARs](../../validation/instances/openehr/runtime.tsv), the [HL7 validator](../../scripts/hl7-validator.lock.json), [FHIR definitions](../../formats/validation/packages.lock.json), [SDC](../../scripts/hl7-sdc-extensions.lock.json) and the isolated Helsenorge checks. |

The Helsenorge-specific entries cover the [three locked packages](../../profiles/helsenorge/packages.lock.json), [Refero harness](../../validation/helsenorge/refero/package-lock.json), [second renderer lock](../../validation/helsenorge/refero/structor/package-lock.json) and [Structor mapper source](../../validation/helsenorge/structor/replay.mjs). The MIT observation for Structor comes from `web/LICENSE` in the pinned source. These tests establish no generic form requirement or NHN acceptance.

The optional cache check also verified the instance JARs, Ehrtslib and Structor source digests, validator digest and 16 distinct FHIR tarballs and their manifest declarations. It compared all seven installed Python distributions to the selected versions and declarations. The non-runtime npm entries use lock metadata, except for the two type packages checked with the web build. The nine NuGet entries use [observed declarations](../../comparison/results/dotnet.json). The NuGet lock's `contentHash` differs from the digest of the signed archive. The SBOM carries it as a separate property. This check does not restore NuGet or verify wheel bytes.

## Licence findings and required review

These are review categories, with one primary finding per component. A passing replay checks integrity and the expected evidence. It issues no legal determination.

| Finding | Count | Review before distribution |
|---|---:|---|
| Missing declaration | 4 | Obtain terms for the exact [Norwegian and NHN context packages](../research/helsenorge-packages.md), `emitter-component` 1.1.2 in the Structor test lock and the complete validator CLI bundle. The CLI contains many embedded notices. A root licence file for one embedded library cannot establish coverage of the bundle. |
| Conflict | 1 | The [DotnetOpenEhr.Terminology notices](../../comparison/dotnet/NOTICES.md) conflict with the package declaration and underlying terminology terms. Keep the comparison package out of shipments pending clarification. |
| File reference | 4 | The two versions each of fhirpath and @lhncbc/ucum-lhc refer to LICENSE.md. Review attribution, redistribution, endorsement limits and any included LOINC or UCUM content separately. |
| Embedded material | 7 | Check all three Jackson Core versions, repackaged Apache Commons Validator, Lucide's MIT Feather subset alongside ISC, lxml native libraries and bundled resources, and DotnetOpenEhr.Bmm.Rm schemas. Follow the [core notice inventory](../../core/NOTICES.md) for numerical code, licence text and attribution. |
| Font | 2 | Preserve OFL 1.1 terms and copyright notices. The built Inter and IBM Plex Mono WOFF2 files matched the installed originals. |
| Content | 14 | Thirteen HL7 tarball manifests declare CC0-1.0 and the draft SDF package declares MIT. Check third-party resources, territorial restrictions and [terminology rights](../research/licensing-analysis.md) individually. |
| Other terms | 38 | Review the precise text, including MPL, CDDL, GPL with exceptions, EPL, ambiguous BSD labels and multi-licence strings. No licence option was selected automatically. |
| Notices | 250 | Preserve applicable copyright, permission, licence, change and NOTICE files. For itu and networknt the JAR scan used embedded POM declarations. Obtain the full applicable texts before bundling. |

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
```

Download the official [CycloneDX 1.6 schema](https://raw.githubusercontent.com/CycloneDX/specification/1.6/schema/bom-1.6.schema.json) and [SPDX vocabulary](https://raw.githubusercontent.com/CycloneDX/specification/1.6/schema/spdx.schema.json) into a private directory named by `CDX_SCHEMA_DIR`. The [verifier](../../validation/readiness/supply/verify.py) pins both files by SHA-256 from the 2026-12-18 retrieval. The schema check uses the existing locked jsonschema and referencing packages with a local registry. Then run offline.

```sh
python3 -B validation/readiness/supply/inventory.py --check --verify-bundle --verify-optional --schema "$CDX_SCHEMA_DIR"
```

After reviewing a lock change, replace `--check` with `--write` to regenerate the two reports. Review their diffs and any new obligations. The [generator](../../validation/readiness/supply/inventory.py) refuses inconsistent runtime locks, unexpected runtime declarations, malformed hashes and conflicting identities. The default check detects stale reports without opening external caches.

## Remaining release gates

There is no shipped distribution or complete dependency graph here. The inventory omits system and image packages, toolchain and browser internals, CI actions, nested code inside archives, external models, XSD files and transitive content outside the listed locks. The [advisory assessment](advisory-scan.md) has its own scope. Before any release, inventory the actual deliverable and enabled options, reconcile embedded components and notices, repeat vulnerability and rights reviews, and obtain owner decisions on unresolved terms. Keep downloaded dependencies and clinical content out of the repository.
