# .NET OPT 1.4 comparison

**Executed 2026-12-18 UTC.** The [runner](../../comparison/dotnet/Program.cs) built in Release mode on Debian 13 x64 with .NET SDK 10.0.405, runtime 10.0.16 and [DotnetOpenEhr.Templates 2026.623.26-beta.0](https://www.nuget.org/packages/DotnetOpenEhr.Templates/2026.623.26-beta.0). The [raw observations](../../comparison/results/dotnet.json) match the [shared manifest](../../comparison/fixtures/manifest.json) for all **29 selected nodes across seven valid fixtures**. The parser accepted an invalid template without its ID and lost structured slot expressions in the public temperature model. Both issues matter for strict conversion.

## Observations

| Case | Guard / native | Finding |
|---|---|---|
| 01 temperature | accepted / accepted | The actual OPT identifier, COMPOSITION root, target nodes and unit intervals survived. Cel [0, 100) and [degF] [30, 200) both had precision 1. Six slot assertions returned empty text. |
| 02 synthetic | accepted / accepted | Single-unit interval [0, 10] with precision 2. |
| 03 finite | accepted / accepted | EVENT object occurrences 2..4, attribute existence 1..1 and container cardinality 1..* stayed distinct. |
| 04 units | accepted / accepted | The parser exposed m (0, 10] with precision 2 and cm [1, 950) with precision 0. |
| 05 optional | accepted / accepted | OBSERVATION 0..* and ELEMENT 0..1 retained with optional parent attributes and 0..* container cardinalities. |
| 06 codes | accepted / accepted | CODE_PHRASE exposes local terminology and both codes at0005 and at0006. No external terminology resolution was attempted. |
| 07 missing ID | accepted / accepted | **False acceptance.** Header metadata lacked template_id. The runner flags the omission. Require a separate identity and XSD check. |
| 08 wrong namespace | accepted / rejected | Native Opt14ParseException. |
| 09 malformed | accepted / rejected | Native XML stack raised XmlException. |
| 10 DOCTYPE | rejected / not-run | The wrapper blocked it before parsing. This measures wrapper policy only. |
| 11 unknown type | accepted / rejected | Native Opt14ParseException for an unsupported xsi:type discriminator. This does not establish coverage of all unknown elements. |
| 12 no description | accepted / accepted | Correctly accepts this optional omission. |

The public OPT contains six `ARCHETYPE_SLOT/includes/expression` trees. Separate XML inspection counted six, and the native walk counted six assertions with blank `RawText`. [ReadAssertion](https://github.com/GinoCanessa/dotnet-openehr-sdk/blob/ebd243ccbd0e7a4bdde12c522d1e1ee4377e3b0b/src/DotnetOpenEhr.Templates/Opt14DefinitionReader.cs#L586-L600) reads `string_expression` and `tag`. The [assertion type](https://github.com/GinoCanessa/dotnet-openehr-sdk/blob/ebd243ccbd0e7a4bdde12c522d1e1ee4377e3b0b/src/DotnetOpenEhr.Archetypes/Aom2/Constraint/Assertion.cs) has no structured expression field. For this parser, inventory those source constructs before import and block required but untranslated semantics. The [reader](https://github.com/GinoCanessa/dotnet-openehr-sdk/blob/ebd243ccbd0e7a4bdde12c522d1e1ee4377e3b0b/src/DotnetOpenEhr.Templates/Opt14DefinitionReader.cs#L20-L40) also identifies omissions such as annotations and referenceSetUri. Their behaviour was not separately exercised.

## Method and limits

- The wrapper compares the sorted fixture inventory and SHA-256 values with manifest version 1. Only named, nonsymlink fixture files up to 1 MiB are admitted. A UTF-8 check and a conservative DOCTYPE/NUL check precede the library call. This is a controlled test harness for the pinned corpus. Do not expose it as an upload service.
- [Opt14XmlParser.Load](https://github.com/GinoCanessa/dotnet-openehr-sdk/blob/ebd243ccbd0e7a4bdde12c522d1e1ee4377e3b0b/src/DotnetOpenEhr.Templates/Opt14XmlParser.cs) reads an in-memory stream with `Lenient = false`. It uses an embedded BMM and disables DTD processing and XML resolution. Results come only from the native AOM graph, without substituting XML values or oracle expectations. The OPT identifier is `HeaderMetadata["template_id"]`. The separate `TemplateId` property is a FLAT-friendly concept identifier.
- Paths concatenate attribute names for the specified single-branch comparisons. They cannot disambiguate multiple siblings on their own. A maximum of −1 represents an unbounded count. A precision number is emitted only for a closed singleton interval. Native magnitudes are doubles. These fixtures do not establish arbitrary decimal fidelity.
- Each `elapsedMs` measures one native call, including any initialization during that call. The recorded sum was 89.205 ms, including 82.290 ms for the first call. The process peak working set sampled before result serialization was 53,096,448 bytes. This single ordered run is unsuitable for speed rankings.
- A second execution reproduced observations after removing timing and peak working set. A separate run with an intentionally wrong manifest digest failed before parsing. Neither the parser nor these checks validate a full Composition, round trip, FHIR artifact, rendering or clinical equivalence. No Firely API was exercised.

## Reproduction

Use the [shared fixture builder](../../scripts/comparison-fixtures.py) from repository root. Run `python3 scripts/comparison-fixtures.py --fetch` on first use, then `python3 scripts/comparison-fixtures.py` for offline verification. Set `CASES` to its external directory containing the twelve OPTs. The session used `/workspace/bridge-comparison-cache/cases`. The toolchain and package cache stayed outside the repository.

```sh
export DOTNET_ROOT=/workspace/bridge-toolchains/dotnet
export PATH="$DOTNET_ROOT:$PATH"
export DOTNET_CLI_HOME=/workspace/bridge-toolchains/dotnet-home
export NUGET_PACKAGES=/workspace/bridge-toolchains/dotnet-packages
export DOTNET_CLI_TELEMETRY_OPTOUT=1 DOTNET_GENERATE_ASPNET_CERTIFICATE=false
export DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE=true DOTNET_NOLOGO=1
CASES=/workspace/bridge-comparison-cache/cases
dotnet --version
dotnet restore comparison/dotnet --locked-mode --source https://api.nuget.org/v3/index.json
dotnet build comparison/dotnet -c Release --no-restore
dotnet comparison/dotnet/bin/Release/net10.0/BridgeComparison.dll \
  comparison/fixtures/manifest.json "$CASES" > /tmp/dotnet-replay.json
```

The observed [Microsoft release metadata](https://builds.dotnet.microsoft.com/dotnet/release-metadata/10.0/releases.json) identifies SDK 10.0.405 released 2026-12-08. For Linux x64 the [archive](https://builds.dotnet.microsoft.com/dotnet/Sdk/10.0.405/dotnet-sdk-10.0.405-linux-x64.tar.gz) verified before local extraction with SHA-512 `04194d97c08e371b9a91fa0617ad23dc6b228d3f7c776201c01af1433d569f95f3f30c88c6617c3bbc70f54eb8b4c4333a8b02bdb3ec80fb684dce54e2a37da5`. Extract that verified archive to an empty local DOTNET_ROOT, or point DOTNET_ROOT at an existing installation of this SDK. Restore needs NuGet or a prepared local package cache. The runner uses local data only.

The [NuGet manifest](https://api.nuget.org/v3-flatcontainer/dotnetopenehr.templates/2026.623.26-beta.0/dotnetopenehr.templates.nuspec) pins source revision `ebd243ccbd0e7a4bdde12c522d1e1ee4377e3b0b`. [Comparison to the Milestone 0 revision](https://github.com/GinoCanessa/dotnet-openehr-sdk/compare/ebd243ccbd0e7a4bdde12c522d1e1ee4377e3b0b...305c3c3cdfc2998c78c42daa02c003a940a116f8) showed only README and GitHub skill file changes across five commits. No changes to src. All nine restored package manifests name the same NuGet revision and version. [packages.lock.json](../../comparison/dotnet/packages.lock.json) records the dependency graph and content hashes. [Third-party notices](../../comparison/dotnet/NOTICES.md) describe a terminology licence conflict that requires clarification before redistribution.
