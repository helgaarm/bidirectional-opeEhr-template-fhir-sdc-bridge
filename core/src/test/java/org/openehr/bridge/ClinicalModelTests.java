package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.nio.file.Path;
import java.util.List;
import java.util.function.Consumer;

/** Synthetic changes to clinical definitions and occurrences. No target format needed. */
public final class ClinicalModelTests {
    private static int checks;
    private static final String MARKER = "private-synthetic-marker";
    private record Pair(ObjectNode model, ObjectNode sample) {}

    private static Pair pair(String name) throws Exception {
        return new Pair(file("clinical-models", name), file("clinical-samples", name));
    }

    private static ObjectNode file(String folder, String name) throws Exception {
        return (ObjectNode) JsonIO.parse(JsonIO.read(Path.of("examples", folder, name + ".json")));
    }

    private static void check(boolean ok) {
        if (!ok) throw new AssertionError("Clinical check " + (checks + 1));
        checks++;
    }

    private static void refuses(Runnable call) {
        try { call.run(); } catch (IllegalArgumentException expected) { checks++; return; }
        throw new AssertionError("Expected refusal at " + (checks + 1));
    }

    private static ObjectNode at(JsonNode doc, String path) { return (ObjectNode) doc.at(path); }
    private static byte[] bytes(JsonNode doc) { return Conversions.compact(doc); }
    private static ObjectNode inspect(JsonNode model) { return ClinicalSamples.inspect(bytes(model)); }

    private static void expect(ObjectNode report, String code) {
        check(!report.get("clinicalApproval").booleanValue());
        check(!report.toString().contains(MARKER));
        check(report.get("valid").booleanValue() == (code == null));
        if (code == null) check(report.get("diagnostics").isEmpty());
        else {
            for (var issue : report.get("diagnostics")) if (code.equals(issue.get("code").textValue())) return;
            throw new AssertionError("Missing " + code + " at " + checks);
        }
    }

    private static void definition(Pair pair, String code, Consumer<ObjectNode> mutate) {
        var model = pair.model().deepCopy();
        mutate.accept(model);
        expect(inspect(model), code);
    }

    private static void sample(Pair pair, String code, Consumer<ObjectNode> mutate) {
        var sample = pair.sample().deepCopy();
        mutate.accept(sample);
        expect(ClinicalSamples.check(bytes(pair.model()), bytes(sample)), code);
    }

    private static void revision(Pair pair, String dimension, Consumer<ObjectNode> mutate) {
        var model = pair.model().deepCopy();
        mutate.accept(model);
        var delta = AuthoringDiff.compare(bytes(pair.model()), bytes(model));
        check(!delta.get("declaredPropertiesEqual").booleanValue());
        check(delta.get("changes").size() == 1 && dimension.equals(delta.at("/changes/0/dimension").textValue()));
        check("not-assessed".equals(delta.get("semanticEquivalence").textValue()));
        var report = ClinicalSamples.check(bytes(model), bytes(pair.sample()));
        expect(report, dimension.equals("presentation") ? null : "CLINICAL_REVISION_MISMATCH");
    }

    private static void writers(Pair pair, String layout, String rows, String... codes) {
        var model = pair.model();
        var info = inspect(model);
        expect(info, null);
        check(info.get("minimumStructuralRows").asText().equals(rows));
        check(info.get("clinicalSha256").equals(pair.sample().get("clinicalSha256")));
        check(!info.get("exceedsSampleRowLimit").booleanValue());
        sample(pair, null, s -> {});
        for (var mode : List.of("extended", "strict")) {
            var blocked = Authoring.project(bytes(model), mode, "2026-12-18", layout);
            check(blocked.size() == 2 && blocked.path("report").isObject() && blocked.has("schemaVersion"));
            check(blocked.at("/report/clinicalSha256").equals(info.get("clinicalSha256")));
            check("blocked".equals(blocked.at("/report/status").textValue()));
            check(blocked.at("/report/coverage/exportedBindings").intValue() == 0);
            check(Authoring.verify(bytes(model), bytes(blocked)));
            var message = Authoring.explain(bytes(model), bytes(blocked));
            for (String code : codes) check(message.contains(code));
            for (var target : List.of("opt", "questionnaire"))
                refuses(() -> Authoring.export(bytes(model), bytes(blocked), target));
            at(blocked, "/report").put("status", "review");
            check(!Authoring.verify(bytes(model), bytes(blocked)));
        }
        refuses(() -> AuthoringFhir.project(model));
        refuses(() -> AuthoringOpt.project(Authoring.clinicalPart(model), info.get("clinicalSha256").asText()));
    }

