package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.List;
import java.util.function.Consumer;

/** Synthetic R4 pair tests. Assertion failures never print an input resource. */
public final class HelsenorgeResponseTest {
    private static final String HL7 = "http://hl7.org/fhir/StructureDefinition/";
    private static final String SDF = "http://ehelse.no/fhir/StructureDefinition/";
    private static final String LOCAL = "https://example.org/Questionnaire/test";
    private static final String PRIVATE = "never-include-in-report";
    private static int checks;

    private static void check(boolean condition, String reason) {
        if (!condition) throw new AssertionError(reason);
        checks++;
    }

    private static ObjectNode json(String source) {
        return (ObjectNode) JsonIO.parseDefinition(source.getBytes(StandardCharsets.UTF_8));
    }

    private static ObjectNode at(JsonNode node, String path) { return (ObjectNode) node.requiredAt(path); }
    private static ArrayNode array(JsonNode node, String path) { return (ArrayNode) node.requiredAt(path); }

    private record Pair(ObjectNode q, ObjectNode r) {
        Pair edit(Consumer<Pair> change) {
            var copy = new Pair(q.deepCopy(), r.deepCopy());
            change.accept(copy);
            return copy;
        }

        ObjectNode definition() { return at(q, "/item/0"); }
        ObjectNode row() { return at(r, "/item/0"); }
        ObjectNode answer() { return at(row(), "/answer/0"); }

        void expect(String status, String... codes) {
            var result = HelsenorgeResponse.inspect(q, r);
            check(status.equals(result.path("status").textValue()), "expected " + status + " " + Arrays.toString(codes));
            check(!result.toString().contains(PRIVATE), "redacted report");
            for (String code : codes) {
                boolean found = false;
                for (var issue : result.required("issues")) {
                    if (code.equals(issue.path("code").textValue())) found = true;
                    check(issue.path("pointer").isTextual() && (issue.path("severity").asText().equals("error")
                            || issue.path("severity").asText().equals("warning")), "issue shape");
                }
                check(found, "expected " + code);
            }
        }
        void review(String... codes) { expect("review", codes); }
        void blocked(String... codes) { expect("blocked", codes); }
    }

    private static Pair pair(String type, String answer) {
        var q = json("""
                {"resourceType":"Questionnaire","name":"Training","title":"Training","language":"nb",
                 "version":"1","status":"draft","item":[{"linkId":"a","text":"A","required":true}]}
                """).put("url", LOCAL);
        var r = json("""
                {"resourceType":"QuestionnaireResponse","language":"nb","status":"completed",
                 "item":[{"linkId":"a","text":"A"}]}
                """).put("questionnaire", LOCAL + "|1");
        var pair = new Pair(q, r);
        pair.definition().put("type", type);
        pair.row().putArray("answer").add(json(answer));
        return pair;
    }

    private static Pair fixture(String language) throws Exception {
        Path dir = Path.of("examples/helsenorge", language);
        return new Pair((ObjectNode) JsonIO.parseDefinition(JsonIO.read(dir.resolve("questionnaire.json"))),
                (ObjectNode) JsonIO.parseDefinition(JsonIO.read(dir.resolve("response.json"))));
    }

