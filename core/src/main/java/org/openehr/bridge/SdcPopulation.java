package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.time.Duration;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.util.*;

import static org.openehr.bridge.Conversions.compact;

/** Local population and controlled submission for the two synthetic, replayable M5 agreements. */
final class SdcPopulation {
    private SdcPopulation() {}
    private static final String SUBJECT = "Patient/synthetic-1";

    record Model(byte[] mapping, byte[] questionnaire, byte[] draft) {
        ClinicalData engine(JsonNode context) {
            return new ClinicalData(mapping, questionnaire, draft, compact(context));
        }
    }
    private record Snapshot(String id, Instant time, ObjectNode converted, ObjectNode record) {}

    private static void require(boolean ok, String code) {
        if (!ok) throw new IllegalArgumentException(code);
    }

    private static void exact(JsonNode n, String... fields) {
        require(n.isObject() && n.size() == fields.length, "POPULATION_SHAPE");
        for (String f : fields) require(n.hasNonNull(f), "POPULATION_SHAPE");
    }

    private static String choice(JsonNode n, String... values) {
        require(n.isTextual() && Arrays.asList(values).contains(n.textValue()), "POPULATION_OPTION");
        return n.textValue();
    }

    private static Instant instant(JsonNode n) {
        try {
            String value = n.textValue();
            if (!value.matches("[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(Z|[+-][0-9]{2}:[0-9]{2})")
                    || value.endsWith("-00:00")) throw new IllegalArgumentException();
            var parsed = OffsetDateTime.parse(value);
            if (parsed.getYear() < 1 || Math.abs(parsed.getOffset().getTotalSeconds()) > 14*3600)
                throw new IllegalArgumentException();
            return parsed.toInstant();
        } catch (RuntimeException e) {
            throw new IllegalArgumentException("POPULATION_TIME");
        }
    }

