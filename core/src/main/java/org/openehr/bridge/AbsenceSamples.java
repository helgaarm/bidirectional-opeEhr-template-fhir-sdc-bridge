package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.util.Arrays;
import static org.openehr.bridge.Conversions.compact;
import static org.openehr.bridge.ScopedManifest.require;

/** Local synthetic review only. Pin the definition pair and data pair independently. */
public final class AbsenceSamples {
    private static final String POLICY = "absence-sample/1.0.0";
    static final String NARRATIVE_POLICY = "absence-narrative/1.0.0";
    private AbsenceSamples() {}

    private static ObjectNode context(AbsenceMappings.Pair pair, ObjectNode sample, byte[] data) {
        var out = JsonIO.MAPPER.createObjectNode().put("schemaVersion", "1.0.0").put("policy", POLICY)
                .put("format", pair.format()).put("manifestSha256", pair.pin())
                .put("nativeSha256", Bridge.sha256(data)).put("sampleSha256", ScopedManifest.definitionHash(sample));
        var rows = out.putArray("rows");
        for (var item : sample.get("occurrences")) {
            var identity = rows.addObject().put("id", item.get("id").asText());
            if (item.has("context")) identity.set("context", item.get("context"));
        }
        return out;
    }

    private static void validate(AbsenceMappings.Pair pair, byte[] sample) {
        var report = ClinicalSamples.check(compact(pair.model()), sample);
        if (!report.get("valid").booleanValue())
            throw new IllegalArgumentException(report.at("/diagnostics/0/code").asText());
    }

    private static byte[] write(AbsenceMappings.Pair pair, JsonNode rows, ObjectNode header, JsonNode text) {
        if (header != null) return compact(AbsenceComposition.write(pair.facts(), header, rows));
        if (!pair.sdc()) return AbsenceTree.write(pair.facts(), rows);
        return AbsenceResponse.write(pair.facts(), rows, text);
    }

    private static ObjectNode read(AbsenceMappings.Pair pair, byte[] data, JsonNode context, ObjectNode header,
                                   boolean narrated) {
        require(SchemaChecks.validate("absence-context", context).isEmpty(), "CONTEXT_SCHEMA");
        require(pair.format().equals(context.get("format").textValue())
                && pair.pin().equals(context.get("manifestSha256").textValue()), "BINDING_LOCK");
        require(Bridge.sha256(data).equals(context.get("nativeSha256").textValue()), "DATA_LOCK");
        // Never render or parse caller-supplied markup. First validate the structured answers
        // independently, then regenerate the complete narrative and require exact equality.
        JsonNode text = null;
        byte[] structured = data;
        if (narrated) {
            var response = JsonIO.parse(data);
            require(response.path("text").isObject(), "NARRATIVE_REQUIRED");
            text = ((ObjectNode)response).remove("text");
            structured = compact(response);
        }
        var items = header != null ? AbsenceComposition.read(data, pair.facts(), header)
                : pair.sdc() ? AbsenceResponse.read(structured, pair.facts()) : AbsenceTree.read(data, pair.facts());
        var mapping = new AbsenceOccurrences(pair);
        var sample = mapping.read(items, context);
        validate(pair, compact(sample));
        require(context.equals(context(pair, sample, data)), "SAMPLE_LOCK");
        if (header != null) AbsenceExecution.bind(header, sample);
        var expectedText = narrated ? FamilyNarrative.render(pair.model(), sample) : null;
        require(!narrated || expectedText.equals(text), "NARRATIVE_MISMATCH");
        require(Arrays.equals(data, write(pair, mapping.write(sample), header, expectedText)), "NATIVE_REPLAY");
        return sample;
    }

