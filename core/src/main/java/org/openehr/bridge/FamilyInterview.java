package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.io.IOException;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;

import static java.nio.charset.StandardCharsets.UTF_8;
import static org.openehr.bridge.Bridge.sha256;
import static org.openehr.bridge.Conversions.compact;
import static org.openehr.bridge.ScopedManifest.require;

/** New synthetic interviews only. The caller cannot supply a record, execution header or mapping. */
public final class FamilyInterview {
    public static final int MAX_BYTES = 4096;
    private static final String POLICY = "family-interview/1.0.0";
    private static final String DATE = "2026-12-19";
    private static final String MODEL = "180c7ca905421852733193033d193c9e58ed023f42f72be31e8601750e2f33d4";
    private static final String TEMPLATE = "bc98367f6d128f9b66b2216f800a67227bcf5cb57357be6877d38ea5c040736f";
    // Lock both projections to the reviewed examples/absence-manifests.
    private static final String SDC = "d34856b1482b191934d9cfeb8bd8637ec24aee4905f91d85060dbe5916be9da2";
    private static final String OPT = "de9d4aa16445985e2fd5f5319e1316b72b245c76d7027a22fce00c0645c03d56";
    private static final Map<String,String> DAYS = Map.of("a", "2024-05-01", "b", "2023-06-01", "c", "2025-06-12");
    private static final String REQUEST = "INTERVIEW_REQUEST";
    private static final String REPLAY = "INTERVIEW_REPLAY";

    private FamilyInterview() {}

    private static ObjectNode choices(byte[] input) {
        require(input != null && input.length <= MAX_BYTES, REQUEST);
        JsonNode parsed;
        try { parsed = JsonIO.parse(input); }
        catch (IllegalArgumentException invalid) { throw new IllegalArgumentException(REQUEST); }
        var personal = parsed.path("personal").textValue();
        var relatives = parsed.path("relatives");
        require(parsed.isObject() && parsed.size() == 3 && POLICY.equals(parsed.path("policy").textValue())
                && ("yes".equals(personal) || "no".equals(personal))
                && relatives.isArray() && !relatives.isEmpty() && relatives.size() <= DAYS.size(), REQUEST);
        var request = JsonIO.MAPPER.createObjectNode().put("policy", POLICY).put("personal", personal);
        var ordered = request.putArray("relatives");
        var seen = new HashSet<String>();
        for (var relative : relatives) {
            String id = relative.path("id").textValue(), choice = relative.path("choice").textValue();
            require(relative.isObject() && relative.size() == 2 && id != null && DAYS.containsKey(id) && seen.add(id)
                    && choice != null && Set.of("yes", "no", "withheld", "absent").contains(choice), REQUEST);
            ordered.addObject().put("id", id).put("choice", choice);
        }
        return request;
    }

    private static ObjectNode fixture(String folder, String pin) {
        try {
            var bytes = JsonIO.read(Path.of("examples", folder, "family-history.json"));
            require(pin.equals(sha256(bytes)), "INTERVIEW_FIXTURE");
            return (ObjectNode) JsonIO.parse(bytes);
        } catch (IOException | RuntimeException unavailable) {
            throw new IllegalArgumentException("INTERVIEW_FIXTURE");
        }
    }

    private static ObjectNode sample(ObjectNode model, ObjectNode request) {
        var sample = JsonIO.MAPPER.createObjectNode().put("schemaVersion", model.get("schemaVersion").textValue())
                .put("modelId", model.get("id").textValue()).put("modelVersion", model.get("version").textValue())
                .put("clinicalSha256", ScopedManifest.clinicalHash(model));
        var rows = sample.putArray("occurrences");
        rows.addObject().put("id", "interview").put("clinicalId", "history").put("collectionPresent", true)
                .putObject("context").put("eventId", "event-index").put("subjectId", "index").put("subjectRole", "patient")
                .put("respondent", "index").put("provenance", "interview")
                .putObject("effective").put("start", "2023-01-01").put("end", "2026-03-01");
        rows.addObject().put("id", "own").put("clinicalId", "personal").put("parentId", "interview")
                .put("booleanValue", request.get("personal").textValue().equals("yes"));
        for (var relative : request.get("relatives")) {
            String id = relative.get("id").textValue(), choice = relative.get("choice").textValue();
            String parent = "family-" + id;
            rows.addObject().put("id", parent).put("clinicalId", "family").put("parentId", "interview")
                    .put("collectionPresent", !choice.equals("absent")).putObject("context")
                    .put("eventId", "event-relative-" + id).put("subjectId", "relative-" + id)
                    .put("subjectRole", "relative").put("respondent", "index").put("provenance", "interview")
                    .putObject("effective").put("at", DAYS.get(id));
            if (choice.equals("absent")) continue;
            var field = rows.addObject().put("id", id.equals("a") ? "statement" : "answer-" + id)
                    .put("clinicalId", "related").put("parentId", parent);
            if (choice.equals("withheld")) field.set("absentReason", model.requiredAt("/clinical/3/absence/reasons/0"));
            else field.put("booleanValue", choice.equals("yes"));
        }
        return sample;
    }

