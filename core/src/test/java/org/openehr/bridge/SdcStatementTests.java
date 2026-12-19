package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.HashSet;
import java.util.List;
import java.util.UUID;
import java.util.function.Consumer;
import static org.openehr.bridge.Conversions.compact;

/** Golden extraction, provenance, release gates and closed-form mutation tests. */
public final class SdcStatementTests {
    private static final Path DIR = Path.of("examples/sdc/statements");
    private static final String MED = "/response/item/0/item/";
    private static final String PROBLEM = "/response/item/1/item/";
    private static final String ANSWER = "/answer/0";
    private static final String STATUS = MED + "1" + ANSWER + "/valueCoding";
    private static final String VERIFICATION = PROBLEM + "1" + ANSWER + "/valueCoding";
    private static final String CLINICAL = PROBLEM + "2" + ANSWER + "/valueCoding";
    private static final String MEDICATION = "/entry/0/resource";
    private static final String CONDITION = "/entry/1/resource";
    private static int checks;
    private final ObjectNode request;

    private SdcStatementTests() throws Exception {
        request = load("request.json");
    }

    private static ObjectNode load(String name) throws Exception {
        return (ObjectNode) JsonIO.parseDefinition(JsonIO.read(DIR.resolve(name)));
    }

    private static void check(boolean ok, String reason) {
        if (!ok) throw new AssertionError(reason);
        checks++;
    }

    private static ObjectNode object(JsonNode root, String path) {
        return (ObjectNode) root.requiredAt(path);
    }

    private static ArrayNode array(JsonNode root, String path) {
        return (ArrayNode) root.requiredAt(path);
    }

    private void reject(String path, Consumer<ObjectNode> change) {
        var copy = request.deepCopy();
        change.accept(object(copy, path));
        try {
            SdcStatements.run(copy);
        } catch (IllegalArgumentException e) {
            check(e.getMessage().matches("STATEMENT_[A-Z_]{1,50}") && e.getCause() == null, "sanitized error");
            return;
        }
        throw new AssertionError("accepted mutation at " + path);
    }

    private void golden() throws Exception {
        byte[] original = compact(request);
        var result = SdcStatements.run(request);
        var bundle = result.get("resource");
        check(Arrays.equals(original, compact(request)), "unchanged request");
        check(Arrays.equals(compact(result), compact(SdcStatements.run(request))), "deterministic output");
        check(load("resource.json").equals(bundle), "golden transaction");
        check(result.get("warnings").isArray() && result.get("warnings").size() == 7, "review warnings");
        for (var warning : result.get("warnings"))
            check(warning.isTextual() && warning.textValue().matches("[A-Z_]+"), "controlled warning");
        var reordered = request.deepCopy();
        for (String key : List.of("questionnaire", "response", "context")) {
            var node = (ObjectNode) reordered.get(key);
            String first = node.fieldNames().next();
            node.set(first, node.remove(first));
        }
        check(result.equals(SdcStatements.run(reordered)), "object order independent hashes and identifiers");
        check(result.get("warnings").toString().contains("CONDITION_UNCONFIRMED"), "verification warning");
        for (String key : List.of("questionnaire", "response", "context")) {
            check(SdcBridge.fingerprint(request.get(key)).equals(result.at("/metadata/" + key + "Sha256").textValue()),
                    "source hash");
        }
        var ids = new HashSet<UUID>();
        for (var entry : bundle.path("entry")) {
            var id = UUID.fromString(entry.get("fullUrl").textValue().substring("urn:uuid:".length()));
            check(id.version() == 8 && id.variant() == 2 && ids.add(id), "unique UUIDv8");
            check("POST".equals(entry.at("/request/method").textValue()) && !entry.path("resource").has("id")
                    && entry.at("/request/url").equals(entry.at("/resource/resourceType")), "create preview only");
        }
        var targets = new HashSet<String>();
        var trace = result.get("trace");
        check(trace.size() == 11, "seven answers and four references");
        for (var row : trace) {
            String definition = row.get("definitionPointer").textValue();
            String source = row.get("sourcePointer").textValue();
            String target = row.get("targetPointer").textValue();
            check(definition.startsWith("/questionnaire/item/") && !request.at(definition).isMissingNode(),
                    "definition pointer");
            check(targets.add(target) && !bundle.at(target).isMissingNode(), "unique target pointer");
            check(source.startsWith("/response/") && request.at(source).equals(bundle.at(target)),
                    "source agrees with target");
        }
        check(!trace.toString().contains("synthetic") && !trace.toString().contains("gamma"), "no trace values");
        object(bundle, MEDICATION + "/subject").put("reference", "Patient/changed");
        object(bundle, CONDITION + "/verificationStatus/coding/0").put("code", "confirmed");
        object(bundle, MEDICATION + "/medicationReference").removeAll();
        check(Arrays.equals(original, compact(request)), "no shared mutable output nodes");
    }

