package org.openehr.bridge;

import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.StreamReadConstraints;
import com.fasterxml.jackson.core.StreamReadFeature;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.InputStream;
import java.io.PrintStream;
import java.nio.ByteBuffer;
import java.util.ArrayList;
import java.util.Set;

import static java.nio.charset.StandardCharsets.UTF_8;
import static org.openehr.bridge.Conversions.compact;

/** One local synthetic request per process. Embedded documents stay raw until their core reader. */
public final class Workbench {
    private Workbench() {}

    static final int LIMIT = 6 * 1024 * 1024;
    private static final int DEFINITION = 256 * 1024;
    private static final String INVALID = "WORKBENCH_INVALID_REQUEST";
    // Only the outer command needs long strings. Do not relax the core document reader.
    private static final ObjectMapper COMMAND = commandMapper(JsonIO.MAX_BYTES);
    private static final ObjectMapper MAPPING_COMMAND = commandMapper(LIMIT);

    private static ObjectMapper commandMapper(int stringLimit) {
        return new ObjectMapper(JsonFactory.builder()
            .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
            .streamReadConstraints(StreamReadConstraints.builder().maxNestingDepth(2).maxTokenCount(32)
                    .maxNameLength(16).maxNumberLength(16).maxStringLength(stringLimit).build())
            .build()).enable(DeserializationFeature.FAIL_ON_TRAILING_TOKENS);
    }

    private static boolean mappingOperation(String op) {
        return Set.of("mapping-inspect", "mapping-plan", "mapping-run", "mapping-roundtrip", "mapping-observe").contains(op);
    }

    public static void main(String[] args) {
        int status = process(args, System.in, System.out);
        if (status != 0) System.exit(status);
    }

    static int process(String[] args, InputStream in, PrintStream out) {
        try {
            require(args.length == 0, INVALID);
            byte[] bytes = in.readNBytes(LIMIT + 1);
            require(bytes.length <= LIMIT, "INPUT_LIMIT");
            String text = UTF_8.newDecoder().decode(ByteBuffer.wrap(bytes)).toString();
            JsonNode request = MAPPING_COMMAND.readTree(text);
            String op = option(request, "op");
            // Keep the existing string and document limits for every legacy operation.
            if (!mappingOperation(op)) request = COMMAND.readTree(text);
            byte[] response = switch (op) {
                case "mapping-inspect", "mapping-plan", "mapping-run", "mapping-roundtrip", "mapping-observe" -> mapping(request, op);
                case "inspect", "convert" -> definition(request, op.equals("inspect"));
                case "discover", "review", "suggest" -> semantic(request, op);
                case "expressions" -> expressions(request);
                case "family" -> {
                    fields(request, "op", "source");
                    var choices = document(request.path("source"), FamilyInterview.MAX_BYTES);
                    yield reply(compact(FamilyInterview.review(choices)), "", "");
                }
                case "helsenorge" -> helsenorge(request);
                default -> throw new IllegalArgumentException("INVALID_OPERATION");
            };
            require(response.length <= LIMIT, "OUTPUT_LIMIT");
            out.writeBytes(response);
            return 0;
        } catch (Exception | StackOverflowError error) {
            out.writeBytes(compact(JsonIO.MAPPER.createObjectNode().put("error", reason(error))));
            return 3;
        }
    }

    private static byte[] mapping(JsonNode command, String op) {
        fields(command, "op", "source");
        var output = MappingWorkbench.run(op, document(command.path("source"), LIMIT));
        require(output.result().length <= LIMIT, "OUTPUT_LIMIT");
        return compact(JsonIO.MAPPER.createObjectNode().put("result", new String(output.result(), UTF_8))
                .put("target", output.target()).put("explanation", output.explanation()));
    }