    public static void main(String[] args) throws Exception {
        var mass = pair("paired-measurements");
        var family = pair("family-history");
        var episode = pair("episode-review");
        writers(mass, "authored", "4", "UNSUPPORTED_EVENT_SCOPE", "UNSUPPORTED_UNIT_CONSTRAINTS",
                "UNSUPPORTED_RECORDED_TIME", "UNSUPPORTED_ABSENCE", "FINITE_MULTIPLICITY");
        writers(family, "clinical-order", "3", "UNSUPPORTED_COLLECTION", "UNSUPPORTED_TIME_CONTAINMENT");
        writers(episode, "authored", "0", "UNSUPPORTED_EFFECTIVE_TIME", "UNSUPPORTED_COUNT_RANGE");
        expect(inspect(file("authoring", "paired-measurements")), "SCOPED_DEFINITION_REQUIRED");
        var delta = AuthoringDiff.compare(bytes(file("authoring", "episode-review")), bytes(episode.model()));
        check(delta.toString().contains("scope.effective") && delta.toString().contains("schemaVersion"));
        check(!Bridge.validate("clinical-sample", mass.sample()).isEmpty());
        definitions(mass, family, episode);
        context(mass, family);
        values(mass, episode);
        multiplicity(mass, family, episode);
        changes(mass, family, episode);
        System.out.println(checks + " scoped clinical model checks passed.");
    }

    private static void definitions(Pair mass, Pair family, Pair episode) {
        definition(mass, "SCHEMA", m -> m.put("schemaVersion", "0.2.0"));
        definition(mass, "SCHEMA", m -> at(m, "/clinical/1").remove("absence"));
        definition(mass, "SCHEMA", m -> at(m, "/clinical/0").remove("collection"));
        definition(mass, "SCOPE_OWNER", m -> at(m, "/clinical/0").put("scopeId", "mass"));
        definition(mass, "SCOPE_NOT_INHERITED", m -> at(m, "/clinical/0").remove("scope"));
        definition(mass, "CONTEXT_INVENTORY", m -> m.withArray("context").remove(1));
        definition(mass, "CONFLICTING_SCOPE", m -> at(m, "/clinical/1").put("timing", "current"));
        definition(mass, "CONFLICTING_SCOPE", m -> at(m, "/clinical/1").put("subject", "relative"));
        definition(mass, "RESPONDENT_REQUIRED", m -> at(m, "/clinical/0").put("subject", "respondent"));
        definition(mass, "GROUP_ABSENCE", m -> at(m, "/clinical/0").set("absence", m.at("/clinical/1/absence")));
        definition(mass, "FIELD_COLLECTION", m -> at(m, "/clinical/1").set("collection", m.at("/clinical/0/collection")));
        definition(mass, "RECORDING_NEEDS_INSTANT", m -> at(m, "/clinical/0/scope/recorded").put("precision", "minute"));
        definition(mass, "TIME_ZONE_MISMATCH", m -> at(m, "/clinical/0/scope/effective").put("zone", "none"));
        definition(mass, "DUPLICATE_UNIT_IDENTITY", m -> at(m, "/clinical/1/units/0").put("code", "kg"));
        definition(mass, null, m -> at(m, "/clinical/1/units/0").put("symbol", "kg"));
        definition(mass, "INVALID_AUTHORING_TEXT", m -> at(m, "/clinical/1/units/1").put("version", "\ufe0f"));
        definition(mass, "UNIT_PRECISION_DECLARATION", m -> at(m, "/clinical/1/units/0").remove("precisionMode"));
        definition(mass, "COUNT_DOMAIN_REQUIRED", m -> at(m, "/clinical/1").putObject("countRange").put("min", 0).put("max", 1));
        definition(family, "SCOPE_NOT_INHERITED", m -> at(m, "/clinical/3").put("scopeId", "history"));
        definition(family, "PARENT_INTERVAL_REQUIRED", m -> at(m, "/clinical/0/scope").put("withinParent", true));
        definition(family, "PARENT_INTERVAL_REQUIRED", m ->
                at(m, "/clinical/2/scope/effective").put("precision", "second").put("zone", "offset"));
        definition(episode, "SCHEMA", m -> at(m, "/clinical/2").remove("countRange"));
        definition(episode, "INVERTED_BOUNDS", m -> at(m, "/clinical/2/countRange").put("max", -1));
        definition(episode, "UNCERTAIN_CONDITION_CONTROL", m -> at(m, "/clinical/1/absence").put("allowEmpty", true));
        definition(episode, "VIEW_CANNOT_MEET_COLLECTION_MINIMUM", m -> at(m, "/clinical/0/collection/count").put("min", 3));
        for (boolean opposite : List.of(true, false)) {
            definition(episode, opposite ? null : "VIEW_CANNOT_MEET_COLLECTION_MINIMUM", m -> {
                at(m, "/clinical/0/collection/count").put("min", 2);
                var rule = at(m, "/rules/0").deepCopy().put("targetId", "number-of-breaks").put("expected", opposite);
                m.withArray("rules").add(rule);
            });
        }
    }

