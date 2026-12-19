package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.List;
import java.util.function.Consumer;

import static java.nio.charset.StandardCharsets.UTF_8;
import static org.openehr.bridge.Conversions.compact;

/** Synthetic RM syntax and identity controls. The mapping separately checks marker semantics. */
public final class AbsenceCompositionTests {
    private static final String TREE = "/content/0/data";
    private static final String HISTORY = TREE + "/items/0";
    private static final String PERSONAL = HISTORY + "/items/0";
    private static final String RELATIVE = HISTORY + "/items/1";
    private static int checks;

    private static void check(boolean valid) {
        if (!valid) throw new AssertionError("Absence COMPOSITION check " + (checks + 1));
        checks++;
    }

    private static void refused(Runnable action) {
        try { action.run(); }
        catch (IllegalArgumentException error) {
            check(error.getCause() == null && error.getMessage().matches("ABSENCE_COMPOSITION_[A-Z]+"));
            return;
        }
        throw new AssertionError("Expected COMPOSITION refusal at " + (checks + 1));
    }

    private static ObjectNode at(JsonNode source, String path) { return (ObjectNode) source.requiredAt(path); }

    private record Fixture(ObjectNode facts, ObjectNode context, ArrayNode rows, ObjectNode composition) {
        ArrayNode read(byte[] raw) { return AbsenceComposition.read(raw, facts, context); }

        void reject(String pointer, Consumer<ObjectNode> edit) {
            var copy = composition.deepCopy();
            edit.accept(at(copy, pointer));
            refused(() -> read(compact(copy)));
        }

        void invalidRows(String pointer, Consumer<ObjectNode> edit) {
            var copy = rows.deepCopy();
            edit.accept(at(copy, pointer));
            refused(() -> AbsenceComposition.write(facts, context, copy));
        }

        void closed(String path, JsonNode source) {
            if (source.isArray()) {
                for (int i = 0; i < source.size(); i++) closed(path + "/" + i, source.get(i));
            } else if (source.isObject()) {
                reject(path, object -> object.put("unknown", "synthetic"));
                for (var field : source.properties()) {
                    String key = field.getKey();
                    reject(path, object -> object.remove(key));
                    reject(path, object -> object.putNull(key));
                    if (field.getValue().isTextual()) reject(path, object -> object.put(key, "other"));
                    closed(path + "/" + key, field.getValue());
                }
            }
        }
    }

    private static String key(JsonNode facts, int index) {
        return facts.get("nodes").get(index).get("key").textValue();
    }

    private static Fixture family(ObjectNode context) throws Exception {
        var model = (ObjectNode) JsonIO.parse(JsonIO.read(Path.of("examples/clinical-models/family-history.json")));
        var structure = AbsenceBranch.expand(model).structure();
        var opt = ScopedOpt.write(structure, ScopedManifest.clinicalHash(structure));
        var facts = ScopedOpt.read(opt.getBytes(UTF_8));
        var rows = JsonIO.MAPPER.createArrayNode();
        var history = rows.addObject().put("key", key(facts, 0)).putArray("children");
        history.addObject().put("key", key(facts, 1)).put("answer", false);
        for (int marker : List.of(5, 4)) {
            var relative = history.addObject().put("key", key(facts, 2)).putArray("children");
            relative.addObject().put("key", key(facts, marker)).put("answer", true);
        }
        var nativeTree = AbsenceTree.write(facts, rows);
        var fragment = JsonIO.parse(JsonIO.read(Path.of("examples/absence-contexts/opt.json")));
        check(Bridge.sha256(nativeTree).equals(fragment.get("nativeSha256").textValue()));
        var composition = AbsenceComposition.write(facts, context, AbsenceTree.read(nativeTree, facts));
        check(composition.get("_type").textValue().equals("COMPOSITION"));
        check(composition.at("/name/value").equals(facts.get("title")));
        check(composition.at("/archetype_node_id").equals(facts.get("compositionId")));
        check(composition.at("/archetype_details/template_id/value").equals(facts.get("templateId")));
        check(composition.at("/content/0/archetype_node_id").equals(facts.get("evaluationId")));
        check(composition.at("/content/0/name/value").textValue().equals("Evaluation"));
        check(composition.at("/context/start_time/value").equals(context.get("startTime")));
        check(!composition.toString().contains(context.get("sampleSha256").textValue()));
        check(!composition.toString().contains(context.get("definitionSha256").textValue()));
        check(composition.at(PERSONAL + "/value/value").equals(rows.at("/0/children/0/answer")));
        check(composition.at(RELATIVE + "/items/0/archetype_node_id").textValue().equals("at0007"));
        check(composition.at(HISTORY + "/items/2/items/0/archetype_node_id").textValue().equals("at0006"));
        var fixture = new Fixture(facts, context, rows, composition);
        var restored = fixture.read(compact(composition));
        check(rows.equals(restored));
        check(Arrays.equals(nativeTree, AbsenceTree.write(facts, restored)));
        // A repeated group starts a fresh sibling order and retains its place in the list.
        var swapped = composition.deepCopy();
        var items = at(swapped, HISTORY).withArray("items");
        items.add(items.remove(1));
        var reversed = fixture.read(compact(swapped));
        check(reversed.at("/0/children/1").equals(rows.at("/0/children/2")));
        check(swapped.equals(AbsenceComposition.write(facts, context, reversed)));
        return fixture;
    }

