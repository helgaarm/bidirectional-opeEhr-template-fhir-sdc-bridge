package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.JsonNodeFactory;
import com.fasterxml.jackson.databind.node.ObjectNode;

import java.util.*;

import static org.openehr.bridge.Conversions.compact;
import static org.openehr.bridge.SemanticCatalog.snapshot;

/** Local model discovery. All references and decisions are rebuilt from private byte snapshots. */
public final class SemanticBridge {
    static final JsonNodeFactory JSON = JsonNodeFactory.instance;
    static final String VERSION = "0.1.0";
    private final byte[] source;
    private final SemanticCatalog catalog;
    private final byte[] map;
    private final SemanticTerminology terms;
    private final ObjectNode result = JSON.objectNode().put("schemaVersion", VERSION)
            .put("engineVersion", "semantic-bridge-" + VERSION).put("clinicalApproval", false)
            .put("scope", "review-only");
    private final ArrayNode templates = result.putArray("templates");
    private final ArrayNode losses = result.putArray("losses");
    private final List<ObjectNode> pairs = new ArrayList<>();
    private int size;

    private SemanticBridge(byte[] questionnaire, byte[] catalogBytes, byte[] conceptMap, List<byte[]> files) {
        source = snapshot(questionnaire, 256 * 1024);
        catalog = new SemanticCatalog(catalogBytes, files);
        map = conceptMap == null ? null : snapshot(conceptMap, 256 * 1024);
        terms = SemanticTerminology.parse(map);
    }

    /** The optional R4 ConceptMap may be null. Positional file order does not prioritize a target. */
    public static ObjectNode discover(byte[] questionnaire, byte[] catalog, byte[] conceptMap, List<byte[]> templates) {
        return new SemanticBridge(questionnaire, catalog, conceptMap, templates).run();
    }

    /** The caller must independently trust the digest of the full decision file. Never accept a saved discovery. */
    public static ObjectNode review(byte[] questionnaire, byte[] catalog, byte[] conceptMap, List<byte[]> templates,
                                    byte[] decisions, String trustedReviewSha256) {
        var bridge = new SemanticBridge(questionnaire, catalog, conceptMap, templates);
        return SemanticReview.evaluate(bridge.run(), bridge.source, bridge.catalog, decisions, trustedReviewSha256);
    }

    private ObjectNode run() {
        result.set("catalog", catalog.header);
        if (map != null) result.put("conceptMapSha256", Bridge.sha256(map));
        else result.putNull("conceptMapSha256");
        for (var template : catalog.templates) index(template);
        // Sort for review only. There is no winner by position, score, input order or provider preference.
        pairs.sort(Comparator.comparing((ObjectNode c) -> c.get("questionId").textValue())
                .thenComparing(c -> !c.get("eligible").booleanValue())
                .thenComparingInt(c -> -c.get("lexicalScore").intValue())
                .thenComparing(c -> c.get("candidateId").textValue()));
        result.putArray("candidates").addAll(pairs);
        summarize();
        result.put("discoveryId", Bridge.sha256(bounded(result)));
        bounded(result);
        require(SchemaChecks.validate("semantic-discovery", result).isEmpty(), "INVALID_DISCOVERY_RESULT");
        return result;
    }

    private void index(SemanticCatalog.Template template) {
        ObjectNode tree = SemanticIndex.build(source, template.bytes());
        require(template.templateId().equals(tree.at("/target/templateId").textValue())
                && template.digest().equals(tree.at("/target/sha256").textValue()), "TEMPLATE_ID_MISMATCH");
        boolean first = templates.isEmpty();
        if (first) {
            result.set("source", tree.get("source"));
            require(tree.get("questions").size() <= 256, "QUESTION_LIMIT");
            var questions = result.putArray("questions");
            for (var row : tree.get("questions")) {
                var question = (ObjectNode) row;
                question.put("questionId", Bridge.sha256(compact(question.get("source"))));
                questions.add(question);
            }
        }
        templates.add(tree.get("target"));
        for (var loss : tree.get("losses")) {
            if ("webTemplate".equals(loss.path("document").textValue())) {
                ((ObjectNode) loss).put("templateSha256", template.digest());
            } else if (!first) continue;
            losses.add(loss);
        }
        var paths = new HashSet<String>();
        for (var element : tree.get("elements")) {
            String path = element.at("/target/path").textValue();
            require(paths.add(path), "AMBIGUOUS_ELEMENT_PATH");
            var binding = template.bindings().getOrDefault(path, JSON.missingNode());
            for (var question : result.get("questions")) pair(template, question, element, binding);
        }
        require(paths.containsAll(template.bindings().keySet()), "UNKNOWN_CATALOG_PATH");
    }

