package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import java.math.BigDecimal;
import java.util.List;

/** Validate shape at each occurrence, then derive exact pointers in both ordered wire models. */
final class AnswerLedger {
    final ArrayNode trace = JsonIO.MAPPER.createArrayNode();
    int groups, answers, missingOptional;

    AnswerLedger(DataPlan plan, ArrayNode rows) {
        walk(plan.items(), rows, "", "/content/0/data");
        require(answers != 0, "EMPTY_RESPONSE");
    }

    private static void require(boolean condition, String code) {
        if (!condition) throw new IllegalArgumentException(code);
    }

    private void walk(List<DataPlan.Item> definitions, JsonNode rows, String qParent, String rmParent) {
        require(rows.isArray() && !rows.isEmpty(), "EMPTY_GROUP");
        int qIndex = 0, rmIndex = 0;
        for (var item : definitions) {
            int seen = 0;
            boolean group = "group".equals(item.type());
            while (qIndex < rows.size() && item.linkId().equals(rows.get(qIndex).path("linkId").textValue())) {
                var row = rows.get(qIndex);
                String q = qParent + "/item/" + qIndex++;
                require(++seen <= 100 && (seen == 1 || group && item.repeats()), "INVALID_REPETITION");
                if (group) {
                    var rm = rmParent + "/items/" + rmIndex++;
                    add(item, q, rm, seen - 1);
                    groups++;
                    walk(item.children(), row.path("items"), q, rm);
                } else {
                    var values = row.path("values");
                    require(values.isArray() && !values.isEmpty() && values.size() <= 100
                            && (item.repeats() || values.size() == 1), "ANSWER_CARDINALITY");
                    int answerIndex = 0;
                    for (var value : values) {
                        checkValue(item, value);
                        add(item, q + "/answer/" + answerIndex, rmParent + "/items/" + rmIndex++ + "/value", answerIndex);
                        answers++;
                        answerIndex++;
                    }
                }
            }
            if (seen == 0) {
                require(!item.required(), "REQUIRED_ITEM_OR_ORDER");
                missingOptional++;
            }
        }
        require(qIndex == rows.size(), "UNMAPPED_OR_OUT_OF_ORDER");
    }

    private void add(DataPlan.Item item, String q, String rm, int occurrence) {
        require(trace.size() < 256, "INSTANCE_LIMIT");
        trace.addObject().put("linkId", item.linkId()).put("type", item.type()).put("occurrence", occurrence)
                .put("path", item.path()).put("responsePointer", q).put("compositionPointer", rm);
    }

    /** Local answer policy for the fixed synthetic agreements. Never strip or normalize clinical text. */
    static boolean validAnswerText(String text, int limit, boolean singleLine) {
        if (text == null || text.length() > limit || !FhirR4Exporter.validText(text)) return false;
        boolean content = false;
        for (int offset = 0; offset < text.length();) {
            int c = text.codePointAt(offset);
            offset += Character.charCount(c);
            int type = Character.getType(c);
            if (type == Character.FORMAT || c == '\r') return false;
            if (singleLine && (Character.isISOControl(c) || type == Character.LINE_SEPARATOR
                    || type == Character.PARAGRAPH_SEPARATOR)) return false;
            // Combining marks can extend visible text. Neither they nor blank fillers supply an answer alone.
            if (Character.isSpaceChar(c) || Character.isWhitespace(c)
                    || type == Character.NON_SPACING_MARK || type == Character.COMBINING_SPACING_MARK
                    || type == Character.ENCLOSING_MARK || c == 0x115f || c == 0x1160
                    || c == 0x2800 || c == 0x3164 || c == 0xffa0) continue;
            content = true;
        }
        return content;
    }

    private static void checkValue(DataPlan.Item item, JsonNode value) {
        switch (item.type()) {
            case "boolean" -> require(value.isBoolean(), "BOOLEAN_SHAPE");
            case "integer" -> require(value.isInt() && value.intValue() >= 0, "COUNT_DOMAIN");
            case "string", "text" -> require(validAnswerText(value.textValue(), 4096, false), "TEXT_DOMAIN");
            case "quantity" -> {
                String digits = value.path("magnitude").textValue();
                require(item.unit().equals(value.path("unit").textValue()) && digits != null
                        && digits.matches("(0|[1-9][0-9]{0,11})(\\.[0-9]{1,4})?"), "QUANTITY_DOMAIN");
                BigDecimal number = new BigDecimal(digits);
                require(number.signum() > 0 && number.precision() <= 12, "HEIGHT_DOMAIN");
            }
            default -> throw new IllegalArgumentException("UNSUPPORTED_DATATYPE");
        }
    }
}
