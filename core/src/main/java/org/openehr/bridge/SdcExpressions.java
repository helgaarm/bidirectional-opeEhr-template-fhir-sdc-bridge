package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.*;
import java.time.OffsetDateTime;
import java.time.format.DateTimeParseException;
import java.util.*;

import static org.openehr.bridge.SdcExpressionPath.*;

/**
 * Stateless, synthetic R4 questionnaire session step. The caller owns phase and retention of the
 * original request. Compilation, type checking and cycle detection precede evaluation of any rule.
 */
public final class SdcExpressions {
    private static final String SDC = "http://hl7.org/fhir/uv/sdc/StructureDefinition/sdc-questionnaire-";
    private static final String CORE = "http://hl7.org/fhir/StructureDefinition/";
    private static final String SHAPE = "SDC_EXPRESSION_SHAPE";
    private static final String TYPE = "SDC_EXPRESSION_TYPE";
    private static final String RULE = "SDC_EXPRESSION_CONFLICT";
    private static final String LAUNCH = "SDC_LAUNCH_CONTEXT";
    private static final int MAX_ITEMS = 64;
    private static final Set<String> RESERVED = Set.of("patient", "resource", "rootResource", "context",
        "questionnaire", "qitem", "encounter", "user", "location", "study", "clinical",
        "ucum", "sct", "loinc", "terminologies", "factory", "server", "environment");

    private record Rule(String role, String pointer, Expression expression) {}
    private record Step(String key, Rule gate, Rule assignment) {}
    private record Input(ObjectNode item, JsonNode value) {}

    private final ObjectNode request;
    private final boolean initialize;
    private final Map<String, Kind> symbols = new HashMap<>();
    private final Set<String> launchSources = new HashSet<>(Set.of(ACTIVE));
    private final Map<String, Integer> items = new LinkedHashMap<>();
    private final Map<String, Step> steps = new LinkedHashMap<>();
    private final Map<String, Input> inputs = new HashMap<>();
    private final Map<String, JsonNode> values = new HashMap<>();
    private final Set<String> disabled = new HashSet<>();
    private final ArrayNode trace = JsonIO.MAPPER.createArrayNode();
    private final Set<String> warnings = new LinkedHashSet<>();

    public static ObjectNode run(ObjectNode request) {
        require(request != null, SHAPE);
        return new SdcExpressions(request).evaluate();
    }

    private SdcExpressions(ObjectNode request) {
        this.request = request;
        fields(request, "sdcVersion", "phase", "questionnaire", "response", "launch");
        String guide = text(request, "sdcVersion");
        require(Set.of("3.0.0", "4.0.0").contains(guide), "SDC_EXPRESSION_VERSION");
        String phase = text(request, "phase");
        require(Set.of("initialize", "recalculate").contains(phase), "SDC_EXPRESSION_PHASE");
        initialize = phase.equals("initialize");
        warnings.add("SDC_EXPRESSION_SUBSET");

        JsonNode launch = request.path("launch");
        fields(launch, "patient");
        var patient = launch.path("patient");
        fields(patient, "resourceType", "id", "active");
        require(text(patient, "resourceType").equals("Patient")
            && text(patient, "id").matches("synthetic-[A-Za-z0-9.-]{1,54}"), LAUNCH);
        values.put(ACTIVE, patient.has("active") ? Kind.BOOLEAN.checked(patient.get("active")) : EMPTY);

        var q = request.path("questionnaire");
        fields(q, "resourceType", "id", "url", "version", "status", "extension", "item");
        require(!AbsenceBranch.reservedQuestionnaire(q)
            && text(q, "resourceType").equals("Questionnaire") && text(q, "status").equals("draft")
            && text(q, "id").matches("[A-Za-z0-9.-]{1,64}")
            && text(q, "url").equals("https://example.org/fhir/Questionnaire/" + text(q, "id"))
            && text(q, "version").matches("(0|[1-9][0-9]{0,8})(\\.(0|[1-9][0-9]{0,8})){2}"),
            "SDC_EXPRESSION_QUESTIONNAIRE");
        var questions = array(q, "item", MAX_ITEMS);
        for (int i = 0; i < questions.size(); i++) {
            var item = questions.get(i);
            fields(item, "linkId", "text", "type", "readOnly", "extension", "enableWhen");
            String key = text(item, "linkId");
            require(key.matches("[A-Za-z][A-Za-z0-9_-]{0,63}") && items.putIfAbsent(key, i) == null,
                "SDC_EXPRESSION_LINK");
            require(text(item, "text").matches("[ -~]{1,256}"), SHAPE);
            symbols.put(key, switch (text(item, "type")) {
                case "integer" -> Kind.INTEGER;
                case "boolean" -> Kind.BOOLEAN;
                default -> throw new IllegalArgumentException("SDC_EXPRESSION_ITEM");
            });
        }
        declarations(array(q, "extension", 10), guide);
        items.forEach((key, index) -> compile(key, index, questions.get(index)));
        response(request.path("response"), q, "Patient/" + text(patient, "id"));
    }

