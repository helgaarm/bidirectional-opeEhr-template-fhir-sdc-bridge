package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.JsonNodeFactory;
import com.fasterxml.jackson.databind.node.ObjectNode;

import java.util.*;
import java.util.regex.Pattern;

import static java.nio.charset.StandardCharsets.UTF_8;
import static org.openehr.bridge.Conversions.compact;

/** Optional, offline ranking of existing eligible candidates. No mapping or approval authority. */
public final class SemanticAdvice {
    private static final JsonNodeFactory JSON = JsonNodeFactory.instance;
    private static final String VERSION = "0.1.0";
    private static final Pattern DIGEST = Pattern.compile("[0-9a-f]{64}");
    private static final Set<String> KINDS = Set.of("identity", "equivalent", "related", "ambiguous",
            "conflict", "unresolved");
    private static final int MAX_CANDIDATES = 512;
    private static final int MAX_RESPONSE = 128 * 1024;

    private SemanticAdvice() {}

    public enum Evidence { IDENTITY, EQUIVALENT }

    public record Feature(String questionToken, String candidateToken, Evidence evidence, int lexicalScore) {}

    /** Immutable projection. The adapter never receives the discovery document or its local index. */
    public record Request(String requestId, List<Feature> candidates) {
        public Request {
            candidates = List.copyOf(candidates);
        }

        public ObjectNode json() {
            return body(candidates).put("requestId", requestId);
        }
    }

    /** Install only trusted local adapter code. Its reply is always treated as untrusted bytes. */
    @FunctionalInterface
    public interface Provider {
        byte[] rank(Request request);
    }

    private record Reference(String questionId, String candidateId, String pointer) {}
    private record Scope(String discoveryId, Request request, Map<String, Reference> references) {}

    /** Use only fresh deterministic discovery output from the original synthetic definitions. */
    public static Request prepare(JsonNode discovery) {
        return scope(discovery).request();
    }

    public static ObjectNode request(JsonNode discovery) {
        return prepare(discovery).json();
    }

    /** Rebuild the request locally. No request, candidate evidence or approval is accepted from a file. */
    public static ObjectNode assess(JsonNode discovery, byte[] response) {
        return assess(scope(discovery), response);
    }

    /** Explicit opt-in. No provider lookup, service configuration, retries or conversion side effects. */
    public static ObjectNode consult(JsonNode discovery, Provider provider) {
        Scope scope = scope(discovery);
        if (scope.request().candidates().isEmpty()) return assess(scope, synthetic(scope.request()));
        byte[] reply;
        try {
            reply = provider.rank(scope.request());
        } catch (RuntimeException e) {
            throw new IllegalArgumentException("ADVICE_PROVIDER_UNAVAILABLE");
        }
        return assess(scope, reply);
    }

    private static Scope scope(JsonNode discovery) {
        input(discovery != null && discovery.isObject());
        String discoveryId = digest(discovery.path("discoveryId"));
        var candidates = discovery.path("candidates");
        input(candidates.isArray() && candidates.size() <= MAX_CANDIDATES);
        var ids = new HashSet<String>();
        var features = new ArrayList<Feature>();
        var references = new HashMap<String, Reference>();
        for (int i = 0; i < candidates.size(); i++) {
            var candidate = candidates.get(i);
            String id = digest(candidate.path("candidateId"));
            String question = digest(candidate.path("questionId"));
            var score = candidate.path("lexicalScore");
            String kind = candidate.at("/terminology/kind").textValue();
            input(ids.add(id) && candidate.path("eligible").isBoolean()
                    && score.isInt() && score.intValue() >= 0 && score.intValue() <= 100
                    && kind != null && KINDS.contains(kind));
            if (!candidate.get("eligible").booleanValue()) continue;
            input(kind.equals("identity") || kind.equals("equivalent"));
            Evidence evidence = kind.equals("identity") ? Evidence.IDENTITY : Evidence.EQUIVALENT;
            String q = token("question", discoveryId, question);
            String c = token("candidate", discoveryId, id);
            features.add(new Feature(q, c, evidence, score.intValue()));
            references.put(c, new Reference(question, id, "/candidates/" + i));
        }
        // The private discovery lock binds even an empty projection. Never send it to the provider.
        String requestId = Bridge.sha256(compact(body(features).put("discoveryId", discoveryId)));
        return new Scope(discoveryId, new Request(requestId, features), references);
    }

    private static String digest(JsonNode node) {
        input(node.isTextual() && DIGEST.matcher(node.textValue()).matches());
        return node.textValue();
    }

    private static String token(String domain, String discoveryId, String id) {
        return Bridge.sha256(("semantic-advice|" + VERSION + "|" + domain + "|" + discoveryId + "|" + id)
                .getBytes(UTF_8));
    }

