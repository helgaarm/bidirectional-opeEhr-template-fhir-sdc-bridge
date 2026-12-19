package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.function.Consumer;
import static java.nio.charset.StandardCharsets.UTF_8;

/** Synthetic authoring scenarios, deliberately different clinical and visual structures. */
public final class AuthoringTests {
    private static final String DATE = "2026-12-18";
    private static int checks;

    private static ObjectNode example(String name) throws Exception {
        return (ObjectNode) JsonIO.parse(JsonIO.read(Path.of("examples/authoring/" + name + ".json")));
    }
    private static void check(boolean flag) {
        if (!flag) throw new AssertionError("Failed authoring check " + (checks + 1));
        checks++;
    }
    private static void refuses(Runnable call) {
        try { call.run(); } catch (IllegalArgumentException e) { checks++; return; }
        throw new AssertionError("Expected refusal at " + (checks + 1));
    }
    private static ObjectNode at(JsonNode value, String pointer) { return (ObjectNode) value.at(pointer); }
    private static byte[] bytes(JsonNode input) { return Conversions.compact(input); }
    private static ObjectNode project(JsonNode model) { return Authoring.project(bytes(model), "extended", DATE); }
    private static boolean issue(JsonNode result, String code) {
        for (var row : result.at("/report/issues")) if (row.get("code").asText().equals(code)) return true;
        return false;
    }
    private static void blocked(JsonNode result, String code) {
        check("blocked".equals(result.at("/report/status").asText()) && issue(result, code));
        check(!result.has("questionnaire") && !result.has("opt") && !result.has("manifest"));
    }
    private static void invalid(ObjectNode original, String code, Consumer<ObjectNode> mutate) {
        var copy = original.deepCopy();
        mutate.accept(copy);
        blocked(project(copy), code);
    }
    private static void changed(ObjectNode source, ObjectNode changed, String dimension) {
        var delta = AuthoringDiff.compare(bytes(source), bytes(changed));
        check(!delta.get("declaredPropertiesEqual").asBoolean() && delta.get("changes").size() == 1);
        check(dimension.equals(delta.at("/changes/0/dimension").asText()));
        check(delta.get("semanticEquivalence").asText().equals("not-assessed"));
    }

    public static void main(String[] args) throws Exception {
        var personal = example("symptom-history");
        var episode = example("episode-review");
        var finite = example("paired-measurements");
        for (var model : java.util.List.of(personal, episode, finite)) {
            check(Bridge.validate("authoring", model).isEmpty());
            var strict = Authoring.project(bytes(model), "strict", DATE);
            blocked(strict, "STORAGE_ROLE_ASSUMED");
            check(Authoring.verify(bytes(model), bytes(strict)));
            refuses(() -> Authoring.export(bytes(model), bytes(strict), "opt"));
        }
        roundTrip(personal);
        roundTrip(episode);
        clinicalOnly(example("clinical-only"), personal);
        independent(personal);
        constraints(finite);
        rules(episode);
        invalid(personal, "SCHEMA", m -> m.put("schemaVersion", "0.1.0"));
        invalid(personal, "SCHEMA", m -> m.put("extra", "synthetic-marker"));
        invalid(personal, "SCHEMA", m -> at(m, "/clinical/1/terms/0").put("status", "verified"));
        invalid(personal, "SCHEMA", m -> at(m, "/clinical/1").put("path", "/forged"));
        invalid(personal, "SCHEMA", m -> at(m, "/presentation/2").put("linkId", "forged"));
        invalid(personal, "SCHEMA", m -> at(m, "/rules/0").put("script", "hidden()"));
        invalid(personal, "INVALID_AUTHORING_TEXT", m -> m.put("title", "test\u0000title"));
        invalid(personal, "INVALID_AUTHORING_TEXT", m -> at(m, "/presentation/1").put("label", "\u200B"));
        invalid(personal, "INVALID_AUTHORING_TEXT", m -> at(m, "/clinical/2").put("definition", "a\u202Eb"));
        invalid(personal, "GROUP_WITH_VALUE", m -> at(m, "/clinical/0").put("valueType", "boolean"));
        invalid(personal, "EXPECTED_EARLIER_GROUP", m -> at(m, "/clinical/0").put("parentId", "personal"));
        invalid(personal, "DUPLICATE_ID", m -> at(m, "/clinical/2").put("id", "in-family"));
        invalid(personal, "UNBOUND_QUESTION", m -> m.withArray("bindings").remove(0));
        invalid(personal, "UNKNOWN_ENDPOINT", m -> at(m, "/bindings/0").put("clinicalId", "missing"));
        invalid(personal, "AMBIGUOUS_BINDING", m -> at(m, "/bindings/1").put("presentationId", "you-symptom"));
        invalid(personal, "WRONG_ENDPOINT_KIND", m -> at(m, "/bindings/1").put("presentationId", "intro"));
        invalid(personal, "MISSING_CLINICAL_BINDING", m -> at(m, "/clinical/0/occurs").put("min", 0));
        invalid(personal, "EMPTY_GROUP_POSSIBLE", m -> {
            m.withArray("rules").removeAll();
            at(m, "/clinical/2/occurs").put("min", 0);
        });
        refuses(() -> AuthoringDiff.compare(bytes(personal), bytes(episode)));
        refuses(() -> Authoring.project(bytes(personal), "semantic", DATE));
        refuses(() -> Authoring.project("{\"id\":\"x\",\"id\":\"y\"}".getBytes(UTF_8), "extended", DATE));
        refuses(() -> Authoring.project(new byte[JsonIO.MAX_BYTES + 1], "extended", DATE));
        System.out.println("Independent authoring checks passed " + checks);
    }

