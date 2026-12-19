package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.math.BigDecimal;
import java.util.List;

/** Closed RM 1.1.0 JSON profile. The caller validates the plan, context and answer constraints. */
final class CompositionData {
    private static final String ITEMS = "/content/0/data/items";

    private CompositionData() {}

    static ArrayNode read(DataPlan plan, ObjectNode context, ObjectNode source) {
        if (source == null) throw new IllegalArgumentException("COMPOSITION_SHAPE");
        var answers = readItems(plan.items(), source.at(ITEMS));
        // Reconstruct every field, including the complete header, type discriminators and names.
        // A decimal node and an integer token may both represent 1, but 1.0 has a different scale.
        var expected = write(plan, context, answers);
        if (!expected.equals(CompositionData::compare, source))
            throw new IllegalArgumentException("COMPOSITION_MISMATCH");
        return answers;
    }

    private static int compare(JsonNode left, JsonNode right) {
        if (left.isNumber() && right.isNumber())
            return left.decimalValue().equals(right.decimalValue()) ? 0 : 1;
        return left.equals(right) ? 0 : 1;
    }

    static ObjectNode write(DataPlan plan, ObjectNode context, ArrayNode answers) {
        var result = header(plan, context);
        writeItems(plan.items(), answers, (ArrayNode) result.at(ITEMS));
        return result;
    }

    /** Shared with the FLAT adapter. Only a populated tree represents a completed instance. */
    static ObjectNode header(DataPlan plan, ObjectNode context) {
        return header(new Header(plan.title(), plan.compositionId(), plan.templateId(),
                plan.entryLabel(), plan.entryId(), plan.treeLabel(), plan.treeId()), context);
    }

    /** Names and identifiers supplied by the validated definition for either JSON profile. */
    record Header(String title, String compositionId, String templateId, String entryLabel,
                  String entryId, String treeLabel, String treeId) {}

    static ObjectNode header(Header plan, ObjectNode context) {
        String version = text(context, "rmVersion");
        String language = text(context, "language");
        var composition = named("COMPOSITION", plan.title(), plan.compositionId());
        composition.set("archetype_details", details(plan.compositionId(), plan.templateId(), version));
        composition.set("language", code("ISO_639-1", language));
        composition.set("territory", code("ISO_3166-1", text(context, "territory")));
        composition.set("category", coded(text(context, "category"), text(context, "categoryCode")));
        composition.set("composer", typed("PARTY_IDENTIFIED").put("name", text(context, "composerName")));
        var event = typed("EVENT_CONTEXT");
        event.set("start_time", typed("DV_DATE_TIME").put("value", text(context, "startTime")));
        event.set("setting", coded(text(context, "setting"), text(context, "settingCode")));
        composition.set("context", event);

        var entry = named("EVALUATION", plan.entryLabel(), plan.entryId());
        entry.set("archetype_details", details(plan.entryId(), null, version));
        entry.set("language", code("ISO_639-1", language));
        entry.set("encoding", code("IANA_character-sets", text(context, "encoding")));
        entry.set("subject", typed(text(context, "subjectRole")));
        var tree = named("ITEM_TREE", plan.treeLabel(), plan.treeId());
        tree.putArray("items");
        entry.set("data", tree);
        composition.putArray("content").add(entry);
        return composition;
    }

    private static ObjectNode typed(String type) {
        return JsonIO.MAPPER.createObjectNode().put("_type", type);
    }

    static ObjectNode named(String type, String label, String nodeId) {
        var node = typed(type);
        node.set("name", typed("DV_TEXT").put("value", label));
        return node.put("archetype_node_id", nodeId);
    }

    private static ObjectNode details(String archetypeId, String templateId, String version) {
        var details = typed("ARCHETYPED");
        details.set("archetype_id", typed("ARCHETYPE_ID").put("value", archetypeId));
        if (templateId != null) details.set("template_id", typed("TEMPLATE_ID").put("value", templateId));
        return details.put("rm_version", version);
    }

    private static ObjectNode code(String terminology, String code) {
        var phrase = typed("CODE_PHRASE");
        phrase.set("terminology_id", typed("TERMINOLOGY_ID").put("value", terminology));
        return phrase.put("code_string", code);
    }

    private static ObjectNode coded(String label, String code) {
        return typed("DV_CODED_TEXT").put("value", label).set("defining_code", code("openehr", code));
    }

