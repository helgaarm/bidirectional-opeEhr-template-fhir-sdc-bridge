package org.openehr.bridge;

import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.StreamReadConstraints;
import com.fasterxml.jackson.core.StreamReadFeature;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.nio.ByteBuffer;
import java.time.LocalDate;
import java.util.Arrays;
import java.util.List;
import java.util.Set;

import static java.nio.charset.StandardCharsets.UTF_8;
import static org.openehr.bridge.Conversions.compact;

/** Local synthetic mapping operations. No saved state or caller-provided executable rules. */
public final class MappingWorkbench {
    private MappingWorkbench() {}

    public record Reply(byte[] result, String target, String explanation) {}
    static final String VERSION = "1.0.0";
    static final int LIMIT = 6 * 1024 * 1024;
    static final int DEFINITION = 256 * 1024;
    private static final Set<String> OPERATIONS = Set.of(
            "mapping-inspect", "mapping-observe", "mapping-plan", "mapping-run", "mapping-roundtrip");

    // The transport carries whole UTF-8 artifacts as strings. Native readers keep their own limits.
    private static final ObjectMapper READER = new ObjectMapper(JsonFactory.builder()
            .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
            .streamReadConstraints(StreamReadConstraints.builder().maxNestingDepth(32).maxNameLength(64)
                    .maxStringLength(LIMIT).maxNumberLength(32).maxTokenCount(200_000).build()).build())
            .enable(DeserializationFeature.FAIL_ON_TRAILING_TOKENS);

    static final class Refusal extends IllegalArgumentException {
        final List<String> codes;
        Refusal(List<String> codes) { this.codes = List.copyOf(codes); }
        Refusal(String code) { this(List.of(code)); }
    }

    static void require(boolean condition, String code) {
        if (!condition) throw new Refusal(code);
    }

    static ObjectNode object() { return JsonIO.MAPPER.createObjectNode(); }
    static String string(JsonNode json) { return new String(compact(json), UTF_8); }
    static String get(JsonNode json, String key) { return json.path(key).asText(); }
    static ObjectNode lock(String id, byte[] bytes) {
        return object().put("id", id).put("sha256", Bridge.sha256(bytes));
    }

    private static void unicode(JsonNode node) {
        if (node.isTextual()) require(UTF_8.newEncoder().canEncode(node.textValue()), "INVALID_UNICODE");
        if (node.isContainerNode()) node.forEach(MappingWorkbench::unicode);
    }

    static void shape(String kind, JsonNode value, String error) {
        var problems = SchemaChecks.validate(kind, value);
        if (problems.isEmpty()) return;
        if (problems.getFirst().endsWith(":unavailable")) throw new Refusal("SCHEMA_UNAVAILABLE");
        if (kind.equals("mapping-request")) {
            if (value.has("input") && !value.has("context")) throw new Refusal("CONTEXT_REQUIRED");
            for (var row : value.path("inputs"))
                if (row.has("input") && !row.has("context")) throw new Refusal("CONTEXT_REQUIRED");
        }
        throw new Refusal(error);
    }

    static JsonNode parse(byte[] bytes, String kind, String error) {
        require(bytes != null && bytes.length > 0 && bytes.length <= LIMIT, "INPUT_LIMIT");
        JsonNode json;
        try {
            var raw = UTF_8.newDecoder().decode(ByteBuffer.wrap(bytes)).toString();
            json = READER.readTree(raw);
        } catch (Exception ex) { throw new Refusal(error); }
        require(json != null && json.isObject(), error);
        unicode(json);
        shape(kind, json, error);
        return json;
    }

    private static ObjectNode result(String op) {
        var result = object().put("schemaVersion", VERSION).put("operation", op);
        var report = result.putObject("report").put("status", "review").put("clinicalApproval", false);
        report.putArray("blockers");
        ConversionWarning.attach(report);
        return result;
    }

