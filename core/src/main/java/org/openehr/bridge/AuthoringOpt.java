package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.util.*;

/** Adapts the validated clinical part of an authored definition to the unmanaged OPT draft writer. */
final class AuthoringOpt {
    record Result(String xml, String templateId, Map<String, String> paths) {}

    private final ObjectNode model = JsonIO.MAPPER.createObjectNode();
    private final ArrayNode nodes = model.putObject("clinical").putArray("nodes");
    private final Map<String, List<Integer>> children = new HashMap<>();
    private final Map<String, String> paths = new LinkedHashMap<>();
    private final JsonNode clinical;
    private final String language;
    private final boolean scoped;
    private int nextCode = 2;

    static Result project(JsonNode clinicalSource, String digest) {
        if (!"0.2.0".equals(clinicalSource.path("schemaVersion").textValue())) throw refused();
        return new AuthoringOpt(clinicalSource, digest, false).render();
    }

    // Only the scoped mapping coordinator accounts for the external clinical constraints.
    static String scopedDraft(JsonNode clinicalSource, String digest) {
        if (!ClinicalRules.applies(clinicalSource)) throw refused();
        return new AuthoringOpt(clinicalSource, digest, true).render().xml();
    }

    private Result render() {
        OptDraftExporter.Result result;
        try {
            result = scoped ? OptDraftExporter.exportScopedDraft(model) : OptDraftExporter.export(model);
        } catch (IllegalArgumentException | IllegalStateException ex) {
            throw refused();
        }
        if (result.xml() == null || !result.issues().isEmpty()) throw refused();
        return new Result(result.xml(), result.templateId(), Collections.unmodifiableMap(paths));
    }

    private static IllegalArgumentException refused() {
        return new IllegalArgumentException("AUTHORING_OPT_UNSUPPORTED");
    }

    private AuthoringOpt(JsonNode source, String digest, boolean scoped) {
        this.scoped = scoped;
        clinical = source.path("clinical");
        language = source.path("language").asText();
        String title = source.path("title").asText();
        model.put("schemaVersion", "0.1.0").put("id", source.path("id").asText())
                .put("version", source.path("version").asText());
        model.putObject("metadata").put("language", language).put("status", source.path("status").asText())
                .set("title", label(title));
        model.putArray("sources").addObject().put("id", "clinical").put("format", "authoring-clinical")
                .put("version", source.path("schemaVersion").asText()).put("sha256", digest);
        model.putObject("form").putArray("items");
        for (String field : List.of("dependencies", "bindings", "expressions", "constructs", "context"))
            model.putArray(field);

        // These three storage containers are draft assumptions. Only the title comes from the author.
        node("composition", "COMPOSITION", -1, "at0000", title)
                .put("archetypeId", OptDraftExporter.archetypeId("COMPOSITION", digest));
        String evaluationId = OptDraftExporter.archetypeId("EVALUATION", digest);
        String evaluationPath = "/content[" + evaluationId + "]";
        var evaluation = node("evaluation", "EVALUATION", -1, "at0000",
                language.equals("en") ? "Evaluation" : "Vurdering").put("archetypeId", evaluationId);
        connect(evaluation, "composition", "content", evaluationPath, 1);
        String dataPath = evaluationPath + "/data[at0001]";
        connect(node("data", "ITEM_TREE", -1, "at0001", "Data"), "evaluation", "data", dataPath, 1);

        // Source indices give stable sibling order and pointers. Local term codes follow OPT tree order.
        for (int i = 0; i < clinical.size(); i++) {
            String parent = clinical.get(i).path("parentId").asText("");
            children.computeIfAbsent(parent, key -> new ArrayList<>()).add(i);
        }
        append("", dataPath, null);
        if (paths.size() != clinical.size()) throw refused();
    }

    private void append(String parent, String parentPath, JsonNode collection) {
        var siblings = children.getOrDefault(parent, List.of());
        // Only ITEM_TREE.items may be absent. Each present CLUSTER needs a nonempty collection.
        boolean exists = !parent.isEmpty() || siblings.stream().anyMatch(i -> clinical.get(i).at("/occurs/min").asInt() > 0);
        if (collection != null && (!collection.path("required").asBoolean() || collection.at("/count/min").asInt() < 1))
            throw refused();
        for (int index : siblings) {
            var source = clinical.get(index);
            String id = source.path("id").asText();
            boolean group = source.path("kind").asText().equals("group");
            String code = String.format(Locale.ROOT, "at%04d", nextCode++);
            String path = parentPath + "/items[" + code + "]";
            var item = node("item-" + id, group ? "CLUSTER" : "ELEMENT", index, code, source.path("label").asText());
            item.set("occurrences", source.path("occurs").deepCopy());
            connect(item, parent.isEmpty() ? "data" : "item-" + parent, "items", path, exists ? 1 : 0);
            if (collection != null) ((ObjectNode) item.get("cardinality")).setAll((ObjectNode) collection.get("count"));
            if (!group) {
                String rm = switch (source.path("valueType").asText()) {
                    case "boolean" -> "DV_BOOLEAN";
                    case "text" -> "DV_TEXT";
                    case "count" -> "DV_COUNT";
                    case "quantity" -> {
                        if (!scoped) throw refused();
                        yield "DV_QUANTITY";
                    }
                    default -> throw refused();
                };
                path += "/value";
                // A missing value still needs an RM null flavour. Never infer one from an authored absence.
                int valueMin = scoped && ClinicalRules.nullable(source) ? 0 : 1;
                connect(node("value-" + id, rm, index, null, null), "item-" + id, "value", path, valueMin);
            }
            paths.put(id, path);
            if (group) append(id, path, scoped ? source.get("collection") : null);
        }
    }

    private ObjectNode node(String id, String rm, int index, String code, String text) {
        var node = nodes.addObject().put("id", id).put("rmClass", rm).put("order", Math.max(index, 0));
        node.putArray("sourceRefs").addObject().put("sourceId", "clinical").put("syntax", "json-pointer")
                .put("pointer", index < 0 ? "" : "/clinical/" + index);
        node.putObject("semantics").put("status", "unresolved");
        node.putObject("occurrences").put("min", 1).put("max", 1);
        if (code != null) node.put("nodeId", code).set("labels", label(text));
        return node;
    }

    private static void connect(ObjectNode child, String parent, String attribute, String path, int min) {
        child.put("parentId", parent).put("attribute", attribute).put("path", path);
        child.putObject("existence").put("min", min).put("max", 1);
        if (attribute.equals("items") || attribute.equals("content")) {
            var bounds = child.putObject("cardinality").put("min", 1).put("ordered", true).put("unique", false);
            if (attribute.equals("items")) bounds.putNull("max"); else bounds.put("max", 1);
        }
    }

    private ArrayNode label(String text) {
        var labels = JsonIO.MAPPER.createArrayNode();
        labels.addObject().put("language", language).put("text", text);
        return labels;
    }
}
