package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.time.DateTimeException;
import java.time.LocalDate;
import java.time.YearMonth;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

/** Bounded pair checks after selecting R4 4.0.1. Keep the separate Questionnaire preflight. */
final class HelsenorgeResponse {
    private static final String HL7 = "http://hl7.org/fhir/StructureDefinition/";
    private static final String SDF = "http://ehelse.no/fhir/StructureDefinition/";
    private static final String UCUM = "http://unitsofmeasure.org";
    private static final int MAX_DEPTH = 8;
    private static final String ID = "[A-Za-z0-9.-]{1,64}";
    private static final String TIME = "([01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9](\\.[0-9]{1,9})?";
    private static final String ZONE = "(Z|[+-]((0[0-9]|1[0-3]):[0-5][0-9]|14:00))";
    private static final Set<String> LANGUAGES = Set.of("nb", "nn", "en");
    private static final Set<String> HEADER = Set.of("resourceType", "id", "meta", "language", "questionnaire",
            "status", "subject", "authored", "item");
    private static final Set<String> DEFINITION = Set.of("linkId", "type", "text", "prefix", "code", "required",
            "repeats", "readOnly", "maxLength", "answerOption", "enableWhen", "extension", "item");
    private static final Set<String> ROW = Set.of("linkId", "text", "answer", "item");
    private static final Set<String> CODING = Set.of("system", "version", "code", "display");
    private static final Set<String> QUANTITY = Set.of("system", "code", "unit", "value");
    private static final Map<String, String> ANSWERS = Map.ofEntries(
            Map.entry("boolean", "valueBoolean"), Map.entry("integer", "valueInteger"),
            Map.entry("decimal", "valueDecimal"), Map.entry("date", "valueDate"),
            Map.entry("dateTime", "valueDateTime"), Map.entry("time", "valueTime"),
            Map.entry("string", "valueString"), Map.entry("text", "valueString"),
            Map.entry("quantity", "valueQuantity"), Map.entry("choice", "valueCoding"),
            Map.entry("open-choice", "valueCoding"));

    private final ArrayNode issues = JsonIO.MAPPER.createArrayNode();
    private final Set<String> ids = new HashSet<>();
    private boolean blocked, completed, unansweredBoolean;
    private int items, answers;

    private HelsenorgeResponse() {}

    static ObjectNode inspect(JsonNode questionnaire, JsonNode response) {
        var check = new HelsenorgeResponse();
        if (questionnaire == null || !"Questionnaire".equals(questionnaire.path("resourceType").textValue()))
            check.formError("QR_FORM", "/resourceType");
        if (response == null || !"QuestionnaireResponse".equals(response.path("resourceType").textValue()))
            check.error("QR_RESOURCE", "/resourceType");
        if (!check.blocked) {
            // A fresh renderer QR can contain a Boolean even when the versioned reference is missing.
            // This observation needs no pairing. Never infer the value's origin or report its polarity.
            if (hasBooleanAnswer(response.path("item"), 1))
                check.warn("QR_BOOLEAN_INTENT_UNVERIFIED", "/item");
            check.header(questionnaire, response);
            var definitions = check.definitions(questionnaire.path("item"), "/item", 1);
            if (!check.blocked) {
                check.scope(definitions, response.path("item"), "/item");
                if (check.unansweredBoolean) check.warn("QR_BOOLEAN_UNANSWERED", "/item");
                if (!check.blocked && check.answers == 0) check.gap("QR_NO_ANSWERS", "/item");
            }
        }
        var report = JsonIO.MAPPER.createObjectNode().put("status", check.blocked ? "blocked" : "review");
        report.set("issues", check.issues);
        if (!check.blocked) report.put("itemCount", check.items).put("answerCount", check.answers);
        return report;
    }

    // Only follow QR item and answer arrays. Extension values cannot establish an answer.
    private static boolean hasBooleanAnswer(JsonNode rows, int depth) {
        if (depth > MAX_DEPTH || !rows.isArray()) return false;
        for (var row : rows) {
            if (hasBooleanAnswer(row.path("item"), depth + 1)) return true;
            var answers = row.path("answer");
            if (answers.isArray()) for (var answer : answers) {
                if (answer.path("valueBoolean").isBoolean()
                        || hasBooleanAnswer(answer.path("item"), depth + 1)) return true;
            }
        }
        return false;
    }