    private static void context(Pair mass, Pair family) {
        for (String key : List.of("encounter", "performer", "state", "protocol", "recorded", "provenance"))
            sample(mass, "MISSING_CONTEXT", s -> at(s, "/occurrences/0/context").remove(key));
        sample(mass, "SCHEMA", s -> at(s, "/occurrences/0/context").remove("effective"));
        sample(mass, "EXPECTED_SCOPE_CONTEXT", s -> at(s, "/occurrences/2").remove("context"));
        sample(mass, "EXPECTED_SCOPE_CONTEXT", s -> at(s, "/occurrences/1").set("context", s.at("/occurrences/0/context")));
        sample(mass, "REUSED_EVENT", s -> at(s, "/occurrences/2/context").put("eventId", "measure-a"));
        sample(mass, "UNDECLARED_CONTEXT", s -> at(s, "/occurrences/2/context").put("respondent", MARKER));
        sample(mass, "SUBJECT_MISMATCH", s -> at(s, "/occurrences/4/context").put("subjectId", MARKER));
        sample(mass, "INVALID_EVENT_TIME", s -> at(s, "/occurrences/0/context/effective").put("at", MARKER));
        sample(mass, "SCHEMA", s -> at(s, "/occurrences/0/context").put(MARKER, MARKER));
        sample(mass, "INVALID_EVENT_TIME", s -> at(s, "/occurrences/2/context").set("effective", s.at("/occurrences/2/context/recorded")));
        sample(family, "SUBJECT_MISMATCH", s -> at(s, "/occurrences/2/context").put("subjectRole", "patient"));
        sample(family, "SUBJECT_MISMATCH", s -> at(s, "/occurrences/4/context").put("subjectId", "index"));
        sample(family, "WRONG_OCCURRENCE_PARENT", s -> at(s, "/occurrences/3").put("parentId", "interview"));
        sample(family, "WRONG_OCCURRENCE_PARENT", s -> at(s, "/occurrences/3").put("parentId", "family-b"));
        sample(family, null, s -> at(s, "/occurrences/2/context/effective").put("at", "2023-01-01"));
        sample(family, "OUTSIDE_PARENT_TIME", s -> at(s, "/occurrences/4/context/effective").put("at", "2026-03-01"));
        sample(family, "NON_POSITIVE_INTERVAL", s -> at(s, "/occurrences/0/context/effective").put("end", "2022-01-01"));
    }

    private static void values(Pair mass, Pair episode) {
        sample(mass, "GROUP_VALUE", s -> at(s, "/occurrences/0").put("empty", true));
        sample(mass, "ONE_FIELD_STATE_REQUIRED", s -> at(s, "/occurrences/5").put("empty", true));
        sample(mass, "ONE_FIELD_STATE_REQUIRED", s -> at(s, "/occurrences/5").set("quantity", s.at("/occurrences/1/quantity")));
        sample(mass, "ONE_FIELD_STATE_REQUIRED", s -> at(s, "/occurrences/5").remove("absentReason"));
        sample(mass, "UNKNOWN_ABSENCE_REASON", s -> at(s, "/occurrences/5/absentReason").put("system", MARKER));
        sample(mass, null, s -> at(s, "/occurrences/5/absentReason").put("code", "withheld"));
        sample(mass, "QUANTITY_UNIT", s -> at(s, "/occurrences/1/quantity").put("code", "KG"));
        sample(mass, "QUANTITY_PRECISION", s -> at(s, "/occurrences/1/quantity").put("magnitude", "72.50"));
        sample(mass, "QUANTITY_RANGE", s -> at(s, "/occurrences/3/quantity").put("magnitude", "1000000"));
        sample(mass, "SCHEMA", s -> at(s, "/occurrences/3/quantity").put("magnitude", "1,50"));
        sample(episode, "EMPTY_FIELD_FORBIDDEN", s -> {
            at(s, "/occurrences/1").remove("booleanValue");
            at(s, "/occurrences/1").put("empty", true);
        });
        sample(episode, "WRONG_VALUE_TYPE", s -> {
            at(s, "/occurrences/1").remove("booleanValue");
            at(s, "/occurrences/1").put("countValue", 0);
        });
        sample(episode, "COUNT_RANGE", s -> at(s, "/occurrences/2").put("countValue", -1));
        sample(episode, null, s -> at(s, "/occurrences/2").put("countValue", 12));
        sample(episode, "COUNT_RANGE", s -> at(s, "/occurrences/2").put("countValue", 13));
        for (var word : List.of("\ufe0f", "\u034f", "\u2800", "a\u030a")) {
            sample(episode, word.startsWith("a") ? null : "INVALID_AUTHORING_TEXT", s -> {
                at(s, "/occurrences/3").remove("empty");
                at(s, "/occurrences/3").put("textValue", word);
            });
        }
        for (String key : List.of("modelId", "modelVersion", "clinicalSha256")) {
            String value = switch (key) {
                case "modelVersion" -> "1.0.0";
                case "modelId" -> "other";
                default -> "0".repeat(64);
            };
            sample(episode, "CLINICAL_REVISION_MISMATCH", s -> s.put(key, value));
        }
    }

