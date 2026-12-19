package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.io.IOException;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.List;
import org.openehr.bridge.AbsenceTransfer.Inputs;

import static java.nio.charset.StandardCharsets.UTF_8;
import static org.openehr.bridge.Bridge.sha256;
import static org.openehr.bridge.Conversions.compact;
import static org.openehr.bridge.JsonIO.MAPPER;
import static org.openehr.bridge.ScopedManifest.definitionHash;

/** Exhaust the ordered histories of the pinned model. Build both instances before either transfer. */
public final class FamilyPermutationTests {
    private static final String DATE = "2026-12-18";
    // Different events for the same person, out of date order, including the lower bound and leap day.
    private static final List<String> DAYS = List.of("2026-02-28", "2023-01-01", "2024-02-29");
    private static final List<String> SUBJECTS = List.of("relative-a", "relative-b", "relative-a");

    private enum State {
        ABSENT("bridge-absent", "at0006", "[Bridge] Details collection absent", true, "Details absent."),
        WITHHELD("bridge-reason-1", "at0007", "[Bridge] Absence reason 1: withheld", true, "Answer withheld."),
        NO("related", "at0005", "Prior symptom", false, "No."),
        YES("related", "at0005", "Prior symptom", true, "Yes.");

        final String linkId, nodeId, label, text;
        final boolean nativeValue;

        State(String linkId, String nodeId, String label, boolean nativeValue, String text) {
            this.linkId = linkId;
            this.nodeId = nodeId;
            this.label = label;
            this.nativeValue = nativeValue;
            this.text = text;
        }
    }

    private static ObjectNode example(String name) throws IOException {
        return (ObjectNode) JsonIO.parse(JsonIO.read(Path.of("examples", name + ".json")));
    }

    private static byte[] bytes(JsonNode value) {
        return value.isTextual() ? value.textValue().getBytes(UTF_8) : compact(value);
    }

    private record Draft(String format, byte[] definition, byte[] manifest) {
        static Draft load(ObjectNode model, String format) throws IOException {
            var projected = AbsenceMappings.project(compact(model), format, "extended", DATE,
                    format.equals("opt") ? "clinical" : "clinical-order");
            var manifest = JsonIO.read(Path.of("examples/absence-manifests/" + format + ".json"));
            if (!Arrays.equals(manifest, compact(projected.required("manifest"))))
                throw new AssertionError("Changed " + format + " manifest");
            return new Draft(format, bytes(projected.required("native")), manifest);
        }

        Inputs bind(ObjectNode sample, ObjectNode instance) {
            var data = compact(instance);
            var context = MAPPER.createObjectNode().put("schemaVersion", "1.0.0").put("policy", "absence-sample/1.0.0")
                    .put("format", format).put("manifestSha256", sha256(manifest))
                    .put("nativeSha256", sha256(data)).put("sampleSha256", definitionHash(sample));
            var identities = context.putArray("rows");
            for (var row : sample.get("occurrences")) {
                var identity = identities.addObject().put("id", row.get("id").textValue());
                if (row.has("context")) identity.set("context", row.get("context"));
            }
            var raw = compact(context);
            return new Inputs(definition, manifest, sha256(manifest), data, raw, sha256(raw));
        }

        ObjectNode transfer(Inputs source, byte[] execution) {
            return AbsenceTransfer.transferNarrative(source, format, "extended", DATE,
                    format.equals("opt") ? "clinical-order" : "clinical", execution, sha256(execution));
        }
    }

    private final ObjectNode model, original, execution, header;
    private final Draft opt, sdc;
    private int histories;

