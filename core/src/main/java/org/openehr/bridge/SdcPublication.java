package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.net.URI;
import java.util.Arrays;
import java.util.Set;

import static org.openehr.bridge.ScopedManifest.require;

/** Read-only review of two root declarations. No URL resolution, expression execution or output resource. */
public final class SdcPublication {
    private static final String POLICY = "sdc-publication-review/1.0.0";
    private static final String PROFILE = "http://hl7.org/fhir/uv/sdc/StructureDefinition/sdc-questionnaire|4.0.0";
    private static final String ALGORITHM = "http://hl7.org/fhir/StructureDefinition/artifact-versionAlgorithm";
    private static final Set<String> UNSUPPORTED = Set.of("_version", "_url", "modifierExtension",
            "fhirVersion", "_fhirVersion", "versionAlgorithm", "versionAlgorithmCoding", "versionAlgorithmString",
            "_versionAlgorithmString", "copyrightLabel", "_copyrightLabel");

    private SdcPublication() {}

    public static ObjectNode check(byte[] source, String date) {
        var review = start(source, date, null);
        try {
            return assess(review, read(source), false);
        } catch (IllegalArgumentException failure) {
            return review.blocked(ScopedMappings.reason(failure), "");
        }
    }

    /** Require two independently pinned files. Only absent declarations may be supplied by the second file. */
    public static ObjectNode compare(byte[] source, String sourcePin, byte[] candidate, String candidatePin, String date) {
        require(candidate != null && candidate.length <= JsonIO.MAX_BYTES, "INVALID_INPUT");
        var review = start(source, date, candidate);
        try {
            require(review.report.get("sourceSha256").textValue().equals(sourcePin), "SDC_SOURCE_LOCK");
            require(review.report.get("targetNativeSha256").textValue().equals(candidatePin), "SDC_CANDIDATE_LOCK");
            var before = read(source);
            var after = read(candidate);
            // Remove only newly supplied declarations from a private comparison tree. Existing values are immutable.
            var remainder = after.deepCopy();
            var additions = JsonIO.MAPPER.createArrayNode();
            if (!before.has("url") && remainder.remove("url") != null) additions.add("/url");
            int position = index(after);
            if (index(before) < 0 && position >= 0) {
                var extensions = remainder.withArray("extension");
                extensions.remove(position);
                if (extensions.isEmpty()) remainder.remove("extension");
                additions.add("/extension/" + position);
            }
            // Include array order, JSON scalar types and decimal precision. Ignore whitespace and object-key order.
            require(Arrays.equals(Conversions.compact(Authoring.sorted(before)),
                    Conversions.compact(Authoring.sorted(remainder))), "SDC_CONTENT_CHANGED");
            review.report.set("additions", additions);
            review.report.put("otherContentUnchanged", true);
            return assess(review, after, true);
        } catch (IllegalArgumentException failure) {
            return review.blocked(ScopedMappings.reason(failure), "");
        }
    }

    private static ScopedReview start(byte[] source, String date, byte[] candidate) {
        ScopedMappings.options("sdc", "strict", date, source);
        String target = candidate == null ? "" : Bridge.sha256(candidate);
        String op = candidate == null ? "check-sdc" : "compare-sdc";
        var review = new ScopedReview(op, "sdc", "inspect", date, "native", source, "", POLICY, target);
        if (candidate != null) review.report.put("targetNativeSha256", target);
        review.report.put("profile", PROFILE).put("publicationAuthorized", false)
                .put("publisherAuthority", "unverified").put("profileConformance", "not-assessed");
        return review;
    }

    private static ObjectNode read(byte[] bytes) {
        JsonNode node;
        try { node = JsonIO.parseDefinition(bytes); }
        catch (IllegalArgumentException failure) { throw new IllegalArgumentException("FHIR_JSON"); }
        require("Questionnaire".equals(node.path("resourceType").textValue()), "SDC_QUESTIONNAIRE_REQUIRED");
        require(UNSUPPORTED.stream().noneMatch(node::has), "SDC_HEADER_UNSUPPORTED");
        require(!node.has("version") || nonBlank(node.get("version")), "SDC_VERSION_INVALID");
        if (node.has("extension")) {
            var extensions = node.get("extension");
            require(extensions.isArray() && !extensions.isEmpty(), "SDC_EXTENSIONS_INVALID");
            for (var extension : extensions)
                require(nonBlank(extension.path("url")), "SDC_EXTENSIONS_INVALID");
        }
        return (ObjectNode) node;
    }

