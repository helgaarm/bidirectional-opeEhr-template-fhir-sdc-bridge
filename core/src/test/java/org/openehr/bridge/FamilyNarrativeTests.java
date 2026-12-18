package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.nio.file.Path;
import java.util.List;

/** Synthetic wording controls independent of the response transport. */
public final class FamilyNarrativeTests {
    private static final String START = "<div xmlns=\"http://www.w3.org/1999/xhtml\" lang=\"en\" xml:lang=\"en\">"
            + "<p>Synthetic family history. In progress for review only.</p>"
            + "<p>The patient answered interview questions about themselves and their relatives. "
            + "The history covers 2023-01-01 (inclusive) to 2026-03-01 (exclusive).</p>"
            + "<p>Patient. Prior symptom reported? No.</p>";
    private static final String WITHHELD = "<p>Relative entry 1. Historical event on 2024-05-01. "
            + "Prior symptom reported? Answer withheld.</p>";
    private static final String ABSENT = "<p>Relative entry 2. Historical event on 2023-06-01. "
            + "Prior symptom reported? Details absent.</p>";
    private static int checks;

    private static void check(boolean condition) {
        if (!condition) throw new AssertionError("Family narrative check " + (checks + 1));
        checks++;
    }

    private static ObjectNode at(JsonNode sample, String path) {
        return (ObjectNode) sample.requiredAt("/occurrences/" + path);
    }

    private static void expect(JsonNode model, JsonNode sample, String html) {
        var before = sample.deepCopy();
        var result = FamilyNarrative.render(model, sample);
        check(result.size() == 2 && "additional".equals(result.path("status").textValue()));
        check((html + "</div>").equals(result.path("div").textValue()));
        check(result.equals(FamilyNarrative.render(model, sample)) && before.equals(sample));
    }

    private static void refused(JsonNode model, JsonNode sample) {
        try {
            FamilyNarrative.render(model, sample);
        } catch (IllegalArgumentException rejection) {
            check("NARRATIVE_SCOPE".equals(rejection.getMessage()) && rejection.getCause() == null);
            return;
        }
        throw new AssertionError("Expected narrative refusal");
    }

    private static void variants(ObjectNode model, ObjectNode original) {
        expect(model, original, START + WITHHELD + ABSENT);
        var sample = original.deepCopy();
        var rows = sample.withArray("occurrences");
        rows.insert(2, rows.remove(4));
        expect(model, sample, START + ABSENT.replace("entry 2", "entry 1") + WITHHELD.replace("entry 1", "entry 2"));
        rows.remove(2);
        at(sample, "1").put("booleanValue", true);
        at(sample, "2/context").put("subjectId", "synthetic-private").put("eventId", "synthetic-other");
        expect(model, sample, START.replace("No.", "Yes.") + WITHHELD);

        for (boolean value : List.of(true, false)) {
            sample = original.deepCopy();
            var group = at(sample, "2").deepCopy().put("id", "family-c");
            rows = sample.withArray("occurrences");
            rows.add(group);
            at(sample, "5/context").put("subjectId", "relative-c").put("eventId", "event-relative-c");
            at(sample, "5/context/effective").put("at", "2025-06-12");
            rows.addObject().put("id", "answer-c").put("parentId", "family-c")
                    .put("clinicalId", "related").put("booleanValue", value);
            String answer = value ? "Yes." : "No.";
            String html = START + WITHHELD + ABSENT + "<p>Relative entry 3. Historical event on 2025-06-12. "
                    + "Prior symptom reported? " + answer + "</p>";
            expect(model, sample, html);
            at(sample, "5/context").put("subjectId", "relative-a");
            at(sample, "5/context/effective").put("at", "2023-01-01");
            expect(model, sample, html.replace("2025-06-12", "2023-01-01"));
        }
    }

    private static void refusals(ObjectNode model, ObjectNode original) {
        refused(model.deepCopy().put("title", "Different draft"), original);
        refused(model, original.deepCopy().put("modelVersion", "2.0.0"));
        for (String row : List.of("0", "2", "4")) {
            for (String key : List.of("respondent", "provenance", "subjectRole")) {
                var sample = original.deepCopy();
                at(sample, row + "/context").put(key, "synthetic-other");
                refused(model, sample);
            }
        }
        for (String date : List.of("2024-02-30", "2024-05-01</p>", "0000-01-01", "2022-12-31", "2026-03-01")) {
            var sample = original.deepCopy();
            at(sample, "2/context/effective").put("at", date);
            refused(model, sample);
        }
        var sample = original.deepCopy();
        at(sample, "0/context").put("subjectId", "other");
        refused(model, sample);
        sample = original.deepCopy();
        at(sample, "1").put("booleanValue", "false");
        refused(model, sample);
        sample = original.deepCopy();
        at(sample, "3/absentReason").put("version", "2");
        refused(model, sample);
        sample = original.deepCopy();
        at(sample, "3").put("booleanValue", false);
        refused(model, sample);
        sample = original.deepCopy();
        at(sample, "3").put("parentId", "family-b");
        refused(model, sample);
        sample = original.deepCopy();
        at(sample, "4").put("collectionPresent", true);
        refused(model, sample);
        sample = original.deepCopy();
        var rows = sample.withArray("occurrences");
        rows.add(rows.get(4).deepCopy());
        rows.add(rows.get(4).deepCopy());
        refused(model, sample);
        while (rows.size() > 2) rows.remove(2);
        refused(model, sample);
    }

    public static void main(String[] args) throws Exception {
        var model = (ObjectNode) JsonIO.parse(JsonIO.read(Path.of("examples/clinical-models/family-history.json")));
        var sample = (ObjectNode) JsonIO.parse(JsonIO.read(Path.of("examples/clinical-samples/family-history.json")));
        variants(model, sample);
        refusals(model, sample);
        System.out.println(checks + " family narrative checks passed.");
    }
}
