package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.HashSet;
import java.util.List;
import java.util.regex.Pattern;

/** Unit definitions and synthetic quantities in the 0.3.0 clinical model. */
final class ClinicalMeasure {
    private ClinicalMeasure() {}

    private static final Pattern DECIMAL = Pattern.compile("-?(0|[1-9][0-9]{0,11})(\\.[0-9]{1,10})?");
    private static final BigDecimal LIMIT = BigDecimal.TEN.pow(12);

    private record Identity(String system, String version, String code) {
        static Identity of(JsonNode row) {
            return new Identity(row.path("system").textValue(), row.path("version").textValue(),
                    row.path("code").textValue());
        }
    }

    static void definition(JsonNode units, String path, List<Bridge.Diagnostic> errors) {
        var seen = new HashSet<Identity>();
        int index = 0;
        for (var unit : units) {
            String pointer = path + "/" + index++;
            if (!seen.add(Identity.of(unit)))
                errors.add(new Bridge.Diagnostic("DUPLICATE_UNIT_IDENTITY", pointer));
            if (!validPrecision(unit))
                errors.add(new Bridge.Diagnostic("UNIT_PRECISION_DECLARATION", pointer));
            else if (!representable(unit))
                errors.add(new Bridge.Diagnostic("EMPTY_UNIT_RANGE", pointer));
        }
    }

    private static boolean validPrecision(JsonNode unit) {
        if (!unit.has("precision")) return !unit.has("precisionMode");
        String mode = unit.path("precisionMode").textValue();
        return "exact".equals(mode) || "maximum".equals(mode);
    }

    // The finest step follows the decimal grammar when no precision has been declared.
    // Both modes admit numbers on this grid. Only the spelling of a supplied value differs.
    private static boolean representable(JsonNode unit) {
        int scale = unit.has("precision") ? unit.get("precision").intValue() : 10;
        var step = BigDecimal.ONE.movePointLeft(scale);
        var first = LIMIT.negate().add(step);
        if (unit.has("lower")) {
            var lower = unit.get("lower");
            var bound = decimal(lower);
            first = bound.setScale(scale, RoundingMode.CEILING);
            if (!lower.get("inclusive").booleanValue() && first.compareTo(bound) == 0)
                first = first.add(step);
        }
        return first.compareTo(LIMIT) < 0 && within(unit, first);
    }

    static void check(JsonNode units, JsonNode quantity, String path, List<Bridge.Diagnostic> errors) {
        var identity = Identity.of(quantity);
        JsonNode selected = null;
        for (var unit : units) {
            if (!identity.equals(Identity.of(unit))) continue;
            if (selected != null) {
                errors.add(new Bridge.Diagnostic("QUANTITY_UNIT", path));
                return;
            }
            selected = unit;
        }
        if (selected == null) {
            errors.add(new Bridge.Diagnostic("QUANTITY_UNIT", path));
            return;
        }
        if (!validPrecision(selected)) {
            errors.add(new Bridge.Diagnostic("UNIT_PRECISION_DECLARATION", path));
            return;
        }

        String text = quantity.path("magnitude").textValue();
        String pointer = path + "/magnitude";
        if (text == null || !DECIMAL.matcher(text).matches()) {
            errors.add(new Bridge.Diagnostic("QUANTITY_MAGNITUDE", pointer));
            return;
        }
        var value = new BigDecimal(text);
        if (selected.has("precision")) {
            int precision = selected.get("precision").intValue();
            boolean exact = "exact".equals(selected.path("precisionMode").textValue());
            if (exact ? value.scale() != precision : value.scale() > precision)
                errors.add(new Bridge.Diagnostic("QUANTITY_PRECISION", pointer));
        }
        if (!within(selected, value))
            errors.add(new Bridge.Diagnostic("QUANTITY_RANGE", pointer));
    }

    private static BigDecimal decimal(JsonNode limit) {
        return new BigDecimal(limit.get("value").textValue());
    }

    private static boolean within(JsonNode unit, BigDecimal value) {
        if (unit.has("lower")) {
            var lower = unit.get("lower");
            int cmp = value.compareTo(decimal(lower));
            if (cmp < 0 || cmp == 0 && !lower.get("inclusive").booleanValue()) return false;
        }
        if (unit.has("upper")) {
            var upper = unit.get("upper");
            int cmp = value.compareTo(decimal(upper));
            if (cmp > 0 || cmp == 0 && !upper.get("inclusive").booleanValue()) return false;
        }
        return true;
    }
}
