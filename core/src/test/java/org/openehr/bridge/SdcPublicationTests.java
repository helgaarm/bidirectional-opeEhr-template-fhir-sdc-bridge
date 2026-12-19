package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.nio.file.Path;
import java.util.*;

import static java.nio.charset.StandardCharsets.UTF_8;
import static org.openehr.bridge.Bridge.sha256;
import static org.openehr.bridge.Conversions.compact;

/** Publication checks read supplied headers. No declaration from a control is applied to the activity draft. */
public final class SdcPublicationTests {
    private static final String DAY = "2026-12-19";
    private static final String URL = "SDC_URL_REQUIRED", RULE = "SDC_VERSION_ALGORITHM_REQUIRED";
    private static int checks;

    private static void require(boolean ok) {
        checks++;
        if (!ok) throw new AssertionError("SDC publication " + checks);
    }

    private static JsonNode result(JsonNode response, String status, String... expected) {
        var report = response.get("report");
        require(response.size() == 2 && response.has("schemaVersion") && report.has("markdown"));
        require(report.path("status").asText().equals(status));
        require(report.get("clinicalApproval").isBoolean() && !report.get("clinicalApproval").booleanValue());
        require(report.get("publicationAuthorized").isBoolean() && !report.get("publicationAuthorized").booleanValue());
        require("unverified".equals(report.path("publisherAuthority").textValue()));
        require("not-assessed".equals(report.path("profileConformance").textValue()));
        require("not-run-in-core".equals(report.path("externalValidation").textValue()));
        var codes = new ArrayList<String>();
        for (var issue : report.get("issues")) {
            String code = issue.get("code").textValue();
            require(report.get("markdown").textValue().contains(code));
            if (!code.equals("SDC_REVIEW_ONLY")) codes.add(code);
        }
        require(codes.equals(Arrays.asList(expected)));
        return report;
    }

    private static JsonNode check(JsonNode form, String... errors) {
        return result(SdcPublication.check(compact(form), DAY), "blocked", errors);
    }

    private static void compare(JsonNode first, JsonNode second, String... issues) {
        var a = compact(first);
        var b = compact(second);
        result(SdcPublication.compare(a, sha256(a), b, sha256(b), DAY), "blocked", issues);
    }

    private static void activity() throws Exception {
        var source = JsonIO.read(Path.of("examples/scoped-inputs/independent.json"));
        var manifest = JsonIO.read(Path.of("examples/scoped-manifests/independent-sdc.json"));
        var pin = sha256(manifest);
        var copy = ScopedMappings.narrate(source, manifest, pin, "sdc", "extended", DAY);
        var form = (ObjectNode) JsonIO.parse(source);
        var narrated = copy.get("native");
        require(!form.has("text") && narrated.has("text"));
        for (var data : List.of(source, compact(narrated))) {
            byte[] original = data.clone();
            var response = SdcPublication.check(data, DAY);
            var report = result(response, "blocked", URL, RULE);
            require(report.path("sourceSha256").asText().equals(sha256(data)));
            require(report.at("/issues/0/path").asText().equals("/url")
                    && report.at("/issues/1/path").asText().equals("/extension"));
            require(report.at("/declarations/sdc2Applies").booleanValue());
            require(!report.at("/declarations/urlPresent").booleanValue());
            require(!report.at("/declarations/algorithmPresent").booleanValue());
            require(!response.toString().contains("1.2.0") && !response.toString().contains("semver")
                    && !response.toString().contains("example.org") && !response.toString().contains("walking"));
            require(Arrays.equals(data, original) && response.equals(SdcPublication.check(data, DAY)));
            result(SdcPublication.compare(data, sha256(data), data, sha256(data), DAY), "blocked", URL, RULE);
        }
        compare(form, narrated, "SDC_CONTENT_CHANGED");
        for (String key : List.of("version", "title", "item", "status", "language")) {
            var changed = form.deepCopy();
            changed.remove(key);
            compare(form, changed, "SDC_CONTENT_CHANGED");
        }
        var rule = form.deepCopy();
        ((ObjectNode) rule.at("/item/0/item/1/enableWhen/0")).put("answerBoolean", false);
        compare(form, rule, "SDC_CONTENT_CHANGED");
        var numeric = rule.deepCopy();
        ((ObjectNode) numeric.at("/item/0/item/1/enableWhen/0")).put("answerBoolean", 0);
        compare(rule, numeric, "SDC_CONTENT_CHANGED");
        var changedVersion = form.deepCopy().put("version", "1.2.1");
        compare(form, changedVersion, "SDC_CONTENT_CHANGED");
        var altered = compact(form.deepCopy().put("version", "01.2.0"));
        var links = compact(((ObjectNode) JsonIO.parse(manifest)).put("nativeSha256", sha256(altered)));
        var refused = ScopedMappings.importModel(altered, links, sha256(links), "sdc", "extended", DAY);
        require(refused.at("/report/issues/0/code").asText().equals("FHIR_VERSION"));
    }

