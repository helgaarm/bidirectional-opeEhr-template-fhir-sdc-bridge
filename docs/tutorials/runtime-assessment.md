# Rehearse a synthetic prefill offline

The [exercise](../../deployment/runtime.py) checks whether one historical measurement arrives intact in an in-progress R4 QuestionnaireResponse. It uses an in-memory SQLite database and EHRbase SDK validation. **No EHRbase server, clinical record system or endpoint participates.** Use only this fixed case on a trusted local machine. The run accepts no input paths, URLs, credentials or patient data.

## Prepare the caches

Use Linux x86-64, Python 3.12 in a virtual environment and curl. For the container use a local Docker Engine with BuildKit, a Unix socket and capacity for a 4 GiB container. For the host check use Java 21 with the compiler module, Node 24, GNU tar and coreutils. Run from the repository root. If the three caches are already populated, keep their existing environment variables and skip acquisition.

Only this preparation needs internet access. Use a private directory outside the checkout.

```sh
set -eu
umask 077
work=$(mktemp -d)
export BRIDGE_M2="$work/m2" COMPARISON_CACHE="$work/sdk" POC_CACHE="$work/hl7"
python3 -m pip --isolated --disable-pip-version-check install --index-url https://pypi.org/simple \
  --only-binary=:all: --require-hashes -r scripts/schema-requirements.txt
python3 scripts/core.py --fetch classpath > /dev/null
python3 validation/instances/openehr/validate.py --fetch-only
python3 scripts/validate-questionnaires.py --fetch-only
```