    private static byte[] definition(JsonNode command, boolean inspect) {
        if (inspect) fields(command, "op", "format", "source", "release");
        else fields(command, "op", "format", "source", "release", "mode", "date");
        boolean wt = switch (option(command, "format")) {
            case "wt" -> true;
            case "fhir" -> false;
            default -> throw new IllegalArgumentException("INVALID_FORMAT");
        };
        String version = option(command, "release");
        FhirRelease release = "4.0.1".equals(version) ? FhirRelease.R4 : FhirRelease.select(version);
        require(!wt || release == FhirRelease.R4, "INVALID_RELEASE");
        byte[] source = document(command.path("source"), DEFINITION);
        if (inspect) {
            JsonNode result = wt ? Conversions.inspect(source)
                    : JsonIO.MAPPER.valueToTree(FhirR4Importer.importQuestionnaire(source, release));
            return reply(compact(result), "", "");
        }

        String mode = option(command, "mode"), date = option(command, "date");
        var result = wt ? Conversions.convert(source, mode, date)
                : ReverseConversions.convert(source, mode, date, release);
        byte[] saved = compact(result);
        // Both explain methods first replay the envelope, including strict and other blocked reports.
        String explanation = wt ? Conversions.explain(source, saved)
                : ReverseConversions.explain(source, saved, release);
        String target = "";
        if ("review".equals(result.at("/report/status").textValue())) {
            target = wt ? new String(compact(result.required("questionnaire")), UTF_8)
                    : ReverseConversions.exportOpt(source, saved, release);
        }
        return reply(saved, target, explanation);
    }

    private static byte[] semantic(JsonNode command, String op) {
        boolean review = op.equals("review");
        if (review) fields(command, "op", "source", "catalog", "conceptMap", "templates", "decisions", "pin");
        else fields(command, "op", "source", "catalog", "conceptMap", "templates");
        byte[] source = document(command.path("source"), DEFINITION);
        byte[] catalog = document(command.path("catalog"), JsonIO.MAX_BYTES);
        byte[] map = command.has("conceptMap") ? document(command.get("conceptMap"), DEFINITION) : null;
        var files = command.path("templates");
        require(files.isArray() && !files.isEmpty() && files.size() <= 8, "TEMPLATE_COUNT");
        var templates = new ArrayList<byte[]>();
        for (var file : files) templates.add(document(file, DEFINITION));
        if (review) {
            byte[] decisions = document(command.path("decisions"), JsonIO.MAX_BYTES);
            String pin = option(command, "pin");
            require(pin.matches("[0-9a-f]{64}"), "UNTRUSTED_REVIEW");
            // Rebuild discovery from the input snapshots. Never derive the independent pin here.
            var receipt = SemanticBridge.review(source, catalog, map, templates, decisions, pin);
            String target = "verified".equals(receipt.path("status").textValue())
                    ? new String(compact(receipt.required("mapping")), UTF_8) : "";
            return reply(compact(receipt), target, "");
        }
        var discovery = SemanticBridge.discover(source, catalog, map, templates);
        var result = op.equals("suggest") ? SemanticAdvice.consult(discovery, SemanticAdvice::synthetic) : discovery;
        return reply(compact(result), "", "");
    }

    private static byte[] expressions(JsonNode command) {
        fields(command, "op", "source", "date");
        byte[] source = document(command.path("source"), 512 * 1024);
        String date = option(command, "date");
        byte[] saved = compact(SdcBridge.run("expressions", source, date));
        var checked = SdcBridge.verified("expressions", source, date, saved);
        return reply(saved, new String(compact(checked.required("resource")), UTF_8), "");
    }

    private static byte[] helsenorge(JsonNode command) {
        fields(command, "op", "action", "release", "mode", "date", "source", "mapping", "language", "response", "reExport");
        String action = option(command, "action");
        var request = new Helsenorge.Request(action, option(command, "release"), option(command, "mode"),
                option(command, "date"), document(command.path("source"), action.equals("task") ? JsonIO.MAX_BYTES : DEFINITION),
                command.has("mapping") ? document(command.get("mapping"), DEFINITION) : null,
                command.has("language") ? option(command, "language") : null,
                command.has("response") ? document(command.get("response"), DEFINITION) : null,
                command.has("reExport") ? document(command.get("reExport"), DEFINITION) : null);
        var report = Helsenorge.run(request);
        byte[] saved = compact(report);
        return reply(saved, report.has("questionnaire") ? new String(Helsenorge.export(request, saved), UTF_8) : "",
                Helsenorge.explain(request, saved));
    }

    private static byte[] reply(byte[] result, String target, String explanation) {
        require(result.length <= JsonIO.MAX_BYTES, "OUTPUT_LIMIT");
        return compact(JsonIO.MAPPER.createObjectNode().put("result", new String(result, UTF_8))
                .put("target", target).put("explanation", explanation));
    }

