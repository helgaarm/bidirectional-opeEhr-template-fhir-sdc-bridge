package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.nio.file.Path;
import java.util.List;
import java.util.function.Consumer;
import static java.nio.charset.StandardCharsets.UTF_8;

/** Synthetic, including a hand-authored draft with no clinical model or companion. */
public final class ScopedFhirTests {
    private static int checks;
    private static final String BASE = "http://hl7.org/fhir/StructureDefinition/";
    private static final String GROUP = "/item/0";
    private static final String FIRST = GROUP + "/item/0";
    private static final String TARGET = GROUP + "/item/1";
    private static final String COUNT = GROUP + "/item/2";
    private static final String RULE = TARGET + "/enableWhen/0";
    private static final String CODING = FIRST + "/extension/0/valueCoding";

    private static ObjectNode model(String name) throws Exception {
        return (ObjectNode) JsonIO.parse(JsonIO.read(Path.of("examples/clinical-models/" + name + ".json")));
    }

    private static ObjectNode at(JsonNode row, String pointer) { return (ObjectNode) row.at(pointer); }
    private static ObjectNode read(JsonNode draft) { return ScopedFhir.read(Conversions.compact(draft)); }
    private static void check(boolean ok) {
        if (!ok) throw new AssertionError("Failed scoped FHIR check " + (checks + 1));
        checks++;
    }

    private static void refused(Runnable operation, String code) {
        try { operation.run(); }
        catch (IllegalArgumentException ex) {
            check(ex.getCause() == null && ex.getMessage().matches("FHIR_[A-Z_]+")
                    && (code == null || code.equals(ex.getMessage())));
            return;
        }
        throw new AssertionError("Expected scoped FHIR refusal " + (checks + 1));
    }

    private static void invalid(ObjectNode draft, Consumer<ObjectNode> edit) {
        var copy = draft.deepCopy();
        edit.accept(copy);
        refused(() -> read(copy), null);
    }

    private static void blocked(ObjectNode model, Consumer<ObjectNode> edit, String code) {
        var copy = model.deepCopy();
        edit.accept(copy);
        check(Bridge.validate("authoring", copy).isEmpty());
        refused(() -> ScopedFhir.write(copy), code);
    }

    public static void main(String[] args) throws Exception {
        independent();
        episode(model("episode-review"));
        measurements(model("paired-measurements"));
        family(model("family-history"));
        malformed();
        System.out.println("Scoped FHIR checks passed " + checks);
    }

