# Try a Web Template projection

This Milestone 0 experiment asks whether a few explicitly typed openEHR fields can drive a FHIR R4 form and whether their synthetic answers can be located again. **Use only synthetic answers.** The result contains source metadata and values. Keep it private and out of logs. The real-model preview drops required clinical context and must never be used for care.

## Run the local example

From the repository root, use Node.js 22 or 24. The converter and tests use built-in modules only.

```sh
node --test tests/poc.test.mjs
node poc/cli.mjs examples/poc/template.json --answers examples/poc/answers.json
```

The [fictional template](../../examples/poc/template.json) and [answers](../../examples/poc/answers.json) yield the [checked-in result](../../examples/poc/result.json). Inspect these fields in order.

1. `status` is `subset`. The two groups and two questions survived. The source description did not. Read `coverage` and `losses` even on exit 0.
2. `manifest.nodes` links source IDs, AQL paths, occurrence bounds and JSON pointers to Questionnaire link IDs. This is external bookkeeping. The Questionnaire carries no claim to SDC conformance.
3. `questionnaire` and `response` are separate FHIR R4 resources. The envelope itself is project-specific. A value of `false` remains an answer.
4. `projection` returns two values with their original source paths and types. It cannot create a template, FLAT payload or COMPOSITION.

To test the response path separately, extract the response alone and pass it back alongside the original source. The CLI recomputes the mapping. Reformatting the source changes the byte hash and invalidates the old response.

```sh
work=$(mktemp -d)
node -e 'console.log(JSON.stringify(require("./examples/poc/result.json").response))' > "$work/qr.json"
node poc/cli.mjs examples/poc/template.json --project "$work/qr.json"
```

## Try the public clinical model

The [real-model runner](../../scripts/poc-real.sh) uses Bash, curl, GNU sha256sum and Node. It downloads a pinned EHRbase body-temperature Web Template into a temporary directory, verifies the exact bytes, then supplies [one synthetic measurement](../../examples/poc/temperature-answers.json). See [provenance, rights and validation](../research/poc-validation.md) before reusing any output.

```sh
bash scripts/poc-real.sh
```

This command opts into `--preview`. Expect **19 nodes, 3 groups, 1 question, 15 omissions**, 17 errors and 8 warnings. The local checker accepts `37.2` and the literal unit `Cel`. The projection includes `magnitude` and `units` on the source temperature path. The FHIR Quantity has no inferred system or code. Terminology bindings stay unmapped. Clinical context, defaults, dependencies and other fields are missing. The emitted Questionnaire alone cannot enforce unit-specific bounds. Strict mode with the same file exits 2 and emits no Questionnaire.

## Interface and limits

```text
node poc/cli.mjs TEMPLATE [--preview] [--answers ANSWERS | --project QUESTIONNAIRE_RESPONSE]
```

- Omit the last option for form conversion only. Answers are an object keyed by slash-joined Web Template IDs. `--answers` builds and checks one response. `--project` checks an existing response of the same limited shape.
- Default strict mode refuses source features classified as errors. Preview can emit the remaining draft alongside errors. Both modes reject invalid input or an empty result. Exit 2 with a JSON report means conversion was refused. Malformed inputs and invalid responses produce a short diagnostic on stderr. Leave stdout out of service logs.
- Input is a local UTF-8 JSON regular file per argument, at most 128 KiB, 32 JSON levels, 4,096 UTF-16 units per string and 256 template nodes. Duplicate members, conflicting labels and ambiguous projected paths fail or suppress the affected field. Only small numeric tokens with at most nine integer digits and one optional nonzero fractional digit are accepted. No URL loading, expression evaluation, XML parsing or terminology service is used by the converter. Treat copied strings as untrusted in any renderer.
- Source scope is the observed English Web Template 2.3 shape, with a COMPOSITION root. COMPOSITION, EVALUATION, OBSERVATION, EVENT and CLUSTER become groups. Plain DV_BOOLEAN becomes `boolean` and plain DV_TEXT becomes `string` with a local single-line answer limit. Occurrences 0..1 and 1..1 set `required`. A group upper bound of -1 sets `repeats`. Responses support **one occurrence per group**, even when the form permits more. A supplied group needs at least one child.
- Preview also recognizes a DV_QUANTITY shape with decimal magnitude, listed units, integer lower-inclusive and upper-exclusive bounds, and exactly one fractional digit. Only matching literals are accepted. The checker rejects `37` and `37.0` because this experiment cannot retain trailing-zero precision after JavaScript number serialization. The source can allow `37.0`.
- The `poc-v1` link ID is `wt-` plus 32 hex characters from SHA-256 over the UTF-8 JSON array of template ID, slash path, node ID, RM type and AQL path. Labels and ordering do not affect it. Collisions fail. A synthetic example.org URL includes the SHA-256 of all original source bytes. This binds the response to the input and algorithm without a remote lookup. AQL paths are opaque identifiers with basic prefix, suffix and uniqueness guards. No AQL syntax or archetype validity is established.
- Only completed responses matching the supplied model, expected order, fields, nesting and value types are accepted. Extra metadata, additional answers and extensions are unsupported. A path projection gives no evidence of clinical equivalence, source reconstruction, or successful storage in a CDR.

## Process integration sketches

These examples invoke the same Node experiment from the repository root. They require a trusted executable search path and fixed arguments. The Java snippet was executed through OpenJDK 21.0.13 JShell and produced the exact checked-in result. During Milestone 1, the .NET sketch was compiled and executed with SDK 10.0.405 and target net10.0, producing the same JSON. The originally described net8.0 target was not tested. Production callers also need execution time and output limits, safe error handling and controlled storage.

JavaScript/Node.js ES module

```js
import { execFileSync } from 'node:child_process';
const result = JSON.parse(execFileSync(process.execPath, [
  'poc/cli.mjs', 'examples/poc/template.json', '--answers', 'examples/poc/answers.json',
], { encoding: 'utf8', timeout: 5000, maxBuffer: 1024 * 1024 }));
if (result.status !== 'subset' || result.coverage.errors !== 0) {
  throw new Error('Projection requires review');
}
// Inspect result.losses even on success; subset is not clinical equivalence.
```

Java 21 inside a method that can throw IOException and InterruptedException

```java
Process p = new ProcessBuilder("node", "poc/cli.mjs", "examples/poc/template.json",
    "--answers", "examples/poc/answers.json").redirectError(ProcessBuilder.Redirect.INHERIT).start();
String result = new String(p.getInputStream().readAllBytes(), java.nio.charset.StandardCharsets.UTF_8);
if (p.waitFor() != 0) throw new IllegalStateException("Projection refused");
```

.NET 8 with System.Diagnostics and System.Text.Json

```csharp
var start = new ProcessStartInfo("node") { RedirectStandardOutput = true, UseShellExecute = false };
foreach (var arg in new[] { "poc/cli.mjs", "examples/poc/template.json", "--answers", "examples/poc/answers.json" })
    start.ArgumentList.Add(arg);
using var process = Process.Start(start) ?? throw new InvalidOperationException();
var json = await process.StandardOutput.ReadToEndAsync();
await process.WaitForExitAsync();
if (process.ExitCode != 0) throw new InvalidOperationException("Projection refused");
using var result = JsonDocument.Parse(json);
```
