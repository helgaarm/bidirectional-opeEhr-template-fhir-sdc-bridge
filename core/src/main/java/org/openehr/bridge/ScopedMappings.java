package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.time.LocalDate;
import java.util.*;

import static java.nio.charset.StandardCharsets.UTF_8;
import static org.openehr.bridge.ScopedManifest.require;

/** Opt-in, local engineering review of definition mappings. Never emits a clinical record. */
public final class ScopedMappings {
    private static final String NARRATIVE_POLICY = "scoped-narrative/1.0.0";

    private ScopedMappings() {}

    static void options(String format, String mode, String date, byte[] input) {
        require(Set.of("sdc", "opt").contains(format) && Set.of("strict", "extended").contains(mode)
                && date.matches("[0-9]{4}-[0-9]{2}-[0-9]{2}") && LocalDate.parse(date).getYear() > 0
                && input != null && input.length <= JsonIO.MAX_BYTES, "INVALID_OPTIONS");
    }

    static ObjectNode read(String format, byte[] bytes) {
        return format.equals("sdc") ? ScopedFhir.read(bytes) : ScopedOpt.read(bytes);
    }

    static String reason(IllegalArgumentException failure) {
        String code = failure.getMessage();
        // Parser and provider messages may contain identifiers or input bytes.
        return code != null && code.matches("[A-Z][A-Z0-9_]{1,63}") ? code : "INVALID_INPUT";
    }

    static ObjectNode bounded(ObjectNode result) {
        // An XML string can exceed the JSON reader's string limit even in a small envelope.
        try { JsonIO.parse(Conversions.compact(result)); }
        catch (IllegalArgumentException ex) { throw new IllegalArgumentException("REVIEW_SIZE_LIMIT"); }
        return result;
    }

    public static ObjectNode project(byte[] source, String format, String mode, String date) {
        return project(source, format, mode, date, format.equals("sdc") ? "authored" : "clinical");
    }

    /** Publish a pair only after reading the target afresh and comparing the entire joined definition. */
    public static ObjectNode project(byte[] source, String format, String mode, String date, String layout) {
        options(format, mode, date, source);
        boolean sdc = format.equals("sdc");
        require(sdc ? Set.of("authored", "clinical-order").contains(layout) : "clinical".equals(layout), "LAYOUT");
        var review = new ScopedReview("project", format, mode, date, layout, source, "");
        try {
            var model = JsonIO.parse(source);
            var errors = Bridge.validate("authoring", model);
            if (!errors.isEmpty()) {
                var error = errors.getFirst();
                return review.blocked(error.code(), error.path());
            }
            require(ClinicalRules.applies(model), "SCOPED_DEFINITION_REQUIRED");
            require(!AbsenceBranch.reserved(model), "ABSENCE_POLICY_REQUIRED");
            review.identity(model);
            if (mode.equals("strict")) return review.blocked("STRICT_REQUIRES_NATIVE", "/context");
            JsonNode target;
            byte[] artifact;
            if (sdc) {
                boolean propose = layout.equals("clinical-order");
                if (propose != model.get("presentation").isEmpty()) return review.blocked("LAYOUT", "/presentation");
                int i = 0;
                for (var n : model.get("clinical")) {
                    String path = "/clinical/" + i++;
                    boolean group = n.has("collection");
                    boolean required = n.at("/occurs/min").intValue() > 0 && (group || !ClinicalRules.nullable(n));
                    if (group && required && (!n.at("/collection/required").booleanValue()
                            || n.at("/collection/count/min").intValue() < 1))
                        return review.blocked("FHIR_EMPTY_GROUP", path + "/collection");
                    if (!required && n.at("/occurs/max").intValue() > 1)
                        return review.blocked("FHIR_OPTIONAL_MAX_OCCURS", path + "/occurs/max");
                }
                target = ScopedFhir.write(propose ? Authoring.proposeView(model) : model);
                artifact = Conversions.compact(target);
            } else {
                int i = 0;
                for (var n : model.get("clinical")) {
                    if (n.has("collection") && (!n.at("/collection/required").booleanValue()
                            || n.at("/collection/count/min").intValue() < 1))
                        return review.blocked("OPT_COLLECTION", "/clinical/" + i + "/collection");
                    i++;
                }
                var xml = ScopedOpt.write(model, ScopedManifest.clinicalHash(model));
                target = JsonIO.MAPPER.getNodeFactory().textNode(xml);
                artifact = xml.getBytes(UTF_8);
            }
            var facts = read(format, artifact);
            var digest = Bridge.sha256(artifact);
            var manifest = ScopedManifest.split(model, facts, digest, format, layout, "projection");
            var rebuilt = ScopedManifest.join(format, artifact, facts, manifest);
            require(model.equals(rebuilt), "DEFINITION_CHANGED");
            review.nativeFacts(facts, digest);
            review.report.put("manifestSha256", Bridge.sha256(Conversions.compact(manifest)))
                    .put("declaredPropertiesEqual", true);
            review.account(model, manifest);
            var result = review.finish("review");
            result.set("native", target);
            result.set("manifest", manifest);
            return bounded(result);
        } catch (IllegalArgumentException failure) {
            return review.blocked(reason(failure), "");
        }
    }

