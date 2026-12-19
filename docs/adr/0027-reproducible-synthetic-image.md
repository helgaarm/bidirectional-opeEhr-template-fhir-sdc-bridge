# 0027 · Reproduce the private synthetic Docker image

Accepted for the fixed Linux amd64 exercise on 19 December 2026.

## Evidence

Pinning the two bases and setting `SOURCE_DATE_EPOCH=0` left [two different archive layouts](../security/ubuntu-coverage.md#why-the-docker-ids-need-separate-evidence). Replaying directory times explained five IDs. A sixth also required a different sort order and seven extra directory headers. All measured file contents matched. A later layer can change a directory's final timestamp without changing the earlier layer digest.

## Decision

The supported build runs through [runtime.py](../../deployment/runtime.py). The reproducible outputs are an untagged Docker-loadable tar, its OCI manifest and the loaded config ID. Keep the raw Engine ID as a separate measurement. A direct `docker build` or a subsequent `docker save` can still yield different packaging.

1. Stage only the locked exercise and build on a local Unix socket. The [assembler](../../deployment/reproducible.py) checks both stored blob hashes and uncompressed layer digests. It requires the five pinned base layers in order.
2. For the three exercise layers, allow the observed timestamps on `/demo` and the known parent directories, preserving the 22 inherited times of the assessed build. Recognize the two measured sort orders. Only omit the seven redundant directory headers when the [layout reader](../../validation/readiness/rights/image/build_replay.py) verifies their complete bytes. Preserve file bytes, ownership, permissions, links and file times.
3. Require the exact [eight reviewed layer digests and config](../../validation/readiness/rights/image/build-reference.json). Only substitute the three resulting stage digests in the original config. Generate a fresh, untagged OCI and Docker wrapper with deterministic ordering and tar headers. Discard unrelated auxiliary records and input tags.
4. Check the complete archive digest before import. In `--reproduce` mode require two independently staged archive results from uncached builds of the same context. Import one verified result, inspect Docker's config ID and ordered uncompressed layer chain, then run that ID once under the existing isolation controls.

## Consequences

We retain the reviewed software and [all open security findings](../security/ubuntu-mitigations.md). The process reads only trusted synthetic Engine output. It is unsuitable for arbitrary uploads. Saving and reassembling layers requires temporary disk space and memory. Keep exported tar files private. See [commands and pins](../tutorials/runtime-assessment.md#verify-the-image).

A new base, application, compiler output, input format or package version can fail the pins. Review the raw difference, inventory, notices, licences and independent runtime results before updating them. Recheck altered-input refusals and both uncached builds on the supported builders. Never repack from an old archive as a fallback for a failed live build. A matching archive is neither an attestation nor permission to distribute.
