package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.net.URI;
import java.util.*;

/**
 * Local R4 4.0.1 Questionnaire review subset using static SDC STU4 behaviour.
 * The reader has no dependency on a companion, source model or binding table.
 * Its counts describe enabled groups and answers only. No response extraction.
 */
final class ScopedFhir {
    private static final String BASE = "http://hl7.org/fhir/StructureDefinition/";
    private static final String MIN = BASE + "questionnaire-minOccurs";
    private static final String MAX = BASE + "questionnaire-maxOccurs";
    private static final String LOW = BASE + "minValue";
    private static final String HIGH = BASE + "maxValue";
    private static final String UNIT = BASE + "questionnaire-unitOption";
    private static final String UCUM = "http://unitsofmeasure.org";
    // A version shape restriction for the 0.3.0 mapping. It does not declare a comparison algorithm.
    private static final String RELEASE = "(0|[1-9][0-9]*)(\\.(0|[1-9][0-9]*)){2}";

    private ScopedFhir() {}

    private static ArrayNode algorithm() {
        var extensions = JsonIO.MAPPER.createArrayNode();
        extensions.addObject().put("url", BASE + "artifact-versionAlgorithm").putObject("valueCoding")
                .put("system", "http://hl7.org/fhir/version-algorithm").put("code", "semver");
        return extensions;
    }

    private static String escape(String value) {
        return value.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;");
    }

    private static ObjectNode narrative(String language, String title) {
        String warning = switch (language) {
            case "nb" -> "Utkast til vurdering. Ikke til klinisk bruk.";
            case "nn" -> "Utkast til vurdering. Ikkje til klinisk bruk.";
            default -> "Draft for review. No clinical use.";
        };
        return JsonIO.MAPPER.createObjectNode().put("status", "additional").put("div",
                "<div xmlns=\"http://www.w3.org/1999/xhtml\" lang=\"" + language + "\" xml:lang=\"" + language
                        + "\"><p>" + escape(title) + "</p><p>" + warning + "</p></div>");
    }

    private static boolean activityItem(JsonNode row, String key, String type, String label, int min) {
        return key.equals(row.path("key").textValue()) && label.equals(row.path("label").textValue())
                && type.equals(row.path("valueType").asText(row.path("kind").textValue()))
                && row.at("/occurs/min").asInt(-1) == min && row.at("/occurs/max").asInt(-1) == 1;
    }

    /** Only the independent English interview. The reader has already checked draft status and Boolean equality. */
    static Optional<ObjectNode> activityNarrative(JsonNode facts) {
        var nodes = facts.path("nodes");
        // Language, title, version and nodes only. Exclude a URL, experimental flag or version algorithm.
        if (facts.size() != 4 || !"en".equals(facts.path("language").textValue())
                || !"Synthetic activity interview".equals(facts.path("title").textValue())
                || !"1.2.0".equals(facts.path("version").textValue()) || nodes.size() != 3
                || !activityItem(nodes.get(0), "visit", "group", "Interview", 1)
                || !activityItem(nodes.get(1), "walking", "boolean", "Did you walk outdoors?", 1)
                || !activityItem(nodes.get(2), "where", "text", "Where did you walk?", 0)
                || !"visit".equals(nodes.at("/1/parentKey").textValue())
                || !"visit".equals(nodes.at("/2/parentKey").textValue())
                || !"walking".equals(nodes.at("/2/condition/sourceKey").textValue())
                || !nodes.at("/2/condition/expected").booleanValue())
            return Optional.empty();
        String html = "<div xmlns=\"http://www.w3.org/1999/xhtml\" lang=\"en\" xml:lang=\"en\">"
                + "<p>" + escape(facts.get("title").textValue()) + ". Draft version "
                + escape(facts.get("version").textValue()) + ".</p>"
                + "<p>" + escape(nodes.at("/0/label").textValue()) + " (required group)</p>"
                + "<p>" + escape(nodes.at("/1/label").textValue()) + " Required. Answer yes or no.</p>"
                + "<p>" + escape(nodes.at("/2/label").textValue()) + " Optional text. "
                + "Enabled only when the answer to the first question is yes.</p>"
                + "<p>For review only. No clinical use.</p></div>";
        return Optional.of(JsonIO.MAPPER.createObjectNode().put("status", "additional").put("div", html));
    }

    /** Requires a complete authored view or an explicitly selected proposal. */
    static ObjectNode write(JsonNode model) {
        if (model == null || !ClinicalRules.applies(model) || !Bridge.validate("authoring", model).isEmpty())
            throw new IllegalArgumentException("FHIR_MODEL");
        String language = model.get("language").textValue();
        String title = model.get("title").textValue();
        String version = model.get("version").textValue();
        if (!version.matches(RELEASE)) throw new IllegalArgumentException("FHIR_VERSION");
        var form = FhirR4Exporter.draft(language, title)
                .put("url", "https://example.org/fhir/Questionnaire/" + model.get("id").textValue())
                .put("version", version);
        form.set("extension", algorithm());
        form.set("text", narrative(language, title));
        writeItems(model, form);
        return form;
    }

