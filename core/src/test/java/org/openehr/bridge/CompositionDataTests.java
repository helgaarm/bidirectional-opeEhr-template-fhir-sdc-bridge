package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.math.BigDecimal;
import java.nio.file.Path;
import java.util.function.Consumer;

/** Synthetic fixtures and guarded RM mutations. Independent RM checks run outside the core. */
public final class CompositionDataTests {
    private static final String ITEMS = "/content/0/data/items";
    private static final String FIRST = ITEMS + "/0/items";
    private static int checks;

    private record Fixture(DataPlan plan, ObjectNode context, ObjectNode composition, ObjectNode response) {
        ArrayNode read(ObjectNode source) {
            return CompositionData.read(plan, context, source);
        }

        ObjectNode write(ArrayNode answers) {
            return CompositionData.write(plan, context, answers);
        }
    }

    private static Fixture fixture(String name) throws Exception {
        Path base = Path.of("examples/data", name);
        boolean medicines = name.equals("medicines");
        Path questionnaire = medicines ? Path.of("examples/reverse/inputs/medication-intake.json")
                : base.resolve("questionnaire.json");
        Path model = medicines ? Path.of("examples/reverse/generated-intake.json") : base.resolve("model.json");
        var plan = DataPlan.load(JsonIO.read(base.resolve("mapping.json")), JsonIO.read(questionnaire), JsonIO.read(model));
        return new Fixture(plan, json(base.resolve("context.json")), json(base.resolve("composition.json")),
                json(base.resolve("response.json")));
    }

    private static ObjectNode json(Path path) throws Exception {
        return (ObjectNode) JsonIO.parseDefinition(JsonIO.read(path));
    }

    private static void check(boolean valid, String description) {
        checks++;
        if (!valid) throw new AssertionError(description);
    }

    private static void reject(Fixture f, String pointer, Consumer<ObjectNode> mutation) {
        var invalid = f.composition.deepCopy();
        mutation.accept((ObjectNode) invalid.requiredAt(pointer));
        try {
            f.read(invalid);
            throw new AssertionError("Unexpected acceptance at " + pointer);
        } catch (IllegalArgumentException expected) {
            check(expected.getMessage().matches("[A-Z][A-Z_0-9]+"), "error code only");
        }
    }

    private static void closedObjects(Fixture f, String pointer, JsonNode source) {
        if (source.isObject()) {
            reject(f, pointer, object -> object.put("unknown", "synthetic"));
            for (var field : source.properties()) {
                String key = field.getKey();
                reject(f, pointer, object -> object.remove(key));
                reject(f, pointer, object -> object.putNull(key));
                if (key.equals("_type")) reject(f, pointer, object -> object.put("_type", "OTHER"));
                closedObjects(f, pointer + "/" + key, field.getValue());
            }
        } else if (source.isArray()) {
            for (int i = 0; i < source.size(); i++) closedObjects(f, pointer + "/" + i, source.get(i));
        }
    }

    private static void shared(Fixture f) throws Exception {
        var answers = f.read(f.composition);
        check(answers.equals(ResponseData.read(f.plan, f.context, f.response)), "response and RM answer graphs");
        var output = f.write(answers);
        check(output.equals(f.composition), "generated composition");
        var reordered = output.deepCopy();
        reordered.set("_type", reordered.remove("_type"));
        check(f.read(reordered).equals(answers), "object property order is immaterial");
        byte[] bytes = JsonIO.MAPPER.writeValueAsBytes(output);
        check(f.read((ObjectNode) JsonIO.parseDefinition(bytes)).equals(answers), "wire readback");
        var header = CompositionData.header(f.plan, f.context);
        ((ArrayNode) output.at(ITEMS)).removeAll();
        check(output.equals(header), "header shared with FLAT");
        closedObjects(f, "", f.composition);
        reject(f, "", root -> root.withArray("content").add(root.at("/content/0").deepCopy()));
        reject(f, "/archetype_details/template_id", id -> id.put("value", "other"));
        reject(f, "/content/0/archetype_details/archetype_id", id -> id.put("value", f.plan.compositionId()));
        reject(f, "/content/0", entry -> entry.put("archetype_node_id", f.plan.compositionId()));
        reject(f, "/language", code -> code.put("code_string", "fr"));
        reject(f, "/composer", composer -> composer.put("name", "Different recorder"));
        reject(f, "/context/start_time", time -> time.put("value", f.context.path("authored").textValue()));
        reject(f, "/context/setting/defining_code", code -> code.put("code_string", "433"));
        reject(f, "/category/defining_code/terminology_id", id -> id.put("value", "local"));
        reject(f, "/content/0/subject", party -> party.put("_type", "PARTY_IDENTIFIED"));
        reject(f, "/content/0/data", tree -> tree.putArray("items"));
        reject(f, ITEMS + "/0", cluster -> cluster.putArray("items"));
        reject(f, FIRST + "/0", node -> node.put("archetype_node_id", "at9999"));
        reject(f, FIRST + "/0/name", name -> name.put("value", "Wrong name"));
        reject(f, FIRST + "/0", node -> node.putObject("null_flavour"));
        reject(f, ITEMS + "/0", node -> node.withArray("items").insert(1, node.at("/items/0").deepCopy()));
        reject(f, ITEMS + "/0", node -> node.withArray("items").add(node.at("/items/0").deepCopy()));
    }

