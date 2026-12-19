package org.openehr.bridge;

import com.fasterxml.jackson.core.JsonToken;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.util.*;
import static java.nio.charset.StandardCharsets.UTF_8;

/**
 * In-memory conversion of a single completed response or canonical Composition.
 * The caller supplies the exact versioned artefacts and explicit execution context.
 * No patient repository, clock, terminology service or expression evaluator is consulted.
 */
public final class ClinicalData {
    public static final String VERSION = "clinical-data-0.1.0";
    private static final int LIMIT = 256 * 1024;
    private final DataPlan plan;
    private final ObjectNode context;
    private final String contextHash;

    public ClinicalData(byte[] mapping, byte[] questionnaire, byte[] model, byte[] executionContext) {
        try {
            plan = DataPlan.load(mapping, questionnaire, model);
        } catch (RuntimeException e) {
            throw new IllegalArgumentException("MAPPING_OR_MODEL_REFUSED");
        }
        try {
            context = context(executionContext);
            contextHash = Bridge.sha256(executionContext);
        } catch (RuntimeException e) {
            throw new IllegalArgumentException("EXECUTION_CONTEXT_REFUSED");
        }
    }

    private static ObjectNode context(byte[] bytes) {
        if (bytes.length > 4096) throw new IllegalArgumentException();
        var c = (ObjectNode) JsonIO.parse(bytes);
        Map<String,String> fixed = Map.ofEntries(
            Map.entry("language","en"), Map.entry("territory","NO"), Map.entry("encoding","UTF-8"),
            Map.entry("rmVersion","1.1.0"), Map.entry("status","completed"), Map.entry("subjectRole","PARTY_SELF"),
            Map.entry("category","event"), Map.entry("categoryCode","433"), Map.entry("setting","other care"),
            Map.entry("settingCode","238"), Map.entry("subject","Patient/synthetic-1"));
        if (c.size() != fixed.size() + 3) throw new IllegalArgumentException();
        for (var pair : fixed.entrySet()) if (!pair.getValue().equals(c.path(pair.getKey()).textValue()))
            throw new IllegalArgumentException();
        if (!c.required("composerName").textValue().matches("Synthetic [A-Za-z0-9 -]{1,80}"))
            throw new IllegalArgumentException();
        // These two completed synthetic reports concern an event that has already begun.
        // Compare instants and keep both original timestamps for the respective targets.
        if (timestamp(c, "startTime").isAfter(timestamp(c, "authored"))) throw new IllegalArgumentException();
        return c;
    }

    private static OffsetDateTime timestamp(JsonNode context, String field) {
        String time = context.required(field).textValue();
        if (!time.matches("[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(Z|[+-][0-9]{2}:[0-9]{2})")
                || time.endsWith("-00:00")) throw new IllegalArgumentException();
        var instant = OffsetDateTime.parse(time);
        if (instant.getYear() < 1 || Math.abs(instant.getOffset().getTotalSeconds()) > 14 * 3600)
            throw new IllegalArgumentException();
        return instant;
    }

    // Check lexical tokens before Jackson can normalize exponent notation and negative zero.
    private static ObjectNode instance(byte[] input) {
        if (input == null || input.length == 0 || input.length > LIMIT) throw new IllegalArgumentException("INSTANCE_LIMIT");
        try (var parser = JsonIO.MAPPER.getFactory().createParser(input)) {
            int tokens = 0;
            for (var token = parser.nextToken(); token != null; token = parser.nextToken()) {
                if (++tokens > 30000 || token == JsonToken.VALUE_NULL) throw new IllegalArgumentException();
                if (token.isNumeric() && !parser.getText().matches("(0|[1-9][0-9]{0,11})(\\.[0-9]{1,4})?"))
                    throw new IllegalArgumentException();
            }
            return (ObjectNode) JsonIO.parseDefinition(input);
        } catch (Exception e) {
            throw new IllegalArgumentException("INVALID_INSTANCE_JSON_OR_NUMBER");
        }
    }

    /** Empty skeleton for the pinned FLAT decoder only. Never a valid submission. */
    ObjectNode header() { return CompositionData.header(plan, context); }

