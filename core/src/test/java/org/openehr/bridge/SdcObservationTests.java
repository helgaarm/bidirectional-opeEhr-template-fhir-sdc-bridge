package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.math.BigDecimal;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.HashSet;
import java.util.List;
import java.util.function.Consumer;

import static org.openehr.bridge.Conversions.compact;

/** Release-specific examples, occurrence-level provenance and refusal controls. */
public final class SdcObservationTests {
    private static final String Q = "/questionnaire/item/0/item";
    private static final String ROW = "/response/item/0";
    private static final String ITEMS = ROW + "/item";
    private static final String HEIGHT = ITEMS + "/0/answer/0";
    private static final String QUANTITY = HEIGHT + "/valueQuantity";
    private static final String COUNT = ITEMS + "/1/answer/0";
    private static final String NOTE = ITEMS + "/2/answer/0";
    private static int checks;

    private static void check(boolean valid) {
        if (!valid) throw new AssertionError("Observation check " + checks);
        checks++;
    }

    private static ObjectNode object(JsonNode n, String pointer) { return (ObjectNode) n.at(pointer); }
    private static ArrayNode array(JsonNode n, String pointer) { return (ArrayNode) n.at(pointer); }

    private static ObjectNode read(String name) throws Exception {
        var file = Path.of("examples/sdc/observations", name + ".json");
        return (ObjectNode) JsonIO.parseDefinition(JsonIO.read(file));
    }

    private static void refused(ObjectNode base, String expected, Consumer<ObjectNode> change) {
        var input = base.deepCopy();
        change.accept(input);
        try {
            SdcObservations.run(input);
            throw new AssertionError("Expected " + expected);
        } catch (IllegalArgumentException ex) {
            check(expected.equals(ex.getMessage()) && ex.getCause() == null);
        }
    }

    private static void golden(ObjectNode request, ObjectNode expected) {
        byte[] original = compact(request);
        var result = SdcObservations.run(request);
        check(Arrays.equals(original, compact(request)));
        check(Arrays.equals(compact(result), compact(SdcObservations.run(request))));
        var bundle = result.get("resource");
        check(Arrays.equals(compact(expected), compact(bundle)));
        check("171.20".equals(bundle.at("/entry/0/resource/valueQuantity/value").asText()));
        check(bundle.at("/entry/1/resource/valueInteger").isInt()
                && bundle.at("/entry/1/resource/valueInteger").intValue() == 0);
        for (String part : List.of("questionnaire", "mapping", "response", "context"))
            check(result.at("/metadata/" + part + "Sha256").textValue().equals(SdcBridge.fingerprint(request.get(part))));
        check(result.at("/metadata/observations").intValue() == 3);
        check(result.at("/metadata/excludedAnswers").intValue() == 3);
        check(result.get("trace").size() == 7);
        for (var row : result.get("trace")) {
            var source = request.at(row.get("sourcePointer").textValue());
            check(!source.isMissingNode());
            var rule = request.at(row.get("mappingPointer").textValue());
            var question = request.at(row.get("questionnairePointer").textValue());
            check(rule.get("linkId").equals(question.get("linkId")));
            switch (row.get("disposition").textValue()) {
                case "preview-create" -> {
                    String pointer = row.get("targetPointer").textValue();
                    check(Arrays.equals(compact(source), compact(bundle.at(pointer))));
                    var obs = bundle.at(pointer.substring(0, pointer.lastIndexOf('/')));
                    var coding = request.at(row.get("codePointer").textValue());
                    check(coding.equals(obs.at("/code/coding/0")) && coding.equals(rule.get("coding")));
                    check(request.at(row.get("effectivePointer").textValue()).equals(obs.get("effectiveDateTime")));
                    check(!obs.get("effectiveDateTime").equals(request.at("/response/authored")));
                    check(obs.at("/derivedFrom/0/reference").equals(request.at("/context/response")));
                }
                case "omitted-optional" -> check(!row.has("targetPointer")
                        && "steps".equals(rule.get("linkId").textValue()) && source == request.at("/response/item/1"));
                case "excluded-by-mapping" -> check(!row.has("targetPointer")
                        && "remark".equals(rule.get("linkId").textValue()) && source.isTextual());
                default -> throw new AssertionError("Unknown trace disposition");
            }
        }
        for (var pointer : result.at("/metadata/provenance")) check(!request.at(pointer.textValue()).isMissingNode());
        for (var warning : result.get("warnings")) check(warning.textValue().matches("[A-Z0-9_]+"));
        check(!result.toString().contains("Indoor measurement"));
        check(!result.get("trace").toString().contains("171.20"));
        object(bundle, "/entry/0/resource/valueQuantity").put("value", 10);
        object(bundle, "/entry/1/resource/code/coding/0").removeAll();
        check(Arrays.equals(original, compact(request)));
    }

