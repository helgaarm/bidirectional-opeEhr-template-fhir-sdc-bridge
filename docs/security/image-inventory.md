# Synthetic container inventory and security notices

**Keep the demonstration local and isolated.** All seven updated Ubuntu packages in the assessed Linux amd64 image meet the reviewed Canonical thresholds. No distribution, production or clinical use is approved.

## Scope on 19 December 2026

The [image CycloneDX 1.6 inventory](../../validation/readiness/rights/image/image.cdx.json) has 245 components. The [current inventory](../../validation/readiness/rights/image/evidence.json) binds the clinical revision to configuration SHA-256 `c7ad0e0e25f2adaf1b768a1e9feb98c450757242dcaf580f999c6fafd7d5e7d5`. Use [the verification procedure](../tutorials/runtime-assessment.md#verify-the-image) to check two uncached builds. Keep these archives private. The refreshed SBOM passed the [pinned CycloneDX schema check](dependency-assessment.md#repeat-the-checks).

For the source preview we reproduced the earlier application layer exactly from the baseline checkout and locked dependencies. We recompiled the updated application and compared all staged entries. Ten Java sources, the TypeScript preview model and thirteen class files changed, including one new local class. The new [reference](../../validation/readiness/rights/image/build-reference.json) counts 316 application entries. The first seven layers, installed package database, licences, system libraries and dependency archives matched. We checked the reconstructed archive with the private Node base, reran both Ubuntu comparisons and refreshed the SBOM. This offline comparison is separate from the Docker workflow builds. Only the application layer changed.

| Included | Evidence | Limits |
|---|---|---|
| 145 Ubuntu 24.04.5 packages from 91 source versions | Final dpkg status and one resolved copyright file digest per package, including in-image documentation links | Finding a file does not establish compliance. Review Ubuntu and individual upstream terms, source delivery and notices. |
| 96 distinct application archives | All 97 JAR or FHIR package locations matched SHA-256 against the [lock inventory](dependency-assessment.md). Jackson annotations occurs on both classpaths. | The demonstration includes validation and SDK assets that are excluded from the ordinary runtime. Count the actual image contents for this use. |
| Ubuntu, Eclipse Temurin 21.0.13.1+2, Node 24.24.0 and the bridge | OS and JDK release files, 38 regular JDK legal files, Node executable and licence, bridge MIT text and core notices | JDK and Node internals, native dependencies, static linking, other files, redistribution obligations and runtime reachability need separate review. |

The [Dockerfile](../../deployment/Dockerfile) now retains Node's original licence at `/NODE-LICENSE` beside `/node`. It verifies both hashes during the build. The archive inspection independently compared those files with `/usr/local/LICENSE` and `/usr/local/bin/node` from the pinned Node stage. The final image also contains the [project licence](../../LICENSE) at `/demo/LICENSE` and [dependency notes](../../core/NOTICES.md) at `/demo/core/NOTICES.md`. This does not supply every required notice or grant.

## Ubuntu review

On 19 December 2026 the official `eclipse-temurin:21-jdk-noble` tag still resolved to the [pinned index](../../deployment/Dockerfile) `sha256:a14f6874e06bff96fbb3eba067a30fdb3581cf6ec59e1666b0e32b8635242138`. Its amd64 manifest was `sha256:06f327270060467879f070294ecf79e41423a181d275cebc5d8c8b9dcf3f2cde`. Rebuilding that base alone preserves the vulnerable versions.

The [previous inventory](https://github.com/helgaarm/bidirectional-opeEhr-template-fhir-sdc-bridge/blob/029d703e0edc3cc908928385c4c35cfab4753069/validation/readiness/rights/image/evidence.json) reproduced the original five package findings on the 17 December feed. The refreshed [Canonical Noble USN OVAL feed](https://security-metadata.canonical.com/oval/com.ubuntu.noble.usn.oval.xml.bz2), generated `2026-12-18T09:42:21` and downloaded on 19 December, also identified two curl binaries and a second Perl threshold. The [positive controls](../../validation/readiness/rights/image/test_image.py) put all seven previous versions back in memory and require all eight matches across six notices.

| Notice | Severity | Binary packages | Previous | Minimum fixed | Observed in rebuilt image |
|---|---|---|---|---|---|
| [USN-9867-1](https://ubuntu.com/security/notices/USN-9867-1) | High | login, passwd | `1:4.13+dfsg1-4ubuntu3.2` | `1:4.13+dfsg1-4ubuntu3.4` | `1:4.13+dfsg1-4ubuntu3.4` |
| [USN-9815-1](https://ubuntu.com/security/notices/USN-9815-1) | Medium | dpkg | `1.22.6ubuntu6.6` | `1.22.6ubuntu6.7` | `1.22.6ubuntu6.7` |
| [USN-9806-1](https://ubuntu.com/security/notices/USN-9806-1) | Medium | perl-base | `5.38.2-3.2ubuntu0.7` | `5.38.2-3.2ubuntu0.8` | `5.38.2-3.2ubuntu0.9` |
| [USN-9884-1](https://ubuntu.com/security/notices/USN-9884-1) | Medium | perl-base | `5.38.2-3.2ubuntu0.7` | `5.38.2-3.2ubuntu0.9` | `5.38.2-3.2ubuntu0.9` |
| [USN-9811-1](https://ubuntu.com/security/notices/USN-9811-1) | Medium | wget | `1.21.4-1ubuntu4.5` | `1.21.4-1ubuntu4.6` | `1.21.4-1ubuntu4.6` |
| [USN-9886-1](https://ubuntu.com/security/notices/USN-9886-1) | Medium | curl, libcurl4t64 | `8.5.0-2ubuntu10.16` | `8.5.0-2ubuntu10.17` | `8.5.0-2ubuntu10.17` |

### How the update is verified

1. The [lock](../../deployment/noble.lock.json) identifies the [signed Ubuntu snapshot](https://snapshot.ubuntu.com/ubuntu/20261219T070000Z/dists/noble-security/InRelease), architecture, package paths, sizes and SHA-256 values. The snapshot's `InRelease` matched the live Noble security release of 19 December at 03:57 UTC. The [preparation tool](../../deployment/noble.py) checks exact bytes, the release's main amd64 index digest and each package record. Downloads require an explicit `--fetch`. Never put caches or archives in Git.
2. The [offline installer](../../deployment/install-noble.sh) uses `gpgv` with the archive keyring of the pinned base. It requires Ubuntu's 2018 archive signing key `F6ECB3762474EDA9D21B7022871920D1991BC93C`. The build rechecks staged hashes and package metadata, installs only the seven increases, requires a clean `dpkg --audit` and compares the entire package list. The read-only update mount does not ship with the image. Compilation and execution use UID and GID 10001.
3. The [image checker](../../validation/readiness/rights/image/check.py) independently reads the final package database. Replacing the seven exact target versions with their previous values must reproduce the original digest of all 145 package names, architectures and versions. All copyright file digests matched the previous image.
4. The [comparison](../../validation/readiness/rights/image/notices.py) resolved all 1,796 dpkg tests in the reviewed feed. The [offline projection](../../validation/readiness/rights/image/thresholds.json) retains package names, version thresholds and severity for 154 notices. The checker uses `dpkg --compare-versions` for 344 distinct package and version pairs over 83 binaries. The [result](../../validation/readiness/rights/image/usn.json) contains **zero candidates** and lists all 62 installed packages without a matching threshold.

The [follow-up on the 62 packages](ubuntu-coverage.md) found six medium-priority CVE records for three installed binaries. None provides a fixed Noble version. The other 59 have no matching CVE test in that snapshot. Full OVAL applicability, exploitability, the host kernel and uncovered software remain unassessed. Repeat the review against the exact deployment artifact and a current feed before distribution. Keep [OSV results](advisory-scan.md) separate.

## Reproduce

The [image checker](../../validation/readiness/rights/image/check.py) reads the two exact Docker Engine saves without extracting paths or executing the image. The [layer reader](../../validation/readiness/rights/image/layers.py) hashes uncompressed layer blobs, verifies the pinned config and ordering and applies later entries over earlier ones. It targets this Engine layout only. It is unsuitable for arbitrary or hostile image files. Use a trusted, private local checkout and cache.

```sh
set -eu
umask 077
dir=validation/readiness/rights/image
python3 -IB "$dir/check.py"
python3 -IB "$dir/notices.py"
python3 -IB -m unittest discover -s "$dir" -v
```

For an actual byte replay first follow the [runtime rehearsal](../tutorials/runtime-assessment.md). On the assessed builder use Bash with a local Unix socket and sufficient free space. No registry upload is required.

```sh
set -euo pipefail
umask 077
work=$(mktemp -d)
docker image save sha256:c7ad0e0e25f2adaf1b768a1e9feb98c450757242dcaf580f999c6fafd7d5e7d5 | gzip -1 > "$work/demo.tar.gz"
docker image save sha256:171871cd5a058e209fa2aa446dd48b41e2eeb0f86e81b9f5b2b1d22c65192670 | gzip -1 > "$work/node.tar.gz"
python3 -IB "$dir/check.py" --archive "$work/demo.tar.gz" --node "$work/node.tar.gz"
```

For the Ubuntu replay use the original compressed feed from a private cache. The URL changes over time. The checker will refuse any changed digest before decompression. The original feed is outside the repository. To assess a newer feed, review its origin, timestamp, hash, test coverage and XML shape, then regenerate the projection with `--emit-thresholds`. Review all differences and update its digest. Use `--oval ... --emit` to propose the new comparison and rerun the historical controls.

```sh
python3 -IB "$dir/notices.py" --oval "$NOBLE_USN_OVAL_BZ2" --emit-thresholds > "$work/thresholds.json"
cmp "$dir/thresholds.json" "$work/thresholds.json"
python3 -IB "$dir/notices.py" --oval "$NOBLE_USN_OVAL_BZ2"
```

For a new image, recheck the base manifest, config, input and layer pins before using `check.py --archive ... --node ... --emit evidence` and then `check.py --emit bom`. Review the exact component paths, notices and digests. Repeat the schema check and refresh the [engineering record](../../validation/readiness/assessment.json). Keep the old records in version control.
