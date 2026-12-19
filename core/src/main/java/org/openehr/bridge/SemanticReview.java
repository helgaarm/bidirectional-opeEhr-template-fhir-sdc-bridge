package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;

import java.util.*;

import static org.openehr.bridge.SemanticBridge.*;

/** Compile human choices into ordinary M3 rules. No provider or caller-supplied candidate tree participates. */
final class SemanticReview {
    private SemanticReview() {}

    static ObjectNode draft(JsonNode discovery) {
        ObjectNode draft = JSON.objectNode().put("schemaVersion", VERSION).put("id", "").put("version", "")
                .put("scope", "review-only").put("discoveryId", discovery.get("discoveryId").textValue())
                .put("reviewer", "").put("reviewedAt", "");
        var rows = draft.putArray("decisions");
        for (var c : discovery.get("candidates")) if (c.get("eligible").booleanValue())
            rows.addObject().put("candidateId", c.get("candidateId").textValue()).put("status", "pending")
                    .put("rationale", "").put("evidence", "");
        return draft;
    }

    static ObjectNode evaluate(ObjectNode discovery, byte[] source, SemanticCatalog catalog, byte[] decisions,
                               String pin) {
        byte[] bytes = SemanticCatalog.snapshot(decisions, JsonIO.MAX_BYTES);
        require(Bridge.sha256(bytes).equals(pin), "UNTRUSTED_REVIEW");
        JsonNode record = SemanticCatalog.checked("semantic-review", bytes);
        require(record.get("discoveryId").equals(discovery.get("discoveryId")), "STALE_REVIEW");
        require(!SemanticCatalog.date(record.get("reviewedAt")).isBefore(
                SemanticCatalog.date(catalog.header.get("effectiveFrom"))), "INACTIVE_CATALOG");
        Map<String, JsonNode> byCandidate = new HashMap<>();
        for (var d : record.get("decisions"))
            require(byCandidate.put(d.get("candidateId").textValue(), d) == null, "DUPLICATE_DECISION");

        Map<String, JsonNode> selected = new HashMap<>();
        Set<String> targets = new HashSet<>();
        Set<String> failures = new LinkedHashSet<>();
        for (var candidate : discovery.get("candidates")) {
            if (!candidate.get("eligible").booleanValue()) continue;
            JsonNode d = byCandidate.remove(candidate.get("candidateId").textValue());
            require(d != null, "INCOMPLETE_REVIEW");
            if ("rejected".equals(d.get("status").textValue())) continue;
            String question = candidate.get("questionId").textValue();
            if (selected.put(question, candidate) != null) failures.add("COMPETING_APPROVALS");
            targets.add(candidate.get("templateSha256").textValue());
        }
        require(byCandidate.isEmpty(), "INELIGIBLE_OR_UNKNOWN_CANDIDATE");
        if (selected.isEmpty() || selected.size() != discovery.get("questions").size()) failures.add("UNRESOLVED_FORM");
        if (targets.size() > 1) failures.add("MIXED_TEMPLATES");

        var receipt = JSON.objectNode().put("schemaVersion", VERSION)
                .put("engineVersion", discovery.get("engineVersion").textValue())
                .put("discoveryId", record.get("discoveryId").textValue()).put("reviewSha256", pin)
                .put("scope", "review-only").put("clinicalApproval", false)
                .put("clinicalEquivalence", "not-assessed").put("status", "blocked");
        receipt.set("record", record);
        var reasons = receipt.putArray("blockers");
        failures.forEach(reasons::add);
        if (failures.isEmpty()) {
            String target = targets.iterator().next();
            var file = catalog.templates.stream().filter(t -> t.digest().equals(target)).findFirst().orElseThrow();
            ObjectNode mapping = compile(discovery, record, selected, target, pin);
            byte[] rules = Conversions.compact(mapping);
            require(rules.length <= 256 * 1024, "MAPPING_LIMIT");
            // The external trust decision is over the input review above. This check is internal consistency
            // of a newly compiled, private buffer, never the acceptance of caller-supplied mapping bytes.
            String digest = Bridge.sha256(rules);
            var check = ArchetypeReuse.plan(source, file.bytes(), rules, digest);
            receipt.set("reuse", check);
            if ("review".equals(check.path("status").textValue()) && check.path("matches").size() == selected.size()) {
                receipt.put("status", "verified").put("mappingSha256", digest);
                receipt.set("mapping", mapping);
            } else reasons.add("REUSE_SCOPE_CONFLICT");
        }
        bounded(receipt);
        return receipt;
    }

    private static ObjectNode compile(JsonNode discovery, JsonNode record, Map<String, JsonNode> selected,
                                      String target, String pin) {
        var mapping = JSON.objectNode().put("schemaVersion", VERSION).put("id", record.get("id").textValue())
                .put("version", record.get("version").textValue()).put("intent", "review-existing-template");
        mapping.set("source", discovery.get("source"));
        for (var file : discovery.get("templates"))
            if (file.get("sha256").textValue().equals(target)) mapping.set("target", file);
        var decisions = new HashMap<String, JsonNode>();
        for (var d : record.get("decisions")) decisions.put(d.get("candidateId").textValue(), d);
        var rules = mapping.putArray("rules");
        for (var question : discovery.get("questions")) {
            JsonNode c = selected.get(question.get("questionId").textValue());
            String id = c.get("candidateId").textValue();
            JsonNode d = decisions.get(id);
            ObjectNode rule = rules.addObject().put("id", "candidate-" + id);
            rule.set("source", question.get("source"));
            rule.set("target", c.get("target"));
            rule.putObject("approval").put("status", "approved").put("scope", "review-only")
                    .put("reviewer", record.get("reviewer").textValue()).put("reviewedAt", record.get("reviewedAt").textValue())
                    .put("rationale", d.get("rationale").textValue())
                    .put("evidence", "review-sha256=" + pin + " discovery=" + record.get("discoveryId").textValue()
                            + " " + d.get("evidence").textValue());
        }
        return mapping;
    }
}