    private static void identity() throws Exception {
        for (String language : List.of("nb", "nn", "en")) {
            Pair pair = fixture(language);
            String original = pair.toString();
            pair.review("QR_SUBJECT_UNAVAILABLE");
            var result = HelsenorgeResponse.inspect(pair.q, pair.r);
            check(result.equals(HelsenorgeResponse.inspect(pair.q, pair.r)) && original.equals(pair.toString()),
                    "deterministic result without mutation");
            check(result.path("answerCount").intValue() == 1 && result.path("itemCount").intValue() == 3, "counts");
            pair.edit(p -> p.r.remove("language")).review("QR_LANGUAGE_UNAVAILABLE");
            pair.edit(p -> p.r.put("status", "completed").remove("language")).blocked("QR_LANGUAGE");
            pair.edit(p -> p.r.put("language", "sv")).blocked("QR_LANGUAGE");
            pair.edit(p -> p.r.putNull("language")).blocked("QR_LANGUAGE");
            pair.edit(p -> p.r.put("questionnaire", p.q.path("url").textValue())).blocked("QR_QUESTIONNAIRE");
            pair.edit(p -> p.r.remove("questionnaire")).blocked("QR_QUESTIONNAIRE");
            pair.edit(p -> p.row().remove("text")).blocked("QR_TEXT");
            pair.edit(p -> at(p.r, "/item/0/item/0/item/0").put("text", PRIVATE)).blocked("QR_TEXT");
        }
        new Pair(fixture("nb").q, fixture("nn").r).blocked("QR_LANGUAGE", "QR_QUESTIONNAIRE");
        var base = pair("boolean", "{\"valueBoolean\":false}");
        base.edit(p -> { p.q.put("language", "nb-NO"); p.r.put("language", "nb-NO"); }).review();
        base.edit(p -> p.q.put("language", "nb-NO")).blocked("QR_LANGUAGE");
        base.edit(p -> { p.q.put("language", "sv-SE"); p.r.put("language", "sv-SE"); }).review("QR_LANGUAGE_REVIEW");
        base.edit(p -> { p.q.put("language", "nb_NO"); p.r.put("language", "nb_NO"); }).blocked("QR_FORM_LANGUAGE");
        base.edit(p -> p.q.remove("version")).blocked("QR_FORM_VERSION");
        base.edit(p -> p.q.put("url", "https://example.org/a#x")).blocked("QR_FORM_URL");
        base.edit(p -> p.r.put("questionnaire", LOCAL + "|10")).blocked("QR_QUESTIONNAIRE");
        base.edit(p -> p.r.put("status", "amended")).blocked("QR_STATUS");
        base.edit(p -> p.r.putObject("subject").put("reference", "Patient/" + PRIVATE)).review();
        base.edit(p -> p.r.putObject("subject").put("reference", "Device/" + PRIVATE)).blocked("QR_SUBJECT");
        base.edit(p -> p.r.putObject("subject")).blocked("QR_SUBJECT");
        base.edit(p -> p.q.putArray("subjectType").add("Device")).blocked("QR_SUBJECT_TYPE");
        base.edit(p -> p.r.put("authored", "2024-02-29T12:35:00+01:00")).review();
        base.edit(p -> p.r.put("authored", "2023-02-29T12:35:00Z")).blocked("QR_AUTHORED");
        base.edit(p -> p.r.put("id", "-".repeat(65))).blocked();
        base.edit(p -> p.r.put(PRIVATE, PRIVATE)).blocked("QR_HEADER");
        base.edit(p -> p.r.putObject("meta").putArray("security").addObject().put("code", PRIVATE))
                .blocked("QR_ACCESS_REVIEW");
        base.edit(p -> p.q.putObject("meta").putArray("security").addObject().put("code", PRIVATE))
                .blocked("QR_ACCESS_REVIEW");
        base.edit(p -> p.r.putArray("extension").addObject().put("url", SDF + "sdf-discretion"))
                .blocked("QR_ACCESS_REVIEW");
        for (String ns : List.of(HL7, SDF)) {
            base.edit(p -> p.r.putObject("meta").putArray("profile").add(ns + "sdf-QuestionnaireResponse"))
                    .review("QR_SDF_NAMESPACE_UNRESOLVED");
            base.edit(p -> p.r.putObject("meta").putArray("profile").add(ns + "sdf-QuestionnaireResponse|0.1.38"))
                    .blocked("QR_PROFILE");
        }
        base.edit(p -> p.r.putObject("meta").putArray("profile").add(HL7 + "QuestionnaireResponse|4.0.1")).review();
        base.edit(p -> p.r.putObject("meta").putArray("profile").add(HL7 + "QuestionnaireResponse|5.0.0")).blocked();
        base.edit(p -> p.r.putObject("meta").putArray("profile")
                .add(SDF + "sdf-QuestionnaireResponse").add(HL7 + "sdf-QuestionnaireResponse")).blocked("QR_PROFILE");
        base.edit(p -> p.r.putObject("meta").putArray("tag").addObject().put("code", "SUBSETTED")).blocked("QR_METADATA");
        base.edit(p -> p.definition().putArray("code").addObject().put("modifierExtension", PRIVATE)).blocked();
        for (String field : List.of("modifierExtension", "implicitRules", "contained", "fhirVersion")) {
            base.edit(p -> p.r.put(field, PRIVATE)).blocked();
            base.edit(p -> p.q.put(field, PRIVATE)).blocked();
        }
        base.edit(p -> p.row().putArray("modifierExtension")).blocked("QR_MODIFIER");
        base.edit(p -> p.answer().putArray("modifierExtension")).blocked("QR_MODIFIER");
        base.edit(p -> p.answer().putObject("_valueBoolean")).blocked("QR_TYPE");
        base.edit(p -> p.r.putNull("item")).blocked("QR_ITEMS");
        base.edit(p -> p.row().putArray("answer")).blocked("QR_ANSWERS");
        base.edit(p -> p.r.put("status", "in-progress").remove("item")).review("QR_REQUIRED", "QR_NO_ANSWERS");
        base.edit(p -> p.r.remove("item")).blocked("QR_REQUIRED");
        check(HelsenorgeResponse.inspect(null, null).path("status").asText().equals("blocked"), "missing documents");
    }

