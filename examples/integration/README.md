# Calling the local Web Template bridge

These examples use the same Java 21 converter on the [synthetic measurements](../conversion/measurements.json). They request an extended review draft dated 2026-12-18. The draft omits the mandatory coded surface question. Seeing `review` means the output still needs review, even if the FHIR resource passes structural validation.

| Caller | How it works |
|---|---|
| [Java](JavaBridge.java) | Embeds `Conversions.convert`, reads the file with `JsonIO.read` and recomputes the source and compact Questionnaire hashes. |
| [Node.js](bridge.mjs) | Uses the built-in `execFile` API with a Java argument array, a timeout and a bounded output buffer. |
| [.NET](dotnet/Program.cs) | Uses `ProcessStartInfo.ArgumentList` and `System.Text.Json`. The project has no NuGet package dependencies. |

## Run the check

Use Bash, Python 3, a JDK 21 with the compiler module, Node.js 24 and the .NET 10 SDK on the PATH. Run from the repository root. The first command can fetch missing checksum-locked JARs. Drop `--fetch` when using a populated cache.

```sh
export BRIDGE_M2=.cache/m2
python3 scripts/core.py --m2 "$BRIDGE_M2" --fetch build
bash scripts/check-conversion-integrations.sh
```

The [check](../../scripts/check-conversion-integrations.sh) compiles the two examples that need a build in a temporary directory. It compares all three JSON summaries and verifies the source digest against the local bytes. It also exercises a refused synthetic input and checks that neither its file name nor its contents appear in the examples’ output.

The expected status is `review` with `projected=6` and `total=7`. The summary also includes `sourceSha256` and `targetSha256`. These are structural counts and file or resource digests. They do not measure clinical accuracy.

## Run one caller

After building the core, set the trusted classpath for the examples. The paths below use the Unix classpath separator.

```sh
export BRIDGE_CLASSPATH="$PWD/.cache/core/classes:$(python3 scripts/core.py --m2 "$BRIDGE_M2" classpath)"
fixture=examples/conversion/measurements.json

java -cp "$BRIDGE_CLASSPATH" examples/integration/JavaBridge.java "$fixture"
node examples/integration/bridge.mjs "$fixture"
dotnet build examples/integration/dotnet/BridgeExample.csproj \
  --artifacts-path "$PWD/.cache/integration-dotnet" -p:RestoreSources="$PWD/.cache" -p:NuGetAudit=false
dotnet .cache/integration-dotnet/bin/BridgeExample/debug/BridgeExample.dll "$fixture"
```

Each caller takes one local path and writes only the five summary fields on success. Blocked conversions and invalid input return a nonzero example exit code and a generic message. Use the [conversion tutorial](../../docs/tutorials/milestone2-conversion.md) to inspect detailed losses privately. Avoid logging the full result because it contains retained source data. All three callers share the same implementation. Matching summaries verify integration consistency and do not provide independent clinical validation.