    private static byte[] bytes(JsonNode value) {
        return value.isTextual() ? value.textValue().getBytes(UTF_8) : compact(value);
    }

    private record Pair(String format, JsonNode definition, JsonNode manifest, String manifestPin,
                        JsonNode data, JsonNode context, String contextPin) {
        static Pair encode(String format, String pin, byte[] model, byte[] sample, byte[] execution) {
            boolean sdc = format.equals("sdc");
            var draft = AbsenceMappings.project(model, format, "extended", DATE, sdc ? "clinical-order" : "clinical");
            var definition = draft.required("native");
            var manifest = draft.required("manifest");
            var encoded = AbsenceSamples.encode(format, DATE, bytes(definition), compact(manifest), pin, sample,
                    sdc ? null : new AbsenceExecution(execution, sha256(execution)), sdc);
            return new Pair(format, definition, manifest, pin, encoded.required("native"), encoded.required("context"),
                    encoded.requiredAt("/report/contextSha256").textValue());
        }

        void verify(Pair target, ObjectNode model, ObjectNode sample, byte[] execution) {
            var source = new AbsenceTransfer.Inputs(bytes(definition), compact(manifest), manifestPin,
                    compact(data), compact(context), contextPin);
            var replay = AbsenceTransfer.transferNarrative(source, format, "extended", DATE,
                    format.equals("sdc") ? "clinical" : "clinical-order", execution, sha256(execution));
            require("review".equals(replay.at("/report/status").textValue())
                    && model.equals(replay.get("model")) && sample.equals(replay.get("sample"))
                    && Arrays.equals(bytes(target.definition), bytes(replay.get("definition")))
                    && Arrays.equals(compact(target.manifest), compact(replay.get("manifest")))
                    && Arrays.equals(compact(target.data), compact(replay.get("data")))
                    && Arrays.equals(compact(target.context), compact(replay.get("context"))), REPLAY);
        }

        void export(ObjectNode result, ObjectNode report, String definitionKey, String dataKey) {
            result.set(definitionKey, definition);
            result.set(dataKey, data);
            result.set(format + "Manifest", manifest);
            result.set(format + "Context", context);
            report.put(definitionKey + "Sha256", sha256(bytes(definition))).put(dataKey + "Sha256", sha256(compact(data)))
                    .put(format + "ManifestSha256", manifestPin).put(format + "ContextSha256", contextPin);
        }
    }

    /** Run from the repository root. No partial exports or provider diagnostics on refusal. */
    public static ObjectNode review(byte[] request) {
        var selections = choices(request);
        var model = fixture("clinical-models", MODEL);
        var execution = fixture("absence-execution", TEMPLATE);
        try {
            var sample = sample(model, selections);
            // Only a fresh capture gets a fresh binding. Preserve every other pinned header field.
            var raw = compact(execution.put("sampleSha256", ScopedManifest.definitionHash(sample)));
            var sdc = Pair.encode("sdc", SDC, compact(model), compact(sample), raw);
            var opt = Pair.encode("opt", OPT, compact(model), compact(sample), raw);
            sdc.verify(opt, model, sample, raw);
            opt.verify(sdc, model, sample, raw);

            var result = JsonIO.MAPPER.createObjectNode().put("policy", POLICY).put("status", "review")
                    .put("clinicalApproval", false);
            result.set("request", selections);
            // Canonical digests for neutral evidence. Retain native and companion byte order for replay.
            result.set("model", Authoring.sorted(model));
            result.set("sample", Authoring.sorted(sample));
            result.set("execution", execution);
            var report = result.putObject("report").put("date", DATE).put("transferPolicy", AbsenceSamples.NARRATIVE_POLICY)
                    .put("mode", "extended").put("modelFileSha256", MODEL).put("executionTemplateSha256", TEMPLATE)
                    .put("definitionSha256", execution.get("definitionSha256").textValue())
                    .put("sampleSha256", execution.get("sampleSha256").textValue()).put("executionSha256", sha256(raw))
                    .put("bidirectionalReplay", true).put("externalValidation", "not-run-in-core")
                    .put("recordValidation", "independent-check-required").put("verifiedClinicalBindings", 0)
                    .put("standaloneEquivalent", false).put("sourceReconstruction", false)
                    .put("semanticEquivalence", "not-assessed").put("behaviouralEquivalence", "not-assessed");
            sdc.export(result, report, "questionnaire", "response");
            opt.export(result, report, "opt", "composition");
            ConversionWarning.attach(report);
            return ScopedMappings.bounded(result);
        } catch (RuntimeException failed) {
            throw new IllegalArgumentException(REPLAY);
        }
    }
}
