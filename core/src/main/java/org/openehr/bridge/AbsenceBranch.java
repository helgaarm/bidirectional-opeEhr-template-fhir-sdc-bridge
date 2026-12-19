package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.util.List;
import java.util.Locale;

import static org.openehr.bridge.ScopedManifest.require;

/** Reversible structural alternative for one optional collection with one Boolean child.
 * A technical marker is never a clinical answer. The unexpanded clinical graph remains authoritative. */
final class AbsenceBranch {
    static final String POLICY = "absence-review/1.0.0";
    private static final String PREFIX = "bridge-absence-";
    private AbsenceBranch() {}

    record Expansion(ObjectNode structure, ObjectNode branch) {}

    private static boolean marker(String id, String label) {
        return id.strip().toLowerCase(Locale.ROOT).matches("bridge-(absent|no-child|empty|reason-[0-9]+)")
                || label.stripLeading().toLowerCase(Locale.ROOT).startsWith("[bridge]");
    }

    // The generic reader can retain this form for inspection, but cannot establish
    // the exclusive alternatives or occurrence assignments from the native form alone.
    static boolean reservedQuestionnaire(JsonNode q) {
        String url = q.path("url").asText();
        return q.path("id").asText().matches("(?i)" + PREFIX + "[0-9a-f]{24}")
                || url.substring(url.lastIndexOf('/') + 1).matches("(?i)" + PREFIX + "[0-9a-f]{24}")
                || reservedItems(q.path("item"));
    }

    private static boolean reservedItems(JsonNode items) {
        if (items.isArray()) for (var item : items) {
            if (marker(item.path("linkId").asText(), item.path("text").asText())
                    || reservedItems(item.path("item"))) return true;
        }
        return false;
    }

    static boolean reserved(JsonNode model) {
        if (model.path("id").asText().matches(PREFIX + "[0-9a-f]{24}")) return true;
        // A changed canonical or external model ID must not promote our markers to clinical questions.
        for (String section : List.of("clinical", "presentation", "nodes")) {
            for (var row : model.path(section)) {
                String id = row.path(section.equals("nodes") ? "key" : "id").asText();
                if (marker(id, row.path("label").asText())) return true;
            }
        }
        return false;
    }

    static Expansion expand(ObjectNode model) {
        require(ClinicalRules.applies(model), "SCOPED_DEFINITION_REQUIRED");
        require(!reserved(model), "RESERVED_MARKER");
        require(model.get("presentation").isEmpty() && model.get("bindings").isEmpty()
                && model.get("rules").isEmpty(), "AUTHORED_VIEW_UNSUPPORTED");
        ObjectNode expanded = model.deepCopy();
        expanded.put("id", PREFIX + ScopedManifest.definitionHash(model).substring(0, 24));
        var nodes = expanded.withArray("clinical");
        ObjectNode group = null;
        for (var n : nodes) {
            if (n.has("collection")) {
                if (!n.at("/collection/required").booleanValue()) {
                    require(group == null, "MULTIPLE_OPTIONAL_COLLECTIONS");
                    group = (ObjectNode)n;
                } else require(n.at("/collection/count/min").intValue() > 0, "EMPTY_REQUIRED_COLLECTION");
            } else require("boolean".equals(n.path("valueType").textValue())
                    && n.at("/occurs/max").asInt() == 1, "SINGLE_BOOLEAN_ONLY");
        }
        require(group != null, "OPTIONAL_COLLECTION_REQUIRED");
        var owner = group.get("id");
        ObjectNode field = null;
        for (var n : nodes) {
            if (owner.equals(n.get("parentId"))) {
                require(field == null && !n.has("collection") && !n.has("scope"), "SINGLE_INHERITED_CHILD");
                field = (ObjectNode)n;
            } else if (!n.has("collection")) require(!ClinicalRules.nullable(n), "OTHER_NULLABLE_FIELD");
        }
        require(field != null && group.at("/collection/count/max").asInt() == 1, "SINGLE_INHERITED_CHILD");
        var branch = JsonIO.MAPPER.createObjectNode().put("groupId", owner.textValue())
                .put("fieldId", field.get("id").textValue());
        branch.set("collection", group.get("collection"));
        branch.set("occurs", field.get("occurs"));
        branch.set("absence", field.get("absence"));
        var markers = branch.putArray("markers");
        String language = model.get("language").textValue();
        marker(nodes, markers, field, language, "collection-absent", "bridge-absent", null, -1);
        if (branch.at("/collection/count/min").intValue() == 0 && branch.at("/occurs/min").intValue() == 0)
            marker(nodes, markers, field, language, "collection-empty", "bridge-no-child", null, -1);
        if (branch.at("/absence/allowEmpty").booleanValue())
            marker(nodes, markers, field, language, "empty", "bridge-empty", null, -1);
        int index = 0;
        for (var reason : branch.at("/absence/reasons")) {
            String code = reason.get("code").textValue();
            require(code.matches("[A-Za-z0-9][A-Za-z0-9._-]{0,95}"), "REASON_LABEL");
            marker(nodes, markers, field, language, "reason", "bridge-reason-" + (index + 1), code, index);
            index++;
        }
        // A required CLUSTER now holds one of the alternatives. The original child remains typed.
        group.putObject("collection").put("required", true).putObject("count").put("min", 1).put("max", 1);
        field.putObject("occurs").put("min", 0).put("max", 1);
        field.putObject("absence").put("allowEmpty", false);
        var needs = expanded.putArray("context");
        for (var entry : model.get("context")) if (!entry.asText().equals("missingness")) needs.add(entry);
        require(Bridge.validate("authoring", expanded).isEmpty(), "STRUCTURE_LIMIT");
        return new Expansion(expanded, branch);
    }

