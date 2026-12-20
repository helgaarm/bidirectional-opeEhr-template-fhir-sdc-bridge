package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.function.Consumer;

import static java.nio.charset.StandardCharsets.UTF_8;
import static org.openehr.bridge.MappingWorkbench.*;

/** Independent registration, replay, failure, occurrence and actual-target checks for the worker boundary. */
public final class MappingWorkbenchTests {
    private static int checks;
    private static void check(boolean valid) {
        if (!valid) throw new AssertionError("Mapping workbench check " + checks);
        checks++;
    }
    private static String read(String path) {
        try { return Files.readString(Path.of("examples", path)); }
        catch (Exception ex) { throw new AssertionError("Missing mapping fixture", ex); }
    }
    private static String fixture(String name) { return read("workbench-mapping/" + name + "-package.json"); }
    private static String data(String name, String file) { return read("data/" + name + "/" + file + ".json"); }
    private static String hash(String raw) { return Bridge.sha256(raw.getBytes(UTF_8)); }
    private static ObjectNode parseJson(String text) { return (ObjectNode) JsonIO.parse(text.getBytes(UTF_8)); }
    private static ObjectNode objectAt(JsonNode root, String pointer) { return (ObjectNode) root.at(pointer); }
    private static ArrayNode arrayAt(JsonNode root, String pointer) { return (ArrayNode) root.at(pointer); }

    private record Result(JsonNode json, String target) {}
    private static Result invoke(String operation, String source, String reason) {
        var reply = MappingWorkbench.run("mapping-" + operation, source.getBytes(UTF_8));
        var json = JsonIO.parse(reply.result());
        check(json.at("/report/operationOutcome").equals(ConversionWarning.outcome()));
        check(!json.at("/report/clinicalApproval").asBoolean(true));
        check(!string(json).contains("Indoor measurement") && !string(json).contains("DO_NOT_ECHO"));
        for (var receipt : json.path("receipts")) {
            var nested = parseJson(get(receipt, "report"));
            check(nested.at("/report/operationOutcome").equals(ConversionWarning.outcome()));
            check(!nested.has("resource"));
        }
        if (reason != null) {
            check("blocked".equals(json.at("/report/status").asText()));
            boolean found = false;
            for (var error : json.at("/report/blockers")) if (reason.equals(error.asText())) found = true;
            if (!found) throw new AssertionError("Expected " + reason + ", got " + json.at("/report/blockers"));
            check(!json.has("outputs") && !json.has("targetKind") && !json.has("plan") && reply.target().isEmpty());
        } else {
            if (!"review".equals(json.at("/report/status").asText()))
                throw new AssertionError("Unexpected refusal " + json.at("/report/blockers"));
            if (operation.equals("run") || operation.equals("roundtrip"))
                check(!reply.target().isEmpty() && hash(reply.target()).equals(get(json, "targetSha256")));
            else check(reply.target().isEmpty());
        }
        return new Result(json, reply.target());
    }

    private static ObjectNode request(String raw, String direction) {
        return object().put("schemaVersion", VERSION).put("date", "2026-12-18").put("mode", "synthetic-only")
                .put("workspace", raw).put("routeId", direction).put("direction", direction);
    }

    private static String plan(ObjectNode request) {
        var planned = invoke("plan", string(request), null).json();
        var plan = planned.get("plan").textValue();
        check(hash(plan).equals(planned.at("/planLock/sha256").asText()));
        check("ready".equals(parseJson(plan).at("/assessment/executionStatus").asText()));
        return plan;
    }

    private static String changed(Consumer<ObjectNode> edit) {
        var pkg = parseJson(fixture("measurements"));
        var doc = objectAt(pkg, "/documents/4");
        var revision = parseJson(get(doc, "content"));
        edit.accept(revision);
        var raw = string(revision);
        doc.put("content", raw).put("sha256", hash(raw));
        objectAt(pkg, "/revisionRef").put("sha256", hash(raw));
        return string(pkg);
    }