    private static void independent() {
        var form = (ObjectNode) JsonIO.parse("""
                {"resourceType":"Questionnaire","status":"draft","language":"en","title":"Synthetic",
                 "version":"r1","item":[
                 {"linkId":"note","type":"display","text":"Example only"},
                 {"linkId":"outer","type":"group","text":"Entry","item":[
                   {"linkId":"flag","type":"boolean","text":"Flag?","required":true},
                   {"linkId":"detail","type":"text","text":"Detail","repeats":true,
                    "enableWhen":[{"question":"flag","operator":"=","answerBoolean":true}]}]}]}
                """.getBytes(UTF_8));
        check(read(form).equals(JsonIO.parse("""
                {"language":"en","title":"Synthetic","version":"r1","nodes":[
                 {"key":"note","kind":"display","label":"Example only"},
                 {"key":"outer","kind":"group","label":"Entry","occurs":{"min":0,"max":1}},
                 {"key":"flag","parentKey":"outer","kind":"field","valueType":"boolean","label":"Flag?",
                  "occurs":{"min":1,"max":1}},
                 {"key":"detail","parentKey":"outer","kind":"field","valueType":"text","label":"Detail",
                  "occurs":{"min":0,"max":null},"condition":{"sourceKey":"flag","expected":true}}]}
                """.getBytes(UTF_8))));
        String url = "https://example.invalid/Questionnaire/review";
        check(read(form.put("url", url)).get("url").textValue().equals(url));
        for (String bad : List.of("http://example.invalid", "https://u@example.invalid", url + "#fragment",
                url + "?a=b", "file:///example", url + "/../unsafe", url + "|1.0.0"))
            invalid(form, d -> d.put("url", bad));
        for (String key : List.of("title", "status", "version", "resourceType", "language", "item"))
            invalid(form, d -> d.remove(key));
        for (String key : List.of("meta", "id", "extension", "modifierExtension", "contained", "code", "_url"))
            invalid(form, d -> d.putObject(key));
        invalid(form, d -> d.put("language", "no"));
        invalid(form, d -> d.put("status", "active"));
        invalid(form, d -> d.put("experimental", false));
        invalid(form, d -> d.put("experimental", "true"));
        invalid(form, d -> d.put("resourceType", "QuestionnaireResponse"));
        invalid(form, d -> d.put("title", "\u200b"));
        invalid(form, d -> d.put("title", "x".repeat(201)));
        invalid(form, d -> d.putArray("item"));
        invalid(form, d -> at(d, GROUP).put("required", false));
        invalid(form, d -> at(d, GROUP).put("repeats", false));
        invalid(form, d -> at(d, GROUP).putArray("item"));
        invalid(form, d -> at(d, "/item/1").putArray("item").add(d.at(GROUP)));
        invalid(form, d -> at(d, "/item/1").remove("item"));
        invalid(form, d -> at(d, GROUP).put("linkId", "flag"));
        invalid(form, d -> at(d, GROUP).put("text", "\u0301"));
        invalid(form, d -> at(d, GROUP).put("linkId", "a".repeat(49)));
        var many = form.deepCopy();
        for (int i = 2; i < 94; i++) many.withArray("item").addObject()
                .put("type", "display").put("text", "More").put("linkId", "row-" + i);
        check(read(many).get("nodes").size() == 96);
        invalid(many, d -> d.withArray("item").addObject()
                .put("type", "display").put("text", "More").put("linkId", "extra"));
        var nested = form.deepCopy();
        for (int i = 0; i < 14; i++) {
            var child = nested.remove("item");
            nested.putArray("item").addObject().put("type", "group").put("text", "Layer")
                    .put("linkId", "layer-" + i).set("item", child);
        }
        check(read(nested).get("nodes").size() == 18);
        invalid(nested, d -> {
            var child = d.remove("item");
            d.putArray("item").addObject().put("type", "group").put("text", "Layer")
                    .put("linkId", "extra").set("item", child);
        });
    }