    /** Inspection has no access to a binding table and cannot manufacture a ClinicalModel. */
    public static ObjectNode inspect(byte[] artifact, String format, String date) {
        options(format, "strict", date, artifact);
        var review = new ScopedReview("inspect", format, "inspect", date, "native", artifact, "");
        try {
            var facts = read(format, artifact);
            review.nativeFacts(facts, Bridge.sha256(artifact));
            review.report.put("mappingRequired", true);
            if (AbsenceBranch.reserved(facts))
                review.issue("ABSENCE_POLICY_REQUIRED", "/nodes", "Technical alternatives require the complete absence manifest.");
            review.issue("MAPPING_REQUIRED", "/context",
                    "Supply explicit identities, definitions, subject roles, effective time, scope ownership and absence policies.");
            review.issue("DOMAINS_REQUIRED", "/clinical", format.equals("sdc")
                    ? "Check collection presence, per-unit limits and occurrence counts against enabled answers."
                    : "Supply per-unit and count domains, model version and any form behaviour separately.");
            var result = review.finish("review");
            result.set("facts", facts);
            return bounded(result);
        } catch (IllegalArgumentException failure) {
            return review.blocked(reason(failure), "");
        }
    }

    private static ObjectNode join(String format, byte[] artifact, JsonNode facts, JsonNode manifest) {
        require(!AbsenceBranch.reserved(facts), "ABSENCE_POLICY_REQUIRED");
        var model = ScopedManifest.join(format, artifact, facts, manifest);
        require(!AbsenceBranch.reserved(model), "ABSENCE_POLICY_REQUIRED");
        return model;
    }

    /** Pin the exact mapping bytes from a separately reviewed record. A checksum grants no approval. */
    public static ObjectNode importModel(byte[] artifact, byte[] companion, String expectedManifestSha256,
                                         String format, String mode, String date) {
        options(format, mode, date, artifact);
        if (companion == null)
            return new ScopedReview("import", format, mode, date, "native", artifact, "")
                    .blocked("MAPPING_REQUIRED", "/context");
        require(companion.length <= JsonIO.MAX_BYTES, "INVALID_INPUT");
        String digest = Bridge.sha256(companion);
        var review = new ScopedReview("import", format, mode, date, "native", artifact, digest);
        try {
            require(digest.equals(expectedManifestSha256), "MANIFEST_LOCK");
            var manifest = JsonIO.parse(companion);
            var facts = read(format, artifact);
            var model = join(format, artifact, facts, manifest);
            review.identity(model);
            if (mode.equals("strict")) return review.blocked("STRICT_REQUIRES_NATIVE", "/context");
            review.nativeFacts(facts, Bridge.sha256(artifact));
            review.account(model, manifest);
            if ("projection".equals(manifest.get("origin").asText()))
                review.report.put("definitionHashMatched", true);
            var result = review.finish("review");
            result.set("model", model);
            return bounded(result);
        } catch (IllegalArgumentException failure) {
            return review.blocked(reason(failure), "");
        }
    }

    /** Add review text to a copy of one independent draft. Preserve and recheck the complete definition. */
    public static ObjectNode narrate(byte[] artifact, byte[] companion, String pin, String format,
                                     String mode, String date) {
        options(format, mode, date, artifact);
        require(companion == null || companion.length <= JsonIO.MAX_BYTES, "INVALID_INPUT");
        var digest = companion == null ? "" : Bridge.sha256(companion);
        var review = new ScopedReview("narrate", format, mode, date, "native", artifact, digest, NARRATIVE_POLICY, "");
        try {
            if (companion == null) return review.blocked("MAPPING_REQUIRED", "/context");
            require(digest.equals(pin), "MANIFEST_LOCK");
            require(format.equals("sdc"), "FHIR_NARRATIVE_SCOPE");
            var manifest = JsonIO.parse(companion);
            var form = ScopedFhir.parse(artifact);
            if (form.has("text")) return review.blocked("FHIR_NARRATIVE_EXISTS", "/text");
            var facts = ScopedFhir.facts(form);
            var model = join(format, artifact, facts, manifest);
            if (mode.equals("strict")) return review.blocked("STRICT_REQUIRES_NATIVE", "/context");
            require("independent".equals(manifest.get("origin").textValue()), "FHIR_NARRATIVE_SCOPE");
            var narrative = ScopedFhir.activityNarrative(facts)
                    .orElseThrow(() -> new IllegalArgumentException("FHIR_NARRATIVE_SCOPE"));
            var copy = JsonIO.MAPPER.createObjectNode();
            for (var entry : form.properties()) {
                if (entry.getKey().equals("item")) copy.set("text", narrative);
                copy.set(entry.getKey(), entry.getValue());
            }
            var encoded = Conversions.compact(copy);
            var targetHash = Bridge.sha256(encoded);
            var revised = ((ObjectNode) manifest).deepCopy().put("nativeSha256", targetHash);
            var declarations = Conversions.compact(revised);
            var reread = ScopedFhir.read(encoded);
            var rebuilt = join(format, encoded, reread, JsonIO.parse(declarations));
            require(facts.equals(reread) && model.equals(rebuilt), "DEFINITION_CHANGED");

            review.identity(model);
            review.nativeFacts(facts, Bridge.sha256(artifact));
            review.account(model, manifest);
            review.issue("QUESTIONNAIRE_NARRATIVE", "/text",
                    "The copy describes the draft questions and condition only. Keep the original pair. No answers were supplied.");
            review.report.put("targetFormat", format).put("targetNativeSha256", targetHash)
                    .put("targetManifestSha256", Bridge.sha256(declarations)).put("declaredPropertiesEqual", true);
            var result = review.finish("review");
            result.set("model", model);
            result.set("native", copy);
            result.set("manifest", revised);
            return bounded(result);
        } catch (IllegalArgumentException failure) {
            return review.blocked(reason(failure), "");
        }
    }

