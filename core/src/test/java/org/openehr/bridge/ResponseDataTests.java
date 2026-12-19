package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.math.BigDecimal;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.List;
import java.util.function.Consumer;
import static org.openehr.bridge.Conversions.compact;

/** R4 wire checks against synthetic fixtures. Cross-format constraints are tested separately. */
public final class ResponseDataTests {
    private static final String QUESTION = "/item/0/item/0";
    private static final String ANSWER = QUESTION + "/answer/0";
    private static final String QUANTITY = ANSWER + "/valueQuantity";
    private static int checks;

    private static void check(boolean condition, String reason) {
        if (!condition) throw new AssertionError(reason);
        checks++;
    }

    private static void refused(Runnable action) {
        try { action.run(); }
        catch (IllegalArgumentException expected) {
            check(expected.getMessage().matches("QR_[A-Z_]+"), "only fixed diagnostic codes");
            return;
        }
        throw new AssertionError("invalid response accepted");
    }

    private static ObjectNode object(JsonNode root, String pointer) {
        return (ObjectNode) root.requiredAt(pointer);
    }

    private record Fixture(DataPlan plan, ObjectNode context, ObjectNode response) {
        static Fixture load(String name) throws Exception {
            var dir = Path.of("examples/data", name);
            boolean medicines = name.equals("medicines");
            var questionnaire = medicines ? Path.of("examples/reverse/inputs/medication-intake.json")
                    : dir.resolve("questionnaire.json");
            var model = medicines ? Path.of("examples/reverse/generated-intake.json") : dir.resolve("model.json");
            var plan = DataPlan.load(JsonIO.read(dir.resolve("mapping.json")), JsonIO.read(questionnaire),
                    JsonIO.read(model));
            return new Fixture(plan, (ObjectNode) JsonIO.parseDefinition(JsonIO.read(dir.resolve("context.json"))),
                    (ObjectNode) JsonIO.parseDefinition(JsonIO.read(dir.resolve("response.json"))));
        }

        void reject(String pointer, Consumer<ObjectNode> edit) {
            var copy = response.deepCopy();
            edit.accept(object(copy, pointer));
            refused(() -> ResponseData.read(plan, context, copy));
        }

        ArrayNode roundTrip() {
            var original = compact(response);
            var answers = ResponseData.read(plan, context, response);
            var output = ResponseData.write(plan, context, answers);
            check(Arrays.equals(original, compact(response)), "unchanged input");
            check(response.equals(output), "matching resource");
            var parsed = (ObjectNode) JsonIO.parseDefinition(compact(output));
            check(answers.equals(ResponseData.read(plan, context, parsed)), "typed values and decimal scale");
            return answers;
        }
    }

    private static void medicines(Fixture fixture) {
        var answers = fixture.roundTrip();
        check(answers.requiredAt("/1/values/0").isBoolean() && !answers.at("/1/values/0").booleanValue(),
                "explicit false");
        var first = answers.requiredAt("/0/items/1/items");
        var second = answers.requiredAt("/0/items/2/items");
        check(first.size() == 2 && second.size() == 1 && first.at("/0/values/0").asText().equals("Training product A")
                && second.at("/0/values/0").asText().equals("Training product B"), "note stays with its medicine");
        var labelled = fixture.response.deepCopy();
        object(labelled, "/item/0").put("text", "Current medicines");
        object(labelled, QUESTION).put("text", "Are you taking any medicines now?");
        var normalized = ResponseData.read(fixture.plan, fixture.context, labelled);
        check(answers.equals(normalized), "matching labels optional");
        check(fixture.response.equals(ResponseData.write(fixture.plan, fixture.context, normalized)),
                "matching labels omitted");
        var withLines = fixture.response.deepCopy();
        String note = "One\nTwo å\tA\u030a";
        object(withLines, "/item/0/item/1/item/1/answer/0").put("valueString", note);
        var multiline = new Fixture(fixture.plan, fixture.context, withLines).roundTrip();
        check(note.equals(multiline.at("/0/items/1/items/1/values/0").textValue()), "multiline Unicode text");
        new AnswerLedger(fixture.plan, multiline);

        for (String key : List.of("resourceType", "questionnaire", "status", "subject", "authored", "item")) {
            fixture.reject("", row -> row.remove(key));
            fixture.reject("", row -> row.putNull(key));
        }
        fixture.reject("", row -> row.put("resourceType", "Questionnaire"));
        fixture.reject("", row -> row.put("questionnaire", fixture.plan.questionnaire().split("\\|")[0]));
        fixture.reject("", row -> row.put("status", "entered-in-error"));
        fixture.reject("", row -> row.put("authored", "2026-12-18T09:30:00Z"));
        fixture.reject("/subject", row -> row.put("reference", "Patient/other"));
        fixture.reject("/subject", row -> row.put("display", "Synthetic"));
        fixture.reject("", row -> row.putArray("item"));
        fixture.reject("/item/0", row -> row.putArray("item"));
        fixture.reject("/item/0", row -> row.putArray("answer").addObject().put("valueBoolean", true));
        fixture.reject(QUESTION, row -> row.put("linkId", "follow-up"));
        fixture.reject(QUESTION, row -> row.put("linkId", "unknown"));
        fixture.reject(QUESTION, row -> row.put("text", "Different question"));
        fixture.reject(QUESTION, row -> row.putNull("text"));
        fixture.reject(QUESTION, row -> row.putArray("item"));
        fixture.reject(QUESTION, row -> row.remove("answer"));
        fixture.reject(QUESTION, row -> row.putArray("answer"));
        fixture.reject(QUESTION, row -> row.putArray("answer").addNull());
        fixture.reject(QUESTION, row -> row.putObject("answer").put("valueBoolean", true));
        fixture.reject(ANSWER, row -> row.putArray("item").addObject());
        fixture.reject(ANSWER, row -> row.putNull("valueBoolean"));
        fixture.reject(ANSWER, row -> row.put("valueBoolean", "false"));
        fixture.reject(ANSWER, row -> row.put("valueString", "false"));
        fixture.reject(ANSWER, row -> row.removeAll().put("valueString", "true"));
        fixture.reject(ANSWER, row -> row.putObject("_valueBoolean"));
        for (String path : List.of("", "/subject", "/item/0", QUESTION, ANSWER)) {
            fixture.reject(path, row -> row.putArray("extension").addObject());
            fixture.reject(path, row -> row.putArray("modifierExtension").addObject());
        }
    }

