package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.util.*;

/** Wire-level Questionnaire rules for the shared, release-selected form subset. */
final class DefinitionQuestionnaire {
    private DefinitionQuestionnaire() {}

    static boolean language(String tag) {
        try {
            return !tag.isEmpty() && !tag.equalsIgnoreCase("und")
                    && !new Locale.Builder().setLanguageTag(tag).build().getLanguage().isEmpty();
        } catch (IllformedLocaleException e) { return false; }
    }

    static String label(JsonNode rows, String language) {
        String value = null;
        Set<String> languages = new HashSet<>();
        for (var row : rows) {
            String tag = row.required("language").asText();
            String text = row.required("text").asText();
            if (!language(tag) || !languages.add(tag.toLowerCase(Locale.ROOT)) || !FhirR4Exporter.validText(text)) return null;
            if (tag.equalsIgnoreCase(language)) value = text;
        }
        return value;
    }

    private static void translations(ObjectNode resource, String key, JsonNode rows, String language, String base) {
        for (var row : rows) {
            String tag = row.path("language").asText();
            if (tag.equalsIgnoreCase(language)) continue;
            var extension = resource.withObject("_" + key).withArray("extension").addObject()
                    .put("url", base + "translation").putArray("extension");
            extension.addObject().put("url", "lang").put("valueCode", tag);
            extension.addObject().put("url", "content").put("valueString", row.path("text").asText());
        }
    }

    static ObjectNode write(JsonNode model, String language, String version,
                            Map<String,ClinicalForms.Count> counts, String base) {
        var title = model.at("/metadata/title");
        var q = FhirR4Exporter.draft(language, label(title, language));
        translations(q, "title", title, language, base);
        Map<String,ObjectNode> index = new HashMap<>();
        for (var form : model.at("/form/items")) {
            String type = form.path("answerType").asText("group");
            if (type.equals("choice") && version.equals("5.0.0")) type = "coding";
            var labels = form.path("labels");
            var item = FhirR4Exporter.item(form.path("linkId").asText(), type, label(labels, language),
                    form.path("required").asBoolean(), form.path("repeats").asBoolean());
            translations(item, "text", labels, language, base);
            var count = counts.get(form.required("id").asText());
            if (count.min() > 1) item.withArray("extension").addObject()
                    .put("url", base + "questionnaire-minOccurs").put("valueInteger", count.min());
            if (count.emitMaximum()) item.withArray("extension").addObject()
                    .put("url", base + "questionnaire-maxOccurs").put("valueInteger", count.max());
            if (type.equals("coding")) item.put("answerConstraint", "optionsOnly");
            for (var term : form.path("options")) {
                // The system remains scoped to the source archetype in the binding manifest.
                // Never substitute a global terminology URI or a verified equivalence.
                item.withArray("answerOption").addObject().putObject("valueCoding")
                        .put("code", term.required("code").asText()).put("display", term.required("display").asText());
            }
            var parent = form.has("parentId") ? index.get(form.path("parentId").asText()) : q;
            parent.withArray("item").add(item);
            index.put(form.path("id").asText(), item);
        }
        return q;
    }
}
