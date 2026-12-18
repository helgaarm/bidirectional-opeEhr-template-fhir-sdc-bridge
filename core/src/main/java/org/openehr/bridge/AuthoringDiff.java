package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.util.*;

/** Compare two independently stored revisions by explicit identity within one authored model family. */
public final class AuthoringDiff {
    private AuthoringDiff() {}

    private record Row(JsonNode data, int order) {}

    private static Map<String,Row> rows(JsonNode array, String key) {
        Map<String,Row> rows = new LinkedHashMap<>();
        Map<String,Integer> order = new HashMap<>();
        for (var row : array) {
            int position = order.merge(row.path("parentId").asText(""), 1, Integer::sum) - 1;
            rows.put(row.get(key).textValue(), new Row(row, position));
        }
        return rows;
    }

    public static ObjectNode compare(byte[] earlier, byte[] later) {
        var left = JsonIO.parse(earlier);
        var right = JsonIO.parse(later);
        if (!Bridge.validate("authoring", left).isEmpty() || !Bridge.validate("authoring", right).isEmpty()
                || !left.get("id").equals(right.get("id"))) throw new IllegalArgumentException("UNRELATED_DEFINITIONS");
        var result = JsonIO.MAPPER.createObjectNode().put("modelId", left.get("id").textValue())
                .put("fromVersion", left.get("version").textValue()).put("toVersion", right.get("version").textValue())
                .put("sourceSha256", Bridge.sha256(earlier)).put("targetSha256", Bridge.sha256(later))
                .put("byteEqual", Arrays.equals(earlier, later)).put("semanticEquivalence", "not-assessed");
        var changes = result.putArray("changes");
        for (String field : List.of("version", "language", "title", "context")) {
            if (!left.get(field).equals(right.get(field)))
                change(changes, "model", left.get("id").textValue(), field, "changed");
        }
        for (String group : List.of("clinical", "presentation", "bindings", "rules")) {
            String key = switch (group) {
                case "bindings" -> "clinicalId";
                case "rules" -> "targetId";
                default -> "id";
            };
            var a = rows(left.get(group), key);
            var b = rows(right.get(group), key);
            Set<String> identities = new TreeSet<>(a.keySet());
            identities.addAll(b.keySet());
            for (String id : identities) {
                var before = a.get(id);
                var after = b.get(id);
                if (before == null || after == null) {
                    change(changes, group, id, "membership", before == null ? "added" : "removed");
                    continue;
                }
                if (key.equals("id") && before.order() != after.order())
                    change(changes, group, id, "siblingOrder", "changed");
                Set<String> fields = new TreeSet<>();
                before.data().properties().forEach(e -> fields.add(e.getKey()));
                after.data().properties().forEach(e -> fields.add(e.getKey()));
                for (String field : fields) {
                    if (!before.data().path(field).equals(after.data().path(field)))
                        change(changes, group, id, field, "changed");
                }
            }
        }
        result.put("declaredPropertiesEqual", changes.isEmpty());
        return result;
    }

    private static void change(ArrayNode changes, String group, String id, String field, String action) {
        String dimension = switch (group) {
            case "rules" -> "behaviour";
            case "bindings" -> "binding";
            case "presentation" -> "presentation";
            default -> switch (field) {
                case "subject", "context" -> "context";
                case "timing" -> "temporal";
                case "terms" -> "terminology";
                case "valueType", "occurs", "units" -> "constraints";
                case "definition", "label" -> "clinical-definition";
                case "title", "language", "version" -> "metadata";
                default -> "clinical-structure";
            };
        };
        changes.addObject().put("area", group).put("id", id).put("field", field)
                .put("dimension", dimension).put("action", action);
    }
}
