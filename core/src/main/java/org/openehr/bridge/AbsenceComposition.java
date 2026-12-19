package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;

import static org.openehr.bridge.AbsenceTree.ROOT;
import static org.openehr.bridge.ScopedManifest.require;

/**
 * Closed RM 1.1.0 JSON for synthetic Boolean review. The caller validates the execution
 * context, occurrence counts and marker selections against the pinned mapping.
 */
final class AbsenceComposition {
    private static final String TREE = "/content/0/data";
    private final ObjectNode header;
    private final AbsenceTree terms;
    private int remaining = AbsenceTree.MAX_ITEMS;

    private AbsenceComposition(JsonNode facts, ObjectNode execution) {
        try { terms = new AbsenceTree(facts); }
        catch (IllegalArgumentException ex) { throw new IllegalArgumentException("ABSENCE_COMPOSITION_OPT"); }
        String language = field(facts, "language");
        require(execution != null && language.equals(execution.path("language").textValue())
                && "1.1.0".equals(execution.path("rmVersion").textValue()), "ABSENCE_COMPOSITION_CONTEXT");
        // ScopedOpt.read verifies these two fixed labels against the EVALUATION dictionary.
        String entry = switch (language) {
            case "en" -> "Evaluation";
            case "nb", "nn" -> "Vurdering";
            default -> throw new IllegalArgumentException("ABSENCE_COMPOSITION_OPT");
        };
        var names = new CompositionData.Header(field(facts, "title"), field(facts, "compositionId"),
                field(facts, "templateId"), entry, field(facts, "evaluationId"), ROOT.label(), ROOT.code());
        try { header = CompositionData.header(names, execution); }
        catch (IllegalArgumentException ex) { throw new IllegalArgumentException("ABSENCE_COMPOSITION_CONTEXT"); }
    }

    private static String field(JsonNode facts, String key) {
        String value = facts.path(key).textValue();
        require(value != null && !value.isBlank(), "ABSENCE_COMPOSITION_OPT");
        return value;
    }

    static ObjectNode write(JsonNode facts, ObjectNode execution, JsonNode rows) {
        var codec = new AbsenceComposition(facts, execution);
        var tree = (ObjectNode) codec.header.at(TREE);
        tree.set("items", codec.convert(rows, ROOT, 1, true));
        require(Conversions.compact(codec.header).length <= AbsenceTree.LIMIT, "ABSENCE_COMPOSITION_LIMIT");
        return codec.header;
    }

    static ArrayNode read(byte[] raw, JsonNode facts, ObjectNode execution) {
        require(raw != null && raw.length <= AbsenceTree.LIMIT, "ABSENCE_COMPOSITION_LIMIT");
        JsonNode source;
        // A syntactically valid decimal is still the wrong kind of answer. Let the typed
        // check reject it as a clinical type mismatch instead of reporting malformed JSON.
        try { source = JsonIO.parseDefinition(raw); }
        catch (IllegalArgumentException ex) { throw new IllegalArgumentException("ABSENCE_COMPOSITION_JSON"); }
        var codec = new AbsenceComposition(facts, execution);
        // Compare every field outside the items array, including the single entry and its subject.
        var items = source.at(TREE).path("items");
        ((ObjectNode) codec.header.at(TREE)).set("items", items);
        require(codec.header.equals(source), "ABSENCE_COMPOSITION_HEADER");
        return codec.convert(items, ROOT, 1, false);
    }

    private ArrayNode convert(JsonNode rows, AbsenceTree.Term parent, int depth, boolean writing) {
        require(rows != null && rows.isArray() && !rows.isEmpty(), "ABSENCE_COMPOSITION_ITEMS");
        require(depth <= AbsenceTree.MAX_DEPTH && rows.size() <= remaining, "ABSENCE_COMPOSITION_LIMIT");
        remaining -= rows.size();
        var result = JsonIO.MAPPER.createArrayNode();
        int previous = -1;
        for (var row : rows) {
            var term = writing ? terms.byKey(row.path("key").textValue())
                    : terms.byCode(row.path("archetype_node_id").textValue());
            require(term != null && term.parent().equals(parent.key()), "ABSENCE_COMPOSITION_NODE");
            require(term.order() >= previous, "ABSENCE_COMPOSITION_ORDER");
            previous = term.order();
            boolean group = term.type().equals("CLUSTER");
            var item = CompositionData.named(term.type(), term.label(), term.code());
            ObjectNode output;
            if (writing) {
                require(row.size() == 2, "ABSENCE_COMPOSITION_ITEM");
                result.add(item);
                output = item;
            } else {
                String field = group ? "items" : "value";
                item.set(field, row.path(field));
                require(item.equals(row), "ABSENCE_COMPOSITION_ITEM");
                output = result.addObject().put("key", term.key());
            }
            if (group) {
                var children = convert(row.path(writing ? "children" : "items"), term, depth + 1, writing);
                output.set(writing ? "items" : "children", children);
            } else if (writing) {
                require(row.path("answer").isBoolean(), "ABSENCE_COMPOSITION_BOOLEAN");
                output.putObject("value").put("_type", "DV_BOOLEAN").set("value", row.get("answer"));
            } else {
                var value = row.path("value");
                require(value.size() == 2 && "DV_BOOLEAN".equals(value.path("_type").textValue())
                        && value.path("value").isBoolean(), "ABSENCE_COMPOSITION_BOOLEAN");
                output.set("answer", value.get("value"));
            }
        }
        return result;
    }
}
