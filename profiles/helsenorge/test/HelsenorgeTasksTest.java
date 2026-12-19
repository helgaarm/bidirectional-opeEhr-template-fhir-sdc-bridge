package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.nio.file.Path;
import java.util.List;
import java.util.function.Consumer;

/** Synthetic linkage, ambiguity and disclosure checks. No wire or national conformance claim. */
public final class HelsenorgeTasksTest {
    private static final String TASK = "/entry/0/resource";
    private static final String NB = "/entry/1/resource";
    private static final String NN = "/entry/2/resource";
    private static final String EN = "/entry/3/resource";
    private static final String ID = TASK + "/focus/identifier";
    private static int checks;

    public static void main(String[] args) throws Exception {
        catalogues();
        ObjectNode request = read("attached");
        attached(request);
        directions(request);
        conflicts(request);
        privacy(request);
        System.out.println("Helsenorge task checks " + checks);
    }

    private static ObjectNode read(String name) throws Exception {
        return (ObjectNode) JsonIO.parseDefinition(JsonIO.read(Path.of("examples/helsenorge/tasks", name + ".json")));
    }

    private static ObjectNode object(JsonNode node, String pointer) { return (ObjectNode) node.at(pointer); }
    private static ArrayNode entries(JsonNode node) { return (ArrayNode) node.path("entry"); }

    private static void check(boolean condition) {
        if (!condition) throw new AssertionError("Task check " + checks);
        checks++;
    }

    private static void issue(JsonNode report, String code, String severity, String pointer) {
        for (JsonNode issue : report.path("issues")) {
            if (code.equals(issue.path("code").textValue()) && severity.equals(issue.path("severity").textValue())
                    && pointer.equals(issue.path("pointer").textValue())) return;
        }
        throw new AssertionError("Expected " + code + " at " + pointer);
    }

    private static void blocked(ObjectNode base, String code, String pointer, Consumer<ObjectNode> change) {
        ObjectNode candidate = base.deepCopy();
        change.accept(candidate);
        JsonNode result = HelsenorgeTasks.inspect(candidate);
        issue(result, code, "error", pointer);
        check(result.path("status").asText().equals("blocked") && !result.has("focusPointer"));
    }

    private static void catalogues() throws Exception {
        for (String route : List.of("blankett-nummer", "skjema-id")) {
            ObjectNode request = read(route);
            JsonNode report = HelsenorgeTasks.inspect(request);
            check(report.path("status").asText().equals("review") && report.path("route").asText().equals(route));
            check(report.path("taskPointer").asText().isEmpty() && !report.has("focusPointer"));
            check(report.path("variants").isEmpty() && !report.toString().contains("SYNTHETIC-"));
            issue(report, "TASK_CATALOGUE_UNRESOLVED", "warning", "/focus/identifier");
            blocked(request, "TASK_FOCUS_VALUE", "/focus/identifier/value",
                    n -> object(n, "/focus/identifier").put("value", 8));
            blocked(request, "TASK_FOCUS_VALUE", "/focus/identifier/value",
                    n -> object(n, "/focus/identifier").put("value", "  "));
            blocked(request, "TASK_FOCUS_SYSTEM", "/focus/identifier/system",
                    n -> object(n, "/focus/identifier").put("system", "https://helsenorge.no/fhir/" + route));
            blocked(request, "TASK_FOCUS_TYPE", "/focus/type", n -> object(n, "/focus").put("type", "Task"));
            blocked(request, "TASK_LITERAL_REFERENCE_UNSUPPORTED", "/focus/reference",
                    n -> object(n, "/focus").put("reference", "#hidden"));
            blocked(request, "TASK_STATUS", "/status", n -> n.put("status", "completed"));
            blocked(request, "TASK_INTENT", "/intent", n -> n.put("intent", "order"));
            blocked(request, "TASK_EXTERNAL_UNSUPPORTED", "/instantiatesUri", n -> {
                object(n, "/focus").remove("identifier");
                n.put("instantiatesUri", "https://example.invalid/fill");
            });
        }
    }