    /** Validate the independently supplied item tree without constructing a new publication identity. */
    static void checkItems(JsonNode model, JsonNode expected) {
        if (!model.get("version").textValue().matches(RELEASE)) throw new IllegalArgumentException("FHIR_VERSION");
        var container = JsonIO.MAPPER.createObjectNode();
        writeItems(model, container);
        if (!nodes(container).equals(expected)) throw new IllegalArgumentException("NATIVE_CONTENT_CONFLICT");
    }

    private static void writeItems(JsonNode model, ObjectNode form) {
        Map<String,JsonNode> clinical = new HashMap<>(), bound = new HashMap<>();
        for (var node : model.get("clinical")) clinical.put(node.get("id").textValue(), node);
        for (var link : model.get("bindings"))
            bound.put(link.get("presentationId").textValue(), clinical.get(link.get("clinicalId").textValue()));
        if (bound.size() != clinical.size()) throw new IllegalArgumentException("FHIR_BINDINGS");

        var items = new HashMap<String,ObjectNode>();
        for (var row : model.get("presentation")) {
            String key = row.get("id").textValue();
            String label = row.get("label").textValue();
            var parent = row.has("parentId") ? items.get(row.get("parentId").textValue()) : form;
            ObjectNode item;
            if ("display".equals(row.get("kind").textValue())) {
                item = JsonIO.MAPPER.createObjectNode().put("linkId", key).put("type", "display").put("text", label);
            } else {
                var node = bound.get(key);
                if (node == null) throw new IllegalArgumentException("FHIR_BINDINGS");
                var clinicalParent = clinical.get(node.path("parentId").textValue());
                item = boundItem(key, label, node, clinicalParent);
            }
            parent.withArray("item").add(item);
            items.put(key, item);
        }
        for (var rule : model.get("rules"))
            items.get(rule.get("targetId").textValue()).putArray("enableWhen").addObject()
                    .put("question", rule.get("sourceId").textValue()).put("operator", "=")
                    .put("answerBoolean", rule.get("expected").booleanValue());
    }

    private static ObjectNode boundItem(String key, String label, JsonNode node, JsonNode clinicalParent) {
        String type = switch (node.path("valueType").asText("group")) {
            case "count" -> "integer";
            case "boolean", "text", "quantity" -> node.get("valueType").textValue();
            case "group" -> "group";
            default -> throw new IllegalArgumentException("FHIR_TYPE");
        };
        // An occurrence with an absence state need not supply a typed answer.
        int min = !type.equals("group") && ClinicalRules.nullable(node) ? 0 : node.at("/occurs/min").intValue();
        if (min > 0 && type.equals("group") && (!node.at("/collection/required").booleanValue()
                || node.at("/collection/count/min").intValue() < 1))
            throw new IllegalArgumentException("FHIR_EMPTY_GROUP");
        var max = node.at("/occurs/max");
        if (min > 0 && clinicalParent != null && !clinicalParent.at("/collection/required").booleanValue())
            throw new IllegalArgumentException("FHIR_OPTIONAL_COLLECTION");
        var item = FhirR4Exporter.item(key, type, label, min > 0, max.isNull() || max.intValue() > 1);
        if (min > 1) integerExtension(item, MIN, min);
        if (!max.isNull() && max.intValue() > 1) {
            // The pinned R4 extension requires required=true for maxOccurs.
            if (min == 0) throw new IllegalArgumentException("FHIR_OPTIONAL_MAX_OCCURS");
            integerExtension(item, MAX, max.intValue());
        }
        if (type.equals("integer")) {
            integerExtension(item, LOW, node.at("/countRange/min").intValue());
            integerExtension(item, HIGH, node.at("/countRange/max").intValue());
        }
        var codes = new HashSet<String>();
        for (var unit : node.path("units")) {
            checkUnit(unit, "symbol", codes);
            item.withArray("extension").addObject().put("url", UNIT).putObject("valueCoding")
                    .put("system", unit.get("system").textValue()).put("version", unit.get("version").textValue())
                    .put("code", unit.get("code").textValue()).put("display", unit.get("symbol").textValue());
        }
        return item;
    }

    private static void integerExtension(ObjectNode item, String url, int value) {
        item.withArray("extension").addObject().put("url", url).put("valueInteger", value);
    }

