package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.util.Arrays;
import java.util.List;
import java.util.function.Consumer;
import static java.nio.charset.StandardCharsets.UTF_8;

/** Hand-written synthetic R4 definitions and response, independent of the clinical mapping. */
public final class AbsenceResponseTests {
    private static final String FORM = """
            {"resourceType":"Questionnaire","status":"draft","version":"1.3.2","language":"en",
             "title":"Synthetic","url":"https://example.invalid/Questionnaire/check","item":[
               {"linkId":"section","text":"Section","type":"group","item":[
                 {"linkId":"index","text":"Flag","type":"boolean","required":true},
                 {"linkId":"repeat","text":"Repeat","type":"group","repeats":true,"item":[
                   {"linkId":"a","text":"Flag","type":"boolean"},
                   {"linkId":"b","text":"Flag","type":"boolean"}]}]}]}
            """;
    private static final JsonNode FACTS = ScopedFhir.read(FORM.getBytes(UTF_8));
    private static final ArrayNode ROWS = (ArrayNode) JsonIO.parse("""
            [{"key":"section","children":[
              {"key":"index","answer":false},
              {"key":"repeat","children":[{"key":"b","answer":true}]},
              {"key":"repeat","children":[{"key":"a","answer":false}]}]}]
            """.getBytes(UTF_8));
    private static final ObjectNode RESPONSE = (ObjectNode) JsonIO.parse("""
            {"resourceType":"QuestionnaireResponse","status":"in-progress",
             "questionnaire":"https://example.invalid/Questionnaire/check|1.3.2","language":"en",
             "item":[{"linkId":"section","item":[
               {"linkId":"index","answer":[{"valueBoolean":false}]},
               {"linkId":"repeat","item":[{"linkId":"b","answer":[{"valueBoolean":true}]}]},
               {"linkId":"repeat","item":[{"linkId":"a","answer":[{"valueBoolean":false}]}]}]}]}
            """.getBytes(UTF_8));
    private static int checks;

    private static void check(boolean result) {
        if (!result) throw new AssertionError("Failed response check " + (checks + 1));
        checks++;
    }

    private static void refused(Runnable action) {
        try { action.run(); }
        catch (IllegalArgumentException ex) {
            check(ex.getCause() == null && ex.getMessage().matches("QR_[A-Z_]+"));
            return;
        }
        throw new AssertionError("Expected response refusal " + (checks + 1));
    }

    private static void badResponse(Consumer<ObjectNode> edit) {
        var copy = RESPONSE.deepCopy();
        edit.accept(copy);
        refused(() -> AbsenceResponse.read(Conversions.compact(copy), FACTS));
    }

    private static void badRows(Consumer<ArrayNode> edit) {
        var copy = ROWS.deepCopy();
        edit.accept(copy);
        refused(() -> AbsenceResponse.write(FACTS, copy));
    }

    private static ObjectNode at(JsonNode row, String path) { return (ObjectNode) row.at(path); }

