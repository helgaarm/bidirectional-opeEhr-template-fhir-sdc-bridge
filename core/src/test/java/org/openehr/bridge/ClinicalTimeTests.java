package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.util.ArrayList;
import java.util.List;
import org.openehr.bridge.Bridge.Diagnostic;

/** Synthetic checks for the neutral event-time rules and their samples. */
public final class ClinicalTimeTests {
    private static final String PATH = "/effective";
    private static final Diagnostic RULE = new Diagnostic("INVALID_TIME_RULE", PATH);
    private static final Diagnostic ZONE = new Diagnostic("TIME_ZONE_MISMATCH", PATH + "/zone");
    private static final Diagnostic SHAPE = new Diagnostic("TIME_SHAPE_MISMATCH", PATH);
    private static final Diagnostic AT = new Diagnostic("INVALID_EVENT_TIME", PATH + "/at");
    private static final Diagnostic START = new Diagnostic("INVALID_EVENT_TIME", PATH + "/start");
    private static final Diagnostic END = new Diagnostic("INVALID_EVENT_TIME", PATH + "/end");
    private static final Diagnostic ORDER = new Diagnostic("NON_POSITIVE_INTERVAL", PATH);
    private static int checks;

    private static ObjectNode point(String precision) {
        return JsonIO.MAPPER.createObjectNode().put("kind", "point").put("precision", precision)
                .put("zone", precision.equals("day") ? "none" : "offset");
    }

    private static ObjectNode interval(String precision) {
        return point(precision).put("kind", "interval").put("startInclusive", true).put("endInclusive", false);
    }

    private static ObjectNode at(String value) {
        return JsonIO.MAPPER.createObjectNode().put("at", value);
    }

    private static ObjectNode span(String start, String end) {
        return JsonIO.MAPPER.createObjectNode().put("start", start).put("end", end);
    }

    private static void expect(JsonNode rule, JsonNode sample, Diagnostic... expected) {
        var original = rule.deepCopy();
        var value = sample == null ? null : sample.deepCopy();
        var errors = new ArrayList<Diagnostic>();
        if (sample == null) ClinicalTime.definition(rule, PATH, errors);
        else ClinicalTime.check(rule, sample, PATH, errors);
        if (!errors.equals(List.of(expected)) || !rule.equals(original) || sample != null && !sample.equals(value))
            throw new AssertionError("Failed event time check " + (checks + 1));
        checks++;
    }

    public static void main(String[] args) {
        rulesAndShapes();
        points();
        intervals();
        containment();
        System.out.println("Clinical time checks passed " + checks);
    }

    private static void rulesAndShapes() {
        for (String precision : List.of("day", "minute", "second", "millisecond")) {
            expect(point(precision), null);
            expect(interval(precision), null);
            String wrong = precision.equals("day") ? "offset" : "none";
            expect(point(precision).put("zone", wrong), null, ZONE);
            expect(interval(precision).put("zone", wrong), null, ZONE);
        }
        expect(point("year"), null, RULE);
        expect(JsonIO.MAPPER.createObjectNode().put("kind", "point").put("precision", "day"), null, RULE);
        expect(JsonIO.MAPPER.createObjectNode().put("kind", "point").put("zone", "none"), null, RULE);
        expect(point("day").put("kind", "recordedAt"), null, RULE);
        expect(point("day").put("recordedAt", "synthetic"), null, RULE);
        expect(point("day").put("startInclusive", true), null, RULE);
        expect(point("day").put("kind", "interval").put("endInclusive", true), null, RULE);
        expect(interval("day").put("endInclusive", "false"), null, RULE);
        expect(interval("day").putNull("startInclusive"), null, RULE);
        expect(interval("day").put("recordedAt", "synthetic"), null, RULE);
        expect(point("day").put("zone", "offset"), at("2024-01-01"), ZONE);

        var day = point("day");
        var days = interval("day");
        var bounds = span("2024-01-01", "2024-01-02");
        expect(day, bounds, SHAPE);
        expect(days, at("2024-01-01"), SHAPE);
        expect(day, JsonIO.MAPPER.createObjectNode(), SHAPE);
        expect(day, JsonIO.MAPPER.createObjectNode().put("recordedAt", "2024-01-01"), SHAPE);
        expect(day, at("2024-01-01").put("recordedAt", "2024-01-01"), SHAPE);
        expect(days, bounds.deepCopy().put("at", "2024-01-01"), SHAPE);
        expect(days, bounds.deepCopy().put("endInclusive", true), SHAPE);
        expect(days, bounds.deepCopy().put("recordedAt", "2024-01-02"), SHAPE);
        expect(days, JsonIO.MAPPER.createObjectNode().put("start", "2024-01-01"), SHAPE);
        expect(days, at("2024-01-01").put("end", "2024-01-02"), SHAPE);
        expect(day, JsonIO.MAPPER.nullNode(), SHAPE);
        expect(day, at(null), AT);
        expect(day, JsonIO.MAPPER.createObjectNode().put("at", 0), AT);
    }