    private static void attached(ObjectNode request) {
        ObjectNode original = request.deepCopy();
        JsonNode result = HelsenorgeTasks.inspect(request);
        check(result.path("route").asText().equals("attached") && result.path("status").asText().equals("review"));
        check(result.path("taskPointer").asText().equals(TASK) && result.path("focusPointer").asText().equals(NN));
        issue(result, "TASK_VARIANTS_UNVERIFIED", "warning", "/entry");
        issue(result, "TASK_ACCESS_REVIEW", "warning", TASK);
        check(result.path("issues").size() == 2 && result.path("variants").size() == 3);
        for (JsonNode variant : result.path("variants")) {
            String p = variant.path("pointer").asText();
            check(request.at(p + "/language").equals(variant.path("language")));
            check(variant.path("focusMatch").booleanValue() == p.equals(NN));
        }
        check(request.equals(original) && result.equals(HelsenorgeTasks.inspect(original)));
        ObjectNode reordered = request.deepCopy();
        entries(reordered).add(entries(reordered).remove(0));
        check(HelsenorgeTasks.inspect(reordered).path("focusPointer").asText().equals(NB));
        ObjectNode one = request.deepCopy();
        entries(one).remove(3);
        entries(one).remove(1);
        object(one, "/entry/1").remove("fullUrl");
        object(one, TASK).put("intent", "plan").remove("identifier");
        JsonNode single = HelsenorgeTasks.inspect(one);
        check(single.path("focusPointer").asText().equals(NB) && single.path("variants").size() == 1);
        issue(single, "TASK_FULL_URL_ABSENT", "warning", "/entry/1");
        issue(single, "TASK_BUSINESS_IDENTIFIER_REVIEW", "warning", TASK + "/identifier");
        ObjectNode changed = request.deepCopy();
        object(changed, EN + "/item/0").put("type", "string");
        issue(HelsenorgeTasks.inspect(changed), "TASK_VARIANT_DIFFERENCE", "warning", EN);
        object(changed, ID).put("value", changed.at("/entry/3/fullUrl").textValue());
        check(HelsenorgeTasks.inspect(changed).path("focusPointer").asText().equals(EN));
    }

    private static void directions(ObjectNode request) throws Exception {
        ObjectNode catalogue = read("blankett-nummer");
        blocked(request, "TASK_MIXED_ROUTE", TASK + "/focus", n -> object(n, "/entry/0").set("resource", catalogue));
        blocked(object(request, TASK), "TASK_ATTACHMENT_REQUIRED", "/focus", n -> {});
        blocked(request, "TASK_COUNT", "/entry", n -> entries(n).add(n.at("/entry/0").deepCopy()));
        blocked(request, "TASK_COUNT", "/entry", n -> entries(n).remove(0));
        blocked(request, "TASK_ENTRIES", "/entry", n -> n.putObject("entry"));
        blocked(request, "TASK_ENTRIES", "/entry", n -> {
            while (entries(n).size() < 34) entries(n).addObject();
        });
        blocked(request, "TASK_COLLECTION_REQUIRED", "/type", n -> n.put("type", "transaction"));
        blocked(request, "TASK_BUNDLE_LINK_UNSUPPORTED", "/link", n -> n.putArray("link").addObject().put("relation", "replies"));
        for (String field : List.of("request", "response", "search"))
            blocked(request, "TASK_ENTRY_CONTROL", "/entry/1/" + field, n -> object(n, "/entry/1").putObject(field));
        for (String type : List.of("QuestionnaireResponse", "DocumentReference", "Observation", "ServiceRequest", "Condition"))
            blocked(request, "TASK_UNSUPPORTED_ENTRY", EN, n -> object(n, EN).put("resourceType", type));
        blocked(request, "TASK_OUTPUT_UNSUPPORTED", TASK + "/output", n -> object(n, TASK).putArray("output"));
        blocked(request, "TASK_MODIFIER_UNSUPPORTED", "", n -> object(n, NB + "/item/0").putArray("modifierExtension"));
        blocked(request, "TASK_RULES_UNSUPPORTED", "", n -> object(n, NN).put("implicitRules", "urn:synthetic"));
        blocked(request, "TASK_RULES_UNSUPPORTED", "", n -> object(n, TASK).put("fhirVersion", "5.0.0"));
        blocked(request, "TASK_CONTAINED_UNSUPPORTED", TASK + "/contained",
                n -> object(n, TASK).putArray("contained").add(n.at(NN).deepCopy()));
        blocked(request, "TASK_MIXED_ROUTE", TASK + "/focus",
                n -> object(n, TASK).put("instantiatesUri", "https://example.invalid/"));
        blocked(request, "TASK_CANONICAL_UNSUPPORTED", TASK + "/instantiatesCanonical",
                n -> object(n, TASK).put("instantiatesCanonical", "https://example.invalid/"));
    }

