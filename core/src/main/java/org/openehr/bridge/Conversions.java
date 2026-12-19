package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;

/** Local deterministic orchestration; import, canonical checks and export remain separate adapters. */
public final class Conversions {
    public static final String VERSION = "web-template-r4-0.1.0";
    public static final String POLICY_SHA256 = "31f5857aae3037e9ca33bfae82c88a6e220c940cd703aa7d71cef6dab5e89519";
    private Conversions() {}

    public static ObjectNode convert(byte[] source, String mode, String date) {
        if (!"strict".equals(mode) && !"extended".equals(mode)) throw new IllegalArgumentException("mode");
        try {
            if (date == null || !date.matches("[0-9]{4}-[0-9]{2}-[0-9]{2}") || LocalDate.parse(date).getYear() < 1)
                throw new IllegalArgumentException("date");
        } catch (java.time.DateTimeException ex) { throw new IllegalArgumentException("date"); }
        verifyPolicy();
        var imported = WebTemplateImporter.importTemplate(source);
        var model = imported.model();
        if (!Bridge.validate("model", model).isEmpty()) throw new IllegalArgumentException("invalid-normalization");
        var exported = FhirR4Exporter.export(model);
        var issues = new ArrayList<>(imported.issues());
        issues.addAll(exported.issues());
        if (issues.size() > 4096) throw new IllegalArgumentException("issue-limit");
        // Web Template is not a complete RM/OPT model. Absence of this guard is an implementation error.
        if (issues.stream().noneMatch(i -> i.code().equals("WEB_TEMPLATE_RM_INCOMPLETE")))
            throw new IllegalStateException("missing-scope-guard");
        boolean blocked = exported.questionnaire() == null || mode.equals("strict") && !issues.isEmpty();

        var result = JsonIO.MAPPER.createObjectNode();
        result.put("schemaVersion", "0.1.0");
        result.set("canonical", model);
        var manifest = result.putObject("manifest").putArray("nodes");
        var mappings = new HashMap<String, FhirR4Exporter.Mapping>();
        var links = new HashSet<String>();
        for (var mapping : exported.mappings()) {
            if (mappings.put(mapping.sourceId(), mapping) != null || !links.add(mapping.linkId()))
                throw new IllegalStateException("ambiguous-output");
        }
        var ids = new HashSet<String>();
        int projected = 0;
        for (var node : model.path("clinical").path("nodes")) {
            String id = node.path("id").asText();
            ids.add(id);
            var row = manifest.addObject();
            row.put("sourceId", id);
            row.put("pointer", node.path("sourceRefs").path(0).path("pointer").asText());
            row.put("rmType", node.path("rmClass").asText());
            var mapping = mappings.get(id);
            boolean emitted = !blocked && mapping != null;
            row.put("disposition", emitted ? "projected" : "metadata-only");
            if (emitted) {
                projected++;
                row.put("formId", mapping.formId()); row.put("linkId", mapping.linkId()); row.put("type", mapping.type());
            }
        }
        if (!ids.containsAll(mappings.keySet())) throw new IllegalStateException("orphan-output");
        ids.add(model.path("id").asText());
        for (var issue : issues) if (!ids.contains(issue.sourceId())) throw new IllegalStateException("orphan-loss");

        String sourceHash = Bridge.sha256(source);
        var report = result.putObject("report");
        report.put("id", "conversion-" + Bridge.sha256((VERSION + ":" + POLICY_SHA256 + ":" + sourceHash + ":" + mode + ":" + date)
            .getBytes(StandardCharsets.UTF_8)).substring(0, 32));
        report.put("date", date); report.put("engineVersion", VERSION);
        report.putObject("mappingPolicy").put("id", "web-template-r4").put("version", "0.1.0").put("sha256", POLICY_SHA256);
        report.putObject("source").put("format", "openEHR-WebTemplate").put("version", "2.3").put("sha256", sourceHash)
            .put("templateId", model.path("sources").path(0).path("artifactId").asText());
        var target = report.putObject("target").put("format", "FHIR-Questionnaire").put("version", "4.0.1");
        report.put("canonicalSha256", Bridge.sha256(compact(model)));
        if (!blocked) {
            result.set("questionnaire", exported.questionnaire());
            target.put("sha256", Bridge.sha256(compact(exported.questionnaire())));
        }
        report.put("status", blocked ? "blocked" : "review"); report.put("mode", mode);
        var coverage = report.putObject("coverage");
        coverage.putObject("structural").put("total", manifest.size()).put("projected", projected).put("metadataOnly", manifest.size() - projected);
        coverage.putObject("semantic").put("status", "not-assessed");
        report.set("losses", JsonIO.MAPPER.valueToTree(issues));
        report.putObject("validation").put("status", "not-run");
        report.putArray("conformanceClaims");
        ConversionWarning.attach(report);
        if (compact(result).length > JsonIO.MAX_BYTES || !SchemaChecks.validate("conversion", result).isEmpty())
            throw new IllegalStateException("invalid-conversion-envelope");
        return result;
    }