    public static void main(String[] args) {
        var bytes = AbsenceResponse.write(FACTS, ROWS);
        check(Arrays.equals(bytes, Conversions.compact(RESPONSE)));
        check(AbsenceResponse.read(bytes, FACTS).equals(ROWS));
        var changed = ROWS.deepCopy();
        var siblings = at(changed, "/0").withArray("children");
        siblings.add(siblings.remove(1));
        var reversed = AbsenceResponse.write(FACTS, changed);
        check(!Arrays.equals(bytes, reversed));
        check(AbsenceResponse.read(reversed, FACTS).equals(changed));
        for (String field : List.of("resourceType", "status", "language", "questionnaire", "item"))
            badResponse(q -> q.remove(field));
        for (String field : List.of("meta", "text", "subject", "authored", "author", "id", "source",
                "extension", "modifierExtension", "_language", "_questionnaire", "contained"))
            badResponse(q -> q.putObject(field));
        badResponse(q -> q.put("resourceType", "Questionnaire"));
        badResponse(q -> q.put("status", "completed"));
        badResponse(q -> q.put("language", "nn"));
        for (String reference : List.of("https://example.invalid/Questionnaire/check",
                "https://example.invalid/Questionnaire/check|1.3.3", "https://example.invalid/other|1.3.2"))
            badResponse(q -> q.put("questionnaire", reference));
        badResponse(q -> q.putArray("item"));
        badResponse(q -> q.withArray("item").add(q.at("/item/0")));
        badResponse(q -> at(q, "/item/0").put("linkId", "a"));
        badResponse(q -> at(q, "/item/0").put("text", "unmapped"));
        badResponse(q -> at(q, "/item/0").putArray("answer").addObject().put("valueBoolean", true));
        badResponse(q -> at(q, "/item/0/item/1").putArray("item"));
        badResponse(q -> at(q, "/item/0/item/1/item/0").put("linkId", "index"));
        badResponse(q -> at(q, "/item/0/item/1/item/0").put("linkId", "unrecognized"));
        badResponse(q -> at(q, "/item/0/item/0").putArray("item").add(q.at("/item/0/item/1")));
        badResponse(q -> at(q, "/item/0/item/0").putArray("answer"));
        badResponse(q -> at(q, "/item/0/item/0").withArray("answer").addObject().put("valueBoolean", true));
        String first = "/item/0/item/0/answer/0";
        badResponse(q -> at(q, first).put("valueBoolean", "false"));
        badResponse(q -> at(q, first).put("valueBoolean", 0));
        badResponse(q -> at(q, first).putNull("valueBoolean"));
        badResponse(q -> at(q, first).put("valueInteger", 0));
        badResponse(q -> at(q, first).putArray("item"));
        badResponse(q -> at(q, first).putObject("_valueBoolean"));
        badResponse(q -> at(q, first).remove("valueBoolean"));
        badRows(r -> at(r, "/0").put("key", "missing"));
        badRows(r -> at(r, "/0").putArray("children"));
        badRows(r -> at(r, "/0").put("answer", true));
        badRows(r -> at(r, "/0/children/0").putNull("answer"));
        badRows(r -> at(r, "/0/children/0").put("answer", "false"));
        badRows(r -> at(r, "/0/children/0").put("key", "b"));
        badRows(r -> at(r, "/0/children/0").put("unknown", false));
        badRows(r -> at(r, "/0/children/1").withArray("children").add(r.at("/0/children/1/children/0")));
        badRows(r -> {
            var children = at(r, "/0").withArray("children");
            children.add(children.remove(0));
        });
        unsupportedForms(bytes);
        limits();
        for (String json : List.of("{} {}", "{\"linkId\":1,\"linkId\":2}", "[]", "null", ""))
            refused(() -> AbsenceResponse.read(json.getBytes(UTF_8), FACTS));
        refused(() -> AbsenceResponse.read(new byte[]{(byte) 0xff}, FACTS));
        refused(() -> AbsenceResponse.read(new byte[JsonIO.MAX_BYTES + 1], FACTS));
        refused(() -> AbsenceResponse.read(null, FACTS));
        refused(() -> AbsenceResponse.write(FACTS, null));
        System.out.println("Synthetic Boolean response checks passed " + checks);
    }

    private static void unsupportedForms(byte[] bytes) {
        for (String form : List.of(FORM.replace("\"url\":\"https://example.invalid/Questionnaire/check\",", ""),
                FORM.replace("\"boolean\"", "\"text\""),
                FORM.replace("\"required\":true", "\"required\":true,\"repeats\":true"))) {
            var facts = ScopedFhir.read(form.getBytes(UTF_8));
            refused(() -> AbsenceResponse.write(facts, ROWS));
            refused(() -> AbsenceResponse.read(bytes, facts));
        }
        refused(() -> AbsenceResponse.write(null, ROWS));
        refused(() -> AbsenceResponse.read(bytes, null));
    }

    private static void limits() {
        var many = ROWS.deepCopy();
        var children = at(many, "/0").withArray("children");
        while (children.size() < 512) children.add(many.at("/0/children/1").deepCopy());
        var bytes = AbsenceResponse.write(FACTS, many);
        check(AbsenceResponse.read(bytes, FACTS).equals(many));
        children.add(many.at("/0/children/1").deepCopy());
        refused(() -> AbsenceResponse.write(FACTS, many));
        var response = JsonIO.parse(bytes);
        at(response, "/item/0").withArray("item").add(response.at("/item/0/item/1"));
        refused(() -> AbsenceResponse.read(Conversions.compact(response), FACTS));
    }
}