    private static void controls(Fixture f) {
        f.closed("", f.composition);
        f.reject("", root -> root.withArray("content").add(root.at("/content/0")));
        f.reject(TREE, tree -> tree.putArray("items"));
        f.reject(RELATIVE, group -> group.putArray("items"));
        f.reject(HISTORY, group -> group.withArray("items").add(group.withArray("items").remove(0)));
        f.reject(PERSONAL, item -> item.put("archetype_node_id", "at0005")); // Same label, other subject.
        f.reject(PERSONAL, item -> item.putObject("null_flavour"));
        f.reject(PERSONAL + "/value", value -> value.put("value", "false"));
        f.reject(PERSONAL + "/value", value -> value.put("value", 0));
        f.reject(PERSONAL + "/value", value -> value.put("value", 0.5));
        f.invalidRows("/0", row -> row.putArray("children"));
        f.invalidRows("/0", row -> row.withArray("children").add(row.withArray("children").remove(0)));
        f.invalidRows("/0/children/0", row -> row.put("key", key(f.facts, 3)));
        f.invalidRows("/0/children/0", row -> row.put("answer", "false"));
        f.invalidRows("/0/children/0", row -> row.put("answer", 0));
        f.invalidRows("/0/children/0", row -> row.put("extra", true));
        var unsupported = f.facts.deepCopy();
        at(unsupported, "/nodes/1").put("valueType", "text");
        refused(() -> AbsenceComposition.write(unsupported, f.context, f.rows));
        refused(() -> AbsenceComposition.write(f.facts, f.context.deepCopy().put("language", "nn"), f.rows));
        refused(() -> AbsenceComposition.write(f.facts, f.context.deepCopy().put("rmVersion", "1.0.4"), f.rows));
        refused(() -> AbsenceComposition.write(f.facts, f.context.deepCopy().put("settingCode", 238), f.rows));
        refused(() -> AbsenceComposition.write(f.facts, f.context.deepCopy().putNull("composerName"), f.rows));
        refused(() -> AbsenceComposition.write(f.facts, f.context, null));
        var large = JsonIO.MAPPER.createArrayNode();
        for (int i = 0; i < 100; i++) large.add(f.rows.get(0));
        refused(() -> AbsenceComposition.write(f.facts, f.context, large));
        while (large.size() <= 1024) large.add(f.rows.get(0));
        refused(() -> AbsenceComposition.write(f.facts, f.context, large));
        String json = f.composition.toString();
        String padded = json + " ".repeat(65_536 - compact(f.composition).length);
        check(f.rows.equals(f.read(padded.getBytes(UTF_8))));
        for (String invalid : List.of("", "null", "[]", "{}", json + " {}", padded + " ",
                "{\"_type\":\"COMPOSITION\"," + json.substring(1), "[".repeat(49) + "]".repeat(49)))
            refused(() -> f.read(invalid.getBytes(UTF_8)));
        refused(() -> f.read(null));
        refused(() -> f.read(new byte[]{(byte) 0xff}));
    }

    public static void main(String[] args) throws Exception {
        var context = (ObjectNode) JsonIO.parse(JsonIO.read(Path.of("examples/absence-execution/family-history.json")));
        controls(family(context));
        System.out.println(checks + " absence COMPOSITION checks passed.");
    }
}
