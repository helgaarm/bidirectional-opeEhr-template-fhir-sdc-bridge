package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

/**
 * Local synthetic R4 QuestionnaireResponse transport. Only groups can repeat.
 * The calling mapping checks cardinalities and the meaning of marker answers.
 */
final class AbsenceResponse {
    private record Item(String parent, int order, boolean group, boolean repeats) {}

    private final Map<String,Item> items = new HashMap<>();
    private final ObjectNode header;
    private int count;

    /** Facts come directly from ScopedFhir.read. A URL is mandatory for the versioned response. */
    private AbsenceResponse(JsonNode facts) {
        if (facts == null || !facts.path("url").isTextual() || !facts.path("version").isTextual()
                || !facts.path("language").isTextual() || !facts.path("nodes").isArray()
                || facts.get("nodes").isEmpty() || facts.get("nodes").size() > 64)
            throw new IllegalArgumentException("QR_QUESTIONNAIRE");
        String canonical = facts.get("url").textValue() + "|" + facts.get("version").textValue();
        header = JsonIO.MAPPER.createObjectNode().put("resourceType", "QuestionnaireResponse")
                .put("status", "in-progress").put("questionnaire", canonical)
                .put("language", facts.get("language").textValue());
        for (var node : facts.get("nodes")) {
            String key = node.path("key").textValue();
            String parent = node.path("parentKey").textValue();
            boolean group = "group".equals(node.path("kind").textValue());
            var max = node.at("/occurs/max");
            boolean singleBoolean = "field".equals(node.path("kind").textValue())
                    && "boolean".equals(node.path("valueType").textValue()) && max.intValue() == 1;
            if (key == null || items.containsKey(key) || node.has("condition")
                    || node.has("parentKey") && (!items.containsKey(parent) || !items.get(parent).group())
                    || !max.isNull() && (!max.isInt() || max.intValue() < 1)
                    || !group && !singleBoolean)
                throw new IllegalArgumentException("QR_QUESTIONNAIRE");
            items.put(key, new Item(parent, items.size(), group, max.isNull() || max.intValue() > 1));
        }
    }

    static byte[] write(JsonNode facts, JsonNode rows) {
        return write(facts, rows, null);
    }

    static byte[] write(JsonNode facts, JsonNode rows, JsonNode text) {
        var codec = new AbsenceResponse(facts);
        if (text != null) codec.header.set("text", text);
        codec.header.set("item", codec.convert(rows, null, 1, true));
        return Conversions.compact(codec.header);
    }

    static ArrayNode read(byte[] raw, JsonNode facts) {
        var codec = new AbsenceResponse(facts);
        JsonNode response;
        try { response = JsonIO.parse(raw); }
        catch (IllegalArgumentException ex) { throw new IllegalArgumentException("QR_JSON"); }
        if (!response.isObject() || response.size() != codec.header.size() + 1 || !response.has("item"))
            throw new IllegalArgumentException("QR_HEADER");
        for (var property : codec.header.properties())
            if (!property.getValue().equals(response.get(property.getKey())))
                throw new IllegalArgumentException("QR_HEADER");
        return codec.convert(response.get("item"), null, 1, false);
    }

    // Each parent occurrence gets its own sibling order. The same child key can recur in another group.
    private ArrayNode convert(JsonNode rows, String parent, int depth, boolean writing) {
        if (rows == null || !rows.isArray() || rows.isEmpty()) throw new IllegalArgumentException("QR_ITEMS");
        if (depth > 16 || rows.size() > 1024 - count) throw new IllegalArgumentException("QR_LIMIT");
        count += rows.size();
        var result = JsonIO.MAPPER.createArrayNode();
        int previous = -1;
        for (var row : rows) {
            String key = row.path(writing ? "key" : "linkId").textValue();
            var item = items.get(key);
            if (!row.isObject() || row.size() != 2 || item == null || !Objects.equals(item.parent(), parent))
                throw new IllegalArgumentException("QR_ITEM");
            if (item.order() < previous || item.order() == previous && !item.repeats())
                throw new IllegalArgumentException("QR_ORDER");
            previous = item.order();
            var output = result.addObject().put(writing ? "linkId" : "key", key);
            if (item.group()) {
                var children = convert(row.path(writing ? "children" : "item"), key, depth + 1, writing);
                output.set(writing ? "item" : "children", children);
            } else if (writing) {
                var answer = row.path("answer");
                if (!answer.isBoolean()) throw new IllegalArgumentException("QR_ANSWER");
                output.putArray("answer").addObject().set("valueBoolean", answer);
            } else {
                var answers = row.path("answer");
                if (!answers.isArray() || answers.size() != 1 || answers.get(0).size() != 1
                        || !answers.get(0).path("valueBoolean").isBoolean())
                    throw new IllegalArgumentException("QR_ANSWER");
                output.set("answer", answers.get(0).get("valueBoolean"));
            }
        }
        return result;
    }
}