    private static void block(ObjectNode result, List<String> codes) {
        var report = (ObjectNode) result.get("report");
        report.put("status", "blocked");
        codes.forEach(report.putArray("blockers")::add);
        result.remove(List.of("targetSha256", "targetKind", "outputs", "plan"));
    }

    /** Verify every saved field and target byte, including notices on blocked attempts. */
    public static boolean verify(String op, byte[] source, Reply saved) {
        if (saved == null || op == null || !OPERATIONS.contains(op)) return false;
        var actual = run(op, source);
        return Arrays.equals(actual.result(), saved.result()) && actual.target().equals(saved.target())
                && actual.explanation().equals(saved.explanation());
    }

    public static Reply run(String op, byte[] source) {
        if (!OPERATIONS.contains(op)) throw new IllegalArgumentException("INVALID_OPERATION");
        var result = result(op);
        String target = "";
        try {
            target = operate(op, source, result);
        } catch (Refusal ex) {
            block(result, ex.codes);
        } catch (RuntimeException ex) {
            // Parser messages, arbitrary property names, values and paths must not cross this boundary.
            block(result, List.of("INVALID_MAPPING_DOCUMENT"));
        }
        var saved = compact(result);
        String reason = null;
        if (saved.length > LIMIT || compact(object().put("result", new String(saved, UTF_8))
                .put("target", target).put("explanation", "")).length > LIMIT) reason = "OUTPUT_LIMIT";
        else {
            var errors = SchemaChecks.validate("mapping-result", result);
            if (!errors.isEmpty()) reason = errors.getFirst().endsWith(":unavailable")
                    ? "SCHEMA_UNAVAILABLE" : "MAPPING_RESULT_INVALID";
        }
        if (reason != null) {
            var refusal = result(op);
            block(refusal, List.of(reason));
            return new Reply(compact(refusal), "", "");
        }
        return new Reply(saved, target, "");
    }

    private static String operate(String op, byte[] source, ObjectNode result) {
        if ("mapping-observe".equals(op)) {
            MappingModels.observe(source, result);
            return "";
        }
        boolean inspect = op.equals("mapping-inspect");
        var request = inspect ? null : parse(source, "mapping-request", "INVALID_MAPPING_REQUEST");
        var workspace = new MappingWorkspace(inspect ? source : get(request, "workspace").getBytes(UTF_8));
        result.set("mappingRevisionLock", workspace.revisionLock);
        if (inspect) {
            workspace.inspect(result);
            return "";
        }
        try {
            require(LocalDate.parse(get(request, "date")).getYear() > 0, "INVALID_DATE");
        } catch (java.time.DateTimeException ex) { throw new Refusal("INVALID_DATE"); }
        var selected = workspace.plan(request, get(request, "routeId"), get(request, "direction"));
        result.set("planLock", selected.lock());
        if ("mapping-plan".equals(op)) {
            require(request.size() == 6, "INVALID_MAPPING_REQUEST");
            result.put("plan", selected.content());
            return "";
        }
        require(selected.content().equals(get(request, "plan")), "STALE_MAPPING_PLAN");
        boolean roundtrip = op.equals("mapping-roundtrip");
        MappingWorkspace.Plan back = null;
        if (roundtrip) {
            String paired = get(selected.route(), "pairedRouteId");
            require(!paired.isEmpty(), "ROUNDTRIP_SCOPE_MISMATCH");
            back = workspace.plan(request, paired, selected.forward() ? "reverse" : "forward");
            require(back.content().equals(get(request, "returnPlan")), "STALE_MAPPING_PLAN");
            require(get(back.route(), "pairedRouteId").equals(get(request, "routeId"))
                    && selected.pairs().equals(back.pairs()), "ROUNDTRIP_SCOPE_MISMATCH");
        } else {
            require(!request.has("returnPlan") && !request.has("returnContext"), "INVALID_MAPPING_REQUEST");
            for (var row : request.path("inputs")) require(!row.has("returnContext"), "INVALID_MAPPING_REQUEST");
        }
        return MappingExecution.run(request, selected, back, result);
    }
}