    static ObjectNode populate(ObjectNode input, Model model, String date) {
        exact(input, "sdcVersion", "case", "launch", "policy", "contexts", "source");
        String release = choice(input.get("sdcVersion"), "3.0.0", "4.0.0");
        String name = choice(input.get("case"), "measurements", "medicines");
        JsonNode launch = input.get("launch"), policy = input.get("policy"), contexts = input.get("contexts");
        exact(launch, "subject", "authored");
        require(SUBJECT.equals(launch.path("subject").textValue()), "POPULATION_SUBJECT");
        Instant at = instant(launch.get("authored"));
        exact(policy, "maxAgeHours", "stale", "conflict", "fields");
        int hours = policy.path("maxAgeHours").asInt(-1);
        require(policy.get("maxAgeHours").isInt() && hours >= 0 && hours <= 8760, "POPULATION_AGE");
        boolean failStale = "reject".equals(choice(policy.get("stale"), "reject", "exclude"));
        boolean newest = "newest".equals(choice(policy.get("conflict"), "reject", "newest"));
        var fields = policy.get("fields");
        var mapping = JsonIO.parse(model.mapping());
        var plan = DataPlan.load(model.mapping(), model.questionnaire(), model.draft());
        require(plan.id().equals("synthetic-" + name), "POPULATION_CASE");
        int count = 0;
        for (var item : mapping.required("items")) {
            if ("group".equals(item.path("type").asText())) continue;
            choice(fields.path(item.path("linkId").asText()), "editable", "read-only", "when-absent");
            count++;
        }
        require(fields.isObject() && fields.size() == count, "POPULATION_FIELDS");
        var out = JsonIO.MAPPER.createObjectNode();
        var warnings = out.putArray("warnings").add("SYNTHETIC_MAPPING_ONLY").add("CONFIRM_PREFILLED_ANSWERS")
                .add("PARTY_SELF_REQUIRES_EXTERNAL_IDENTITY").add("EDIT_POLICY_REQUIRES_BRIDGE");
        var source = input.get("source");
        JsonNode rows;
        if (source.has("aql")) {
            exact(source, "aql");
            JsonNode query = source.get("aql");
            require(query.isObject() && name.equals(query.path("case").textValue())
                    && release.equals(query.path("sdcVersion").textValue())
                    && SUBJECT.equals(query.path("subject").textValue()), "AQL_POPULATION_BINDING");
            var result = SdcAql.run((ObjectNode)query);
            rows = result.at("/resource/sources");
            out.put("sourceKind", "aql-capture");
            out.put("aqlSha256", SdcBridge.fingerprint(query));
            out.set("aqlTrace", result.required("trace"));
            out.set("aqlProvenance", result.required("provenance"));
            warnings.addAll((ArrayNode)result.required("warnings"));
        } else {
            exact(source, "records");
            rows = source.get("records");
            out.put("sourceKind", "local");
        }
        require(rows.isArray() && rows.size() <= 8 && contexts.isObject() && contexts.size() == rows.size(),
                "POPULATION_SOURCES");
        var candidates = new ArrayList<Snapshot>();
        var seen = new HashSet<String>();
        var history = out.putArray("sources");
        boolean excluded = false;
        for (var row : rows) {
            exact(row, "id", "composition");
            var id = row.get("id").asText();
            require(id.matches("snapshot-[1-9][0-9]?") && seen.add(id) && contexts.has(id), "POPULATION_ID");
            JsonNode context = contexts.get(id);
            // Even excluded sources must match the model, subject and supplied event context.
            var converted = model.engine(context).convert("composition", compact(row.get("composition")), date);
            Instant event = instant(context.get("startTime")), authored = instant(context.get("authored"));
            require(!event.isAfter(at) && !authored.isAfter(at), "FUTURE_SOURCE");
            long seconds = Duration.between(event, at).getSeconds();
            var record = history.addObject().put("id", id).put("ageSeconds", seconds)
                    .put("contextSha256", SdcBridge.fingerprint(context))
                    .put("compositionSha256", SdcBridge.fingerprint(row.get("composition")));
            if (seconds > hours * 3600L) {
                require(!failStale, "STALE_SOURCE");
                record.put("decision", "excluded-stale");
                excluded = true;
            } else {
                record.put("decision", "older");
                candidates.add(new Snapshot(id, event, converted, record));
            }
        }
        if (excluded) warnings.add("STALE_SOURCE_EXCLUDED");
        if (candidates.size() > 1) {
            require(newest, "SOURCE_CONFLICT");
            candidates.sort(Comparator.comparing(Snapshot::time).reversed());
            require(!candidates.get(0).time().equals(candidates.get(1).time()), "SOURCE_TIME_TIE");
            warnings.add("NEWEST_WHOLE_RECORD_SELECTED");
        }

        var qr = out.putObject("resource").put("resourceType", "QuestionnaireResponse")
                .put("questionnaire", plan.questionnaire()).put("status", "in-progress")
                .put("authored", launch.get("authored").textValue());
        qr.putObject("subject").put("reference", SUBJECT);
        var trace = out.putArray("trace");
        if (!candidates.isEmpty()) {
            var selected = candidates.get(0);
            selected.record().put("decision", "selected");
            qr.set("item", selected.converted().at("/resource/item").deepCopy());
            out.set("coverage", selected.converted().at("/report/coverage"));
            for (var occurrence : selected.converted().required("trace")) {
                var row = (ObjectNode)occurrence.deepCopy();
                row.put("sourceId", selected.id());
                if (!"group".equals(row.path("type").textValue())) {
                    String mode = fields.get(row.path("linkId").textValue()).textValue();
                    row.put("edit", mode).put("editable", mode.equals("editable"));
                }
                trace.add(row);
            }
        } else {
            warnings.add("NO_ELIGIBLE_SOURCE");
            for (var field : fields) {
                if ("read-only".equals(field.textValue())) {
                    warnings.add("READ_ONLY_WITHOUT_SOURCE");
                    break;
                }
            }
        }
        out.set("fieldPolicies", fields.deepCopy());
        out.put("mappingId", plan.id()).put("mappingVersion", plan.version())
                .put("mappingSha256", plan.mappingSha256()).put("templateId", plan.templateId())
                .put("optSha256", plan.optSha256()).put("questionnaireSha256", plan.questionnaireSha256());
        // The binding covers the policy and original source evidence as well as the selected response.
        // It verifies a replay, never the identity or authority of a caller.
        var binding = JsonIO.MAPPER.createObjectNode().put("engine", SdcBridge.VERSION)
                .put("mapping", plan.mappingSha256()).put("request", SdcBridge.fingerprint(input))
                .put("response", SdcBridge.fingerprint(qr));
        out.put("populationId", "prefill-" + SdcBridge.fingerprint(binding));
        return out;
    }