    private static void values() {
        var bool = pair("boolean", "{\"valueBoolean\":false}");
        bool.review();
        bool.edit(p -> p.answer().put("valueBoolean", "false")).blocked("QR_VALUE");
        bool.edit(p -> p.answer().putNull("valueBoolean")).blocked("QR_TYPE");
        bool.edit(p -> p.answer().put("valueInteger", 0)).blocked("QR_TYPE");
        for (String type : List.of("url", "reference", "attachment", "coding", "missing"))
            bool.edit(p -> p.definition().put("type", type)).blocked("QR_FORM_TYPE");
        for (String field : List.of("valueUri", "valueUrl", "valueReference"))
            bool.edit(p -> p.answer().put(field, PRIVATE)).blocked("QR_FORBIDDEN_TYPE");
        for (String n : List.of("-2147483648", "0", "2147483647")) pair("integer", "{\"valueInteger\":" + n + "}").review();
        for (String n : List.of("-2147483649", "2147483648", "0.0", "\"1\"", "false"))
            pair("integer", "{\"valueInteger\":" + n + "}").blocked("QR_VALUE");
        var decimal = pair("decimal", "{\"valueDecimal\":-1.2300}");
        decimal.review();
        check(decimal.answer().get("valueDecimal").decimalValue().scale() == 4, "retain decimal scale");
        decimal.edit(p -> p.answer().put("valueDecimal", 1.23)).blocked("QR_VALUE");
        decimal.edit(p -> p.answer().put("valueDecimal", "1.23")).blocked("QR_VALUE");
        for (String d : List.of("2024", "2024-02", "2024-02-29")) pair("date", "{\"valueDate\":\"" + d + "\"}").review();
        for (String d : List.of("0000", "2024-13", "2023-02-29", "2024-02-29T00:00:00Z"))
            pair("date", "{\"valueDate\":\"" + d + "\"}").blocked("QR_VALUE");
        pair("dateTime", "{\"valueDateTime\":\"2024-04-20T01:02:03.040+14:00\"}").review();
        for (String suffix : List.of("+14:01", "", "+15:00"))
            pair("dateTime", "{\"valueDateTime\":\"2024-04-20T01:02:03" + suffix + "\"}").blocked("QR_VALUE");
        pair("time", "{\"valueTime\":\"23:59:59\"}").review();
        pair("time", "{\"valueTime\":\"24:00:00\"}").blocked("QR_VALUE");
        var text = pair("text", "{\"valueString\":\"" + PRIVATE + "\"}");
        text.review();
        text.edit(p -> p.answer().put("valueString", "  ")).blocked();
        text.edit(p -> p.answer().put("valueString", "x".repeat(4097))).blocked();
        var single = pair("string", "{\"valueString\":\"🟠\"}");
        single.definition().put("maxLength", 1);
        single.review();
        single.edit(p -> p.answer().put("valueString", "🟠x")).blocked();
        single.edit(p -> p.definition().put("maxLength", 0)).blocked();
    }

