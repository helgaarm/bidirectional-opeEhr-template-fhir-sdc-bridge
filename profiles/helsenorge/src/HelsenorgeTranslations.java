package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.util.HashSet;
import java.util.LinkedHashSet;
import java.util.Locale;
import java.util.Set;
import static org.openehr.bridge.HelsenorgeForms.*;

/** A closed, source-bound label overlay. No input pointer is evaluated or used to add a field. */
final class HelsenorgeTranslations {
    private HelsenorgeTranslations() {}

    private static final Set<String> FIELDS = Set.of("schemaVersion", "id", "version", "author",
            "status", "sourceSha256", "webTemplateSha256", "variants");
    private static final Set<String> IDENTITY = Set.of("id", "url", "name", "language", "version", "labels");
    private static final String GUID = "[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}";

    static ObjectNode apply(JsonNode source, JsonNode mapping, String requested, String digest,
                            String template, Helsenorge.Review review) {
        if (!subset(mapping, FIELDS) || !"1.0".equals(mapping.path("schemaVersion").textValue())
                || !"draft".equals(mapping.path("status").textValue())
                || !mapping.path("id").asText("").matches("[a-z][a-z0-9.-]{0,95}") || !mapping.path("id").isTextual()
                || !version(mapping.path("version").textValue()) || !label(mapping.path("author"))
                || !mapping.path("variants").isArray() || mapping.get("variants").isEmpty()
                || mapping.get("variants").size() > 16 || mapping.has("webTemplateSha256")
                && (!mapping.get("webTemplateSha256").isTextual()
                || !mapping.get("webTemplateSha256").textValue().matches("[0-9a-f]{64}"))) {
            review.error("mapping", "", "TRANSLATION_MANIFEST_INVALID");
            return null;
        }
        if (!digest.equals(mapping.path("sourceSha256").textValue())) {
            review.error("mapping", "/sourceSha256", "TRANSLATION_SOURCE_MISMATCH");
            return null;
        }
        if (template != null && !template.equals(mapping.path("webTemplateSha256").textValue())) {
            review.error("mapping", "/webTemplateSha256", "TRANSLATION_TEMPLATE_MISMATCH");
            return null;
        }
        if (!"Questionnaire".equals(source.path("resourceType").textValue())
                || !Set.of("draft", "active").contains(source.path("status").asText(""))
                || !language(source.path("language").textValue()) || !label(source.path("title"))
                || !source.has("item") || source.path("item").isEmpty()) {
            review.error("source", "", "TRANSLATION_SOURCE_INCOMPLETE");
            return null;
        }
        // Replacing the identity must never hide a malformed resource or transfer an existing
        // attestation, submitted identifier, security context or an existing translation.
        try {
            FhirR4Importer.importQuestionnaire(Conversions.compact(source));
        } catch (IllegalArgumentException invalid) {
            review.error("source", "", "Q_R4_READER_REFUSED");
            return null;
        }
        if (source.has("meta")) {
            HelsenorgeForms.inspect(source, Conversions.compact(source), review);
            review.error("source", "/meta", "SOURCE_METADATA_REQUIRES_REVIEW");
            return null;
        }

        var fields = new LinkedHashSet<String>();
        for (String field : java.util.List.of("title", "description", "purpose"))
            if (source.has(field)) fields.add("/" + field);
        codeDisplays(source, "", fields);
        collect(source.path("item"), "/item", fields, review);
        for (var path : fields)
            if (!label(source.at(path))) review.error("source", path, "SOURCE_LABEL_INVALID");
        var tags = new HashSet<String>();
        var ids = new HashSet<String>();
        var canonicals = new HashSet<String>();
        JsonNode selected = null;
        int index = 0;
        for (var variant : mapping.get("variants")) {
            String p = "/variants/" + index++;
            String language = variant.path("language").textValue();
            String id = variant.path("id").textValue(), url = variant.path("url").textValue();
            if (!subset(variant, IDENTITY) || !language(language) || !name(variant.path("name").textValue())
                    || !version(variant.path("version").textValue()) || id == null || !id.matches(GUID)
                    || !canonical(url) || !url.startsWith("https://")) {
                review.error("mapping", p, "VARIANT_IDENTITY_INVALID");
                continue;
            }
            if (!tags.add(language.toLowerCase(Locale.ROOT)) || !ids.add(id.toLowerCase(Locale.ROOT))
                    || !canonicals.add(url) || id.equalsIgnoreCase(source.path("id").asText(""))
                    || url.equals(source.path("url").textValue()))
                review.error("mapping", p, "VARIANT_IDENTITY_COLLISION");
            var labels = variant.path("labels");
            if (!labels.isObject() || labels.size() != fields.size() || !labels.propertyStream().allMatch(
                    entry -> fields.contains(entry.getKey()) && label(entry.getValue()))) {
                review.error("mapping", p + "/labels", "VARIANT_LABEL_SET_MISMATCH");
            }
            if (language.equalsIgnoreCase(requested)) selected = variant;
        }
        if (selected == null) review.error("mapping", "/variants", "LANGUAGE_NOT_SUPPLIED");
        if (review.blocked() || selected == null) return null;
        ObjectNode target = source.deepCopy();
        var trace = review.result.putObject("manifest");
        trace.put("id", mapping.get("id").textValue()).put("version", mapping.get("version").textValue())
                .put("approval", "unreviewed").put("sourceLanguage", source.get("language").textValue())
                .put("language", selected.get("language").textValue())
                .put("templateBindingVerified", template != null);
        var previous = trace.putObject("sourceIdentity");
        for (String key : java.util.List.of("id", "url", "name", "version", "status", "experimental"))
            if (source.has(key)) previous.set(key, source.get(key));
        var changes = trace.putArray("changedPointers");
        for (String key : java.util.List.of("id", "url", "name", "version", "language")) {
            if (!source.path(key).equals(selected.get(key))) changes.add("/" + key);
            target.set(key, selected.get(key).deepCopy());
        }
        if (!"draft".equals(target.path("status").textValue())) changes.add("/status");
        if (!target.path("experimental").asBoolean(false)) changes.add("/experimental");
        target.put("status", "draft").put("experimental", true);
        var rows = trace.putArray("labels");
        var embedded = trace.putArray("embeddedTranslations");
        for (String field : fields) {
            int cut = field.lastIndexOf('/');
            var next = selected.get("labels").get(field);
            var parent = (ObjectNode) target.at(field.substring(0, cut));
            String primitive = "_" + field.substring(cut + 1);
            if (("_title".equals(primitive) || "_text".equals(primitive)) && parent.has(primitive)) {
                String pointer = field.substring(0, cut) + "/" + primitive;
                if (!matchesTranslations(parent.get(primitive), source, field, mapping.path("variants"))) {
                    review.error("source", pointer, "EMBEDDED_TRANSLATION_CONFLICT");
                    return null;
                }
                embedded.addObject().put("pointer", pointer).set("original", parent.remove(primitive));
                changes.add(pointer);
                review.warn("source", pointer, "TRANSLATIONS_PRESERVED_IN_MANIFEST");
            }
            var row = rows.addObject().put("pointer", field);
            if (parent.has("linkId")) row.set("linkId", parent.get("linkId"));
            if (!target.at(field).equals(next)) changes.add(field);
            parent.set(field.substring(cut + 1), next);
        }
        if (!embedded.isEmpty() && embedded.size() != fields.size()) {
            review.error("source", "", "EMBEDDED_TRANSLATION_INCOMPLETE");
            return null;
        }
        review.warn("mapping", "/variants", "BILINGUAL_REVIEW_REQUIRED");
        return target;
    }

