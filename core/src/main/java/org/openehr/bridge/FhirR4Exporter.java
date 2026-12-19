package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.JsonNodeFactory;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.util.*;

/**
 * A draft base R4 Questionnaire from an explicitly bound canonical form.
 * No source payload, registry execution, external resolution or terminology inference.
 * The conversion coordinator decides whether policy permits releasing the draft.
 */
public final class FhirR4Exporter {
    public record Mapping(String sourceId, String formId, String linkId, String type) {}
    public record Result(ObjectNode questionnaire, List<Mapping> mappings, List<ConversionIssue> issues) {}

    private static final JsonNodeFactory JSON = JsonNodeFactory.instance;
    private static final Set<String> GROUPS = Set.of(
            "COMPOSITION", "OBSERVATION", "EVALUATION", "CLUSTER", "EVENT", "SECTION");
    private static final Map<String,String> ANSWERS = Map.of(
            "DV_BOOLEAN", "boolean", "DV_TEXT", "text", "DV_COUNT", "integer", "DV_QUANTITY", "quantity");
    private static final int MAX_LEVELS = 20;

    private record Ref(JsonNode node, String path) {
        String id() { return node.path("id").asText(); }
        String parent() { return node.path("parentId").asText(""); }
    }

    private final JsonNode model;
    private final String modelId;
    private final String language;
    private final Map<String,Ref> clinical = new LinkedHashMap<>();
    private final Map<String,List<Ref>> children = new HashMap<>();
    private final Map<String,Ref> sourceByForm = new LinkedHashMap<>();
    private final Set<String> visited = new HashSet<>();
    private final Set<String> contextNodes = new HashSet<>();
    private final Set<String> unsupportedConstructs = new HashSet<>();
    private final List<ConversionIssue> issues = new ArrayList<>();
    private final List<Mapping> mappings = new ArrayList<>();

    private FhirR4Exporter(JsonNode model) {
        this.model = model;
        modelId = model.path("id").asText();
        language = model.path("metadata").path("language").asText();
    }

    /** The caller gets no Questionnaire when no supported hierarchy survives. */
    public static Result export(JsonNode model) {
        if (!Bridge.validate("model", model).isEmpty()) throw new IllegalArgumentException("invalid-model");
        return new FhirR4Exporter(model).build();
    }

    private void issue(String sourceId, String property, String code, String path, boolean required) {
        issues.add(new ConversionIssue(sourceId, property, code, path, required, "canonical"));
    }

    private Result build() {
        var meta = model.path("metadata");
        String title = label(meta.path("title"), modelId, "/metadata/title", "title");
        boolean blocked = title == null;
        try {
            new Locale.Builder().setLanguageTag(language);
        } catch (IllformedLocaleException e) {
            issue(modelId, "language", "INVALID_LANGUAGE_TAG", "/metadata/language", true);
            blocked = true;
        }
        for (String field : List.of("canonical", "description", "publisher", "authors", "licence",
                "provenance", "related", "created")) {
            if (meta.has(field)) issue(modelId, field, "METADATA_NOT_EXPORTED", "/metadata/" + field, false);
        }
        if (!"draft".equals(meta.path("status").asText()))
            issue(modelId, "status", "DRAFT_STATUS_ONLY", "/metadata/status", false);
        for (String field : List.of("dependencies", "registry")) {
            if (!model.path(field).isEmpty()) issue(modelId, field, "CANONICAL_METADATA_ONLY", "/" + field, false);
        }
        index();
        for (var ctx : model.path("context")) if (ctx.has("nodeId")) contextNodes.add(ctx.get("nodeId").asText());
        Set<String> scoped = new HashSet<>();
        for (var source : clinical.values())
            for (var id : source.node.path("constructIds")) scoped.add(id.asText());
        for (String field : List.of("constructs", "expressions", "context")) {
            var rows = model.path(field);
            if (rows.isEmpty()) continue;
            boolean required = false;
            for (var row : rows) {
                boolean critical = row.path("required").asBoolean() || row.path("modifier").asBoolean();
                required |= critical;
                if (field.equals("constructs") && (critical || row.path("preservation").asText().equals("unsupported"))) {
                    String id = row.path("id").asText();
                    unsupportedConstructs.add(id);
                    if (!scoped.contains(id)) blocked = true;
                }
            }
            issue(modelId, field, "CANONICAL_METADATA_ONLY", "/" + field, required);
            if (required && field.equals("expressions")) blocked = true;
        }
        var items = blocked ? JSON.arrayNode() : items("", "", 1);
        if (!blocked) sourceByForm.forEach((formId, source) -> {
            if (!visited.contains(formId)) issue(source.id(), "structure", "ANCESTOR_NOT_EXPORTED",
                    source.path, mandatory(source));
        });
        if (items.isEmpty()) {
            issue(modelId, "items", "NO_SUPPORTED_ITEMS", "/form/items", true);
            return new Result(null, List.of(), List.copyOf(issues));
        }
        var q = draft(language, title);
        q.set("item", items);
        return new Result(q, List.copyOf(mappings), List.copyOf(issues));
    }