    private static void clinicalOnly(ObjectNode source, ObjectNode existing) {
        check(Bridge.validate("authoring", source).isEmpty());
        blocked(project(source), "NO_AUTHORED_VIEW");
        blocked(Authoring.project(bytes(existing), "extended", DATE, "clinical-order"), "VIEW_ALREADY_AUTHORED");
        blocked(Authoring.project(bytes(source), "strict", DATE, "clinical-order"), "PROPOSED_LAYOUT");
        var proposal = Authoring.project(bytes(source), "extended", DATE, "clinical-order");
        check(issue(proposal, "PROPOSED_LAYOUT") && proposal.has("questionnaire") && proposal.has("opt"));
        check(Authoring.verify(bytes(source), bytes(proposal)));
        var authored = source.deepCopy();
        authored.setAll(at(proposal, "/proposedView"));
        check(Bridge.validate("authoring", authored).isEmpty() && source.get("presentation").isEmpty());
        var explicit = project(authored);
        check(explicit.get("opt").equals(proposal.get("opt")));
        check(explicit.get("questionnaire").equals(proposal.get("questionnaire")));
        check(!explicit.at("/report/sourceSha256").equals(proposal.at("/report/sourceSha256")));
        check(explicit.at("/report/clinicalSha256").equals(proposal.at("/report/clinicalSha256")));
        invalid(source, "UNKNOWN_ENDPOINT", m -> m.withArray("bindings").addObject()
                .put("clinicalId", "walked").put("presentationId", "walked"));
        at(proposal, "/proposedView/presentation/0").put("label", "Injected");
        check(!Authoring.verify(bytes(source), bytes(proposal)));
    }

    private static void roundTrip(ObjectNode source) {
        var result = project(source);
        check(result.at("/report/status").asText().equals("review"));
        check(result.at("/report/coverage/verifiedClinicalBindings").asInt(-1) == 0);
        check(result.at("/report/coverage/exportedBindings").asInt() == source.get("bindings").size());
        check(result.at("/manifest/paths").size() == source.get("clinical").size());
        check(result.at("/report/clinicalApproval").isBoolean() && !result.at("/report/clinicalApproval").asBoolean());
        check(Arrays.equals(bytes(result), bytes(project(source))));
        check(Authoring.verify(bytes(source), bytes(result)));
        check(Authoring.explain(bytes(source), bytes(result)).contains("FORM_ONLY_CONDITION"));
        check(Arrays.equals(Authoring.export(bytes(source), bytes(result), "opt"), result.get("opt").asText().getBytes(UTF_8)));
        check(Arrays.equals(Authoring.export(bytes(source), bytes(result), "questionnaire"), bytes(result.get("questionnaire"))));
        for (String area : java.util.List.of("report", "manifest", "questionnaire")) {
            var altered = result.deepCopy();
            ((ObjectNode) altered.get(area)).put("tampered", true);
            check(!Authoring.verify(bytes(source), bytes(altered)));
            refuses(() -> Authoring.export(bytes(source), bytes(altered), "opt"));
        }
        check(!Authoring.verify(bytes(source), bytes(result.deepCopy().put("opt", "<template/>"))));
        check(!Authoring.verify((source + " ").getBytes(UTF_8), bytes(result)));
    }