    // Accept only the complete R4 title/text matrix emitted by the ADL projection.
    // Check every variant, including languages other than the selected one.
    private static boolean matchesTranslations(JsonNode primitive, JsonNode source, String path, JsonNode variants) {
        var list = primitive.path("extension");
        if (primitive.size() != 1 || !list.isArray() || list.isEmpty() || list.size() + 1 != variants.size())
            return false;
        var values = new java.util.HashMap<String, JsonNode>();
        values.put(source.path("language").textValue(), source.at(path));
        for (var ext : list) {
            var pair = ext.path("extension");
            if (!"http://hl7.org/fhir/StructureDefinition/translation".equals(ext.path("url").textValue())
                    || ext.size() != 2 || !pair.isArray() || pair.size() != 2
                    || pair.get(0).size() != 2 || !"lang".equals(pair.at("/0/url").textValue())
                    || pair.get(1).size() != 2 || !"content".equals(pair.at("/1/url").textValue())
                    || !language(pair.at("/0/valueCode").textValue()) || !label(pair.at("/1/valueString"))
                    || values.put(pair.at("/0/valueCode").textValue(), pair.at("/1/valueString")) != null)
                return false;
        }
        for (var variant : variants)
            if (!variant.get("labels").get(path).equals(values.get(variant.get("language").textValue()))) return false;
        return true;
    }

    private static void codeDisplays(JsonNode owner, String p, Set<String> fields) {
        int index = 0;
        for (var code : owner.path("code")) {
            if (code.has("display")) fields.add(p + "/code/" + index + "/display");
            index++;
        }
    }

    private static void collect(JsonNode items, String p, Set<String> fields, Helsenorge.Review review) {
        int index = 0;
        for (var item : items) {
            String path = p + "/" + index++;
            if (!label(item.path("text"))) review.error("source", path + "/text", "Q_TEXT_REQUIRED");
            fields.add(path + "/text");
            if (item.has("prefix")) fields.add(path + "/prefix");
            codeDisplays(item, path, fields);
            int i = 0;
            for (var option : item.path("answerOption")) {
                if (option.path("valueCoding").has("display"))
                    fields.add(path + "/answerOption/" + i + "/valueCoding/display");
                i++;
            }
            // A comparison operand is data, never UI text. Translation could change enablement.
            for (var rule : item.path("enableWhen"))
                if (rule.has("answerString") || rule.path("answerCoding").has("display"))
                    review.error("source", path + "/enableWhen", "LANGUAGE_DEPENDENT_RULE");
            int e = 0;
            for (var ext : item.path("extension")) {
                if ("http://hl7.org/fhir/StructureDefinition/questionnaire-itemControl".equals(ext.path("url").asText()))
                    review.error("source", path + "/extension", "ITEM_CONTROL_WIRE_CONFLICT");
                if (ext.path("valueCoding").has("display"))
                    fields.add(path + "/extension/" + e + "/valueCoding/display");
                e++;
            }
            collect(item.path("item"), path + "/item", fields, review);
        }
    }
}
