# Operate the local assessment

Use a trusted single-user Linux workstation with **synthetic inputs only**. No patient records, service credentials, external AI, CDR, repository webhook or public API are needed. Limit the workbench to local IPv4 loopback. Do not expose the development server through a proxy, shared port or tunnel.

## Prepare once

Start from a reviewed revision in a clean checkout. Follow the [developer prerequisites](developer-onboarding.md) for Python 3.12 in a private virtual environment, JDK 21, Node 24 and npm. Use the following commands from the repository root in one shell. The acquisition step contacts the configured package registries. Use trusted directories and preserve the exact dependency locks.

```sh
set -eu
umask 077
run_dir=$(mktemp -d)
export BRIDGE_M2="$run_dir/m2" npm_config_cache="$run_dir/npm"
python3 -m pip --isolated --disable-pip-version-check install --index-url https://pypi.org/simple \
  --only-binary=:all: --require-hashes -r scripts/schema-requirements.txt
python3 scripts/core.py --fetch build
npm ci --prefix web --ignore-scripts --no-fund --no-audit
npm run build --prefix web
```

The optional [SDK and validator demonstration](runtime-assessment.md) needs additional caches. Only use it for the fixed test. Leave optional format readers disabled for general use. Follow the [cache migration steps](../security/milestone10-follow-up.md) after a lock change. Do not run the retired historical renderer.

## Verify offline

Deny outbound connections at the host boundary after acquisition. Run the following checks. They do not refresh vulnerability databases.

```sh
bash scripts/check-rights.sh
python3 -B validation/readiness/supply/test_inventory.py -v
python3 -B validation/readiness/supply/inventory.py --check --verify-bundle
python3 -IB -m unittest discover -s validation/readiness/advisories -v
python3 -B validation/reverse/test_acquisition.py -v
python3 -B validation/readiness/security/test_controls.py -v
python3 -IB validation/readiness/clinical/packet.py --check
python3 -IB validation/readiness/clinical/test_packet.py -v
python3 -IB validation/readiness/clinical/test_review.py -v
python3 -B deployment/test_runtime.py -v
python3 -B validation/readiness/performance/test_run.py -v
python3 -B validation/readiness/performance/run.py --smoke
python3 -B validation/readiness/rebuild.py
python3 -B validation/readiness/test_assess.py -v
python3 -B validation/readiness/assess.py --check
status=0
python3 -B validation/readiness/assess.py --require-production || status=$?
test "$status" -eq 2
status=0
python3 -B validation/readiness/assess.py --require-distribution || status=$?
test "$status" -eq 2
```

A zero from `--check` means the selected source and recorded evidence agree. Exit **2** from either `--require-production` or `--require-distribution` is the deliberate refusal. Exit **1** indicates unreadable, inconsistent or changed evidence. Treat any unexpected result as a stop condition. [CI](../../.github/workflows/readiness.yml) repeats the checks. Its optional online OSV job fails on current matches. At the follow-up revision the expected result is zero OSV matches across 421 versions. The nine historical versions must reproduce all 40 prior IDs. A missing control, failed scan or coverage gap leaves the review incomplete. See the [scan procedure](../security/advisory-scan.md) for separate connected refresh and the [inventory procedure](../security/dependency-assessment.md) for cache and official schema verification.

Review [licence evidence](../security/licensing-follow-up.md) and the separate [Ubuntu notice comparison](../security/image-inventory.md). The patched synthetic image cleared the reviewed thresholds. Recheck current notices against the final deployment image, including packages outside the pinned comparison. Verify replacement packages, image digests, scope and rights before proposing distribution. The offline checks never contact a rights holder.

For a local demonstration start `python3 web/server/serve.py` and open [the workbench](milestone8-workbench.md) at `http://127.0.0.1:4173/`. Follow the [mapping demo](workbench-demo.md) through **Help → Start mapping demo → Measurement notes**. Check the selected direction's plan, load the explicit test inputs, run the trial and compare the actual return. Save the mapping package to resume definitions and routes; answers, execution context and trial outputs stay separate. For model projection, use the original Vital signs example and its loss report. Keep the Helsenorge profile off unless testing [that service](milestone9-helsenorge.md). Stop with Ctrl+C. Close the tab, review the browser downloads directory and remove your own temporary files according to local retention rules. The repository retains build outputs in ignored folders. The Docker daemon can retain images and build layers after container removal.

## Failure and recovery

| Symptom | Safe response |
|---|---|
| Hash mismatch, absent dependency or failed build | Stop. Verify the trusted revision and tool versions, reacquire in a new private cache and retry. Never bypass integrity checks or run a partially rebuilt worker. |
| Missing mapping, refused expression, unexpected answer or timing | Withhold the output. Inspect the local report, original context and policy version. Reproduce with a minimal synthetic case. Escalate changes to meaning for clinical review. |
| Unexpected network activity or sensitive input | Stop the process and isolate the host. Follow the local privacy incident process. Use [private reporting](../../SECURITY.md) with only sanitized information. Avoid dumping payloads, URLs, file names, memory or credentials. |
| Regressions after an update | Stop the server. Restore a separate clean checkout of the last reviewed revision with its matching locks and caches. Rebuild, repeat the offline checks and re-open only the synthetic demo. Reassess any dependency risk before reuse. |

Recovery exercises must account for browser caches, exports, temporary directories and crash artefacts. No production database migration, recovery objective or secure erasure guarantee exists.

## Preparing a review candidate

1. Record revision, toolchain, operating system, target use, allowed profiles, language decisions, exact mapping versions and release exclusions.
2. Re-run the [standards checks](../specifications/support-matrix.md), [clinical review cases](../clinical/review.md), dependency checks and cold and warm performance measurements. Compare independent validator outcomes, including expected errors and unresolved warnings. Investigate every changed finding.
3. Generate the proposed record with `python3 -B validation/readiness/assess.py > "$run_dir/proposed.json"`. Compare it to [assessment.json](../../validation/readiness/assessment.json). Preserve prior records through version control. Refresh the checked record only after reviewing changed inputs and reproducing the evidence.
4. Complete the [open requirements](../research/milestone10-readiness.md) with the responsible reviewers. Attach sign-offs and remaining risks to an exact candidate and verify the rollback procedure. Keep builds private and unpublished until separate owner authorization.