    private record Answer(String linkId, String pointer, JsonNode values) {}

    // Identify fields by their group occurrence within each parent, never by an array
    // offset alone. Inserting an absent sibling should not move the next field's lock.
    private static void collect(JsonNode parent, String scope, String pointer, Map<String, Answer> fields) {
        var indices = new HashMap<String, Integer>();
        int index = 0;
        for (var node : parent.path("item")) {
            var linkId = node.required("linkId").textValue();
            var path = pointer + "/item/" + index++;
            var key = scope + "/" + linkId;
            if (node.has("item")) {
                int occurrence = indices.merge(linkId, 1, Integer::sum) - 1;
                collect(node, key + "[" + occurrence + "]", path, fields);
            } else {
                require(fields.put(key, new Answer(linkId, path + "/answer", node.required("answer"))) == null,
                        "DUPLICATE_QUESTION");
            }
        }
    }

    private static ArrayNode checkSubmission(JsonNode original, JsonNode submitted, JsonNode policies) {
        var before = new LinkedHashMap<String, Answer>();
        var after = new LinkedHashMap<String, Answer>();
        collect(original, "", "", before);
        collect(submitted, "", "", after);
        var keys = new LinkedHashSet<>(before.keySet());
        keys.addAll(after.keySet());
        var changes = JsonIO.MAPPER.createArrayNode();
        for (String key : keys) {
            var left = before.get(key);
            var right = after.get(key);
            var link = (left == null ? right : left).linkId();
            var mode = policies.required(link).textValue();
            boolean changed = left == null || right == null ||
                    !SdcBridge.fingerprint(left.values()).equals(SdcBridge.fingerprint(right.values()));
            boolean editable = mode.equals("editable") || (left == null && mode.equals("when-absent"));
            require(!changed || editable, "PROTECTED_ANSWER_CHANGED");
            var decision = changes.addObject().put("linkId", link).put("scope", key).put("edit", mode)
                    .put("action", !changed ? "retained" : left == null ? "added" : right == null ? "removed" : "changed");
            if (left != null) decision.put("prefillPointer", left.pointer());
            if (right != null) decision.put("submissionPointer", right.pointer());
        }
        return changes;
    }

    static ObjectNode compose(ObjectNode input, Model model, String date) {
        exact(input, "sdcVersion", "population", "populationId", "response", "context");
        require(input.get("population").isObject() && input.get("sdcVersion").equals(input.at("/population/sdcVersion")),
                "POPULATION_RELEASE");
        var prefill = populate((ObjectNode)input.get("population"), model, date);
        require(prefill.get("populationId").equals(input.get("populationId")), "POPULATION_BINDING");
        var submission = input.get("response");
        var result = model.engine(input.get("context")).convert("response", compact(submission), date);
        require(!instant(submission.get("authored")).isBefore(instant(prefill.at("/resource/authored"))),
                "SUBMITTED_BEFORE_LAUNCH");
        var edits = checkSubmission(prefill.get("resource"), submission, prefill.get("fieldPolicies"));
        var out = JsonIO.MAPPER.createObjectNode();
        out.set("resource", result.get("resource"));
        out.set("trace", result.get("trace"));
        out.set("populationId", prefill.get("populationId"));
        out.set("sources", prefill.get("sources"));
        out.set("edits", edits);
        out.set("conversion", result.get("report"));
        out.putArray("warnings").add("DRAFT_COMPOSITION_ONLY").add("CONTEXT_REQUIRED_FOR_RETURN")
                .add("REPLAY_DOES_NOT_AUTHENTICATE_SUBMISSION")
                .addAll((ArrayNode)prefill.get("warnings")).addAll((ArrayNode)result.at("/report/warnings"));
        return out;
    }
}
