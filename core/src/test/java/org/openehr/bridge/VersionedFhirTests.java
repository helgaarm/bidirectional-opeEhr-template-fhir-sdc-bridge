package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.nio.file.Path;
import java.util.*;

import static java.nio.charset.StandardCharsets.UTF_8;
import static org.openehr.bridge.Conversions.compact;

/** Guarded release selection, loss inventory and deterministic draft replay. No HL7 conformance claim. */
public final class VersionedFhirTests {
    private static final String R4B = "4.3.0", R5 = "5.0.0", DATE = "2026-12-18";
    private static final Path FORMS = Path.of("examples/formats/fhir");
    private static int checks;

    private static void check(boolean condition, String reason) {
        checks++;
        if (!condition) throw new AssertionError(reason);
    }

    private static void refused(Runnable operation, String reason) {
        try { operation.run(); }
        catch (IllegalArgumentException expected) { checks++; return; }
        throw new AssertionError(reason);
    }

    private static boolean issue(FhirR4Importer.Result result, String code) {
        return result.issues().stream().anyMatch(i -> i.code().equals(code));
    }

    private static ObjectNode object(JsonNode node, String at) {
        return (ObjectNode) node.requiredAt(at);
    }

    private static ObjectNode item(ObjectNode source, int index) {
        return object(source, "/item/" + index);
    }

    private static ObjectNode form(String type) {
        var source = JsonIO.MAPPER.createObjectNode().put("resourceType", "Questionnaire").put("status", "draft")
                .put("language", "en").put("title", "Visit preferences");
        source.putArray("item").addObject().put("linkId", "q").put("type", type).put("text", "Preferred format");
        return source;
    }

    private static FhirR4Importer.Result inspect(JsonNode source, String release) {
        return VersionedFhir.inspect(compact(source), release);
    }

    private static ObjectNode reverse(byte[] source, String release, String mode) {
        return VersionedFhir.convert(source, release, mode, DATE);
    }