    private static void episode(ObjectNode source) {
        var original = source.deepCopy();
        var form = ScopedFhir.write(source);
        check(source.equals(original) && form.equals(ScopedFhir.write(source)));
        var facts = read(form);
        check(facts.path("url").asText().equals("https://example.org/fhir/Questionnaire/episode-review"));
        check(facts.path("experimental").booleanValue() && !form.has("meta"));
        check(facts.path("versionAlgorithm").asText().equals("semver"));
        check(form.at("/extension/0/url").asText().equals(BASE + "artifact-versionAlgorithm"));
        check(form.at("/extension/0/valueCoding/system").asText().equals("http://hl7.org/fhir/version-algorithm"));
        check(facts.at("/nodes/0/occurs").equals(source.at("/clinical/0/occurs")));
        check(facts.at("/nodes/2/condition/sourceKey").asText().equals("resting"));
        check(facts.at("/nodes/2/condition/expected").equals(source.at("/rules/0/expected")));
        check(facts.at("/nodes/3/countRange").equals(source.at("/clinical/2/countRange")));
        check(form.at(COUNT + "/extension/0/url").asText().equals(BASE + "minValue"));
        check(form.at(COUNT + "/extension/1/url").asText().equals(BASE + "maxValue"));
        for (String key : List.of("code", "definition", "_text", "modifierExtension", "initial", "readOnly",
                "enableBehavior", "maxLength", "answerValueSet", "answerOption", "item", "extension"))
            invalid(form, d -> at(d, FIRST).putArray(key));
        invalid(form, d -> at(d, "/text").put("div", "<div>untrusted</div>"));
        invalid(form, d -> at(d, "/extension/0/valueCoding").put("code", "alpha"));
        invalid(form, d -> at(d, "/extension/0").put("valueString", "true"));
        invalid(form, d -> d.withArray("extension").add(d.at("/extension/0")));
        invalid(form, d -> d.put("version", "1.01.0"));
        invalid(form, d -> at(d, FIRST).put("type", "choice"));
        invalid(form, d -> at(d, FIRST).put("required", "true"));
        invalid(form, d -> at(d, FIRST).putNull("repeats"));
        invalid(form, d -> at(d, FIRST).put("required", false));
        invalid(form, d -> at(d, FIRST).put("repeats", true));
        invalid(form, d -> at(d, FIRST).put("type", "text"));
        invalid(form, d -> at(d, TARGET).put("required", true));
        invalid(form, d -> at(d, RULE).put("operator", "!="));
        invalid(form, d -> at(d, RULE).put("answerBoolean", "false"));
        invalid(form, d -> at(d, RULE).put("answerInteger", 0));
        invalid(form, d -> at(d, RULE).put("question", "unknown"));
        invalid(form, d -> at(d, RULE).put("question", "activity-detail"));
        invalid(form, d -> at(d, TARGET).withArray("enableWhen").add(d.at(RULE)));
        invalid(form, d -> d.withArray("item").add(at(d, GROUP).withArray("item").remove(1)));
        invalid(form, d -> {
            var items = at(d, GROUP).withArray("item");
            items.add(items.remove(0));
        });
        invalid(form, d -> at(d, COUNT).withArray("extension").remove(0));
        invalid(form, d -> at(d, COUNT + "/extension/0").put("valueInteger", 13));
        invalid(form, d -> at(d, COUNT + "/extension/1").put("valueInteger", 2147483648L));
        invalid(form, d -> at(d, COUNT + "/extension/1").put("valueInteger", "1"));
        invalid(form, d -> at(d, COUNT + "/extension/1").put("valueInteger", 1.0));
        invalid(form, d -> at(d, COUNT).put("type", "text"));
        var edited = source.deepCopy().put("title", "<&>");
        at(edited, "/clinical/2/countRange").put("min", Integer.MIN_VALUE).put("max", Integer.MAX_VALUE);
        at(edited, "/clinical/2/occurs").put("min", 2).put("max", 999);
        edited.withArray("presentation").addObject().put("kind", "display").put("id", "note").put("label", "Note");
        var draft = ScopedFhir.write(edited);
        check(draft.at("/text/div").asText().contains("&lt;&amp;&gt;"));
        check(!at(draft, "/item/1").has("required"));
        check(read(draft).at("/nodes/3/countRange").equals(edited.at("/clinical/2/countRange")));
        check(read(draft).at("/nodes/3/occurs").equals(edited.at("/clinical/2/occurs")));
        blocked(source, m -> m.put("version", "02.0.0"), "FHIR_VERSION");
        blocked(source, m -> at(m, "/clinical/0/occurs").put("max", 3), "FHIR_OPTIONAL_MAX_OCCURS");
        blocked(source, m -> at(m, "/clinical/0/collection").put("required", false), "FHIR_OPTIONAL_COLLECTION");
        refused(() -> ScopedFhir.write(source.deepCopy().put("schemaVersion", "0.2.0")), "FHIR_MODEL");
    }