    private static ObjectNode convert(String format, String date, byte[] definition, byte[] manifest, String pin,
                                      byte[] input, byte[] identities, String expected, boolean encoding,
                                      AbsenceExecution execution, boolean narrated) {
        ScopedMappings.options(format, "extended", date, definition);
        require(!narrated || execution == null && format.equals("sdc"), "NARRATIVE_SCOPE");
        require(input != null && input.length <= JsonIO.MAX_BYTES && manifest != null && manifest.length <= JsonIO.MAX_BYTES,
                "INVALID_INPUT");
        require(encoding || identities != null && identities.length <= JsonIO.MAX_BYTES, "INVALID_INPUT");
        String contextHash = encoding ? "" : Bridge.sha256(identities);
        boolean record = execution != null;
        String target = record ? "COMPOSITION" : format.equals("sdc") ? "QuestionnaireResponse" : "ITEM_TREE";
        var review = new ScopedReview(encoding ? "encode" : "decode", format, "extended", date, "clinical",
                input, Bridge.sha256(manifest), narrated ? NARRATIVE_POLICY : record ? AbsenceExecution.POLICY : POLICY,
                "|" + Bridge.sha256(definition) + "|" + contextHash + (record ? "|" + execution.hash : ""));
        if (record) execution.describe(review);
        review.report.put("standard", record ? "openEHR RM 1.1.0 COMPOSITION, canonical JSON"
                : format.equals("sdc") ? "FHIR R4 4.0.1 QuestionnaireResponse, in progress"
                        : "openEHR ITS-XML 1.0.2 ITEM_TREE fragment")
                .put("dataType", target).put("definitionNativeSha256", Bridge.sha256(definition));
        try {
            var pair = AbsenceMappings.open(definition, manifest, pin, format);
            var header = record ? execution.open(pair) : null;
            byte[] data;
            ObjectNode sample;
            JsonNode external;
            if (encoding) {
                validate(pair, input);
                sample = (ObjectNode)JsonIO.parse(input);
                if (record) AbsenceExecution.bind(header, sample);
                var text = narrated ? FamilyNarrative.render(pair.model(), sample) : null;
                data = write(pair, new AbsenceOccurrences(pair).write(sample), header, text);
                external = context(pair, sample, data);
                var encoded = compact(external);
                contextHash = Bridge.sha256(encoded);
                require(sample.equals(read(pair, data, JsonIO.parse(encoded), header, narrated)), "SAMPLE_ORDER");
            } else {
                require(contextHash.equals(expected), "CONTEXT_LOCK");
                external = JsonIO.parse(identities);
                data = input;
                sample = read(pair, data, external, header, narrated);
            }
            review.identity(pair.model());
            review.report.put("contextSha256", contextHash).put("sampleSha256", external.get("sampleSha256").asText())
                    .put("nativeSha256", Bridge.sha256(data)).put("occurrences", sample.get("occurrences").size())
                    .put("verifiedClinicalBindings", 0).put("sampleDeclarationsEqual", true);
            if (record) AbsenceExecution.explain(review);
            else review.issue("SYNTHETIC_REVIEW", "", pair.sdc()
                    ? "In-progress synthetic response only. No submission, completion claim or clinical approval."
                    : "Synthetic ITEM_TREE only. No Composition, composer, encounter or commit was generated.");
            review.issue("IDENTITY_CONTEXT", "/occurrences", "Retain both exact pairs. Occurrence identifiers, subject, event times and provenance require the pinned context in row order.");
            review.issue("EXPLICIT_STATE", "/occurrences", "Each reviewed group has exactly one selection. A true marker selects its declared state. A clinical false remains an answer.");
            if (narrated) explainNarrative(review);
            var result = review.finish("review");
            if (encoding) {
                result.set("native", record ? JsonIO.parse(data) : AbsenceMappings.value(format, data));
                result.set("context", external);
            } else result.set("sample", sample);
            return ScopedMappings.bounded(result);
        } catch (IllegalArgumentException failure) {
            String reason = ScopedMappings.reason(failure);
            String path = reason.startsWith("NARRATIVE_") ? "/text" : !record ? "/occurrences"
                    : reason.startsWith("EXECUTION") || reason.equals("RECORD_SUBJECT")
                    ? "/execution" : reason.startsWith("ABSENCE_COMPOSITION") ? "/composition" : "/occurrences";
            return review.blocked(reason, path);
        }
    }

    static void explainNarrative(ScopedReview review) {
        review.issue("ADDITIONAL_NARRATIVE", "/text",
                "The English summary uses the clinical model and the pinned interview context. It must regenerate exactly. Only the response carries this additional text.");
    }

    public static ObjectNode encode(String format, String date, byte[] definition, byte[] manifest, String pin, byte[] sample) {
        return encode(format, date, definition, manifest, pin, sample, null, false);
    }

    static ObjectNode encode(String format, String date, byte[] definition, byte[] manifest, String pin,
                             byte[] sample, AbsenceExecution execution, boolean narrated) {
        return convert(format, date, definition, manifest, pin, sample, null, null, true, execution, narrated);
    }

    static ObjectNode decode(String format, String date, byte[] definition, byte[] manifest, String pin,
                             byte[] data, byte[] context, String contextPin, AbsenceExecution execution, boolean narrated) {
        return convert(format, date, definition, manifest, pin, data, context, contextPin, false, execution, narrated);
    }

    public static ObjectNode decode(String format, String date, byte[] definition, byte[] manifest, String pin,
                                    byte[] data, byte[] context, String contextPin) {
        return decode(format, date, definition, manifest, pin, data, context, contextPin, null, false);
    }

    public static ObjectNode encodeRecord(String date, byte[] definition, byte[] manifest, String pin,
                                          byte[] sample, byte[] execution, String executionPin) {
        return encode("opt", date, definition, manifest, pin, sample,
                new AbsenceExecution(execution, executionPin), false);
    }

    public static ObjectNode decodeRecord(String date, byte[] definition, byte[] manifest, String pin,
                                          byte[] data, byte[] context, String contextPin,
                                          byte[] execution, String executionPin) {
        return decode("opt", date, definition, manifest, pin, data, context, contextPin,
                new AbsenceExecution(execution, executionPin), false);
    }

    public static byte[] extractRecord(byte[] definition, byte[] manifest, String pin, byte[] sample,
                                       byte[] execution, String executionPin, byte[] receipt, String part) {
        var date = JsonIO.parse(receipt).at("/report/date").asText();
        var replay = encodeRecord(date, definition, manifest, pin, sample, execution, executionPin);
        return AbsenceMappings.extractPart(receipt, replay, part, "context");
    }

    public static byte[] extract(byte[] definition, byte[] manifest, String pin, byte[] sample, byte[] receipt, String part) {
        var r = JsonIO.parse(receipt).path("report");
        var replay = encode(r.path("format").asText(), r.path("date").asText(), definition, manifest, pin, sample);
        return AbsenceMappings.extractPart(receipt, replay, part, "context");
    }
}