    /** Permit only the named fields at each level. Required values are checked by their readers. */
    private static void fields(JsonNode node, String... names) {
        require(node.isObject() && node.size() <= names.length, SHAPE);
        var allowed = Set.of(names);
        for (var entry : node.properties()) require(allowed.contains(entry.getKey()), SHAPE);
    }

    private static String text(JsonNode node, String field) {
        var value = node.path(field);
        require(value.isTextual() && !value.textValue().isBlank(), SHAPE);
        return value.textValue();
    }

    private static JsonNode array(JsonNode node, String field, int max) {
        var value = node.path(field);
        require(value.isArray() && !value.isEmpty() && value.size() <= max, SHAPE);
        return value;
    }

    private static void coding(JsonNode node, String system, String code) {
        fields(node, "system", "code");
        require(text(node, "system").equals(system) && text(node, "code").equals(code), SHAPE);
    }

    private void declarations(JsonNode extensions, String guide) {
        boolean algorithm = false;
        int variables = 0;
        for (int i = 0; i < extensions.size(); i++) {
            var ext = extensions.get(i);
            switch (text(ext, "url")) {
                case SDC + "launchContext" -> {
                    require(i == 0, LAUNCH);
                    fields(ext, "url", "extension");
                    var parts = array(ext, "extension", 2);
                    require(parts.size() == 2, LAUNCH);
                    fields(parts.get(0), "url", "valueCoding");
                    fields(parts.get(1), "url", "valueCode");
                    require(text(parts.get(0), "url").equals("name") && text(parts.get(1), "url").equals("type")
                        && text(parts.get(1), "valueCode").equals("Patient"), LAUNCH);
                    coding(parts.get(0).path("valueCoding"), "http://hl7.org/fhir/uv/sdc/CodeSystem/launchContext", "patient");
                    symbols.put(ACTIVE, Kind.BOOLEAN);
                }
                case CORE + "artifact-versionAlgorithm" -> {
                    require(!algorithm && guide.equals("4.0.0"), "SDC_EXPRESSION_VERSION");
                    fields(ext, "url", "valueCoding");
                    coding(ext.path("valueCoding"), "http://hl7.org/fhir/version-algorithm", "semver");
                    algorithm = true;
                }
                case CORE + "variable" -> {
                    String name = text(ext.path("valueExpression"), "name");
                    String key = "%" + name;
                    require(++variables <= 8 && name.matches("[a-z][a-zA-Z0-9_]{0,31}")
                        && !RESERVED.contains(name) && !symbols.containsKey(key), "SDC_VARIABLE_SCOPE");
                    var rule = expression(ext, "/questionnaire/extension/" + i, "variable");
                    if (!Collections.disjoint(rule.expression.dependencies(), launchSources)) launchSources.add(key);
                    symbols.put(key, rule.expression.kind());
                    steps.put(key, new Step(key, null, rule));
                }
                default -> throw new IllegalArgumentException("SDC_EXPRESSION_EXTENSION");
            }
        }
        require(symbols.containsKey(ACTIVE), LAUNCH);
        require(algorithm == guide.equals("4.0.0"), "SDC_EXPRESSION_VERSION");
    }

    private Rule expression(JsonNode ext, String pointer, String role) {
        fields(ext, "url", "valueExpression");
        var expr = ext.path("valueExpression");
        if (role.equals("variable")) fields(expr, "name", "language", "expression");
        else fields(expr, "language", "expression");
        require(text(expr, "language").equals("text/fhirpath"), "SDC_EXPRESSION_LANGUAGE");
        return new Rule(role, pointer + "/valueExpression", parse(text(expr, "expression"), symbols));
    }

