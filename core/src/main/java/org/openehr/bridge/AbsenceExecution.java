package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.time.DateTimeException;
import java.time.OffsetDateTime;

import static org.openehr.bridge.ScopedManifest.require;

/** An explicit, independently pinned event header. No header field is inferred from the response. */
final class AbsenceExecution {
    static final String POLICY = "absence-record/1.0.0";
    private final byte[] raw;
    private final String pin;
    final String hash;

    AbsenceExecution(byte[] input, String pin) {
        // An absent argument must never select the legacy fragment route.
        raw = input == null || input.length > 4096 ? new byte[0] : input.clone();
        hash = Bridge.sha256(raw);
        this.pin = pin;
    }

    ObjectNode open(AbsenceMappings.Pair pair) {
        require(raw.length > 0 && hash.equals(pin), "EXECUTION_LOCK");
        JsonNode header;
        try { header = JsonIO.parse(raw); }
        catch (IllegalArgumentException invalid) { throw new IllegalArgumentException("EXECUTION_SCHEMA"); }
        require(SchemaChecks.validate("absence-execution", header).isEmpty(), "EXECUTION_SCHEMA");
        try {
            var start = OffsetDateTime.parse(header.get("startTime").textValue());
            require(start.getYear() > 0 && Math.abs(start.getOffset().getTotalSeconds()) <= 14 * 3600
                    && !header.get("startTime").textValue().endsWith("-00:00"), "EXECUTION_TIME");
        } catch (DateTimeException invalid) {
            throw new IllegalArgumentException("EXECUTION_TIME");
        }
        require(!pair.sdc() && header.get("language").equals(pair.facts().get("language"))
                && header.get("definitionSha256").equals(pair.manifest().get("definitionSha256")), "EXECUTION_BINDING");
        // PARTY_SELF applies to the EVALUATION of the index patient's history. It does not
        // reassign relative observations to that patient. Only this scope pattern is admitted.
        var nodes = pair.model().get("clinical");
        var root = nodes.get(0);
        require(!root.has("parentId") && root.has("scope") && root.path("subject").asText().equals("patient")
                && root.at("/occurs/min").asInt() == 1 && root.at("/occurs/max").asInt() == 1, "RECORD_SUBJECT");
        for (var node : nodes) {
            boolean relative = node.get("id").equals(pair.branch().get("groupId"))
                    || node.get("id").equals(pair.branch().get("fieldId"));
            var scopeId = relative ? pair.branch().get("groupId") : root.get("id");
            var parentId = node.get("id").equals(pair.branch().get("fieldId")) ? scopeId : root.get("id");
            require(node.path("timing").asText().equals("historical")
                    && node.path("subject").asText().equals(relative ? "relative" : "patient")
                    && scopeId.equals(node.get("scopeId"))
                    && (node == root || parentId.equals(node.get("parentId"))), "RECORD_SUBJECT");
        }
        return (ObjectNode)header;
    }

    /** Called only after clinical validation of scope, ancestry and occurrence order. */
    static void bind(JsonNode header, JsonNode sample) {
        require(header.get("sampleSha256").asText().equals(ScopedManifest.definitionHash(sample)), "EXECUTION_BINDING");
        var index = sample.at("/occurrences/0/context");
        require("patient".equals(index.path("subjectRole").textValue())
                && header.get("indexSubjectId").equals(index.get("subjectId")), "RECORD_SUBJECT");
        // The full-record policy is a patient interview. A new sample digest alone
        // cannot authorize attributing answers to another reporter.
        for (var row : sample.path("occurrences")) {
            if (row.has("context"))
                require(header.get("indexSubjectId").equals(row.at("/context/respondent")), "RECORD_RESPONDENT");
        }
    }

    void describe(ScopedReview review) {
        review.report.put("executionSha256", hash).put("recordValidation", "independent-check-required");
    }

    static void explain(ScopedReview review) {
        review.issue("RECORD_REVIEW", "/content/0",
                "Synthetic RM 1.1.0 COMPOSITION only. Validate separately against the exact OPT. No repository write, signature or clinical approval.");
        review.issue("EXECUTION_CONTEXT", "/context",
                "The pinned execution file supplies the event header and links PARTY_SELF to the index patient. The in-progress response cannot carry that header. Keep it with both pairs.");
        review.issue("HISTORY_CONTEXT", "/occurrences",
                "The encounter start is separate from historical times. Keep the ordered subject, event, respondent and provenance evidence for each relative. No standard null flavour was inferred.");
    }
}
