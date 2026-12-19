# Milestone 10 licensing and dependency inventory

**Decision on 18 December 2026 · Keep redistribution blocked.** The bridge's [MIT licence](../../LICENSE) stays unchanged. The review verified the bytes of all 280 registry components in the [299-component lock inventory](dependency-assessment.md). It identified unresolved terms and separate [Ubuntu security notices](image-inventory.md) in the local demonstration. None of this evidence authorizes distribution or clinical use.

## Six priority findings

The [original licence queue](../../validation/readiness/supply/licences.tsv) records what the manifests say. The [distribution review](../../validation/readiness/assessment.json) now matches every priority finding to the exact reviewed component and required action. These six rows cover the initial missing, referenced and conflicting declarations. Other notice and content obligations remain.

| Exact asset | Evidence and disposition |
|---|---|
| [hl7.fhir.no.basis 2.2.2](../research/helsenorge-rights.md#norwegian-national-context) | Missing manifest grant. The embedded Norwegian guide is draft 2.2.0. Obtain version-specific distribution and code system permissions. |
| [no.nhn.fhir.helsenorge.profiles 2.5.40](../research/helsenorge-rights.md) | Missing manifest grant. The separate draft guide's CC0 metadata cannot clear this testing package or SNOMED CT content. Keep Helsenorge optional. |
| [HL7 validator CLI 7.0.10](validator-rights.md) | Project Apache terms, BSD source notices and embedded third-party software require separate review. Obtain terms for the complete bundle, including native, cache and nested resources. |
| [fhirpath 5.2.3](npm-rights.md) | Located and verified the referenced licence. Preserve the full file and check incorporated software and derived terminology in browser bundles. |
| [@lhncbc/ucum-lhc 7.1.10](npm-rights.md) | Located and verified the referenced licence. Preserve its owner notice and conditions. Verify LOINC and UCUM edition, origin and redistribution rights for combined data. |
| [DotnetOpenEhr.Terminology 2026.623.26-beta.0](nuget-rights.md) | Keep the comparison dependency excluded. The package's MIT field, SDK notices, specification terms and embedded terminology require reconciliation with their respective maintainers. |

### What was verified

| Scope | Verified evidence | Residual risk |
|---|---|---|
| [Java](java-rights.md) | 87 JARs across 88 lock rows, 123 POMs and 22 source archives. 65 named licence or notice files. | Resolve the JCL notice discrepancy, JAXB, Kryo and other embedded terms. A POM cannot grant rights for every bundled resource. |
| [npm](npm-rights.md) | All 177 tarballs, including 38 platform options absent from the initial caches. SHA-512 checks preceded inspection. | No installation or execution of the additional binaries. Verify downstream obligations for individual distributions. |
| [NuGet](nuget-rights.md) | Nine signed archives and nine reconstructed lock hashes matched. Checked 10 BMM resources and 14 terminology files against Git objects. | Offline signature verification does not cover current revocation or clinical content rights. |
| [Python wheels](../../validation/readiness/rights/wheels/evidence.json) | The seven CPython 3.12 Linux x86-64 pins matched, with 313 files covered by wheel RECORD manifests, eight declared licence files, eight native extensions and eight lxml schema or stylesheet assets. | Check lxml's exception and resource terms and native libraries separately. The upstream rpds-py CycloneDX 1.5 document lists 17 Rust crates with declared hashes and licence expressions. These are build records. We did not verify the individual Rust archives or infer which code was linked. |
| [Models and schemas](model-rights.md) | 23 external files covered, including 12 schemas and 11 clinical or example files. | The openEHR governance policy and ITS-XML repository terms differ. CKM release, file and mirror rights also differ. Preserve attribution, review derivatives and clarify the exact versions before reuse. |
| [Synthetic image](image-inventory.md) | A separate 245-component CycloneDX 1.6 inventory reconciles 97 staged archive locations and 145 installed Ubuntu packages. Node and bridge licence files retained. | Seven package updates cleared the reviewed Ubuntu thresholds on 19 December. The package copyright file digests are unchanged. Further binary, operating environment and dependency review remains open. |

These scopes overlap. For example, the image includes the validator and the SDK. Adding the two SBOM totals would double-count dependencies. The [two workbench inventories](dependency-assessment.md#workbench-configurations) distinguish the 13 base packages from the 96 needed with readers enabled. All four inventories explicitly mark coverage incomplete. The [OSV refresh](advisory-scan.md) covered 421 public versions, including 47 new identities from the archive evidence. The Ubuntu [binary version checks](image-inventory.md#ubuntu-review) use a separate source. OSV results cannot close operating system findings.

## Verification and handoff

The [offline checks](../tutorials/operations.md) run the eight inspection suites independently. A clean checkout reproduces the recorded joins and digests. For a fresh review, reacquire and inspect the actual bytes using the guides above. All archives stay outside version control. The source guides cover evidence dates, download boundaries, retained digests and known gaps.

```sh
set -eu
bash scripts/check-rights.sh
python3 -B validation/readiness/test_assess.py -v
python3 -B validation/readiness/assess.py --check
status=0
python3 -B validation/readiness/assess.py --require-distribution || status=$?
test "$status" -eq 2
```

The distribution check returns **2** on the reviewed blocked snapshot. A failure to reproduce the assessment exits **1**. Neither result permits distribution. The separate production check stays blocked.

To repeat the [wheel audit](../../validation/readiness/rights/wheels/check.py), acquire only the seven pre-hashed public binaries from PyPI in a private directory, then disconnect. The checker reads the wheel as ZIP data without importing modules or unpacking files.

```sh
set -eu
umask 077
wheels=$(mktemp -d)
python3 -m pip --isolated --disable-pip-version-check download --no-cache-dir \
  --index-url https://pypi.org/simple --only-binary=:all: --require-hashes \
  -r scripts/schema-requirements.txt --dest "$wheels"
python3 -IB validation/readiness/rights/wheels/check.py --wheels "$wheels"
```

Bjartur coordinates evidence updates. Before any distribution proposal, identify the exact deliverable and jurisdiction. Exclude uncleared packages and data or obtain written, version-specific terms from the rights holders. Prepare a notice and source delivery bundle for that scope, verify the patched image and runtime, and request legal and owner review. No rights holder was contacted. No legal interpretation, licence selection or risk acceptance was made on the owner's behalf.
