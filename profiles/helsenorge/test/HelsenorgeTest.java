package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.List;
import java.util.function.Consumer;

import static java.nio.charset.StandardCharsets.UTF_8;
import static org.openehr.bridge.Conversions.compact;
import static org.openehr.bridge.Helsenorge.*;

public final class HelsenorgeTest {
    private HelsenorgeTest() {}
    private static final String DATE = "2026-12-18";
    private static final String CORE = "http://hl7.org/fhir/StructureDefinition/";
    private static final String SDF = "http://ehelse.no/fhir/StructureDefinition/";
    private static final String LEAF = "/item/0/item/0/item/0";
    private static final String VARIANT = "/variants/0";
    private static int checks;
    private static final List<String> LOCALES = List.of("nb", "nn", "en");

    private static void check(boolean ok) {
        checks++;
        if (!ok) throw new AssertionError("Helsenorge check " + checks);
    }

    private static void refuses(Runnable action) {
        try { action.run(); }
        catch (IllegalArgumentException expected) { checks++; return; }
        throw new AssertionError("Expected refusal");
    }

    private static byte[] example(String name) throws Exception {
        return JsonIO.read(Path.of("examples/helsenorge/" + name + ".json"));
    }

    private static Request req(String action, byte[] source, byte[] mapping, String language) {
        return new Request(action, "4.0.1", "extended", DATE, source, mapping, language, null);
    }

    private static ObjectNode edit(byte[] bytes, Consumer<ObjectNode> change) {
        var tree = (ObjectNode) JsonIO.parseDefinition(bytes);
        change.accept(tree);
        return tree;
    }

    private static ObjectNode at(ObjectNode tree, String path) { return (ObjectNode) tree.at(path); }

    private static void finding(JsonNode data, String code) {
        for (var issue : data.path("issues")) {
            if (code.equals(issue.path("code").textValue())) { checks++; return; }
        }
        throw new AssertionError("Missing " + code + " in " + data.path("issues"));
    }

    private static ObjectNode blocked(Request request, String expected) {
        var outcome = run(request);
        check("blocked".equals(outcome.path("status").asText()));
        check(outcome.has("operationOutcome") == request.action().equals("project"));
        check(!outcome.has("questionnaire") && !outcome.has("targetSha256"));
        finding(outcome, expected);
        refuses(() -> Helsenorge.export(request, compact(outcome)));
        return outcome;
    }

    private static Request inspect(JsonNode q) { return req("inspect", compact(q), null, null); }

