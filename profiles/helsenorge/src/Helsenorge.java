package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.io.IOException;
import java.nio.file.Path;
import java.time.LocalDate;
import java.util.Set;

import static org.openehr.bridge.Bridge.sha256;
import static org.openehr.bridge.Conversions.compact;
import static org.openehr.bridge.JsonIO.MAPPER;

/**
 * Optional, offline review over explicit R4 inputs. The generic converters have no
 * dependency on this package. A report never grants permission to deliver a resource.
 */
public final class Helsenorge {
    private Helsenorge() {}

    public static final String ENGINE = "helsenorge-review-1.1.0";
    static final int LIMIT = 256 * 1024;
    private static final Path PROFILE = Path.of("profiles/helsenorge");
    private static final String POLICY = "b8cf83e72c85e66e5754545fce32417d1c89ec3c7637aad9b83c5c17b240904d";

    public record Request(String action, String release, String mode, String date, byte[] source,
                          byte[] mapping, String language, byte[] response, byte[] reExport) {
        public Request(String action, String release, String mode, String date, byte[] source,
                       byte[] mapping, String language, byte[] response) {
            this(action, release, mode, date, source, mapping, language, response, null);
        }
        public Request {
            boolean prepare = "project".equals(action) || "localize".equals(action);
            if (action == null || !Set.of("project", "localize", "inspect", "response", "task", "authoring").contains(action)
                    || !"4.0.1".equals(release) || !("extended".equals(mode) || "strict".equals(mode))
                    || prepare != (mapping != null) || prepare != (language != null)
                    || language != null && !HelsenorgeForms.language(language)
                    || "response".equals(action) != (response != null)
                    || "authoring".equals(action) != (reExport != null)
                    || date == null || !date.matches("[0-9]{4}-[0-9]{2}-[0-9]{2}"))
                throw new IllegalArgumentException("HN_REQUEST");
            try {
                if (LocalDate.parse(date).getYear() < 1) throw new IllegalArgumentException("HN_DATE");
            } catch (java.time.DateTimeException error) {
                throw new IllegalArgumentException("HN_DATE");
            }
            source = snapshot(source, "task".equals(action) ? JsonIO.MAX_BYTES : LIMIT);
            if (mapping != null) mapping = snapshot(mapping, LIMIT);
            if (response != null) response = snapshot(response, LIMIT);
            if (reExport != null) reExport = snapshot(reExport, LIMIT);
        }
        private static byte[] snapshot(byte[] data, int limit) {
            if (data == null || data.length == 0 || data.length > limit) throw new IllegalArgumentException("HN_SIZE");
            return data.clone();
        }
        public byte[] source() { return source.clone(); }
        public byte[] mapping() { return mapping == null ? null : mapping.clone(); }
        public byte[] response() { return response == null ? null : response.clone(); }
        public byte[] reExport() { return reExport == null ? null : reExport.clone(); }
    }

    private static ObjectNode policy() {
        try {
            byte[] policy = JsonIO.read(PROFILE.resolve("policy.json"));
            byte[] lock = JsonIO.read(PROFILE.resolve("packages.lock.json"));
            var result = (ObjectNode) JsonIO.parse(policy);
            if (POLICY.equals(sha256(policy)) && sha256(lock).equals(result.path("packagesSha256").asText()))
                return result.put("sha256", POLICY);
        } catch (IOException | RuntimeException ignored) {
            // Do not expose filesystem or parsing details.
        }
        throw new IllegalArgumentException("HN_POLICY_LOCK");
    }

    static final class Review {
        final ObjectNode result = MAPPER.createObjectNode();
        private final ArrayNode issues = result.putArray("issues");
        private boolean blocked;