    // Pointers contain only fixed field names and array offsets, never supplied keys or identifiers.
    private void issue(String code, String pointer, boolean error, boolean form) {
        blocked |= error;
        if (issues.size() >= 64) {
            blocked = true;
            if (issues.size() == 64)
                issues.addObject().put("code", "QR_ISSUE_LIMIT").put("pointer", "").put("severity", "error");
            return;
        }
        var issue = issues.addObject().put("code", code).put("pointer", pointer)
                .put("severity", error ? "error" : "warning");
        if (form) issue.put("document", "questionnaire");
    }

    private void formError(String code, String p) { issue(code, p, true, true); }
    private void error(String code, String p) { issue(code, p, true, false); }
    private void warn(String code, String p) { issue(code, p, false, false); }
    private void gap(String code, String p) { issue(code, p, completed, false); }

    private void header(JsonNode q, JsonNode r) {
        if (q.has("fhirVersion") || q.has("implicitRules") || q.has("modifierExtension") || q.has("contained")
                || q.has("extension") || q.has("effectivePeriod"))
            formError("QR_FORM_RULES", "");
        if (q.path("meta").has("security")) formError("QR_ACCESS_REVIEW", "/meta/security");
        if (q.has("subjectType") && (!array(q.path("subjectType"), 1)
                || !"Patient".equals(q.at("/subjectType/0").textValue())))
            formError("QR_SUBJECT_TYPE", "/subjectType");
        if (r.has("implicitRules") || r.has("modifierExtension")) error("QR_MODIFIER", "");
        if (r.has("extension")) {
            for (var e : r.path("extension"))
                if ((SDF + "sdf-discretion").equals(e.path("url").textValue()))
                    error("QR_ACCESS_REVIEW", "/extension");
        }
        if (!only(r, HEADER) || r.has("id") && !text(r, "id").matches(ID)) error("QR_HEADER", "");
        if (r.has("meta")) metadata(r.path("meta"));
        completed = "completed".equals(text(r, "status"));
        if (!completed && !"in-progress".equals(text(r, "status"))) error("QR_STATUS", "/status");

        String url = text(q, "url"), version = text(q, "version");
        if (!HelsenorgeForms.canonical(url)) formError("QR_FORM_URL", "/url");
        if (!HelsenorgeForms.version(version)) formError("QR_FORM_VERSION", "/version");
        if (!(url + "|" + version).equals(text(r, "questionnaire"))) error("QR_QUESTIONNAIRE", "/questionnaire");
        String language = text(q, "language");
        String primary = language.split("-", 2)[0].toLowerCase(Locale.ROOT);
        if (!HelsenorgeForms.language(language)) formError("QR_FORM_LANGUAGE", "/language");
        if (!completed && !r.has("language")) warn("QR_LANGUAGE_UNAVAILABLE", "/language");
        else if (!language.equals(text(r, "language"))) error("QR_LANGUAGE", "/language");
        else if (!LANGUAGES.contains(primary)) warn("QR_LANGUAGE_REVIEW", "/language");

        JsonNode subject = r.path("subject");
        if (subject.isMissingNode()) warn("QR_SUBJECT_UNAVAILABLE", "/subject");
        else if (subject.size() != 1 || !text(subject, "reference").matches("Patient/" + ID))
            error("QR_SUBJECT", "/subject");
        if (r.has("authored") && !date(text(r, "authored"), true)) error("QR_AUTHORED", "/authored");
        if (!blocked && completed && "draft".equals(text(q, "status")))
            warn("QR_COMPLETED_AGAINST_DRAFT", "/status");
    }

    private void metadata(JsonNode meta) {
        if (meta.has("security")) error("QR_ACCESS_REVIEW", "/meta/security");
        if (!only(meta, Set.of("profile")) || !array(meta.path("profile"), 8)) {
            error("QR_METADATA", "/meta");
            return;
        }
        int sdf = 0;
        for (var assertion : meta.path("profile")) {
            String profile = assertion.asText("");
            if (profile.equals(HL7 + "sdf-QuestionnaireResponse") || profile.equals(SDF + "sdf-QuestionnaireResponse")) {
                warn("QR_SDF_NAMESPACE_UNRESOLVED", "/meta/profile");
                sdf++;
            } else if (!profile.equals(HL7 + "QuestionnaireResponse")
                    && !profile.equals(HL7 + "QuestionnaireResponse|4.0.1"))
                error("QR_PROFILE", "/meta/profile");
        }
        if (sdf > 1) error("QR_PROFILE", "/meta/profile");
    }

    private record Code(String system, String version, String code) {
        static Code of(JsonNode value) {
            return new Code(text(value, "system"), text(value, "version"), text(value, "code"));
        }
    }

