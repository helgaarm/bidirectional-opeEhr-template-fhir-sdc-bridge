package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.time.DateTimeException;
import java.time.LocalDate;

/** English review text for one synthetic definition, after sample and execution checks. */
final class FamilyNarrative {
    private static final String DEFINITION = "36527a723da9915493cce8ca75354da162368cb0249094f70544833db7a2ae0e";

    private FamilyNarrative() {}

    private static void require(boolean condition) {
        if (!condition) throw new IllegalArgumentException("NARRATIVE_SCOPE");
    }

    private static LocalDate day(JsonNode value) {
        require(value.isTextual() && value.textValue().matches("[0-9]{4}-[0-9]{2}-[0-9]{2}")
                && !value.textValue().startsWith("0000"));
        try {
            return LocalDate.parse(value.textValue());
        } catch (DateTimeException invalid) {
            throw new IllegalArgumentException("NARRATIVE_SCOPE");
        }
    }

    private static JsonNode interview(JsonNode group, boolean patient) {
        var context = group.path("context");
        String subject = context.path("subjectId").textValue();
        require((patient ? "history" : "family").equals(group.path("clinicalId").textValue())
                && group.path("collectionPresent").isBoolean()
                && (patient ? "patient" : "relative").equals(context.path("subjectRole").textValue())
                && subject != null && !subject.isBlank() && subject.equals("index") == patient
                && "index".equals(context.path("respondent").textValue())
                && "interview".equals(context.path("provenance").textValue()));
        return context.path("effective");
    }

    private static String answer(JsonNode field, JsonNode group, JsonNode withheld) {
        require((withheld == null ? "personal" : "related").equals(field.path("clinicalId").textValue())
                && group.path("id").isTextual() && group.path("id").equals(field.get("parentId"))
                && field.size() == 4);
        if (field.has("absentReason")) {
            require(withheld != null && withheld.equals(field.get("absentReason")));
            return "Answer withheld.";
        }
        require(field.path("booleanValue").isBoolean());
        return field.get("booleanValue").booleanValue() ? "Yes." : "No.";
    }

    static ObjectNode render(JsonNode model, JsonNode sample) {
        require(model != null && model.isObject() && DEFINITION.equals(ScopedManifest.definitionHash(model))
                && sample != null && model.get("id").equals(sample.get("modelId"))
                && model.get("version").equals(sample.get("modelVersion"))
                && model.get("schemaVersion").equals(sample.get("schemaVersion"))
                && ScopedManifest.clinicalHash(model).equals(sample.path("clinicalSha256").textValue()));
        var rows = sample.path("occurrences");
        require(rows.isArray() && rows.size() >= 3 && rows.size() <= 8);
        var history = rows.get(0);
        var interval = interview(history, true);
        var start = day(interval.path("start"));
        var end = day(interval.path("end"));
        require(history.get("collectionPresent").booleanValue() && start.isBefore(end));

        // Only calendar dates and occurrence numbers enter the fixed XHTML vocabulary.
        var html = new StringBuilder("<div xmlns=\"http://www.w3.org/1999/xhtml\" lang=\"en\" xml:lang=\"en\">")
                .append("<p>Synthetic family history. In progress for review only.</p>")
                .append("<p>The patient answered interview questions about themselves and their relatives. ")
                .append("The history covers ").append(start).append(" (inclusive) to ").append(end)
                .append(" (exclusive).</p><p>Patient. Prior symptom reported? ")
                .append(answer(rows.get(1), history, null)).append("</p>");
        var withheld = model.at("/clinical/3/absence/reasons/0");
        int entry = 0;
        for (int i = 2; i < rows.size();) {
            var group = rows.get(i++);
            var event = day(interview(group, false).path("at"));
            require(entry < 3 && history.get("id").equals(group.get("parentId"))
                    && !event.isBefore(start) && event.isBefore(end));
            // An absent details collection consumes no field. Entries need not be distinct people.
            String detail = group.get("collectionPresent").booleanValue()
                    ? answer(rows.path(i++), group, withheld) : "Details absent.";
            html.append("<p>Relative entry ").append(++entry).append(". Historical event on ")
                    .append(event).append(". Prior symptom reported? ").append(detail).append("</p>");
        }
        return JsonIO.MAPPER.createObjectNode().put("status", "additional").put("div", html.append("</div>").toString());
    }
}