        void warn(String document, String pointer, String code) { add(document, pointer, code, false); }
        void error(String document, String pointer, String code) { add(document, pointer, code, true); }
        boolean blocked() { return blocked; }
        void add(String document, String pointer, String code, boolean failure) {
            if (issues.size() >= 1024) throw new IllegalArgumentException("HN_LIMIT");
            issues.addObject().put("document", document).put("pointer", pointer)
                    .put("severity", failure ? "error" : "warning").put("code", code);
            blocked |= failure;
        }
        void include(String key, String document, ObjectNode findings) {
            for (var issue : findings.required("issues"))
                add(issue.path("document").asText(document), issue.required("pointer").asText(),
                        issue.required("code").asText(), "error".equals(issue.required("severity").asText()));
            blocked |= "blocked".equals(findings.required("status").asText());
            result.set(key, findings);
        }
    }

    public static ObjectNode run(Request request) {
        if (request == null) throw new IllegalArgumentException("HN_REQUEST");
        var check = new Review();
        var report = check.result;
        report.put("engineVersion", ENGINE).put("action", request.action).put("release", request.release)
                .put("mode", request.mode).put("date", request.date).put("sourceSha256", sha256(request.source))
                .put("productionReady", false).put("profileAsserted", false)
                .put("clinicalEquivalence", "not-assessed").put("independentValidation", "not-run");
        report.set("policy", policy());
        if (request.mapping != null) report.put("mappingSha256", sha256(request.mapping));
        if (request.response != null) report.put("responseSha256", sha256(request.response));
        if (request.reExport != null) report.put("reExportSha256", sha256(request.reExport));
        if (request.language != null) report.put("requestedLanguage", request.language);
        report.put("id", "hn-" + sha256(compact(report)));
        try {
            switch (request.action) {
                case "authoring" -> HelsenorgeAuthoring.compare(request.source, request.reExport, check);
                case "task" -> check.include("task", "source", HelsenorgeTasks.inspect(JsonIO.parseDefinition(request.source)));
                case "inspect", "response" -> {
                    var q = JsonIO.parseDefinition(request.source);
                    HelsenorgeForms.inspect(q, request.source, check);
                    if (request.response != null && !check.blocked()) {
                        var qr = JsonIO.parseDefinition(request.response);
                        check.include("responseCheck", "response", HelsenorgeResponse.inspect(q, qr));
                    } else if (request.response != null) {
                        check.error("response", "", "QR_CHECK_WITHHELD_FOR_FORM");
                    }
                }
                case "project", "localize" -> prepare(request, check);
                default -> throw new IllegalArgumentException("HN_REQUEST");
            }
        } catch (IllegalArgumentException exception) {
            String code = "HN_LIMIT".equals(exception.getMessage()) ? "HN_LIMIT" : "HN_INPUT_REFUSED";
            // Oversized evidence cannot be returned as an apparently complete report.
            if (code.equals("HN_LIMIT")) throw new IllegalArgumentException(code);
            check.error("request", "", code);
        }
        if (check.blocked()) {
            report.remove("questionnaire");
            report.remove("targetSha256");
        }
        report.put("status", check.blocked() ? "blocked" : "review");
        if ("project".equals(request.action)) ConversionWarning.attach(report);
        if (compact(report).length > JsonIO.MAX_BYTES) throw new IllegalArgumentException("HN_LIMIT");
        return report;
    }

