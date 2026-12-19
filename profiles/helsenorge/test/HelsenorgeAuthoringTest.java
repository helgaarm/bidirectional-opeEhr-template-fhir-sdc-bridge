package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.math.BigDecimal;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.List;
import java.util.function.Consumer;

import static java.nio.charset.StandardCharsets.UTF_8;
import static org.openehr.bridge.Conversions.compact;

/** Fixed synthetic Structor observations and controls independent of the editor defaults. */
public final class HelsenorgeAuthoringTest {
    private static final String NB = "/entry/0/resource";
    private static final String NN = "/entry/1/resource";
    private static final String EN = "/entry/2/resource";
    private static final String GROUP = "/item/0/item/0";
    private static final String FIRST = GROUP + "/item/0";
    private static final String OPTION = FIRST + "/answerOption/0";
    private static final String CODE = "/item/0/answerOption/0/valueCoding";
    private static int checks;

    public static void main(String[] args) throws Exception {
        observations();
        containers(read("authoring/regional-input"));
        items(read("nb/questionnaire"));
        choices(read("independent/contact"));
        replay(read("nb/questionnaire"));
        System.out.println("Helsenorge authoring checks " + checks);
    }

    private static ObjectNode read(String name) throws Exception {
        return (ObjectNode) JsonIO.parseDefinition(JsonIO.read(Path.of("examples/helsenorge", name + ".json")));
    }

    private static ObjectNode object(JsonNode node, String path) { return (ObjectNode) node.at(path); }
    private static ArrayNode array(JsonNode node, String path) { return (ArrayNode) node.at(path); }

    private static void check(boolean ok) {
        if (!ok) throw new AssertionError("Authoring check " + checks);
        checks++;
    }

    private static Helsenorge.Request request(byte[] before, byte[] after) {
        return new Helsenorge.Request("authoring", "4.0.1", "extended", "2026-12-18", before, null, null, null, after);
    }

    private static JsonNode compare(JsonNode source, JsonNode reExport, String status) {
        var report = Helsenorge.run(request(compact(source), compact(reExport)));
        check(report.path("status").asText().equals(status) && report.at("/authoring/status").asText().equals(status));
        check(!report.has("questionnaire") && !report.has("targetSha256") && !report.path("profileAsserted").asBoolean(true)
                && !report.path("productionReady").asBoolean(true));
        return report;
    }

    private static void issue(JsonNode report, String severity, String document, String pointer, String code) {
        for (var row : report.path("issues")) {
            if (severity.equals(row.path("severity").asText()) && code.equals(row.path("code").asText())
                    && document.equals(row.path("document").asText()) && pointer.equals(row.path("pointer").asText())) {
                checks++;
                return;
            }
        }
        throw new AssertionError("Missing " + code + " at " + document + pointer);
    }

    private static void changed(ObjectNode source, String pointer, String code, Consumer<ObjectNode> change) {
        ObjectNode target = source.deepCopy();
        change.accept(target);
        issue(compare(source, target, "blocked"), "error", "reExport", pointer, code);
    }

    private static JsonNode observed(String name) throws Exception {
        return compare(read("authoring/" + name + "-input"), read("authoring/" + name + "-output"), "blocked");
    }

    private static void observations() throws Exception {
        var shortTags = observed("short");
        check(shortTags.at("/authoring/sourceVariants").size() == 3 && shortTags.at("/authoring/reExportVariants").size() == 1);
        issue(shortTags, "error", "reExport", "/meta/security", "ACCESS_POLICY_UNRESOLVED");
        issue(shortTags, "error", "reExport", "/meta/security", "AUTHORING_SECURITY_CHANGED");
        issue(shortTags, "error", "source", NB + "/experimental", "AUTHORING_EXPERIMENTAL_CHANGED");
        var regional = observed("regional");
        var versions = observed("versions");
        var collision = observed("collision");
        var distinct = observed("distinct");
        for (String p : List.of(NN, EN)) {
            issue(shortTags, "error", "source", p + "/language", "AUTHORING_VARIANT_MISSING");
            issue(regional, "error", "reExport", p + "/name", "AUTHORING_NAME_CHANGED");
            issue(versions, "error", "source", p + "/version", "AUTHORING_MIXED_VERSIONS");
            issue(versions, "error", "reExport", p + "/version", "AUTHORING_VERSION_CHANGED");
            issue(collision, "error", "reExport", p + OPTION + "/valueCoding/display", "AUTHORING_DISPLAY_CHANGED");
            for (var report : List.of(collision, distinct))
                issue(report, "error", "source", p + OPTION + "/initialSelected", "AUTHORING_INITIAL_SELECTED_CHANGED");
        }
        check(!distinct.toString().contains("AUTHORING_CODE_COLLISION") && !distinct.toString().contains("AUTHORING_DISPLAY_CHANGED"));
        var blocked = read("authoring/regional-output");
        issue(compare(blocked, blocked, "blocked"), "error", "source", NB + "/meta/security", "ACCESS_POLICY_UNRESOLVED");
    }