    public static byte[] extractNarrative(byte[] artifact, byte[] companion, String pin, byte[] receipt, String part) {
        var r = JsonIO.parse(receipt).path("report");
        var result = narrate(artifact, companion, pin, r.path("format").asText(), r.path("mode").asText(),
                r.path("date").asText());
        require(Arrays.equals(receipt, Conversions.compact(result)), "CHANGED_RESULT");
        return part(result, part);
    }

    /** Compose the two audited legs. Source wrapper identities stay in the incoming evidence. */
    public static ObjectNode transfer(byte[] artifact, byte[] companion, String pin, String format,
                                      String mode, String date, String layout) {
        String target = format.equals("sdc") ? "opt" : "sdc";
        require(target.equals("opt") ? "clinical".equals(layout)
                : Set.of("authored", "clinical-order").contains(layout), "LAYOUT");
        var incoming = importModel(artifact, companion, pin, format, mode, date);
        var review = new ScopedReview("transfer", format, mode, date, layout, artifact,
                incoming.at("/report/manifestSha256").asText());
        review.report.put("targetFormat", target);
        review.report.set("incoming", incoming.get("report"));
        if (!incoming.has("model")) return review.blocked("IMPORT_BLOCKED", "/incoming/issues");
        var model = incoming.get("model");
        review.identity(model);
        var outgoing = project(Conversions.compact(model), target, mode, date, layout);
        review.report.set("outgoing", outgoing.get("report"));
        if (!outgoing.has("native")) return review.blocked("PROJECTION_BLOCKED", "/outgoing/issues");
        require(review.report.get("definitionSha256").equals(outgoing.at("/report/definitionSha256")),
                "DEFINITION_CHANGED");
        review.issue("NEW_NATIVE_IDENTITY", "", "Keep both reports and both pairs. Source identifiers, wrappers and "
                + "native metadata remain in the incoming evidence. The target is a new review draft.");
        review.report.put("targetManifestSha256", outgoing.at("/report/manifestSha256").asText())
                .put("targetNativeSha256", outgoing.at("/report/nativeSha256").asText());
        var result = review.finish("review");
        result.set("model", model);
        result.set("native", outgoing.get("native"));
        result.set("manifest", outgoing.get("manifest"));
        try { return bounded(result); }
        catch (IllegalArgumentException ex) {
            review.report.remove(List.of("incoming", "outgoing"));
            return review.blocked("REVIEW_SIZE_LIMIT", "");
        }
    }

    public static byte[] extractTransfer(byte[] artifact, byte[] companion, String pin, byte[] receipt, String part) {
        var r = JsonIO.parse(receipt).path("report");
        var result = transfer(artifact, companion, pin, r.path("format").asText(), r.path("mode").asText(),
                r.path("date").asText(), r.path("layout").asText());
        require(Arrays.equals(receipt, Conversions.compact(result)), "CHANGED_RESULT");
        return part(result, part);
    }

    private static ObjectNode replay(byte[] source, byte[] receipt) {
        var r = JsonIO.parse(receipt).path("report");
        var result = project(source, r.path("format").asText(), r.path("mode").asText(),
                r.path("date").asText(), r.path("layout").asText());
        require(Arrays.equals(receipt, Conversions.compact(result)), "CHANGED_RESULT");
        return result;
    }

    public static boolean verify(byte[] source, byte[] receipt) {
        try {
            replay(source, receipt);
            return true;
        } catch (RuntimeException failure) {
            return false;
        }
    }

    public static byte[] extract(byte[] source, byte[] receipt, String part) {
        return part(replay(source, receipt), part);
    }

    private static byte[] part(ObjectNode result, String part) {
        require("review".equals(result.at("/report/status").textValue()), "BLOCKED");
        return switch (part) {
            case "model" -> {
                require(result.has("model"), "INVALID_PART");
                yield Conversions.compact(result.get("model"));
            }
            case "manifest" -> Conversions.compact(result.get("manifest"));
            case "native" -> result.get("native").isTextual()
                    ? result.get("native").textValue().getBytes(UTF_8) : Conversions.compact(result.get("native"));
            default -> throw new IllegalArgumentException("INVALID_PART");
        };
    }
}