    private static void medicineName(Fixture fixture) throws Exception {
        var response = fixture.response.deepCopy();
        var composition = (ObjectNode) JsonIO.parseDefinition(
                JsonIO.read(Path.of("examples/data/medicines/composition.json")));
        for (String bad : List.of("\u00a0", "\u202f", "\u200b", "\u0301", "\u2800", "\u3164", "\uffa0",
                " \u115f\u1160\u20dd\u0903 ", "\u202e", "Product \u202eAB")) {
            object(response, "/item/0/item/1/item/0/answer/0").put("valueString", bad);
            object(composition, "/content/0/data/items/0/items/1/items/0/value").put("value", bad);
            for (var answers : List.of(ResponseData.read(fixture.plan, fixture.context, response),
                    CompositionData.read(fixture.plan, fixture.context, composition))) {
                try {
                    new AnswerLedger(fixture.plan, answers);
                    throw new AssertionError("invisible or direction-altering name accepted");
                } catch (IllegalArgumentException e) {
                    check("TEXT_DOMAIN".equals(e.getMessage()), "fixed answer refusal");
                }
            }
        }
    }

    private static void measurements(Fixture fixture) {
        var answers = fixture.roundTrip();
        check(answers.requiredAt("/0/items/0/values/0/magnitude").textValue().equals("171.20"), "scale retained");
        check(answers.requiredAt("/0/items/1/values/0").isIntegralNumber()
                && answers.at("/0/items/1/values/0").intValue() == 0, "zero count retained");
        check(answers.size() == 2 && answers.requiredAt("/0/items/2/values").size() == 2
                && answers.requiredAt("/1/items/1/values").size() == 1, "group and answer repetitions distinct");
        String integer = "/item/0/item/1/answer/0";
        String string = "/item/0/item/2/answer/0";
        fixture.reject(integer, row -> row.put("valueInteger", new BigDecimal("1.0")));
        fixture.reject(integer, row -> row.put("valueInteger", 2147483648L));
        fixture.reject(integer, row -> row.put("valueInteger", "0"));
        fixture.reject(string, row -> row.put("valueString", 1));
        fixture.reject(string, row -> row.put("valueString", ""));
        fixture.reject(QUANTITY, row -> row.put("comparator", "<"));
        fixture.reject(QUANTITY, row -> row.putArray("extension").addObject());
        fixture.reject(QUANTITY, row -> row.put("system", "https://unitsofmeasure.org"));
        fixture.reject(QUANTITY, row -> row.put("code", "m"));
        fixture.reject(QUANTITY, row -> row.put("unit", "centimetre"));
        fixture.reject(QUANTITY, row -> row.put("code", "m").put("unit", "m"));
        fixture.reject(QUANTITY, row -> row.put("code", "kg").put("unit", "kg"));
        fixture.reject(QUANTITY, row -> row.put("value", "171.20"));
        fixture.reject(QUANTITY, row -> row.put("value", 171.2d));
        fixture.reject(QUANTITY, row -> row.put("value", new BigDecimal("171.20000")));
        fixture.reject(QUANTITY, row -> row.put("value", 1000000000000L));
        for (String field : List.of("system", "code", "unit", "value"))
            fixture.reject(QUANTITY, row -> row.remove(field));
        for (String number : List.of("0", "0.0000", "12345678.9010", "999999999999")) {
            var changed = answers.deepCopy();
            object(changed, "/0/items/0/values/0").put("magnitude", number);
            var wire = JsonIO.parseDefinition(compact(ResponseData.write(fixture.plan, fixture.context, changed)));
            check(wire.requiredAt(QUANTITY + "/value").decimalValue().toPlainString().equals(number),
                    "quantity wire precision");
        }
        for (String bad : List.of("01", "-0.00", "+3", "3e2", "1234567890123", "0.00000", "invalid")) {
            var changed = answers.deepCopy();
            object(changed, "/0/items/0/values/0").put("magnitude", bad);
            refused(() -> ResponseData.write(fixture.plan, fixture.context, changed));
        }
        var mixed = answers.deepCopy();
        object(mixed, "/0").putArray("values").add(false);
        refused(() -> ResponseData.write(fixture.plan, fixture.context, mixed));
        var invalidType = answers.deepCopy();
        object(invalidType, "/0/items/1").putArray("values").add("1");
        refused(() -> ResponseData.write(fixture.plan, fixture.context, invalidType));
    }

    public static void main(String[] args) throws Exception {
        var fixture = Fixture.load("medicines");
        medicines(fixture);
        medicineName(fixture);
        measurements(Fixture.load("measurements"));
        System.out.println("Java R4 response checks passed: " + checks);
    }
}
