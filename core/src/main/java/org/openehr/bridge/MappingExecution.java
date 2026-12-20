package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.util.*;

import static java.nio.charset.StandardCharsets.UTF_8;
import static org.openehr.bridge.Conversions.compact;
import static org.openehr.bridge.MappingWorkbench.*;
import static org.openehr.bridge.MappingWorkspace.Plan;

/** Atomic, ordered batch of the existing synthetic adapters. Nothing is joined by timestamp or list position. */
final class MappingExecution {
    private MappingExecution() {}
    private static final String ASSEMBLY = "ASSEMBLY_AMBIGUOUS";
    private static final String MISMATCH = "ROUNDTRIP_SCOPE_MISMATCH";

    private record Input(String id, String event, String alias, byte[] bytes, byte[] context, byte[] back) {}
    private record Output(ObjectNode lock, byte[] bytes) {}
    private record Group(String subject, String startTime, Set<String> aliases) {}

    private static byte[] bytes(JsonNode json, String key) { return get(json, key).getBytes(UTF_8); }

    static String run(JsonNode request, Plan first, Plan back, ObjectNode result) {
        var rows = new ArrayList<Input>();
        if (request.has("inputs")) {
            require(first.pairs().size() > 1, ASSEMBLY);
            for (var row : request.get("inputs"))
                rows.add(new Input(get(row, "inputId"), get(row, "eventId"), get(row, "alias"),
                        bytes(row, "input"), bytes(row, "context"), bytes(row, "returnContext")));
        } else {
            require(first.pairs().size() == 1, ASSEMBLY);
            require(request.has("input"), "INSTANCE_REQUIRED");
            // 'single' denotes the one unjoined transport row. It is never written as a clinical event ID.
            rows.add(new Input("input", "single", first.route().at("/sourceAliases/0").asText(),
                    bytes(request, "input"), bytes(request, "context"), bytes(request, "returnContext")));
        }
        String date = get(request, "date");
        var receipts = result.putArray("receipts");
        var outputs = new ArrayList<Output>();
        ObjectNode comparison = null;
        if (back != null) {
            comparison = result.putObject("comparison").put("status", "not-run")
                    .put("scope", get(first.route(), "id") + " → " + get(back.route(), "id")
                            + ", all admitted fields and separately supplied context");
            comparison.putArray("checks");
        }
        if (request.has("inputs")) checkGroups(rows, first);
        int receiptBytes = 0;
        for (var row : rows) {
            outputs.add(convert(first, row, date, receipts));
            receiptBytes += compact(receipts.get(receipts.size() - 1)).length;
            require(receiptBytes <= LIMIT, "OUTPUT_LIMIT");
        }
        if (back != null) {
            comparison.put("status", "failed");
            var returned = new ArrayList<Output>();
            for (int i = 0; i < rows.size(); i++) {
                var row = rows.get(i);
                var produced = outputs.get(i);
                // Never read the source or a receipt to fill an answer in the reverse instance.
                var other = new Input(get(produced.lock(), "outputId"), row.event(), get(produced.lock(), "alias"),
                        produced.bytes(), row.back(), null);
                var actual = convert(back, other, date, receipts);
                receiptBytes += compact(receipts.get(receipts.size() - 1)).length;
                require(receiptBytes <= LIMIT, "OUTPUT_LIMIT");
                require(JsonIO.parse(row.context()).equals(JsonIO.parse(row.back()))
                        && matches(row.bytes(), actual.bytes()), MISMATCH);
                returned.add(actual);
            }
            comparison.put("status", "passed");
            comparison.putArray("checks").add("context-and-timestamps").add("code-system-and-unit")
                    .add("decimal-value-and-scale").add("parent-occurrences-and-order")
                    .add("all-answers-and-omissions").add("matching-qr-item-text-excluded");
            outputs = returned;
        }
        return export(result, outputs);
    }

    private static void checkGroups(List<Input> rows, Plan plan) {
        var ids = new HashSet<String>();
        var groups = new HashMap<String,Group>();
        for (var row : rows) {
            plan.pair(row.alias());
            require(ids.add(row.id()), ASSEMBLY);
            var context = context(row.context());
            String subject = get(context, "subject"), time = get(context, "startTime");
            var group = groups.computeIfAbsent(row.event(), key -> new Group(subject, time, new HashSet<>()));
            require(group.subject().equals(subject) && group.startTime().equals(time)
                    && group.aliases().add(row.alias()), ASSEMBLY);
        }
        for (var group : groups.values()) require(group.aliases().size() == plan.pairs().size(), ASSEMBLY);
    }

    private static JsonNode context(byte[] bytes) {
        require(bytes.length > 0, "CONTEXT_REQUIRED");
        require(bytes.length <= 4096, "EXECUTION_CONTEXT_REFUSED");
        JsonNode context;
        try { context = JsonIO.parse(bytes); }
        catch (RuntimeException ex) { throw new Refusal("EXECUTION_CONTEXT_REFUSED"); }
        var missing = new ArrayList<String>();
        for (String key : MappingWorkspace.CONTEXT)
            if (!context.hasNonNull(key) || get(context, key).isBlank()) missing.add("CONTEXT_REQUIRED_" + key);
        if (!missing.isEmpty()) {
            missing.addFirst("CONTEXT_REQUIRED");
            throw new Refusal(missing);
        }
        return context;
    }

