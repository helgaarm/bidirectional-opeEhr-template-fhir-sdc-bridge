package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.util.*;

/** Project the view, using only its explicit bindings for answer type and multiplicity. */
final class AuthoringFhir {
    private AuthoringFhir() {}

    static ObjectNode project(JsonNode source) {
        if (!"0.2.0".equals(source.path("schemaVersion").textValue()))
            throw new IllegalArgumentException("AUTHORING_FHIR_UNSUPPORTED");
        String language = source.get("language").textValue();
        String title = source.get("title").textValue();
        var form = FhirR4Exporter.draft(language, title);
        String warning = switch (language) {
            case "nb" -> "Utkast til vurdering. Ikke til klinisk bruk.";
            case "nn" -> "Utkast til vurdering. Ikkje til klinisk bruk.";
            default -> "Draft for review. No clinical use.";
        };
        String escaped = title.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;");
        form.putObject("text").put("status", "additional").put("div",
                "<div xmlns=\"http://www.w3.org/1999/xhtml\" lang=\"" + language + "\" xml:lang=\"" + language
                        + "\"><p>" + escaped + "</p><p>" + warning + "</p></div>");

        Map<String,JsonNode> clinical = new HashMap<>(), bindings = new HashMap<>();
        for (var node : source.get("clinical")) clinical.put(node.get("id").textValue(), node);
        for (var link : source.get("bindings"))
            bindings.put(link.get("presentationId").textValue(), clinical.get(link.get("clinicalId").textValue()));

        Map<String,ObjectNode> items = new LinkedHashMap<>();
        for (var row : source.get("presentation")) {
            String id = row.get("id").textValue();
            String type = row.get("kind").textValue();
            var node = bindings.get(id);
            String label = row.get("label").textValue();
            ObjectNode item;
            if (type.equals("display")) {
                item = JsonIO.MAPPER.createObjectNode().put("linkId", id).put("type", type).put("text", label);
            } else {
                if (type.equals("question")) type = switch (node.get("valueType").textValue()) {
                    case "boolean" -> "boolean";
                    case "text" -> "text";
                    case "count" -> "integer";
                    default -> throw new IllegalArgumentException("AUTHORING_R4_UNSUPPORTED");
                };
                item = FhirR4Exporter.item(id, type, label, node != null && node.at("/occurs/min").asInt() == 1,
                        node != null && node.at("/occurs/max").isNull());
            }
            var parent = row.has("parentId") ? items.get(row.get("parentId").textValue()) : form;
            parent.withArray("item").add(item);
            items.put(id, item);
        }
        // A visual container must not turn a set of optional answers into a mandatory answer.
        for (var item : new ArrayList<>(items.values()).reversed()) {
            if (!item.has("item") || bindings.containsKey(item.get("linkId").textValue())) continue;
            for (var child : item.get("item"))
                if (child.path("required").asBoolean()) item.put("required", true);
        }
        for (var rule : source.get("rules")) {
            items.get(rule.get("targetId").textValue()).putArray("enableWhen").addObject()
                    .put("question", rule.get("sourceId").textValue()).put("operator", "=")
                    .put("answerBoolean", rule.get("expected").booleanValue());
        }
        return form;
    }
}
