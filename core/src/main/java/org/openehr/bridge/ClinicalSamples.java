package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.math.BigInteger;
import java.util.*;

/** Local conformance checks on synthetic occurrences. No capture, rendering, mapping or persistence. */
public final class ClinicalSamples {
    private ClinicalSamples() {}

    private static final List<String> VALUES =
            List.of("quantity", "booleanValue", "textValue", "countValue", "absentReason", "empty");

    private static List<Bridge.Diagnostic> validate(JsonNode model) {
        var errors = new ArrayList<>(Bridge.validate("authoring", model));
        if (errors.isEmpty() && !ClinicalRules.applies(model))
            errors.add(new Bridge.Diagnostic("SCOPED_DEFINITION_REQUIRED", "/schemaVersion"));
        return errors;
    }

    /** Obtain a clinical lock and check the structural size budget without selecting a target or a view. */
    public static ObjectNode inspect(byte[] definition) {
        var model = JsonIO.parse(definition);
        var errors = validate(model);
        var report = result("definition", errors);
        if (!errors.isEmpty()) return report;
        var clinical = Authoring.clinicalPart(model);
        Map<String,List<JsonNode>> children = new HashMap<>();
        for (var node : clinical.get("clinical"))
            children.computeIfAbsent(node.path("parentId").asText(), k -> new ArrayList<>()).add(node);
        var rows = minimum(children, "", 0);
        return report.put("schemaVersion", ClinicalRules.VERSION).put("modelId", model.get("id").asText())
                .put("modelVersion", model.get("version").asText()).put("clinicalSha256", Authoring.digest(clinical))
                .put("sourceSha256", Bridge.sha256(definition)).put("minimumStructuralRows", rows.toString())
                .put("sampleRowLimit", 1024).put("exceedsSampleRowLimit", rows.compareTo(BigInteger.valueOf(1024)) > 0);
    }

    // Compute the least possible number of rows from counts alone. Never expand a repeated subtree.
    private static BigInteger minimum(Map<String,List<JsonNode>> children, String parent, int remaining) {
        record Extra(BigInteger cost, int available) {}
        var extras = new ArrayList<Extra>();
        var total = BigInteger.ZERO;
        for (var child : children.get(parent)) {
            var cost = BigInteger.ONE;
            if (child.at("/collection/required").asBoolean())
                cost = cost.add(minimum(children, child.get("id").asText(), child.at("/collection/count/min").intValue()));
            int min = child.at("/occurs/min").intValue();
            total = total.add(cost.multiply(BigInteger.valueOf(min)));
            remaining -= min;
            var max = child.at("/occurs/max");
            extras.add(new Extra(cost, max.isNull() ? Integer.MAX_VALUE : max.intValue() - min));
        }
        extras.sort(Comparator.comparing(Extra::cost));
        for (var extra : extras) {
            if (remaining <= 0) break;
            int used = Math.min(remaining, extra.available());
            total = total.add(extra.cost().multiply(BigInteger.valueOf(used)));
            remaining -= used;
        }
        return total;
    }

    /** A clinical revision lock excludes the view. Never put a sample value, identifier or digest in diagnostics. */
    public static ObjectNode check(byte[] definition, byte[] synthetic) {
        var model = JsonIO.parse(definition);
        var errors = validate(model);
        if (!errors.isEmpty()) return result("definition", errors);
        var sample = JsonIO.parse(synthetic);
        for (String problem : SchemaChecks.validate("clinical-sample", sample))
            errors.add(new Bridge.Diagnostic("SCHEMA", problem));
        if (errors.isEmpty()) {
            if (!sample.get("modelId").equals(model.get("id"))
                    || !sample.get("modelVersion").equals(model.get("version"))
                    || !sample.get("clinicalSha256").asText().equals(Authoring.digest(Authoring.clinicalPart(model))))
                errors.add(new Bridge.Diagnostic("CLINICAL_REVISION_MISMATCH", ""));
            else AuthoringGraph.checkText(sample, "", errors, true);
        }
        if (errors.isEmpty()) examine(model, sample.get("occurrences"), errors);
        return result("sample", errors);
    }