    private static void optionsAndUnits() {
        var coded = pair("choice", """
                {"valueCoding":{"system":"https://example.org/training","version":"1","code":"A","display":"Alfa"}}
                """);
        var options = coded.definition().putArray("answerOption");
        options.add(coded.answer().deepCopy());
        coded.review();
        for (String key : List.of("system", "version", "code", "display")) {
            coded.edit(p -> at(p.answer(), "/valueCoding").put(key, PRIVATE)).blocked("QR_OPTION");
            if (!key.equals("display")) coded.edit(p -> at(p.answer(), "/valueCoding").remove(key)).blocked("QR_OPTION");
        }
        coded.edit(p -> array(p.definition(), "/answerOption").add(p.answer().deepCopy())).blocked("QR_FORM_OPTIONS");
        coded.edit(p -> {
            at(p.definition(), "/answerOption/0/valueCoding").remove("system");
            at(p.answer(), "/valueCoding").remove("system");
        }).blocked("QR_FORM_OPTIONS");
        coded.edit(p -> {
            at(p.definition(), "/answerOption/0/valueCoding").put("system", "urn:oid:2.16.578.999");
            at(p.answer(), "/valueCoding").put("system", "urn:oid:2.16.578.999");
        }).review();
        coded.edit(p -> p.definition().put("answerValueSet", "https://example.org/unavailable")).blocked();
        coded.edit(p -> p.answer().removeAll().put("valueString", "A")).blocked("QR_TYPE");
        var open = coded.edit(p -> p.definition().put("type", "open-choice"));
        open.edit(p -> p.answer().removeAll().put("valueString", PRIVATE)).review();
        open.edit(p -> at(p.answer(), "/valueCoding").put("code", "B")).blocked("QR_OPTION");
        var condition = conditional(coded);
        var rule = at(condition.q, "/item/1/enableWhen/0");
        rule.remove("answerBoolean");
        rule.set("answerCoding", coded.answer().path("valueCoding"));
        condition.review();
        condition.edit(p -> at(p.q, "/item/1/enableWhen/0/answerCoding").put("version", "2"))
                .blocked("QR_FORM_CONDITION");

        var weight = pair("quantity", """
                {"valueQuantity":{"system":"http://unitsofmeasure.org","value":0.0,"unit":"kg","code":"kg"}}
                """);
        weight.review("QR_UNIT_UNCONSTRAINED");
        weight.edit(p -> at(p.answer(), "/valueQuantity").put("unit", "g")).blocked("QR_QUANTITY");
        var ext = weight.definition().putArray("extension").addObject().put("url", HL7 + "questionnaire-unitOption");
        ext.putObject("valueCoding").put("system", "http://unitsofmeasure.org").put("code", "kg");
        weight.review();
        weight.edit(p -> {
            at(p.definition(), "/extension/0/valueCoding").put("display", "kilogram");
            at(p.answer(), "/valueQuantity").put("unit", "kilogram");
        }).review();
        for (String key : List.of("code", "system", "unit", "value", "comparator"))
            weight.edit(p -> at(p.answer(), "/valueQuantity").put(key, PRIVATE)).blocked("QR_QUANTITY");
        weight.edit(p -> at(p.definition(), "/extension/0").put("url", HL7 + "questionnaire-unit"))
                .blocked("QR_FORM_EXTENSION");
        weight.edit(p -> at(p.definition(), "/extension/0/valueCoding").put("version", "1")).blocked();
        var count = pair("integer", "{\"valueInteger\":0}");
        count.definition().putArray("extension").add(ext.deepCopy().put("url", HL7 + "questionnaire-unit"));
        count.review();
        count.edit(p -> p.definition().put("readOnly", true)).blocked("QR_FORM_BEHAVIOR");
        count.edit(p -> p.definition().putArray("initial")).blocked("QR_FORM_BEHAVIOR");
    }

