# Ubuntu coverage and build identity on draft PR #18

**Keep the image isolated for synthetic tests.** On 19 December 2026 all 62 binaries outside the [Noble notice comparison](image-inventory.md#ubuntu-review) matched the latest version in the three reviewed Ubuntu indexes. Canonical still lists six medium-priority records for three of those binaries. None gives a fixed Noble version. The [readiness assessment](../../validation/readiness/assessment.json) keeps this review open.

## What the 62 represent

The [USN feed](https://security-metadata.canonical.com/oval/com.ubuntu.noble.usn.oval.xml.bz2) dated 18 December at 09:42:21 UTC supplied version tests for 83 of 145 installed binaries. All 1,796 dpkg tests resolved. The other 62 names were absent from their selectors. A threshold for a related package cannot substitute for an absent test.

The [per-package evidence](../../validation/readiness/rights/image/gaps.json) records the architecture, installed and source versions, available versions by suite, exact matches, CVE references and input hashes. The 51 amd64 and 11 architecture-independent binaries come from 50 source package versions. Of the 62 exact matches, 38 were in `noble` and 24 in `noble-updates`. One of the latter, `tzdata`, was also in `noble-security`. These checks compare package metadata. They do not verify every installed file or rule out vulnerabilities.

The separate [CVE feed](https://security-metadata.canonical.com/oval/com.ubuntu.noble.cve.oval.xml.bz2) dated 18 December at 10:10:59 UTC contained 4,340 dpkg tests. We resolved their package selectors and followed matching references in the definitions. **59 binaries had no matching test.** Three matched only tests that ask whether the package exists. Canonical's Noble decisions below come from the individual CVE records.

| Installed binary | Source | Ubuntu records | Noble status |
|---|---|---|---|
| `libacl1` 2.3.2-1build1.1 | acl | [54369](https://ubuntu.com/security/CVE-2026-54369), [54370](https://ubuntu.com/security/CVE-2026-54370) | Both ignored. Ubuntu considers the backport too intrusive. |
| `dash` 0.5.12-6ubuntu5 | dash | [102473](https://ubuntu.com/security/CVE-2026-102473), [102474](https://ubuntu.com/security/CVE-2026-102474) | Both deferred |
| `librtmp1` 2.4+20151223.gitfa8646d.1-2build7 | rtmpdump | [112060](https://ubuntu.com/security/CVE-2026-112060), [112061](https://ubuntu.com/security/CVE-2026-112061) | Both deferred |

The image's dpkg database lists `coreutils`, `sed` and `tar` as consumers of `libacl1`. It marks `dash` essential and the image links `/usr/bin/sh` to it. The `curl` dependency chain includes `libcurl4t64` and `librtmp1`. Keep the dependencies intact for this investigation. Reachability and exploitability remain unassessed. Ubuntu's decisions grant no project risk acceptance. Before distribution, refresh the feeds for the exact candidate, review use of the affected components, check for vendor fixes and evaluate a smaller supported runtime if necessary.

## Repeat the package review

From the repository root run `python3 -IB validation/readiness/rights/image/gaps.py` for an offline consistency check. It binds the recorded results to the [image](../../validation/readiness/rights/image/evidence.json), [USN comparison](../../validation/readiness/rights/image/usn.json) and expected report digest. CI also checks the readiness gates. A successful replay does not indicate freshness.

For a full replay, keep trusted copies in a private directory outside Git. The [reader](../../validation/readiness/rights/image/gaps.py) checks all 14 SHA-256 pins. The feed and CVE URLs change over time. If bytes have changed, perform a new review separately.

1. Save the two linked compressed feeds as `usn.bz2` and `cve.bz2`. Save each `https://ubuntu.com/security/cves/CVE-2026-<number>.json` under its original file name.
2. For each suite below, obtain `InRelease` and `main/binary-amd64/Packages.xz` from the [snapshot](https://snapshot.ubuntu.com/ubuntu/20261219T070000Z/dists/noble/InRelease) under `dists/<suite>/`. Prefix each file name with the suite and a hyphen.
3. Verify the signed releases against a trusted Ubuntu archive keyring. We checked all three signatures against the 2018 signer below. The Python reader pins those verified bytes and checks each index size and digest against its release. Signature verification is a separate step.

```bash
set -eu
: "${sources:?Set sources to the private evidence directory}"
for suite in noble noble-updates noble-security; do
    status=$(gpgv --keyring /usr/share/keyrings/ubuntu-archive-keyring.gpg \
        --status-fd 1 "$sources/$suite-InRelease")
    test "$(printf '%s\n' "$status" | awk '$2 == "VALIDSIG" {print $3}')" = \
        F6ECB3762474EDA9D21B7022871920D1991BC93C
done
python3 -IB validation/readiness/rights/image/gaps.py --sources "$sources"
```

## Why the Docker IDs need separate evidence

**The same local files reproduced all six hosted image IDs.** Five builds differed from the [local archive](../tutorials/runtime-assessment.md) (`d5b369260afb`) in directory timestamps. One also used a different tar entry order and seven additional directory headers. The two original jobs retained their IDs and log times only. The four later runs recorded per-layer measurements without changing the build inputs. All six synthetic exercises passed.

| GitHub build | Inferred `/demo` time on 19 December 2026 UTC | Image ID prefix | Compared against |
|---|---|---|---|
| [1b3b3f9 PR](https://github.com/helgaarm/bidirectional-opeEhr-template-fhir-sdc-bridge/actions/runs/50479431499/job/155758048057) | 11:05:49 | `9539944e3cf8` | Logged ID |
| [1b3b3f9 push](https://github.com/helgaarm/bidirectional-opeEhr-template-fhir-sdc-bridge/actions/runs/50479426425/job/155758032482) | 11:06:33 | `9e822d6097eb` | Logged ID |
| [77145b9 PR](https://github.com/helgaarm/bidirectional-opeEhr-template-fhir-sdc-bridge/actions/runs/50485513486/job/155776581261) | 12:11:44 | `1bd10aa47ebb` | Logged ID and both measured layer digests |
| [77145b9 push](https://github.com/helgaarm/bidirectional-opeEhr-template-fhir-sdc-bridge/actions/runs/50485509747/job/155776569855) | 12:12:06 | `ca85c6083f4c` | Logged ID and both measured layer digests |
| [9a5c4ab PR](https://github.com/helgaarm/bidirectional-opeEhr-template-fhir-sdc-bridge/actions/runs/50486335716/job/155779088003) | 12:20:10 | `10cf7402b8a9` | Logged ID and two measured layer digests |
| [9a5c4ab push](https://github.com/helgaarm/bidirectional-opeEhr-template-fhir-sdc-bridge/actions/runs/50486331507/job/155779074696) | 12:19:47 | `a66e0e1d1d28` | Logged ID and three measured layer digests |

The four instrumented jobs used Docker 28.0.4 with overlay2. The local builder used rootless Docker 29.9.2 with VFS. All four matched the local base layers, installed package database, file bytes, paths, link targets, modes, owners, file times and measured config fields. The final trees each contained 6,737 entries. The local and hosted builders differ in several respects, so these observations cannot isolate Docker version or storage driver as the cause.

1. `WORKDIR /demo` creates an intermediate layer with a single directory. Its timestamp differed between jobs and persisted in the ownership change in the Ubuntu update layer. The application layer resets the directory time to the Unix epoch. Docker still includes the earlier layers' uncompressed digests in the config.
2. The local update layer retained 22 parent directory times that the hosted builds set to the epoch. Both Node file times survived unchanged. For the first four jobs we tested the seconds between pinned-package verification and the logged image ID. Using the inferred time for `/demo` and setting the 22 parent times to zero reproduced each full ID. Changing either group alone failed. The first two IDs lack independent layer evidence.
3. The `9a5c4ab` PR job reproduced the four prior IDs by changing directory times. Its push job **failed all four timestamp-only comparisons**. It wrote 901 update entries instead of 894. There were still 745 non-directory entries. Its application and update layers sorted paths by component instead of comparing the full path as one string. Reordering complete application entries alone reproduced the different application layer digest.
4. The seven additional directory headers matched the six parent directories below `/etc` named by the packages' conffile lists and `/var/lib/dpkg/updates`. These directories already existed in the base. Adding the headers with the same ownership and modes and an epoch timestamp, reordering the entries and replaying `/demo` time reproduced the update digest and the full push image ID.

The [offline replay](../../validation/readiness/rights/image/build_replay.py) uses the six times above. It recalculates modified directory header checksums, preserves file contents and padding, and substitutes the resulting layer digests in a copy of the original config bytes. It checks the seven extra headers byte for byte before omitting them in the inverse projection. The original archive and build are unchanged. The alternate layout reproduced all six IDs on a separate in-memory return check.

This establishes a sufficient explanation for those raw builder IDs. The [deterministic build](../adr/0027-reproducible-synthetic-image.md) now verifies the final archive and loaded image across these layouts while preserving raw IDs. Review the [mitigation options for the six CVEs](ubuntu-mitigations.md) separately before any distribution decision.

The [probe](../../validation/readiness/rights/image/build_probe.py) compares fresh builds to the [private archive's digest summary](../../validation/readiness/rights/image/build-reference.json). The local config ID, exported manifest digest and per-layer uncompressed digests identify different objects. The [workflow](../../.github/workflows/instances.yml) saves the tested image temporarily on the runner and prints a `Build comparison` JSON record. It never uploads an image. Use only trusted local builds of this exact synthetic exercise.

- The probe verifies the five base layer digests, the exported config and layer bytes and the final dpkg status hash. Unexpected base or package database drift stops the check.
- Compare `reportedId`, `idKind` and `configId` first. Then compare config fields, the working directory, updates and application stages, and the merged tree. Empty change sets mean the measured values matched the local reference. Other differences are diagnostics and require review.
- A changed layer digest can reflect tar order, ownership, timestamps, extra headers or payload changes. The final tree comparison separates these properties and omits archive order. Matching payload hashes cover paths, types, file bytes and link targets. They establish neither full OCI equivalence nor reproducibility of the historical jobs.

To repeat locally, follow the [runtime setup](../tutorials/runtime-assessment.md) and use Bash with a private temporary directory, local Docker socket and sufficient disk space.

```bash
set -eo pipefail
umask 077
work=$(mktemp -d)
python3 -B deployment/runtime.py --docker | tee "$work/runtime.log"
python3 -IB validation/readiness/rights/image/build_probe.py --runtime-log "$work/runtime.log"
```

To reproduce the current reference, use the exported [verified tar](../tutorials/runtime-assessment.md#verify-the-image) with `--local-archive`. Compare stdout with `build-reference.json`. A fresh Engine save can add another manifest. This mode requires the current config and layers. Keep the archives private.

The six historical comparisons below require the original private image (`d5b369260afb`) at [the earlier revision](https://github.com/helgaarm/bidirectional-opeEhr-template-fhir-sdc-bridge/tree/1c124f2571db2b680e2dfb3afc5ea599f5161b0a). Use that checkout and its archived inputs. The [clinical revision](../clinical/disposition.md) changes application bytes. All six historical checks on the newer build are expected to differ. Inspect the current config, application layer and tar hashes separately.

```bash
python3 -IB validation/readiness/rights/image/build_probe.py --replay-archive "$work/demo.tar.gz"
```

The command requires six true results. A change to the application layer, file content, file time or config can break the match. The CI probe includes `historicalIdMatches` alongside the actual digests as a diagnostic. A new build can legitimately differ after dependency or source updates. Never replace its unmodified ID with a replay result.
