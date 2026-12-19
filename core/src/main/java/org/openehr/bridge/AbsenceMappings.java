package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.util.Arrays;
import java.util.Set;
import static java.nio.charset.StandardCharsets.UTF_8;
import static org.openehr.bridge.Conversions.compact;
import static org.openehr.bridge.ScopedManifest.require;

/** Opt-in review of a closed set of Boolean alternatives. Never infer absence from an omitted child. */
public final class AbsenceMappings {
    private AbsenceMappings() {}

    record Pair(String format, ObjectNode model, ObjectNode facts, ObjectNode manifest, String pin) {
        JsonNode branch() { return manifest.get("branch"); }
        JsonNode structure() { return manifest.get("structure"); }
        boolean sdc() { return format.equals("sdc"); }
        void document(ScopedReview review) {
            review.identity(model);
            review.report.put("manifestSha256", pin).put("structureSha256", structure().get("definitionSha256").asText())
                    .put("technicalNodes", branch().get("markers").size());
            review.report.set("markers", branch().get("markers"));
            review.account(model, structure(), branch());
        }
    }

    private static String layout(String format) { return format.equals("sdc") ? "clinical-order" : "clinical"; }

    static Pair open(byte[] artifact, byte[] companion, String pin, String format) {
        require(companion != null && companion.length <= JsonIO.MAX_BYTES, "MAPPING_REQUIRED");
        require(Bridge.sha256(companion).equals(pin), "MANIFEST_LOCK");
        var parsed = JsonIO.parse(companion);
        require(SchemaChecks.validate("absence-manifest", parsed).isEmpty(), "MANIFEST_SCHEMA");
        var manifest = (ObjectNode)parsed;
        var structure = manifest.get("structure");
        require("projection".equals(structure.path("origin").asText())
                && layout(format).equals(structure.path("layout").asText()), "PROVENANCE_CONFLICT");
        var facts = ScopedMappings.read(format, artifact);
        var structural = ScopedManifest.join(format, artifact, facts, structure);
        var clinical = AbsenceBranch.collapse(structural, manifest);
        return new Pair(format, clinical, facts, manifest, pin);
    }

    public static ObjectNode project(byte[] source, String format, String mode, String date, String layout) {
        ScopedMappings.options(format, mode, date, source);
        require(Set.of("clinical-order", "authored", "clinical").contains(layout), "LAYOUT");
        var review = new ScopedReview("project", format, mode, date, layout, source, "", AbsenceBranch.POLICY, "");
        try {
            var parsed = JsonIO.parse(source);
            var errors = Bridge.validate("authoring", parsed);
            if (!errors.isEmpty()) return review.blocked(errors.getFirst().code(), errors.getFirst().path());
            require(ClinicalRules.applies(parsed), "SCOPED_DEFINITION_REQUIRED");
            var model = (ObjectNode)parsed;
            review.identity(model);
            if (mode.equals("strict")) return review.blocked("STRICT_REQUIRES_NATIVE", "/context");
            if (!layout(format).equals(layout)) return review.blocked("LAYOUT", "/presentation");
            var expansion = AbsenceBranch.expand(model);
            var structure = expansion.structure();
            byte[] artifact = format.equals("sdc")
                    ? compact(ScopedFhir.write(Authoring.proposeView(structure)))
                    : ScopedOpt.write(structure, ScopedManifest.clinicalHash(structure)).getBytes(UTF_8);
            var facts = ScopedMappings.read(format, artifact);
            var inner = ScopedManifest.split(structure, facts, Bridge.sha256(artifact), format, layout, "projection");
            var manifest = AbsenceBranch.manifest(model, expansion, inner);
            byte[] data = compact(manifest);
            var checked = open(artifact, data, Bridge.sha256(data), format);
            require(model.equals(checked.model()), "DEFINITION_CHANGED");
            review.nativeFacts(facts, Bridge.sha256(artifact));
            checked.document(review);
            review.report.put("declaredPropertiesEqual", true);
            var result = review.finish("review");
            result.set("native", value(format, artifact));
            result.set("manifest", manifest);
            return ScopedMappings.bounded(result);
        } catch (IllegalArgumentException failure) {
            return review.blocked(ScopedMappings.reason(failure), "/clinical");
        }
    }

    public static ObjectNode importModel(byte[] artifact, byte[] companion, String pin,
                                         String format, String mode, String date) {
        ScopedMappings.options(format, mode, date, artifact);
        var review = new ScopedReview("import", format, mode, date, layout(format), artifact,
                companion == null ? "" : Bridge.sha256(companion), AbsenceBranch.POLICY, "");
        try {
            var pair = open(artifact, companion, pin, format);
            if (mode.equals("strict")) return review.blocked("STRICT_REQUIRES_NATIVE", "/context");
            review.nativeFacts(pair.facts(), Bridge.sha256(artifact));
            pair.document(review);
            review.report.put("definitionHashMatched", true);
            var result = review.finish("review");
            result.set("model", pair.model());
            return ScopedMappings.bounded(result);
        } catch (IllegalArgumentException failure) {
            return review.blocked(ScopedMappings.reason(failure), "/manifest");
        }
    }

    static JsonNode value(String format, byte[] data) {
        return format.equals("sdc") ? JsonIO.parse(data) : JsonIO.MAPPER.getNodeFactory().textNode(new String(data, UTF_8));
    }

    static byte[] extractPart(byte[] receipt, ObjectNode replay, String part, String evidence) {
        require(Arrays.equals(receipt, compact(replay)), "CHANGED_RESULT");
        require("review".equals(replay.at("/report/status").asText()), "BLOCKED");
        require(part.equals("native") || part.equals(evidence), "INVALID_PART");
        var value = replay.get(part);
        return value.isTextual() ? value.textValue().getBytes(UTF_8) : compact(value);
    }

    public static byte[] extract(byte[] source, byte[] receipt, String part) {
        var r = JsonIO.parse(receipt).path("report");
        var replay = project(source, r.path("format").asText(), r.path("mode").asText(),
                r.path("date").asText(), r.path("layout").asText());
        return extractPart(receipt, replay, part, "manifest");
    }
}