    private static Pair conditional(Pair source) {
        return source.edit(p -> {
            array(p.q, "/item").add(json("""
                    {"type":"text","linkId":"b","text":"B","required":true,
                     "enableWhen":[{"question":"a","operator":"=","answerBoolean":true}]}
                    """));
            array(p.r, "/item").add(json("""
                    {"linkId":"b","text":"B","answer":[{"valueString":"Training"}]}
                    """));
        });
    }

    private static void scope() {
        var pair = conditional(pair("boolean", "{\"valueBoolean\":true}"));
        pair.review();
        pair.edit(p -> array(p.r, "/item").remove(1)).blocked("QR_REQUIRED");
        pair.edit(p -> p.answer().put("valueBoolean", false)).blocked("QR_DISABLED");
        pair.edit(p -> p.definition().put("repeats", true)).blocked("QR_FORM_CONDITION");
        pair.edit(p -> {
            p.answer().put("valueBoolean", false);
            array(p.r, "/item").remove(1);
            at(p.q, "/item/1").putArray("extension").addObject().put("url", HL7 + "questionnaire-hidden")
                    .put("valueBoolean", true);
        }).blocked("QR_FORM_EXTENSION");
        pair.edit(p -> at(p.q, "/item/1/enableWhen/0").put("question", "b")).blocked("QR_FORM_CONDITION");
        pair.edit(p -> at(p.q, "/item/1/enableWhen/0").put("operator", "!=")).blocked("QR_FORM_CONDITION");
        pair.edit(p -> at(p.q, "/item/1").put("linkId", "a")).blocked("QR_FORM_LINK_ID");
        pair.edit(p -> at(p.r, "/item/1").put("linkId", PRIVATE)).blocked("QR_LINK_ID");
        pair.edit(p -> {
            var rows = array(p.r, "/item");
            rows.add(rows.remove(0));
        }).blocked("QR_ORDER");
        var exists = pair.edit(p -> {
            p.definition().put("required", false);
            p.answer().put("valueBoolean", false);
            at(p.q, "/item/1/enableWhen/0").put("operator", "exists");
        });
        exists.review();
        exists.edit(p -> array(p.r, "/item").remove(0)).blocked("QR_DISABLED");
        exists.edit(p -> {
            at(p.q, "/item/1/enableWhen/0").put("answerBoolean", false);
            array(p.r, "/item").remove(0);
        }).review();
        var integer = conditional(pair("integer", "{\"valueInteger\":0}"));
        var test = at(integer.q, "/item/1/enableWhen/0");
        test.put("answerInteger", 0).remove("answerBoolean");
        integer.review();
        integer.edit(p -> p.answer().put("valueInteger", 1)).blocked("QR_DISABLED");

        var grouped = pair.edit(p -> {
            var group = JsonIO.MAPPER.createObjectNode();
            group.put("type", "group").put("linkId", "g").put("text", "Group").put("repeats", true);
            group.set("item", p.q.get("item"));
            p.q.putArray("item").add(group);
            var first = json("{\"linkId\":\"g\",\"text\":\"Group\"}");
            first.set("item", p.r.get("item"));
            var second = first.deepCopy();
            array(second, "/item").remove(1);
            at(second, "/item/0/answer/0").put("valueBoolean", false);
            p.r.putArray("item").add(first).add(second);
        });
        grouped.review();
        grouped.edit(p -> p.definition().remove("repeats")).blocked("QR_REPEATS");
        grouped.edit(p -> at(p.r, "/item/1/item/0/answer/0").put("valueBoolean", true)).blocked("QR_REQUIRED");
        grouped.edit(p -> array(p.r, "/item/1/item").add(p.r.at("/item/0/item/1").deepCopy())).blocked("QR_DISABLED");
        grouped.edit(p -> p.row().putArray("answer")).blocked("QR_GROUP");
        grouped.edit(p -> p.row().putArray("item")).blocked("QR_ITEMS");
        grouped.edit(p -> p.r.putArray("item").add(pair.row())).blocked("QR_LINK_ID");
        grouped.edit(p -> at(p.q, "/item/0/item/1").putArray("extension")
                .addObject().put("url", HL7 + "questionnaire-hidden").put("valueBoolean", true)).blocked();

        var nested = pair("boolean", "{\"valueBoolean\":false}");
        nested.definition().put("repeats", true).putArray("item").add(json("""
                {"linkId":"b","type":"integer","text":"Entry","required":true}
                """));
        nested.answer().putArray("item").add(json("""
                {"linkId":"b","text":"Entry","answer":[{"valueInteger":0}]}
                """));
        array(nested.row(), "/answer").add(nested.answer().deepCopy());
        nested.review();
        nested.edit(p -> at(p.row(), "/answer/1").remove("item")).blocked("QR_REQUIRED");
        nested.edit(p -> p.definition().remove("repeats")).blocked("QR_REPEATS");
        nested.edit(p -> p.row().putArray("item").add(p.answer().at("/item/0"))).blocked("QR_NESTING");
        nested.edit(p -> array(p.r, "/item").add(p.row().deepCopy())).blocked("QR_REPEATS");
        nested.edit(p -> at(p.definition(), "/item/0").set("enableWhen", pair.q.at("/item/1/enableWhen")))
                .blocked("QR_FORM_CONDITION");
        var display = pair("integer", "{\"valueInteger\":0}");
        array(display.q, "/item").add(json("{\"type\":\"display\",\"linkId\":\"d\",\"text\":\"Help\"}"));
        array(display.r, "/item").add(json("{\"linkId\":\"d\",\"text\":\"Help\"}"));
        display.review();
        display.edit(p -> at(p.r, "/item/1").putArray("answer").add(p.answer())).blocked("QR_DISPLAY");
    }