    private static void header() throws Exception {
        // Different existing fixture with additional root extensions and an example namespace.
        var request = JsonIO.parse(JsonIO.read(Path.of("examples/sdc/expressions/request.json")));
        var form = (ObjectNode) request.get("questionnaire");
        var extension = (ObjectNode) form.at("/extension/2");
        var both = result(SdcPublication.check(compact(form), DAY), "review", "SDC_EXAMPLE_URL");
        require(both.at("/declarations/algorithmPath").asText().equals("/extension/2"));
        var omitted = form.deepCopy();
        omitted.withArray("extension").remove(2);
        omitted.remove("url");
        check(omitted, URL, RULE);
        compare(omitted, form, "SDC_EXAMPLE_URL");
        var unversioned = omitted.deepCopy();
        unversioned.remove("version");
        require(!check(unversioned, URL).at("/declarations/sdc2Applies").booleanValue());
        unversioned.putObject("meta").put("versionId", "1");
        check(unversioned, URL);
        var nested = omitted.deepCopy();
        ((ObjectNode) nested.at("/item/0")).withArray("extension").add(extension);
        check(nested, URL, RULE);
        var duplicate = form.deepCopy();
        duplicate.withArray("extension").add(extension);
        check(duplicate, "SDC_ALGORITHM_DUPLICATE");
        for (String field : List.of("_url", "_version", "versionAlgorithmCoding", "versionAlgorithmString",
                "_versionAlgorithmString", "copyrightLabel", "_copyrightLabel", "fhirVersion", "_fhirVersion",
                "versionAlgorithm", "modifierExtension"))
            check(form.deepCopy().put(field, "unexpected"), "SDC_HEADER_UNSUPPORTED");
        check(form.deepCopy().put("resourceType", "QuestionnaireResponse"), "SDC_QUESTIONNAIRE_REQUIRED");
        check(form.deepCopy().put("version", false), "SDC_VERSION_INVALID");
        check(form.deepCopy().put("version", " "), "SDC_VERSION_INVALID");
        check(form.deepCopy().putNull("extension"), "SDC_EXTENSIONS_INVALID");
        check(form.deepCopy().putNull("url"), "SDC_URL_UNSUPPORTED");
        for (String invalid : List.of("", "relative", "file:///data", "https://name@localhost/path",
                form.get("url").asText() + "|1", form.get("url").asText() + "#ref"))
            check(form.deepCopy().put("url", invalid), "SDC_URL_UNSUPPORTED");
        var changed = form.deepCopy().put("version", "2");
        compare(form, changed, "SDC_CONTENT_CHANGED");
        var precise = form.deepCopy();
        ((ObjectNode) precise.at("/item/0")).putArray("initial").addObject()
                .put("valueDecimal", new java.math.BigDecimal("1.00"));
        var rounded = precise.deepCopy();
        ((ObjectNode) rounded.at("/item/0/initial/0")).put("valueDecimal", new java.math.BigDecimal("1.0"));
        compare(precise, rounded, "SDC_CONTENT_CHANGED");
        var text = extension.deepCopy();
        text.remove("valueCoding");
        var missing = omitted.deepCopy();
        missing.withArray("extension").add(text);
        check(missing, URL, "SDC_ALGORITHM_UNSUPPORTED");
        text.put("valueString", " ");
        check(missing, URL, "SDC_ALGORITHM_UNSUPPORTED");
        text.put("valueString", "untrusted input that must stay opaque");
        var warning = check(missing, URL, "SDC_ALGORITHM_PREFERENCE");
        require(!warning.toString().contains("untrusted"));
        text.set("valueCoding", extension.get("valueCoding"));
        check(missing, URL, "SDC_ALGORITHM_UNSUPPORTED");
        compare(form, omitted, "SDC_CONTENT_CHANGED");
        var raw = compact(omitted);
        var target = compact(form);
        result(SdcPublication.compare(raw, sha256(target), target, sha256(target), DAY), "blocked", "SDC_SOURCE_LOCK");
        result(SdcPublication.compare(raw, sha256(raw), target, sha256(raw), DAY), "blocked", "SDC_CANDIDATE_LOCK");
        for (String bad : List.of("{", "{} {}", "{\"url\":1,\"url\":2}", "[1e9999]"))
            result(SdcPublication.check(bad.getBytes(UTF_8), DAY), "blocked", "FHIR_JSON");
    }

    public static void main(String[] args) throws Exception {
        activity();
        header();
        System.out.println(checks + " SDC publication checks passed.");
    }
}