    private static void fixture(String release, String name, boolean choices) throws Exception {
        byte[] source = JsonIO.read(FORMS.resolve((choices ? "choices-" : "intake-") + name + ".json"));
        var raw = JsonIO.parseDefinition(source);
        String other = release.equals(R5) ? R4B : R5;
        refused(() -> VersionedFhir.inspect(source, other), "profile release mismatch");
        refused(() -> FhirR4Importer.importQuestionnaire(source), "R4 profile mismatch");
        var imported = VersionedFhir.inspect(source, release);
        var model = imported.model();
        check(Bridge.validate("model", model).isEmpty(), "canonical contract");
        check(model.at("/sources/0/version").asText().equals(release), "FHIR version");
        check(model.at("/sources/0/artifactVersion").asText().equals("2.0.0"), "business version");
        check(model.at("/sources/0/sha256").asText().equals(Bridge.sha256(source)), "exact bytes");
        check(model.at("/clinical/nodes").isEmpty() && model.path("bindings").isEmpty(), "form only");
        check(model.at("/form/items").size() == (choices ? 4 : 3), "complete inventory");
        for (var construct : model.path("constructs")) {
            check(construct.path("version").asText().equals(release), "construct release");
            String pointer = construct.at("/sourceRefs/0/pointer").asText();
            var expected = object(raw, pointer).deepCopy();
            expected.remove("item");
            var payload = construct.path("payload").asText().getBytes(UTF_8);
            check(JsonIO.parseDefinition(payload).equals(expected), "all fields at original scope");
            check(Bridge.sha256(payload).equals(construct.path("sha256").asText()), "construct hash");
        }
        boolean r5 = release.equals(R5);
        check(issue(imported, "Q_VERSION_ALGORITHM_INERT") == r5, "no version comparison");
        if (choices) {
            check(imported.excluded().size() == 4, "constraints excluded");
            var format = model.at("/form/items/0");
            check(format.path("answerType").asText().equals(r5 ? "coding" : "open-choice"), "native open answer");
            check(!format.has("concepts") && format.path("options").size() == 2, "options distinct from concepts");
            check(format.at("/options/1/code").asText().equals("phone")
                    && format.at("/options/1/purpose").asText().equals("answer")
                    && format.at("/options/1/version").asText().equals("1.2.0")
                    && format.at("/options/1/status").asText().equals("unresolved"), "unverified answer identity");
            check(model.at("/form/items/2/answerType").asText().equals(r5 ? "coding" : "choice"), "native closed answer");
            check(!model.at("/form/items/2").has("options") && issue(imported,"Q_VALUE_SET_UNRESOLVED"), "no expansion");
            check(issue(imported, "Q_CONDITIONAL") && !model.at("/form/items/1").has("hidden"), "conditional visibility");
            check(issue(imported, "Q_DISABLED_DISPLAY_UNSUPPORTED") == r5, "disabled display");
            check(issue(imported, "Q_OPTIONS_OR_STRING") == r5 && issue(imported, "Q_OPTIONS_ONLY") == r5, "openness");
            check(issue(imported, "Q_TRANSLATION_NOT_IN_OPT")
                    && model.at("/form/items/3/labels/1/language").asText().equals("nb")
                    && model.at("/form/items/3/labels/1/text").asText().equals("Andre ønsker"), "translation");
        } else {
            check(imported.excluded().isEmpty(), "unconstrained fields eligible");
            var concept = model.at("/form/items/1/concepts/0");
            check(concept.path("purpose").asText().equals("concept")
                    && concept.path("code").asText().equals("needs-interpreter")
                    && concept.path("status").asText().equals("unresolved"), "concept remains unverified");
        }
        for (String mode : List.of("strict", "extended")) {
            var result = reverse(source, release, mode);
            byte[] envelope = compact(result);
            boolean draft = mode.equals("extended") && !choices;
            check(SchemaChecks.validate("versioned-reverse", result).isEmpty(), "release envelope shape");
            check(!SchemaChecks.validate("reverse", result).isEmpty(), "R4 shape kept separate");
            check(Arrays.equals(envelope, compact(reverse(source, release, mode))), "stable result");
            check(VersionedFhir.verify(source, release, envelope), "replay");
            check(ConversionWarning.outcome().equals(result.at("/report/operationOutcome")), "cross-release warning");
            check(VersionedFhir.explain(source, release, envelope).contains(ConversionWarning.TEXT), "warning in review");
            var dropped = result.deepCopy();
            object(dropped, "/report").remove("operationOutcome");
            check(!VersionedFhir.verify(source, release, compact(dropped)), "missing warning");
            check(!VersionedFhir.verify(source, other, envelope), "release mismatch");
            check(!ReverseConversions.verify(source, envelope), "R4 cannot verify");
            check(VersionedFhir.explain(source, release, envelope).contains("FHIR " + name.toUpperCase(Locale.ROOT)
                    + " " + release), "release in explanation");
            check(result.at("/report/mappingPolicy/sha256").asText().equals(VersionedFhir.POLICY_SHA256), "policy lock");
            check(result.at("/report/source").equals(model.at("/sources/0")), "source evidence");
            check(result.at("/report/validation/status").asText().equals("not-run")
                    && result.at("/report/conformanceClaims").isEmpty(), "no claims");
            check(result.at("/report/coverage/structural/projected").asInt() == (draft ? 3 : 0), "coverage");
            check(result.at("/report/status").asText().equals(draft ? "review" : "blocked"), "review gate");
            for (var loss : result.at("/report/losses")) {
                var document = loss.path("document").asText().equals("source") ? raw : result.path("canonical");
                check(!document.at(loss.path("pointer").asText()).isMissingNode(), "resolvable loss pointer");
            }
            if (draft) {
                check(Arrays.equals(envelope, JsonIO.read(FORMS.resolve("generated-intake-" + name + ".json"))),
                        "golden extended envelope");
                String xml = VersionedFhir.exportOpt(source, release, envelope);
                check(xml.contains("DV_BOOLEAN") && xml.contains("DV_TEXT") && !xml.contains("needs-interpreter"),
                        "typed graph with no external binding");
                check(Bridge.sha256(xml.getBytes(UTF_8)).equals(result.at("/opt/sha256").asText()), "XML hash");
                var altered = result.deepCopy();
                object(altered, "/opt").put("xml", xml.replace("DV_BOOLEAN","DV_TEXT"));
                refused(() -> VersionedFhir.exportOpt(source, release, compact(altered)), "forged XML");
                refused(() -> VersionedFhir.explain(source, release, compact(altered)), "forged report");
                check(!VersionedFhir.verify((new String(source, UTF_8) + " ").getBytes(UTF_8), release, envelope),
                        "changed source whitespace");
            } else {
                check(!result.has("opt") && result.path("canonical").equals(model), "no speculative edges");
                refused(() -> VersionedFhir.exportOpt(source, release, envelope), "blocked export");
            }
        }
    }

