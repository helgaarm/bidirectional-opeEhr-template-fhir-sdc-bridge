package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.util.Arrays;
import static org.openehr.bridge.Conversions.compact;
import static org.openehr.bridge.ScopedManifest.require;

/** Local synthetic review only. Pin the definition pair and data pair independently. */
public final class AbsenceSamples {
    private static final String POLICY = "absence-sample/1.0.0";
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

    private static byte[] write(AbsenceMappings.Pair pair, JsonNode rows) {
        return pair.sdc() ? AbsenceResponse.write(pair.facts(), rows) : AbsenceTree.write(pair.facts(), rows);
    }

    private static ObjectNode read(AbsenceMappings.Pair pair, byte[] data, JsonNode context) {
        require(SchemaChecks.validate("absence-context", context).isEmpty(), "CONTEXT_SCHEMA");
        require(pair.format().equals(context.get("format").textValue())
                && pair.pin().equals(context.get("manifestSha256").textValue()), "BINDING_LOCK");
        require(Bridge.sha256(data).equals(context.get("nativeSha256").textValue()), "DATA_LOCK");
        var items = pair.sdc() ? AbsenceResponse.read(data, pair.facts()) : AbsenceTree.read(data, pair.facts());
        var mapping = new AbsenceOccurrences(pair);
        var sample = mapping.read(items, context);
        validate(pair, compact(sample));
        require(context.equals(context(pair, sample, data)), "SAMPLE_LOCK");
        // Reject even a structurally valid native edit outside this exact generated grammar.
        require(Arrays.equals(data, write(pair, mapping.write(sample))), "NATIVE_REPLAY");
        return sample;
    }

    private static ObjectNode convert(String format, String date, byte[] definition, byte[] manifest, String pin,
                                      byte[] input, byte[] identities, String expected, boolean encoding) {
        ScopedMappings.options(format, "extended", date, definition);
        require(input != null && input.length <= JsonIO.MAX_BYTES && manifest != null && manifest.length <= JsonIO.MAX_BYTES,
                "INVALID_INPUT");
        require(encoding || identities != null && identities.length <= JsonIO.MAX_BYTES, "INVALID_INPUT");
        String contextHash = encoding ? "" : Bridge.sha256(identities);
        String target = format.equals("sdc") ? "QuestionnaireResponse" : "ITEM_TREE";
        var review = new ScopedReview(encoding ? "encode" : "decode", format, "extended", date, "clinical",
                input, Bridge.sha256(manifest), POLICY, "|" + Bridge.sha256(definition) + "|" + contextHash);
        review.report.put("standard", format.equals("sdc") ? "FHIR R4 4.0.1 QuestionnaireResponse, in progress"
                        : "openEHR ITS-XML 1.0.2 ITEM_TREE fragment")
                .put("dataType", target).put("definitionNativeSha256", Bridge.sha256(definition));
        try {
            var pair = AbsenceMappings.open(definition, manifest, pin, format);
            byte[] data;
            ObjectNode sample;
            JsonNode external;
            if (encoding) {
                validate(pair, input);
                sample = (ObjectNode)JsonIO.parse(input);
                data = write(pair, new AbsenceOccurrences(pair).write(sample));
                external = context(pair, sample, data);
                var encoded = compact(external);
                contextHash = Bridge.sha256(encoded);
                require(sample.equals(read(pair, data, JsonIO.parse(encoded))), "SAMPLE_ORDER");
            } else {
                require(contextHash.equals(expected), "CONTEXT_LOCK");
                external = JsonIO.parse(identities);
                data = input;
                sample = read(pair, data, external);
            }
            review.identity(pair.model());
            review.report.put("contextSha256", contextHash).put("sampleSha256", external.get("sampleSha256").asText())
                    .put("nativeSha256", Bridge.sha256(data)).put("occurrences", sample.get("occurrences").size())
                    .put("verifiedClinicalBindings", 0).put("sampleDeclarationsEqual", true);
            review.issue("SYNTHETIC_REVIEW", "", pair.sdc()
                    ? "In-progress synthetic response only. No submission, completion claim or clinical approval."
                    : "Synthetic ITEM_TREE only. No Composition, composer, encounter or commit was generated.");
            review.issue("IDENTITY_CONTEXT", "/occurrences", "Retain both exact pairs. Occurrence identifiers, subject, event times and provenance require the pinned context in row order.");
            review.issue("EXPLICIT_STATE", "/occurrences", "Each reviewed group has exactly one selection. A true marker selects its declared state. A clinical false remains an answer.");
            var result = review.finish("review");
            if (encoding) {
                result.set("native", AbsenceMappings.value(format, data));
                result.set("context", external);
            } else result.set("sample", sample);
            return ScopedMappings.bounded(result);
        } catch (IllegalArgumentException failure) {
            return review.blocked(ScopedMappings.reason(failure), "/occurrences");
        }
    }

    public static ObjectNode encode(String format, String date, byte[] definition, byte[] manifest, String pin, byte[] sample) {
        return convert(format, date, definition, manifest, pin, sample, null, null, true);
    }

    public static ObjectNode decode(String format, String date, byte[] definition, byte[] manifest, String pin,
                                    byte[] data, byte[] context, String contextPin) {
        return convert(format, date, definition, manifest, pin, data, context, contextPin, false);
    }

    public static byte[] extract(byte[] definition, byte[] manifest, String pin, byte[] sample, byte[] receipt, String part) {
        var r = JsonIO.parse(receipt).path("report");
        var replay = encode(r.path("format").asText(), r.path("date").asText(), definition, manifest, pin, sample);
        return AbsenceMappings.extractPart(receipt, replay, part, "context");
    }
}
