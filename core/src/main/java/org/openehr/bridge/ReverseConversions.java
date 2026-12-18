package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.nio.file.Path;
import java.time.LocalDate;
import java.util.*;

import static java.nio.charset.StandardCharsets.UTF_8;

/** Generic answer storage proposals. A standalone Questionnaire cannot authorize clinical reuse. */
public final class ReverseConversions {
    public static final String VERSION = "r4-generic-storage-0.1.0";
    public static final String POLICY_SHA256 = "f28dfac6e9fdeeb844951b2a1ea7779a327e71f709812b4ccfbddc5b6ff5e9fa";
    private ReverseConversions() {}

    public static ObjectNode convert(byte[] source, String mode, String date) {
        if (!"strict".equals(mode) && !"extended".equals(mode)) throw new IllegalArgumentException("mode");
        try {
            if (date == null || !date.matches("[0-9]{4}-[0-9]{2}-[0-9]{2}") || LocalDate.parse(date).getYear() < 1)
                throw new IllegalArgumentException("date");
        } catch (java.time.DateTimeException ex) { throw new IllegalArgumentException("date"); }
        var policy = loadPolicy();
        var imported = FhirR4Importer.importQuestionnaire(source);
        var proposal = GenericStorage.project(imported, policy);
        var issues = new ArrayList<>(imported.issues());
        issues.addAll(proposal.issues());
        String root = imported.model().path("id").asText();
        issues.add(new ConversionIssue(root, "structure", "GENERIC_STORAGE_NEEDS_CLINICAL_REVIEW", "", true));
        issues.add(new ConversionIssue(root, "context", "SUBJECT_TIMING_AND_AUTHOR_UNRESOLVED", "", true));
        OptDraftExporter.Result opt = null;
        if (proposal.targets().isEmpty()) {
            issues.add(new ConversionIssue(root, "structure", "NO_PROJECTABLE_ANSWERS", "", true));
        } else if (mode.equals("extended")) {
            opt = OptDraftExporter.export(proposal.model());
            issues.addAll(opt.issues());
        }
        boolean emitted = opt != null && opt.xml() != null && opt.issues().isEmpty();
        boolean strict = mode.equals("strict");
        // Strict requests return the original form-only canonical import, without speculative clinical edges.
        var model = strict ? imported.model() : proposal.model();
        var result = JsonIO.MAPPER.createObjectNode().put("schemaVersion", "0.1.0");
        result.set("canonical", model);
        var manifest = result.putObject("manifest").putArray("items");
        int count = 0;
        for (var item : model.at("/form/items")) {
            String id = item.get("id").asText();
            var candidate = proposal.targets().get(id);
            boolean mapped = emitted && candidate != null;
            var row = manifest.addObject().put("formId", id).put("linkId", item.get("linkId").asText())
                    .put("pointer", item.at("/sourceRefs/0/pointer").asText())
                    .put("required", item.path("required").asBoolean())
                    .put("disposition", mapped ? "projected" : "metadata-only")
                    .put("classification", mapped ? candidate.classification() : "metadata");
            if (mapped) {
                count++;
                row.put("targetId", candidate.id()).put("nodeId", candidate.nodeId())
                        .put("rmClass", candidate.rmClass()).put("path", candidate.path());
            } else {
                issues.add(new ConversionIssue(id, "structure", item.path("required").asBoolean()
                        ? "UNMAPPED_REQUIRED_ITEM" : "ITEM_NOT_EMITTED", row.get("pointer").asText(), item.path("required").asBoolean()));
            }
        }
        if (issues.size() > 4096) throw new IllegalArgumentException("issue-limit");

        String digest = model.at("/sources/0/sha256").textValue();
        var report = result.putObject("report");
        String identity = String.join("|", VERSION, POLICY_SHA256, digest, mode, date);
        report.put("id", "reverse-" + Bridge.sha256(identity.getBytes(UTF_8)).substring(0,32));
        report.put("engineVersion", VERSION).put("date", date).put("mode", mode)
                .put("strategy", "generic-storage").put("status", emitted ? "review" : "blocked");
        report.putObject("mappingPolicy").put("id", policy.path("id").asText())
                .put("version", policy.path("version").asText()).put("sha256", POLICY_SHA256);
        report.set("source", model.at("/sources/0").deepCopy());
        report.set("target", policy.path("target").deepCopy());
        report.put("canonicalSha256", Bridge.sha256(Conversions.compact(model)));
        if (emitted) {
            var target = result.putObject("opt").put("templateId", opt.templateId()).put("status", "draft")
                    .put("sha256", Bridge.sha256(opt.xml().getBytes(UTF_8)));
            target.put("xml", opt.xml());
        }
        var coverage = report.putObject("coverage");
        coverage.putObject("structural").put("total", manifest.size()).put("projected", count)
                .put("metadataOnly", manifest.size() - count);
        coverage.putObject("semantic").put("status", "not-assessed");
        report.set("losses", JsonIO.MAPPER.valueToTree(issues));
        report.putArray("reviewRequired").add("ENTRY_ROLE").add("MISSINGNESS_AND_REPETITION")
                .add("CONCEPTS_AND_UNITS").add("CONTEXT").add("SOURCE_CONSTRAINTS");
        report.putObject("validation").put("status", "not-run");
        report.putArray("conformanceClaims");
        if (Conversions.compact(result).length > JsonIO.MAX_BYTES) throw new IllegalArgumentException("output-limit");
        if (!SchemaChecks.validate("reverse", result).isEmpty()) throw new IllegalStateException("reverse-envelope");
        return result;
    }

