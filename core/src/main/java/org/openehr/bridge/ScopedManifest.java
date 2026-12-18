package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.util.*;

/** The companion holds declarations the selected native grammar cannot supply. No embedded source model. */
final class ScopedManifest {
    static final String POLICY = "scoped-review/1.0.0";
    private static final String[] COMMON = {
            "definition", "subject", "timing", "scopeId", "scope", "absence", "terms"
    };

    private ScopedManifest() {}

    static void require(boolean valid, String code) {
        if (!valid) throw new IllegalArgumentException(code);
    }

    private static void copy(JsonNode source, ObjectNode target, String... fields) {
        for (var field : fields) if (source.has(field)) target.set(field, source.get(field));
    }

    private static void shape(JsonNode manifest) {
        require(SchemaChecks.validate("scoped-manifest", manifest).isEmpty(), "MANIFEST_SCHEMA");
    }

    static String clinicalHash(JsonNode model) {
        return Authoring.digest(Authoring.clinicalPart(model));
    }

    static String definitionHash(JsonNode model) {
        return Authoring.digest((ObjectNode) Authoring.sorted(model));
    }

    private static Map<String,JsonNode> index(JsonNode rows, String field) {
        var result = new LinkedHashMap<String,JsonNode>();
        for (var row : rows)
            require(result.putIfAbsent(row.get(field).textValue(), row) == null, "DUPLICATE_MAPPING");
        return result;
    }

    private static void order(JsonNode rows, String field, ArrayNode into) {
        for (var row : rows) into.add(row.get(field).textValue());
    }

    /** For OPT, the grammar fixes the sibling order. Use the checked clinical tree, never display order. */
    private static Map<String,String> keys(JsonNode model, JsonNode facts, boolean sdc, boolean proposed) {
        var result = new HashMap<String,String>();
        if (sdc) {
            if (proposed) {
                for (var node : model.get("clinical")) {
                    String id = node.get("id").textValue();
                    result.put(id, id);
                }
            } else for (var edge : model.get("bindings"))
                result.put(edge.get("clinicalId").textValue(), edge.get("presentationId").textValue());
        } else {
            var nativeRows = facts.get("nodes");
            var clinical = Authoring.clinicalPart(model).get("clinical");
            require(nativeRows.size() == clinical.size(), "NATIVE_CARDINALITY");
            for (int i = 0; i < clinical.size(); i++)
                result.put(clinical.get(i).get("id").textValue(), nativeRows.get(i).get("key").textValue());
        }
        require(result.size() == model.get("clinical").size(), "INCOMPLETE_BINDINGS");
        return result;
    }

    static ObjectNode split(JsonNode model, JsonNode facts, String nativeHash, String format, String layout,
                            String origin) {
        boolean sdc = format.equals("sdc");
        boolean proposed = layout.equals("clinical-order");
        require(sdc ? layout.equals("authored") || proposed : layout.equals("clinical"), "LAYOUT");
        var manifest = JsonIO.MAPPER.createObjectNode().put("schemaVersion", "1.0.0").put("policy", POLICY)
                .put("origin", origin).put("format", format).put("layout", layout)
                .put("modelId", model.get("id").textValue()).put("nativeSha256", nativeHash);
        if (origin.equals("projection"))
            manifest.put("clinicalSha256", clinicalHash(model)).put("definitionSha256", definitionHash(model));
        copy(model, manifest, "context");
        if (sdc) {
            order(model.get("presentation"), "id", manifest.putArray("itemOrder"));
            order(model.get("bindings"), "clinicalId", manifest.putArray("bindingOrder"));
            order(model.get("rules"), "targetId", manifest.putArray("ruleOrder"));
        } else copy(model, manifest, "version", "presentation", "bindings", "rules");
        var keys = keys(model, facts, sdc, proposed);
        var links = manifest.putArray("links");
        for (var node : model.get("clinical")) {
            String id = node.get("id").textValue();
            var link = links.addObject().put("key", keys.get(id)).put("id", id);
            copy(node, link, COMMON);
            if (sdc) {
                if (!proposed) copy(node, link, "label");
                copy(node, link, "collection");
                if (node.has("absence") && ClinicalRules.nullable(node))
                    link.set("presentMin", node.at("/occurs/min"));
                if (node.has("units")) {
                    var limits = link.putArray("unitLimits");
                    for (var unit : node.get("units"))
                        copy(unit, limits.addObject(), "code", "precision", "precisionMode", "lower", "upper");
                }
            } else copy(node, link, "units", "countRange");
        }
        return manifest;
    }