    private static void medicines(Fixture f) {
        var answers = f.read(f.composition);
        var groups = answers.at("/0/items");
        check(groups.size() == 3 && groups.at("/1/linkId").equals(groups.at("/2/linkId")), "two occurrences");
        check(groups.at("/1/items").size() == 2 && groups.at("/2/items").size() == 1, "missing optional note");
        check(groups.at("/1/items/0/values/0").textValue().equals("Training product A")
                && groups.at("/2/items/0/values/0").textValue().equals("Training product B"), "group order");
        check(answers.at("/1/values/0").isBoolean() && !answers.at("/1/values/0").booleanValue(), "false answer");
        reject(f, FIRST + "/0/value", value -> value.put("value", "true"));
        reject(f, FIRST + "/1/items/0/value", value -> value.put("value", " "));
        reject(f, FIRST + "/1/items/0/value", value -> value.put("value", 1));
        reject(f, FIRST + "/1", group -> group.withArray("items").add(f.composition.at(ITEMS + "/1")));
    }

    private static void measurements(Fixture f) {
        var answers = f.read(f.composition);
        check(answers.at("/0/items/0/values/0/magnitude").textValue().equals("171.20"), "decimal scale");
        check(answers.at("/0/items/1/values/0").isInt() && answers.at("/0/items/1/values/0").intValue() == 0,
                "zero count");
        check(answers.at("/0/items/2/values").size() == 2 && answers.at("/1/items/1/values").size() == 1,
                "adjacent ELEMENTs stay in their parent");
        String quantity = FIRST + "/0/value";
        String count = FIRST + "/1/value";
        reject(f, quantity, value -> value.put("magnitude", "171.20"));
        reject(f, quantity, value -> value.put("magnitude", 171.2d).put("precision", 1));
        reject(f, quantity, value -> value.put("magnitude", new BigDecimal("171.2")));
        reject(f, quantity, value -> value.put("magnitude", new BigDecimal("12345678901.20")));
        reject(f, quantity, value -> value.put("precision", 1));
        reject(f, quantity, value -> value.put("precision", new BigDecimal("2.0")));
        reject(f, quantity, value -> value.put("units", "m"));
        reject(f, quantity, value -> value.put("magnitude", new BigDecimal("171.20000")).put("precision", 5));
        reject(f, count, value -> value.put("magnitude", new BigDecimal("0.0")));
        reject(f, count, value -> value.put("magnitude", 2147483648L));
        reject(f, count, value -> value.put("magnitude", -1));
        var whole = f.composition.deepCopy();
        ((ObjectNode) whole.at(quantity)).put("magnitude", 171).put("precision", 0);
        var graph = f.read(whole);
        check(graph.at("/0/items/0/values/0/magnitude").textValue().equals("171"), "whole quantity");
        check(f.read(f.write(graph)).equals(graph), "scale zero in memory");
    }

    public static void main(String[] args) throws Exception {
        var medicines = fixture("medicines");
        var measurements = fixture("measurements");
        shared(medicines);
        shared(measurements);
        medicines(medicines);
        measurements(measurements);
        System.out.println("CompositionDataTests: " + checks + " checks passed");
    }
}
