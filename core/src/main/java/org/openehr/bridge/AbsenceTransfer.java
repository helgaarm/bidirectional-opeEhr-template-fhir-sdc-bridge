package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.util.Arrays;
import java.util.List;
import java.util.Set;
import static java.nio.charset.StandardCharsets.UTF_8;
import static org.openehr.bridge.Conversions.compact;
import static org.openehr.bridge.ScopedManifest.require;

/** All four legs pass before either output pair is available. Inputs are caller-owned synthetic bytes. */
public final class AbsenceTransfer {
    private AbsenceTransfer() {}

    public record Inputs(byte[] definition, byte[] manifest, String manifestPin,
                         byte[] data, byte[] context, String contextPin) {
        public Inputs {
            for (var bytes : List.of(definition, manifest, data, context))
                require(bytes.length <= JsonIO.MAX_BYTES, "INVALID_INPUT");
        }
    }

    private static byte[] bytes(JsonNode node) {
        return node.isTextual() ? node.textValue().getBytes(UTF_8) : compact(node);
    }

    private static ObjectNode refused(ScopedReview summary, String leg, JsonNode report) {
        String code = report.at("/issues/0/code").asText("INVALID_INPUT");
        summary.report.put("failedOperation", leg).set("failure", report);
        return summary.blocked(code, "/failure/issues");
    }

    public static ObjectNode transfer(Inputs input, String format, String mode, String date, String layout) {
        return transfer(input, format, mode, date, layout, null, false);
    }

    public static ObjectNode transferRecord(Inputs input, String format, String mode, String date, String layout,
                                            byte[] execution, String executionPin) {
        return transfer(input, format, mode, date, layout, new AbsenceExecution(execution, executionPin), false);
    }

    /** Same record, with a reproducible additional narrative required on the response side. */
    public static ObjectNode transferNarrative(Inputs input, String format, String mode, String date, String layout,
                                              byte[] execution, String executionPin) {
        return transfer(input, format, mode, date, layout, new AbsenceExecution(execution, executionPin), true);
    }

    private static ObjectNode transfer(Inputs input, String format, String mode, String date, String layout,
                                       AbsenceExecution execution, boolean narrated) {
        ScopedMappings.options(format, mode, date, input.definition());
        require(Set.of("authored", "clinical", "clinical-order").contains(layout), "LAYOUT");
        String target = format.equals("sdc") ? "opt" : "sdc";
        boolean record = execution != null;
        String policy = narrated ? AbsenceSamples.NARRATIVE_POLICY : record ? AbsenceExecution.POLICY : AbsenceBranch.POLICY;
        var summary = new ScopedReview("transfer", format, mode, date, layout, input.definition(),
                Bridge.sha256(input.manifest()), policy,
                "|" + Bridge.sha256(input.data()) + "|" + Bridge.sha256(input.context())
                        + (record ? "|" + execution.hash : ""));
        if (record) execution.describe(summary);
        summary.report.put("targetFormat", target).put("contextSha256", Bridge.sha256(input.context()))
                .put("sourceDataSha256", Bridge.sha256(input.data()));
        var imported = AbsenceMappings.importModel(input.definition(), input.manifest(), input.manifestPin(), format, mode, date);
        if (!imported.has("model")) return refused(summary, "import", imported.get("report"));
        // The execution header belongs to openEHR. Narrative is an explicit FHIR policy only.
        var decoded = AbsenceSamples.decode(format, date, input.definition(), input.manifest(), input.manifestPin(),
                input.data(), input.context(), input.contextPin(), format.equals("opt") ? execution : null,
                narrated && format.equals("sdc"));
        if (!decoded.has("sample")) return refused(summary, "decode", decoded.get("report"));
        var model = imported.get("model");
        var sample = decoded.get("sample");
        var projection = AbsenceMappings.project(compact(model), target, mode, date, layout);
        if (!projection.has("native")) return refused(summary, "project", projection.get("report"));
        var encoding = AbsenceSamples.encode(target, date, bytes(projection.get("native")), compact(projection.get("manifest")),
                projection.at("/report/manifestSha256").asText(), compact(sample), target.equals("opt") ? execution : null,
                narrated && target.equals("sdc"));
        if (!encoding.has("native")) return refused(summary, "encode", encoding.get("report"));
        summary.identity(model);
        if (!summary.report.get("definitionSha256").equals(projection.at("/report/definitionSha256"))
                || !decoded.at("/report/sampleSha256").equals(encoding.at("/report/sampleSha256")))
            return summary.blocked("TRANSFER_CHANGED", "");
        summary.report.put("declaredPropertiesEqual", true).put("sampleDeclarationsEqual", true)
                .put("verifiedClinicalBindings", 0).put("sampleSha256", decoded.at("/report/sampleSha256").asText())
                .put("targetNativeSha256", projection.at("/report/nativeSha256").asText())
                .put("targetManifestSha256", projection.at("/report/manifestSha256").asText())
                .put("targetDataSha256", encoding.at("/report/nativeSha256").asText())
                .put("targetContextSha256", encoding.at("/report/contextSha256").asText());
        if (record) {
            AbsenceExecution.explain(summary);
            if (narrated) AbsenceSamples.explainNarrative(summary);
            summary.report.put("sourceDataType", decoded.at("/report/dataType").asText())
                    .put("targetDataType", encoding.at("/report/dataType").asText());
        } else summary.issue("SYNTHETIC_TRANSFER", "", "Both external pairs are required. Native identifiers and wrappers change. "
                    + "An in-progress QuestionnaireResponse and an ITEM_TREE fragment cannot supply a complete clinical record.");
        summary.report.set("incoming", imported.get("report"));
        summary.report.set("decoded", decoded.get("report"));
        summary.report.set("outgoing", projection.get("report"));
        summary.report.set("encoded", encoding.get("report"));
        var out = summary.finish("review");
        out.set("model", model);
        out.set("sample", sample);
        out.set("definition", projection.get("native"));
        out.set("manifest", projection.get("manifest"));
        out.set("data", encoding.get("native"));
        out.set("context", encoding.get("context"));
        try { return ScopedMappings.bounded(out); }
        catch (IllegalArgumentException ex) {
            summary.report.remove(List.of("incoming", "decoded", "outgoing", "encoded"));
            return summary.blocked("REVIEW_SIZE_LIMIT", "");
        }
    }

    public static byte[] extract(Inputs input, byte[] receipt, String part) {
        return extract(input, receipt, part, null, false);
    }

    public static byte[] extractRecord(Inputs input, byte[] execution, String executionPin, byte[] receipt, String part) {
        return extract(input, receipt, part, new AbsenceExecution(execution, executionPin), false);
    }

    public static byte[] extractNarrative(Inputs input, byte[] execution, String executionPin, byte[] receipt, String part) {
        return extract(input, receipt, part, new AbsenceExecution(execution, executionPin), true);
    }

    private static byte[] extract(Inputs input, byte[] receipt, String part, AbsenceExecution execution, boolean narrated) {
        var r = JsonIO.parse(receipt).path("report");
        var result = transfer(input, r.path("format").asText(), r.path("mode").asText(),
                r.path("date").asText(), r.path("layout").asText(), execution, narrated);
        require(Arrays.equals(receipt, compact(result)), "CHANGED_RESULT");
        require(result.has("model"), "BLOCKED");
        require(Set.of("model", "sample", "definition", "manifest", "data", "context").contains(part), "INVALID_PART");
        return bytes(result.get(part));
    }
}