    private static boolean nonBlank(JsonNode value) {
        return value.isTextual() && !value.textValue().isBlank();
    }

    private static int index(JsonNode form) {
        int position = -1, i = 0;
        for (var extension : form.path("extension")) {
            if (ALGORITHM.equals(extension.get("url").textValue())) {
                require(position < 0, "SDC_ALGORITHM_DUPLICATE");
                position = i;
            }
            i++;
        }
        return position;
    }

    private static ObjectNode assess(ScopedReview review, ObjectNode form, boolean comparison) {
        int position = index(form);
        boolean versioned = form.has("version");
        var facts = review.report.putObject("declarations");
        facts.put("versionPresent", versioned).put("urlPresent", form.has("url"))
                .put("algorithmExtension", ALGORITHM).put("algorithmPresent", position >= 0)
                .put("sdc2Applies", versioned);
        boolean blocked = false;
        if (!form.has("url")) {
            review.issue("SDC_URL_REQUIRED", "/url",
                    "SDC Questionnaire.url has minimum 1. Obtain the publisher's canonical for this Questionnaire.");
            blocked = true;
        } else if (!supportedUri(form.get("url"))) {
            review.issue("SDC_URL_UNSUPPORTED", "/url", "Review the canonical URI. This check accepts absolute HTTP(S) identifiers without credentials, query or fragment.");
            blocked = true;
        } else if (example(form.get("url"))) {
            review.issue("SDC_EXAMPLE_URL", "/url", "An example identifier cannot establish the publisher's identity.");
            blocked = comparison;
        }
        if (position < 0 && versioned) {
            review.issue("SDC_VERSION_ALGORITHM_REQUIRED", "/extension",
                    "SDC sdc-2 requires the publisher's root " + ALGORITHM + " extension when version is present. Keep the version.");
            blocked = true;
        } else if (position >= 0) {
            String path = "/extension/" + position;
            var extension = form.get("extension").get(position);
            if (!supportedValue(extension)) {
                review.issue("SDC_ALGORITHM_UNSUPPORTED", path,
                        "Supply a single explicit Coding with system and code or a nonblank comparator string. No expression is executed.");
                blocked = true;
            } else {
                facts.put("algorithmPath", path).put("algorithmType", extension.has("valueCoding") ? "Coding" : "string");
                var coding = extension.path("valueCoding");
                if (!"http://hl7.org/fhir/version-algorithm".equals(coding.path("system").textValue())
                        || !"semver".equals(coding.path("code").textValue()))
                    review.issue("SDC_ALGORITHM_PREFERENCE", path,
                            "SDC sdc-3 prefers a particular Coding. Preserve the supplied declaration for review.");
            }
        }
        review.issue("SDC_REVIEW_ONLY", "", "Only the two publication declarations were checked. Confirm publisher authority separately and run full profile validation. Publication remains blocked.");
        return review.finish(blocked ? "blocked" : "review");
    }

    // A conservative local subset. No dereferencing or interpretation of the supplied identifier or comparator.
    private static boolean supportedUri(JsonNode value) {
        if (!nonBlank(value)) return false;
        try {
            var uri = URI.create(value.textValue());
            return ("https".equalsIgnoreCase(uri.getScheme()) || "http".equalsIgnoreCase(uri.getScheme()))
                    && uri.getHost() != null && uri.getRawUserInfo() == null && uri.getRawQuery() == null
                    && uri.getRawFragment() == null && uri.getPort() <= 65535;
        } catch (IllegalArgumentException e) {
            return false;
        }
    }

    private static boolean example(JsonNode value) {
        String host = URI.create(value.textValue()).getHost().toLowerCase(java.util.Locale.ROOT);
        if (host.endsWith(".")) host = host.substring(0, host.length() - 1);
        for (var name : Set.of("example.com", "example.net", "example.org", "example", "invalid", "test", "localhost"))
            if (host.equals(name) || host.endsWith("." + name)) return true;
        return false;
    }

    private static boolean supportedValue(JsonNode extension) {
        if (extension.size() != 2) return false;
        if (extension.has("valueString")) return nonBlank(extension.get("valueString"));
        var coding = extension.path("valueCoding");
        if (!nonBlank(coding.path("system")) || !nonBlank(coding.path("code"))) return false;
        for (var field : coding.properties()) {
            switch (field.getKey()) {
                case "code", "system", "display", "version" -> { if (!nonBlank(field.getValue())) return false; }
                case "userSelected" -> { if (!field.getValue().isBoolean()) return false; }
                default -> { return false; }
            }
        }
        return true;
    }
}