    private static void prepare(Request request, Review check) {
        var report = check.result;
        byte[] base = request.source;
        boolean project = "project".equals(request.action);
        if (project) {
            var converted = Conversions.convert(request.source, request.mode, request.date);
            var upstream = converted.required("report");
            report.set("projection", upstream);
            report.set("openEhrManifest", converted.required("manifest"));
            for (var loss : upstream.path("losses"))
                check.warn(loss.path("document").asText(), loss.path("pointer").asText(), loss.path("code").asText());
            if (!converted.has("questionnaire")) {
                check.error("projection", "", "HN_BASE_PROJECTION_BLOCKED");
                return;
            }
            if (upstream.at("/coverage/structural/metadataOnly").asInt(-1) != 0) {
                check.error("projection", "/coverage/structural", "HN_INCOMPLETE_PROJECTION");
                return;
            }
            base = compact(converted.required("questionnaire"));
        }
        if ("strict".equals(request.mode)) {
            check.error("policy", "", "HN_STRICT_TARGET_UNVERIFIED");
            return;
        }
        if (base.length > LIMIT) throw new IllegalArgumentException("HN_LIMIT");
        report.put("baseQuestionnaireSha256", sha256(base));
        var original = JsonIO.parseDefinition(base);
        var mapping = JsonIO.parseDefinition(request.mapping);
        ObjectNode candidate = HelsenorgeTranslations.apply(original, mapping, request.language,
                sha256(base), project ? sha256(request.source) : null, check);
        if (candidate == null || check.blocked()) return;
        byte[] target = compact(candidate);
        HelsenorgeForms.inspect(candidate, target, check);
        if (!check.blocked()) {
            report.put("targetSha256", sha256(target));
            report.set("questionnaire", candidate);
        }
    }

    /** Match deterministic engine bytes, including numbers, evidence and order, before exporting a stored result. */
    public static boolean verify(Request request, byte[] saved) {
        return saved != null && saved.length <= JsonIO.MAX_BYTES
                && java.util.Arrays.equals(compact(run(request)), saved);
    }

    public static byte[] export(Request request, byte[] saved) {
        var checked = run(request);
        if (!java.util.Arrays.equals(compact(checked), saved) || !checked.has("questionnaire"))
            throw new IllegalArgumentException("HN_EXPORT_REFUSED");
        return compact(checked.required("questionnaire"));
    }

    public static String explain(Request request, byte[] saved) {
        var report = run(request);
        if (!java.util.Arrays.equals(compact(report), saved)) throw new IllegalArgumentException("HN_REPLAY");
        StringBuilder out = new StringBuilder("# Helsenorge local review\n\n");
        if (report.has("operationOutcome")) out.append("**Warning.** ").append(ConversionWarning.TEXT).append("\n\n");
        out.append("**").append(report.path("status").asText()).append("** · ")
                .append(request.action).append(" · FHIR R4 4.0.1 · ").append(request.mode).append(" · ")
                .append(request.date).append("\n\nRun ").append(report.path("id").asText())
                .append("\n\n").append(ENGINE).append(" · ").append(report.at("/policy/id").asText())
                .append(" ").append(report.at("/policy/version").asText()).append("\n\n")
                .append("Synthetic review only. No profile assertion, clinical approval or submission. ")
                .append("Independent validation is separate.\n\n");
        for (String field : java.util.List.of("sourceSha256", "mappingSha256", "baseQuestionnaireSha256",
                "responseSha256", "reExportSha256", "targetSha256"))
            if (report.has(field)) out.append("- ").append(field).append(" ").append(report.get(field).asText()).append('\n');
        if (report.has("authoring")) {
            var summary = report.path("authoring");
            out.append("\nStructor comparison for Helsenorge. Original forms: ")
                    .append(summary.path("sourceVariants").size()).append(". Re-exported forms: ")
                    .append(summary.path("reExportVariants").size()).append(".\n")
                    .append("An editor bundle cannot authorize access or replace a Task submission.\n");
        }
        if (report.has("projection")) {
            var coverage = report.at("/projection/coverage/structural");
            out.append("\nProjected ").append(coverage.path("projected").asInt())
                    .append(" of ").append(coverage.path("total").asInt())
                    .append(" source nodes. Clinical equivalence is unassessed.\n");
        }
        out.append("\n## Findings\n\n");
        for (var issue : report.path("issues"))
            out.append("- ").append(issue.path("severity").asText()).append(" \u0060")
                    .append(issue.path("code").asText()).append("\u0060 · ")
                    .append(issue.path("document").asText()).append(" \u0060")
                    .append(issue.path("pointer").asText()).append("\u0060\n");
        return out.toString();
    }
}
