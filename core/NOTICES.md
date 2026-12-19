# Canonical core runtime dependencies

Reviewed on 18 December 2026. The [POM](pom.xml) declares the direct dependencies. The [resolved tree](dependencies.json) and [SHA-256 list](dependencies.sha256) identify the seven runtime JARs. Each path in the list is relative to the [Maven Central repository](https://repo.maven.apache.org/maven2/). The [build helper](../scripts/core.py) verifies those bytes before use. Maven plugins, the JDK and the [parser comparison](../docs/comparison/decision.md) have separate dependency sets.

| Artifact and version | Licence evidence | Files and components to check before redistribution |
|---|---|---|
| `com.networknt:json-schema-validator:2.0.8` | [Apache-2.0 in the POM](https://repo.maven.apache.org/maven2/com/networknt/json-schema-validator/2.0.8/json-schema-validator-2.0.8.pom) | The JAR includes repackaged Apache Commons Validator routines under `com/networknt/org/apache/commons/validator`. Review their upstream notices. |
| `com.ethlo.time:itu:1.14.0` | [Apache-2.0 in the POM](https://repo.maven.apache.org/maven2/com/ethlo/time/itu/1.14.0/itu-1.14.0.pom) | Preserve applicable upstream attribution. |
| `com.fasterxml.jackson.core:jackson-databind:2.22.4` and `jackson-annotations:2.22` | Apache-2.0 in each JAR | Keep `META-INF/LICENSE` and `META-INF/NOTICE`, including credit to Tatu Saloranta and contributors. |
| `com.fasterxml.jackson.core:jackson-core:2.22.4` | Apache-2.0 in the JAR, with additional terms for numerical code | Keep the Jackson files above and the three embedded licence files below. |
| `org.slf4j:slf4j-api:2.0.17` and `slf4j-nop:2.0.17` | MIT in both JARs | Preserve `META-INF/LICENSE.txt`, including the copyright and permission notice of QOS.ch Sarl. |

Jackson Core bundles FastDoubleParser by Werner Randelshofer and Schubfach by Raffaello Giulietti. The JAR includes `META-INF/FastDoubleParser-LICENSE` and `META-INF/Schubfach-LICENSE` under MIT. Its `META-INF/FastDoubleParser-ThirdParty-LICENSE` also covers code from fast_double_parser (BSL-1.0), fast_float (MIT) and bigint (BSD-2-Clause).

This source tree carries references and checksums. Before packaging binaries, obtain the applicable [Apache License 2.0](https://www.apache.org/licenses/LICENSE-2.0), preserve third-party licence text and notices, and check the precise upstream versions. This inventory does not grant redistribution rights or establish vulnerability status.

The reverse writer uses the JDK XML API. The optional Archie generator, SDK, XML and FHIR validators and Ehrtslib readback have [separate dependencies and content terms](../docs/research/licensing-analysis.md#milestone-3-draft-generation-and-validation). They run outside the core classpath.