    // A Quantity answer lacks Coding.version, so two versions of the same code are ambiguous.
    // This interchange subset has no reviewed alias table. Do not present a code such as
    // kg under the symbol g, or replace the authored display with a guessed correction.
    private static void checkUnit(JsonNode unit, String label, Set<String> codes) {
        String code = text(unit, "code", 96);
        if (!UCUM.equals(unit.path("system").textValue()) || !code.matches("[!-~]+")
                || !code.equals(unit.path(label).textValue()) || !codes.add(code))
            throw new IllegalArgumentException("FHIR_UNIT");
    }

    static JsonNode parse(byte[] bytes) {
        try { return JsonIO.parse(bytes); }
        catch (IllegalArgumentException ex) { throw new IllegalArgumentException("FHIR_JSON"); }
    }

    static ObjectNode read(byte[] bytes) {
        return facts(parse(bytes));
    }

    static ObjectNode facts(JsonNode form) {
        closed(form, "resourceType", "status", "experimental", "language", "title", "version", "url",
                "extension", "text", "item");
        if (!"Questionnaire".equals(form.path("resourceType").textValue())
                || !"draft".equals(form.path("status").textValue())
                || form.has("experimental") && !flag(form, "experimental"))
            throw new IllegalArgumentException("FHIR_DRAFT");
        String language = text(form, "language", 2);
        String title = text(form, "title", 200);
        String version = text(form, "version", 32);
        if (!Set.of("en", "nb", "nn").contains(language) || !version.matches("[A-Za-z0-9][A-Za-z0-9._-]*"))
            throw new IllegalArgumentException("FHIR_METADATA");
        var result = JsonIO.MAPPER.createObjectNode().put("language", language).put("title", title)
                .put("version", version);
        if (form.has("experimental")) result.put("experimental", true);
        if (form.has("url")) result.put("url", canonical(text(form, "url", 512)));
        if (form.has("extension")) {
            if (!algorithm().equals(form.get("extension")) || !version.matches(RELEASE))
                throw new IllegalArgumentException("FHIR_VERSION");
            result.put("versionAlgorithm", "semver");
        }
        result.set("nodes", nodes(form));
        if (form.has("text")) {
            var expected = activityNarrative(result).orElseGet(() -> narrative(language, title));
            if (!expected.equals(form.get("text"))) throw new IllegalArgumentException("FHIR_NARRATIVE");
        }
        return result;
    }

    private static ArrayNode nodes(JsonNode form) {
        var nodes = JsonIO.MAPPER.createArrayNode();
        items(form.path("item"), null, 1, new HashSet<>(), nodes);
        int bindings = 0, rules = 0;
        for (var node : nodes) {
            if (node.has("occurs")) bindings++;
            if (node.has("condition")) rules++;
        }
        if (bindings > 64 || rules > 32) throw new IllegalArgumentException("FHIR_LIMIT");
        return nodes;
    }

    // Treat a simple HTTPS identifier as opaque data. Never resolve it or accept credentials.
    private static String canonical(String url) {
        if (url.matches("https://[A-Za-z0-9.-]+(/[A-Za-z0-9._~/-]*)?")) {
            URI uri = URI.create(url);
            if (uri.getHost() != null && uri.normalize().equals(uri)) return url;
        }
        throw new IllegalArgumentException("FHIR_URL");
    }

    private static void items(JsonNode children, String parent, int depth, Set<String> keys, ArrayNode nodes) {
        if (depth > 16 || !children.isArray() || children.isEmpty())
            throw new IllegalArgumentException("FHIR_GROUP");
        var controllers = new HashSet<String>();
        boolean populated = false;
        for (var item : children) {
            if (nodes.size() >= 96) throw new IllegalArgumentException("FHIR_LIMIT");
            String key = text(item, "linkId", 48);
            if (!key.matches("[a-z][a-z0-9-]*") || !keys.add(key)) throw new IllegalArgumentException("FHIR_LINK_ID");
            String type = text(item, "type", 16);
            var node = nodes.addObject().put("key", key).put("label", text(item, "text", 200));
            if (parent != null) node.put("parentKey", parent);
            if (type.equals("display")) {
                closed(item, "linkId", "type", "text");
                node.put("kind", "display");
                continue;
            }
            populated = true;
            if (type.equals("group")) {
                closed(item, "linkId", "type", "text", "required", "repeats", "extension", "item");
                node.put("kind", "group");
                constraints(item, node, type);
                items(item.path("item"), key, depth + 1, keys, nodes);
            } else {
                closed(item, "linkId", "type", "text", "required", "repeats", "extension", "enableWhen");
                node.put("kind", "field").put("valueType", switch (type) {
                    case "integer" -> "count";
                    case "text", "quantity", "boolean" -> type;
                    default -> throw new IllegalArgumentException("FHIR_TYPE");
                });
                constraints(item, node, type);
                if (item.has("enableWhen")) condition(item.get("enableWhen"), node, controllers);
                if (type.equals("boolean") && node.at("/occurs/min").intValue() == 1
                        && node.at("/occurs/max").intValue() == 1) controllers.add(key);
            }
        }
        if (!populated) throw new IllegalArgumentException("FHIR_GROUP");
    }

