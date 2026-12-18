package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.*;

/** Relational checks for the neutral authoring contract. No knowledge of target storage or wire types. */
final class AuthoringGraph {
    private AuthoringGraph() {}

    private record Node(JsonNode row, int index, String pointer, List<String> ancestors) {
        String id() { return row.path("id").textValue(); }
        String kind() { return row.path("kind").textValue(); }
        String parent() { return row.path("parentId").asText(""); }
        boolean group() { return kind().equals("group"); }
        boolean singleton() { return row.at("/occurs/min").asInt() == 1 && row.at("/occurs/max").asInt() == 1; }
    }

    static void check(JsonNode source, List<Bridge.Diagnostic> errors) {
        if (!errors.isEmpty()) return;
        checkText(source, "", errors, ClinicalRules.applies(source));
        var nodes = index(source, "clinical", errors);
        var view = index(source, "presentation", errors);
        for (var n : nodes.values()) domain(n, errors);
        if (!errors.isEmpty()) return;
        if (view.isEmpty() && source.get("bindings").isEmpty() && source.get("rules").isEmpty()) {
            if (ClinicalRules.applies(source)) ClinicalRules.check(source, Map.of(), errors);
            return;
        }

        var toView = new HashMap<String,String>();
        var toNode = new HashMap<String,String>();
        int index = 0;
        for (var edge : source.path("bindings")) {
            String path = "/bindings/" + index++;
            var node = nodes.get(edge.path("clinicalId").textValue());
            var item = view.get(edge.path("presentationId").textValue());
            if (node == null || item == null) fail(errors, "UNKNOWN_ENDPOINT", path);
            else if (node.group() != item.group() || item.kind().equals("display"))
                fail(errors, "WRONG_ENDPOINT_KIND", path);
            else if (toView.putIfAbsent(node.id(), item.id()) != null ||
                    toNode.putIfAbsent(item.id(), node.id()) != null)
                fail(errors, "AMBIGUOUS_BINDING", path);
        }
        for (var n : nodes.values()) {
            if (!toView.containsKey(n.id()) && (!n.group() || !n.singleton()))
                fail(errors, "MISSING_CLINICAL_BINDING", n.pointer());
        }
        for (var item : view.values()) {
            if (!toNode.containsKey(item.id()) && item.kind().equals("question"))
                fail(errors, "UNBOUND_QUESTION", item.pointer());
        }
        if (!errors.isEmpty()) return;
        for (var item : view.values()) {
            if (!toNode.containsKey(item.id())) continue;
            var n = nodes.get(toNode.get(item.id()));
            var clinicalChain = n.ancestors().stream().filter(toView::containsKey).toList();
            var visualChain = item.ancestors().stream().filter(toNode::containsKey).map(toNode::get).toList();
            if (!clinicalChain.equals(visualChain)) fail(errors, "BINDING_SCOPE_MISMATCH", item.pointer());
        }
        var targets = new HashMap<String,JsonNode>();
        index = 0;
        for (var rule : source.path("rules")) {
            var from = view.get(rule.path("sourceId").textValue());
            var to = view.get(rule.path("targetId").textValue());
            String path = "/rules/" + index++;
            if (from == null || to == null || !from.kind().equals("question") || !to.kind().equals("question")) {
                fail(errors, "INVALID_CONDITION_REFERENCE", path);
                continue;
            }
            var control = nodes.get(toNode.get(from.id()));
            var dependent = nodes.get(toNode.get(to.id()));
            if (ClinicalRules.applies(source))
                ClinicalRules.condition(control.row(), dependent.row(), path, errors);
            if (!control.singleton() || !"boolean".equals(control.row().path("valueType").textValue()))
                fail(errors, "CONDITION_NEEDS_SINGLE_REQUIRED_BOOLEAN", path);
            if (!from.parent().equals(to.parent()) || from.index() >= to.index())
                fail(errors, "CONDITION_SCOPE_OR_ORDER", path);
            if (dependent.row().at("/occurs/min").asInt() > 0)
                fail(errors, "CANNOT_DISABLE_REQUIRED_VALUE", path);
            if (targets.putIfAbsent(dependent.id(), rule) != null) fail(errors, "MULTIPLE_CONDITIONS", path);
        }
        if (errors.isEmpty() && ClinicalRules.applies(source)) ClinicalRules.check(source, targets, errors);
    }