    public static void main(String[] args) throws Exception {
        var source = example("source");
        var template = example("follow-up");
        var map = example("translations");
        var nb = example("nb/questionnaire");
        check(Arrays.equals(source, compact(Conversions.convert(template, "extended", DATE).required("questionnaire"))));
        for (String language : LOCALES) {
            byte[] q = example(language + "/questionnaire");
            for (boolean wt : List.of(true, false)) {
                var request = req(wt ? "project" : "localize", wt ? template : source, map, language);
                var result = run(request);
                check("review".equals(result.path("status").asText()));
                check(result.has("operationOutcome") == wt);
                check(result.path("productionReady").isBoolean() && !result.path("productionReady").asBoolean());
                check(!result.path("profileAsserted").asBoolean(true) && !result.at("/questionnaire/meta").isObject());
                check(result.at("/manifest/templateBindingVerified").asBoolean() == wt);
                check(result.at("/manifest/labels").size() == 5);
                check(result.path("targetSha256").asText().equals(Bridge.sha256(q)));
                check(result.path("baseQuestionnaireSha256").asText().equals(Bridge.sha256(source)));
                if (wt) {
                    check(result.at("/projection/losses").size() == 6);
                    check(result.path("operationOutcome").equals(ConversionWarning.outcome()));
                    check(result.path("operationOutcome").equals(result.at("/projection/operationOutcome")));
                    check(result.at("/projection/coverage/structural/projected").asInt() == 4);
                    check(result.has("openEhrManifest"));
                }
                finding(result, "OPTIONAL_BOOLEAN_ABSENCE_REVIEW");
                finding(result, "BILINGUAL_REVIEW_REQUIRED");
                finding(result, "SDF_DRAFT_PROFILE_UNVERIFIED");
                var bytes = compact(result);
                check(verify(request, bytes));
                check(Arrays.equals(q, Helsenorge.export(request, bytes)));
                check(explain(request, bytes).contains(result.get("id").textValue()));
                check(explain(request, bytes).contains(ConversionWarning.TEXT) == wt);
                if (wt) {
                    var removed = result.deepCopy();
                    removed.remove("operationOutcome");
                    check(!verify(request, compact(removed)));
                }
                result.put("profileAsserted", true);
                check(!verify(request, compact(result)));
                refuses(() -> Helsenorge.export(request, compact(result)));
                refuses(() -> explain(request, compact(result)));
                check(!verify(req(request.action(), request.source(), map, "sv"), bytes));
                blocked(new Request(request.action(), "4.0.1", "strict", DATE, request.source(), map, language, null),
                        wt ? "HN_BASE_PROJECTION_BLOCKED" : "HN_STRICT_TARGET_UNVERIFIED");
            }
            for (String other : LOCALES) {
                var pair = new Request("response", "4.0.1", "strict", DATE, q, null, null, example(other + "/response"));
                if (!language.equals(other)) {
                    var result = blocked(pair, "QR_LANGUAGE");
                    finding(result, "QR_QUESTIONNAIRE");
                } else {
                    var result = run(pair);
                    check(result.at("/responseCheck/answerCount").asInt() == 1);
                    check(!result.toString().contains("valueBoolean"));
                    finding(result, "QR_SUBJECT_UNAVAILABLE");
                    refuses(() -> Helsenorge.export(pair, compact(result)));
                }
            }
        }
        for (String name : List.of("attached", "skjema-id", "blankett-nummer")) {
            var task = req("task", example("tasks/" + name), null, null);
            var result = run(task);
            check("review".equals(result.at("/task/status").textValue()));
            check(verify(task, compact(result)));
            refuses(() -> Helsenorge.export(task, compact(result)));
            check(!explain(task, compact(result)).contains("example.org"));
        }
        byte[] copy = source.clone();
        var snapshot = req("localize", copy, map, "nb");
        copy[0] = 0;
        snapshot.mapping()[0] = 0;
        check(Arrays.equals(nb, Helsenorge.export(snapshot, compact(run(snapshot)))));
        var invalid = new byte[][] {new byte[]{(byte) 0xff}, "{} {}".getBytes(UTF_8), "{\"a\":1,\"a\":2}".getBytes(UTF_8)};
        for (byte[] malformed : invalid) blocked(req("inspect", malformed, null, null), "HN_INPUT_REFUSED");
        for (String release : List.of("4.3.0", "5.0.0", "R4"))
            refuses(() -> new Request("inspect", release, "extended", DATE, nb, null, null, null));
        refuses(() -> req("submit", source, null, null));
        refuses(() -> req("inspect", nb, map, null));
        refuses(() -> req("project", template, null, null));
        refuses(() -> req("response", nb, null, null));
        refuses(() -> req("localize", source, map, "und"));
        refuses(() -> req("inspect", new byte[LIMIT + 1], null, null));
        refuses(() -> new Request("inspect", "4.0.1", "semantic", DATE, nb, null, null, null));
        refuses(() -> new Request("inspect", "4.0.1", "strict", "2026-02-30", nb, null, null, null));
        translations(source, map, template);
        forms(nb);
        independent();
        translatedAdl();
        System.out.println("Helsenorge projection, locale and replay checks " + checks);
    }

    private static void translations(byte[] source, byte[] map, byte[] template) {
        blocked(req("localize", source, map, "nb-NO"), "LANGUAGE_NOT_SUPPLIED");
        blocked(req("localize", compact(edit(source, m -> m.put("name", "Revised"))), map, "nb"),
                "TRANSLATION_SOURCE_MISMATCH");
        blocked(req("project", compact(JsonIO.parseDefinition(template)), map, "nb"), "TRANSLATION_TEMPLATE_MISMATCH");
        blocked(req("localize", source, compact(edit(map, m -> m.put("approved", true))), "nb"), "TRANSLATION_MANIFEST_INVALID");
        var numeric = edit(map, m -> m.put("webTemplateSha256", new java.math.BigInteger("1".repeat(64))));
        blocked(req("localize", source, compact(numeric), "nn"), "TRANSLATION_MANIFEST_INVALID");
        for (String field : List.of("language", "id", "url"))
            blocked(req("localize", source, compact(edit(map, m ->
                    at(m, "/variants/2").set(field, m.at(VARIANT + "/" + field)))), "nb"), "VARIANT_IDENTITY_COLLISION");
        for (String url : List.of("http://example.org/a", "https://user@example.org/form", "https://example.org/x#part"))
            blocked(req("localize", source, compact(edit(map, m -> at(m, VARIANT).put("url", url))), "nb"),
                    "VARIANT_IDENTITY_INVALID");
        for (Consumer<ObjectNode> change : List.<Consumer<ObjectNode>>of(
                labels -> labels.remove("/title"), labels -> labels.put("/item/0/linkId", "malicious"),
                labels -> labels.put("/title", "a\u202eb"), labels -> labels.put("/title", "  "))) {
            var bad = edit(map, m -> change.accept(at(m, "/variants/2/labels")));
            blocked(req("localize", source, compact(bad), "nb"), "VARIANT_LABEL_SET_MISMATCH");
        }
        var sv = compact(edit(map, m -> at(m, VARIANT).put("language", "sv")));
        finding(run(req("localize", source, sv, "sv")), "LANGUAGE_OUTSIDE_TESTED_SET");
    }

