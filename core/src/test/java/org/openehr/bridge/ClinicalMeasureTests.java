package org.openehr.bridge;

import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.util.ArrayList;
import java.util.List;

/** Synthetic controls for the versioned unit domain and the decimal spelling of quantities. */
public final class ClinicalMeasureTests {
    private static final String UNITS = "/clinical/0/units";
    private static final String VALUE = "/occurrences/0/quantity";
    private static final String MAX = "999999999999.9999999999";
    private static int checks;

    public static void main(String[] args) {
        identities();
        spelling();
        precision();
        ranges();
        System.out.println("Clinical quantity checks passed " + checks);
    }

    private static ObjectNode identity() {
        return JsonIO.MAPPER.createObjectNode().put("system", "urn:synthetic").put("version", "v1").put("code", "u");
    }
    private static ObjectNode unit() { return identity().put("symbol", "U"); }
    private static ObjectNode quantity(String value) { return identity().put("magnitude", value); }
    private static ArrayNode units(ObjectNode... rows) {
        return JsonIO.MAPPER.createArrayNode().addAll(List.of(rows));
    }
    private static ObjectNode limit(ObjectNode row, String side, String value, boolean inclusive) {
        row.putObject(side).put("value", value).put("inclusive", inclusive);
        return row;
    }
    private static void check(boolean ok) {
        if (!ok) throw new AssertionError("Failed clinical quantity check " + (checks + 1));
        checks++;
    }
    private static void definition(ArrayNode domain) { definition(domain, null); }
    private static void definition(ArrayNode domain, String code) {
        var errors = new ArrayList<Bridge.Diagnostic>();
        ClinicalMeasure.definition(domain, UNITS, errors);
        if (code == null) check(errors.isEmpty());
        else check(errors.equals(List.of(new Bridge.Diagnostic(code, UNITS + "/" + (domain.size() - 1)))));
    }
    private static void result(ArrayNode domain, ObjectNode answer, String... codes) {
        var before = answer.deepCopy();
        var errors = new ArrayList<Bridge.Diagnostic>();
        ClinicalMeasure.check(domain, answer, VALUE, errors);
        var expected = new ArrayList<Bridge.Diagnostic>();
        for (String code : codes) {
            boolean unitError = code.equals("QUANTITY_UNIT") || code.equals("UNIT_PRECISION_DECLARATION");
            expected.add(new Bridge.Diagnostic(code, unitError ? VALUE : VALUE + "/magnitude"));
        }
        check(answer.equals(before) && errors.equals(expected));
    }

    private static void identities() {
        var duplicate = units(unit(), unit().put("symbol", "different"));
        definition(duplicate, "DUPLICATE_UNIT_IDENTITY");
        result(duplicate, quantity("1"), "QUANTITY_UNIT");
        for (String key : List.of("system", "version", "code")) {
            result(units(unit()), quantity("1").put(key, "synthetic-marker"), "QUANTITY_UNIT");
            var domain = units(unit(), limit(unit().put(key, "other"), "upper", "0", true));
            definition(domain);
            result(domain, quantity("1"));
            result(domain, quantity("1").put(key, "other"), "QUANTITY_RANGE");
        }
        result(units(unit()), quantity("1").put("code", "U"), "QUANTITY_UNIT");
        result(units(unit()), quantity("1").put("code", "u "), "QUANTITY_UNIT");
        definition(units(unit().put("version", "a|b").put("code", "c"),
                unit().put("version", "a").put("code", "b|c")));
    }

    private static void spelling() {
        var domain = units(unit());
        definition(domain);
        for (String text : List.of("0", "-0", "-0.00", "1.2345678900", MAX, "-" + MAX))
            result(domain, quantity(text));
        for (String text : List.of("", " ", " 1", "1 ", "1\n", "1\r", "+1", "01", "-00", "--1", ".1", "1.",
                "1,0", "1e3", "1E-8", "NaN", "Infinity", "１", "١", "1000000000000", "-1000000000000",
                "0.00000000001", "0.00000000000", "synthetic-marker"))
            result(domain, quantity(text), "QUANTITY_MAGNITUDE");
        result(domain, identity(), "QUANTITY_MAGNITUDE");
        result(domain, identity().put("magnitude", 0), "QUANTITY_MAGNITUDE");
        result(domain, identity().putNull("magnitude"), "QUANTITY_MAGNITUDE");
    }

    private static void precision() {
        for (var row : List.of(unit().put("precision", 0), unit().put("precisionMode", "maximum"),
                unit().put("precision", 2).put("precisionMode", "unsupported"))) {
            definition(units(row), "UNIT_PRECISION_DECLARATION");
            result(units(row), quantity("0"), "UNIT_PRECISION_DECLARATION");
        }
        for (String mode : List.of("exact", "maximum")) {
            for (int scale = 0; scale <= 10; scale++) {
                var row = unit().put("precision", scale).put("precisionMode", mode);
                var domain = units(row);
                definition(domain);
                String text = scale == 0 ? "-1" : "-1." + "0".repeat(scale);
                result(domain, quantity(text));
                if (scale < 10) result(domain, quantity(scale == 0 ? "-1.0" : text + "0"), "QUANTITY_PRECISION");
                if (mode.equals("exact") && scale > 0) result(domain, quantity("0"), "QUANTITY_PRECISION");
                else result(domain, quantity("0"));
                String largest = scale == 0 ? "999999999999" : "999999999999." + "9".repeat(scale);
                for (String side : List.of("lower", "upper")) {
                    String endpoint = side.equals("lower") ? largest : "-" + largest;
                    definition(units(limit(row.deepCopy(), side, endpoint, false)), "EMPTY_UNIT_RANGE");
                    definition(units(limit(row.deepCopy(), side, endpoint, true)));
                }
            }
        }
    }

    private static void ranges() {
        definition(units(limit(unit(), "lower", MAX, false)), "EMPTY_UNIT_RANGE");
        definition(units(limit(unit(), "upper", "-" + MAX, false)), "EMPTY_UNIT_RANGE");
        var tiny = limit(unit(), "lower", "-0.0000000001", false);
        definition(units(limit(tiny, "upper", "0", false)), "EMPTY_UNIT_RANGE");
        definition(units(limit(tiny, "upper", "0", true)));
        result(units(tiny), quantity("-0.00"));
        result(units(tiny), quantity("-0.0000000001"), "QUANTITY_RANGE");
        result(units(tiny), quantity("0.0000000001"), "QUANTITY_RANGE");

        var row = unit().put("precision", 1).put("precisionMode", "exact");
        definition(units(limit(row.deepCopy(), "lower", MAX, true)), "EMPTY_UNIT_RANGE");
        definition(units(limit(row.deepCopy(), "upper", "-" + MAX, true)), "EMPTY_UNIT_RANGE");
        limit(row, "lower", "-1.29", false);
        definition(units(limit(row, "upper", "-1.20", false)), "EMPTY_UNIT_RANGE");
        definition(units(limit(row, "upper", "-1.20", true)));
        result(units(row), quantity("-1.2"));
        result(units(row), quantity("-1.3"), "QUANTITY_RANGE");
        result(units(row), quantity("-1.19"), "QUANTITY_PRECISION", "QUANTITY_RANGE");
        result(units(row), quantity("-1.21"), "QUANTITY_PRECISION");
        result(units(row), quantity("-1.20"), "QUANTITY_PRECISION");
    }
}