For Docker, acquire the pinned Linux amd64 images and [seven Ubuntu security updates](../security/image-inventory.md#ubuntu-review) from the [reviewed snapshot](../../deployment/noble.lock.json). Keep `COMPARISON_CACHE` set to the private absolute directory prepared above. The [acquisition tool](../../deployment/noble.py) downloads only the reviewed public release, index and packages into its own subdirectory. It refuses a changed or partial cache. Only `--fetch` can download. Pull both images before building to avoid a registry request for a missing base.

```sh
docker pull --platform linux/amd64 node@sha256:115c0283a4266dd3efe6c0cd3841738842d8fd66fb8b4fd2eebbaee2ff7d27b8
docker pull --platform linux/amd64 eclipse-temurin@sha256:a14f6874e06bff96fbb3eba067a30fdb3581cf6ec59e1666b0e32b8635242138
python3 -IB deployment/noble.py --fetch
python3 -IB deployment/noble.py
```

**Keep the exercise isolated.** The [Dockerfile](../../deployment/Dockerfile) verifies Ubuntu’s signed release in the base image and installs the digest-checked packages without network access. The build checks every installed package before and after installation. The [image inspection](../security/image-inventory.md) describes the remaining limits. Do not deploy or distribute this image.

## Run one check

Run `python3 -B deployment/test_runtime.py -v` for the wrapper and packaging controls. They cover changed cache bytes, unsafe paths, release and package pins, directory metadata, archive order, inconsistent builds, changed loaded identities and refused exports. Then choose one run mode.

| Command | What runs |
|---|---|
| `python3 -IB deployment/runtime.py --docker` | Build once, assemble the pinned archive, load it, verify the local identity and run with no network. |
| `python3 -IB deployment/runtime.py --reproduce` | Build twice without cache, verify both archive digests and run the verified image once. |
| `python3 deployment/runtime.py` | Compile and run on the host in private temporary directories. Enforce egress restrictions at the host boundary. |

The wrapper sends a temporary build context containing the selected fixtures, sources and verified dependencies. It runs the [core](../../core/dependencies.sha256), the SDK and the [HL7 CLI](../../scripts/hl7-validator.lock.json) in separate JVMs. The [SDK base](../../comparison/java/runtime.tsv) and [instance libraries](../../validation/instances/openehr/runtime.tsv) share a classpath. Docker uses UID and GID 10001, a read-only root, no added mounts from the host, no Linux capabilities, no privilege escalation, a 1 GiB non-executable temporary filesystem, two CPUs and a 192-process limit. No port is published.

## Verify the image

The [packaging decision](../adr/0027-reproducible-synthetic-image.md) applies only to this exact Linux amd64 demonstration. Allow several GiB of temporary space in addition to Docker storage. VFS can require considerably more space than overlay2. The default command discards the temporary saves. To keep a private, untagged copy, select a fresh file outside the checkout after preparing the caches.

```bash
set -eu
umask 077
out=$(mktemp -d)
python3 -IB deployment/runtime.py --reproduce --image-archive "$out/bridge.tar"
printf '%s  %s\n' '9d18963583ad7fdca056925c08d28220b89138ff04dbe3c15a193a00275f61c2' "$out/bridge.tar" | sha256sum --check --strict -
```

| Measurement | Pinned SHA-256 |
|---|---|
| Uncompressed Docker and OCI tar | `9d18963583ad7fdca056925c08d28220b89138ff04dbe3c15a193a00275f61c2` |
| OCI image manifest | `98df651619160588c0783fdf4a9ccf275f06664c91b32e1238498fca3bc33216` |
| Loaded Docker config | `9813528810b2e8e55b3f8f9ffd614b886cfc8b60a631c96cad3e3d6f5baa62f9` |

Each `Builder image` is the raw Engine result. Its ID can vary. Each `Verified archive` must match the first row and the final `Local image` must match the last. Compare the exported tar directly. Docker can add auxiliary records when saving a loaded image again. Work only with trusted, isolated synthetic builds. Never publish the archive.

## What passed locally

The table covers the [workbench mapping](../specifications/workbench-mapping.md) revision. The [image inventory](../security/image-inventory.md) records the exact changes to the application layer. Recheck the two archive hashes and the final loaded image for each revision. The six older raw image IDs in the build probe are historical controls specific to the former sources.

On 20 December 2026, two uncached Linux amd64 builds on Docker 29.9.2 with VFS produced the archive hash above. Both raw builder IDs matched the loaded config ID on this machine. The exported archive matched the separately reviewed candidate byte for byte. Both historical layouts reproduced the current layer bytes in memory. The wrapper passed 14 offline controls.

The container passed the [fixed exercise](../../deployment/runtime.mjs) with Temurin 21.0.13.1 and Node 24.24.0. The earlier host rehearsal used Debian OpenJDK 21.0.13 and Node 24.22.3.

Before deterministic packaging, two builds with caching disabled and a separate single build produced `sha256:d5b369260afb256123342b4fa7f8e0bf0c66598d28751d86855346d8fbf3d16a` on rootless Docker 29.9.2 with VFS. The first two builds matched, then VFS ran out of space starting the container. After reclaiming trial caches, the third build ran the complete exercise. Allow ample free space for VFS copies and private archives. A timestamped deletion of the ldconfig auxiliary cache made an earlier pair differ. The [installer](../../deployment/install-noble.sh) now empties that disposable cache and keeps the system loader cache. The [six hosted builds](../security/ubuntu-coverage.md#why-the-docker-ids-need-separate-evidence) differed in directory timestamps. One also differed in archive order and directory headers. The new wrapper checks the final archive and loaded ID. Independent attestation remains open.

1. The wrapper split the canonical Composition out of the [population request](../../examples/sdc/population/measurements/request.json) before running the test. SQLite stored the exact bytes by synthetic subject and snapshot ID. A different subject and an unknown snapshot each returned no record. The retrieved bytes reconstructed the pinned request with its original context.
2. [Archie 3.13.0 and EHRbase SDK 2.37.0](../../validation/instances/openehr/ValidateComposition.java) reported zero RM and Web Template violations for the retrieved Composition. The SDK can normalize number spellings. Population used the original retrieved bytes.
3. The Java bridge checked the [mapping](../../examples/data/measurements/mapping.json), replayed the draft OPT and ran SDC 4.0.0 population for the fixed date 2026-12-18. Export recomputed the envelope. The exported draft matched the [reviewed byte digest](../../examples/sdc/population/measurements/review.md). It preserved two groups, six answers and one absent optional answer.
4. HL7 Validator 7.0.10 checked the actual exported bytes against the versioned form with R4 4.0.1, Questionnaire resolution required, HTTP disabled and terminology server disabled. Both OperationOutcomes had zero errors. The run requires two warnings on the form and three on the draft. See the [separate fixture checks](../research/sdc-runtime-fhir-validation.md) for narrative and terminology limitations.
5. A fixed display adapter loaded the [workbench preview model](../../web/src/preview/model.ts) in Node. It checked two protected heights, the recorded zero, an editable absent count and repeated notes within each group. Five of six question occurrences were answered. One contained two answers. This headless check does not exercise React controls, accessibility or user edits. Use the [browser suite](../research/milestone8-validation.md) separately.

The wrapper prints step summaries and local image IDs. CI also runs the [build comparison](../security/ubuntu-coverage.md#why-the-docker-ids-need-separate-evidence) to distinguish file changes from packaging differences. A nonzero exit means the exercise failed. Stop there, verify the checkout, local tool versions, daemon limits and cache hashes, then retry with fresh private caches if necessary. Do not relax network controls or dump inputs to diagnose a failure.

The wrapper removes its temporary files on normal exit and Docker removes the stopped container. After interruption, check the local daemon for a remaining run and clean up only your private temporary directories. The local image and build cache retain the fixed synthetic fixtures and third-party tools. Keep them local pending [licence review](../research/licensing-analysis.md).

## Remaining production gates

The key lookup checks exercise storage isolation within one synthetic run. They provide no user authentication, authorization or tenant boundary. The assessment leaves CDR template installation, commits, versioning, persistence, retrieval and AQL execution open. It gives no SDC profile claim, clinical equivalence, clinician approval or release authorization. See the [roadmap](../architecture/roadmap.md) and [security notes](../security/security.md).