    private static void independent(ObjectNode source) {
        var base = project(source);
        var reordered = source.deepCopy();
        var clinical = reordered.withArray("clinical");
        clinical.add(clinical.remove(1));
        check(AuthoringDiff.compare(bytes(source), bytes(reordered)).get("declaredPropertiesEqual").asBoolean());
        check(base.get("opt").equals(project(reordered).get("opt")));
        check(issue(base, "TERMS_UNVERIFIED") && !base.get("opt").asText().contains("family-report"));
        check(base.at("/questionnaire/item/2/required").isBoolean() && !base.at("/questionnaire/item/2/required").booleanValue());
        check(base.at("/questionnaire/item/1/required").booleanValue());
        check(!base.at("/questionnaire/item/0").has("required"));
        check(!base.at("/questionnaire/item/1/item/0").has("code"));
        check(base.at("/questionnaire/item/1/item/0/text").equals(base.at("/questionnaire/item/2/item/0/text")));
        check(!base.at("/manifest/paths/in-family").equals(base.at("/manifest/paths/in-person")));
        var edited = source.deepCopy();
        at(edited, "/presentation/2").put("label", "New wording");
        var reworded = project(edited);
        check(base.get("opt").equals(reworded.get("opt")));
        check(!base.get("questionnaire").equals(reworded.get("questionnaire")));
        check(base.at("/manifest/paths").equals(reworded.at("/manifest/paths")));
        changed(source, edited, "presentation");

        for (String field : java.util.List.of("subject", "timing", "definition", "terms")) {
            var different = source.deepCopy();
            var node = at(different, "/clinical/1");
            var dimension = switch (field) {
                case "subject" -> { node.put("subject", "patient"); yield "context"; }
                case "timing" -> { node.put("timing", "current"); yield "temporal"; }
                case "terms" -> { at(node, "/terms/0").put("version", "2"); yield "terminology"; }
                default -> { node.put("definition", "Different clinical meaning"); yield "clinical-definition"; }
            };
            var other = project(different);
            check(base.get("questionnaire").equals(other.get("questionnaire")));
            check(!base.at("/report/clinicalSha256").equals(other.at("/report/clinicalSha256")));
            changed(source, different, dimension);
        }
        var moved = source.deepCopy();
        at(moved, "/clinical/3").remove("parentId");
        check(base.get("questionnaire").equals(project(moved).get("questionnaire")));
        check(!base.get("opt").equals(project(moved).get("opt")));
        var escaped = project(source.deepCopy().put("title", "<x> & test"));
        check(escaped.at("/questionnaire/text/div").asText().contains("&lt;x&gt; &amp;"));
        check(escaped.get("opt").asText().contains("&lt;x&gt; &amp;"));
        var same = AuthoringDiff.compare(bytes(source), (source + " ").getBytes(UTF_8));
        check(!same.get("byteEqual").asBoolean() && same.get("declaredPropertiesEqual").asBoolean());
    }

    private static void constraints(ObjectNode finite) {
        var result = project(finite);
        blocked(result, "FINITE_MULTIPLICITY");
        blocked(result, "UNSUPPORTED_UNIT_CONSTRAINTS");
        var changed = finite.deepCopy();
        at(changed, "/clinical/1/units/0").remove("precision");
        changed(finite, changed, "constraints");
        invalid(finite, "INVERTED_BOUNDS", m -> at(m, "/clinical/0/occurs").put("min", 5));
        invalid(finite, "SCHEMA", m -> at(m, "/clinical/1/units/0/upper").put("value", "10,5"));
        invalid(finite, "DUPLICATE_SYMBOL", m -> at(m, "/clinical/1/units/0").put("symbol", "kg"));
        invalid(finite, "EMPTY_UNIT_RANGE", m -> at(m, "/clinical/1/units/0/upper").put("value", "1"));
        invalid(finite, "SCHEMA", m -> at(m, "/clinical/1").remove("units"));
    }

    private static void rules(ObjectNode source) {
        var result = project(source);
        var answer = result.at("/questionnaire/item/0/item/1/enableWhen/0/answerBoolean");
        check(answer.isBoolean() && !answer.booleanValue());
        check(result.at("/questionnaire/item/0/repeats").booleanValue());
        var flipped = source.deepCopy();
        at(flipped, "/rules/0").put("expected", true);
        changed(source, flipped, "behaviour");
        check(result.get("opt").equals(project(flipped).get("opt")));
        invalid(source, "CONDITION_NEEDS_SINGLE_REQUIRED_BOOLEAN", m -> at(m, "/rules/0").put("sourceId", "number-of-breaks"));
        invalid(source, "CANNOT_DISABLE_REQUIRED_VALUE", m -> at(m, "/clinical/3/occurs").put("min", 1));
        invalid(source, "CONDITION_SCOPE_OR_ORDER", m -> at(m, "/rules/0").put("targetId", "resting"));
        invalid(source, "MULTIPLE_CONDITIONS", m -> m.withArray("rules").add(m.at("/rules/0").deepCopy()));
        invalid(source, "BINDING_SCOPE_MISMATCH", m -> at(m, "/presentation/3").remove("parentId"));
        invalid(source, "BINDING_SCOPE_MISMATCH", m -> at(m, "/clinical/1").remove("parentId"));
    }
}
