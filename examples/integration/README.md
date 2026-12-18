# Calling the local bridge from Java, Node.js and .NET

These examples use the same Java 21 converter in both directions, with a fixed review date of 2026-12-18. They print only the status, structural counts and SHA-256 digests. Keep full results private because they can contain source text, codes and expressions.

| Source and requested mode | Expected result | Meaning of `targetSha256` |
| --- | --- | --- |
| [Measurements Web Template](../conversion/measurements.json), extended | `review`, 6 of 7 nodes projected. The mandatory coded surface question is omitted. | Compact Questionnaire JSON |
| [Medication intake R4 Questionnaire](../reverse/inputs/medication-intake.json), extended | `review`, 6 of 6 items projected into generic storage. The entry role, clinical context and terminology still require review. | Exact UTF-8 bytes of `opt.xml`, excluding the surrounding JSON quotes |
| Medication intake, strict | No OPT, no summary and a nonzero exit | No target |

[Java](JavaBridge.java) calls `Conversions.convert` and `ReverseConversions.convert` directly. [Node.js](bridge.mjs) uses `execFile` with an argument array and a bounded output buffer. [.NET](dotnet/Program.cs) uses `ProcessStartInfo.ArgumentList` and `System.Text.Json` without NuGet package dependencies. Both CLI clients use a 30-second timeout. All three check the draft XML digest before printing a reverse summary.

## Run the check

Use Bash, Python 3, a JDK 21 with the compiler module, Node.js 24 and the .NET 10 SDK on the PATH. Run from the repository root. The first build can fetch missing checksum-locked JARs. Drop `--fetch` when using a populated cache.

```sh
export BRIDGE_M2=.cache/m2
python3 scripts/core.py --m2 "$BRIDGE_M2" --fetch build
bash scripts/check-conversion-integrations.sh
```

The [check](../../scripts/check-conversion-integrations.sh) compares all three summaries for each direction and verifies the exact source file digests. It calls `verify-reverse` to replay the reverse envelope and checks the underlying strict result for exit code 3, zero projected items and no `opt`. It also verifies that invalid files and strict refusals expose no input paths or values. Matching summaries establish integration consistency. See the separate [R4 input validation](../../docs/research/reverse-fhir-validation.md) for standards checks.

## Run one caller

After building the core, configure the trusted classpath. These examples use the Unix classpath separator.

```sh
export BRIDGE_CLASSPATH="$PWD/.cache/core/classes:$(python3 scripts/core.py --m2 "$BRIDGE_M2" classpath)"
dotnet build examples/integration/dotnet/BridgeExample.csproj \
  --artifacts-path "$PWD/.cache/integration-dotnet" -p:RestoreSources="$PWD/.cache" -p:NuGetAudit=false
client=.cache/integration-dotnet/bin/BridgeExample/debug/BridgeExample.dll
```

For [forward conversion](../../docs/tutorials/milestone2-conversion.md) pass a local Web Template path.

```sh
fixture=examples/conversion/measurements.json
java -cp "$BRIDGE_CLASSPATH" examples/integration/JavaBridge.java "$fixture"
node examples/integration/bridge.mjs "$fixture"
dotnet "$client" "$fixture"
```

For reverse conversion pass `reverse`, a local R4 Questionnaire path and the mode.

```sh
form=examples/reverse/inputs/medication-intake.json
java -cp "$BRIDGE_CLASSPATH" examples/integration/JavaBridge.java reverse "$form" extended
node examples/integration/bridge.mjs reverse "$form" extended
dotnet "$client" reverse "$form" extended
```

Replacing `extended` with `strict` makes each example exit 1 with only `No draft available for review.` on standard error. The clients deliberately use this same response for invalid input. A successful extended summary still requires private review of the underlying losses before any clinical use.