    private static void fields(JsonNode command, String... names) {
        var allowed = Set.of(names);
        for (var field : command.properties()) require(allowed.contains(field.getKey()), INVALID);
    }

    private static String option(JsonNode command, String name) {
        var value = command.path(name);
        require(value.isTextual() && value.textValue().length() <= 64, INVALID);
        return value.textValue();
    }

    private static byte[] document(JsonNode value, int max) {
        require(value.isTextual() && UTF_8.newEncoder().canEncode(value.textValue()), INVALID);
        byte[] bytes = value.textValue().getBytes(UTF_8);
        require(bytes.length > 0 && bytes.length <= max, "INPUT_LIMIT");
        return bytes;
    }

    private static void require(boolean valid, String code) {
        if (!valid) throw new IllegalArgumentException(code);
    }

    // Never forward parser diagnostics, rejected field names, values or arbitrary exception messages.
    private static String reason(Throwable error) {
        if (!(error instanceof IllegalArgumentException) || error.getMessage() == null) return INVALID;
        String code = error.getMessage();
        return switch (code) {
            case "invalid-json", "integer-token-required", "decimal-limit" -> "INVALID_JSON";
            case "invalid-web-template" -> "INVALID_WEB_TEMPLATE";
            case "invalid-questionnaire", "invalid-answer", "invalid-answer-constraint" -> "INVALID_QUESTIONNAIRE";
            case "invalid-concept-map" -> "INVALID_CONCEPT_MAP";
            case "unsupported-fhir-release" -> "INVALID_RELEASE";
            case "mode" -> "INVALID_MODE";
            case "date", "SDC_RUN_DATE" -> "INVALID_DATE";
            case "HN_REQUEST", "HN_DATE", "HN_SIZE", "HN_LIMIT", "HN_POLICY_LOCK", "HN_EXPORT_REFUSED", "HN_REPLAY",
                    "INTERVIEW_REQUEST", "INTERVIEW_FIXTURE", "INTERVIEW_REPLAY",
                    "INVALID_RELEASE", "INVALID_FORMAT", "INVALID_OPERATION", "INPUT_LIMIT", "OUTPUT_LIMIT",
                    "INVALID_CATALOG", "INACTIVE_CATALOG", "UNSAFE_IDENTIFIER", "UNKNOWN_CATALOG_PATH",
                    "TEMPLATE_COUNT", "DUPLICATE_TEMPLATE", "TEMPLATE_LOCK_MISMATCH", "TEMPLATE_ID_MISMATCH",
                    "CANDIDATE_LIMIT", "DISCOVERY_LIMIT", "UNTRUSTED_REVIEW", "STALE_REVIEW", "INVALID_REVIEW",
                    "INVALID_REVIEW_DATE", "INVALID_REVIEW_TEXT", "DUPLICATE_DECISION", "INCOMPLETE_REVIEW",
                    "INELIGIBLE_OR_UNKNOWN_CANDIDATE", "SDC_JSON_OR_TOKEN", "SDC_RELEASE", "SDC_LAUNCH_CONTEXT",
                    "SDC_EXPRESSION_PHASE", "SDC_EXPRESSION_SHAPE", "SDC_EXPRESSION_TYPE", "SDC_EXPRESSION_VERSION",
                    "SDC_EXPRESSION_SYNTAX", "SDC_EXPRESSION_CYCLE", "SDC_EXPRESSION_LANGUAGE", "SDC_EXPRESSION_LIMIT",
                    "SDC_EXPRESSION_CONFLICT", "SDC_EXPRESSION_REFERENCE", "SDC_EXPRESSION_QUESTIONNAIRE",
                    "SDC_EXPRESSION_RESPONSE", "SDC_EXPRESSION_ITEM", "SDC_EXPRESSION_LINK", "SDC_EXPRESSION_EXTENSION",
                    "SDC_INTEGER_RANGE", "SDC_VARIABLE_SCOPE", "SDC_CALCULATED_OWNERSHIP", "SDC_CALCULATED_CONFLICT",
                    "SDC_DISABLED_ANSWER", "SDC_RESPONSE_ORDER", "SDC_RESPONSE_TEXT", "SDC_ENABLE_OPERATOR" -> code;
            default -> INVALID;
        };
    }
}
