package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.util.*;

import static org.openehr.bridge.MappingWorkbench.*;

/** Inspect imported definitions without projecting a replacement for either end of the pair. */
final class MappingModels {
    private MappingModels() {}

    // Definition inventory for conflict reporting only. DataPlan independently admits exact agreements.
    private static final Map<String,String> KNOWN = Map.of(
        "bridge-draft-8bfaf4238cd722a5.v0", "70823489ca71bf23d2f3edf38cd949a3cde9544f8e8c8834f239fb92150c1e3f",
        "bridge-draft-6ce605cf090dac92.v0", "75a299a0c86bab6f3b149ab81ad207b208b3cd7200d4a5e755b94b4adc16db1e",
        "https://example.org/fhir/Questionnaire/measurement-notes|1.0.0",
        "8bfaf4238cd722a54966fe927afa9f58a13ca57c28c1b8291a447c8c825aa307",
        "https://example.org/fhir/Questionnaire/medication-intake|1.0.0",
        "6ce605cf090dac92d1326caf3b242b1bb96d29e5feefc6b055d17692bebd7dfb");

    record Model(JsonNode ref, byte[] bytes, byte[] neutral, ObjectNode summary, Map<String,JsonNode> nodes) {
        boolean template() { return "template".equals(get(ref, "kind")); }
        String alias() { return get(ref, "alias"); }
        String state() { return get(summary, "state"); }
        String identity() { return get(summary, "identity"); }
    }

    static Model read(JsonNode ref, byte[] bytes, byte[] neutral) {
        String format = get(ref, "format"), version = get(ref, "formatVersion");
        var summary = object().put("alias", get(ref, "alias")).put("derivation", get(ref, "derivation"));
        var rows = summary.putArray("nodes");
        String identity;
        boolean unresolved = "instance-observed".equals(get(ref, "derivation"));
        if ("opt".equals(format)) {
            require("XML-v1".equals(version), "MODEL_READER_UNAVAILABLE");
            identity = opt(bytes, neutral, rows);
            check(ref, "identity", identity);
        } else {
            require(bytes.length <= DEFINITION, "INPUT_LIMIT");
            var source = JsonIO.parseDefinition(bytes);
            definitionOnly(source);
            if ("wt".equals(format)) {
                require("2.3".equals(version), "MODEL_READER_UNAVAILABLE");
                var model = WebTemplateImporter.importTemplate(bytes).model();
                identity = get(source, "templateId");
                check(ref, "identity", identity);
                for (var item : model.at("/clinical/nodes")) {
                    var node = row(rows, get(item, "id"), "clinical", item.at("/labels/0/text").asText(),
                            get(item, "rmClass"), item.at("/sourceRefs/0/pointer").asText());
                    if (item.has("parentId")) node.set("parentId", item.get("parentId"));
                    occurs(node, item.path("occurrences"));
                }
            } else {
                var release = "4.0.1".equals(version) ? FhirRelease.R4 : FhirRelease.select(version);
                var model = FhirR4Importer.importQuestionnaire(bytes, release).model();
                for (var key : List.of("identity", "canonical", "businessVersion"))
                    check(ref, key, get(source, switch (key) {
                        case "canonical" -> "url";
                        case "businessVersion" -> "version";
                        default -> "id";
                    }));
                identity = get(source, "url");
                if (!identity.isEmpty() && source.has("version")) identity += "|" + get(source, "version");
                else unresolved = true;
                if (identity.isEmpty()) identity = get(source, "id");
                var links = new HashMap<String,String>();
                for (var item : model.at("/form/items")) {
                    String id = get(item, "linkId"), pointer = item.at("/sourceRefs/0/pointer").asText();
                    var raw = source.at(pointer);
                    var node = row(rows, id, "form", get(raw, "text"), get(raw, "type"), pointer)
                            .put("linkId", id).put("required", raw.path("required").asBoolean())
                            .put("repeats", raw.path("repeats").asBoolean());
                    if (item.has("parentId")) node.put("parentId", links.get(get(item, "parentId")));
                    links.put(get(item, "id"), id);
                }
            }
        }
        if (!identity.isEmpty()) summary.put("identity", identity);
        String state = "unregistered";
        if (unresolved || identity.isEmpty()) state = "unresolved-model";
        else if (KNOWN.containsKey(identity))
            state = KNOWN.get(identity).equals(Bridge.sha256(bytes)) ? "exact-match" : "conflict";
        else if (ref.has("canonical") && KNOWN.keySet().stream().anyMatch(k -> k.startsWith(get(ref, "canonical") + "|")))
            state = "new-revision";
        summary.put("state", state);
        var nodes = new LinkedHashMap<String,JsonNode>();
        for (var node : rows) require(nodes.put(get(node, "nodeId"), node) == null, "AMBIGUOUS_NODE");
        return new Model(ref, bytes, neutral, summary, nodes);
    }

    private static void check(JsonNode ref, String key, String expected) {
        require(!ref.has(key) || expected.equals(get(ref, key)), "MODEL_REVISION_MISMATCH");
    }

    private static ObjectNode row(ArrayNode rows, String id, String graph, String label, String type, String locator) {
        return rows.addObject().put("nodeId", id).put("graphKind", graph)
                .put("label", label.isBlank() ? id : label).put("type", type).put("sourceLocator", locator);
    }

    private static void occurs(ObjectNode row, JsonNode bounds) {
        row.put("required", bounds.path("min").asInt() > 0)
                .put("repeats", bounds.path("max").isNull() || bounds.path("max").asInt() > 1);
    }

