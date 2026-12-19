package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;

import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.HexFormat;
import java.util.List;
import java.util.Map;
import java.util.function.Consumer;

import static java.nio.charset.StandardCharsets.UTF_8;

/** Synthetic definitions only. These checks do not validate FHIR conformance. */
public final class ConversionTests {
    private static final String DATE = "2024-02-29";
    private static final String GROUP = "/tree/children/0";
    private static final String CHILDREN = GROUP + "/children";
    private static final String FLAG = CHILDREN + "/0";
    private static final String NOTE = CHILDREN + "/1";
    private static final String READING = CHILDREN + "/3";
    private static final String SENTINEL = "synthetic-sensitive-marker";
    private static final List<String> failures = new ArrayList<>();
    private static int checks;

    public static void main(String[] args) throws Exception {
        byte[] simple = JsonIO.read(Path.of("examples/poc/template.json"));
        byte[] measurements = JsonIO.read(Path.of("examples/conversion/measurements.json"));
        ObjectNode extended = Conversions.convert(measurements, "extended", DATE);
        ObjectNode strict = Conversions.convert(measurements, "strict", DATE);
        envelope(extended, measurements, "extended", 7, 6);
        envelope(strict, measurements, "strict", 7, 0);
        check(strict.get("canonical").equals(extended.get("canonical")), "same model across modes");
        check(extended.toString().equals(Conversions.convert(measurements, "extended", DATE).toString()),
                "deterministic output bytes");
        projection(extended);
        evidence(extended, measurements);
        envelopeMutations(extended, strict, measurements);
        identity(simple);
        omissions(simple);
        malformed(simple, measurements);

        if (!failures.isEmpty()) throw new AssertionError("Failed checks: " + failures);
        System.out.println("Java conversion checks passed: " + checks);
    }

    private static void check(boolean value, String label) {
        checks++;
        if (!value) failures.add(label);
    }

