# Java comparison on OPT 1.4

**2026-12-18 UTC.** The EHRbase SDK's XMLBeans model retained the selected source constraints on all seven valid fixtures. EHRbase generated a Web Template for six. The seventh was valid without a description and triggered an exception in the generator. Use schema validation before projection and retain the typed source when the generator fails.

[Recorded results](../../comparison/results/java.json) · [source expectations](../../comparison/fixtures/manifest.json) · [independent XML and XSD checks](../../comparison/fixtures/validation.json) · [Java probe](../../comparison/java/Probe.java)

The [security replay](../security/java-reader-update.md) uses the patched optional classpath, including annotations 2.22. All original per-case outcomes reproduced. The initialization and memory figures below describe the [Milestone 1 run](https://github.com/helgaarm/bidirectional-opeEhr-template-fhir-sdc-bridge/blob/0038b74fb0364858ad98e4e394d8eaf59e0b0a88/comparison/results/java.json).

## What ran

OpenJDK 21.0.13, EHRbase [SDK v2.37.0](https://github.com/ehrbase/openEHR_SDK/tree/655fb6e8c0c264515b5d52405f32f5cae63fb718), its OPT 1.4 bindings and XMLBeans 3.1.0, with [SDK-managed Archie 3.13.0](https://github.com/ehrbase/openEHR_SDK/blob/655fb6e8c0c264515b5d52405f32f5cae63fb718/bom/pom.xml). Archie is a dependency. This probe did not run its ADL parser. The measured stages are separate.

1. The launcher checks every JAR digest. The Java probe checks filenames, byte length (at most 1 MiB), digest and strict UTF-8 before parsing. A conservative lexical guard blocks the literal DOCTYPE token and NUL. XMLBeans is also configured to disable external DTD loading and reject entity resolution. JVM flags restrict external DTDs, external schemas and element depth. Only hash-locked fixtures are in scope. These controls do not establish the safety of the unguarded library.
2. `native` measures `TemplateDocument.Factory.parse` on a reader. `xmlBeansValidation` measures a separate `validate()` using the SDK's generated schema types. Invalid models stop there. `observed` comes directly from the typed constraints before projection. Parent attribute existence, container cardinality and child occurrences are recorded separately. The harness reads IDs and digests from the manifest without consulting its expected values.
3. `webTemplate` measures [OPTParser.parse(OPERATIONALTEMPLATE)](https://github.com/ehrbase/openEHR_SDK/blob/655fb6e8c0c264515b5d52405f32f5cae63fb718/web-template/src/main/java/org/ehrbase/openehr/sdk/webtemplate/parser/OPTParser.java#L175-L232) and its in-memory tree. This tree includes expanded RM nodes such as ELEMENT. An exported server Web Template may simplify it. Each selected branch is unique in this corpus. The probe keeps AQL paths and removes predicates only for comparing the selected single-branch paths. Ambiguous siblings would require a different matcher.

## Findings

| Cases | Observed outcome |
| --- | --- |
| 01–02 | Both source and projection retained the measured quantity bounds, open or closed endpoints and precision. In 01, Cel was [0, 100) and [degF] was [30, 200), each with precision 1. |
| 03–05 | The event's finite 2..4 occurrences survived. The separate m and cm constraints retained opposite endpoint inclusivity and precisions 2 and 0. Optional observation and element occurrences were distinguishable from the value's own 1..1. |
| 06 | The two local codes were returned on the defining code path. Projection also exposed them at the coded value. The run did not check external terminology. |
| 07 and 11 | Missing template ID and unknown type both deserialized. XMLBeans validation rejected both and the probe withheld projection. A successful parse alone would admit invalid inputs. |
| 08 and 09 | Wrong namespace and malformed XML raised native `XmlException`. |
| 10 | The wrapper rejected the inert external-entity case before XMLBeans ran. |
| 12 | The input passed both schema checks and all selected source probes. Projection raised `NullPointerException` when [the parser accessed the optional description](https://github.com/ehrbase/openEHR_SDK/blob/655fb6e8c0c264515b5d52405f32f5cae63fb718/web-template/src/main/java/org/ehrbase/openehr/sdk/webtemplate/parser/OPTParser.java#L226). Report a projection failure. Do not invent metadata. |

The Web Template exposes an archetype identifier for the observation and copies the parent element's node ID onto the value in these cases. Keep the source IDs and paths for identity. Projection checks cover RM types, occurrences, units and codes. They do not prove separate retention of every attribute constraint. XMLBeans exposes real bounds via Java `float`. All tested magnitude limits are small integers, so this is insufficient evidence for exact decimal conversion.

A separate HAPI FHIR R4 9.0.1 strict-parser test preserved `12.30` and `false` in a synthetic QuestionnaireResponse JSON serialization. The first dependency resolution selected Jackson annotations 2.19.4 and HAPI's Jackson 3.1.8 failed with a missing `JsonSerializeAs` class. Pinning annotations 2.21 per the [Jackson 3.1.8 BOM](https://repo.maven.apache.org/maven2/tools/jackson/jackson-bom/3.1.8/jackson-bom-3.1.8.pom) fixed that test. The run establishes neither profile validation nor general compatibility of the mixed Jackson versions.

The Milestone 1 run spent about 692 ms on the public case including first library initialization, then 11–15 ms each on cases 02–06. Timing includes decoding, guard, parse, schema validation, observations and projection. It excludes acquisition, compilation, file reads and HAPI. The JVM reported 42,325,672 heap bytes in use after HAPI and Linux reported a process high-water mark of 172,920 KiB at sampling time. These are single-run observations affected by cache, startup and garbage collection.

## Reproduction

Run from the repository root with JDK 21 including the compiler module and Python 3.12. The shared fixture builder uses lxml 6.1.1. Set `COMPARISON_CACHE` to a writable directory outside the repository if the default `/workspace/bridge-comparison-cache` is unavailable. The first two commands acquire pinned inputs and dependencies. The last two run offline.

```sh
export COMPARISON_CACHE="${COMPARISON_CACHE:-/workspace/bridge-comparison-cache}"
python3 scripts/comparison-fixtures.py --fetch
python3 scripts/comparison-java.py --fetch
python3 scripts/comparison-java.py > "$COMPARISON_CACHE/java-replay.json"
python3 comparison/java/check.py "$COMPARISON_CACHE/java-replay.json"
```

The launcher accepts `--m2 PATH` for an existing Maven repository. It compiles into a temporary directory, disables annotation processing and sets a 512 MiB heap cap on execution. An SLF4J no-provider warning goes to stderr. [The checker](../../comparison/java/check.py) compares recorded outcomes including known failures, excluding runtime-dependent timings, JVM identification and memory. Run it without an argument to check the committed snapshot against the oracle. A fresh download of all 77 locked JARs followed by offline replay reproduced the observed cases and HAPI results.

## Dependency evidence

The [POM](../../comparison/java/pom.xml) defines the direct inputs. The [runtime inventory](../../comparison/java/runtime.tsv) records selected dependency paths in classpath order, SHA-256, Maven's selected parent edge and licence names from the nearest declaring POM. Paths are relative to [Maven Central](https://repo.maven.apache.org/maven2/). This is a resolved tree, excluding evicted versions and Maven build plugins. It includes Apache, BSD, Eclipse, CDDL, GPL with exceptions, MPL and other terms. Verify individual grants, notices, alternatives and embedded assets before any distribution. JARs and source models are outside the repository.

For a dependency audit use [Maven 3.9.11](https://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/3.9.11/) after verifying its archive against the published SHA-512. Resolution used the Central-only [settings](../../comparison/java/settings.xml), plus an environment proxy and trust store outside the repository. Recreate the lock in temporary storage and inspect differences before adopting any refreshed dependency.

```sh
work=$(mktemp -d)
mvn --strict-checksums --settings comparison/java/settings.xml -f comparison/java/pom.xml \
  -Dmaven.repo.local="$work/m2" -DincludeScope=runtime -Dscope=runtime \
  -DoutputType=json -DoutputFile="$work/tree.json" -Dmdep.outputFile="$work/classpath" \
  org.apache.maven.plugins:maven-dependency-plugin:3.8.1:build-classpath \
  org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree
python3 comparison/java/lock.py "$work/tree.json" "$work/m2" "$work/classpath" > "$work/runtime.tsv"
diff -u comparison/java/runtime.tsv "$work/runtime.tsv"
```