    private static ArrayNode readItems(List<DataPlan.Item> siblings, JsonNode items) {
        var answers = JsonIO.MAPPER.createArrayNode();
        int previous = -1;
        ArrayNode values = null;
        for (var node : nonempty(items)) {
            String id = text(node, "archetype_node_id");
            // Advance only within this parent's plan. A closed row cannot be reopened later.
            int index = Math.max(previous, 0);
            while (index < siblings.size() && !siblings.get(index).nodeId().equals(id)) index++;
            if (index == siblings.size()) throw new IllegalArgumentException("COMPOSITION_NODE_ORDER_OR_ID");
            var item = siblings.get(index);
            if (!item.label().equals(node.at("/name/value").textValue()))
                throw new IllegalArgumentException("COMPOSITION_NAME");
            boolean repeated = index == previous;
            if (repeated && !item.repeats()) throw new IllegalArgumentException("COMPOSITION_REPEAT");
            if (item.type().equals("group")) {
                answers.addObject().put("linkId", item.linkId())
                        .set("items", readItems(item.children(), node.path("items")));
            } else {
                // Only adjacent ELEMENTs in this occurrence of the parent share a question row.
                if (!repeated) values = answers.addObject().put("linkId", item.linkId()).putArray("values");
                values.add(readValue(item, node.path("value")));
            }
            previous = index;
        }
        return answers;
    }

    private static JsonNode readValue(DataPlan.Item item, JsonNode value) {
        if (!item.type().equals("quantity"))
            return value.path(item.type().equals("integer") ? "magnitude" : "value");
        var magnitude = value.path("magnitude");
        if (!(magnitude.isBigDecimal() || magnitude.isIntegralNumber())
                || !item.unit().equals(value.path("units").textValue()))
            throw new IllegalArgumentException("COMPOSITION_QUANTITY");
        var decimal = magnitude.decimalValue();
        if (decimal.precision() > 12 || decimal.scale() < 0 || decimal.scale() > 4
                || !value.path("precision").isInt() || value.get("precision").intValue() != decimal.scale())
            throw new IllegalArgumentException("COMPOSITION_PRECISION");
        return JsonIO.MAPPER.createObjectNode().put("magnitude", decimal.toPlainString()).put("unit", item.unit());
    }

    private static void writeItems(List<DataPlan.Item> siblings, JsonNode answers, ArrayNode items) {
        for (var answer : nonempty(answers)) {
            String linkId = text(answer, "linkId");
            var item = siblings.stream().filter(i -> i.linkId().equals(linkId)).findFirst()
                    .orElseThrow(() -> new IllegalArgumentException("COMPOSITION_LINK_ID"));
            if (answer.size() != 2) throw new IllegalArgumentException("COMPOSITION_SHAPE");
            if (item.type().equals("group")) {
                var cluster = named("CLUSTER", item.label(), item.nodeId());
                writeItems(item.children(), answer.path("items"), cluster.putArray("items"));
                items.add(cluster);
            } else {
                for (var value : nonempty(answer.path("values"))) {
                    var element = named("ELEMENT", item.label(), item.nodeId());
                    element.set("value", writeValue(item, value));
                    items.add(element);
                }
            }
        }
    }

    private static ObjectNode writeValue(DataPlan.Item item, JsonNode value) {
        return switch (item.type()) {
            case "boolean" -> {
                if (!value.isBoolean()) throw new IllegalArgumentException("COMPOSITION_BOOLEAN");
                yield typed("DV_BOOLEAN").set("value", value);
            }
            case "integer" -> {
                if (!value.isInt() || value.intValue() < 0) throw new IllegalArgumentException("COMPOSITION_COUNT");
                yield typed("DV_COUNT").set("magnitude", value);
            }
            case "string", "text" -> {
                if (!value.isTextual() || value.textValue().isBlank())
                    throw new IllegalArgumentException("COMPOSITION_TEXT");
                yield typed("DV_TEXT").set("value", value);
            }
            case "quantity" -> {
                String number = text(value, "magnitude");
                if (value.size() != 2 || !item.unit().equals(text(value, "unit"))
                        || !number.matches("-?(0|[1-9][0-9]{0,11})(\\.[0-9]{1,4})?"))
                    throw new IllegalArgumentException("COMPOSITION_QUANTITY");
                var magnitude = new BigDecimal(number);
                if (magnitude.precision() > 12 || !number.equals(magnitude.toPlainString()))
                    throw new IllegalArgumentException("COMPOSITION_QUANTITY");
                yield typed("DV_QUANTITY").put("magnitude", magnitude).put("units", item.unit())
                        .put("precision", magnitude.scale());
            }
            default -> throw new IllegalArgumentException("COMPOSITION_TYPE");
        };
    }

    private static String text(JsonNode node, String key) {
        String value = node.path(key).textValue();
        if (value == null || value.isBlank()) throw new IllegalArgumentException("COMPOSITION_FIELD");
        return value;
    }

    private static JsonNode nonempty(JsonNode rows) {
        if (!rows.isArray() || rows.isEmpty()) throw new IllegalArgumentException("COMPOSITION_SHAPE");
        return rows;
    }
}