    private static void multiplicity(Pair mass, Pair family, Pair episode) {
        definition(mass, "IMPOSSIBLE_COLLECTION_COUNT", m ->
                at(m, "/clinical/0/collection/count").put("min", 2).put("max", 2));
        definition(mass, "IMPOSSIBLE_COLLECTION_COUNT", m ->
                at(m, "/clinical/1/occurs").put("min", 2).put("max", 2));
        sample(mass, "DUPLICATE_OCCURRENCE", s -> at(s, "/occurrences/3").put("id", "weight-a"));
        sample(mass, "UNKNOWN_CLINICAL_NODE", s -> at(s, "/occurrences/3").put("clinicalId", MARKER));
        sample(mass, "ABSENT_COLLECTION", s -> at(s, "/occurrences/0").put("collectionPresent", false));
        sample(mass, "COLLECTION_COUNT", s -> at(s, "/occurrences/3").put("parentId", "reading-a"));
        sample(family, "ABSENT_COLLECTION", s -> at(s, "/occurrences/2").put("collectionPresent", false));
        sample(family, "OCCURRENCE_COUNT", s -> at(s, "/occurrences/4").put("collectionPresent", true));
        sample(episode, null, s -> s.withArray("occurrences").removeAll());
        sample(episode, null, s -> s.withArray("occurrences").remove(3));
        for (int i = 0; i <= 5; i++) {
            int n = i;
            sample(mass, n >= 2 && n <= 4 ? null : "OCCURRENCE_COUNT", s -> {
                var rows = s.withArray("occurrences").removeAll();
                for (int j = 0; j < n; j++) {
                    var group = at(mass.sample(), "/occurrences/0").deepCopy().put("id", "group-" + j);
                    at(group, "/context").put("eventId", "id-" + j);
                    rows.add(group);
                    rows.add(at(mass.sample(), "/occurrences/1").deepCopy().put("id", "mass-" + j)
                            .put("parentId", "group-" + j));
                }
            });
        }
        var costly = mass.model().deepCopy();
        at(costly, "/clinical/0/occurs").put("min", 513).put("max", 999);
        var info = inspect(costly);
        check(info.get("exceedsSampleRowLimit").booleanValue() && info.get("minimumStructuralRows").asText().equals("1026"));
        var group = family.model().deepCopy();
        at(group, "/clinical/0/collection/count").put("min", 4);
        at(group, "/clinical/2/collection").put("required", true);
        check(inspect(group).get("minimumStructuralRows").asText().equals("8"));
    }

    private static void changes(Pair mass, Pair family, Pair episode) {
        revision(mass, "presentation", m -> at(m, "/presentation/0").put("label", "Endra tekst"));
        revision(mass, "absence", m -> at(m, "/clinical/1/absence").put("allowEmpty", true));
        revision(mass, "measurement", m -> at(m, "/clinical/1/units/1").put("precisionMode", "maximum"));
        revision(episode, "temporal", m -> at(m, "/clinical/0/scope/effective").put("startInclusive", false));
        revision(episode, "temporal", m -> at(m, "/clinical/0/scope/recorded").put("precision", "second"));
        revision(episode, "measurement", m -> at(m, "/clinical/2/countRange").put("max", 13));
        revision(family, "temporal", m -> at(m, "/clinical/2/scope").remove("withinParent"));
        revision(family, "context", m -> at(m, "/clinical/2/scope").withArray("requires").remove(1));
        revision(family, "collection", m -> at(m, "/clinical/2/collection").put("required", true));
    }
}