    private static void releaseSelection() {
        var common = form("boolean").put("version", R5);
        common.putObject("meta").put("versionId", R4B);
        byte[] source = compact(common);
        for (String version : new String[]{null, "", "R4B", "R5", "4.0.1", "5.0", "5.0.1", "current"}) {
            refused(() -> VersionedFhir.inspect(source, version), "explicit release required");
            check(!VersionedFhir.verify(source, version, source), "no fallback on verify");
        }
        var b = reverse(source, R4B, "extended");
        var r = reverse(source, R5, "extended");
        check(b.at("/report/source/artifactVersion").asText().equals(R5), "business version untouched");
        check(!b.at("/report/id").equals(r.at("/report/id")), "release binds report identity");
        check(!VersionedFhir.verify(source, R4B, compact(r)), "ambiguous wire shape still binds release");
        refused(() -> VersionedFhir.exportOpt(source, R5, compact(b)), "replay cannot switch releases");
        for (String release : List.of(R4B, R5)) {
            refused(() -> inspect(common.deepCopy().put("fhirVersion", release), release), "invalid release property");
            refused(() -> inspect(common.deepCopy().put("resourceType", "QuestionnaireResponse"), release), "instances");
            var custom = common.deepCopy();
            object(custom, "/meta").putArray("profile").add("https://example.org/profile");
            check(issue(inspect(custom, release), "Q_PROFILE_UNRESOLVED"), "unknown profile");
            var extra = common.deepCopy();
            item(extra, 0).put("other", "inert");
            check(inspect(extra, release).excluded().size() == 1, "unknown field retained and withheld");
            refused(() -> VersionedFhir.inspect(new byte[262145], release), "size limit");
        }
        var previous = System.getProperty("bridge.versionedFhirPolicy");
        try {
            System.setProperty("bridge.versionedFhirPolicy", "mappings/openehr/r4-generic-storage.json");
            refused(() -> reverse(source, R5, "extended"), "R4 policy substitution");
        } finally {
            if (previous == null) System.clearProperty("bridge.versionedFhirPolicy");
            else System.setProperty("bridge.versionedFhirPolicy", previous);
        }
    }

    private static void releaseDifferences() {
        for (String type : List.of("choice", "open-choice")) {
            refused(() -> inspect(form(type), R5), "legacy type");
            check(inspect(form(type), R4B).excluded().size() == 1, "R4B choice retained");
        }
        refused(() -> inspect(form("coding"), R4B), "R5 type in R4B");
        for (String field : List.of("answerConstraint", "disabledDisplay", "_answerConstraint", "_disabledDisplay")) {
            var q = form("string");
            item(q, 0).put(field, "invalid");
            refused(() -> inspect(q, R4B), "R5 field in R4B");
            refused(() -> inspect(q, R5), "invalid field shape");
        }
        var root = form("string").put("copyrightLabel", "Synthetic example");
        root.putObject("versionAlgorithmCoding").put("code", "semver");
        check(issue(inspect(root, R5), "Q_COPYRIGHT_LABEL_METADATA_ONLY"), "copyright retained");
        refused(() -> inspect(root, R4B), "R5 metadata");
        root.put("versionAlgorithmString", "semver");
        refused(() -> inspect(root, R5), "duplicate version choice");
        var question = form("integer");
        var item = item(question, 0).put("answerConstraint", "optionsOrType");
        check(issue(inspect(question, R5), "Q_ANSWER_SOURCE_UNRESOLVED"), "que-14 prompt");
        item.putArray("answerOption").addObject().put("valueInteger", 7);
        check(issue(inspect(question, R5), "Q_OPTIONS_OR_TYPE") && inspect(question, R5).excluded().size() == 1,
                "constrained integer cannot become unrestricted count");
        item.put("answerValueSet", "https://example.org/ValueSet/number");
        refused(() -> inspect(question, R5), "competing option sources");
        var open = form("coding");
        var code = item(open, 0).put("answerConstraint", "optionsOrString")
                .put("answerValueSet", "https://example.org/ValueSet/example|1");
        code.putArray("initial").addObject().put("valueString", "Other");
        check(issue(inspect(open, R5), "Q_INITIAL_VALUE"), "R5 string alternative");
        code.put("answerConstraint", "optionsOnly");
        refused(() -> inspect(open, R5), "closed coding with string initial");
        var quantity = form("quantity");
        item(quantity, 0).putArray("initial").addObject().putObject("valueQuantity").put("value", 1).put("comparator", "<");
        refused(() -> inspect(quantity, R5), "R5 simple quantity");
        check(issue(inspect(quantity, R4B), "Q_INITIAL_VALUE"), "R4B quantity retained");
    }