    private void changedAnswers() {
        var edited = request.deepCopy();
        object(edited, MED + "0" + ANSWER + "/valueReference").put("reference", "Medication/synthetic-b");
        object(edited, STATUS).put("code", "stopped");
        object(edited, CLINICAL).put("code", "inactive");
        String text = "Syntetisk øvelse " + "x".repeat(239);
        object(edited, PROBLEM + "0" + ANSWER).put("valueString", text);
        String effective = "2026-12-04T16:29:59.120+02:00";
        String onset = "2026-12-04T14:30:00Z";
        object(edited, MED + "2" + ANSWER).put("valueDateTime", effective);
        object(edited, PROBLEM + "3" + ANSWER).put("valueDateTime", onset);
        var out = SdcStatements.run(edited).get("resource");
        check("Medication/synthetic-b".equals(out.at(MEDICATION + "/medicationReference/reference").textValue()),
                "medication from reference");
        check("stopped".equals(out.at(MEDICATION + "/status").textValue()), "explicit medication status");
        check("inactive".equals(out.at(CONDITION + "/clinicalStatus/coding/0/code").textValue()), "clinical status");
        check(text.equals(out.at(CONDITION + "/code/text").textValue())
                && !out.at(CONDITION + "/code").has("coding"), "uncoded verbatim text");
        check(effective.equals(out.at(MEDICATION + "/effectiveDateTime").textValue())
                && onset.equals(out.at(CONDITION + "/onsetDateTime").textValue()), "precision and offsets");
        object(edited, STATUS).put("code", "unknown");
        var revised = SdcStatements.run(edited).get("resource");
        check("unknown".equals(revised.at(MEDICATION + "/status").textValue()), "explicit unknown retained");
        check(!revised.at("/entry/0/fullUrl").equals(out.at("/entry/0/fullUrl")), "preview tied to response");
    }

    private void releaseAndOrigin() {
        for (String release : List.of("3.0.0", "4.0.1", "5.0.0", "current"))
            reject("", node -> node.put("sdcVersion", release));
        reject("", node -> node.putObject("mapping"));
        reject("/questionnaire", node -> node.put("version", "1.0.1"));
        reject("/questionnaire/extension/0/valueCoding", node -> node.put("code", "date"));
        reject("/questionnaire/item/0/extension/0", node -> node.removeAll()
                .put("url", "http://hl7.org/fhir/uv/sdc/StructureDefinition/sdc-questionnaire-itemExtractionContext")
                .put("valueCode", "MedicationStatement"));
        reject("/questionnaire/item/0/extension/0", node -> array(node, "/extension").addObject()
                .put("url", "ifNoneExist").put("valueString", "SENSITIVE"));
        reject("/questionnaire/item/1/extension/2/extension/1/valueExpression",
                node -> node.put("expression", "%resource.author.resolve()"));
        reject("/questionnaire/item/1/item/0", node -> node.put("definition",
                "http://hl7.org/fhir/StructureDefinition/Condition#Condition.note.text"));
        reject("/questionnaire/item/1/item/1/answerOption/0/valueCoding", node -> node.put("code", "confirmed"));
        reject("/response", node -> node.put("questionnaire", request.at("/questionnaire/url").textValue()));
        reject("/response", node -> node.put("resourceType", "Questionnaire"));
        for (String status : List.of("amended", "in-progress", "entered-in-error", "stopped"))
            reject("/response", node -> node.put("status", status));
        for (String key : request.get("context").propertyStream().map(java.util.Map.Entry::getKey).toList())
            reject("/context", node -> node.put(key, "SENSITIVE"));
        reject("/response/meta", node -> node.put("versionId", "4"));
        reject("/response/source", node -> node.put("reference", "Patient/synthetic-other"));
        reject("", node -> {
            object(node, "/response/source").put("reference", "Patient/synthetic-other");
            object(node, "/context").put("source", "Patient/synthetic-other");
        });
        reject("", node -> {
            object(node, "/response/author").put("reference", "Patient/synthetic-042");
            object(node, "/context").put("author", "Patient/synthetic-042");
        });
        reject("", node -> {
            object(node, "/response").put("authored", "not-a-time");
            object(node, "/context").put("authored", "not-a-time");
        });
    }

