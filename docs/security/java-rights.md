# Java archive rights review

**18 December 2026 UTC · Redistribution remains blocked.** The [archive evidence](../../validation/readiness/rights/java/evidence.json) supplements the [licence report](../../validation/readiness/supply/licences.tsv). It covers seven [core JARs](../../core/dependencies.sha256), 77 [optional reader JARs](../../comparison/java/runtime.tsv) and four additional [SDK check JARs](../../validation/instances/openehr/runtime.tsv). Both caches have the same Jackson Annotations 2.22 bytes. The 88 entries therefore describe **87 distinct archives**. Keep the core and reader classpaths separate. See the [validator review](validator-rights.md) for the HL7 CLI.

## Evidence and limits

All 88 SHA-256 pins matched. The 87 archives contain 34,012 files, including 27,196 class files. Sixty-one archives carry matching Maven identity properties. For every archive we followed the published POM chain to a direct licence declaration. All 123 POM hashes are recorded, including parent files. Core Apache licence names use the inventory's Apache-2.0 spelling. The raw declarations remain in the evidence.

| Check | Result |
|---|---|
| Named licence, attribution, copyright and notice files | 65 files in 35 JARs, with 38 distinct texts. `fileReview` identifies each by SHA-256. Of these 35 JARs, itu includes only a dependency statement and Jackson JSR310 includes a short Apache reference and notice. The other 52 JARs had no matching filenames. Check source headers and obtain applicable texts in every case. |
| Embedded Maven properties | 16 additional identities across JAXB Core, JAXB Impl, Kryo5 and ICU4J. Each has an embedded POM, properties file and matching classes or data paths. ICU module identities can be internal to the build. |
| Relocated classes | Five occurrences matched exact versions in embedded POM dependencies. Two Jackson releases use the same FastDoubleParser version, giving four distinct additional identities. The [advisory review](advisory-scan.md) can use all 20 embedded Maven identities. |
| Source review | 61 member digests across 22 matching release source archives, including third-party notices and selected headers. All reference paths are relative to [Maven Central](https://repo.maven.apache.org/maven2/). |

The [checker](../../validation/readiness/rights/java/check.py) records manifest licence and copyright fields separately. It checks reviewed paths in 27 JARs. For each `material` group, `patterns` gives the regular expression. Sort matching member paths by Unicode code point. For each, concatenate its UTF-8 path, a zero byte and the raw 32-byte SHA-256 of its decompressed bytes. Hash that combined stream with SHA-256. These selections can overlap.

Package paths, source headers and build metadata support attribution. They leave open which upstream files changed, which modules were published independently, and which classes a particular service would load. No upstream build or signature verification was performed. No additional nested archive or native binary matched the checked filename extensions. That check can miss renamed files and copied code. This review excludes build plugins, the JDK and the distribution image.

## Findings for the owner

For any proposed bundle, identify the exact files, modifications and intended uses. Obtain the complete terms and applicable notices, including text missing from these archives. Review each licence choice, source obligation, exception and downstream permission with the owner. No option was selected.

| Component | What needs review |
|---|---|
| [Core dependencies](../../core/NOTICES.md) and all three Jackson Core versions | Networknt carries nine classes from four Apache Commons Validator routines with Apache-2.0 source headers. Confirm their revision and NOTICE. FastDoubleParser is 1.0.90 in Jackson 2.18.13 and 2.0.1 in 2.22.4 and 3.1.8. Preserve Jackson attribution and all three numerical licence files, including Schubfach, FastDoubleParser, fast_double_parser, fast_float and bigint. Retain all copyright variants and check the exact derived portions. Licence links alone cannot identify the code revisions. |
| JCL over SLF4J 2.0.16 | The POM, manifest and [Commons Logging source headers](https://repo.maven.apache.org/maven2/org/slf4j/jcl-over-slf4j/2.0.16/jcl-over-slf4j-2.0.16-sources.jar) indicate Apache-2.0. The JAR's only named licence file is QOS.ch MIT text. Preserve both pending clarification from the maintainer. |
| Kryo5 5.6.2 | Both named licence and NOTICE files match [Objenesis 3.4](https://repo.maven.apache.org/maven2/org/objenesis/objenesis/3.4/objenesis-3.4-sources.jar) exactly. Retain them. Separately obtain the BSD notices for Kryo 5.6.2, ReflectASM 1.11.9, MinLog 1.3.1 and ASM 5.1. MinLog's embedded POM declares three-clause BSD. The sampled source lacks the full conditions. |
| JAXB, Activation and Jakarta | Check JAXB Core and TXW2 2.3.0.1 and Istack 3.0.5 for Oracle CDDL, GPLv2, per-file Classpath exception designations and source duties. The JAXB Impl 2.3.3 group includes JAXB Runtime and TXW2 2.3.3 and Istack 3.0.11 with Eclipse Distribution License and BSD notices. Its third-party list marks wagon-http-lightweight as pending. Project lists include build and test tools whose presence in these binaries remains unproven. Activation 1.1.1 includes GPL text and conditional exceptions beyond its CDDL declaration. Check EPL secondary conditions for Jakarta JSON and Annotations. |
| [Saxon-HE 13.0](https://repo.maven.apache.org/maven2/net/sf/saxon/Saxon-HE/13.0/Saxon-HE-13.0-sources.jar) and [XMLBeans 3.1.0](https://repo.maven.apache.org/maven2/org/apache/xmlbeans/xmlbeans/3.1.0/xmlbeans-3.1.0-sources.jar) | Review Saxon's MPL-2.0 source availability, secondary licence restrictions, older boilerplate, Apache regex and W3C schema terms. Its JSON number conversion includes WebPKI, V8 and Lucent notices. The Lucent text calls for the full notice in copies and supporting documentation. XMLBeans has Apache-2.0 files alongside Apache 1.1 headers for JInvokable, MInvokable and JamServiceContext. Review acknowledgment, naming restrictions and NOTICE references to BEA, Xerces-J, Axis, XML Commons resolver and W3C. |
| Other copied material | OpenTelemetry Context credits [weak-lock-free](https://github.com/raphw/weak-lock-free/blob/ad0e5e0c04d4a31f9485bf12b89afbc9d75473b3/src/main/java/com/blogspot/mydailyjava/weaklockfree/WeakConcurrentMap.java) at a source revision. OkHttp credits Twitter HPACK. Confirm revisions separately. Review Guava and OkHttp public suffix data, ICU4J Unicode and dictionary terms, Commons Codec phonetic data, ANTLR templates and all eleven Javassist Java source backup files. |

For Apache-2.0 material, check licence delivery, readable applicable NOTICE attribution, retained source notices and prominent change records. For MIT and BSD material, retain permission notices, copyright, conditions and disclaimers as required, including BSD binary attribution and non-endorsement provisions where applicable. Preserve Boost terms and verify any object-code exception. For MPL, LGPL, EPL, GPL and CDDL material, review source access, modification, linking and distribution requirements in the actual proposed package.

### Separate content rights

- Networknt carries 19 JSON Schema resources, RFC 5892 data and Unicode DerivedJoiningType 15.0.0. Review each origin. XMLResolver's data classifier includes a W3C notice requiring a user-visible copy, prior notices and change records. Check RDDL and catalog documents separately.
- EHRbase OPT 1.4 contains 12 XSD files and 731 compiled schema files. One XSD matches the external CompositionTemplate 1.0.1 bytes with SHA-256 `9e7241723cb72a13e2ec88e77ff39dcce05426c466ae5c253ec44cd69fdf884a`. Check [model rights](model-rights.md), Ocean Informatics attribution and generated bindings before considering distribution.
- Archie includes six terminology files covering translations and external sets from ISO 3166-1, ISO 639-1 and IANA. Check provenance and transformation permissions. Keep the [terminology review](../research/licensing-analysis.md) separate from library declarations. HAPI's storage response CodeSystem explicitly names Apache-2.0. Review the HL7 utilities' SPDX CodeSystem, OID and language data, translation files and generated R4 content independently.

## Replay offline

From the repository root on Linux with Python 3.12, run the 12 controls and reconcile the pinned evidence with the three locks, [SBOM](../../validation/readiness/supply/bridge.cdx.json) and licence report. These commands use only the checkout and standard library.

```sh
dir=validation/readiness/rights/java
python3 -IB -m unittest discover -s "$dir" -v
python3 -IB "$dir/check.py"
```

For the optional byte checks, use trusted private directories with absolute paths. Prepare `BRIDGE_M2` and `COMPARISON_CACHE` using the [operations](../tutorials/operations.md) and [reader](../tutorials/runtime-assessment.md) instructions. The comparison cache needs both `java-m2` and `instance-sdk`. For the separate references check, list SHA-256 values and relative Maven paths. During connected preparation acquire those exact 145 files from Maven Central under `JAVA_REFERENCES`, retaining the directory hierarchy. Reuse verified local POMs where available.

```sh
python3 -IB "$dir/check.py" --list-references
python3 -IB "$dir/check.py" --archives
python3 -IB "$dir/check.py" --references "$JAVA_REFERENCES"
```

The checker opens digest-verified archives locally without extraction or execution. For upgrades, preserve prior evidence and independently review the new POM chains, archive observations, source headers, unresolved terms and advisory coverage. Update the reviewed digest only after reviewing the full diff. Keep all downloaded files out of the repository.