    private static ObjectNode result(String stage, List<Bridge.Diagnostic> errors) {
        var report = JsonIO.MAPPER.createObjectNode().put("valid", errors.isEmpty()).put("stage", stage)
                .put("clinicalApproval", false).put("semanticEquivalence", "not-assessed")
                .put("diagnosticCount", errors.size());
        var diagnostics = report.putArray("diagnostics");
        errors.stream().limit(100).forEach(d -> diagnostics.addObject().put("code", d.code()).put("path", d.path()));
        return report;
    }

    private static final class Events {
        private final Set<String> ids = new HashSet<>();
        private final Set<String> relatives = new HashSet<>();
        private String patient;

        void check(JsonNode node, JsonNode row, String path, List<Bridge.Diagnostic> errors) {
            var scope = node.path("scope");
            if (!node.has("scope") || !row.has("context")) {
                if (node.has("scope") != row.has("context"))
                    errors.add(new Bridge.Diagnostic("EXPECTED_SCOPE_CONTEXT", path));
                return;
            }
            JsonNode context = row.get("context");
            if (!ids.add(context.get("eventId").asText()))
                errors.add(new Bridge.Diagnostic("REUSED_EVENT", path + "/eventId"));
            var subject = context.get("subjectId").asText();
            boolean consistent = node.get("subject").equals(context.get("subjectRole"));
            switch (node.get("subject").asText()) {
                case "patient" -> {
                    if (patient == null) patient = subject;
                    consistent &= patient.equals(subject) && !relatives.contains(subject);
                }
                case "relative" -> {
                    relatives.add(subject);
                    consistent &= !subject.equals(patient);
                }
                case "respondent" -> consistent &= subject.equals(context.path("respondent").asText());
            }
            if (!consistent) errors.add(new Bridge.Diagnostic("SUBJECT_MISMATCH", path + "/subjectId"));
            var keys = new LinkedHashSet<>(List.of("eventId", "subjectId", "subjectRole", "effective"));
            scope.get("requires").forEach(need -> keys.add(need.textValue()));
            if (scope.has("recorded")) keys.add("recorded");
            for (String key : keys) if (!context.has(key))
                errors.add(new Bridge.Diagnostic("MISSING_CONTEXT", path + "/" + key));
            if (context.properties().stream().anyMatch(entry -> !keys.contains(entry.getKey())))
                errors.add(new Bridge.Diagnostic("UNDECLARED_CONTEXT", path));
            ClinicalTime.check(scope.get("effective"), context.get("effective"), path + "/effective", errors);
            if (scope.has("recorded") && context.has("recorded"))
                ClinicalTime.check(scope.get("recorded"), context.get("recorded"), path + "/recorded", errors);
        }
    }