    private FamilyPermutationTests() throws IOException {
        model = example("clinical-models/family-history");
        original = example("clinical-samples/family-history");
        execution = example("absence-execution/family-history");
        opt = Draft.load(model, "opt");
        sdc = Draft.load(model, "sdc");
        // Reuse only the fixed COMPOSITION wrapper after checking the original record against its fixture.
        var raw = compact(execution);
        header = (ObjectNode) AbsenceSamples.encodeRecord(DATE, opt.definition, opt.manifest, sha256(opt.manifest),
                compact(original), raw, sha256(raw)).required("native");
        if (!sha256(compact(header)).equals(example("absence-contexts/composition").get("nativeSha256").textValue())
                || !"PARTY_SELF".equals(header.at("/content/0/subject/_type").textValue())
                || !execution.get("startTime").equals(header.at("/context/start_time/value")))
            throw new AssertionError("Unexpected original COMPOSITION");
    }

    private ObjectNode sample(boolean patient, List<State> entries) {
        var sample = original.deepCopy();
        var rows = sample.putArray("occurrences");
        var history = rows.addObject().put("id", "interview").put("clinicalId", "history").put("collectionPresent", true);
        history.putObject("context").put("eventId", "event-index").put("subjectId", "index").put("subjectRole", "patient")
                .put("respondent", "index").put("provenance", "interview")
                .putObject("effective").put("start", "2023-01-01").put("end", "2026-03-01");
        rows.addObject().put("id", "own").put("clinicalId", "personal").put("parentId", "interview")
                .put("booleanValue", patient);
        for (int i = 0; i < entries.size(); i++) {
            var state = entries.get(i);
            String group = "relative-entry-" + i;
            rows.addObject().put("id", group).put("clinicalId", "family").put("parentId", "interview")
                    .put("collectionPresent", state != State.ABSENT).putObject("context")
                    .put("eventId", "event-" + i).put("subjectId", SUBJECTS.get(i)).put("subjectRole", "relative")
                    .put("respondent", "index").put("provenance", "interview").putObject("effective").put("at", DAYS.get(i));
            if (state == State.ABSENT) continue;
            var field = rows.addObject().put("id", "statement-" + i).put("clinicalId", "related").put("parentId", group);
            if (state == State.WITHHELD) field.putObject("absentReason").put("system", "urn:example:synthetic-absence")
                    .put("version", "1").put("code", "withheld");
            else field.put("booleanValue", state == State.YES);
        }
        return sample;
    }

    private static ObjectNode rm(ArrayNode rows, String type, String id, String name) {
        var row = rows.addObject().put("_type", type);
        row.putObject("name").put("_type", "DV_TEXT").put("value", name);
        return row.put("archetype_node_id", id);
    }

    private ObjectNode composition(boolean patient, List<State> entries) {
        var record = header.deepCopy();
        var tree = ((ObjectNode) record.requiredAt("/content/0/data")).putArray("items");
        var items = rm(tree, "CLUSTER", "at0002", "Reported history").putArray("items");
        rm(items, "ELEMENT", "at0003", "Prior symptom").putObject("value").put("_type", "DV_BOOLEAN").put("value", patient);
        for (var state : entries) {
            var child = rm(items, "CLUSTER", "at0004", "A relative").putArray("items");
            rm(child, "ELEMENT", state.nodeId, state.label).putObject("value").put("_type", "DV_BOOLEAN")
                    .put("value", state.nativeValue);
        }
        return record;
    }

    private ObjectNode response(boolean patient, List<State> entries) {
        var form = JsonIO.parse(sdc.definition);
        var result = MAPPER.createObjectNode().put("resourceType", "QuestionnaireResponse").put("status", "in-progress")
                .put("questionnaire", form.get("url").textValue() + "|1.0.0").put("language", "en");
        var text = result.putObject("text").put("status", "additional");
        var items = result.putArray("item").addObject().put("linkId", "history").putArray("item");
        items.addObject().put("linkId", "personal").putArray("answer").addObject().put("valueBoolean", patient);
        var html = new StringBuilder("<div xmlns=\"http://www.w3.org/1999/xhtml\" lang=\"en\" xml:lang=\"en\">")
                .append("<p>Synthetic family history. In progress for review only.</p>")
                .append("<p>The patient answered interview questions about themselves and their relatives. ")
                .append("The history covers 2023-01-01 (inclusive) to 2026-03-01 (exclusive).</p>")
                .append("<p>Patient. Prior symptom reported? ").append(patient ? "Yes." : "No.").append("</p>");
        for (int i = 0; i < entries.size(); i++) {
            var state = entries.get(i);
            items.addObject().put("linkId", "family").putArray("item").addObject().put("linkId", state.linkId)
                    .putArray("answer").addObject().put("valueBoolean", state.nativeValue);
            html.append("<p>Relative entry ").append(i + 1).append(". Historical event on ").append(DAYS.get(i))
                    .append(". Prior symptom reported? ").append(state.text).append("</p>");
        }
        text.put("div", html.append("</div>").toString());
        return result;
    }