    public static boolean verify(byte[] source, byte[] envelope) {
        try { verified(source, envelope); return true; }
        catch (RuntimeException ex) { return false; }
    }

    private static JsonNode verified(byte[] source, byte[] envelope) {
        var candidate = JsonIO.parse(envelope);
        if (!SchemaChecks.validate("reverse", candidate).isEmpty()) throw new IllegalArgumentException("shape");
        var report = candidate.path("report");
        var regenerated = convert(source, report.path("mode").asText(), report.path("date").asText());
        if (!regenerated.equals(candidate)) throw new IllegalArgumentException("replay");
        return regenerated;
    }

    /** The only raw XML export route in the CLI. Blocked input has no target. */
    public static String exportOpt(byte[] source, byte[] envelope) {
        var xml = verified(source, envelope).at("/opt/xml");
        if (!xml.isTextual()) throw new IllegalArgumentException("no-draft");
        return xml.textValue();
    }

    public static String explain(byte[] source, byte[] envelope) {
        var result = verified(source, envelope);
        var report = result.path("report");
        var coverage = report.at("/coverage/structural");
        var text = new StringBuilder("# Draft storage review\n\n");
        text.append("The ").append(report.path("mode").asText()).append(" conversion on ")
                .append(report.path("date").asText()).append(" returned **").append(report.path("status").asText())
                .append("**. It projected ").append(coverage.path("projected").asInt()).append("/")
                .append(coverage.path("total").asInt()).append(" form items.\n\n")
                .append("FHIR R4 4.0.1 source SHA-256 \u0060").append(report.at("/source/sha256").asText())
                .append("\u0060. Engine \u0060").append(VERSION).append("\u0060.\n\n");
        if (result.has("opt")) {
            text.append("The unmanaged XML v1 OPT \u0060").append(result.at("/opt/templateId").asText())
                    .append("\u0060 stores answers in a proposed EVALUATION. The entry role, subject, timing, ")
                    .append("missingness, terminology and repetition rules need clinical review.\n\n");
        } else {
            text.append("No OPT was issued. Generic storage requires assumptions beyond the source form.\n\n");
        }
        text.append("Semantic equivalence remains unassessed. Independent validation is a separate step. ")
                .append("The following source locations require review.\n\n")
                .append("| Source item | Required | Draft value or group | Review |\n|---|---|---|---|\n");
        for (var row : result.at("/manifest/items")) {
            text.append("| ").append(row.path("pointer").asText()).append(" | ")
                    .append(row.path("required").asBoolean() ? "yes" : "no").append(" | ")
                    .append(row.path("rmClass").asText("withheld")).append(" | ")
                    .append(row.path("classification").asText()).append(" |\n");
        }
        for (var issue : report.path("losses")) {
            if (result.has("opt") && issue.path("code").asText().equals("OPTIONAL_ITEM_REQUIRED_IF_CLUSTER_PRESENT")) {
                text.append("\n**Review the change at ").append(issue.path("pointer").asText())
                        .append(".** This optional item is the only one left in its group. ")
                        .append("The draft requires it whenever the parent CLUSTER is present.\n");
            }
        }
        var counts = new TreeMap<String,Integer>();
        for (var issue : report.path("losses")) counts.merge(issue.path("code").asText(), 1, Integer::sum);
        text.append("\n| Diagnostic | Count |\n|---|---:|\n");
        counts.forEach((code,n) -> text.append("| ").append(code).append(" | ").append(n).append(" |\n"));
        return text.toString();
    }

    private static JsonNode loadPolicy() {
        try {
            var file = Path.of(System.getProperty("bridge.reversePolicy", "mappings/openehr/r4-generic-storage.json"));
            byte[] bytes = JsonIO.read(file);
            if (!POLICY_SHA256.equals(Bridge.sha256(bytes))) throw new IllegalArgumentException();
            return JsonIO.parse(bytes);
        } catch (Exception ex) { throw new IllegalArgumentException("policy-lock"); }
    }
}
