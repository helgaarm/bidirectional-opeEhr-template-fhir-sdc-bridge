# Calling the clinical data bridge from Java, Node.js and .NET

Use the two pinned **synthetic** contracts only. The [Java example](DataClient.java) embeds `ClinicalData` and verifies the complete result by replay. The [Node.js example](client.mjs) and [.NET example](dotnet/Program.cs) call the same local Java engine through `org.openehr.bridge.Main clinical-data`. They pass argument arrays without a shell, bound the result to 1 MiB and stop the child after 30 seconds. All three supply the fixed run date `2026-12-18`. The separate context file supplies the clinical timestamps.

## Reproduce the CI check

Use Bash, Python 3, JDK 21, Node.js 24 and .NET SDK 10 from the repository root. The [check](../../scripts/check-data-clients.sh) reuses the built Java classes and checksum-locked dependencies. It compiles the examples in a temporary directory and uses no npm or NuGet packages.

```bash
export BRIDGE_M2=.cache/m2
python3 scripts/core.py build
bash scripts/check-data-clients.sh
```

For initial acquisition only, use `python3 scripts/core.py --fetch build` in place of the build command. A populated cache allows the whole check to run offline. Use the same `BRIDGE_M2` setting for both steps.

The script emits four summary lines, one per successful case below. It checks the clients' complete output streams against expected counts and independently computed hashes. Each client requires `review`, `synthetic-only`, a matched answer readback and no clinical approval. The clients suppress resource content, trace entries, source paths and child diagnostics.

In both directions the summary includes `conversionWarningCode` with value `BRIDGE_CONVERSION_REVIEW`. The [client helpers](../notice/) compare `report.operationOutcome` with the [conversion notice](../../contracts/conversion-warning.json) before returning that code. Hosts can choose to display the text in the reviewer's language. The warning leaves the review status, existing findings and exported bytes unchanged.

| Source | Expected resource | Answers | Groups | Missing optional items |
|---|---|---:|---:|---:|
| [Medicines response](../data/medicines/response.json) | [Composition](../data/medicines/composition.json) | 5 | 3 | 1 |
| [Medicines composition](../data/medicines/composition.json) | [Returned response](../data/medicines/returned.json) | 5 | 3 | 1 |
| [Measurements response](../data/measurements/response.json) | [Composition](../data/measurements/composition.json) | 6 | 2 | 1 |
| [Measurements composition](../data/measurements/composition.json) | [Returned response](../data/measurements/returned.json) | 6 | 2 | 1 |

`sourceSha256` covers the complete source file, including whitespace. `targetSha256` covers the compact UTF-8 resource in the result. The script removes only formatting whitespace from the expected resource, preserving field order and numeric spelling. For example, changing `171.20` to `171.2` changes the target digest. Node.js uses the JSON reviver's original number token and `JSON.rawJSON` to retain those zeros. .NET hashes the resource's `GetRawText()`. These comparisons apply to the bridge's fixture serialization. They provide no general JSON canonicalization or clinical equivalence guarantee.

## Try the examples individually

Each client takes six arguments in order, `response` or `composition`, the mapping, Questionnaire, replayable model envelope, context and source. For the measurements pair, run the following after building the core.

```bash
export BRIDGE_CLASSPATH="$PWD/.cache/core/classes:$(python3 scripts/core.py classpath)"
java -m jdk.compiler/com.sun.tools.javac.Main -proc:none -cp "$BRIDGE_CLASSPATH" \
  -d .cache/notice-java examples/notice/BridgeNotice.java
export BRIDGE_CLASSPATH="$PWD/.cache/notice-java:$BRIDGE_CLASSPATH"
clients=examples/data-clients
dotnet build "$clients/dotnet/DataClient.csproj" --artifacts-path "$PWD/.cache/data-clients" \
  -p:RestoreSources="$PWD/.cache" -p:NuGetAudit=false
folder=examples/data/measurements
for source in response composition; do
  request=("$source" "$folder/mapping.json" "$folder/questionnaire.json" "$folder/model.json"
           "$folder/context.json" "$folder/$source.json")
  java -Xmx256m -cp "$BRIDGE_CLASSPATH" "$clients/DataClient.java" "${request[@]}"
  node "$clients/client.mjs" "${request[@]}"
  dotnet .cache/data-clients/bin/DataClient/debug/DataClient.dll "${request[@]}"
done
```

The medicines mapping instead uses the [medication intake Questionnaire](../reverse/inputs/medication-intake.json) and its [draft model envelope](../reverse/generated-intake.json). Keep the context with each resource. The returned response relies on it for the subject and authored time. See the [instance mapping](../../docs/mappings/instance-response.md) for the supported shapes and losses.

## Refusals

Each client exits 1 on failure, writes nothing to standard output and emits only `Data conversion refused.` on standard error. The script checks an invalid file containing a marker in both its path and payload in both directions. It also checks a height in kilograms, a composition whose recorded precision disagrees with the magnitude, and the medicines mapping paired with the measurements model. The summaries are for synthetic fixture comparison only. Hashes themselves can identify sensitive records. Keep full results and diagnostics out of application logs.

On 2026-12-18 the check passed with OpenJDK 21.0.13, Node.js 24.22.3 and .NET SDK 10.0.405. All 12 successful calls matched the expected summaries and all 15 refusals matched the fixed output. These results cover integration behaviour for the supplied fixtures. See the separate [HL7 validator checks](../../docs/research/instance-fhir-validation.md) for the R4 evidence and its limitations.