    private static void limits() {
        var base = pair("boolean", "{\"valueBoolean\":false}");
        base.definition().put("repeats", true);
        var answers = array(base.row(), "/answer");
        for (int i = 1; i < 256; i++) answers.add(base.answer().deepCopy());
        base.review();
        answers.add(base.answer().deepCopy());
        base.blocked("QR_ANSWERS");
        var levels = pair("boolean", "{\"valueBoolean\":false}");
        ObjectNode node = levels.definition();
        for (int i = 1; i < 9; i++) {
            node = node.putArray("item").addObject().put("type", "integer").put("linkId", "f" + i).put("text", "A");
            if (i == 7) levels.review();
        }
        levels.blocked("QR_FORM_ITEMS");
        var many = pair("boolean", "{\"valueBoolean\":false}");
        many.r.put("status", "in-progress");
        for (int i = 1; i < 65; i++) array(many.q, "/item").add(many.definition().deepCopy().put("linkId", "q" + i));
        many.blocked("QR_ISSUE_LIMIT");
        check(HelsenorgeResponse.inspect(many.q, many.r).path("issues").size() == 65, "bounded findings");
    }

    private static void malformed() throws Exception {
        var pair = fixture("nb");
        for (String path : List.of("", "/item/0", "/item/0/item/0", "/item/0/item/0/item/0",
                "/item/0/item/0/item/0/answer/0")) {
            for (var field : at(pair.r, path).properties()) {
                String name = field.getKey();
                pair.edit(p -> at(p.r, path).putNull(name)).blocked();
                pair.edit(p -> at(p.r, path).putArray(name)).blocked();
                pair.edit(p -> at(p.r, path).putObject(name)).blocked();
                pair.edit(p -> at(p.r, path).put(name, PRIVATE)).blocked();
                pair.edit(p -> at(p.r, path).put(name, 0)).blocked();
            }
        }
    }

    public static void main(String... args) throws Exception {
        identity();
        values();
        optionsAndUnits();
        scope();
        limits();
        malformed();
        System.out.println("Helsenorge R4 response checks passed (" + checks + ")");
    }
}