    private static void containers(ObjectNode bundle) {
        var same = compare(bundle, bundle, "review");
        check(!same.toString().contains("AUTHORING_NYNORSK_MISSING"));
        check(same.at("/authoring/sourceVariants/1/compactSha256").asText().equals(Bridge.sha256(compact(bundle.at(NN)))));
        check(same.at("/authoring/reExportVariants/2/language").asText().equals("en-GB"));
        changed(bundle, "", "AUTHORING_SEARCHSET_REQUIRED", b -> b.put("type", "collection"));
        changed(bundle, "", "AUTHORING_SEARCHSET_REQUIRED", b -> b.putArray("link"));
        changed(bundle, "/entry/1", "AUTHORING_ENTRY_UNSUPPORTED", b -> object(b, "/entry/1").putObject("request"));
        changed(bundle, "/total", "AUTHORING_TOTAL_INVALID", b -> b.put("total", 2));
        changed(bundle, "/total", "AUTHORING_TOTAL_CHANGED", b -> b.put("total", 3));
        changed(bundle, "/entry", "AUTHORING_ENTRIES", b -> b.putArray("entry"));
        changed(bundle, "/entry", "AUTHORING_ENTRIES", b -> {
            while (array(b, "/entry").size() < 17) array(b, "/entry").addObject();
        });
        changed(bundle, NN, "AUTHORING_QUESTIONNAIRE_REQUIRED", b -> object(b, NN).put("resourceType", "Task"));
        changed(bundle, "/entry", "AUTHORING_VARIANT_ORDER_CHANGED", b -> array(b, "/entry").add(array(b, "/entry").remove(0)));
        changed(bundle, NN + "/id", "AUTHORING_DUPLICATE_ID", b -> object(b, NN).set("id", b.at(NB + "/id")));
        changed(bundle, NN + "/url", "AUTHORING_DUPLICATE_CANONICAL", b -> object(b, NN).set("url", b.at(NB + "/url")));
        changed(bundle, NN + "/language", "AUTHORING_DUPLICATE_LANGUAGE", b -> object(b, NN).put("language", "NB-no"));
        changed(bundle, NN + "/language", "Q_LANGUAGE_REQUIRED", b -> object(b, NN).remove("language"));
        changed(bundle, NN + "/language", "AUTHORING_VARIANT_ADDED", b -> object(b, NN).put("language", "nn"));
        changed(bundle, NN + "/language", "AUTHORING_VARIANT_ADDED", b -> object(b, NN).put("language", "nn-no"));
        var split = bundle.deepCopy();
        object(split, NN + FIRST).put("required", true);
        issue(compare(split, split, "blocked"), "error", "source", NN, "AUTHORING_VARIANT_STRUCTURE");
    }

    private static void items(ObjectNode q) {
        var same = compare(q, q, "review");
        for (String code : List.of("AUTHORING_ACCESS_REVIEW", "AUTHORING_MODULE_PROVENANCE_REVIEW",
                "AUTHORING_BILINGUAL_REVIEW", "AUTHORING_NYNORSK_MISSING"))
            issue(same, "warning", "source", "", code);
        issue(same, "warning", "source", GROUP + "/item/1", "AUTHORING_TEXT_LIMIT_REVIEW");
        changed(q, "/id", "AUTHORING_ID_REQUIRED", n -> n.remove("id"));
        changed(q, "/id", "AUTHORING_ID_CHANGED", n -> n.put("id", "changed"));
        changed(q, "/url", "AUTHORING_URL_CHANGED", n -> n.put("url", "https://example.org/changed"));
        changed(q, "/status", "AUTHORING_STATUS_CHANGED", n -> n.put("status", "active"));
        changed(q, "/title", "AUTHORING_TEXT_CHANGED", n -> n.put("title", "Changed"));
        changed(q, FIRST + "/text", "AUTHORING_TEXT_CHANGED", n -> object(n, FIRST).put("text", "Changed"));
        changed(q, FIRST + "/type", "AUTHORING_STRUCTURE_CHANGED", n -> object(n, FIRST).put("type", "string"));
        changed(q, FIRST + "/linkId", "AUTHORING_STRUCTURE_CHANGED", n -> object(n, FIRST).put("linkId", "moved"));
        changed(q, FIRST + "/linkId", "AUTHORING_STRUCTURE_CHANGED", n ->
                array(n, GROUP + "/item").add(array(n, GROUP + "/item").remove(0)));
        ObjectNode moved = q.deepCopy();
        array(moved, "/item/0/item").add(array(moved, GROUP + "/item").remove(1));
        issue(compare(q, moved, "blocked"), "error", "source", GROUP + "/item", "AUTHORING_STRUCTURE_CHANGED");
        changed(q, FIRST + "/initial", "AUTHORING_INITIAL_CHANGED", n ->
                object(n, FIRST).putArray("initial").addObject().put("valueBoolean", false));
        for (String key : List.of("required", "repeats", "readOnly"))
            changed(q, FIRST + "/" + key, "AUTHORING_CONSTRAINT_CHANGED", n -> object(n, FIRST).put(key, true));
        changed(q, FIRST + "/extension", "AUTHORING_EXTENSION_CHANGED", n ->
                object(n, FIRST).putArray("extension").addObject().put("url", "https://example.org/unknown"));
        ObjectNode repeated = q.deepCopy();
        object(repeated, GROUP).put("repeats", true);
        issue(compare(repeated, repeated, "review"), "warning", "source", GROUP, "AUTHORING_REPEAT_LIMIT_REVIEW");
    }

