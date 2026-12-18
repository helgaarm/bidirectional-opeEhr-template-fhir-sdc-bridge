package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.math.BigDecimal;
import java.util.List;

/** Closed subset of completed FHIR R4 responses. The common plan checks order and cardinality. */
final class ResponseData {
    private static final String UCUM = "http://unitsofmeasure.org";

    private ResponseData() {}

    static ArrayNode read(DataPlan plan, ObjectNode context, ObjectNode source) {
        var expected = header(plan, context);
        if (source == null || !source.has("item") || source.size() != expected.size() + 1)
            throw new IllegalArgumentException("QR_SHAPE");
        for (var field : expected.properties()) {
            if (!field.getValue().equals(source.get(field.getKey())))
                throw new IllegalArgumentException("QR_CONTEXT");
        }
        return readItems(plan.items(), source.get("item"));
    }

    static ObjectNode write(DataPlan plan, ObjectNode context, ArrayNode answers) {
        var response = header(plan, context);
        response.set("item", writeItems(plan.items(), answers));
        return response;
    }

    private static ObjectNode header(DataPlan plan, ObjectNode context) {
        if (context == null || !"completed".equals(context.path("status").textValue())
                || !context.path("subject").isTextual() || !context.path("authored").isTextual())
            throw new IllegalArgumentException("QR_CONTEXT");
        var response = JsonIO.MAPPER.createObjectNode().put("resourceType", "QuestionnaireResponse")
                .put("questionnaire", plan.questionnaire()).put("status", "completed");
        response.putObject("subject").put("reference", context.get("subject").textValue());
        return response.put("authored", context.get("authored").textValue());
    }

    private static ArrayNode readItems(List<DataPlan.Item> siblings, JsonNode rows) {
        var answers = JsonIO.MAPPER.createArrayNode();
        for (var row : nonempty(rows)) {
            var item = resolve(siblings, row);
            boolean group = item.type().equals("group");
            String field = group ? "item" : "answer";
            if (row.has("text")) {
                exact(row, "linkId", field, "text");
                if (!item.label().equals(row.get("text").textValue()))
                    throw new IllegalArgumentException("QR_TEXT");
            } else {
                exact(row, "linkId", field);
            }
            var answer = answers.addObject().put("linkId", item.linkId());
            if (group) {
                answer.set("items", readItems(item.children(), row.get("item")));
            } else {
                var values = answer.putArray("values");
                String key = valueKey(item);
                for (var entry : nonempty(row.get("answer"))) {
                    exact(entry, key);
                    var value = entry.get(key);
                    values.add(item.type().equals("quantity") ? readQuantity(item, value) : primitive(item, value));
                }
            }
        }
        return answers;
    }

    private static ArrayNode writeItems(List<DataPlan.Item> siblings, JsonNode answers) {
        var rows = JsonIO.MAPPER.createArrayNode();
        for (var answer : nonempty(answers)) {
            var item = resolve(siblings, answer);
            var row = rows.addObject().put("linkId", item.linkId());
            if (item.type().equals("group")) {
                exact(answer, "linkId", "items");
                row.set("item", writeItems(item.children(), answer.get("items")));
            } else {
                exact(answer, "linkId", "values");
                var entries = row.putArray("answer");
                String key = valueKey(item);
                for (var value : nonempty(answer.get("values"))) {
                    entries.addObject().set(key, item.type().equals("quantity")
                            ? writeQuantity(item, value) : primitive(item, value));
                }
            }
        }
        return rows;
    }

    private static DataPlan.Item resolve(List<DataPlan.Item> siblings, JsonNode row) {
        String id = row.path("linkId").textValue();
        for (var item : siblings) if (item.linkId().equals(id)) return item;
        throw new IllegalArgumentException("QR_LINK_ID");
    }

    private static String valueKey(DataPlan.Item item) {
        return switch (item.type()) {
            case "boolean" -> "valueBoolean";
            case "integer" -> "valueInteger";
            case "string", "text" -> "valueString";
            case "quantity" -> "valueQuantity";
            default -> throw new IllegalArgumentException("QR_TYPE");
        };
    }

    private static JsonNode primitive(DataPlan.Item item, JsonNode value) {
        boolean matches = switch (item.type()) {
            case "boolean" -> value.isBoolean();
            case "integer" -> value.isIntegralNumber() && value.canConvertToInt();
            case "string", "text" -> value.isTextual() && !value.textValue().isBlank();
            default -> false;
        };
        if (!matches) throw new IllegalArgumentException("QR_VALUE");
        return value;
    }

    private static ObjectNode readQuantity(DataPlan.Item item, JsonNode quantity) {
        exact(quantity, "value", "unit", "system", "code");
        var value = quantity.get("value");
        if (!(value.isIntegralNumber() || value.isBigDecimal())
                || !UCUM.equals(quantity.get("system").textValue())
                || !item.unit().equals(quantity.get("unit").textValue())
                || !item.unit().equals(quantity.get("code").textValue()))
            throw new IllegalArgumentException("QR_QUANTITY");
        var magnitude = decimal(value.decimalValue());
        return JsonIO.MAPPER.createObjectNode().put("magnitude", magnitude.toPlainString()).put("unit", item.unit());
    }

    private static ObjectNode writeQuantity(DataPlan.Item item, JsonNode value) {
        exact(value, "magnitude", "unit");
        String text = value.get("magnitude").textValue();
        if (!item.unit().equals(value.get("unit").textValue()) || text == null
                || !text.matches("-?(0|[1-9][0-9]{0,11})(\\.[0-9]{1,4})?"))
            throw new IllegalArgumentException("QR_QUANTITY");
        var magnitude = decimal(new BigDecimal(text));
        if (!magnitude.toPlainString().equals(text)) throw new IllegalArgumentException("QR_QUANTITY");
        return JsonIO.MAPPER.createObjectNode().put("value", magnitude).put("unit", item.unit())
                .put("system", UCUM).put("code", item.unit());
    }

    private static BigDecimal decimal(BigDecimal number) {
        if (number.precision() > 12 || number.scale() < 0 || number.scale() > 4)
            throw new IllegalArgumentException("QR_QUANTITY");
        return number;
    }

    private static JsonNode nonempty(JsonNode array) {
        if (array == null || !array.isArray() || array.isEmpty()) throw new IllegalArgumentException("QR_SHAPE");
        return array;
    }

    private static void exact(JsonNode value, String... fields) {
        if (!value.isObject() || value.size() != fields.length) throw new IllegalArgumentException("QR_SHAPE");
        for (String field : fields) if (!value.hasNonNull(field)) throw new IllegalArgumentException("QR_SHAPE");
    }
}
