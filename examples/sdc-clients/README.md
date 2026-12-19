# Local SDC examples for Java, Node.js and .NET

Use the synthetic fixtures only. [Java](SdcClient.java) calls `SdcBridge.run` in memory and replays the entire saved envelope with `SdcBridge.verified`. [Node.js](client.mjs) and [.NET](dotnet/Program.cs) call the local Java CLI with argument arrays, a 30-second timeout and a 1 MiB result limit. All three require a synthetic review result with no persistence or clinical approval. They print a comparison summary and suppress the response, trace, warning arrays and child process diagnostics.

The `populate` summary includes `conversionWarningCode` with value `BRIDGE_CONVERSION_REVIEW` from `report.operationOutcome.issue[0].details.coding[0].code`. The [client helpers](../notice/) verify the full notice before returning the code. A host can choose how to display it. The [notice](../../contracts/conversion-warning.json) also accompanies `compose` in the core. The Observation examples stay within FHIR and omit this field.

## Run the shared check

Use Bash, Python 3, JDK 21, Node.js 24 and .NET SDK 10 from the repository root. The [check](../../scripts/check-sdc-clients.sh) needs a built Java core and its checksum-locked classpath. It builds the examples in a temporary directory with no npm or NuGet dependencies.

```bash
export BRIDGE_M2=.cache/m2
python3 scripts/core.py build
bash scripts/check-sdc-clients.sh
```

For first-time dependency acquisition, use `python3 scripts/core.py --fetch build` in place of the build command. The shared check itself runs offline.

| Operation and fixture | Result | Trace entries |
|---|---|---:|
| [Populate measurements, SDC 4](../sdc/population/measurements/request.json) | [In-progress QuestionnaireResponse](../sdc/population/measurements/resource.json) with two readings | 8 |
| [Extract Observations, SDC 4](../sdc/observations/request.json) | [Transaction preview](../sdc/observations/resource.json) with three proposed creates | 7 |
| [Extract Observations, SDC 3](../sdc/observations/request-stu3.json) | [Transaction preview](../sdc/observations/resource-stu3.json) with three proposed creates | 7 |

The population case uses the Milestone 5 measurement storage agreement. The [extraction examples](../../docs/mappings/sdc-observations.md) each have a separate coded form, completed response, clinical times and versioned mapping. The prefilled response cannot be passed directly to extraction. The fixed run date `2026-12-18` belongs to the report. Keep the clinical context with the original data. Never submit these synthetic Bundles.

## Run a client

After building the core, choose the operation and request path with a two-element argument array.

```bash
export BRIDGE_CLASSPATH="$PWD/.cache/core/classes:$(python3 scripts/core.py classpath)"
java -m jdk.compiler/com.sun.tools.javac.Main -proc:none -cp "$BRIDGE_CLASSPATH" \
  -d .cache/notice-java examples/notice/BridgeNotice.java
export BRIDGE_CLASSPATH="$PWD/.cache/notice-java:$BRIDGE_CLASSPATH"
clients=examples/sdc-clients
dotnet build "$clients/dotnet/SdcClient.csproj" --artifacts-path "$PWD/.cache/sdc-clients" \
  -p:RestoreSources="$PWD/.cache" -p:NuGetAudit=false
request=(observations examples/sdc/observations/request.json)
java -Xmx256m -cp "$BRIDGE_CLASSPATH" "$clients/SdcClient.java" "${request[@]}"
node "$clients/client.mjs" "${request[@]}"
dotnet .cache/sdc-clients/bin/SdcClient/debug/SdcClient.dll "${request[@]}"
```

To exercise prepopulation, set `request=(populate examples/sdc/population/measurements/request.json)` and run those last three commands again.

## What the check establishes

The integration test compares every client's exit code and complete output streams. It computes the source SHA-256 from the request bytes. For the target SHA-256, it writes compact UTF-8 from the expected resource with decimal scale intact. The population writer emits `authored` before `subject`, so the test uses that key order. These digests depend on the fixture serialization. A change from `171.20` to `171.2` changes the digest. Java hashes the compact resource, Node.js preserves original decimal tokens with `JSON.rawJSON`, and .NET reads the raw resource through `GetRawText()`.

Two negative cases replace the first height's unit and code with `kg` while retaining the locked test mapping, and supply a malformed population request with a marker in the payload and filename. Each client must exit 1 with empty standard output and only `SDC request refused.` on standard error. Even hashes can correlate records, so keep these examples restricted to synthetic tests.

The check passed on 2026-12-18 using OpenJDK 21.0.13, Node.js 24.22.3 and .NET SDK 10.0.405. Nine successful calls matched the expected summaries and six refusals matched the fixed output. See the [separate FHIR validation evidence](../../docs/research/sdc-runtime-fhir-validation.md) for the standards checks and limits.