    private static void choices(ObjectNode q) {
        check(!compare(q, q, "review").toString().contains("AUTHORING_TEXT_LIMIT_REVIEW"));
        for (String key : List.of("system", "code", "version"))
            changed(q, CODE + "/" + key, "AUTHORING_CODING_CHANGED", n ->
                    object(n, CODE).put(key, "system".equals(key) ? "https://example.org/other" : "other"));
        changed(q, CODE + "/userSelected", "AUTHORING_CODING_CHANGED", n -> object(n, CODE).put("userSelected", false));
        changed(q, "/item/0/answerOption/0/initialSelected", "AUTHORING_INITIAL_SELECTED_CHANGED", n ->
                object(n, "/item/0/answerOption/0").put("initialSelected", false));
        ObjectNode removed = q.deepCopy();
        array(removed, "/item/0/answerOption").remove(1);
        issue(compare(q, removed, "blocked"), "error", "source", "/item/0/answerOption", "AUTHORING_OPTIONS_CHANGED");
        changed(q, "/item/1/maxLength", "AUTHORING_CONSTRAINT_CHANGED", n -> object(n, "/item/1").put("maxLength", 99));
        changed(q, "/item/1/enableWhen", "AUTHORING_CONSTRAINT_CHANGED", n ->
                object(n, "/item/1/enableWhen/0").put("operator", "!="));
        ObjectNode collision = q.deepCopy();
        String second = "/item/0/answerOption/1/valueCoding";
        object(collision, second).put("system", "https://example.org/other").put("code", "call");
        issue(compare(collision, collision, "blocked"), "error", "source", second + "/code", "AUTHORING_CODE_COLLISION");
        ObjectNode decimal = q.deepCopy();
        object(decimal, "/item/0").put("type", "decimal").remove("answerOption");
        object(decimal, "/item/1/enableWhen/0").put("answerDecimal", new BigDecimal("1.20")).remove("answerCoding");
        compare(decimal, decimal, "review");
        changed(decimal, "/item/1/enableWhen", "AUTHORING_CONSTRAINT_CHANGED", n ->
                object(n, "/item/1/enableWhen/0").put("answerDecimal", new BigDecimal("1.2")));
    }

    private static void replay(ObjectNode q) {
        byte[] source = compact(q), after = (" " + q).getBytes(UTF_8);
        var request = request(source, after);
        var report = Helsenorge.run(request);
        check(report.path("sourceSha256").asText().equals(Bridge.sha256(source)));
        check(report.path("reExportSha256").asText().equals(Bridge.sha256(after)));
        check(report.at("/authoring/sourceVariants").equals(report.at("/authoring/reExportVariants")));
        Arrays.fill(after, (byte) 0);
        check(Helsenorge.verify(request, compact(report)) && !Helsenorge.verify(request(source, source), compact(report)));
        ObjectNode reordered = q.deepCopy();
        reordered.set("resourceType", reordered.remove("resourceType"));
        compare(q, reordered, "review");
        ObjectNode privateInput = q.deepCopy();
        privateInput.put("language", "en-x-PRIVATE").put("title", "PRIVATE");
        ObjectNode target = privateInput.deepCopy();
        object(target, FIRST).put("PRIVATE/key~", "PRIVATE");
        var result = compare(privateInput, target, "blocked");
        issue(result, "error", "reExport", FIRST, "AUTHORING_OTHER_CHANGED");
        check(!result.toString().contains("PRIVATE") && !result.toString().contains(q.path("id").asText()));
        var invalid = Helsenorge.run(request(source, "{\"id\":1,\"id\":2}".getBytes(UTF_8)));
        check(invalid.path("status").asText().equals("blocked") && !invalid.has("authoring"));
    }
}