    private static Output convert(Plan plan, Input input, String date, ArrayNode receipts) {
        var pair = plan.pair(input.alias());
        String from = plan.forward() ? "composition" : "response";
        var receipt = receipts.addObject().put("direction", get(plan.route(), "direction"));
        receipt.set("planLock", plan.lock());
        receipt.putArray("inputLocks").add(lock(input.id(), input.bytes()));
        receipt.set("contextLock", lock("context", input.context()));
        receipt.putArray("trace").add(input.event()).add(input.alias()).add(input.id());
        String key = Bridge.sha256(compact(receipt)).substring(0, 32);
        receipt.put("id", "run-" + key);
        var locks = receipt.putArray("outputs");
        try {
            context(input.context());
            var adapter = new ClinicalData(pair.mapping(), pair.questionnaire(), pair.companion(), input.context());
            var nativeResult = adapter.convert(from, input.bytes(), date);
            require(adapter.verify(from, input.bytes(), date, compact(nativeResult)), "MAPPING_REPLAY_FAILED");
            // Receipts can survive a later failure. Keep native bytes exclusively in the atomic target.
            var bytes = compact(nativeResult.remove("resource"));
            String sha = Bridge.sha256(bytes);
            require(sha.equals(nativeResult.at("/report/target/sha256").textValue()), "TARGET_REVISION_MISMATCH");
            var lock = locks.addObject().put("outputId", "output-" + key)
                    .put("alias", pair.target(plan.forward())).put("eventId", input.event()).put("inputId", input.id())
                    .put("format", plan.forward() ? "response" : "composition").put("sha256", sha);
            receipt.put("status", "review").put("report", string(nativeResult));
            return new Output(lock, bytes);
        } catch (RuntimeException ex) {
            var failure = ex instanceof Refusal refused ? refused : new Refusal(diagnostic(ex));
            var blocked = object().put("schemaVersion", "0.1.0");
            var report = blocked.putObject("report").put("status", "blocked").put("clinicalApproval", false)
                    .put("date", date).put("mode", "synthetic-only").put("engineVersion", ClinicalData.VERSION);
            ConversionWarning.attach(report);
            failure.codes.forEach(report.putArray("blockers")::add);
            blocked.putArray("trace");
            receipt.put("status", "blocked").put("report", string(blocked));
            throw failure;
        }
    }

    private static String diagnostic(RuntimeException error) {
        String code = error.getMessage();
        if (!(error instanceof IllegalArgumentException) || code == null) return "CLINICAL_DATA_REFUSED";
        // Only accept diagnostic families emitted by the native readers, never parser text or paths.
        return code.matches("(QR|COMPOSITION|ANSWER|INVALID|REQUIRED|UNMAPPED|EMPTY|BOOLEAN|COUNT|TEXT|QUANTITY|HEIGHT|"
                + "EXECUTION|MAPPING|UNSUPPORTED|INSTANCE|RESULT)_[A-Z0-9_]{1,64}") ? code : "CLINICAL_DATA_REFUSED";
    }

    static boolean matches(byte[] original, byte[] returned) {
        var left = JsonIO.parseDefinition(original);
        var right = JsonIO.parseDefinition(returned);
        if ("QuestionnaireResponse".equals(get(left, "resourceType"))) {
            // ResponseData already checked any optional presentation text against the exact definition.
            removeLabels(left);
        }
        return left.equals((a, b) -> a.isNumber() && b.isNumber()
                ? a.decimalValue().equals(b.decimalValue()) ? 0 : 1
                : a.equals(b) ? 0 : 1, right);
    }

    private static void removeLabels(JsonNode node) {
        for (var item : node.path("item")) {
            ((ObjectNode) item).remove("text");
            removeLabels(item);
        }
    }

    private static String export(ObjectNode result, List<Output> outputs) {
        var locks = result.putArray("outputs");
        var ids = new HashSet<String>();
        var pkg = object().put("schemaVersion", VERSION).put("kind", "workbench-mapping-target");
        var entries = pkg.putArray("outputs");
        for (var output : outputs) {
            require(ids.add(get(output.lock(), "outputId")), ASSEMBLY);
            locks.add(output.lock());
            var entry = output.lock().deepCopy();
            entry.remove(List.of("eventId", "inputId"));
            entries.add(entry.put("content", new String(output.bytes(), UTF_8)));
        }
        boolean single = outputs.size() == 1;
        if (!single) require(Bridge.validate("mapping-target", pkg).isEmpty(), "MAPPING_TARGET_INVALID");
        var bytes = single ? outputs.getFirst().bytes() : compact(pkg);
        require(bytes.length <= LIMIT, "OUTPUT_LIMIT");
        result.put("targetKind", single ? "native" : "mapping-package").put("targetSha256", Bridge.sha256(bytes));
        return new String(bytes, UTF_8);
    }
}
