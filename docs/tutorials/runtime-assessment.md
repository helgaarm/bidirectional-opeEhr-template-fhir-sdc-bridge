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

For Docker, also acquire the two pinned Linux amd64 images from the [Dockerfile](../../deployment/Dockerfile). The build may consult the registry if a base is missing. The exercise copies the Node executable into the Java image and uses built-in SQLite. No npm install or web server is needed.

```sh
docker pull --platform linux/amd64 node@sha256:115c0283a4266dd3efe6c0cd3841738842d8fd66fb8b4fd2eebbaee2ff7d27b8
docker pull --platform linux/amd64 eclipse-temurin@sha256:a14f6874e06bff96fbb3eba067a30fdb3581cf6ec59e1666b0e32b8635242138
```

## Run one check

Run `python3 deployment/test_runtime.py -v` to exercise five refusal controls without a daemon. They cover changed cache bytes, symlinks, a remote daemon, inconsistent image IDs and unexpected command arguments. Then choose one run mode.

| Command | What runs |
|---|---|
| `python3 deployment/runtime.py --docker` | Build a local image and run it once with no network. |
| `python3 deployment/runtime.py --reproduce` | Build twice with the build cache disabled, require equal local image IDs and run the matching image once. |
| `python3 deployment/runtime.py` | Compile and run on the host in private temporary directories. Enforce egress restrictions at the host boundary. |

The wrapper sends a temporary build context containing the selected fixtures, sources and verified dependencies. It runs the [core](../../core/dependencies.sha256), the SDK and the [HL7 CLI](../../scripts/hl7-validator.lock.json) in separate JVMs. The [SDK base](../../comparison/java/runtime.tsv) and [instance libraries](../../validation/instances/openehr/runtime.tsv) share a classpath. Docker uses UID and GID 10001, a read-only root, no added mounts from the host, no Linux capabilities, no privilege escalation, a 1 GiB non-executable temporary filesystem, two CPUs and a 192-process limit. No port is published.

## What passed locally

On 2026-12-18 the host and Linux amd64 container passed the same [fixed exercise](../../deployment/runtime.mjs). The host used Debian OpenJDK 21.0.13 and Node 24.22.3. The container used Temurin 21.0.13.1 and Node 24.24.0. All five wrapper refusal controls passed.

After the [reader update](../security/java-reader-update.md), two uncached builds of one staged context on rootless Docker 29.9.2 with BuildKit 0.34.0 produced the same local image ID, `sha256:686a9761ec18cb7b815cccf373df8042d93305ff3876793d8c63a7b850b8dae7`. Allow space for two full builds and a container. On the local VFS storage driver a first attempt with under 4 GiB free ran out of disk. The repeat with 9 GiB free succeeded. The wrapper normalizes timestamps and file modes before building. This checks repeatability on one builder. Cross-machine reproduction, registry manifests, signatures and attestation remain untested.

1. The wrapper split the canonical Composition out of the [population request](../../examples/sdc/population/measurements/request.json) before running the test. SQLite stored the exact bytes by synthetic subject and snapshot ID. A different subject and an unknown snapshot each returned no record. The retrieved bytes reconstructed the pinned request with its original context.
2. [Archie 3.13.0 and EHRbase SDK 2.37.0](../../validation/instances/openehr/ValidateComposition.java) reported zero RM and Web Template violations for the retrieved Composition. The SDK can normalize number spellings. Population used the original retrieved bytes.
3. The Java bridge checked the [mapping](../../examples/data/measurements/mapping.json), replayed the draft OPT and ran SDC 4.0.0 population for the fixed date 2026-12-18. Export recomputed the envelope. The exported draft matched the [reviewed byte digest](../../examples/sdc/population/measurements/review.md). It preserved two groups, six answers and one absent optional answer.
4. HL7 Validator 7.0.10 checked the actual exported bytes against the versioned form with R4 4.0.1, Questionnaire resolution required, HTTP disabled and terminology server disabled. Both OperationOutcomes had zero errors. The run requires two warnings on the form and three on the draft. See the [separate fixture checks](../research/sdc-runtime-fhir-validation.md) for narrative and terminology limitations.
5. A fixed display adapter loaded the [workbench preview model](../../web/src/preview/model.ts) in Node. It checked two protected heights, the recorded zero, an editable absent count and repeated notes within each group. Five of six question occurrences were answered. One contained two answers. This headless check does not exercise React controls, accessibility or user edits. Use the [browser suite](../research/milestone8-validation.md) separately.

Only step summaries and local image IDs are printed on success. A nonzero exit means the exercise failed. Stop there, verify the checkout, local tool versions, daemon limits and cache hashes, then retry with fresh private caches if necessary. Do not relax network controls or dump inputs to diagnose a failure.

The wrapper removes its temporary files on normal exit and Docker removes the stopped container. After interruption, check the local daemon for a remaining run and clean up only your private temporary directories. The local image and build cache retain the fixed synthetic fixtures and third-party tools. Keep them local pending [licence review](../research/licensing-analysis.md).

## Remaining production gates

The key lookup checks exercise storage isolation within one synthetic run. They provide no user authentication, authorization or tenant boundary. The assessment leaves CDR template installation, commits, versioning, persistence, retrieval and AQL execution open. It gives no SDC profile claim, clinical equivalence, clinician approval or release authorization. See the [roadmap](../architecture/roadmap.md) and [security notes](../security/security.md).