    /** Recompute against exact source bytes; do not trust self-reported coverage or digests. */
    public static boolean verify(byte[] source, byte[] envelope) {
        try {
            var candidate = JsonIO.parse(envelope);
            if (!SchemaChecks.validate("conversion", candidate).isEmpty()) return false;
            return candidate.equals(convert(source, candidate.path("report").path("mode").asText(), candidate.path("report").path("date").asText()));
        } catch (Exception ex) { return false; }
    }

    public static ObjectNode inspect(byte[] source) {
        var imported = WebTemplateImporter.importTemplate(source);
        if (!Bridge.validate("model", imported.model()).isEmpty()) throw new IllegalArgumentException("invalid-normalization");
        var result = JsonIO.MAPPER.createObjectNode();
        result.put("format", "openEHR-WebTemplate").put("version", "2.3").put("sourceSha256", Bridge.sha256(source));
        result.put("clinicalNodes", imported.model().path("clinical").path("nodes").size());
        result.put("formItems", imported.model().path("form").path("items").size());
        result.set("issues", JsonIO.MAPPER.valueToTree(imported.issues()));
        return result;
    }

    /** Human-readable report, generated only after replay verification. No source labels are interpolated. */
    public static String explain(byte[] source, byte[] envelope) {
        if (!verify(source, envelope)) throw new IllegalArgumentException("replay-failed");
        var report=JsonIO.parse(envelope).path("report");
        var coverage=report.path("coverage").path("structural");
        var counts=new java.util.TreeMap<String,Integer>();
        int required=0;
        for(var issue:report.path("losses")) {
            counts.merge(issue.path("code").asText(),1,Integer::sum);
            if(issue.path("required").asBoolean())required++;
        }
        var text=new StringBuilder("# Conversion report\n\n");
        text.append("**Warning.** ").append(ConversionWarning.TEXT).append("\n\n");
        text.append("Conversion: ").append(report.path("id").asText()).append("\n\n")
            .append("Status: **").append(report.path("status").asText()).append("**; mode: ")
            .append(report.path("mode").asText()).append("; date: ").append(report.path("date").asText()).append(".\n\n")
            .append("Web Template 2.3 → base FHIR R4 4.0.1. Engine: ").append(VERSION).append(".\n\n")
            .append("Source SHA-256: `").append(report.path("source").path("sha256").asText()).append("`.\n\n")
            .append("Mapping policy: web-template-r4 0.1.0; SHA-256: `").append(POLICY_SHA256).append("`.\n\n")
            .append("Projected source nodes: ").append(coverage.path("projected").asInt()).append("/")
            .append(coverage.path("total").asInt()).append("; metadata only: ").append(coverage.path("metadataOnly").asInt())
            .append(". These counts do not measure clinical equivalence.\n\n")
            .append("Semantic equivalence is not assessed. Independent validation is not run by conversion.\n\n")
            .append("Loss/unresolved-information entries: ").append(report.path("losses").size())
            .append("; required-source or safety entries: ").append(required).append(".\n\n")
            .append("| Diagnostic | Entries |\n|---|---:|\n");
        counts.forEach((code,count)->text.append("| ").append(code).append(" | ").append(count).append(" |\n"));
        text.append("\nThe JSON envelope provides the source or canonical pointer for each entry, retained constructs and mapping manifest. A draft requires review; strict mode emits no Questionnaire.\n");
        return text.toString();
    }

    public static byte[] compact(JsonNode value) {
        try { return JsonIO.MAPPER.writeValueAsBytes(value); }
        catch (Exception ex) { throw new IllegalArgumentException("invalid-json-tree"); }
    }

    private static void verifyPolicy() {
        try {
            var file = Path.of(System.getProperty("bridge.policy", "mappings/openehr/web-template-r4.json"));
            if (!POLICY_SHA256.equals(Bridge.sha256(JsonIO.read(file)))) throw new IllegalArgumentException("policy-lock");
        } catch (Exception ex) { throw new IllegalArgumentException("policy-lock"); }
    }
}