    // A combining mark may extend another character. Alone it cannot supply a clinical answer or an identity.
    private static boolean blank(int c, boolean scoped) {
        if (Character.isSpaceChar(c) || Character.isWhitespace(c)) return true;
        return scoped && switch (Character.getType(c)) {
            case Character.NON_SPACING_MARK, Character.ENCLOSING_MARK, Character.COMBINING_SPACING_MARK -> true;
            default -> c == 0x115f || c == 0x1160 || c == 0x2800 || c == 0x3164 || c == 0xffa0;
        };
    }

    static void checkText(JsonNode value, String pointer, List<Bridge.Diagnostic> errors, boolean scoped) {
        if (value.isTextual()) {
            String s = value.textValue();
            if (s.codePoints().allMatch(c -> blank(c, scoped))
                    || s.codePoints().anyMatch(c -> Character.isISOControl(c) || Character.getType(c) == Character.FORMAT
                    || c == 0xfffe || c == 0xffff))
                fail(errors, "INVALID_AUTHORING_TEXT", pointer);
        } else if (value.isArray()) {
            int i = 0;
            for (var item : value) checkText(item, pointer + "/" + i++, errors, scoped);
        } else if (value.isObject()) {
            value.properties().forEach(p -> checkText(p.getValue(), pointer + "/" + p.getKey(), errors, scoped));
        }
    }

    private static Map<String,Node> index(JsonNode source, String key, List<Bridge.Diagnostic> errors) {
        var rows = new LinkedHashMap<String,Node>();
        var populated = new HashSet<String>();
        int index = 0;
        for (var row : source.path(key)) {
            String path = "/" + key + "/" + index;
            List<String> ancestors = new ArrayList<>();
            if (row.has("parentId")) {
                var parent = rows.get(row.get("parentId").textValue());
                if (parent == null || !parent.group()) fail(errors, "EXPECTED_EARLIER_GROUP", path + "/parentId");
                else {
                    ancestors.addAll(parent.ancestors());
                    ancestors.add(parent.id());
                    if (ancestors.size() >= 16) fail(errors, "AUTHORING_DEPTH", path);
                    if (!row.path("kind").asText().equals("display")) populated.add(parent.id());
                }
            }
            var node = new Node(row, index++, path, ancestors);
            if (rows.putIfAbsent(node.id(), node) != null) fail(errors, "DUPLICATE_ID", path + "/id");
        }
        for (var n : rows.values()) {
            if (n.group() && !populated.contains(n.id())) fail(errors, "GROUP_WITHOUT_DATA", n.pointer());
        }
        return rows;
    }

    private static void domain(Node n, List<Bridge.Diagnostic> errors) {
        var row = n.row();
        if (n.group() && row.has("valueType")) fail(errors, "GROUP_WITH_VALUE", n.pointer());
        if (row.has("units") != "quantity".equals(row.path("valueType").textValue()))
            fail(errors, "UNITS_REQUIRE_QUANTITY", n.pointer());
        int index = 0;
        for (var unit : row.path("units")) {
            String path = n.pointer() + "/units/" + index++;
            // Bounds are decimal strings. A nonempty interval can be empty at the specified precision.
            if (!unit.has("lower") || !unit.has("upper")) continue;
            BigDecimal low = new BigDecimal(unit.at("/lower/value").textValue());
            BigDecimal high = new BigDecimal(unit.at("/upper/value").textValue());
            boolean left = unit.at("/lower/inclusive").booleanValue();
            boolean right = unit.at("/upper/inclusive").booleanValue();
            if (unit.has("precision")) {
                int scale = unit.path("precision").intValue();
                var first = low.setScale(scale, RoundingMode.CEILING);
                if (!left && first.compareTo(low) == 0) first = first.add(first.ulp());
                low = first;
                left = true;
            }
            if (low.compareTo(high) > 0 || low.compareTo(high) == 0 && (!left || !right))
                fail(errors, "EMPTY_UNIT_RANGE", path);
        }
        var terms = new HashSet<List<String>>();
        for (var term : row.path("terms")) {
            var identity = List.of(term.get("system").textValue(), term.get("version").textValue(),
                    term.get("code").textValue());
            if (!terms.add(identity)) fail(errors, "CONFLICTING_TERM_STATE", n.pointer() + "/terms");
        }
    }

    private static void fail(List<Bridge.Diagnostic> errors, String code, String path) {
        errors.add(new Bridge.Diagnostic(code, path));
    }
}
