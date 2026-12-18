package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import java.util.*;

/**
 * An immutable binding between a versioned Questionnaire and a replayed draft OPT.
 * Only two synthetic test contracts are admitted. A caller-supplied hash cannot grant trust.
 */
record DataPlan(String id, String version, String mappingSha256, String questionnaire, String questionnaireSha256,
                String templateId, String optSha256, String compositionId, String entryId, String title,
                String entryLabel, String treeLabel, String treeId, List<Item> items) {
    record Item(String linkId, String type, String label, String nodeId, String path, String unit,
                boolean required, boolean repeats, List<Item> children) {}

    private static final Map<String,String> LOCKS = Map.of(
        "synthetic-medicines", "0c2c2b3de80e67efab3f11b7a9cda2bb07512ba2ba8f297ffa17660549e2f5c1",
        "synthetic-measurements", "a85e8add528042e900ec4cd0ec730a5682db7f0f4d3d6f29ee9837d1be29d18c");
    private static final Map<String,String> TYPES = Map.of("group", "CLUSTER", "string", "DV_TEXT",
        "text", "DV_TEXT", "boolean", "DV_BOOLEAN", "integer", "DV_COUNT", "quantity", "DV_QUANTITY");

    private static void check(boolean valid) {
        if (!valid) throw new IllegalArgumentException("MAPPING_MISMATCH");
    }

    static DataPlan load(byte[] mapping, byte[] questionnaire, byte[] model) {
        var spec = JsonIO.parse(mapping);
        var sha = Bridge.sha256(mapping);
        String id = spec.path("id").asText();
        if (!sha.equals(LOCKS.get(id))) throw new IllegalArgumentException("UNTRUSTED_MAPPING");
        String qHash = Bridge.sha256(questionnaire);
        check(qHash.equals(spec.path("questionnaireSha256").asText()));
        var q = JsonIO.parse(questionnaire);
        String canonical = q.required("url").asText() + "|" + q.required("version").asText();
        check(canonical.equals(spec.required("questionnaire").asText()));
        // Recreate the model, its typed paths and its actual XML before using a single mapping row.
        var envelope = ReverseConversions.verified(questionnaire, model, FhirRelease.R4);
        var opt = envelope.required("opt");
        String template = opt.required("templateId").asText(), xmlHash = opt.required("sha256").asText();
        check(template.equals(spec.required("templateId").asText()) && xmlHash.equals(spec.required("optSha256").asText()));
        var nodes = envelope.at("/canonical/clinical/nodes");
        var composition = nodes.required(0);
        var entry = nodes.required(1);
        var tree = nodes.required(2);
        check(composition.path("rmClass").asText().equals("COMPOSITION")
            && entry.path("rmClass").asText().equals("EVALUATION") && tree.path("rmClass").asText().equals("ITEM_TREE"));
        Map<String,JsonNode> rules = new LinkedHashMap<>();
        for (var rule : spec.required("items")) check(rules.put(rule.required("linkId").asText(), rule) == null);
        var projected = envelope.at("/manifest/items");
        check(projected.size() == rules.size());
        for (var item : projected) {
            var row = rules.get(item.required("linkId").asText());
            check(row != null && "projected".equals(item.path("disposition").asText()));
            for (var key : List.of("nodeId", "path", "required", "rmClass")) check(row.required(key).equals(item.required(key)));
        }
        var items = compile(q.required("item"), tree.required("path").asText(), rules);
        check(rules.isEmpty());
        return new DataPlan(id, spec.required("version").asText(), sha, canonical, qHash, template, xmlHash,
            composition.required("archetypeId").asText(), entry.required("archetypeId").asText(), label(composition),
            label(entry), label(tree), tree.required("nodeId").asText(), items);
    }

    private static String label(JsonNode node) {
        return node.required("labels").required(0).required("text").asText();
    }

    private static List<Item> compile(JsonNode source, String parent, Map<String,JsonNode> rules) {
        var items = new ArrayList<Item>();
        for (var node : source) {
            String id = node.required("linkId").asText(), type = node.required("type").asText();
            var rule = rules.remove(id);
            check(rule != null && type.equals(rule.required("type").asText())
                    && rule.required("rmClass").asText().equals(TYPES.get(type)));
            String nodeId = rule.required("nodeId").asText();
            boolean group = type.equals("group");
            String path = parent + "/items[" + nodeId + "]" + (group ? "" : "/value");
            boolean required = node.path("required").asBoolean(), repeats = node.path("repeats").asBoolean();
            check(path.equals(rule.required("path").asText()) && required == rule.required("required").asBoolean()
                    && repeats == rule.required("repeats").asBoolean());
            String unit = rule.path("unit").textValue();
            check(type.equals("quantity") == (unit != null));
            if (unit != null) check("http://unitsofmeasure.org".equals(rule.path("system").asText()));
            items.add(new Item(id, type, node.required("text").asText(), nodeId, path, unit, required, repeats,
                    group ? compile(node.required("item"), path, rules) : List.of()));
        }
        return List.copyOf(items);
    }
}