    private void shapesAndValues() {
        for (String path : List.of("", "/response", "/context", "/response/subject", "/response/item/0",
                "/response/item/1", MED + "0", MED + "0" + ANSWER, MED + "0" + ANSWER + "/valueReference",
                PROBLEM + "0" + ANSWER, STATUS, VERIFICATION, CLINICAL)) {
            for (String field : object(request, path).propertyStream().map(java.util.Map.Entry::getKey).toList()) {
                reject(path, node -> node.remove(field));
                reject(path, node -> node.putNull(field));
            }
            for (String extra : List.of("extension", "modifierExtension"))
                reject(path, node -> node.putArray(extra).addObject().put("url", "https://example.org/SENSITIVE"));
        }
        reject("/response", node -> array(node, "/item").remove(1));
        reject("/response/item/0", node -> array(node, "/item").add(node.at("/item/0").deepCopy()));
        reject("/response/item/1", node -> array(node, "/item").set(1, node.at("/item/2").deepCopy()));
        reject(PROBLEM + "0", node -> node.put("text", "SENSITIVE"));
        for (String path : List.of(MED + "0", MED + "1", MED + "2", PROBLEM + "0", PROBLEM + "1",
                PROBLEM + "2", PROBLEM + "3")) {
            reject(path, node -> node.putArray("answer"));
            reject(path, node -> array(node, "/answer").add(node.at(ANSWER).deepCopy()));
            reject(path + ANSWER, node -> node.put("valueBoolean", false));
        }
        for (String path : List.of(STATUS, VERIFICATION, CLINICAL)) {
            reject(path, node -> node.put("system", "https://example.org/SENSITIVE"));
            reject(path, node -> node.put("version", "3.0.0"));
            reject(path, node -> node.put("display", "SENSITIVE"));
            reject(path, node -> node.put("code", "entered-in-error"));
        }
        reject(VERIFICATION, node -> node.put("code", "confirmed"));
        reject(VERIFICATION, node -> node.put("code", "provisional"));
        reject(STATUS, node -> node.put("code", "intended"));
        for (String reference : List.of("https://example.org/Medication/synthetic-a", "Medication/../synthetic-a",
                "Medication/real", "Medication/synthetic-a/_history/1", "#med", "Patient/synthetic-a"))
            reject(MED + "0" + ANSWER + "/valueReference", node -> node.put("reference", reference));
        for (String text : List.of("", " ", "x".repeat(257), "line\nbreak", "\ufffe", "\u00a0", "\u202f",
                "\u200b", "\u2800", "\u0301", "\u202e", "a\u2028b", "a\u2029b", "a\u202eb", "a\tb"))
            reject(PROBLEM + "0" + ANSWER, node -> node.put("valueString", text));
        for (String time : List.of("2026", "2026-12-03T09:00:00", "2026-02-29T09:00:00Z", "0000-01-01T00:00:00Z",
                "2026-12-03T09:00:00-00:00", "2026-12-03T09:00:00+14:01", "2026-12-04T14:30:00.000000001Z",
                "2026-12-04T13:31:00-01:00", "SENSITIVE")) {
            reject(MED + "2" + ANSWER, node -> node.put("valueDateTime", time));
            reject(PROBLEM + "3" + ANSWER, node -> node.put("valueDateTime", time));
        }
    }

    public static void main(String[] args) throws Exception {
        var tests = new SdcStatementTests();
        tests.golden();
        tests.changedAnswers();
        tests.releaseAndOrigin();
        tests.shapesAndValues();
        System.out.println("Java SDC statement checks passed: " + checks);
    }
}