    private static void conflicts(ObjectNode request) {
        blocked(request, "TASK_FOCUS_UUID", ID + "/value", n -> object(n, ID).set("value", n.at(NN + "/id")));
        blocked(request, "TASK_FORM_UUID", NN + "/id", n -> object(n, NN).put("id", "1-2-3-4-5"));
        blocked(request, "TASK_NO_MATCH", ID + "/value", n -> {
            object(n, NN).putArray("identifier").add(n.at(ID).deepCopy());
            object(n, NN).put("url", n.at(ID + "/value").textValue());
            object(n, NN).remove("id");
        });
        blocked(request, "TASK_FULL_URL_CONFLICT", "/entry/2/fullUrl",
                n -> object(n, "/entry/2").put("fullUrl", "https://example.invalid/"));
        blocked(request, "TASK_DUPLICATE_URL", "/entry/3/fullUrl",
                n -> object(n, "/entry/3").set("fullUrl", n.at("/entry/2/fullUrl")));
        blocked(request, "TASK_DUPLICATE_ID", EN + "/id", n -> object(n, EN).set("id", n.at(NN + "/id")));
        blocked(request, "TASK_DUPLICATE_CANONICAL", EN + "/url", n -> object(n, EN).set("url", n.at(NN + "/url")));
        blocked(request, "TASK_DUPLICATE_LANGUAGE", EN + "/language", n -> object(n, EN).put("language", "NN"));
        blocked(request, "TASK_FORM_LANGUAGE", NN + "/language", n -> object(n, NN).remove("language"));
        blocked(request, "TASK_FORM_LANGUAGE", NN + "/language", n -> object(n, NN).put("language", "nn_NO"));
        blocked(request, "TASK_FORM_LANGUAGE", NN + "/language", n -> object(n, NN).put("language", "x-private"));
        blocked(request, "TASK_FORM_LANGUAGE", NN + "/language", n -> object(n, NN).put("language", "nn-x" + "-xx".repeat(21)));
    }

    private static void privacy(ObjectNode request) {
        ObjectNode candidate = request.deepCopy();
        ObjectNode task = object(candidate, TASK);
        task.putObject("owner").put("display", "PRIVATE").putObject("identifier").put("value", "PRIVATE");
        task.putArray("input").addObject().put("valueString", "PRIVATE");
        object(candidate, EN).put("language", "se-x-PRIVATE");
        object(candidate, NN + "/item/0").put("text", "PRIVATE");
        JsonNode result = HelsenorgeTasks.inspect(candidate);
        issue(result, "TASK_INPUT_REVIEW", "warning", TASK + "/input");
        issue(result, "TASK_LANGUAGE_REVIEW", "warning", EN + "/language");
        check(result.path("status").asText().equals("review") && !result.at("/variants/2").has("language"));
        task.put("instantiatesUri", "https://example.invalid/PRIVATE");
        for (JsonNode report : List.of(result, HelsenorgeTasks.inspect(candidate))) {
            for (String secret : List.of("PRIVATE", "example.", "urn:", "pause", "Workshop", "http:", "https:",
                    request.at(NN + "/id").textValue(), request.at(TASK + "/identifier/0/value").textValue()))
                check(!report.toString().contains(secret));
        }
    }
}