    private static void measurements(ObjectNode source) {
        var form = ScopedFhir.write(source);
        check(form.at(GROUP + "/extension/0/url").asText().equals(BASE + "questionnaire-minOccurs"));
        check(form.at(GROUP + "/extension/1/url").asText().equals(BASE + "questionnaire-maxOccurs"));
        check(form.at(FIRST + "/extension/0/url").asText().equals(BASE + "questionnaire-unitOption"));
        var facts = read(form);
        check(facts.at("/nodes/0/occurs").equals(source.at("/clinical/0/occurs")));
        check(facts.at("/nodes/1/occurs/min").intValue() == 0 && source.at("/clinical/1/occurs/min").intValue() == 1);
        check(facts.at("/nodes/1/unitCodes").size() == 2);
        for (int i = 0; i < 2; i++) {
            var actual = facts.at("/nodes/1/unitCodes/" + i);
            check(actual.size() == 4);
            for (var key : List.of("system", "version", "code", "symbol"))
                check(actual.path(key).equals(source.at("/clinical/1/units/" + i + "/" + key)));
        }
        invalid(form, d -> at(d, GROUP).put("repeats", false));
        invalid(form, d -> at(d, GROUP + "/extension/0").put("valueInteger", 5));
        invalid(form, d -> at(d, GROUP + "/extension/1").put("valueInteger", 1000));
        invalid(form, d -> at(d, GROUP + "/extension/0").put("valueInteger", 1));
        invalid(form, d -> at(d, GROUP + "/extension/0").put("url", "https://example.invalid/unknown"));
        invalid(form, d -> at(d, GROUP).withArray("extension").add(d.at(GROUP + "/extension/1")));
        invalid(form, d -> at(d, GROUP).put("required", false).withArray("extension").remove(0));
        invalid(form, d -> at(d, FIRST).remove("extension"));
        invalid(form, d -> at(d, FIRST).putObject("extension"));
        invalid(form, d -> at(d, FIRST).put("type", "boolean"));
        invalid(form, d -> at(d, FIRST + "/extension/0").put("valueInteger", 1));
        invalid(form, d -> at(d, CODING).put("system", "https://example.invalid/units"));
        invalid(form, d -> at(d, CODING).put("code", "kg").put("version", "1.0"));
        invalid(form, d -> at(d, CODING).put("code", "g "));
        invalid(form, d -> at(d, CODING).put("display", "kg"));
        invalid(form, d -> at(d, CODING).put("display", "G"));
        invalid(form, d -> at(d, CODING).put("userSelected", true));
        for (var key : List.of("system", "version", "code", "display"))
            invalid(form, d -> at(d, CODING).remove(key));
        blocked(source, m -> at(m, "/clinical/1/units/0").put("system", "urn:synthetic"), "FHIR_UNIT");
        blocked(source, m -> at(m, "/clinical/1/units/1").put("symbol", "g"), "FHIR_UNIT");
        blocked(source, m -> at(m, "/clinical/1/units/1").put("symbol", "Kg"), "FHIR_UNIT");
        blocked(source, m -> at(m, "/clinical/1/units/0").put("code", "kg").put("version", "1"), "FHIR_UNIT");
        blocked(source, m -> at(m, "/clinical/1/occurs").put("max", 2), "FHIR_OPTIONAL_MAX_OCCURS");
        var noReason = source.deepCopy();
        at(noReason, "/clinical/1").putObject("absence").put("allowEmpty", true);
        check(!ScopedFhir.write(noReason).at(FIRST + "/required").booleanValue());
    }

    private static void family(ObjectNode source) {
        refused(() -> ScopedFhir.write(source), "FHIR_BINDINGS");
        for (var row : source.path("clinical")) {
            String id = row.get("id").textValue();
            var item = source.withArray("presentation").addObject().put("id", id)
                    .put("kind", row.has("valueType") ? "question" : "group").put("label", row.get("label").textValue());
            if (row.has("parentId")) item.set("parentId", row.get("parentId"));
            source.withArray("bindings").addObject().put("clinicalId", id).put("presentationId", id);
        }
        refused(() -> ScopedFhir.write(source), "FHIR_EMPTY_GROUP");
        at(source, "/clinical/2/collection").put("required", true);
        var facts = read(ScopedFhir.write(source));
        check(facts.at("/nodes/1/label").equals(facts.at("/nodes/3/label")));
        check(facts.at("/nodes/1/parentKey").asText().equals("history"));
        check(facts.at("/nodes/3/parentKey").asText().equals("family"));
        check(facts.at("/nodes/2/occurs").equals(source.at("/clinical/2/occurs")));
        check(facts.at("/nodes/3/occurs/min").intValue() == 0);
        blocked(source, m -> m.withArray("bindings").remove(0), "FHIR_BINDINGS");
    }

    private static void malformed() {
        for (var input : List.of("{\"id\":4,\"id\":5}", "{} {}", "\"\\ud800\"", "1.5", ""))
            refused(() -> ScopedFhir.read(input.getBytes(UTF_8)), "FHIR_JSON");
        refused(() -> ScopedFhir.read(null), "FHIR_JSON");
        refused(() -> ScopedFhir.read(new byte[JsonIO.MAX_BYTES + 1]), "FHIR_JSON");
        refused(() -> ScopedFhir.read(new byte[]{(byte) 0xff}), "FHIR_JSON");
    }
}