    private static void forms(byte[] nb) {
        for (String type : List.of("reference", "url"))
            blocked(inspect(edit(nb, q -> at(q, LEAF).put("type", type))), "SDF_EXCLUDED_TYPE");
        blocked(inspect(edit(nb, q -> q.remove("name"))), "SDF_TECHNICAL_NAME_REQUIRED");
        blocked(inspect(edit(nb, q -> q.remove("title"))), "SDF_TITLE_REQUIRED");
        blocked(inspect(edit(nb, q -> q.put("status", "retired"))), "SDF_STATUS_UNRESOLVED");
        blocked(inspect(edit(nb, q -> q.put("language", "und"))), "Q_LANGUAGE_REQUIRED");
        blocked(inspect(edit(nb, q -> q.put("code", "private"))), "Q_ARRAY_REQUIRED");
        blocked(inspect(edit(nb, q -> q.putObject("meta").put("profile", "private"))), "Q_ARRAY_REQUIRED");
        blocked(inspect(edit(nb, q -> q.putObject("meta").putArray("profile").add(CORE + "Questionnaire|5.0.0"))),
                "Q_PROFILE_UNSUPPORTED");
        finding(run(inspect(edit(nb, q -> q.putObject("meta").putArray("profile").add(SDF + "sdf-Questionnaire")))),
                "SDF_PROFILE_SUPPLIED_UNVERIFIED");
        String service = "urn:oid:2.16.578.1.12.4.1.1.7618";
        var security = edit(nb, q -> {
            var rows = q.putObject("meta").putArray("security");
            for (String system : List.of(service, "urn:oid:2.16.578.1.12.4.1.1.9603",
                    "http://helsenorge.no/fhir/KanUtføresAv", "http://helsenorge.no/fhir/KanUtforesAv"))
                rows.addObject().put("system", system).put("code", "DO-NOT-ECHO");
        });
        var access = blocked(inspect(security), "ACCESS_POLICY_UNRESOLVED");
        finding(access, "PERFORMER_SYSTEM_CONFLICT");
        finding(access, "VOLVEN_SERVICE_AREA_REVIEW");
        finding(access, "VOLVEN_ACCESS_RESTRICTION_REVIEW");
        check(!access.toString().contains("DO-NOT-ECHO"));
        var observed = run(inspect(edit(nb, q -> q.putArray("code").addObject()
                .put("system", service).put("code", "synthetic-unresolved"))));
        finding(observed, "NORWEGIAN_OID_UNVERIFIED");
        check(observed.at("/formCheck/norwegianOidCount").asInt() == 1);
        for (String value : List.of(SDF + "sdf-questionnaire-endpoint",
                "https://helsenorge.no/fhir/StructureDefinition/external-prefill-source")) {
            var q = edit(nb, f -> f.putArray("extension").addObject().put("url", value)
                    .put("valueUrl", "https://example.invalid/DO-NOT-ECHO"));
            check(!blocked(inspect(q), "ENDPOINT_BLOCKED").toString().contains("DO-NOT-ECHO"));
        }
        blocked(inspect(edit(nb, q -> q.putArray("extension").addObject().put("url", SDF + "sdf-fhirpath")
                .put("valueString", "false"))), "SDF_EXPRESSION_UNSUPPORTED");
        blocked(inspect(edit(nb, q -> q.putArray("extension").addObject().put("url", CORE + "regex")
                .put("valueString", ".*"))), "BEHAVIOUR_REVIEW_REQUIRED");
        var control = edit(nb, q -> at(q, LEAF).putArray("extension").addObject()
                .put("url", CORE + "questionnaire-itemControl").putObject("valueCoding").put("code", "check-box"));
        blocked(inspect(control), "ITEM_CONTROL_R4_SHAPE");
        var e = at(control, LEAF + "/extension/0");
        e.remove("valueCoding");
        e.putObject("valueCodeableConcept").putArray("coding").addObject()
                .put("system", "http://hl7.org/fhir/questionnaire-item-control").put("code", "check-box");
        finding(run(inspect(control)), "ITEM_CONTROL_WIRE_CONFLICT");
        var quantity = edit(nb, q -> at(q, LEAF).put("type", "quantity").putArray("extension").addObject()
                .put("url", CORE + "questionnaire-unitOption").putObject("valueCoding")
                .put("system", "http://unitsofmeasure.org").put("code", "kg"));
        finding(run(inspect(quantity)), "UCUM_NOT_VALIDATED");
        at(quantity, LEAF).put("type", "boolean");
        blocked(inspect(quantity), "UNIT_EXTENSION_SHAPE");
    }

