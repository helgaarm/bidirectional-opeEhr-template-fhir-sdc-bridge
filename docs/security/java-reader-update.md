# Java reader compatibility after the security update

**2026-12-18 UTC.** The [original scan](../../validation/readiness/advisories/baseline.json) found 18 advisories on four optional Java reader dependencies. The [repeat scan](advisory-scan.md) found no matches on the updated reader classpath. These checks cover public package versions and bounded fixtures. Keep the readers restricted to local, trusted test inputs. Production remains blocked.

## Why the readers use Jackson 2.18.13

Jackson 2.22.4 passed the original OPT and HAPI checks but broke SDK composition serialization. [Archie 3.13.0](https://repo.maven.apache.org/maven2/com/nedap/healthcare/archie/archie-utils/3.13.0/archie-utils-3.13.0-sources.jar) calls `PropertyNamingStrategy.SNAKE_CASE` in `JacksonUtil.configureObjectMapper`. That field is absent from databind 2.22.4 and 2.21.10. With 2.22.4 the updated [probe](../../comparison/java/Probe.java) reproduced `NoSuchFieldError` and emitted no report. The patched [2.18.13 line](https://repo.maven.apache.org/maven2/com/fasterxml/jackson/jackson-bom/2.18.13/jackson-bom-2.18.13.pom) retains the API used by the SDK. The [base Java runtime](../../core/dependencies.sha256) independently uses 2.22.4. Keep the two classpaths separate.

The [reader POM](../../comparison/java/pom.xml) retains EHRbase SDK 2.37.0, its Archie 3.13.0 dependencies and HAPI FHIR R4 9.0.1. The following sources were checked on Maven Central on 2026-12-18.

| Dependency | Previous | Selected for replay |
|---|---|---|
| Jackson core and databind | 2.19.4 | 2.18.13 with JSR-310 raised from 2.18.2 to 2.18.13 |
| [Jackson annotations](https://repo.maven.apache.org/maven2/com/fasterxml/jackson/core/jackson-annotations/2.22/jackson-annotations-2.22.pom) | 2.21 | 2.22 for the API shared by Jackson 2.x and HAPI's separate Jackson 3.1.8 |
| [Guava](https://repo.maven.apache.org/maven2/com/google/guava/guava/33.7.2-jre/guava-33.7.2-jre.pom) | 33.4.0-jre | 33.7.2-jre with failureaccess 1.0.3, Error Prone annotations 2.50.0, J2ObjC annotations 3.1 and JSpecify 1.0.1 replacing checker-qual |
| [OpenTelemetry API, context and common](https://repo.maven.apache.org/maven2/io/opentelemetry/opentelemetry-bom/1.67.0/opentelemetry-bom-1.67.0.pom) | 1.62.0 | 1.67.0 |

## Verification

Maven 3.9.11 resolved the [77-JAR lock](../../comparison/java/runtime.tsv) with strict checksums. All JAR SHA-256 values matched both the Maven repository and the external comparison cache. The 12 changed JARs declare Apache 2.0 via their own or inherited POMs. Other terms remain in the lock. Review grants, notices and embedded content before redistribution.

Follow the [Maven commands](../comparison/java.md#dependency-evidence) to regenerate the inventory. The [lock generator](../../comparison/java/lock.py) compares the selected tree to Maven's runtime classpath before emitting any rows. Reordered, duplicated, empty and incomplete classpaths failed the check. The generator also rejects unresolved licence declarations.

The [new result](../../comparison/results/java.json) reproduced all 12 OPT observations, including the known missing-description projection failure. HAPI preserved `12.30` and Boolean `false`. The probe now serializes a fixed date through Archie's mapper and compares an in-memory OpenTelemetry trace state to a Guava map after recording the original measurements. These checks use no exporter or network service. The [SDK instance checks](../../validation/instances/openehr/evidence.json) also reproduced both synthetic compositions and all 15 negative controls.

## Compare with Milestone 1 offline

Use a checkout containing revision `0038b74fb0364858ad98e4e394d8eaf59e0b0a88`. Prepare the fixtures and current JARs as in the [Java replay](../comparison/java.md#reproduction). From the repository root, read the original report directly from Git without installing the historical dependencies.

```sh
set -eu
umask 077
work=$(mktemp -d)
original=0038b74fb0364858ad98e4e394d8eaf59e0b0a88
git show "$original:comparison/results/java.json" > "$work/milestone1.json"
python3 -IB scripts/comparison-java.py > "$work/replay.json"
python3 -IB comparison/java/check.py "$work/replay.json" --milestone1 "$work/milestone1.json"
```

The [checker](../../comparison/java/check.py) verifies the original report digest before comparing the SDK identity, fixture manifest, HAPI results and every case field except elapsed time. JVM and memory samples are observations of each run. The current report must match the current lock digest, dependency order and declared licences. The original lock remains available with `git show "$original:comparison/java/runtime.tsv"`.