    private static void mixedBranches(String release, String name) throws Exception {
        var q = (ObjectNode) JsonIO.parseDefinition(JsonIO.read(FORMS.resolve("choices-" + name + ".json")));
        var partial = q.deepCopy();
        object(partial, "/item/0/answerOption/1/valueCoding").remove("system");
        var result = inspect(partial, release);
        check(issue(result, "Q_CODING_INCOMPLETE") && !result.model().at("/form/items/0").has("options"),
                "incomplete coding blocks the whole option list");
        var translatedTitle = q.deepCopy();
        translatedTitle.set("_title", q.at("/item/3/_text").deepCopy());
        check(inspect(translatedTitle, release).model().at("/metadata/title/1/language").asText().equals("nb"),
                "title translation");
        var markdown = q.deepCopy();
        var content = object(markdown, "/item/3/_text/extension/0/extension/1");
        content.put("valueMarkdown", content.remove("valueString").asText());
        result = inspect(markdown, release);
        check(issue(result, "Q_TRANSLATION_EVIDENCE_ONLY") && result.model().at("/form/items/3/labels").size() == 1,
                "markdown never rendered or promoted as plain text");
        var duplicate = q.deepCopy();
        object(duplicate, "/item/3/_text/extension/0/extension/0").put("valueCode", "EN");
        check(issue(inspect(duplicate, release), "Q_TRANSLATION_EVIDENCE_ONLY"), "competing language labels");
        // A conditional group cannot expose its children. An unrelated question can still survive.
        var conditional = item(q, 1).put("type", "group");
        conditional.putArray("item").addObject().put("linkId", "time").put("type", "string").put("text", "Time");
        q.withArray("item").addObject().put("linkId", "other").put("type", "text").put("text", "Other");
        var mixed = reverse(compact(q), release, "extended");
        check(mixed.at("/report/coverage/structural/projected").asInt() == 1
                && mixed.at("/manifest/items/5/path").isTextual(), "only independent sibling projected");
        check(mixed.at("/report/losses").valueStream().anyMatch(i ->
                i.path("code").asText().equals("UNMAPPED_REQUIRED_ITEM")), "missing required option reported");
        check(!mixed.at("/opt/xml").asText().contains("Andre ønsker") && !mixed.at("/opt/xml").asText().contains("phone"),
                "unsupported content absent from draft");
        check(issue(inspect(q, release), "Q_ANCESTOR_EXCLUDED"), "conditional subtree withheld");
        q.putArray("modifierExtension").addObject().put("url", "https://example.org/unknown").put("valueBoolean", true);
        check(!reverse(compact(q), release, "extended").has("opt"), "unresolved modifier blocks all");
    }

    private static void codingIdentities() {
        for (var release : FhirRelease.values()) {
            boolean r4 = release == FhirRelease.R4;
            for (boolean answers : List.of(false, true)) {
                String field = answers ? "answerOption" : "code";
                String property = answers ? "options" : "concepts";
                var q = form(answers ? (release == FhirRelease.R5 ? "coding" : "choice") : "boolean");
                var rows = item(q, 0).putArray(field);
                var one = rows.addObject();
                var two = rows.addObject();
                if (answers) {
                    one = one.putObject("valueCoding");
                    two = two.putObject("valueCoding");
                }
                one.put("system", "https://example.org/visit").put("version", "1").put("code", "phone")
                        .put("display", "In person");
                two.setAll(one);
                two.put("display", "By phone").put("userSelected", true);
                for (boolean versioned : List.of(true, false)) {
                    if (!versioned) { one.remove("version"); two.remove("version"); }
                    byte[] source = compact(q);
                    var imported = FhirR4Importer.importQuestionnaire(source, release);
                    check(imported.excluded().size() == 1 && !imported.model().at("/form/items/0").has(property),
                            "duplicate identity with different display withholds entire list");
                    check(imported.issues().stream().anyMatch(i -> i.code().equals("Q_DUPLICATE_CODING")
                            && i.pointer().equals("/item/0/" + field) && i.required()), "collision reported at source");
                    var evidence = imported.model().at("/constructs/1/payload").asText().getBytes(UTF_8);
                    check(JsonIO.parse(evidence).get(field).equals(rows), "keep both source displays");
                    var proposal = ReverseConversions.convert(source, "extended", DATE, release);
                    check(!proposal.has("opt") && proposal.at("/canonical/bindings").isEmpty()
                            && proposal.at("/report/status").asText().equals("blocked"), "no reverse binding");
                }
                one.put("version", "1");
                two.put("version", "2");
                for (boolean sameSystem : List.of(true, false)) {
                    if (!sameSystem) two.put("system", "https://example.org/other").put("version", "1");
                    var distinct = FhirR4Importer.importQuestionnaire(compact(q), release);
                    check(!issue(distinct, "Q_DUPLICATE_CODING"), "different system or version stays distinct");
                    check(distinct.model().at("/form/items/0").path(property).size() == (answers && r4 ? 0 : 2),
                            "only R4 answer options stay solely in evidence");
                }
            }
        }
    }

    public static void main(String[] args) throws Exception {
        for (boolean choices : List.of(true, false)) {
            fixture(R4B, "r4b", choices);
            fixture(R5, "r5", choices);
        }
        mixedBranches(R4B, "r4b");
        mixedBranches(R5, "r5");
        releaseSelection();
        releaseDifferences();
        codingIdentities();
        System.out.println("Java versioned FHIR checks passed: " + checks);
    }
}
