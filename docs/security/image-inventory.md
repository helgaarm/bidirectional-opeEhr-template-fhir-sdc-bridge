# Synthetic container inventory and security notices

**Keep the demonstration local and isolated.** The assessed Linux amd64 image has five installed Ubuntu packages below Canonical's published fix thresholds. No distribution, production or clinical use is approved.

## Scope on 18 December 2026

The [image CycloneDX 1.6 inventory](../../validation/readiness/rights/image/image.cdx.json) has 245 components. It passed the [pinned official schema check](dependency-assessment.md#repeat-the-checks). The [observations](../../validation/readiness/rights/image/evidence.json) identify a single local image by its configuration SHA-256, `ff8bc2768c6bcdc2947ec3a6ebc7427e11d2708e77b3dd80a620deab2e0ef528`. Two uncached builds and a third local build produced this ID. This evidence is specific to that image and toolchain. A different builder can produce a different ID.

| Included | Evidence | Limits |
|---|---|---|
| 145 Ubuntu 24.04.5 packages from 91 source versions | Final dpkg status and one resolved copyright file digest per package, including in-image documentation links | Finding a file does not establish compliance. Review Ubuntu and individual upstream terms, source delivery and notices. |
| 96 distinct application archives | All 97 JAR or FHIR package locations matched SHA-256 against the [lock inventory](dependency-assessment.md). Jackson annotations occurs on both classpaths. | The demonstration includes validation and SDK assets that are excluded from the ordinary runtime. Count the actual image contents for this use. |
| Ubuntu, Eclipse Temurin 21.0.13.1+2, Node 24.24.0 and the bridge | OS and JDK release files, 38 regular JDK legal files, Node executable and licence, bridge MIT text and core notices | JDK and Node internals, native dependencies, static linking, other files, redistribution obligations and runtime reachability need separate review. |

The [Dockerfile](../../deployment/Dockerfile) now retains Node's original licence at `/NODE-LICENSE` beside `/node`. It verifies both hashes during the build. The archive inspection independently compared those files with `/usr/local/LICENSE` and `/usr/local/bin/node` from the pinned Node stage. The final image also contains the [project licence](../../LICENSE) at `/demo/LICENSE` and [dependency notes](../../core/NOTICES.md) at `/demo/core/NOTICES.md`. This does not supply every required notice or grant.

## Ubuntu review

[Canonical's Noble USN OVAL feed](https://security-metadata.canonical.com/oval/com.ubuntu.noble.usn.oval.xml.bz2) had generator timestamp `2026-12-17T11:45:24`. The [offline comparison](../../validation/readiness/rights/image/notices.py) joined 1,785 dpkg tests to their binary names, Debian version limits and USN references. Using `dpkg --compare-versions`, 341 distinct package/threshold comparisons covered 83 installed packages. [62 had no matching threshold](../../validation/readiness/rights/image/usn.json). This is a candidate list from binary version checks. It omits full OVAL applicability, exploitability, host kernel, unfixed vulnerabilities and packages outside the selected feed. These results are separate from the [OSV package queries](advisory-scan.md).

| Canonical notice | Severity in feed | Installed | Fix threshold |
|---|---|---|---|
| [USN-9867-1](https://ubuntu.com/security/notices/USN-9867-1) | High | login and passwd `1:4.13+dfsg1-4ubuntu3.2` | `1:4.13+dfsg1-4ubuntu3.4` |
| [USN-9815-1](https://ubuntu.com/security/notices/USN-9815-1) | Medium | dpkg `1.22.6ubuntu6.6` | `1.22.6ubuntu6.7` |
| [USN-9806-1](https://ubuntu.com/security/notices/USN-9806-1) | Medium | perl-base `5.38.2-3.2ubuntu0.7` | `5.38.2-3.2ubuntu0.8` |
| [USN-9811-1](https://ubuntu.com/security/notices/USN-9811-1) | Medium | wget `1.21.4-1ubuntu4.5` | `1.21.4-1ubuntu4.6` |

On 18 December, `docker buildx imagetools inspect docker.io/library/eclipse-temurin:21-jdk-noble` returned the same index digest as the Dockerfile, `sha256:a14f6874e06bff96fbb3eba067a30fdb3581cf6ec59e1666b0e32b8635242138`. The amd64 manifest was `sha256:06f327270060467879f070294ecf79e41423a181d275cebc5d8c8b9dcf3f2cde`. The tag is mutable. Recheck the official digest, review a patched base, rebuild with fixed inputs, rescan the resulting image and repeat the synthetic controls. Keep network package upgrades out of the offline build. An unchanged tag, a non-root process or a successful rehearsal cannot close these findings.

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
docker image save sha256:ff8bc2768c6bcdc2947ec3a6ebc7427e11d2708e77b3dd80a620deab2e0ef528 | gzip -1 > "$work/demo.tar.gz"
docker image save sha256:171871cd5a058e209fa2aa446dd48b41e2eeb0f86e81b9f5b2b1d22c65192670 | gzip -1 > "$work/node.tar.gz"
python3 -IB "$dir/check.py" --archive "$work/demo.tar.gz" --node "$work/node.tar.gz"
```

For the Ubuntu replay use the original compressed feed from a private cache. The URL changes over time. The checker will refuse any changed digest before decompression. The original feed is outside the repository. To assess a newer feed, review its origin, timestamp, hash, test coverage and XML shape, then regenerate proposed evidence separately and review all differences.

```sh
python3 -IB "$dir/notices.py" --oval "$NOBLE_USN_OVAL_BZ2"
```

For a new image, recheck the base manifest, config, input and layer pins before using `check.py --archive ... --node ... --emit evidence` and then `check.py --emit bom`. Review the exact component paths, notices and digests. Repeat the schema check and refresh the [engineering record](../../validation/readiness/assessment.json). Keep the old records in version control.