    private static void groups(ObjectNode base) {
        var request = base.deepCopy();
        var groups = object(request, "/response").putArray("item");
        var times = object(request, "/context").putArray("readings");
        for (int i = 0; i < 16; i++) {
            String id = "reading-" + (16 - i);
            var group = object(base, ROW).deepCopy().put("id", id);
            object(group, "/item/0/answer/0/valueQuantity").put("value", BigDecimal.valueOf(12000L + i, 4));
            object(group, "/item/1/answer/0").put("valueInteger", i);
            var children = array(group, "/item");
            children.remove(2);
            if (i % 2 == 1) children.remove(1);
            groups.add(group);
            times.addObject().put("readingId", id).put("effectiveDateTime", "2026-12-18T09:00:" + (10 + i) + "Z");
        }
        var result = SdcObservations.run(request);
        var entries = result.at("/resource/entry");
        check(entries.size() == 24 && result.at("/metadata/excludedAnswers").intValue() == 0);
        check(!result.get("warnings").toString().contains("REMARKS_EXCLUDED"));
        var names = new HashSet<String>();
        int index = 0;
        for (int i = 0; i < groups.size(); i++) {
            for (var child : groups.get(i).get("item")) {
                var entry = entries.get(index++);
                check(names.add(entry.get("fullUrl").textValue()));
                check("POST".equals(entry.at("/request/method").textValue()));
                check("Observation".equals(entry.at("/request/url").textValue()));
                var obs = entry.get("resource");
                check(!obs.has("id") && obs.get("effectiveDateTime").equals(times.get(i).get("effectiveDateTime")));
                if (child.get("linkId").textValue().equals("height"))
                    check(BigDecimal.valueOf(12000L + i, 4).equals(obs.at("/valueQuantity/value").decimalValue()));
                else check(obs.get("valueInteger").intValue() == i);
            }
        }
        refused(request, "OBS_READINGS", r -> {
            array(r, "/response/item").add(base.at(ROW).deepCopy());
            array(r, "/context/readings").add(base.at("/context/readings/0").deepCopy());
        });
    }

    private static void definitions(ObjectNode base, ObjectNode other) {
        refused(base, "OBS_RELEASE", r -> r.put("sdcVersion", "latest"));
        refused(base, "OBS_MAPPING", r -> r.set("sdcVersion", other.get("sdcVersion")));
        refused(base, "OBS_MAPPING", r -> object(r, "/mapping").put("version", "1.0.1"));
        refused(base, "OBS_MAPPING", r -> object(r, "/mapping/items/2").put("target", "valueString"));
        refused(base, "OBS_MAPPING", r -> {
            object(r, "/mapping/items/0/coding").put("code", "OTHER");
            object(r, Q + "/0/code/0").put("code", "OTHER");
        });
        refused(base, "OBS_QUESTIONNAIRE", r -> r.set("questionnaire", other.get("questionnaire")));
        refused(base, "OBS_QUESTIONNAIRE", r -> object(r, Q + "/0").remove("code"));
        refused(base, "OBS_QUESTIONNAIRE", r -> object(r, Q + "/0").remove("extension"));
        refused(base, "OBS_QUESTIONNAIRE", r -> object(r, Q + "/0/code/0").put("version", "2.0.0"));
        refused(base, "OBS_QUESTIONNAIRE", r -> array(r, Q + "/0/code").add(r.at(Q + "/1/code/0")));
        refused(base, "OBS_QUESTIONNAIRE", r -> object(r, Q + "/0").put("text", "Step count"));
        refused(base, "OBS_QUESTIONNAIRE", r -> object(r, Q + "/1").put("linkId", "height"));
        refused(base, "OBS_QUESTIONNAIRE", r -> object(r, Q + "/1").set("extension", other.at(Q + "/1/extension")));
        refused(base, "OBS_QUESTIONNAIRE", r -> object(r, Q + "/1/extension/0").put("valueCode", "component"));
        refused(base, "OBS_QUESTIONNAIRE", r -> object(r, Q + "/1/extension/0").put("valueBoolean", false));
        refused(base, "OBS_QUESTIONNAIRE", r -> object(r, Q + "/2").set("extension", r.at(Q + "/0/extension")));
        refused(base, "OBS_QUESTIONNAIRE", r -> object(r, "/questionnaire").putArray("modifierExtension"));
    }