    private void index() {
        int index = 0;
        for (var node : model.path("clinical").path("nodes")) {
            var ref = new Ref(node, "/clinical/nodes/" + index++);
            clinical.put(ref.id(), ref);
        }
        index = 0;
        for (var item : model.path("form").path("items")) {
            var ref = new Ref(item, "/form/items/" + index++);
            children.computeIfAbsent(ref.parent(), key -> new ArrayList<>()).add(ref);
        }
        children.values().forEach(rows -> rows.sort(Comparator.comparingInt(r -> r.node.path("order").asInt())));

        // A duplicate invalidates every competing edge. Never choose by array order.
        Set<String> seen = new HashSet<>(), conflicts = new HashSet<>();
        for (var binding : model.path("bindings")) {
            for (String side : List.of("sourceRefs", "targetRefs"))
                for (var ref : binding.path(side)) if (!seen.add(ref.asText())) conflicts.add(ref.asText());
        }
        index = 0;
        for (var b : model.path("bindings")) {
            String path = "/bindings/" + index++;
            var from = b.path("sourceRefs");
            var to = b.path("targetRefs");
            String id = from.path(0).asText(), formId = to.path(0).asText();
            Ref source = clinical.get(id);
            if (source == null || from.size() != 1 || to.size() != 1 ||
                    conflicts.contains(id) || conflicts.contains(formId) ||
                    !"forward".equals(b.path("direction").asText()) ||
                    !b.path("preconditions").isEmpty() || !b.path("requiredExtensions").isEmpty() ||
                    b.has("constructIds") || b.has("ruleId") ||
                    "rejected".equals(b.path("approval").path("status").asText()) ||
                    !Set.of("exact", "structural", "conditional").contains(b.path("classification").asText()) ||
                    !(GROUPS.contains(source.node.path("rmClass").asText()) ? "structure" : "value")
                            .equals(b.path("property").asText())) {
                issue(source == null ? modelId : id, "binding", "BINDING_NOT_EXPORTABLE", path, true);
                continue;
            }
            sourceByForm.put(formId, source);
        }
        for (var ref : clinical.values()) {
            if (!seen.contains(ref.id()))
                issue(ref.id(), "binding", "NO_FORM_BINDING", ref.path, mandatory(ref));
        }
    }

    private static boolean mandatory(Ref source) {
        return source.node.path("occurrences").path("min").asInt() > 0
                || source.node.path("existence").path("min").asInt() > 0
                || source.node.path("cardinality").path("min").asInt() > 0;
    }

    private String label(JsonNode labels, String sourceId, String path, String property) {
        String text = null;
        int matches = 0;
        boolean attributed = false;
        for (var value : labels) {
            attributed |= value.has("attribution");
            if (language.equalsIgnoreCase(value.path("language").asText())) {
                matches++;
                text = value.path("text").asText();
            }
        }
        if (attributed) issue(sourceId, property, "ATTRIBUTION_METADATA_ONLY", path, false);
        if (labels.size() > 1) issue(sourceId, property, "TRANSLATIONS_NOT_EXPORTED", path, false);
        if (matches != 1 || !validText(text)) {
            issue(sourceId, property, "INVALID_OR_MISSING_LABEL", path, true);
            return null;
        }
        return text;
    }

    static ObjectNode draft(String language, String title) {
        return JSON.objectNode().put("resourceType", "Questionnaire").put("status", "draft")
                .put("experimental", true).put("language", language).put("title", title);
    }

    static ObjectNode item(String link, String type, String text, boolean required, boolean repeats) {
        return JSON.objectNode().put("linkId", link).put("type", type)
                .put("text", text).put("required", required).put("repeats", repeats);
    }

    static boolean validText(String text) {
        return text != null && !text.isBlank() && text.codePoints().noneMatch(c ->
                (Character.isISOControl(c) && c != '\r' && c != '\n' && c != '\t') || c == 0xfffe || c == 0xffff);
    }