    private record Item(JsonNode source, int index, Map<Code, String> options, Map<String, Item> children) {
        String type() { return text(source, "type"); }
        boolean repeats() { return source.path("repeats").booleanValue(); }
        boolean choice() { return type().equals("choice") || type().equals("open-choice"); }
    }

    // Inspect constraints even on branches absent from this response.
    private Map<String, Item> definitions(JsonNode rows, String p, int depth) {
        var siblings = new LinkedHashMap<String, Item>();
        if (depth > MAX_DEPTH || !array(rows, 128 - ids.size())) {
            formError("QR_FORM_ITEMS", p);
            return siblings;
        }
        for (int i = 0; i < rows.size(); i++) {
            JsonNode node = rows.get(i);
            String path = p + "/" + i, id = text(node, "linkId"), type = text(node, "type");
            if (ids.size() >= 128 || !string(node.path("linkId")) || !ids.add(id)) {
                formError("QR_FORM_LINK_ID", path + "/linkId");
                return siblings;
            }
            if (!only(node, DEFINITION) || node.path("readOnly").booleanValue())
                formError("QR_FORM_BEHAVIOR", path);
            for (String flag : List.of("required", "repeats", "readOnly"))
                if (node.has(flag) && !node.path(flag).isBoolean()) formError("QR_FORM_FLAG", path + "/" + flag);
            if (!string(node.path("text"))) formError("QR_FORM_TEXT", path + "/text");
            if (node.has("prefix") && !string(node.get("prefix"))) formError("QR_FORM_TEXT", path + "/prefix");
            if (node.has("code")) {
                if (!array(node.get("code"), 100)) formError("QR_FORM_CODE", path + "/code");
                else for (var code : node.get("code"))
                    if (!coding(code)) formError("QR_FORM_CODE", path + "/code");
            }
            if (type.equals("group")) {
                if (!node.has("item")) formError("QR_FORM_GROUP", path);
            } else if (type.equals("display")) {
                if (node.has("item") || node.has("required") || node.has("readOnly") || node.has("repeats") || node.has("code"))
                    formError("QR_FORM_DISPLAY", path);
            } else if (!ANSWERS.containsKey(type)) formError("QR_FORM_TYPE", path + "/type");
            if (node.has("maxLength") && (!(type.equals("string") || type.equals("text"))
                    || !integer(node.path("maxLength")) || node.path("maxLength").intValue() <= 0))
                formError("QR_FORM_LENGTH", path + "/maxLength");
            Map<String, Item> children = node.has("item") ? definitions(node.get("item"), path + "/item", depth + 1)
                    : Map.of();
            var item = new Item(node, i, new HashMap<>(), children);
            options(item, path);
            siblings.put(id, item);
        }
        for (var item : siblings.values()) {
            if (item.source.has("enableWhen") && !supported(item.source.get("enableWhen"), siblings))
                formError("QR_FORM_CONDITION", p + "/" + item.index + "/enableWhen");
        }
        return siblings;
    }

    private void options(Item item, String p) {
        var options = item.source.path("answerOption");
        if (item.choice()) {
            if (!array(options, 100)) formError("QR_FORM_OPTIONS", p + "/answerOption");
            else for (var option : options) {
                var value = option.path("valueCoding");
                if (option.size() != 1 || !coding(value) || !addOption(item, value))
                    formError("QR_FORM_OPTIONS", p + "/answerOption");
            }
        } else if (!options.isMissingNode()) formError("QR_FORM_OPTIONS", p + "/answerOption");

        if (!item.source.has("extension")) return;
        var extensions = item.source.get("extension");
        boolean quantity = item.type().equals("quantity");
        if (!array(extensions, quantity ? 100 : 1)) {
            formError("QR_FORM_EXTENSION", p + "/extension");
            return;
        }
        for (var e : extensions) {
            JsonNode unit = e.path("valueCoding");
            String url = HL7 + (quantity ? "questionnaire-unitOption" : "questionnaire-unit");
            if (!(quantity || item.type().equals("decimal") || item.type().equals("integer"))
                    || e.size() != 2 || !url.equals(text(e, "url")) || !coding(unit)
                    || !UCUM.equals(text(unit, "system")) || !text(unit, "code").matches("[!-~]{1,64}")
                    || unit.has("version") || !addOption(item, unit))
                formError("QR_FORM_EXTENSION", p + "/extension");
        }
    }