    private static void marker(ArrayNode nodes, ArrayNode markers, ObjectNode field, String language, String state,
                               String id, String code, int index) {
        String[] labels = switch (language) {
            case "en" -> new String[]{"Details collection absent", "Details collection present but empty",
                    "Field explicitly empty", "Absence reason"};
            case "nb" -> new String[]{"Detaljsamling mangler", "Detaljsamling finnes, men er tom",
                    "Feltet er uttrykkelig tomt", "Fraværsgrunn"};
            case "nn" -> new String[]{"Detaljsamling manglar", "Detaljsamling finst, men er tom",
                    "Feltet er uttrykkeleg tomt", "Fråværsgrunn"};
            default -> throw new IllegalArgumentException("LANGUAGE");
        };
        String label = "[Bridge] " + switch (state) {
            case "collection-absent" -> labels[0];
            case "collection-empty" -> labels[1];
            case "empty" -> labels[2];
            case "reason" -> labels[3] + " " + (index + 1) + ": " + code;
            default -> throw new IllegalArgumentException("STATE");
        };
        var child = nodes.addObject().put("id", id).put("kind", "field").put("label", label)
                .put("definition", label).put("valueType", "boolean");
        for (String name : List.of("parentId", "subject", "timing", "scopeId")) child.set(name, field.get(name));
        child.putObject("occurs").put("min", 0).put("max", 1);
        child.putObject("absence").put("allowEmpty", false);
        var descriptor = markers.addObject().put("id", id).put("state", state);
        if (index >= 0) descriptor.put("reasonIndex", index);
    }

    static ObjectNode manifest(ObjectNode source, Expansion expansion, ObjectNode structure) {
        var out = JsonIO.MAPPER.createObjectNode().put("schemaVersion", "1.0.0").put("policy", POLICY)
                .put("modelId", source.get("id").textValue()).put("clinicalSha256", ScopedManifest.clinicalHash(source))
                .put("definitionSha256", ScopedManifest.definitionHash(source));
        out.set("context", source.get("context"));
        out.set("structure", structure);
        ObjectNode branch = expansion.branch().deepCopy();
        var markers = branch.get("markers");
        for (int i = 0; i < markers.size(); i++) {
            var link = structure.get("links").get(source.get("clinical").size() + i);
            require(markers.get(i).get("id").equals(link.get("id")), "MARKER_BINDING");
            ((ObjectNode)markers.get(i)).set("key", link.get("key"));
        }
        out.set("branch", branch);
        return out;
    }

    /** Only a validated, complete native structure can be contracted. Compare the expansion both ways. */
    static ObjectNode collapse(ObjectNode structure, ObjectNode manifest) {
        var branch = manifest.get("branch");
        var model = structure.deepCopy().put("id", manifest.get("modelId").textValue());
        model.set("context", manifest.get("context"));
        int originalSize = structure.get("clinical").size() - branch.get("markers").size();
        require(originalSize >= 2, "MARKER_BINDING");
        var clinical = model.putArray("clinical");
        for (int i = 0; i < originalSize; i++) {
            ObjectNode node = structure.get("clinical").get(i).deepCopy();
            if (node.get("id").equals(branch.get("groupId"))) node.set("collection", branch.get("collection"));
            if (node.get("id").equals(branch.get("fieldId"))) {
                node.set("occurs", branch.get("occurs"));
                node.set("absence", branch.get("absence"));
            }
            clinical.add(node);
        }
        require(Bridge.validate("authoring", model).isEmpty(), "INVALID_JOINED_MODEL");
        var checked = expand(model);
        require(structure.equals(checked.structure()), "STRUCTURE_CHANGED");
        require(manifest.equals(manifest(model, checked, (ObjectNode)manifest.get("structure"))), "MANIFEST_CONFLICT");
        return model;
    }
}