    private ArrayNode items(String parent, String parentSource, int level) {
        var result = JSON.arrayNode();
        for (Ref form : children.getOrDefault(parent, List.of())) {
            visited.add(form.id());
            Ref source = sourceByForm.get(form.id());
            if (source == null) {
                issue(modelId, "binding", "UNBOUND_FORM_ITEM", form.path, true);
                continue;
            }
            if (level > MAX_LEVELS || !source.parent().equals(parentSource) || contextNodes.contains(source.id())) {
                issue(source.id(), "structure", "UNSAFE_ITEM_POSITION", form.path, true);
                continue;
            }
            String type = type(form, source);
            if (type == null) continue;
            String text = label(form.node.path("labels"), source.id(), form.path + "/labels", "labels");
            if (text == null) continue;
            if (source.node.has("labels") && !source.node.path("labels").equals(form.node.path("labels")))
                issue(source.id(), "labels", "CLINICAL_LABELS_METADATA_ONLY", source.path + "/labels", false);
            String link = form.node.path("linkId").asText();
            if (!validText(link) || link.length() > 255 || !link.matches("\\S+( \\S+)*")) {
                issue(source.id(), "linkId", "INVALID_LINK_ID", form.path + "/linkId", true);
                continue;
            }
            boolean required = form.node.path("required").asBoolean();
            boolean repeats = form.node.path("repeats").asBoolean();
            constraints(source, repeats);
            var item = item(link, type, text, required, repeats);
            mappings.add(new Mapping(source.id(), form.id(), link, type));
            if (type.equals("group")) {
                var nested = items(form.id(), source.id(), level + 1);
                if (nested.isEmpty()) {
                    mappings.removeLast();
                    issue(source.id(), "structure", "EMPTY_GROUP", form.path, mandatory(source));
                    continue;
                }
                item.set("item", nested);
            }
            result.add(item);
        }
        return result;
    }

    private String type(Ref form, Ref source) {
        String rm = source.node.path("rmClass").asText();
        boolean group = GROUPS.contains(rm);
        String type = group ? "group" : ANSWERS.get(rm);
        if (type == null || !(group ? "group" : "question").equals(form.node.path("kind").asText()) ||
                !group && (!type.equals(form.node.path("answerType").asText()) || children.containsKey(form.id()))) {
            issue(source.id(), "type", "UNSUPPORTED_ITEM_TYPE", form.path, true);
            return null;
        }
        for (String field : List.of("options", "initial", "expressionIds", "constructIds", "hidden", "readOnly")) {
            var value = form.node.get(field);
            if (value != null && (!value.isBoolean() || value.asBoolean())) {
                issue(source.id(), field, "UNSUPPORTED_FORM_CONSTRAINT", form.path + "/" + field, true);
                return null;
            }
        }
        for (String field : List.of("help", "instructions", "controls", "definition", "concepts")) {
            if (form.node.has(field)) issue(source.id(), field, "FORM_METADATA_ONLY", form.path + "/" + field, false);
        }
        for (var id : source.node.path("constructIds")) {
            if (unsupportedConstructs.contains(id.asText())) {
                issue(source.id(), "constructIds", "UNSUPPORTED_CLINICAL_CONSTRAINT", source.path + "/constructIds", true);
                return null;
            }
        }
        for (String field : List.of("typeAlternatives", "choiceGroup", "values", "expressionIds",
                "slotIds", "specializesId", "range", "precision", "pattern")) {
            if (source.node.has(field)) {
                issue(source.id(), field, "UNSUPPORTED_CLINICAL_CONSTRAINT", source.path + "/" + field, true);
                return null;
            }
        }
        if (type.equals("quantity") != source.node.has("quantity")) {
            issue(source.id(), "quantity", "INCONSISTENT_QUANTITY", source.path, true);
            return null;
        }
        if (source.node.path("semantics").path("status").asText().equals("rejected")) {
            issue(source.id(), "semantics", "REJECTED_SEMANTICS", source.path + "/semantics", true);
            return null;
        }
        if (source.node.path("occurrences").path("max").asInt(-1) == 0 ||
                source.node.path("existence").path("max").asInt(-1) == 0 ||
                source.node.path("cardinality").path("max").asInt(-1) == 0) {
            issue(source.id(), "structure", "PROHIBITED_NODE", source.path, true);
            return null;
        }
        return type;
    }

    private void constraints(Ref source, boolean repeats) {
        var n = source.node;
        boolean required = mandatory(source);
        for (String field : List.of("existence", "cardinality", "nullPolicy", "nullFlavours")) {
            if (n.has(field)) issue(source.id(), field, "CLINICAL_CONSTRAINT_NOT_EXPORTED", source.path + "/" + field, required);
        }
        if (n.has("quantity")) issue(source.id(), "quantity", "QUANTITY_CONSTRAINTS_NOT_EXPORTED",
                source.path + "/quantity", required);
        if ("DV_COUNT".equals(n.path("rmClass").asText())) issue(source.id(), "rmClass",
                "COUNT_DOMAIN_NARROWER", source.path + "/rmClass", required);
        if (n.path("semantics").size() > 1) issue(source.id(), "semantics", "SEMANTICS_METADATA_ONLY",
                source.path + "/semantics", required);
        if (n.has("occurrences")) {
            var bounds = n.get("occurrences");
            var max = bounds.get("max");
            if (bounds.path("min").asInt() > 1 || max.asInt() > 1)
                issue(source.id(), "occurrences", "FINITE_OCCURRENCES_NOT_EXPORTED", source.path + "/occurrences", required);
            else if (repeats != max.isNull())
                issue(source.id(), "occurrences", "REPEAT_MISMATCH", source.path + "/occurrences", required);
        }
    }
}