    private static void registrations() {
        var raw = fixture("measurements");
        var inspected = invoke("inspect", raw, null).json();
        check(inspected.at("/models/0/nodes/3/repeats").asBoolean());
        check("at0002".equals(inspected.at("/models/0/nodes/3/parentId").asText()));
        check("cm".equals(inspected.at("/models/1/nodes/1/unit").asText()));
        check("ready".equals(inspected.at("/routes/1/assessment/executionStatus").asText()));
        check(!raw.contains("Patient/") && !raw.contains("Indoor measurement"));
        var forward = changed(revision -> {
            objectAt(revision, "/routes/0").remove("pairedRouteId");
            arrayAt(revision, "/routes").remove(1);
            revision.putArray("requestedDirections").add("forward");
        });
        var active = request(forward, "forward");
        var saved = plan(active);
        check(plan(active).equals(saved));
        invoke("plan", string(request(forward, "reverse")), "DIRECTION_NOT_REGISTERED");
        invoke("run", string(request(forward, "forward").put("direction", "reverse").put("plan", saved)),
                "DIRECTION_NOT_REGISTERED");
        var changed = changed(r -> objectAt(r, "/routes/0").remove("pairedRouteId"));
        invoke("inspect", changed, "ROUNDTRIP_SCOPE_MISMATCH");
        invoke("inspect", changed(r -> objectAt(r, "/routes/1/bindings/0")
                .put("id", r.at("/routes/0/bindings/0/id").asText())), "DUPLICATE_ID");
        invoke("inspect", changed(r -> objectAt(r, "/routes/0/bindings/0/sourceEndpoints/0")
                .put("sourceLocator", "DO_NOT_ECHO")), "ENDPOINT_MISMATCH");
        invoke("inspect", raw.replace("Quantity", "DO_NOT_ECHO").replace("Measurement notes", "DO_NOT_ECHO"), "MODEL_REVISION_MISMATCH");
        var tampered = parseJson(string(inspected));
        objectAt(tampered, "/report").remove("operationOutcome");
        check(!verify("mapping-inspect", raw.getBytes(UTF_8), new Reply(Conversions.compact(tampered), "", "")));
        var duplicate = changed(r -> {
            var bindings = arrayAt(r, "/routes/0/bindings");
            bindings.add(((ObjectNode) bindings.get(0)).deepCopy().put("id", "copy"));
        });
        invoke("plan", string(request(duplicate, "forward")), "TARGET_WRITER_CONFLICT");
        plan(request(duplicate, "reverse")); // independent routes retain their own capabilities
        var unavailable = changed(r -> objectAt(r, "/routes/0/implementationRef").put("version", "9.9.9"));
        invoke("plan", string(request(unavailable, "forward")), "MAPPING_IMPLEMENTATION_UNAVAILABLE");
        var proposal = changed(r -> objectAt(r, "/routes/0/bindings/2").put("disposition", "proposed"));
        invoke("plan", string(request(proposal, "forward")), "INCOMPLETE_COVERAGE");
        var altered = changed(r -> objectAt(r, "/routes/0/contextRequirements/0").put("parameter", "authored"));
        invoke("plan", string(request(altered, "forward")), "CONTEXT_CONTRACT_MISMATCH");
        var invalid = request(raw, "forward").put("date", "2026-02-29");
        invoke("plan", string(invalid), "INVALID_DATE");
        invoke("plan", string(invalid.put("execute", "DO_NOT_ECHO")), "INVALID_MAPPING_REQUEST");
        invoke("run", "{\"input\":\"DO_NOT_ECHO\",\"input\":\"\"}", "INVALID_MAPPING_REQUEST");
        invoke("run", " ".repeat(LIMIT + 1), "INPUT_LIMIT");
        var instance = invoke("observe", data("measurements", "composition"), null).json();
        check("instance-observed".equals(instance.at("/models/0/derivation").asText()));
        check(!string(instance).contains("Synthetic recorder") && !string(instance).contains("171.20"));
        for (var node : instance.at("/models/0/nodes"))
            check(!node.has("required") && !node.has("repeats") && !node.has("unit"));
        invoke("observe", data("measurements", "response"), "INSTANCE_READER_UNAVAILABLE");
        for (var content : List.of(data("measurements", "context"), data("measurements", "response"),
                data("measurements", "composition"), read("clinical-samples/family-history.json"))) {
            var attack = parseJson(changed(r -> arrayAt(r, "/models/1/dependencyRefs")
                    .addObject().put("id", "extra").put("sha256", hash(content))));
            arrayAt(attack, "/documents").addObject().put("id", "extra").put("mediaType", "application/json")
                    .put("sha256", hash(content)).put("content", content);
            invoke("inspect", string(attack), "INSTANCE_IN_PACKAGE");
        }
    }