    private static void examine(JsonNode model, JsonNode rows, List<Bridge.Diagnostic> errors) {
        Map<String,JsonNode> nodes = new LinkedHashMap<>(), seen = new HashMap<>();
        Map<String,List<JsonNode>> children = new HashMap<>();
        for (var node : model.get("clinical")) {
            nodes.put(node.get("id").asText(), node);
            children.computeIfAbsent(node.path("parentId").asText(), k -> new ArrayList<>()).add(node);
        }
        var events = new Events();
        Map<String,Map<String,Integer>> counts = new HashMap<>();
        int index = 0;
        for (var row : rows) {
            String path = "/occurrences/" + index++;
            String clinicalId = row.get("clinicalId").asText();
            var node = nodes.get(clinicalId);
            if (node == null) {
                errors.add(new Bridge.Diagnostic("UNKNOWN_CLINICAL_NODE", path + "/clinicalId"));
                continue;
            }
            String parentId = row.path("parentId").asText();
            var parent = seen.get(parentId);
            if (row.has("parentId") != node.has("parentId") || row.has("parentId") &&
                    (parent == null || !parent.get("clinicalId").equals(node.get("parentId")))) {
                errors.add(new Bridge.Diagnostic("WRONG_OCCURRENCE_PARENT", path + "/parentId"));
                continue;
            }
            if (seen.putIfAbsent(row.get("id").asText(), row) != null)
                errors.add(new Bridge.Diagnostic("DUPLICATE_OCCURRENCE", path + "/id"));
            counts.computeIfAbsent(parentId, k -> new HashMap<>()).merge(clinicalId, 1, Integer::sum);
            events.check(node, row, path + "/context", errors);
            value(node, row, path, errors);
        }
        if (!errors.isEmpty()) return;
        checkCounts(children.get(""), counts.getOrDefault("", Map.of()), "/occurrences", errors);
        // Follow the exact occurrence chain through inherited scopes, including repeated groups.
        Map<String,JsonNode> owners = new HashMap<>();
        index = 0;
        for (var row : rows) {
            String path = "/occurrences/" + index++;
            var id = row.get("clinicalId").asText();
            var node = nodes.get(id);
            var outer = owners.get(row.path("parentId").asText());
            owners.put(row.get("id").asText(), node.has("scope") ? row : outer);
            if (node.path("scope").has("withinParent")) {
                var parentNode = nodes.get(outer.get("clinicalId").asText());
                ClinicalTime.contained(parentNode.at("/scope/effective"), outer.at("/context/effective"),
                        node.at("/scope/effective"), row.at("/context/effective"), path + "/context/effective", errors);
            }
            if (!children.containsKey(id)) continue;
            var collection = nodes.get(id).get("collection");
            var actual = counts.getOrDefault(row.get("id").asText(), Map.of());
            if (!row.get("collectionPresent").booleanValue()) {
                if (collection.get("required").booleanValue() || !actual.isEmpty())
                    errors.add(new Bridge.Diagnostic("ABSENT_COLLECTION", path + "/collectionPresent"));
                continue;
            }
            int total = actual.values().stream().mapToInt(Integer::intValue).sum();
            if (!within(total, collection.get("count")))
                errors.add(new Bridge.Diagnostic("COLLECTION_COUNT", path));
            checkCounts(children.get(id), actual, path, errors);
        }
    }

    private static void checkCounts(List<JsonNode> children, Map<String,Integer> counts, String path,
                                    List<Bridge.Diagnostic> errors) {
        for (var child : children) {
            int count = counts.getOrDefault(child.get("id").asText(), 0);
            if (!within(count, child.get("occurs"))) {
                errors.add(new Bridge.Diagnostic("OCCURRENCE_COUNT", path));
                return;
            }
        }
    }

    private static boolean within(int total, JsonNode bounds) {
        return total >= bounds.get("min").intValue()
                && (bounds.get("max").isNull() || total <= bounds.get("max").intValue());
    }

    private static void value(JsonNode node, JsonNode row, String path, List<Bridge.Diagnostic> errors) {
        long values = VALUES.stream().filter(row::has).count();
        if (node.has("collection")) {
            if (!row.has("collectionPresent") || values != 0)
                errors.add(new Bridge.Diagnostic("GROUP_VALUE", path));
        } else if (row.has("collectionPresent") || values != 1) {
            errors.add(new Bridge.Diagnostic("ONE_FIELD_STATE_REQUIRED", path));
        } else if (row.has("empty")) {
            if (!node.at("/absence/allowEmpty").booleanValue())
                errors.add(new Bridge.Diagnostic("EMPTY_FIELD_FORBIDDEN", path));
        } else if (row.has("absentReason")) {
            for (var code : node.at("/absence/reasons")) if (code.equals(row.get("absentReason"))) return;
            errors.add(new Bridge.Diagnostic("UNKNOWN_ABSENCE_REASON", path + "/absentReason"));
        } else {
            String type = node.get("valueType").asText();
            if (type.equals("quantity") && row.has("quantity"))
                ClinicalMeasure.check(node.get("units"), row.get("quantity"), path + "/quantity", errors);
            else if (!row.has(type + "Value"))
                errors.add(new Bridge.Diagnostic("WRONG_VALUE_TYPE", path));
            else if (type.equals("count") && !within(row.get("countValue").intValue(), node.get("countRange")))
                errors.add(new Bridge.Diagnostic("COUNT_RANGE", path + "/countValue"));
        }
    }
}