    private void pair(SemanticCatalog.Template template, JsonNode question, JsonNode element, JsonNode binding) {
        require(pairs.size() < 512, "CANDIDATE_LIMIT");
        ArrayNode blockers = SemanticIndex.blockers(question, element);
        // Shape counts ignore absent coding, but still require a valid path, type and repeat scopes.
        boolean shape = blockers.valueStream().noneMatch(b -> Set.of("DATATYPE_MISMATCH",
                "OCCURRENCE_MISMATCH", "CONTEXT_MISMATCH", "UNSCOPED_TARGET").contains(b.textValue()));
        var evidence = terms.evidence(question.at("/source/code"), binding.path("concept"));
        String kind = evidence.get("kind").textValue();
        var row = JSON.objectNode().put("questionId", question.get("questionId").textValue())
                .put("templateSha256", template.digest()).put("targetPointer", element.get("pointer").textValue())
                .put("label", element.get("label").textValue()).put("shapeCompatible", shape)
                .put("indexChecksPassed", blockers.isEmpty())
                .put("lexicalScore", SemanticIndex.lexicalScore(question, element, binding.path("synonyms")));
        if (!kind.equals("identity") && !kind.equals("equivalent")) blockers.add(evidence.get("reason"));
        row.put("eligible", blockers.isEmpty());
        row.set("target", element.get("target"));
        if (element.has("quantity")) row.set("quantity", element.get("quantity"));
        if (!binding.isMissingNode()) row.set("binding", binding);
        row.set("terminology", evidence);
        row.set("blockers", blockers);
        byte[] bytes = compact(row);
        size += bytes.length;
        require(size <= JsonIO.MAX_BYTES, "DISCOVERY_LIMIT");
        row.put("candidateId", Bridge.sha256(bytes));
        pairs.add(row);
    }

    private void summarize() {
        int compatible = 0, pass = 0, supported = 0;
        boolean incomplete = result.get("questions").isEmpty(), multiple = false;
        Set<String> common = new HashSet<>();
        for (var t : templates) common.add(t.get("sha256").textValue());
        for (var question : result.get("questions")) {
            Set<String> targets = new HashSet<>();
            int count = 0;
            boolean shape = false, checked = false;
            for (var c : pairs) {
                if (!question.get("questionId").equals(c.get("questionId"))) continue;
                shape |= c.get("shapeCompatible").booleanValue();
                checked |= c.get("indexChecksPassed").booleanValue();
                if (c.get("eligible").booleanValue()) {
                    targets.add(c.get("templateSha256").textValue());
                    count++;
                }
            }
            common.retainAll(targets);
            if (shape) compatible++;
            if (checked) pass++;
            if (count > 0) supported++;
            if (count == 0) incomplete = true;
            if (count > 1) multiple = true;
            ((ObjectNode) question).put("eligibleCount", count)
                    .put("status", count == 0 ? "unresolved" : count == 1 ? "proposed" : "ambiguous");
        }
        var coverage = result.putObject("coverage").put("questions", result.get("questions").size())
                .put("withCompatibleStructure", compatible).put("passingIndexChecks", pass)
                .put("withCodeAndStructureEvidence", supported)
                .put("clinicalEquivalence", "not-assessed");
        var complete = coverage.putArray("templatesCoveringAllQuestions");
        if (!incomplete) new TreeSet<>(common).forEach(complete::add);
        result.put("status", incomplete || common.isEmpty() ? "unresolved" : multiple ? "ambiguous" : "proposed");
        result.putArray("reviewRequired").add("HUMAN_DISPOSITION").add("WHOLE_TEMPLATE_CHECK")
                .add("TERMINOLOGY_REVIEW").add("CLINICAL_CONTEXT_REVIEW");
    }

    static byte[] bounded(JsonNode value) {
        byte[] bytes = compact(value);
        require(bytes.length <= JsonIO.MAX_BYTES, "SEMANTIC_RESULT_LIMIT");
        return bytes;
    }

    static void require(boolean valid, String code) {
        if (!valid) throw new IllegalArgumentException(code);
    }
}
