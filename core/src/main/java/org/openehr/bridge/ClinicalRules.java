package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import java.util.*;

/** Definition checks for a scoped clinical model. The presentation never supplies clinical context. */
final class ClinicalRules {
    static final String VERSION = "0.3.0";
    private ClinicalRules() {}

    static boolean applies(JsonNode model) {
        return VERSION.equals(model.path("schemaVersion").textValue());
    }

    static void check(JsonNode model, Map<String,JsonNode> conditions, List<Bridge.Diagnostic> errors) {
        var inventory = new HashSet<>(Set.of("subject", "event-time", "occurrence-identity"));
        var declared = new HashSet<String>();
        model.get("context").forEach(n -> declared.add(n.textValue()));
        var known = new HashMap<String,JsonNode>();
        var children = new HashMap<String,List<JsonNode>>();
        for (var node : model.get("clinical"))
            children.computeIfAbsent(node.path("parentId").asText(), k -> new ArrayList<>()).add(node);
        int index = 0;
        for (var node : model.get("clinical")) {
            String path = "/clinical/" + index++;
            String id = node.get("id").textValue();
            var parent = known.get(node.path("parentId").asText());
            known.put(id, node);
            if (node.has("countRange") != "count".equals(node.path("valueType").asText()))
                errors.add(new Bridge.Diagnostic("COUNT_DOMAIN_REQUIRED", path + "/countRange"));
            if (node.has("scope")) {
                if (!node.get("scopeId").textValue().equals(id))
                    errors.add(new Bridge.Diagnostic("SCOPE_OWNER", path + "/scopeId"));
                scope(node, inventory, path, errors);
                if (node.get("scope").has("withinParent")) {
                    var outer = parent == null ? null : known.get(parent.get("scopeId").asText());
                    if (outer == null || !"interval".equals(outer.at("/scope/effective/kind").asText())
                            || !outer.at("/scope/effective/precision").equals(node.at("/scope/effective/precision")))
                        errors.add(new Bridge.Diagnostic("PARENT_INTERVAL_REQUIRED", path + "/scope/withinParent"));
                }
            } else if (parent == null || !parent.get("scopeId").equals(node.get("scopeId"))) {
                errors.add(new Bridge.Diagnostic("SCOPE_NOT_INHERITED", path + "/scopeId"));
            } else if (!parent.get("subject").equals(node.get("subject"))
                    || !parent.get("timing").equals(node.get("timing"))) {
                errors.add(new Bridge.Diagnostic("CONFLICTING_SCOPE", path));
            }
            if (node.get("kind").asText().equals("group")) {
                if (node.has("absence")) errors.add(new Bridge.Diagnostic("GROUP_ABSENCE", path + "/absence"));
                collection(node.get("collection").get("count"), children.get(id), conditions,
                        path + "/collection/count", errors);
            } else {
                if (node.has("collection")) errors.add(new Bridge.Diagnostic("FIELD_COLLECTION", path + "/collection"));
                if (nullable(node)) inventory.add("missingness");
                if (node.has("units")) ClinicalMeasure.definition(node.get("units"), path + "/units", errors);
            }
        }
        if (!inventory.equals(declared)) errors.add(new Bridge.Diagnostic("CONTEXT_INVENTORY", "/context"));
    }

    static boolean nullable(JsonNode field) {
        return field.at("/absence/allowEmpty").asBoolean() || field.get("absence").has("reasons");
    }

    static void condition(JsonNode control, JsonNode dependent, String path, List<Bridge.Diagnostic> errors) {
        // A presentation-only group cannot make a missing or differently scoped control answer available.
        if (nullable(control) || !control.get("scopeId").equals(dependent.get("scopeId"))
                || !control.path("parentId").equals(dependent.path("parentId")))
            errors.add(new Bridge.Diagnostic("UNCERTAIN_CONDITION_CONTROL", path));
    }

    private static void scope(JsonNode node, Set<String> inventory, String path, List<Bridge.Diagnostic> errors) {
        var scope = node.get("scope");
        boolean respondent = false;
        for (var need : scope.get("requires")) {
            inventory.add(need.textValue());
            if (need.textValue().equals("respondent")) respondent = true;
        }
        if ("respondent".equals(node.get("subject").textValue()) && !respondent)
            errors.add(new Bridge.Diagnostic("RESPONDENT_REQUIRED", path + "/scope/requires"));
        ClinicalTime.definition(scope.get("effective"), path + "/scope/effective", errors);
        if (scope.has("recorded")) {
            inventory.add("recorded-time");
            var rule = scope.get("recorded");
            ClinicalTime.definition(rule, path + "/scope/recorded", errors);
            if (!rule.get("kind").asText().equals("point") ||
                    !Set.of("second", "millisecond").contains(rule.get("precision").asText()))
                errors.add(new Bridge.Diagnostic("RECORDING_NEEDS_INSTANT", path + "/scope/recorded"));
        }
    }

    // The aggregate count and the child counts must have a common solution when the collection exists.
    private static void collection(JsonNode count, List<JsonNode> children, Map<String,JsonNode> conditions,
                                   String path, List<Bridge.Diagnostic> errors) {
        int minimum = 0;
        long maximum = 0, available = 0;
        Map<String,long[]> branches = new HashMap<>();
        for (var child : children) {
            var bounds = child.get("occurs");
            minimum += bounds.get("min").intValue();
            int capacity = bounds.get("max").isNull() ? Integer.MAX_VALUE : bounds.get("max").intValue();
            maximum += capacity;
            var rule = conditions.get(child.get("id").textValue());
            if (rule == null) available += capacity;
            else {
                var pair = branches.computeIfAbsent(rule.get("sourceId").textValue(), k -> new long[2]);
                pair[rule.get("expected").booleanValue() ? 1 : 0] += capacity;
            }
        }
        // Each required Boolean is independent. Questions sharing it are enabled together for each answer.
        for (var pair : branches.values()) available += Math.min(pair[0], pair[1]);
        if (maximum < count.get("min").intValue()
                || !count.get("max").isNull() && minimum > count.get("max").intValue())
            errors.add(new Bridge.Diagnostic("IMPOSSIBLE_COLLECTION_COUNT", path));
        else if (available < count.get("min").intValue())
            errors.add(new Bridge.Diagnostic("VIEW_CANNOT_MEET_COLLECTION_MINIMUM", path));
    }
}