    /** Returns a review envelope or throws a diagnostic containing no input text. */
    public ObjectNode convert(String from, byte[] input, String date) {
        boolean fhir = "response".equals(from);
        if (!fhir && !"composition".equals(from)) throw new IllegalArgumentException("INVALID_DIRECTION");
        try {
            if (!LocalDate.parse(date).toString().equals(date) || !date.matches("[0-9]{4}-[0-9]{2}-[0-9]{2}")
                    || date.startsWith("0000")) throw new IllegalArgumentException();
        } catch (RuntimeException e) { throw new IllegalArgumentException("INVALID_RUN_DATE"); }
        var source = instance(input);
        var answers = fhir ? ResponseData.read(plan, context, source) : CompositionData.read(plan, context, source);
        var ledger = new AnswerLedger(plan, answers);
        var target = fhir ? CompositionData.write(plan, context, answers) : ResponseData.write(plan, context, answers);
        var raw = Conversions.compact(target);
        // Compare the re-parsed target, with scaled decimal text in the shared answers.
        var observed = fhir ? CompositionData.read(plan, context, instance(raw)) : ResponseData.read(plan, context, instance(raw));
        if (!answers.equals(observed)) throw new IllegalArgumentException("ANSWER_READBACK_MISMATCH");

        String sourceHash = Bridge.sha256(input);
        String targetHash = Bridge.sha256(raw);
        String key = String.join("|", VERSION, plan.mappingSha256(), contextHash, from, date, sourceHash, targetHash);
        var result = JsonIO.MAPPER.createObjectNode().put("schemaVersion", "0.1.0");
        var report = result.putObject("report").put("id", "data-" + Bridge.sha256(key.getBytes(UTF_8)).substring(0, 32))
                .put("date", date).put("engineVersion", VERSION).put("mode", "synthetic-only")
                .put("status", "review").put("clinicalApproval", false).put("contextSha256", contextHash);
        report.putObject("mapping").put("id", plan.id()).put("version", plan.version()).put("sha256", plan.mappingSha256());
        report.putObject("questionnaire").put("canonical", plan.questionnaire()).put("fhirVersion", "4.0.1")
                .put("sha256", plan.questionnaireSha256());
        report.putObject("template").put("id", plan.templateId()).put("format", "XML-v1")
                .put("rmVersion", "1.1.0").put("sha256", plan.optSha256());
        report.putObject("source").put("format", from).put("sha256", sourceHash);
        report.putObject("target").put("format", fhir ? "composition" : "response").put("sha256", targetHash);
        report.putObject("coverage").put("answers", ledger.answers).put("groups", ledger.groups)
                .put("missingOptional", ledger.missingOptional).put("semantic", "not-assessed");
        report.putObject("validation").put("answerReadback", "matched").put("independent", "not-run");
        var warnings = report.putArray("warnings").add("DRAFT_EVALUATION_REQUIRES_REVIEW")
                .add("NO_PATIENT_IDENTITY_VERIFICATION").add("FORM_SEMANTICS_REQUIRE_MAPPING")
                .add("PARENT_SCOPED_OCCURRENCES_ONLY");
        if (fhir) {
            warnings.add("COMPOSER_AND_EVENT_FROM_CONTEXT").add("SUBJECT_AND_AUTHORED_NOT_STORED_IN_COMPOSITION");
            if (source.findValue("text") != null) warnings.add("MATCHING_ITEM_TEXT_NORMALIZED");
        } else warnings.add("SUBJECT_AND_AUTHORED_FROM_CONTEXT").add("COMPOSER_AND_EVENT_NOT_STORED_IN_RESPONSE");
        if (ledger.trace.findValuesAsText("type").contains("quantity")) warnings.add("UNIT_RESTRICTED_BY_MAPPING_ONLY");
        ConversionWarning.attach(report);
        result.set("trace", ledger.trace);
        result.set("resource", target);
        if (Conversions.compact(result).length > JsonIO.MAX_BYTES) throw new IllegalArgumentException("RESULT_LIMIT");
        return result;
    }

    /** Verify the request and every result field, including decimal scale, by deterministic replay. */
    public boolean verify(String from, byte[] input, String date, byte[] result) {
        try {
            return Arrays.equals(Conversions.compact(convert(from, input, date)), result);
        } catch (RuntimeException e) {
            return false;
        }
    }
}