    private void compile(String key, int index, JsonNode item) {
        String path = "/questionnaire/item/" + index;
        Rule gate = null, assignment = null;
        if (item.has("enableWhen")) {
            var condition = array(item, "enableWhen", 1).get(0);
            String from = text(condition, "question");
            String op = text(condition, "operator");
            require(items.containsKey(from), "SDC_EXPRESSION_REFERENCE");
            var kind = symbols.get(from);
            String field = "answer" + (op.equals("exists") ? Kind.BOOLEAN : kind).suffix;
            fields(condition, "question", "operator", field);
            gate = new Rule("enableWhen", path + "/enableWhen/0", enable(from, kind, op, condition.path(field)));
        }
        if (item.has("extension")) {
            var extensions = array(item, "extension", 2);
            for (int i = 0; i < extensions.size(); i++) {
                var ext = extensions.get(i);
                String url = text(ext, "url");
                require(Set.of(SDC + "initialExpression", SDC + "calculatedExpression",
                    SDC + "enableWhenExpression").contains(url), "SDC_EXPRESSION_EXTENSION");
                Rule rule = expression(ext, path + "/extension/" + i, url.substring(SDC.length()));
                if (rule.role.equals("enableWhenExpression")) {
                    require(gate == null, RULE);
                    require(rule.expression.kind() == Kind.BOOLEAN, TYPE);
                    gate = rule;
                } else {
                    require(assignment == null, RULE);
                    require(rule.expression.kind() == symbols.get(key), TYPE);
                    assignment = rule;
                }
            }
        }
        // There is no persisted enablement history. A delayed default could overwrite an edit.
        boolean calculated = assignment != null && assignment.role.equals("calculatedExpression");
        require(gate == null || assignment == null || calculated, "SDC_CONDITIONAL_INITIAL");
        // Flow and totals read answers, never a changing launch environment or an alias for it.
        if (gate != null) require(Collections.disjoint(gate.expression.dependencies(), launchSources), LAUNCH);
        if (calculated) require(Collections.disjoint(assignment.expression.dependencies(), launchSources), LAUNCH);
        require(item.has("readOnly") ? item.get("readOnly").equals(BooleanNode.valueOf(calculated)) : !calculated,
            "SDC_CALCULATED_OWNERSHIP");
        steps.put(key, new Step(key, gate, assignment));
    }

    private void response(JsonNode qr, JsonNode q, String subject) {
        fields(qr, "resourceType", "id", "questionnaire", "status", "subject", "authored", "item");
        fields(qr.path("subject"), "reference");
        require(text(qr, "resourceType").equals("QuestionnaireResponse") && text(qr, "status").equals("in-progress")
            && text(qr, "id").matches("[A-Za-z0-9.-]{1,64}")
            && text(qr, "questionnaire").equals(text(q, "url") + "|" + text(q, "version"))
            && text(qr.path("subject"), "reference").equals(subject), "SDC_EXPRESSION_RESPONSE");
        String time = text(qr, "authored");
        require(time.matches("[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(Z|[+-][0-9]{2}:[0-9]{2})")
            && !time.endsWith("-00:00"), SHAPE);
        try {
            var dt = OffsetDateTime.parse(time);
            require(dt.getYear() > 0 && Math.abs(dt.getOffset().getTotalSeconds()) <= 14 * 3600, SHAPE);
        } catch (DateTimeParseException invalid) { throw new IllegalArgumentException(SHAPE); }

        if (!qr.has("item")) return;
        int previous = -1;
        for (var child : array(qr, "item", MAX_ITEMS)) {
            fields(child, "linkId", "text", "answer");
            String key = text(child, "linkId");
            int index = items.getOrDefault(key, -1);
            require(index > previous, "SDC_RESPONSE_ORDER");
            previous = index;
            require(!child.has("text") || child.get("text").equals(q.path("item").get(index).get("text")),
                "SDC_RESPONSE_TEXT");
            var kind = symbols.get(key);
            JsonNode value = EMPTY;
            if (child.has("answer")) {
                var answer = array(child, "answer", 1).get(0);
                String field = "value" + kind.suffix;
                fields(answer, field);
                value = kind.checked(answer.path(field));
            }
            inputs.put(key, new Input((ObjectNode) child, value));
        }
    }