    private static void condition(JsonNode rules, ObjectNode node, Set<String> controllers) {
        if (!rules.isArray() || rules.size() != 1 || node.at("/occurs/min").intValue() != 0)
            throw new IllegalArgumentException("FHIR_CONDITION");
        var rule = rules.get(0);
        closed(rule, "question", "operator", "answerBoolean");
        String source = rule.path("question").textValue();
        if (!controllers.contains(source) || !"=".equals(rule.path("operator").textValue())
                || !rule.path("answerBoolean").isBoolean())
            throw new IllegalArgumentException("FHIR_CONDITION");
        node.putObject("condition").put("sourceKey", source).put("expected", rule.get("answerBoolean").booleanValue());
    }

    private static void constraints(JsonNode item, ObjectNode node, String type) {
        boolean required = flag(item, "required"), repeats = flag(item, "repeats");
        var numbers = new HashMap<String,Integer>();
        var codes = new HashSet<String>();
        if (item.has("extension") && (!item.get("extension").isArray() || item.get("extension").isEmpty()))
            throw new IllegalArgumentException("FHIR_EXTENSION");
        for (var ext : item.path("extension")) {
            String url = text(ext, "url", 128);
            if (url.equals(UNIT) && type.equals("quantity")) {
                closed(ext, "url", "valueCoding");
                var coding = ext.path("valueCoding");
                closed(coding, "system", "version", "code", "display");
                checkUnit(coding, "display", codes);
                if (codes.size() > 8) throw new IllegalArgumentException("FHIR_LIMIT");
                node.withArray("unitCodes").addObject().put("system", UCUM)
                        .put("version", text(coding, "version", 64)).put("code", coding.get("code").textValue())
                        .put("symbol", text(coding, "display", 40));
                continue;
            }
            closed(ext, "url", "valueInteger");
            var value = ext.path("valueInteger");
            if (!value.isInt() || numbers.putIfAbsent(url, value.intValue()) != null)
                throw new IllegalArgumentException("FHIR_EXTENSION");
            switch (url) {
                case MIN, MAX -> {
                    if (url.equals(MAX) && !required) throw new IllegalArgumentException("FHIR_OPTIONAL_MAX_OCCURS");
                    if (!required || !repeats || value.intValue() < 2 || value.intValue() > 999)
                        throw new IllegalArgumentException("FHIR_OCCURS");
                }
                case LOW, HIGH -> {
                    if (!type.equals("integer")) throw new IllegalArgumentException("FHIR_COUNT");
                }
                default -> throw new IllegalArgumentException("FHIR_EXTENSION");
            }
        }
        int min = numbers.getOrDefault(MIN, required ? 1 : 0);
        var occurs = node.putObject("occurs").put("min", min);
        if (repeats && !numbers.containsKey(MAX)) occurs.putNull("max");
        else {
            int max = numbers.getOrDefault(MAX, 1);
            if (max < min) throw new IllegalArgumentException("FHIR_OCCURS");
            occurs.put("max", max);
        }
        if (type.equals("integer")) {
            if (!numbers.containsKey(LOW) || !numbers.containsKey(HIGH) || numbers.get(LOW) > numbers.get(HIGH))
                throw new IllegalArgumentException("FHIR_COUNT");
            node.putObject("countRange").put("min", numbers.get(LOW)).put("max", numbers.get(HIGH));
        }
        if (type.equals("quantity") && codes.isEmpty()) throw new IllegalArgumentException("FHIR_UNIT");
    }

    // R4 meaningWhenMissing for required and repeats, with item.definition excluded.
    private static boolean flag(JsonNode item, String key) {
        if (item.has(key) && !item.get(key).isBoolean()) throw new IllegalArgumentException("FHIR_FLAG");
        return item.path(key).booleanValue();
    }

    private static String text(JsonNode object, String name, int length) {
        var field = object.path(name);
        if (!field.isTextual() || field.textValue().codePointCount(0, field.textValue().length()) > length)
            throw new IllegalArgumentException("FHIR_TEXT");
        var errors = new ArrayList<Bridge.Diagnostic>();
        AuthoringGraph.checkText(field, "", errors, true);
        if (!errors.isEmpty()) throw new IllegalArgumentException("FHIR_TEXT");
        return field.textValue();
    }

    private static void closed(JsonNode item, String... names) {
        var allowed = Set.of(names);
        if (!item.isObject() || item.properties().stream().anyMatch(p -> !allowed.contains(p.getKey())))
            throw new IllegalArgumentException("FHIR_UNSUPPORTED");
    }
}
