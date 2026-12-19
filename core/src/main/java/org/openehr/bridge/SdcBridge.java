package org.openehr.bridge;

import com.fasterxml.jackson.core.JsonToken;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.cfg.JsonNodeFeature;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.io.IOException;
import java.nio.file.Path;
import java.time.LocalDate;
import java.util.*;

import static java.nio.charset.StandardCharsets.UTF_8;
import static org.openehr.bridge.Conversions.compact;

/**
 * Offline synthetic SDC operations. The public boundary is raw UTF-8 so validation can check
 * duplicate keys, number spellings and byte limits before invoking the individual adapters.
 */
public final class SdcBridge {
    public static final String VERSION = "sdc-0.1.0";
    private static final int LIMIT = 512 * 1024;
    private static final Map<String, String> ROUTES = Map.of(
            "aql", "Captured openEHR query result",
            "populate", "In-progress response from openEHR",
            "compose", "Native openEHR draft from reviewed answers",
            "expressions", "Conditional and calculated form answers",
            "observations", "Observation extraction preview",
            "statements", "MedicationStatement and Condition extraction preview");

    private SdcBridge() {}

    static String fingerprint(JsonNode value) {
        try {
            return Bridge.sha256(JsonIO.MAPPER.writer().with(JsonNodeFeature.WRITE_PROPERTIES_SORTED)
                    .writeValueAsBytes(value));
        } catch (Exception e) {
            throw new IllegalArgumentException("SDC_DIGEST");
        }
    }

    private static ObjectNode parse(byte[] input) {
        if (input == null || input.length == 0 || input.length > LIMIT) throw new IllegalArgumentException("SDC_SIZE");
        try (var parser = JsonIO.MAPPER.getFactory().createParser(input)) {
            int count = 0;
            for (var t = parser.nextToken(); t != null; t = parser.nextToken()) {
                if (++count > 50000 || t == JsonToken.VALUE_NULL) throw new IllegalArgumentException();
                if (t.isNumeric() && !parser.getText().matches("(0|[1-9][0-9]{0,11}|-[1-9][0-9]{0,9})(\\.[0-9]{1,4})?"))
                    throw new IllegalArgumentException();
            }
            return (ObjectNode)JsonIO.parseDefinition(input);
        } catch (Exception e) {
            throw new IllegalArgumentException("SDC_JSON_OR_TOKEN");
        }
    }

    // No arbitrary input path or remote resolution. The M5 loader replays the draft and
    // verifies the independent mapping pins before a response can be populated or submitted.
    private static SdcPopulation.Model load(JsonNode request) {
        String name = request.path("case").textValue();
        if (!"measurements".equals(name) && !"medicines".equals(name))
            throw new IllegalArgumentException("POPULATION_CASE");
        var folder = Path.of("examples/data", name);
        var reverse = Path.of("examples/reverse");
        boolean medicines = name.equals("medicines");
        try {
            return new SdcPopulation.Model(JsonIO.read(folder.resolve("mapping.json")),
                    JsonIO.read(medicines ? reverse.resolve("inputs/medication-intake.json") : folder.resolve("questionnaire.json")),
                    JsonIO.read(medicines ? reverse.resolve("generated-intake.json") : folder.resolve("model.json")));
        } catch (IOException e) {
            throw new IllegalArgumentException("SDC_MODEL_UNAVAILABLE");
        }
    }

    public static ObjectNode run(String op, byte[] input, String date) {
        return run(op, input, date, null);
    }

    /** Supply an exact synthetic M5 definition set without the CLI's example file selection. */
    public static ObjectNode runWithModel(String op, byte[] input, String date,
                                          byte[] mapping, byte[] questionnaire, byte[] draft) {
        if (!"populate".equals(op) && !"compose".equals(op)) throw new IllegalArgumentException("SDC_OPERATION");
        return run(op, input, date, new SdcPopulation.Model(mapping, questionnaire, draft));
    }

    private static ObjectNode run(String op, byte[] input, String date, SdcPopulation.Model supplied) {
        if (op == null || !ROUTES.containsKey(op)) throw new IllegalArgumentException("SDC_OPERATION");
        try {
            if (!LocalDate.parse(date).toString().equals(date) || date.length() != 10 || date.startsWith("0000"))
                throw new IllegalArgumentException();
        } catch (RuntimeException e) {
            throw new IllegalArgumentException("SDC_RUN_DATE");
        }
        var request = parse(input);
        String release = request.path("sdcVersion").textValue();
        if (!"4.0.0".equals(release) && !"3.0.0".equals(release)) throw new IllegalArgumentException("SDC_RELEASE");
        var output = switch (op) {
            case "aql" -> SdcAql.run(request);
            case "populate" -> SdcPopulation.populate(request, supplied == null ? load(request) : supplied, date);
            case "compose" -> SdcPopulation.compose(request, supplied == null ? load(request.path("population")) : supplied, date);
            case "expressions" -> SdcExpressions.run(request);
            case "observations" -> SdcObservations.run(request);
            case "statements" -> SdcStatements.run(request);
            default -> throw new IllegalArgumentException("SDC_OPERATION");
        };
        if (!output.path("resource").isObject() || !output.path("trace").isArray()
                || !output.path("warnings").isArray() || output.has("report"))
            throw new IllegalArgumentException("SDC_OUTPUT");
        var resource = output.get("resource");
        String type = switch (op) {
            case "compose" -> "COMPOSITION";
            case "aql" -> "candidates";
            default -> resource.required("resourceType").textValue();
        };
        String source = Bridge.sha256(input);
        String target = Bridge.sha256(compact(resource));
        String id = String.join("|", VERSION, op, date, source, target);
        var report = output.putObject("report")
                .put("id", "sdc-" + Bridge.sha256(id.getBytes(UTF_8)).substring(0,32))
                .put("operation", op).put("date", date).put("engineVersion", VERSION)
                .put("fhirVersion", "4.0.1").put("sdcVersion", release)
                .put("status", "review").put("mode", "synthetic-only")
                .put("clinicalApproval", false).put("clinicalEquivalence", "not-assessed")
                .put("independentValidation", "not-run").put("persisted", false)
                .put("sourceSha256", source).put("targetSha256", target)
                .put("target", type).put("traceEntries", output.path("trace").size());
        if (op.equals("populate") || op.equals("compose") || op.equals("aql"))
            report.put("rmVersion", "1.1.0");
        if (!op.equals("aql")) {
            var qr = type.equals("QuestionnaireResponse") ? resource : request.required("response");
            report.set("questionnaire", qr.required("questionnaire"));
        }
        if (request.has("questionnaire")) report.put("formSha256", fingerprint(request.get("questionnaire")));
        if (request.has("response")) report.put("responseSha256", fingerprint(request.get("response")));
        if (request.has("context")) report.put("contextSha256", fingerprint(request.get("context")));
        if (op.equals("compose")) report.set("templateId", output.at("/conversion/template/id"));
        if (op.equals("populate")) report.set("templateId", output.get("templateId"));
        if (op.equals("aql")) report.set("templateId", output.at("/provenance/templateId"));
        if (op.equals("populate") || op.equals("compose")) ConversionWarning.attach(report);
        if (compact(output).length > JsonIO.MAX_BYTES || compact(resource).length > LIMIT)
            throw new IllegalArgumentException("SDC_OUTPUT_LIMIT");
        return output;
    }

