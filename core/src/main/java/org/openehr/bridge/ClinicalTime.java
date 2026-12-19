package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import java.time.DateTimeException;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.util.List;
import java.util.Map;
import java.util.regex.Pattern;

/** Checks event time without rewriting precision, offsets or interval boundaries. */
final class ClinicalTime {
    private ClinicalTime() {}

    private static final String DAY = "[0-9]{4}-[0-9]{2}-[0-9]{2}";
    private static final String MINUTE = DAY + "T[0-9]{2}:[0-9]{2}";
    private static final String SECOND = MINUTE + ":[0-9]{2}";
    private static final String OFFSET = "(Z|[+-][0-9]{2}:[0-9]{2})";
    private static final Map<String,Pattern> FORMATS = Map.of(
            "day", Pattern.compile(DAY),
            "minute", Pattern.compile(MINUTE + OFFSET),
            "second", Pattern.compile(SECOND + OFFSET),
            "millisecond", Pattern.compile(SECOND + "[.][0-9]{3}" + OFFSET));

    static void definition(JsonNode rule, String path, List<Bridge.Diagnostic> errors) {
        String precision = rule == null ? "" : rule.path("precision").asText();
        boolean shape = rule != null && rule.isObject() && rule.has("zone") && switch (rule.path("kind").asText()) {
            case "point" -> rule.size() == 3;
            case "interval" -> rule.size() == 5 && rule.path("startInclusive").isBoolean()
                    && rule.path("endInclusive").isBoolean();
            default -> false;
        };
        if (!shape || !FORMATS.containsKey(precision)) {
            errors.add(new Bridge.Diagnostic("INVALID_TIME_RULE", path));
        } else {
            String zone = precision.equals("day") ? "none" : "offset";
            if (!zone.equals(rule.get("zone").textValue()))
                errors.add(new Bridge.Diagnostic("TIME_ZONE_MISMATCH", path + "/zone"));
        }
    }

    static void check(JsonNode rule, JsonNode time, String path, List<Bridge.Diagnostic> errors) {
        int before = errors.size();
        definition(rule, path, errors);
        if (errors.size() != before) return;
        boolean point = rule.get("kind").textValue().equals("point");
        boolean shape = time != null && time.isObject() && (point
                ? time.size() == 1 && time.has("at")
                : time.size() == 2 && time.has("start") && time.has("end"));
        if (!shape) {
            errors.add(new Bridge.Diagnostic("TIME_SHAPE_MISMATCH", path));
            return;
        }
        String precision = rule.get("precision").textValue();
        if (point) {
            read(time.get("at"), precision, path + "/at", errors);
            return;
        }
        Long start = read(time.get("start"), precision, path + "/start", errors);
        Long end = read(time.get("end"), precision, path + "/end", errors);
        if (start != null && end != null && end <= start)
            errors.add(new Bridge.Diagnostic("NON_POSITIVE_INTERVAL", path));
    }

    /** Both times have passed check with matching precision and zone, and the outer rule is an interval. */
    static void contained(JsonNode outerRule, JsonNode outerTime, JsonNode innerRule, JsonNode innerTime,
                          String path, List<Bridge.Diagnostic> errors) {
        String precision = outerRule.get("precision").textValue();
        Long lower = read(outerTime.get("start"), precision, path, errors);
        Long upper = read(outerTime.get("end"), precision, path, errors);
        boolean point = innerRule.get("kind").textValue().equals("point");
        Long start = read(innerTime.get(point ? "at" : "start"), precision, path, errors);
        Long end = point ? start : read(innerTime.get("end"), precision, path, errors);
        if (lower == null || upper == null || start == null || end == null) return;

        // A point includes its instant. An interval may leave a shared boundary open.
        boolean includesStart = point || innerRule.get("startInclusive").booleanValue();
        boolean includesEnd = point || innerRule.get("endInclusive").booleanValue();
        boolean outsideStart = start < lower || start.equals(lower) && includesStart
                && !outerRule.get("startInclusive").booleanValue();
        boolean outsideEnd = end > upper || end.equals(upper) && includesEnd
                && !outerRule.get("endInclusive").booleanValue();
        if (outsideStart || outsideEnd)
            errors.add(new Bridge.Diagnostic("OUTSIDE_PARENT_TIME", path));
    }

    // Compare only at matching precision. A day never acquires a time of day or a zone.
    private static Long read(JsonNode value, String precision, String path, List<Bridge.Diagnostic> errors) {
        String text = value.textValue();
        if (text != null && FORMATS.get(precision).matcher(text).matches()
                && !text.startsWith("0000") && !text.endsWith("-00:00")) {
            try {
                if (precision.equals("day")) return LocalDate.parse(text).toEpochDay();
                var time = OffsetDateTime.parse(text);
                if (Math.abs(time.getOffset().getTotalSeconds()) <= 14 * 3600)
                    return time.toInstant().toEpochMilli();
            } catch (DateTimeException ignored) {
                // Parser messages may include the input. Only report the location.
            }
        }
        errors.add(new Bridge.Diagnostic("INVALID_EVENT_TIME", path));
        return null;
    }
}