    static void definitionOnly(JsonNode node) {
        if (node.isObject()) {
            require(!"COMPOSITION".equals(get(node, "_type")) && !"QuestionnaireResponse".equals(get(node, "resourceType"))
                    && !node.has("answer") && !node.has("composerName") && !node.has("authored")
                    && !node.path("occurrences").isArray(), "INSTANCE_IN_PACKAGE");
        }
        if (node.isContainerNode()) node.forEach(MappingModels::definitionOnly);
    }

    static void dependency(byte[] bytes) {
        var doc = JsonIO.parseDefinition(bytes);
        definitionOnly(doc);
        // External definition pins are review inputs only. Do not admit arbitrary JSON attachments.
        if (Set.of("StructureDefinition", "ImplementationGuide", "ValueSet", "CodeSystem", "ConceptMap",
                "Questionnaire").contains(get(doc, "resourceType"))) {
            require(bytes.length <= DEFINITION, "INPUT_LIMIT");
            return;
        }
        String kind = doc.has("sources") ? "model" : doc.has("clinical") ? "authoring" : "registry";
        require(Bridge.validate(kind, doc).isEmpty(), "UNSUPPORTED_MAPPING_DOCUMENT");
    }

    private static String opt(byte[] bytes, byte[] neutral, ArrayNode rows) {
        if (neutral == null) {
            // Keep the existing unmanaged scoped XML subset and its secure XML parser.
            var opt = ScopedOpt.read(bytes);
            for (var item : opt.path("nodes")) {
                var key = get(item, "key");
                var node = row(rows, key, "clinical", get(item, "label"), item.path("valueType").asText("group"), key);
                if (item.has("parentKey")) node.set("parentId", item.get("parentKey"));
                occurs(node, item.path("occurs"));
            }
            return get(opt, "templateId");
        }
        // A draft OPT has a projection manifest. Do not infer its paths from labels.
        var envelope = JsonIO.parse(neutral);
        shape("reverse", envelope, "INVALID_MODEL_COMPANION");
        require(Bridge.sha256(bytes).equals(envelope.at("/opt/sha256").textValue())
                && Arrays.equals(bytes, envelope.at("/opt/xml").asText().getBytes(java.nio.charset.StandardCharsets.UTF_8)),
                "MODEL_REVISION_MISMATCH");
        var clinical = new HashMap<String,JsonNode>();
        for (var item : envelope.at("/canonical/clinical/nodes")) clinical.put(get(item, "id"), item);
        for (var item : envelope.at("/manifest/items")) {
            if (!"projected".equals(get(item, "disposition"))) continue;
            var details = clinical.get(get(item, "targetId"));
            if (!"CLUSTER".equals(get(details, "rmClass"))) details = clinical.get(get(details, "parentId"));
            var node = row(rows, get(item, "nodeId"), "clinical", details.at("/labels/0/text").asText(),
                    get(item, "rmClass"), get(item, "path"));
            occurs(node, details.path("occurrences"));
            var parent = clinical.get(get(details, "parentId"));
            if (parent != null && "CLUSTER".equals(get(parent, "rmClass"))) node.set("parentId", parent.get("nodeId"));
        }
        return envelope.at("/opt/templateId").asText();
    }

    /** Transient structural view only. Do not expose values, labels, IDs, cardinalities or answer domains. */
    static void observe(byte[] source, ObjectNode result) {
        require(source != null && source.length <= DEFINITION, "INPUT_LIMIT");
        try {
            var root = JsonIO.parseDefinition(source);
            require("COMPOSITION".equals(get(root, "_type")), "INSTANCE_READER_UNAVAILABLE");
            var rows = result.putArray("models").addObject().put("alias", "tp")
                    .put("derivation", "instance-observed").put("state", "unresolved-model").putArray("nodes");
            observed(root, "/content", "content", "EVALUATION", rows, null);
        } catch (RuntimeException ex) {
            result.remove("models");
            throw new Refusal("INSTANCE_READER_UNAVAILABLE");
        }
    }

    private static void observed(JsonNode parent, String path, String field, String expected,
                                 ArrayNode rows, String parentId) {
        var items = parent.path(field);
        require(items.isArray() && !items.isEmpty(), "INSTANCE_READER_UNAVAILABLE");
        for (int i = 0; i < items.size(); i++) {
            String pointer = path + "/" + i;
            var item = items.get(i);
            String type = get(item, "_type");
            require(rows.size() < 256 && (expected != null ? expected.equals(type)
                    : Set.of("CLUSTER", "ELEMENT").contains(type)), "INSTANCE_READER_UNAVAILABLE");
            String id = "occurrence-" + rows.size();
            if ("ELEMENT".equals(type)) {
                type = item.at("/value/_type").asText();
                require(Set.of("DV_QUANTITY", "DV_TEXT", "DV_COUNT", "DV_BOOLEAN").contains(type),
                        "INSTANCE_READER_UNAVAILABLE");
            }
            var node = row(rows, id, "clinical", type, type, pointer);
            if (parentId != null) node.put("parentId", parentId);
            if ("EVALUATION".equals(type)) {
                require("ITEM_TREE".equals(item.at("/data/_type").asText()), "INSTANCE_READER_UNAVAILABLE");
                observed(item.get("data"), pointer + "/data/items", "items", null, rows, id);
            } else if ("CLUSTER".equals(type)) observed(item, pointer + "/items", "items", null, rows, id);
        }
    }
}