    private static void points() {
        for (String value : List.of("0001-01-01", "2000-02-29", "9999-12-31"))
            expect(point("day"), at(value));
        for (String value : List.of("0000-01-01", "+10000-01-01", "-0001-01-01", "1900-02-29",
                "2025-02-29", "2024-04-31", "2024-00-01", "2024-01-00", "2024-1-1", "2024-02",
                "2024-02-29Z", "2024-02-29T00:00Z", " 2024-02-29", "2024-02-29\n", "２０２４-02-29"))
            expect(point("day"), at(value), AT);

        var minute = point("minute");
        expect(minute, at("0001-01-01T00:00+14:00"));
        expect(minute, at("9999-12-31T23:59-14:00"));
        expect(minute, at("2024-02-29T23:59-00:30"));
        expect(minute, at("2024-02-29T23:59+00:00"));
        for (String zone : List.of("", "z", "-00:00", "+14:01", "-14:01", "+18:00", "+00:60", "+02",
                "+0100", "+01:00:00", "+00:00[UTC]", "Z ", "Z\n"))
            expect(minute, at("2024-02-29T23:59" + zone), AT);
        for (String value : List.of("2024-02-29", "2024-02-29t00:00Z", "2024-02-29T00:00:00Z",
                "2024-02-29T24:00Z", "2024-02-29T23:60Z", "2024-02-29T1:00Z", "2023-02-29T10:00Z"))
            expect(minute, at(value), AT);
        var second = point("second");
        expect(second, at("2024-02-29T23:59:59Z"));
        for (String value : List.of("0000-01-01T00:00:00Z", "2016-12-31T23:59:60Z",
                "2024-01-01T01:02Z", "2024-01-01T01:02:03.000Z", "2024-01-01T01:02:03"))
            expect(second, at(value), AT);
        var millis = point("millisecond");
        expect(millis, at("2024-01-01T01:02:03.000+00:00"));
        expect(millis, at("2024-01-01T01:02:03.120Z"));
        for (String fraction : List.of("", ".", ".1", ".01", ".0000", ".123456789", ",120"))
            expect(millis, at("2024-01-01T01:02:03" + fraction + "Z"), AT);
    }