    private static void trials(String name) {
        var raw = fixture(name);
        var f = request(raw, "forward");
        var r = request(raw, "reverse");
        var forward = plan(f);
        var reverse = plan(r);
        String context = data(name, "context");
        for (var direction : List.of("forward", "reverse")) {
            boolean fromComposition = direction.equals("forward");
            var input = data(name, fromComposition ? "composition" : "response");
            var request = request(raw, direction).put("plan", fromComposition ? forward : reverse)
                    .put("input", input).put("context", context);
            var outbound = invoke("run", string(request), null);
            if (fromComposition) check(outbound.target().equals(data(name, "returned")));
            check("native".equals(get(outbound.json(), "targetKind")));
            check(hash(input).equals(outbound.json().at("/receipts/0/inputLocks/0/sha256").asText()));
            check(hash(context).equals(outbound.json().at("/receipts/0/contextLock/sha256").asText()));
            var trial = request.deepCopy().put("returnPlan", fromComposition ? reverse : forward)
                    .put("returnContext", context);
            var roundtrip = invoke("roundtrip", string(trial), null);
            check("passed".equals(roundtrip.json().at("/comparison/status").asText()));
            check(roundtrip.json().at("/receipts/0/outputs/0/sha256")
                    .equals(roundtrip.json().at("/receipts/1/inputLocks/0/sha256")));
            check(MappingExecution.matches(input.getBytes(UTF_8), roundtrip.target().getBytes(UTF_8)));
            check(!MappingExecution.matches(input.getBytes(UTF_8),
                    input.replace("171.20", "171.2").replace("false", "true").getBytes(UTF_8)));
            if (name.equals("measurements")) {
                var edited = trial.deepCopy().put("input", input.replace("Indoor measurement", "Synthetic edited answer"));
                check(invoke("roundtrip", string(edited), null).target().contains("Synthetic edited answer"));
                var failed = invoke("roundtrip", string(trial.put("returnContext", "{}")), "CONTEXT_REQUIRED");
                check("review".equals(failed.json().at("/receipts/0/status").asText()));
                check("blocked".equals(failed.json().at("/receipts/1/status").asText()));
                check("failed".equals(failed.json().at("/comparison/status").asText()));
                check(string(failed.json().at("/report/blockers")).contains("composerName"));
                invoke("run", string(request.deepCopy().put("date", "2026-12-19")), "STALE_MAPPING_PLAN");
                invoke("run", string(request.deepCopy().put("plan", get(request, "plan") + " ")), "STALE_MAPPING_PLAN");
                if (!fromComposition) invoke("run", string(request.deepCopy().put("input",
                        input.replace("completed", "in-progress"))), "QR_CONTEXT");
            }
        }
    }

    private static void batches() {
        var raw = fixture("batch");
        var request = request(raw, "forward");
        request.put("plan", plan(request));
        var rows = request.putArray("inputs");
        for (var event : List.of("one", "two")) for (var name : List.of("measurements", "medicines"))
            rows.addObject().put("eventId", event).put("inputId", event + "-" + name)
                    .put("alias", name.equals("measurements") ? "tp" : "tp2")
                    .put("input", data(name, "composition")).put("context", data(name, "context"));
        var batch = invoke("run", string(request), null);
        var outputs = parseJson(batch.target()).path("outputs");
        check(outputs.size() == 4 && outputs.at("/0/content").equals(outputs.at("/2/content")));
        check(!outputs.at("/0/outputId").equals(outputs.at("/2/outputId")));
        for (int i = 0; i < 4; i++) {
            check(outputs.get(i).get("outputId").equals(batch.json().at("/outputs/" + i + "/outputId")));
            check(hash(get(outputs.get(i), "content")).equals(batch.json().at("/outputs/" + i + "/sha256").asText()));
        }
        var modified = new Reply(Conversions.compact(batch.json()), batch.target().replace("171.20", "173.20"), "");
        check(!verify("mapping-run", Conversions.compact(request), modified));
        var invalid = request.deepCopy();
        objectAt(invalid, "/inputs/3").put("input", "{\"_type\":\"DO_NOT_ECHO\"}");
        invoke("run", string(invalid), "COMPOSITION_SHAPE");
        objectAt(invalid, "/inputs/3").put("eventId", "one");
        invoke("run", string(invalid), "ASSEMBLY_AMBIGUOUS");
        objectAt(request, "/inputs/1").put("context", data("medicines", "context")
                .replace("Patient/synthetic-1", "Patient/DO_NOT_ECHO"));
        invoke("run", string(request), "ASSEMBLY_AMBIGUOUS");
        request.putArray("inputs").add(rows.get(0));
        invoke("run", string(request), "ASSEMBLY_AMBIGUOUS");
    }

    public static void main(String[] args) {
        registrations();
        trials("measurements");
        trials("medicines");
        batches();
        System.out.println("Mapping workbench checks: " + checks);
    }
}
