# HL7 validator CLI 7.0.10

**Redistribution remains blocked.** On 2026-12-18 UTC we verified the release identity and found 11 additional Maven versions in the validator. The [licence report](../../validation/readiness/supply/licences.tsv) still records a missing declaration for the complete `pkg:generic/validator_cli@7.0.10` bundle. The [SBOM](../../validation/readiness/supply/bridge.cdx.json) excludes this validation tool from the bridge runtime. Keep it in a private engineering cache.

## Release and terms

The [GitHub release](https://api.github.com/repos/hapifhir/org.hl7.fhir.core/releases/tags/7.0.10) from `hapifhir/org.hl7.fhir.core` was published on 2026-12-09. Asset 853932307 has 205,987,178 bytes. Its reported SHA-256 matched the [lock](../../scripts/hl7-validator.lock.json) and the local JAR. The [tag](https://api.github.com/repos/hapifhir/org.hl7.fhir.core/git/ref/tags/7.0.10) resolved to `a483447cc40ff9885e59bd722821929f173ecec9`. We did not verify the detached signature or reproduce the upstream build.

The [evidence](../../validation/readiness/rights/validator/evidence.json) gives exact source URLs, hashes and review scope.

| Evidence at that release | Observation and action |
|---|---|
| [Project licence](https://github.com/hapifhir/org.hl7.fhir.core/blob/a483447cc40ff9885e59bd722821929f173ecec9/LICENSE.txt) and [root POM](https://github.com/hapifhir/org.hl7.fhir.core/blob/a483447cc40ff9885e59bd722821929f173ecec9/pom.xml) | The project supplies Apache 2.0 text and identifies its organisation as Health Level 7. The CLI and root POMs have no direct licence. Following the parent chain through `hapi-deployable-pom` reaches the [HAPI FHIR 8.10.0 declaration](https://repo.maven.apache.org/maven2/ca/uhn/hapi/fhir/hapi-fhir/8.10.0/hapi-fhir-8.10.0.pom) of Apache Software License 2.0. Preserve applicable texts, attribution, notices and change records. |
| [ValidatorCli.java](https://github.com/hapifhir/org.hl7.fhir.core/blob/a483447cc40ff9885e59bd722821929f173ecec9/org.hl7.fhir.validation.cli/src/main/java/org/hl7/fhir/validation/cli/ValidatorCli.java) | The entry point names HL7, Inc. and carries three-clause BSD conditions. Retain the copyright, conditions and disclaimer, including in binary distribution materials. Respect endorsement restrictions. Ask HL7 and the release maintainers to reconcile the scope of these terms. |
| [CLI build](https://github.com/hapifhir/org.hl7.fhir.core/blob/a483447cc40ff9885e59bd722821929f173ecec9/org.hl7.fhir.validation.cli/pom.xml#L320-L359) | The embedded POM matches the tagged bytes. The build unpacks compile dependencies and excludes their `META-INF/maven/**` metadata. Only the CLI's own POM and properties survive, identifying `ca.uhn.hapi.fhir:org.hl7.fhir.validation.cli:7.0.10`. The Maven Central request for that module's POM returned HTTP 404. |

## What the archive adds

The [declared classpath](../../validation/readiness/advisories/validator-classpath.txt) has 111 entries covering 101 distinct group, artefact and version combinations. Searching the 83,679 archive entries found 62,364 class files. We compared all **4,445 class files** excluding module descriptors and **15 native files** from eight specific Maven Central releases to the same paths in the validator. Every selected byte matched. The additional [advisory coordinates](advisory-scan.md) use these comparisons and upstream build metadata. A relocated or partial copy can differ from an independently installed package.

| Matched release | Additional versions absent from the classpath | Basis |
|---|---|---|
| Jackson Core 2.22.4 | FastDoubleParser 2.0.1 | The embedded Jackson POM pins and relocates it. The package suffix `v2_22_4` belongs to Jackson. |
| Nimbus JOSE + JWT 10.0.2 | Gson 2.12.1 and JCIP annotations 1.0-1 | Nimbus retains both sets of Maven properties. Its relocated Gson build constant differs from the validator's separate Gson 2.13.1. |
| Byte Buddy 1.18.8 | ASM and ASM Commons 9.9.1, ASM JDK Bridge 0.0.13 | The Byte Buddy POM identifies relocated packages and filters. Its parent and dependency POMs supply versions. Only selected Commons classes appear. |
| JUnit Jupiter Params 5.14.0 | `com.sonofab1rd:univocity-parsers` 2.10.1 | The [Gradle build](https://github.com/junit-team/junit-framework/blob/r5.14.0/junit-jupiter-params/junit-jupiter-params.gradle.kts) relocates the [version catalogue's fork](https://github.com/junit-team/junit-framework/blob/r5.14.0/gradle/libs.versions.toml). |
| Four JLine 4.3.1 modules | jansi-core, jline-native, jline-terminal and jline-terminal-jni 4.3.1 | Direct matches to all four module binaries, including the 15 native files. The manifest names only jansi for this group. |

The [member inventory](../../validation/readiness/rights/validator/members.tsv) records selected paths, sizes and SHA-256 digests. It includes one representative class per additional version, seven version properties files, CLI metadata and **18 notice paths** matching licence, notice, copyright or copying terms outside compiled classes, schemas and Lombok bytecode. The root `LICENSE` names Lombok and `LICENSE.txt` names Hamcrest. Other examples include JUnit, Jakarta Annotations, ASM, Apache components and W3C test data. Additional context includes the Eclipse Distribution License in `about.html` and the Mozilla public suffix list. Notices can share paths when dependencies are unpacked.

Obtain a complete component and notice inventory from the maintainers before considering distribution. Reconcile missing or overwritten texts, source availability obligations and rights for native builds, fonts, diagrams, schemas, test data and terminology. Review all 37 native files, 13 nested archives and 140 terminology cache files. Avoid extracting the archive traversal test fixtures. The inventory treats nested archives as opaque. OpenTelemetry's vendored map sources cite a Git revision with no release assigned here. Coverage of bundled code remains partial. The checks establish neither runtime loading nor permission to distribute. Keep production blocked.

## Repeat offline

Run from the repository root on Linux with Python 3.12 and trusted parent directories. The first two commands require only the checkout. They check the reviewed records against their pins, the classpath, the licence report and the SBOM.

```sh
dir=validation/readiness/rights/validator
python3 -IB -m unittest discover -s "$dir" -v
python3 -IB "$dir/check.py"
```

The first optional command rechecks the JAR, manifest and selected member bytes. For the second, prefill a private directory named by `VALIDATOR_REFERENCES` with the eight files listed under `referenceArchives` in the evidence, preserving each URL's final filename. Acquire them from the listed Maven Central URLs during connected preparation. Both commands run offline and check exact sizes and digests before parsing ZIP data. Neither launches Java nor extracts files.

```sh
python3 -IB "$dir/check.py" --jar "$POC_CACHE/validator_cli.jar"
python3 -IB "$dir/check.py" --jar "$POC_CACHE/validator_cli.jar" --references "$VALIDATOR_REFERENCES"
```

For a new release repeat the source and binary reviews, preserve the old evidence, review the new `inventory()` output and reconcile every additional version with the advisory plan. Review obligations with the owner before changing the blocked disposition.