    private static void intervals() {
        for (boolean left : List.of(false, true)) for (boolean right : List.of(false, true)) {
            var days = interval("day").put("startInclusive", left).put("endInclusive", right);
            expect(days, span("2024-02-29", "2024-03-01"));
            expect(days, span("2024-02-29", "2024-02-29"), ORDER);
            expect(days, span("2024-03-01", "2024-02-29"), ORDER);
        }
        var minutes = interval("minute");
        // A reversed wall clock can describe a positive interval across an offset change.
        expect(minutes, span("2024-10-27T02:45+02:00", "2024-10-27T02:15+01:00"));
        expect(minutes, span("2024-10-27T02:15+01:00", "2024-10-27T02:45+02:00"), ORDER);
        expect(minutes, span("2024-01-01T23:00Z", "2024-01-02T00:00+01:00"), ORDER);
        expect(minutes, span("2024-01-01T12:00:00Z", "2024-01-01T12:01Z"), START);
        expect(minutes, span("2024-01-01T12:00Z", "2024-01-01T12:01"), END);
        expect(minutes, span("synthetic-marker", "2024-02-30T12:00Z"), START, END);
        expect(interval("second"), span("2024-12-31T23:59:59Z", "2025-01-01T00:00:00Z"));
        expect(interval("millisecond"), span("2024-01-01T01:00:00.000+01:00", "2024-01-01T00:00:00.001Z"));
        expect(interval("millisecond"), span("2024-01-01T00:00:00.100Z", "2024-01-01T01:00:00.100+01:00"), ORDER);
    }

    private static void nested(JsonNode parentRule, JsonNode parentTime, JsonNode childRule, JsonNode childTime,
                               boolean allowed) {
        String path = "/occurrences/1/context/effective";
        var errors = new ArrayList<Diagnostic>();
        ClinicalTime.check(parentRule, parentTime, "/occurrences/0/context/effective", errors);
        ClinicalTime.check(childRule, childTime, path, errors);
        if (!errors.isEmpty()) throw new AssertionError("Invalid containment fixture " + (checks + 1));
        ClinicalTime.contained(parentRule, parentTime, childRule, childTime, path, errors);
        var expected = allowed ? List.of() : List.of(new Diagnostic("OUTSIDE_PARENT_TIME", path));
        if (!errors.equals(expected)) throw new AssertionError("Failed containment check " + (checks + 1));
        checks++;
    }

    private static void containment() {
        var dates = span("2024-02-27", "2024-03-02");
        var day = point("day");
        for (boolean left : List.of(false, true)) for (boolean right : List.of(false, true)) {
            var parent = interval("day").put("startInclusive", left).put("endInclusive", right);
            nested(parent, dates, day, at("2024-02-27"), left);
            nested(parent, dates, day, at("2024-03-02"), right);
            nested(parent, dates, day, at("2024-02-29"), true);
            nested(parent, dates, day, at("2024-02-26"), false);
            nested(parent, dates, day, at("2024-03-03"), false);

            var open = interval("day").put("startInclusive", false);
            var closed = interval("day").put("endInclusive", true);
            nested(parent, dates, open, dates, true);
            nested(parent, dates, interval("day"), dates, left);
            nested(parent, dates, open.deepCopy().put("endInclusive", true), dates, right);
            nested(parent, dates, closed, dates, left && right);
            nested(parent, dates, closed, span("2024-02-28", "2024-03-01"), true);
            nested(parent, dates, open, span("2024-02-26", "2024-03-01"), false);
            nested(parent, dates, open, span("2024-02-28", "2024-03-03"), false);
        }

        var minutes = interval("minute");
        var hour = span("2024-01-01T23:00Z", "2024-01-02T00:00Z");
        nested(minutes, hour, point("minute"), at("2024-01-02T01:00+02:00"), true);
        nested(minutes, hour, point("minute"), at("2024-01-01T23:00-01:00"), false);
        nested(minutes, hour, point("minute"), at("2024-01-01T23:15+01:00"), false);
        var shifted = span("2024-01-02T01:00+02:00", "2024-01-01T23:00-01:00");
        nested(minutes, hour, minutes, shifted, true);
        nested(minutes, hour, interval("minute").put("endInclusive", true), shifted, false);
        var millis = span("2024-01-01T01:00:00.100Z", "2024-01-01T01:00:00.102Z");
        nested(interval("millisecond"), millis, point("millisecond"), at("2024-01-01T01:00:00.101Z"), true);
        nested(interval("millisecond"), millis, point("millisecond"), at("2024-01-01T01:00:00.099Z"), false);
    }
}