    private static ObjectNode body(List<Feature> features) {
        var payload = JSON.objectNode().put("schemaVersion", VERSION).put("intent", "rank-for-review");
        var options = payload.putArray("candidates");
        for (var f : features) options.addObject()
                .put("questionToken", f.questionToken()).put("candidateToken", f.candidateToken())
                .put("evidence", f.evidence().name().toLowerCase(Locale.ROOT)).put("lexicalScore", f.lexicalScore());
        return payload;
    }

    private static Map<String, List<Feature>> grouped(Request request) {
        var groups = new LinkedHashMap<String, List<Feature>>();
        for (var f : request.candidates()) groups.computeIfAbsent(f.questionToken(), k -> new ArrayList<>()).add(f);
        return groups;
    }

    /** Test double. Prefer identity, then greater lexical overlap. Abstain on a tied best pair. */
    public static byte[] synthetic(Request request) {
        var reply = JSON.objectNode().put("schemaVersion", VERSION).put("requestId", request.requestId());
        var picks = reply.putArray("picks");
        var order = Comparator.comparing((Feature f) -> f.evidence() == Evidence.IDENTITY)
                .thenComparingInt(Feature::lexicalScore).reversed();
        for (var options : grouped(request).values()) {
            options.sort(order);
            var best = options.getFirst();
            if (options.size() > 1 && order.compare(best, options.get(1)) == 0) continue;
            picks.addObject().put("questionToken", best.questionToken()).put("candidateToken", best.candidateToken());
        }
        return compact(reply);
    }

    private static ObjectNode assess(Scope scope, byte[] response) {
        output(response != null && response.length <= MAX_RESPONSE);
        byte[] snapshot = response.clone();
        JsonNode reply;
        try {
            reply = JsonIO.parse(snapshot);
        } catch (IllegalArgumentException e) {
            throw new IllegalArgumentException("ADVICE_INVALID_RESPONSE");
        }
        Request request = scope.request();
        var questions = grouped(request);
        output(reply.isObject() && reply.size() == 3 && VERSION.equals(reply.path("schemaVersion").textValue())
                && request.requestId().equals(reply.path("requestId").textValue())
                && reply.path("picks").isArray() && reply.get("picks").size() <= questions.size());
        var picks = new HashMap<String, String>();
        for (var pick : reply.get("picks")) {
            String q = pick.path("questionToken").textValue();
            String c = pick.path("candidateToken").textValue();
            output(pick.isObject() && pick.size() == 2 && q != null && c != null
                    && questions.containsKey(q) && questions.get(q).stream().anyMatch(f -> f.candidateToken().equals(c))
                    && picks.put(q, c) == null);
        }

        var result = JSON.objectNode().put("schemaVersion", VERSION).put("intent", "rank-for-review")
                .put("discoveryId", scope.discoveryId()).put("requestId", request.requestId())
                .put("responseSha256", Bridge.sha256(snapshot)).put("status", picks.isEmpty() ? "abstained" : "review")
                .put("validation", "request-and-eligibility-checked").put("clinicalApproval", false)
                .put("clinicalEquivalence", "not-assessed");
        var suggestions = result.putArray("suggestions");
        var abstentions = result.putArray("abstentions");
        // Always use local question order, references, explanations and alternatives.
        for (var group : questions.entrySet()) {
            var options = group.getValue();
            String token = picks.get(group.getKey());
            if (token == null) {
                abstentions.add(scope.references().get(options.getFirst().candidateToken()).questionId());
                continue;
            }
            var ref = scope.references().get(token);
            var suggestion = suggestions.addObject().put("questionId", ref.questionId())
                    .put("candidateId", ref.candidateId()).put("targetPointer", ref.pointer() + "/target")
                    .put("evidencePointer", ref.pointer() + "/terminology")
                    .put("status", "proposed").put("approval", "human-review-required")
                    .put("uncertainty", options.size() > 1 ? "multiple-eligible-candidates" : "clinical-context-unverified");
            var alternatives = suggestion.putArray("alternatives");
            for (var f : options) {
                if (token.equals(f.candidateToken())) {
                    suggestion.put("explanation", f.evidence() == Evidence.IDENTITY
                            ? "code-identity-evidence" : "concept-map-equivalence-evidence");
                } else {
                    alternatives.add(scope.references().get(f.candidateToken()).candidateId());
                }
            }
        }
        return result;
    }

    private static void input(boolean ok) {
        if (!ok) throw new IllegalArgumentException("ADVICE_INVALID_DISCOVERY");
    }

    private static void output(boolean ok) {
        if (!ok) throw new IllegalArgumentException("ADVICE_INVALID_RESPONSE");
    }
}