    /** All possible edges count, including disabled rules and those skipped on recalculation. */
    private void visit(String key, Set<String> pending, Map<String, Step> order) {
        if (key.equals(ACTIVE) || order.containsKey(key)) return;
        require(pending.add(key), "SDC_EXPRESSION_CYCLE");
        var step = steps.get(key);
        for (Rule rule : new Rule[] {step.gate, step.assignment})
            if (rule != null)
                for (String dep : rule.expression.dependencies()) visit(dep, pending, order);
        pending.remove(key);
        order.put(key, step);
    }

    private void record(String role, String pointer, String status) {
        trace.addObject().put("role", role).put("pointer", pointer).put("status", status)
            .put("sha256", Bridge.sha256(Conversions.compact(request.at(pointer))));
    }

    private void evaluate(Step step) {
        String key = step.key;
        var input = inputs.get(key);
        JsonNode value = input == null ? EMPTY : input.value;
        var gate = step.gate;
        if (gate != null) {
            var result = gate.expression.evaluate(values);
            boolean enabled = result.equals(BooleanNode.TRUE);
            if (!enabled) {
                require(value.isMissingNode(), "SDC_DISABLED_ANSWER");
                disabled.add(key);
                if (result.isMissingNode() && gate.role.equals("enableWhenExpression")
                        && request.path("sdcVersion").asText().equals("3.0.0"))
                    warnings.add("SDC_STU3_EMPTY_ENABLEMENT");
                if (input != null) warnings.add("SDC_DISABLED_EMPTY_ITEM_REMOVED");
            }
            record(gate.role, gate.pointer, enabled ? "ENABLED" : result.isMissingNode() ? "DISABLED_EMPTY" : "DISABLED");
        }
        var rule = step.assignment;
        if (rule != null) {
            boolean initial = rule.role.equals("initialExpression");
            String status;
            if (disabled.contains(key)) status = "DISABLED";
            else if (initial && (!initialize || input != null)) status = "PRESERVED";
            else {
                JsonNode result = rule.expression.evaluate(values);
                status = result.isMissingNode() ? "EMPTY" : "EVALUATED";
                if (initial && !result.isMissingNode()) warnings.add("SDC_INITIAL_REVIEW");
                if (!value.isMissingNode() && !value.equals(result)) {
                    require(!initialize, "SDC_CALCULATED_CONFLICT");
                    if (result.isMissingNode()) {
                        warnings.add("SDC_STALE_CALCULATION_CLEARED");
                        status = "CLEARED";
                    } else {
                        warnings.add("SDC_CALCULATION_UPDATED");
                        status = "UPDATED";
                    }
                }
                value = result;
            }
            record(rule.role, rule.pointer, status);
        }
        values.put(key, value);
    }

    private ObjectNode evaluate() {
        var order = new LinkedHashMap<String, Step>();
        var pending = new HashSet<String>();
        for (String key : steps.keySet()) visit(key, pending, order);
        for (String field : List.of("questionnaire", "response", "launch", "phase", "sdcVersion"))
            record(field, "/" + field, "INPUT");
        order.values().forEach(this::evaluate);

        ObjectNode resource = ((ObjectNode) request.get("response")).deepCopy();
        var output = resource.putArray("item");
        for (var key : items.keySet()) {
            var value = values.get(key);
            var input = inputs.get(key);
            if (disabled.contains(key) || input == null && value.isMissingNode()) continue;
            var item = input != null ? input.item.deepCopy() : JsonIO.MAPPER.createObjectNode()
                .put("linkId", key).put("text", request.at("/questionnaire/item/" + items.get(key) + "/text").textValue());
            if (value.isMissingNode()) item.remove("answer");
            else item.putArray("answer").addObject().set("value" + symbols.get(key).suffix, value);
            output.add(item);
        }
        if (output.isEmpty()) resource.remove("item");
        var result = JsonIO.MAPPER.createObjectNode();
        result.set("resource", resource);
        result.set("trace", trace);
        result.set("warnings", JsonIO.MAPPER.valueToTree(warnings));
        return result;
    }
}