    private static byte[] bytes(JsonNode value) { return value.toString().getBytes(UTF_8); }
    private static ObjectNode object(JsonNode value, String path) { return (ObjectNode) value.requiredAt(path); }
    private static ArrayNode array(JsonNode value, String path) { return (ArrayNode) value.requiredAt(path); }
    private static String digest(byte[] data) throws Exception {
        return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(data));
    }

    private static JsonNode find(JsonNode rows, String key, String value) {
        for (var row : rows) if (row.path(key).asText().equals(value)) return row;
        throw new AssertionError("Expected row for " + key + " = " + value);
    }

    private static JsonNode loss(JsonNode result, String code) {
        return find(result.at("/report/losses"), "code", code);
    }

    private static void envelope(JsonNode result, byte[] input, String mode, int total, int projected) throws Exception {
        boolean blocked = projected == 0;
        check(SchemaChecks.validate("conversion", result).isEmpty(), "envelope schema");
        var model = result.required("canonical");
        check(Bridge.validate("model", model).isEmpty(), "canonical shape and invariants");
        var source = JsonIO.MAPPER.readTree(input);
        var report = result.required("report");
        check(ConversionWarning.outcome().equals(report.path("operationOutcome")), "conversion warning");
        check(!model.toString().contains(ConversionWarning.CODE)
                && !result.path("questionnaire").toString().contains(ConversionWarning.CODE), "report only");
        check(report.path("mode").asText().equals(mode), "requested mode");
        check(report.path("status").asText().equals(blocked ? "blocked" : "review"), "honest disposition");
        check(report.at("/coverage/semantic/status").asText().equals("not-assessed"), "unassessed meaning");
        check(report.at("/validation/status").asText().equals("not-run"), "no external validation claim");
        check(report.required("conformanceClaims").isEmpty(), "no conformance claims");
        check(report.at("/source/version").asText().equals("2.3")
                && report.at("/target/version").asText().equals("4.0.1"), "pinned versions");
        check(digest(input).equals(report.at("/source/sha256").asText())
                && digest(input).equals(model.at("/sources/0/sha256").asText()), "original source bytes");
        check(digest(bytes(model)).equals(report.path("canonicalSha256").asText()), "canonical digest");
        for (var construct : model.required("constructs")) {
            check(digest(construct.required("payload").asText().getBytes(UTF_8))
                    .equals(construct.path("sha256").asText()), "preserved payload digest");
        }
        check(result.has("questionnaire") != blocked && report.path("target").has("sha256") != blocked,
                "only emitted targets have a digest");
        if (!blocked) check(digest(bytes(result.get("questionnaire"))).equals(report.at("/target/sha256").asText()),
                "questionnaire digest");
        loss(result, "WEB_TEMPLATE_RM_INCOMPLETE");
        for (var issue : report.required("losses")) {
            var document = issue.path("document").asText().equals("source") ? source : model;
            check(!document.at(issue.required("pointer").asText()).isMissingNode(), "resolvable loss pointer");
        }

        var counts = report.at("/coverage/structural");
        check(counts.path("total").asInt() == total && counts.path("projected").asInt() == projected
                && counts.path("metadataOnly").asInt() == total - projected, "structural totals");
        var rows = result.requiredAt("/manifest/nodes");
        var nodes = model.requiredAt("/clinical/nodes");
        var forms = model.requiredAt("/form/items");
        check(nodes.size() == total && rows.size() == total, "every source node accounted for");
        var seen = new HashSet<String>();
        var pointers = new HashSet<String>();
        var links = new HashSet<String>();
        for (var row : rows) {
            String pointer = row.required("pointer").asText();
            String id = row.required("sourceId").asText();
            var clinical = find(nodes, "id", id);
            check(seen.add(id) && pointers.add(pointer), "unique node and pointer");
            check(source.requiredAt(pointer).required("rmType").equals(row.path("rmType"))
                    && clinical.required("rmClass").equals(row.path("rmType"))
                    && clinical.requiredAt("/sourceRefs/0/pointer").asText().equals(pointer), "source lineage");
            if (row.path("disposition").asText().equals("metadata-only")) {
                check(!row.has("linkId") && !row.has("formId") && !row.has("type"), "no phantom links");
            } else {
                String formId = row.required("formId").asText();
                String link = row.required("linkId").asText();
                check(links.add(link) && find(forms, "id", formId).path("linkId").asText().equals(link),
                        "unique form link");
                check(model.required("bindings").valueStream().anyMatch(binding ->
                        id.equals(binding.at("/sourceRefs/0").asText())
                        && formId.equals(binding.at("/targetRefs/0").asText())
                        && binding.at("/approval/status").asText().equals("draft")), "explicit draft binding");
            }
        }
        var emitted = result.path("questionnaire").findValuesAsText("linkId");
        check(links.size() == projected && emitted.size() == projected && links.containsAll(emitted),
                "manifest links exactly match emitted items");
    }

    private static void projection(JsonNode result) {
        var q = result.required("questionnaire");
        check(q.path("resourceType").asText().equals("Questionnaire") && q.path("status").asText().equals("draft")
                && q.path("experimental").asBoolean(), "experimental draft");
        check(q.path("language").asText().equals("en")
                && q.path("title").asText().equals("Synthetic equipment checks"), "source-language title");
        for (String field : List.of("meta", "extension", "code", "system", "answerValueSet", "answerOption",
                "initial", "enableWhen", "definition")) check(q.findValues(field).isEmpty(), "no invented " + field);

        var root = q.requiredAt("/item/0");
        var group = root.requiredAt("/item/0");
        check(root.path("required").asBoolean() && !root.path("repeats").asBoolean(), "single root");
        check(!group.path("required").asBoolean() && group.path("repeats").asBoolean(), "optional repeated group");
        var questions = group.required("item");
        check(questions.findValuesAsText("type").equals(List.of("boolean", "text", "integer", "quantity")),
                "supported types only, in input order");
        for (var question : questions) {
            check(!question.required("required").asBoolean(), "WT min does not prove value existence");
            check(question.path("repeats").asBoolean() == question.path("type").asText().equals("text"),
                    "only the text field repeats");
        }
        var nodes = result.requiredAt("/canonical/clinical/nodes");
        for (var node : nodes) {
            check(node.at("/semantics/status").asText().equals("unresolved") && !node.has("existence")
                    && !node.has("cardinality"), "no invented semantics or RM constraints");
        }
        check(find(nodes, "rmClass", "EVALUATION").at("/occurrences/max").isNull(), "unbounded max");
        check(find(nodes, "rmClass", "DV_TEXT").at("/occurrences/max").asInt() == 3, "finite max");
        var units = find(nodes, "rmClass", "DV_QUANTITY").requiredAt("/quantity/units");
        var first = find(units, "symbol", "u");
        var second = find(units, "symbol", "v");
        check(units.size() == 2 && units.findValues("system").isEmpty() && units.findValues("code").isEmpty(),
                "two unqualified symbols");
        check(first.at("/range/min/value").asText().equals("-0.0100")
                && first.at("/range/max/value").asText().equals("1.000000000000000001")
                && first.at("/range/min/inclusive").asBoolean() && !first.at("/range/max/inclusive").asBoolean(),
                "sign, scale, high precision and endpoint flags");
        check(second.at("/range/min/value").asText().equals("30")
                && second.at("/range/max/value").asText().equals("60")
                && !second.at("/range/min/inclusive").asBoolean() && second.at("/range/max/inclusive").asBoolean(),
                "second unit has its own limits");
        check(first.at("/precision/min").asInt() == 2 && first.at("/precision/max").asInt() == 2
                && second.requiredAt("/precision/min").asInt() == 0 && second.at("/precision/max").asInt() == 1,
                "per-unit precision");
        check(loss(result, "WT_UNSUPPORTED_RM_CLASS").path("required").asBoolean(), "mandatory coded field loss");
        check(result.at("/canonical/constructs").toString().contains("at0008")
                && !q.toString().contains("at0008"), "unmapped local code stays in source evidence");
        for (String code : List.of("FINITE_OCCURRENCES_NOT_EXPORTED", "COUNT_DOMAIN_NARROWER",
                "QUANTITY_CONSTRAINTS_NOT_EXPORTED")) {
            check(loss(result, code).path("document").asText().equals("canonical"), "canonical loss " + code);
        }
        loss(result, "WT_OCCURRENCE_NOT_VALUE_EXISTENCE");
    }

    private static void evidence(JsonNode result, byte[] input) {
        var source = JsonIO.parseWebTemplate(input);
        var constructs = result.requiredAt("/canonical/constructs");
        check(constructs.size() == 8, "one compact payload for the envelope and each source node");
        var pointers = new HashSet<String>();
        for (var construct : constructs) {
            String pointer = construct.requiredAt("/sourceRefs/0/pointer").asText();
            var original = object(source, pointer).deepCopy();
            original.remove(pointer.isEmpty() ? "tree" : "children");
            String payload = construct.required("payload").asText();
            check(pointers.add(pointer) && JsonIO.parseWebTemplate(payload.getBytes(UTF_8)).equals(original),
                    "all original fields other than child placement");
            if (pointer.equals(READING)) {
                check(payload.contains("-0.0100") && payload.contains("1.000000000000000001"),
                        "exact non-exponent decimal payload");
            }
        }
        var measurement = find(result.at("/canonical/clinical/nodes"), "rmClass", "DV_QUANTITY");
        check(measurement.at("/sourceRefs/1/pointer").asText().equals("bench/trial/reading")
                && measurement.at("/sourceRefs/1/syntax").asText().equals("web-template-path")
                && measurement.at("/sourceRefs/2/pointer").equals(source.at(READING + "/aqlPath"))
                && measurement.at("/sourceRefs/2/syntax").asText().equals("aql-path"),
                "WT path and AQL locators are distinct");
    }

    private static void invalidShape(ObjectNode value, Consumer<ObjectNode> mutation) {
        var copy = value.deepCopy();
        mutation.accept(copy);
        var errors = SchemaChecks.validate("conversion", copy);
        check(!errors.isEmpty() && !errors.getFirst().endsWith(":unavailable"), "invalid envelope rejected");
    }

    private static void envelopeMutations(ObjectNode review, ObjectNode blocked, byte[] input) throws Exception {
        var warning = ConversionWarning.outcome();
        warning.remove("issue");
        check(!warning.equals(ConversionWarning.outcome()), "fresh per caller");
        invalidShape(blocked, r -> object(r, "/report").remove("operationOutcome"));
        invalidShape(review, r -> object(r, "/report/operationOutcome/issue/0").put("severity", "information"));
        var omitted = review.deepCopy();
        object(omitted, "/report").remove("operationOutcome");
        check(!Conversions.verify(input, bytes(omitted)), "missing warning fails replay");
        invalidShape(blocked, r -> r.set("questionnaire", review.get("questionnaire")));
        invalidShape(blocked, r -> object(r, "/report/target").put("sha256", "0".repeat(64)));
        invalidShape(blocked, r -> object(r, "/manifest/nodes/0").put("linkId", "phantom"));
        invalidShape(review, r -> r.remove("questionnaire"));
        invalidShape(review, r -> object(r, "/report").put("mode", "strict"));
        invalidShape(review, r -> object(r, "/report/target").remove("sha256"));
        invalidShape(review, r -> array(r, "/report/losses").removeAll());
        invalidShape(review, r -> object(r, "/report/losses/0").put("document", "other"));
        invalidShape(review, r -> array(r, "/report/conformanceClaims").add("valid"));

        check(Conversions.verify(input, bytes(review)) && Conversions.verify(input, bytes(blocked)),
                "replay both dispositions");
        String summary = Conversions.explain(input, bytes(review));
        check(summary.contains(ConversionWarning.TEXT), "warning in summary");
        check(summary.contains("6/7") && summary.contains("review") && summary.contains("not assessed")
                && summary.contains("WT_UNSUPPORTED_RM_CLASS") && !summary.contains("Synthetic equipment checks"),
                "summary includes coverage and limitations without source labels");
        check(Conversions.explain(input, bytes(blocked)).contains("0/7"), "strict summary");
        var forged = review.deepCopy();
        object(forged, "/report/coverage/structural").put("total", 8);
        refuses("unverified summary", () -> Conversions.explain(input, bytes(forged)));
        byte[] reformatted = (" " + new String(input, UTF_8)).getBytes(UTF_8);
        check(!Conversions.verify(reformatted, bytes(review)), "replay requires exact source bytes");
        for (Consumer<ObjectNode> mutate : List.<Consumer<ObjectNode>>of(
                r -> object(r, "/report/coverage/structural").put("total", 8),
                r -> object(r, "/manifest/nodes/0").put("pointer", GROUP),
                r -> array(r, "/report/losses").remove(0),
                r -> object(r, "/report/mappingPolicy").put("sha256", "0".repeat(64)),
                r -> object(r, "/canonical/metadata/title/0").put("text", "Altered"),
                r -> object(r, "/questionnaire/item/0").put("text", "Altered"))) {
            var copy = review.deepCopy();
            mutate.accept(copy);
            object(copy, "/report").put("canonicalSha256", digest(bytes(copy.get("canonical"))));
            object(copy, "/report/target").put("sha256", digest(bytes(copy.get("questionnaire"))));
            check(SchemaChecks.validate("conversion", copy).isEmpty() && !Conversions.verify(input, bytes(copy)),
                    "replay rejects schema-valid tampering even with updated hashes");
        }
    }

    private static byte[] edit(byte[] source, Consumer<ObjectNode> mutate) {
        var copy = (ObjectNode) JsonIO.parseWebTemplate(source);
        mutate.accept(copy);
        return bytes(copy);
    }

    private static Map<String,String> links(JsonNode result) {
        var index = new HashMap<String,String>();
        for (var row : result.requiredAt("/manifest/nodes"))
            index.put(row.required("sourceId").asText(), row.required("linkId").asText());
        return index;
    }

    private static void identity(byte[] simple) throws Exception {
        var baseline = Conversions.convert(simple, "extended", DATE);
        envelope(baseline, simple, "extended", 4, 4);
        var reordered = edit(simple, s -> {
            object(s, NOTE).put("name", "Revised note");
            var children = array(s, CHILDREN);
            children.add(children.remove(0));
        });
        var updated = Conversions.convert(reordered, "extended", DATE);
        check(links(updated).equals(links(baseline)), "labels and order do not change identity");
        check(updated.at("/questionnaire/item/0/item/0/item/0/text").asText().equals("Revised note"),
                "new order and label reach target");
        check(!updated.at("/report/id").equals(baseline.at("/report/id")), "revision changes conversion ID");
        var relabelled = edit(simple, s -> {
            object(s, NOTE).put("name", "Equipment checked");
            array(s, "/languages").add("fr");
            object(s, NOTE).putObject("localizedNames").put("fr", "Contrôle");
        });
        var translated = Conversions.convert(relabelled, "extended", DATE);
        check(links(translated).equals(links(baseline)), "equal labels stay distinct");
        check(translated.get("canonical").toString().contains("Contrôle")
                && !translated.get("questionnaire").toString().contains("Contrôle"), "retain extra language");
        loss(translated, "TRANSLATIONS_NOT_EXPORTED");

        var duplicateLink = object(baseline, "/canonical").deepCopy();
        object(duplicateLink, "/form/items/1").put("linkId", duplicateLink.at("/form/items/0/linkId").asText());
        refuses("duplicate canonical link", () -> FhirR4Exporter.export(duplicateLink));
    }

    private static ObjectNode omitted(byte[] simple, String pointer, String code, Consumer<ObjectNode> edit) {
        var input = edit(simple, s -> edit.accept(object(s, pointer)));
        var result = Conversions.convert(input, "extended", DATE);
        var row = find(result.at("/manifest/nodes"), "pointer", pointer);
        check(row.path("disposition").asText().equals("metadata-only") && !row.has("linkId"),
                "omitted node " + code);
        var issue = loss(result, code);
        check(issue.path("sourceId").equals(row.get("sourceId"))
                && !JsonIO.parseWebTemplate(input).at(issue.required("pointer").asText()).isMissingNode(),
                "traceable omission " + code);
        check(result.at("/report/coverage/structural/projected").asInt() == 3, "preserved sibling " + code);
        return result;
    }

    private static void omissions(byte[] simple) throws Exception {
        var unknown = omitted(simple, NOTE, "WT_UNSUPPORTED_FIELD", n -> n.put(SENTINEL, "opaque"));
        check(unknown.at("/canonical/constructs").toString().contains(SENTINEL)
                && !unknown.get("report").toString().contains(SENTINEL)
                && !unknown.get("questionnaire").toString().contains(SENTINEL), "opaque optional field only in evidence");
        var context = omitted(simple, FLAG, "WT_CONTEXT_REQUIRED", n -> n.put("inContext", true));
        check(context.at("/canonical/context/0/required").asBoolean()
                && context.at("/canonical/context/0/status").asText().equals("unresolved"), "mandatory context");
        omitted(simple, NOTE, "WT_DEPENDENCY_UNSUPPORTED", n -> n.putArray("dependsOn").add("checked"));
        omitted(simple, NOTE, "WT_UNSUPPORTED_RM_CLASS", n -> n.put("rmType", "DV_UNKNOWN"));
        omitted(simple, NOTE, "WT_PROHIBITED", n -> n.put("max", 0));
        omitted(simple, NOTE, "WT_UNSUPPORTED_INPUT", n -> n.remove("inputs"));
        omitted(simple, FLAG, "WT_UNSUPPORTED_INPUT", n -> object(n, "/inputs/0").put("defaultValue", false));
        omitted(simple, FLAG, "WT_UNSUPPORTED_INPUT",
                n -> object(n, "/inputs/0").putArray("list").addObject().put("value", true));

        var terms = edit(simple, s -> object(s, NOTE).putObject("termBindings").putObject("LOCAL")
                .put("value", SENTINEL).put("terminologyId", "LOCAL"));
        var result = Conversions.convert(terms, "extended", DATE);
        loss(result, "WT_TERMINOLOGY_UNMAPPED");
        check(result.get("questionnaire").findValues("code").isEmpty()
                && !result.get("questionnaire").toString().contains(SENTINEL), "no inferred terminology");

        for (var blocked : List.of(edit(simple, s -> s.put(SENTINEL, true)),
                edit(simple, s -> object(s, GROUP).put("inContext", true)))) {
            var empty = Conversions.convert(blocked, "extended", DATE);
            envelope(empty, blocked, "extended", 4, 0);
            loss(empty, "WT_ANCESTOR_OMITTED");
            loss(empty, "NO_SUPPORTED_ITEMS");
        }
    }

    private static void refuses(String reason, Runnable operation) {
        try {
            operation.run();
            check(false, "expected refusal " + reason);
        } catch (IllegalArgumentException ex) {
            check(ex.getCause() == null && ex.getMessage().matches("[a-z][a-z-]*"), "sanitized refusal " + reason);
        }
    }

    private static void malformed(byte[] simple, byte[] measurements) {
        refuses("mode", () -> Conversions.convert(simple, "preview", DATE));
        refuses("calendar", () -> Conversions.convert(simple, "strict", "2023-02-29"));
        for (Consumer<ObjectNode> edit : List.<Consumer<ObjectNode>>of(
                s -> s.put("version", "2.4"),
                s -> s.put("version", 2.3),
                s -> s.put("defaultLanguage", "de"),
                s -> array(s, "/languages").add("EN"),
                s -> object(s, NOTE).put("id", "checked"),
                s -> object(s, NOTE).put("id", "../checked"),
                s -> object(s, NOTE).put("aqlPath", s.at(FLAG + "/aqlPath").asText()).put("nodeId", "at0002"),
                s -> object(s, NOTE).put("aqlPath", "/other[at0003]/value"),
                s -> object(s, NOTE).put("aqlPath", s.at(NOTE + "/aqlPath").asText() + "/../value"),
                s -> object(s, NOTE).put("nodeId", "at9999"),
                s -> object(s, NOTE).put("inContext", "false"),
                s -> object(s, NOTE).put("localizedName", SENTINEL),
                s -> object(s, NOTE).put("min", -1),
                s -> object(s, NOTE).put("min", 2),
                s -> object(s, NOTE).put("max", -2),
                s -> object(s, NOTE).put("max", 1.0),
                s -> object(s, NOTE).put("max", 4294967297L),
                s -> object(s, NOTE).putNull("max"))) {
            byte[] broken = edit(simple, edit);
            refuses("invalid structure", () -> Conversions.convert(broken, "extended", DATE));
        }

        String options = READING + "/inputs/1/list";
        for (Consumer<ObjectNode> edit : List.<Consumer<ObjectNode>>of(
                s -> object(s, options + "/1").put("value", "u").put("label", "u"),
                s -> object(s, options + "/0/validation/range").put("min", 2),
                s -> object(s, options + "/0/validation/precision").put("min", 3),
                s -> object(s, options + "/0/validation/precision").put("max", 2.0))) {
            byte[] broken = edit(measurements, edit);
            refuses("invalid quantity", () -> Conversions.convert(broken, "extended", DATE));
        }

        String input = new String(simple, UTF_8);
        for (String text : List.of(input + " {}", input + " ".repeat(256 * 1024),
                "{\"version\":\"2.3\"," + input.substring(1),
                input.replace("Equipment checked", "\\ud800"),
                input.replace("Equipment checked", "x".repeat(65537)),
                "[".repeat(49) + "]".repeat(49),
                new String(measurements, UTF_8).replace("-0.0100", "1e-9999"))) {
            refuses("unsafe input", () -> Conversions.convert(text.getBytes(UTF_8), "extended", DATE));
        }
        var excess = edit(simple, s -> {
            var children = array(s, CHILDREN);
            for (int i = 0; i < 255; i++) {
                String id = "at" + (1000 + i);
                children.add(object(s, NOTE).deepCopy().put("id", "note" + i).put("nodeId", id)
                        .put("aqlPath", s.at(NOTE + "/aqlPath").asText().replace("at0003", id)));
            }
        });
        refuses("node limit", () -> Conversions.convert(excess, "extended", DATE));
    }
}