    private static void origin(ObjectNode base) {
        for (String key : List.of("mapping", "questionnaire", "response", "context", "sdcVersion"))
            refused(base, "OBS_SHAPE", r -> r.remove(key));
        for (String key : List.of("origin", "observationStatus", "response", "issued", "subject", "performer", "readings"))
            refused(base, "OBS_SHAPE", r -> object(r, "/context").remove(key));
        for (String path : List.of("", "/response", "/context", "/context/readings/0", "/response/author",
                "/response/subject", "/response/meta", ROW, ITEMS + "/1", HEIGHT, NOTE, QUANTITY))
            refused(base, "OBS_SHAPE", r -> object(r, path).put("modifierExtension", "DO_NOT_ECHO"));
        refused(base, "OBS_RESPONSE", r -> object(r, "/response").put("questionnaire",
                r.at("/questionnaire/url").textValue()));
        refused(base, "OBS_RESPONSE", r -> object(r, "/response/meta").put("versionId", "2"));
        refused(base, "OBS_RESPONSE", r -> object(r, "/context").put("response", "https://example.org/QR"));
        refused(base, "OBS_REFERENCE", r -> {
            object(r, "/response/subject").put("reference", "Patient/other");
            object(r, "/context").put("subject", "Patient/other");
        });
        refused(base, "OBS_REFERENCE", r -> object(r, "/response/author").put("reference", "Practitioner/other"));
        refused(base, "OBS_REFERENCE", r -> object(r, "/context").put("performer", "Practitioner/other"));
        refused(base, "OBS_CONTEXT", r -> object(r, "/context").put("issued", "2026-12-18T10:30:00Z"));
        refused(base, "OBS_CONTEXT", r -> object(r, "/context").put("origin", "existing-observation"));
        refused(base, "OBS_CONTEXT", r -> object(r, "/context").put("observationStatus", "amended"));
        for (String status : List.of("amended", "stopped", "in-progress", "entered-in-error"))
            refused(base, "OBS_CONTEXT", r -> object(r, "/response").put("status", status));
        for (String t : List.of("2026", "2026-03-01", "2026-02-29T11:00:00Z", "2026-02-01T25:00:00Z",
                "2026-02-01T10:00:00-00:00", "2026-12-18T10:00:00+14:01", "2026-02-01T10:00:00"))
            refused(base, "OBS_TIME", r -> object(r, "/context/readings/0").put("effectiveDateTime", t));
        refused(base, "OBS_EFFECTIVE_AFTER_ISSUE", r -> object(r, "/context/readings/0")
                .put("effectiveDateTime", "2026-12-18T09:30:01Z"));
        refused(base, "OBS_READINGS", r -> array(r, "/context/readings").remove(0));
        refused(base, "OBS_READING_ID", r -> object(r, "/context/readings/1").put("readingId", "reading-1"));
        refused(base, "OBS_READING_ID", r -> {
            object(r, ROW).put("id", "reading-2");
            object(r, "/context/readings/0").put("readingId", "reading-2");
        });
    }

