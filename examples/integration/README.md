# Calling the local bridge from Java, Node.js and .NET

These examples use the same Java 21 converter in both directions, with a fixed review date of 2026-12-18. They print the status, structural counts and SHA-256 digests. The `reverse-fhir` examples also print the selected FHIR release. Keep full results private because they can contain source text, codes and expressions.

Each successful summary includes `"conversionWarningCode":"BRIDGE_CONVERSION_REVIEW"`. All three clients [verify the full notice](../notice/) before using the code in `report.operationOutcome.issue[0].details.coding[0].code`. A receiving system can use the [warning](../../contracts/conversion-warning.json) to prompt a reviewer with `details.text`. The examples print only the code for this notice. The warning leaves the conversion status, losses, Questionnaire and OPT bytes unchanged.

| Source and requested mode | Expected result | Meaning of `targetSha256` |
| --- | --- | --- |
| [Measurements Web Template](../conversion/measurements.json), extended | `review`, 6 of 7 nodes projected. The mandatory coded surface question is omitted. | Compact Questionnaire JSON |
| [Medication intake R4 Questionnaire](../reverse/inputs/medication-intake.json), extended | `review`, 6 of 6 items projected into generic storage. The entry role, clinical context and terminology still require review. | Exact UTF-8 bytes of `opt.xml`, excluding the surrounding JSON quotes |
| [Appointment intake R4B](../formats/fhir/intake-r4b.json), extended | `review`, 3 of 3 items projected, `fhirVersion` of `4.3.0` | Exact UTF-8 bytes of `opt.xml` |
| [Appointment intake R5](../formats/fhir/intake-r5.json), extended | `review`, 3 of 3 items projected, `fhirVersion` of `5.0.0` | Exact UTF-8 bytes of `opt.xml` |
| Medication intake, strict | No OPT, no summary and a nonzero exit | No target |

[Java](JavaBridge.java) calls `Conversions.convert` for Web Templates and `ReverseConversions.convert` for R4. It calls `VersionedFhir.convert` and `VersionedFhir.verify` for R4B and R5. [Node.js](bridge.mjs) uses `execFile` with an argument array and a bounded output buffer. [.NET](dotnet/Program.cs) uses `ProcessStartInfo.ArgumentList` and `System.Text.Json` without NuGet package dependencies. Both CLI clients use a 30-second timeout. All three check the draft XML digest before printing a reverse summary.

## Run the check

Use Bash, Python 3, a JDK 21 with the compiler module, Node.js 24 and the .NET 10 SDK on the PATH. Run from the repository root. The first build can fetch missing checksum-locked JARs. Drop `--fetch` when using a populated cache.

```sh
export BRIDGE_M2=.cache/m2
python3 scripts/core.py --m2 "$BRIDGE_M2" --fetch build
bash scripts/check-conversion-integrations.sh
```

The [check](../../scripts/check-conversion-integrations.sh) prints four JSON lines in the table's order, one for each successful fixture. It compares the three consumers, verifies each source digest and checks the full warning against the shared contract. It replays the conversions with `validate-conversion`, `verify-reverse` and `verify-reverse-fhir`, then compares the target digests with the saved compact Questionnaire and UTF-8 XML. The strict R4 CLI result retains the warning and returns exit code 3 with zero projected items and no `opt`. Matching summaries establish integration consistency. See the separate [R4 input validation](../../docs/research/reverse-fhir-validation.md) for standards checks.

## Run one caller

After building the core, configure the trusted classpath. These examples use the Unix classpath separator.

```sh
export BRIDGE_CLASSPATH="$PWD/.cache/core/classes:$(python3 scripts/core.py --m2 "$BRIDGE_M2" classpath)"
java -m jdk.compiler/com.sun.tools.javac.Main -proc:none -cp "$BRIDGE_CLASSPATH" \
  -d .cache/notice-java examples/notice/BridgeNotice.java
export BRIDGE_CLASSPATH="$PWD/.cache/notice-java:$BRIDGE_CLASSPATH"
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

## Select R4B or R5 explicitly

Pass `reverse-fhir RELEASE SOURCE MODE` to each caller. The supported releases are `4.3.0` and `5.0.0`. Both intakes have business version `2.0.0`. The [release rules](../../docs/mappings/fhir-versions.md) explain why that business version cannot identify a FHIR release.

```sh
forms=examples/formats/fhir
java -cp "$BRIDGE_CLASSPATH" examples/integration/JavaBridge.java reverse-fhir 4.3.0 "$forms/intake-r4b.json" extended
node examples/integration/bridge.mjs reverse-fhir 4.3.0 "$forms/intake-r4b.json" extended
dotnet "$client" reverse-fhir 4.3.0 "$forms/intake-r4b.json" extended

java -cp "$BRIDGE_CLASSPATH" examples/integration/JavaBridge.java reverse-fhir 5.0.0 "$forms/intake-r5.json" extended
node examples/integration/bridge.mjs reverse-fhir 5.0.0 "$forms/intake-r5.json" extended
dotnet "$client" reverse-fhir 5.0.0 "$forms/intake-r5.json" extended
```

Expected summary for the R5 example

```json
{"status":"review","projected":3,"total":3,"sourceSha256":"77dc93e50560845cc3d80b3d7d8cc3bd0933f090e0e840672ffbb1f218e1742e","targetSha256":"006a6cced283a27334d8729d0d83062b857d57b93c25645ed7a56b947a1974ce","conversionWarningCode":"BRIDGE_CONVERSION_REVIEW","fhirVersion":"5.0.0"}
```

The two input profiles explicitly name different base releases. Swapping the selectors therefore fails in both directions. An input with no such markers could have the same JSON shape in both releases. Always obtain the release from a trusted source. The examples never attempt automatic detection.

### Local trial on 2026-12-19

With OpenJDK 21.0.13, Node.js 24.22.3 and .NET SDK 10.0.405, all three callers agreed on the four successful summaries, including the warning code. The target digests matched the prior [Questionnaire validation](../../docs/research/evidence/milestone2-fhir-validation.json) (`input-2`) and [OPT readback](../../formats/validation/evidence/readback.json) for all three releases.

Each caller also refused seven trials. These covered invalid input in both original directions, strict R4, strict R4B, both conflicting release selections and the [constrained R5 form](../formats/fhir/choices-r5.json) in extended mode. Each exited 1 with empty standard output and only the fixed refusal message on standard error. The refusal checks cover these examples only. They do not establish general detection of a release mismatch or clinical suitability of any draft.