    /** The native reader supplied the hierarchy, type, counts and labels. A companion cannot override them. */
    static ObjectNode join(String format, byte[] artifact, JsonNode facts, JsonNode manifest) {
        shape(manifest);
        String nativeHash = Bridge.sha256(artifact);
        require(format.equals(manifest.get("format").textValue()), "FORMAT_MISMATCH");
        require(nativeHash.equals(manifest.get("nativeSha256").textValue()), "NATIVE_HASH_MISMATCH");
        String origin = manifest.get("origin").textValue();
        String layout = manifest.get("layout").textValue();
        boolean projected = origin.equals("projection");
        boolean sdc = format.equals("sdc");
        boolean proposed = layout.equals("clinical-order");
        require(!proposed || projected && sdc, "LAYOUT");
        if (!sdc) require(projected == facts.has("sourceSha256"), "PROVENANCE_CONFLICT");
        if (sdc && !projected)
            require(!facts.path("url").asText().toLowerCase(Locale.ROOT).startsWith("https://example.org/fhir/questionnaire/"),
                    "PROVENANCE_CONFLICT");
        var links = index(manifest.get("links"), "key");
        var rows = index(facts.get("nodes"), "key");
        var model = JsonIO.MAPPER.createObjectNode().put("schemaVersion", ClinicalRules.VERSION)
                .put("id", manifest.get("modelId").textValue()).put("status", "draft");
        copy(sdc ? facts : manifest, model, "version");
        copy(facts, model, "language", "title");
        copy(manifest, model, "context");
        var nodes = model.putArray("clinical");
        for (var entry : links.entrySet()) {
            var nativeRow = rows.get(entry.getKey());
            require(nativeRow != null && !"display".equals(nativeRow.get("kind").textValue()), "UNKNOWN_NATIVE_KEY");
            var supplement = entry.getValue();
            var node = nodes.addObject().put("id", supplement.get("id").textValue());
            if (nativeRow.has("parentKey")) {
                var parent = links.get(nativeRow.get("parentKey").textValue());
                require(parent != null, "UNBOUND_PARENT");
                node.set("parentId", parent.get("id"));
            }
            copy(nativeRow, node, "kind", "valueType");
            node.set("occurs", nativeRow.get("occurs").deepCopy());
            copy(supplement, node, COMMON);
            copy(sdc && !proposed ? supplement : nativeRow, node, "label");
            if (sdc) {
                copy(supplement, node, "collection");
                copy(nativeRow, node, "countRange");
                if (supplement.has("presentMin")) {
                    require(nativeRow.at("/occurs/min").intValue() == 0, "CONFLICTING_ABSENCE");
                    ((ObjectNode)node.get("occurs")).set("min", supplement.get("presentMin"));
                }
                if (nativeRow.has("unitCodes")) units(nativeRow.get("unitCodes"), supplement.path("unitLimits"), node);
            } else {
                copy(nativeRow, node, "collection");
                copy(supplement, node, "units", "countRange");
                if (nativeRow.has("valueRequired"))
                    require(node.has("absence") && nativeRow.get("valueRequired").booleanValue()
                            != ClinicalRules.nullable(node), "CONFLICTING_ABSENCE");
            }
        }
        if (sdc) view(model, rows, links, manifest, proposed);
        else copy(manifest, model, "presentation", "bindings", "rules");

        // Rebuild the residual and require exact agreement, including order, discriminator and absence policy.
        require(Bridge.validate("authoring", model).isEmpty(), "INVALID_JOINED_MODEL");
        if (facts.has("sourceSha256"))
            require(clinicalHash(model).equals(facts.get("sourceSha256").textValue()), "CLINICAL_LOCK");
        require(manifest.equals(split(model, facts, nativeHash, format, layout, origin)), "MANIFEST_CONFLICT");
        if (sdc) {
            // A review-generated URL or narrative is distinct from the native items in an independent input.
            var draft = ScopedFhir.write(proposed ? Authoring.proposeView(model) : model);
            byte[] encoded = Conversions.compact(draft);
            require(ScopedFhir.read(encoded).get("nodes").equals(facts.get("nodes")), "NATIVE_CONTENT_CONFLICT");
            if (projected) require(Arrays.equals(artifact, encoded), "NATIVE_REPLAY");
        } else if (projected) {
            var xml = ScopedOpt.write(model, clinicalHash(model));
            require(Arrays.equals(artifact, xml.getBytes(java.nio.charset.StandardCharsets.UTF_8)), "NATIVE_REPLAY");
        }
        return model;
    }

    private static void units(JsonNode codings, JsonNode limits, ObjectNode node) {
        require(codings.size() == limits.size(), "MISSING_UNIT_LIMITS");
        var units = node.putArray("units");
        for (int i = 0; i < codings.size(); i++) {
            var coding = codings.get(i);
            var domain = limits.get(i);
            require(coding.get("code").equals(domain.get("code")), "UNIT_KEY_MISMATCH");
            ObjectNode unit = coding.deepCopy();
            copy(domain, unit, "precision", "precisionMode", "lower", "upper");
            units.add(unit);
        }
    }

    private static void view(ObjectNode model, Map<String,JsonNode> rows, Map<String,JsonNode> links,
                             JsonNode manifest, boolean proposed) {
        var view = model.putArray("presentation");
        var bindings = model.putArray("bindings");
        var rules = model.putArray("rules");
        if (proposed) return; // Generated layout must reproduce from the clinical-only definition below.
        var byId = index(manifest.get("links"), "id");
        require(manifest.get("itemOrder").size() == rows.size(), "INCOMPLETE_VIEW");
        for (var name : manifest.get("itemOrder")) {
            var row = rows.get(name.textValue());
            require(row != null, "UNKNOWN_VIEW_KEY");
            String kind = row.get("kind").textValue();
            var item = view.addObject().put("id", name.textValue())
                    .put("kind", kind.equals("field") ? "question" : kind);
            item.set("label", row.get("label"));
            if (row.has("parentKey")) item.set("parentId", row.get("parentKey"));
        }
        require(manifest.get("bindingOrder").size() == links.size(), "INCOMPLETE_BINDINGS");
        for (var name : manifest.get("bindingOrder")) {
            var link = byId.get(name.textValue());
            require(link != null, "UNKNOWN_BINDING");
            bindings.addObject().put("clinicalId", name.textValue()).set("presentationId", link.get("key"));
        }
        for (var key : manifest.get("ruleOrder")) {
            var row = rows.get(key.textValue());
            require(row != null && row.has("condition"), "UNKNOWN_CONDITION");
            rules.addObject().put("kind", "enable-when-boolean").put("targetId", key.textValue())
                    .put("sourceId", row.at("/condition/sourceKey").textValue())
                    .put("expected", row.at("/condition/expected").booleanValue());
        }
    }
}
