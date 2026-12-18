# Offline semantic discovery in Java, Node.js and .NET

Use only synthetic definitions. [Java](SemanticClient.java) embeds `SemanticBridge.discover` and passes the original file bytes. [Node.js](client.mjs) and [.NET](dotnet/Program.cs) launch the prebuilt Java CLI directly with argument arrays, a 30-second timeout and a 1 MiB result limit. All three clients perform discovery only. An eligible candidate still needs review. No client selects a mapping, grants clinical approval or writes records.

## Run the comparison

From the repository root, use Bash, Python 3, JDK 21, Node.js 24 and .NET SDK 10 with the locked Java dependencies already cached.

```bash
export BRIDGE_M2=.cache/m2
python3 scripts/core.py build
bash scripts/check-semantic-clients.sh
```

For initial acquisition, use `python3 scripts/core.py --fetch build` for the build step. The [check](../../scripts/check-semantic-clients.sh) runs offline and compiles the examples in a temporary directory. It needs no npm or NuGet packages.

The [FHIR R4 equipment Questionnaire](../../mappings/openehr/reuse-demo-questionnaire.json) has two questions. The [catalog](../semantic/catalog.json) pins a [Web Template 2.3](../poc/template.json) with two target fields. The [R4 ConceptMap](../semantic/concept-map.json) connects their code systems. The [review policy](../../docs/adr/0011-semantic-review.md) explains why matching labels alone cannot establish eligibility.

| Discovery input | Status | Eligible candidates | Distinct questions with eligible candidates |
|---|---|---:|---:|
| With the local ConceptMap | `proposed` | 2 of 4 | 2 |
| Without a ConceptMap | `unresolved` | 0 of 4 | 0 |

The check recomputes the discovery ID from a separate CLI run by hashing its compact UTF-8 result without `discoveryId`. It preserves key order. These fixtures use only integer number tokens. The check also verifies the counts and each client's exit code and complete output.

A newline appended to the template breaks the catalog digest. A QuestionnaireResponse supplied in place of the Questionnaire is also refused. Each client exits 1 with empty stdout and only `Semantic discovery refused.` on stderr.

On 2026-12-18 the comparison passed six successful client calls and six redacted refusals with OpenJDK 21.0.13, Node.js 24.22.3 and .NET SDK 10.0.405.

## Run one client

Pass paths to the Questionnaire, catalog, ConceptMap and one to eight Web Templates. Use `-` in the third position to omit the ConceptMap. Java passes `null` in that case.

```bash
export BRIDGE_CLASSPATH="$PWD/.cache/core/classes:$(python3 scripts/core.py classpath)"
clients=examples/semantic-clients
request=(mappings/openehr/reuse-demo-questionnaire.json examples/semantic/catalog.json
         examples/semantic/concept-map.json examples/poc/template.json)

java -Xmx256m -cp "$BRIDGE_CLASSPATH" "$clients/SemanticClient.java" "${request[@]}"
node "$clients/client.mjs" "${request[@]}"
dotnet build "$clients/dotnet/SemanticClient.csproj" --artifacts-path "$PWD/.cache/semantic-clients" \
  -p:RestoreSources="$PWD/.cache" -p:NuGetAudit=false
dotnet .cache/semantic-clients/bin/SemanticClient/debug/SemanticClient.dll "${request[@]}"
```

Clients require the `0.1.0` review-only discovery format. Successful summaries contain only the status, discovery ID, counts and `clinicalApproval: false`. Even digests can correlate inputs. Keep these results local. The comparison checks client agreement with the same engine and makes no claim of independent semantic validation.