    private static boolean addOption(Item item, JsonNode value) {
        return item.options.putIfAbsent(Code.of(value), text(value, "display")) == null;
    }

    private static boolean supported(JsonNode rules, Map<String, Item> siblings) {
        if (!array(rules, 1)) return false;
        var rule = rules.get(0);
        var source = siblings.get(text(rule, "question"));
        if (rule.size() != 3 || source == null || source.repeats() || source.source.has("enableWhen")
                || !ANSWERS.containsKey(source.type())) return false;
        if (text(rule, "operator").equals("exists")) return rule.path("answerBoolean").isBoolean();
        if (!text(rule, "operator").equals("=")) return false;
        return switch (source.type()) {
            case "boolean" -> rule.path("answerBoolean").isBoolean();
            case "integer" -> integer(rule.path("answerInteger"));
            case "choice" -> listed(source, rule.path("answerCoding"));
            default -> false;
        };
    }

    private static boolean enabled(Item item, Map<String, JsonNode> present) {
        if (!item.source.has("enableWhen")) return true;
        var rule = item.source.at("/enableWhen/0");
        var source = present.get(text(rule, "question"));
        if (text(rule, "operator").equals("exists")) return (source != null) == rule.get("answerBoolean").booleanValue();
        if (source == null) return false;
        var value = source.at("/answer/0");
        if (rule.has("answerCoding")) return Code.of(rule.get("answerCoding")).equals(Code.of(value.path("valueCoding")));
        if (rule.has("answerInteger")) return rule.get("answerInteger").intValue() == value.path("valueInteger").intValue();
        return rule.get("answerBoolean").booleanValue() == value.path("valueBoolean").booleanValue();
    }

    // One local lookup per occurrence, including each answer carrying nested questions.
    private void scope(Map<String, Item> definitions, JsonNode rows, String p) {
        if (!rows.isMissingNode() && !array(rows, 256 - items)) {
            error("QR_ITEMS", p);
            return;
        }
        var present = new HashMap<String, JsonNode>();
        int previous = -1;
        for (int i = 0; i < rows.size(); i++) {
            if (++items > 256) {
                error("QR_LIMIT", p);
                return;
            }
            String path = p + "/" + i;
            JsonNode row = rows.get(i);
            String id = text(row, "linkId");
            var item = definitions.get(id);
            if (item == null) {
                error("QR_LINK_ID", path + "/linkId");
                continue;
            }
            if (row.has("modifierExtension")) error("QR_MODIFIER", path + "/modifierExtension");
            if (!only(row, ROW)) error("QR_ITEM_SHAPE", path);
            if (!row.path("text").equals(item.source.path("text"))) error("QR_TEXT", path + "/text");
            if (item.index < previous) error("QR_ORDER", path);
            previous = item.index;
            if (present.putIfAbsent(id, row) != null && !(item.type().equals("group") && item.repeats()))
                error("QR_REPEATS", path);
            switch (item.type()) {
                case "display" -> {
                    if (row.has("answer") || row.has("item")) error("QR_DISPLAY", path);
                }
                case "group" -> {
                    if (row.has("answer") || !row.has("item")) error("QR_GROUP", path);
                    int before = answers;
                    scope(item.children, row.path("item"), path + "/item");
                    if (answers == before) error("QR_EMPTY_GROUP", path);
                }
                default -> {
                    if (row.has("item")) error("QR_NESTING", path + "/item");
                    answers(item, row.path("answer"), path + "/answer");
                }
            }
        }
        if (blocked) return;
        for (var entry : definitions.entrySet()) {
            Item item = entry.getValue();
            boolean included = present.containsKey(entry.getKey());
            if (enabled(item, present)) {
                if (!included && item.type().equals("boolean")) unansweredBoolean = true;
                if (!included && item.source.path("required").booleanValue()) gap("QR_REQUIRED", p);
            } else if (included) error("QR_DISABLED", p);
        }
    }

