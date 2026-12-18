# Independent review of the Milestone 1 comparison

**18 December 2026 UTC.** All three readers exposed the expected properties of 29 selected nodes across seven valid templates. The clearest difference was how invalid inputs reached downstream processing. The Java experiment rejected every invalid control when its XMLBeans validation step was enabled. Parsing alone missed two. The result supports keeping explicit schema validation in the workflow. No reader has demonstrated full clinical fidelity.

## Replaying the comparison

I read the XML independently of the language runners and the fixture builder. I checked SHA-256 and the inventory against the [manifest](../../comparison/fixtures/manifest.json), blocked the DTD sentinel before parsing, and used lxml 6.1.1 with entity resolution, DTD loading and network access disabled. Seven files passed the local v1 XSD, three failed it, and case 09 failed XML parsing. Case 10 did not reach either parser or XSD. The [fixture report](fixtures.md) identifies the schema closure. The namespace is `http://schemas.openehr.org/v1`. The v2 namespace used in the later AM 1.4 XSD remains untested.

For each schema-valid case I traversed the attribute and child elements along each selected branch. A step had to match exactly one child. I compared template identity, root RM type, object type and occurrences, available node IDs, attribute existence, collection cardinality, unit-specific magnitude intervals and precision, and local terminology and code lists where applicable. For example, in case 03 an event can occur 2–4 times. Its attribute must be present and the collection allows one or more members. A single repeat flag cannot distinguish these constraints.

I then replayed the [Java](java.md), [TypeScript](typescript.md) and [.NET](dotnet.md) runners against those twelve files from the local cache. Removing elapsed time, heap and resident memory figures left the same recorded observations for each runtime. The comparison uses one XML schema family and one public template plus synthetic variations. The common facts cover selected branches only. Application performance, arbitrary decimal precision, alternatives with ambiguous paths and expression execution were outside this test.

| Reader | Invalid cases accepted by the native reader | Separate controls and observed limitations |
|---|---|---|
| [Java SDK 2.37.0](../../comparison/results/java.json) | 07 missing ID and 11 unknown type | XMLBeans validation rejected both before projection. The valid case 12 omitted an optional description and triggered an exception in Web Template generation. |
| [Ehrtslib 0.24](../../comparison/results/typescript.json) | 07, 08 wrong namespace, 09 malformed XML and 11 | All four produced Web Templates. Case 11 lost unit restrictions. The generated general magnitude limits on case 01 apply to the first unit only. |
| [DotnetOpenEhr 2026.623.26-beta.0](../../comparison/results/dotnet.json) | 07 | The native model lacked its template ID. The public case exposed six blank slot assertion texts. A Web Template generator was not exercised. |

Each wrapper stopped case 10 before calling its native reader. This establishes the harness policy only. A pass in a regression checker can mean that a known failure was reproduced. Keep the native outcome, schema result, projection and loss evidence separate. Never manufacture missing metadata to make a projection succeed.

## Dependency and contract checks

- I verified all 77 comparison JAR digests in classpath order using the [runtime inventory](../../comparison/java/runtime.tsv). The Java comparison exercises HAPI R4 serialization of two scalars. Neither its mixed Jackson versions nor the framework's parser establish general library compatibility. The inventory includes multiple licence families and exceptions. Review the precise grants and notices before redistribution.
- The TypeScript runner checked the pinned source archive and npm lock, installed versions and input digests. Node 24.22.3 required `--experimental-transform-types` for this source. The [lock](../../comparison/typescript/package-lock.json) covers only the imported entry points' dependency tree. The [Ehrtslib source](../../comparison/typescript/source.json) has separate terms.
- I compared all nine NuGet package metadata content hashes with the [lock](../../comparison/dotnet/packages.lock.json) and recomputed each archive's SHA-512 against its local sidecar. These are distinct checks. The [.NET notices](../../comparison/dotnet/NOTICES.md) flag conflicting terms for bundled terminology. No redistribution clearance follows from the manifest. I also compiled the [C# integration example](../tutorials/proof-of-concept.md) using SDK 10.0.405, target net10.0, runtime 10.0.16 and no NuGet sources. Its Node subprocess returned the exact [expected JSON](../../examples/poc/result.json). This check did not cover .NET 8 or a native FHIR implementation.

## Isolated canonical validator

The Java [contract checker](../../core/src/main/java/org/openehr/bridge/SchemaChecks.java) uses a separate [dependency tree](../../core/dependencies.json). Its [seven JAR digests](../../core/dependencies.sha256) were verified against the resolved classpath. The lock covers the runtime, excluding Maven build tools. The clinical parser dependencies above are absent. I implemented this checker during the review. Its runtime checks are implementation evidence, separate from the independent XML comparison.

The networknt 2.0.8 POM uses Jackson 2.22.1. The 3.0.9 POM uses the Jackson 3 API. Ajv 8.20.0 is an MIT-licensed Node alternative assessed from its manifest only. I inspected these sources on 18 December 2026. The [core inventory](../../core/NOTICES.md) identifies runtime licences and embedded components. YAML support is excluded.

| Retrieved source | SHA-256 |
|---|---|
| [networknt 2.0.8 POM](https://repo.maven.apache.org/maven2/com/networknt/json-schema-validator/2.0.8/json-schema-validator-2.0.8.pom) | `f279aa8a5f19e1ba211e24a552af3b39c5c6c36b146c44d8b29a182c4208e223` |
| [networknt 3.0.9 POM](https://repo.maven.apache.org/maven2/com/networknt/json-schema-validator/3.0.9/json-schema-validator-3.0.9.pom) | `b1ade5b1ae74f4abc77a614d257842033256157e3f500ce7a9e3a0da3d2bcdb1` |
| [Ajv 8.20.0 registry metadata](https://registry.npmjs.org/ajv/8.20.0) | `da1e811c437dcaed32870e5023e0a1fc6e672027023a0648fddfbc122fb84c58` |
| [networknt 2.0.8 schema loader](https://raw.githubusercontent.com/networknt/json-schema-validator/2.0.8/src/main/java/com/networknt/schema/resource/SchemaLoader.java) | `9297620324843e6f97981e89ac29c8baf4762c15305a623bc93b2825b84d73de` |

The validator takes only the three fixed schema names from a trusted local directory and denies external resource loading. I compiled it with OpenJDK 21.0.13 and Maven 3.9.11. The example models and registry passed. Temporary tests refused a missing, oversized, symlinked or malformed schema, trailing JSON, and references to a local file or an external URN. An extra input field and a newline in an identifier produced a keyword and schema evaluation path without the supplied key or value. These tests do not validate clinical decisions, verify reviewer identity or resolve terminology.

## Canonical assessment checks

I checked the three model examples, draft registry and generated assessment reports with Python jsonschema 4.26.0 (Draft 2020-12) as a second implementation. The [cross-language checks](../../scripts/check-contracts.sh) compiled the generated Java, TypeScript and .NET types. Java and .NET preserved the JSON trees, including explicit null upper bounds. TypeScript checked the fixture literals and Node preserved the JSON trees.

The Java CLI returned exit 3 and a blocked report for the forward Boolean and reverse questionnaire examples in strict mode. The forward temperature example in extended mode returned exit 0 with status `review`. No example acquired structural or semantic coverage. Exit 0 here means the assessment ran. Supplying the questionnaire without a clinical source in the forward direction returned exit 2. The checker also refused strict reports with missing losses, only warnings for mandatory losses, unknown loss sources or fabricated coverage. This checks internal consistency. Verifying a report against original source bytes and clinical evidence remains a separate responsibility.