    private void compare(Draft draft, Inputs source, Inputs target, ObjectNode sample, byte[] raw) {
        var result = draft.transfer(source, raw);
        if (!"review".equals(result.at("/report/status").textValue()))
            throw new AssertionError(draft.format + " refusal " + result.at("/report/issues/0/code").asText());
        if (!"absence-narrative/1.0.0".equals(result.at("/report/policy").textValue())
                || result.at("/report/clinicalApproval").asBoolean(true)
                || !sha256(raw).equals(result.at("/report/executionSha256").textValue()))
            throw new AssertionError(draft.format + " unexpected review policy or execution");
        if (!model.equals(result.get("model")) || !sample.equals(result.get("sample")))
            throw new AssertionError(draft.format + " changed neutral declarations");
        if (!Arrays.equals(target.definition(), bytes(result.required("definition")))
                || !Arrays.equals(target.manifest(), compact(result.required("manifest"))))
            throw new AssertionError(draft.format + " changed target definition or manifest");
        if (!Arrays.equals(target.data(), compact(result.required("data"))))
            throw new AssertionError(draft.format + " changed target data");
        if (!Arrays.equals(target.context(), compact(result.required("context"))))
            throw new AssertionError(draft.format + " changed target context");
    }

    private void verify(boolean patient, State... relatives) {
        var entries = List.of(relatives);
        var sample = sample(patient, entries);
        var raw = compact(execution.deepCopy().put("sampleSha256", definitionHash(sample)));
        var record = opt.bind(sample, composition(patient, entries));
        var narrated = sdc.bind(sample, response(patient, entries));
        try {
            compare(opt, record, narrated, sample, raw);
            compare(sdc, narrated, record, sample, raw);
        } catch (AssertionError failure) {
            throw new AssertionError("Synthetic case " + (histories + 1), failure);
        }
        histories++;
    }

    private void identityChange() {
        // Same dates, answers and native bytes. A freshly pinned companion cannot change the original interview.
        var entries = List.of(State.NO, State.YES);
        var sample = sample(false, entries);
        var raw = compact(execution.deepCopy().put("sampleSha256", definitionHash(sample)));
        ((ObjectNode) sample.requiredAt("/occurrences/2/context")).put("subjectId", "relative-other");
        for (var draft : List.of(opt, sdc)) {
            var data = draft == opt ? composition(false, entries) : response(false, entries);
            var result = draft.transfer(draft.bind(sample, data), raw);
            if (result.size() != 2 || !"blocked".equals(result.at("/report/status").textValue())
                    || !"EXECUTION_BINDING".equals(result.at("/report/issues/0/code").textValue()))
                throw new AssertionError("Expected " + draft.format + " identity refusal");
        }
    }

    public static void main(String[] args) throws Exception {
        var suite = new FamilyPermutationTests();
        for (boolean patient : List.of(false, true)) {
            for (var first : State.values()) {
                suite.verify(patient, first);
                for (var second : State.values()) {
                    suite.verify(patient, first, second);
                    for (var third : State.values()) suite.verify(patient, first, second, third);
                }
            }
        }
        if (suite.histories != 168) throw new AssertionError("Incomplete family histories");
        suite.identityChange();
        System.out.println("168 family histories passed in both directions and two identity changes were refused.");
    }
}