    private void answers(Item item, JsonNode values, String p) {
        if (!array(values, 256 - answers)) {
            if (item.type().equals("boolean") && (values.isMissingNode() || values.isArray() && values.isEmpty()))
                unansweredBoolean = true;
            error("QR_ANSWERS", p);
            return;
        }
        if (!item.repeats() && values.size() > 1) error("QR_REPEATS", p);
        answers += values.size();
        for (int i = 0; i < values.size(); i++) {
            var answer = values.get(i);
            String path = p + "/" + i;
            String field = item.type().equals("open-choice") && answer.has("valueString")
                    ? "valueString" : ANSWERS.get(item.type());
            if (answer.has("modifierExtension")) error("QR_MODIFIER", path + "/modifierExtension");
            if (answer.has("valueUri") || answer.has("valueUrl") || answer.has("valueReference"))
                error("QR_FORBIDDEN_TYPE", path);
            if (!answer.hasNonNull(field) || answer.size() != (answer.has("item") ? 2 : 1)) {
                error("QR_TYPE", path);
                continue;
            }
            JsonNode value = answer.get(field);
            boolean valid = switch (field) {
                case "valueBoolean" -> value.isBoolean();
                case "valueInteger" -> integer(value);
                case "valueDecimal" -> decimal(value);
                case "valueDate" -> value.isTextual() && date(value.textValue(), false);
                case "valueDateTime" -> value.isTextual() && date(value.textValue(), true);
                case "valueTime" -> value.isTextual() && value.textValue().matches(TIME);
                case "valueString" -> string(value) && value.textValue().codePointCount(0, value.textValue().length())
                        <= item.source.path("maxLength").asInt(4096);
                case "valueCoding" -> listed(item, value);
                case "valueQuantity" -> quantity(item, value, path + "/valueQuantity");
                default -> false;
            };
            if (!valid) error(switch (field) {
                case "valueCoding" -> "QR_OPTION";
                case "valueQuantity" -> "QR_QUANTITY";
                default -> "QR_VALUE";
            }, path + "/" + field);
            scope(item.children, answer.path("item"), path + "/item");
        }
    }

    private static boolean listed(Item item, JsonNode value) {
        if (!coding(value)) return false;
        String display = item.options.get(Code.of(value));
        return display != null && (!value.has("display") || display.equals(text(value, "display")));
    }

    private boolean quantity(Item item, JsonNode value, String p) {
        if (!only(value, QUANTITY) || !decimal(value.path("value")) || !UCUM.equals(text(value, "system"))
                || !text(value, "code").matches("[!-~]{1,64}") || !string(value.path("unit"))) return false;
        if (item.options.isEmpty()) {
            if (!text(value, "code").equals(text(value, "unit"))) return false;
            warn("QR_UNIT_UNCONSTRAINED", p);
            return true;
        }
        String display = item.options.get(Code.of(value));
        return display != null && (display.isEmpty() ? text(value, "code") : display).equals(text(value, "unit"));
    }

    private static boolean coding(JsonNode value) {
        String system = text(value, "system");
        return only(value, CODING) && HelsenorgeForms.code(value.path("code"))
                && HelsenorgeForms.codingSystem(system)
                && (!value.has("version") || string(value.get("version")))
                && (!value.has("display") || string(value.get("display")));
    }

    private static boolean only(JsonNode node, Set<String> keys) {
        if (!node.isObject() || node.isEmpty() || node.size() > keys.size()) return false;
        for (var field : node.properties()) if (!keys.contains(field.getKey())) return false;
        return true;
    }

    private static boolean array(JsonNode node, int limit) {
        return node.isArray() && !node.isEmpty() && node.size() <= limit;
    }

    private static String text(JsonNode node, String field) {
        return node.path(field).isTextual() ? node.get(field).textValue() : "";
    }

    private static boolean string(JsonNode node) {
        if (!node.isTextual()) return false;
        String value = node.textValue();
        return value.length() <= 4096 && FhirR4Exporter.validText(value) && value.codePoints().noneMatch(c ->
                c >= 0xd800 && c <= 0xdfff || c >= 0x202a && c <= 0x202e || c >= 0x2066 && c <= 0x2069);
    }

    private static boolean integer(JsonNode value) {
        return value.isIntegralNumber() && value.canConvertToInt();
    }

    private static boolean decimal(JsonNode value) {
        if (!(value.isBigDecimal() || value.isIntegralNumber())) return false;
        var number = value.decimalValue();
        return number.precision() <= 128 && number.scale() >= -128 && number.scale() <= 128;
    }

    private static boolean date(String value, boolean timeAllowed) {
        if (value.startsWith("0000") || !value.matches("[0-9]{4}(-[0-9]{2}(-[0-9]{2}(T" + TIME + ZONE + ")?)?)?"))
            return false;
        if (value.length() > 10 && !timeAllowed) return false;
        try {
            if (value.length() >= 10) LocalDate.parse(value.substring(0, 10));
            else if (value.length() == 7) YearMonth.parse(value);
            return true;
        } catch (DateTimeException ex) { return false; }
    }
}
