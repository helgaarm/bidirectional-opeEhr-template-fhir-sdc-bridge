package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.util.HashMap;
import java.util.Map;

import static org.openehr.bridge.ScopedManifest.require;

/** Join occurrence identities to one checked native tree. No patient or event key comes from a label. */
final class AbsenceOccurrences {
    private final AbsenceMappings.Pair pair;
    private final JsonNode branch;
    private final Map<String, String> byId = new HashMap<>();
    private final Map<String, String> byKey = new HashMap<>();
    private final Map<String, Integer> order = new HashMap<>();
    private final Map<String, JsonNode> markers = new HashMap<>();

    AbsenceOccurrences(AbsenceMappings.Pair pair) {
        this.pair = pair;
        branch = pair.branch();
        for (var link : pair.structure().get("links")) {
            String id = link.get("id").asText(), key = link.get("key").asText();
            byId.put(id, key);
            byKey.put(key, id);
        }
        for (var node : pair.facts().get("nodes")) order.put(node.get("key").asText(), order.size());
        for (var marker : branch.get("markers")) markers.put(marker.get("key").asText(), marker);
    }

    private JsonNode reason(JsonNode marker) {
        return branch.at("/absence/reasons").get(marker.get("reasonIndex").intValue());
    }

    private void select(ArrayNode siblings, String state, JsonNode code) {
        for (var m : branch.get("markers")) {
            if (m.get("state").asText().equals(state) && (code == null || code.equals(reason(m)))) {
                siblings.addObject().put("key", m.get("key").asText()).put("answer", true);
                return;
            }
        }
        throw new IllegalArgumentException("UNKNOWN_STATE");
    }

    /** Requires a validated, parent-before-child ClinicalSample. Readback checks depth-first order. */
    ArrayNode write(JsonNode sample) {
        ArrayNode root = JsonIO.MAPPER.createArrayNode();
        var children = new HashMap<String, ArrayNode>();
        children.put("", root);
        for (var row : sample.get("occurrences")) {
            String id = row.get("clinicalId").asText();
            var siblings = children.get(row.path("parentId").asText());
            if (row.has("collectionPresent")) {
                var group = siblings.addObject().put("key", byId.get(id)).putArray("children");
                children.put(row.get("id").asText(), group);
                if (!row.get("collectionPresent").booleanValue()) select(group, "collection-absent", null);
            } else if (row.has("absentReason")) select(siblings, "reason", row.get("absentReason"));
            else if (row.has("empty")) select(siblings, "empty", null);
            else {
                require(row.path("booleanValue").isBoolean(), "SINGLE_BOOLEAN_ONLY");
                siblings.addObject().put("key", byId.get(id)).set("answer", row.get("booleanValue"));
            }
        }
        for (var row : sample.get("occurrences")) {
            if (!row.get("clinicalId").equals(branch.get("groupId"))) continue;
            var alternatives = children.get(row.get("id").asText());
            if (alternatives.isEmpty()) select(alternatives, "collection-empty", null);
            require(alternatives.size() == 1, "ALTERNATIVE_COUNT");
        }
        return root;
    }

    ObjectNode read(JsonNode tree, JsonNode context) {
        var sample = JsonIO.MAPPER.createObjectNode().put("schemaVersion", ClinicalRules.VERSION)
                .put("modelId", pair.model().get("id").asText()).put("modelVersion", pair.model().get("version").asText())
                .put("clinicalSha256", pair.manifest().get("clinicalSha256").asText());
        var output = sample.putArray("occurrences");
        var identities = context.get("rows");
        visit(tree, null, identities, output);
        require(output.size() == identities.size(), "OCCURRENCE_LOCK");
        return sample;
    }

    private void visit(JsonNode items, String parent, JsonNode identities, ArrayNode output) {
        int previous = -1;
        for (var item : items) {
            String key = item.get("key").asText();
            require(order.containsKey(key) && order.get(key) >= previous, "SAMPLE_ORDER");
            previous = order.get(key);
            var marker = markers.get(key);
            String id = byKey.get(key);
            if (marker != null) {
                require(item.path("answer").isBoolean() && item.get("answer").booleanValue(), "MARKER_MUST_BE_TRUE");
                // No child occurrence or identity is consumed for either collection-level marker.
                if (marker.get("state").asText().startsWith("collection-")) continue;
                id = branch.get("fieldId").asText();
            }
            require(output.size() < identities.size(), "OCCURRENCE_LOCK");
            var identity = identities.get(output.size());
            var row = output.addObject().put("id", identity.get("id").asText()).put("clinicalId", id);
            if (parent != null) row.put("parentId", parent);
            if (identity.has("context")) row.set("context", identity.get("context"));
            if (item.has("children")) {
                var nested = item.get("children");
                boolean present = true; // All groups outside the reviewed branch have required collections.
                if (id.equals(branch.get("groupId").asText())) {
                    require(nested.size() == 1, "ALTERNATIVE_COUNT");
                    var selected = markers.get(nested.get(0).get("key").asText());
                    present = selected == null || !"collection-absent".equals(selected.get("state").asText());
                }
                row.put("collectionPresent", present);
                visit(nested, row.get("id").asText(), identities, output);
            } else if (marker == null) row.set("booleanValue", item.get("answer"));
            else if ("empty".equals(marker.get("state").asText())) row.put("empty", true);
            else row.set("absentReason", reason(marker));
        }
    }
}