    /** Recompute every field, including warnings, trace and exact decimal tokens, before use. */
    public static ObjectNode verified(String op, byte[] input, String date, byte[] saved) {
        var actual = run(op, input, date);
        if (!Arrays.equals(saved, compact(actual))) throw new IllegalArgumentException("SDC_REPLAY_MISMATCH");
        return actual;
    }

    private static String review(ObjectNode result) {
        var r = result.required("report");
        String op = r.path("operation").asText();
        var text = new StringBuilder("# ").append(ROUTES.get(op)).append("\n\n");
        if (r.has("operationOutcome")) text.append("**Warning.** ").append(ConversionWarning.TEXT).append("\n\n");
        text.append("Run `").append(r.path("id").asText()).append("` on ").append(r.path("date").asText())
                .append(" using ").append(VERSION).append(", FHIR 4.0.1 and SDC ").append(r.path("sdcVersion").asText())
                .append(".\n\nSynthetic review only. No record was saved. Clinical equivalence is unassessed. ")
                .append("Independent validation runs separately.\n\n")
                .append("Input SHA-256 `").append(r.get("sourceSha256").asText()).append("`.\n\n")
                .append("Export SHA-256 `").append(r.get("targetSha256").asText()).append("`.\n\n")
                .append("The trace contains ").append(result.path("trace").size()).append(" entries.\n\n");
        if (r.has("questionnaire"))
            text.append("Questionnaire `").append(r.get("questionnaire").textValue()).append("`.\n\n");
        if (r.has("templateId"))
            text.append("Template `").append(r.get("templateId").textValue()).append("`.\n\n");
        switch (op) {
            case "populate", "compose" -> {
                text.append("## Source selection\n\n");
                for (var source : result.required("sources")) {
                    text.append("- `").append(source.get("id").textValue()).append("` was ")
                            .append(source.get("decision").textValue().replace('-', ' ')).append(" at an age of ")
                            .append(source.get("ageSeconds").asLong()).append(" seconds.\n");
                }
                if (result.get("sources").isEmpty()) text.append("No source record was supplied.\n");
                text.append("\n");
                if (op.equals("compose")) {
                    text.append("## Answer review\n\n");
                    for (var row : result.required("edits")) {
                        text.append("- `").append(row.get("scope").textValue()).append("` was ")
                                .append(row.get("action").textValue()).append(".\n");
                    }
                    text.append("\nKeep the separately supplied context to recover subject and authored time.\n\n");
                } else {
                    text.append("Confirm all supplied answers. The bridge enforces field policy on submission. ")
                            .append("An independent form renderer will need the policy separately.\n\n");
                }
            }
            case "aql" -> text.append("A local query result was checked. Population must still validate every candidate against the template.\n\n");
            case "expressions" -> text.append("Review the expression and enablement trace against the original form. Only the documented subset runs.\n\n");
            default -> text.append("This preview proposes ").append(result.at("/resource/entry").size())
                    .append(" creates. Review each reference, answer disposition and clinical assertion. Do not transmit the Bundle.\n\n");
        }
        text.append("## Review flags\n\n");
        for (var w : result.required("warnings"))
            text.append("- ").append(w.asText().replace('_',' ').toLowerCase(Locale.ROOT)).append("\n");
        return text.toString();
    }

    static byte[] command(String[] args) throws IOException {
        if (args.length != (args[0].equals("sdc") ? 4 : 5))
            throw new IllegalArgumentException("SDC_ARGUMENTS");
        byte[] source = JsonIO.read(Path.of(args[2]));
        if ("sdc".equals(args[0])) return compact(run(args[1], source, args[3]));
        var checked = verified(args[1], source, args[3], JsonIO.read(Path.of(args[4])));
        return switch (args[0]) {
            case "sdc-verify" -> "{\"replayVerified\":true,\"clinicalEquivalence\":\"not-assessed\"}".getBytes(UTF_8);
            case "sdc-explain" -> review(checked).getBytes(UTF_8);
            case "sdc-export" -> compact(checked.get("resource"));
            default -> throw new IllegalArgumentException("SDC_ARGUMENTS");
        };
    }
}