    private static void translatedAdl() throws Exception {
        var source = JsonIO.read(Path.of("examples/formats/generated/translated.json"));
        var map = example("inspection-translations");
        for (String language : LOCALES) {
            var request = req("localize", source, map, language);
            var report = run(request);
            finding(report, "TRANSLATIONS_PRESERVED_IN_MANIFEST");
            check(report.at("/manifest/embeddedTranslations").size() == 4);
            var target = JsonIO.parseDefinition(Helsenorge.export(request, compact(report)));
            for (var row : report.at("/manifest/embeddedTranslations")) {
                String p = row.path("pointer").asText();
                check(target.at(p).isMissingNode());
                check(row.path("original").equals(JsonIO.parseDefinition(source).at(p)));
            }
            check(target.at("/item/0/item/0/linkId").equals(JsonIO.parseDefinition(source).at("/item/0/item/0/linkId")));
            finding(report, "REQUIRED_BOOLEAN_ABSENCE_REVIEW");
        }
        var conflict = edit(map, m -> at(m, "/variants/2/labels").put("/item/0/text", "Different"));
        blocked(req("localize", source, compact(conflict), "nb"), "EMBEDDED_TRANSLATION_CONFLICT");
        var missing = edit(source, m -> m.remove("_title"));
        var locked = edit(map, m -> m.put("sourceSha256", Bridge.sha256(compact(missing))));
        blocked(req("localize", compact(missing), compact(locked), "nn"), "EMBEDDED_TRANSLATION_INCOMPLETE");
    }

    private static void independent() throws Exception {
        var source = example("independent/contact");
        var map = example("independent/translations");
        var request = req("localize", source, map, "nn");
        var result = run(request);
        finding(result, "Q_CONDITIONS_REQUIRE_RESPONSE");
        JsonNode target = result.required("questionnaire");
        check(target.path("status").asText().equals("draft"));
        check(target.path("experimental").asBoolean());
        var original = JsonIO.parseDefinition(source);
        check(original.at("/item/1/enableWhen").equals(target.at("/item/1/enableWhen")));
        check(original.at("/item/1/maxLength").equals(target.at("/item/1/maxLength")));
        String path = "/item/0/answerOption/0/valueCoding";
        for (String field : List.of("system", "version", "code"))
            check(original.at(path).get(field).equals(target.at(path).get(field)));
        check("Telefon".equals(target.at(path + "/display").textValue()));
        for (String bad : List.of(" call", "call ", "call  later", "call\nlater", "call\u00a0later")) {
            var changed = edit(source, q -> at(q, path).put("code", bad));
            blocked(inspect(changed), "CODING_INCOMPLETE");
            var rebound = edit(map, m -> m.put("sourceSha256", Bridge.sha256(compact(changed))));
            blocked(req("localize", compact(changed), compact(rebound), "nn"), "CODING_INCOMPLETE");
        }
        check(HelsenorgeForms.code(JsonIO.MAPPER.getNodeFactory().textNode("call later")));
        var stale = edit(source, q -> at(q, "/item/1/enableWhen/0/answerCoding").put("display", "Phone"));
        var locked = edit(map, m -> m.put("sourceSha256", Bridge.sha256(compact(stale))));
        blocked(req("localize", compact(stale), compact(locked), "nn"), "LANGUAGE_DEPENDENT_RULE");
    }
}