    private static void answers(ObjectNode base) {
        refused(base, "OBS_GROUP", r -> object(r, ROW).put("linkId", "unknown"));
        refused(base, "OBS_TEXT", r -> object(r, ITEMS + "/1").put("text", "NOT_A_STEP_COUNT"));
        refused(base, "OBS_REQUIRED_OR_ORDER", r -> array(r, "/response/item/1/item").remove(0));
        refused(base, "OBS_UNKNOWN_DUPLICATE_OR_ORDER", r -> array(r, ITEMS).add(r.at(ITEMS + "/0")));
        refused(base, "OBS_UNKNOWN_DUPLICATE_OR_ORDER", r -> array(r, ITEMS).insert(1, r.at(ITEMS + "/2")));
        refused(base, "OBS_CARDINALITY", r -> array(r, ITEMS + "/0/answer").add(r.at(HEIGHT)));
        refused(base, "OBS_CARDINALITY", r -> array(r, ITEMS + "/1/answer").removeAll());
        refused(base, "OBS_CARDINALITY", r -> {
            var notes = array(r, ITEMS + "/2/answer");
            while (notes.size() < 9) notes.add(notes.get(0));
        });
        refused(base, "OBS_SHAPE", r -> object(r, HEIGHT).put("valueInteger", 7));
        refused(base, "OBS_SHAPE", r -> object(r, QUANTITY).put("comparator", "<"));
        for (String key : List.of("unit", "code", "system"))
            refused(base, "OBS_UNIT", r -> object(r, QUANTITY).put(key, "kg"));
        for (String v : List.of("-1", "0.00", "3.00000", "1234567890123", "1E+3"))
            refused(base, "OBS_MAGNITUDE", r -> object(r, QUANTITY).put("value", new BigDecimal(v)));
        refused(base, "OBS_MAGNITUDE", r -> object(r, QUANTITY).put("value", 171.2d));
        refused(base, "OBS_MAGNITUDE", r -> object(r, QUANTITY).put("value", "171.20"));
        refused(base, "OBS_COUNT", r -> object(r, COUNT).put("valueInteger", -1));
        refused(base, "OBS_COUNT", r -> object(r, COUNT).put("valueInteger", 2147483648L));
        refused(base, "OBS_COUNT", r -> object(r, COUNT).put("valueInteger", new BigDecimal("1.0")));
        refused(base, "OBS_SHAPE", r -> object(r, NOTE).putArray("item"));
    }

    private static void clinicalValues(ObjectNode base) {
        // A valid UCUM length or even the same height in metres is outside this agreement.
        refused(base, "OBS_UNIT", r -> object(r, QUANTITY).put("value", new BigDecimal("1.7120"))
                .put("unit", "m").put("code", "m"));
        refused(base, "OBS_UNIT", r -> object(r, QUANTITY).put("unit", "CM").put("code", "CM"));
        // Exclusion from the preview still requires a valid supplied remark.
        for (String value : List.of("  ", "\u00a0", "\u200b", "\u0301", "a\u202eb", "a\rb", "x".repeat(4097)))
            refused(base, "OBS_NOTE", r -> object(r, NOTE).put("valueString", value));
        var changed = base.deepCopy();
        object(changed, NOTE).put("valueString", "Synthetic e\u0301\nLine two");
        var original = SdcObservations.run(base);
        var revised = SdcObservations.run(changed);
        check(original.get("resource").equals(revised.get("resource")));
        check(!original.at("/metadata/responseSha256").equals(revised.at("/metadata/responseSha256")));

        // Distinct groups with the same measurements and instant are not proof of one event.
        var repeated = base.deepCopy();
        object(repeated, "/response/item/1").set("item", base.at(ITEMS).deepCopy());
        object(repeated, "/context/readings/1").set("effectiveDateTime", base.at("/context/readings/0/effectiveDateTime"));
        var entries = SdcObservations.run(repeated).at("/resource/entry");
        check(entries.size() == 4);
        for (int i = 0; i < 2; i++) {
            check(entries.get(i).get("resource").equals(entries.get(i + 2).get("resource")));
            check(!entries.get(i).get("fullUrl").equals(entries.get(i + 2).get("fullUrl")));
        }
    }

    public static void main(String[] args) throws Exception {
        var stu3 = read("request-stu3");
        var stu4 = read("request");
        golden(stu3, read("resource-stu3"));
        golden(stu4, read("resource"));
        clinicalValues(stu3);
        clinicalValues(stu4);
        definitions(stu3, stu4);
        definitions(stu4, stu3);
        groups(stu4);
        origin(stu4);
        answers(stu4);
        System.out.println("SDC Observation checks passed: " + checks);
    }
}
