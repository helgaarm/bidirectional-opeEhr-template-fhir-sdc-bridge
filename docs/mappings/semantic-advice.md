# Optional local ranking for human review

The [advice interface](../../core/src/main/java/org/openehr/bridge/SemanticAdvice.java) lets a modeller try a different order for reviewing existing candidates. A local provider may name one candidate per question or abstain. There is no model, cloud client, network lookup or provider registration in the bridge. The supplied simulation is a deterministic **test double**. It provides no evidence of AI accuracy or clinical equivalence.

[Discovery and review](../adr/0011-semantic-review.md) work without this interface. Advice cannot introduce a code, path, mapping or approval. A human must still inspect the original definitions, exclusions, competing candidates, versioned terminology evidence and whole-template constraints. Advice files are never decision files.

## Try the synthetic equipment example

Run from the repository root with Java 21, Python 3 and the [locked core dependencies](../../core/dependencies.sha256) cached locally. The commands print JSON. Keep it in a private directory if saving it.

```sh
set -- mappings/openehr/reuse-demo-questionnaire.json \
  examples/semantic/catalog.json examples/semantic/concept-map.json \
  examples/poc/template.json
python3 scripts/core.py semantic-request "$@"
python3 scripts/core.py semantic-simulate "$@"
python3 scripts/core.py semantic-assess examples/semantic/advice-response.json "$@"
```

The first command shows exactly what a provider could see. The second runs the test double and assesses its reply. The third checks the [captured reply](../../examples/semantic/advice-response.json) against a fresh discovery. The last two produce the same report. To reproduce the raw reply itself, run `python3 scripts/core.py semantic-sample "$@"`.

Both equipment questions have a single eligible candidate and need human review. To see a stale reply refused, substitute `-` for the ConceptMap path in the argument list and rerun the last assessment. Expect exit code 3 and `ADVICE_INVALID_RESPONSE`. This catalogue uses a different code system from the form, so removing the map also removes the evidence for both candidates.

## Java interface

Use a fresh result from `SemanticBridge.discover` with the same original synthetic definitions on each run. The Java advice methods assume that trusted caller boundary. They check the fields used for ranking and cannot authenticate a hand-built or edited discovery tree. The CLI always derives that tree locally.

```java
var discovery = SemanticBridge.discover(questionnaire, catalog, conceptMap, templates);
var projected = SemanticAdvice.request(discovery);  // ObjectNode for local inspection
var request = SemanticAdvice.prepare(discovery);    // immutable Request
byte[] reply = SemanticAdvice.synthetic(request);   // reproducible test data
var report = SemanticAdvice.assess(discovery, reply);
var simulated = SemanticAdvice.consult(discovery, SemanticAdvice::synthetic);
```

Implement `SemanticAdvice.Provider.rank(Request)` only in a trusted local adapter. Its result is untrusted UTF-8 JSON bytes. The adapter can read the immutable feature list or obtain an independent JSON tree with `request.json()`. The bridge never passes the discovery, source definitions or local reference table to the adapter. `consult` invokes the adapter once when eligible options exist. An empty projection returns an abstention without invoking the adapter. Adapter exceptions give a fixed refusal without copying the exception message. There is no retry or implicit fallback provider.

## Request and reply version 0.1.0

The request has `schemaVersion`, `intent=rank-for-review`, `candidates` and `requestId`. A discovery may contain at most 512 candidates. The projection retains only eligible rows with identity or direct equivalence evidence. Each row contains four fields.

| Field | Meaning |
| --- | --- |
| `questionToken` | Groups alternatives for the same source question |
| `candidateToken` | Names one existing eligible candidate inside this discovery |
| `evidence` | `identity` or `equivalent`, from the deterministic terminology check |
| `lexicalScore` | Integer from 0 to 100 for navigation. It gives no probability of correctness. |

Tokens are SHA-256 digests scoped by version, role, discovery ID and the corresponding local ID. The request ID hashes the compact request body with the private discovery ID in place of the request ID. The adapter only needs to echo the supplied request ID. The test double prefers identity evidence, then greater lexical overlap, and abstains if the best pair of features ties. A single eligible candidate is still a proposal.

A reply has exactly `schemaVersion`, `requestId` and an array named `picks`. Each pick has exactly `questionToken` and `candidateToken` from one projected row. Omit a question to abstain. An empty array abstains on all eligible questions. The [captured reply](../../examples/semantic/advice-response.json) shows the wire format.

- The maximum reply is 128 KiB. The [JSON reader](../../core/src/main/java/org/openehr/bridge/JsonIO.java) checks UTF-8, duplicate keys, nesting and trailing content.
- A wrong version, stale request, repeated question, mismatched pair, invented token, extra field or unrequested instruction rejects the **entire** reply. No partial suggestions escape. The Java errors are `ADVICE_INVALID_DISCOVERY`, `ADVICE_PROVIDER_UNAVAILABLE` and `ADVICE_INVALID_RESPONSE`.
- Exact replay for identical inputs is intentional. Changing the discovery or projected features invalidates the old reply. The report records a SHA-256 of the exact reply bytes, so even reformatting the reply changes that digest. These hashes provide reproducibility. They cannot establish provider identity, freshness, consent or a signature.

## Read the local report

`status` is `review` when any pick survives and `abstained` otherwise. The report lists omitted eligible question IDs under `abstentions`. Questions without eligible options and excluded rows remain in the discovery. `validation=request-and-eligibility-checked` covers the envelope and membership of each selected pair. Clinical approval stays false and clinical equivalence stays unassessed.

Each suggestion has the local question and candidate IDs. Match the question ID in the discovery's `questions` array to inspect the source. Resolve `targetPointer` and `evidencePointer` against that same discovery to inspect the target selector and source-to-target terminology evidence. `alternatives` lists all other eligible candidate IDs for the question in discovery order. `explanation` gives the local evidence category. `uncertainty` flags competing options or unverified clinical context. Neither field claims access to a model's reasoning. A pick cannot settle ambiguity, choose a whole template, or override a rejection. Every suggestion stays `proposed` with `approval=human-review-required`.

## Threats and evidence

[OWASP LLM01:2025 Prompt Injection](https://genai.owasp.org/llmrisk/llm01-prompt-injection/) was reviewed on 2026-12-18. It covers indirect instructions in external files and recommends deterministic output checks, least privilege and human oversight. The bridge builds an allowlisted projection from scratch. It excludes labels, codes, descriptions, expressions, source identifiers, URLs, credentials and answer content. The reply cannot carry free text, select tools or request a write. The [Java tests](../../core/src/test/java/org/openehr/bridge/SemanticAdviceTests.java) inject malicious labels and codes, forge excluded or cross-question tokens, attempt automatic approval and exercise stale, malformed, ambiguous, oversized and replayed cases.

These are protocol tests with synthetic inputs. A malicious ranking can still bias a reviewer. Scores and ordering can be influenced by source authors, and repeated digests and group sizes can reveal patterns. Treat the projection as sensitive. Never supply real records or transmit it to an external service. Java code running in process has the host's privileges. This interface supplies no sandbox, runtime quota or network isolation for arbitrary provider code. Model selection, evaluation, licensing, isolation and clinical oversight remain separate work.
