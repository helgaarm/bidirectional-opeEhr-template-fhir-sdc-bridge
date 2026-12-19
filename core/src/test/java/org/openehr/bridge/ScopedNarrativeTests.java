package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.List;

import static org.openehr.bridge.Bridge.sha256;
import static org.openehr.bridge.Conversions.compact;
import static org.openehr.bridge.ScopedMappings.*;

/** Review only the questions. Neither supplied XHTML nor the mapping can provide the narrative facts. */
public final class ScopedNarrativeTests {
    private static final String DATE = "2026-12-18";
    private static final String RULE = "/item/0/item/1/enableWhen/0";
    private static final String XHTML = "<div xmlns=\"http://www.w3.org/1999/xhtml\" lang=\"en\" xml:lang=\"en\">"
            + "<p>Synthetic activity interview. Draft version 1.2.0.</p><p>Interview (required group)</p>"
            + "<p>Did you walk outdoors? Required. Answer yes or no.</p><p>Where did you walk? Optional text. "
            + "Enabled only when the answer to the first question is yes.</p><p>For review only. No clinical use.</p></div>";
    private static int checks;

    private static void check(boolean ok) {
        if (!ok) throw new AssertionError("Scoped narrative check " + (checks + 1));
        checks++;
    }

    private static void blocked(JsonNode result, String code) {
        check(result.size() == 2 && result.has("schemaVersion") && "blocked".equals(result.at("/report/status").asText()));
        var actual = result.at("/report/issues/0/code").asText();
        if (!code.equals(actual)) throw new AssertionError("Expected " + code + ", got " + actual);
        check(!result.toString().contains("untrusted"));
    }

    private static void refuses(Runnable operation, String code) {
        try { operation.run(); }
        catch (IllegalArgumentException expected) { check(code.equals(expected.getMessage())); return; }
        throw new AssertionError("Expected " + code);
    }

    private static ObjectNode at(JsonNode node, String path) { return (ObjectNode) node.requiredAt(path); }
    private static ObjectNode parse(byte[] data) { return (ObjectNode) JsonIO.parse(data); }
    private static byte[] revise(byte[] manifest, byte[] nativeBytes) {
        return compact(parse(manifest).put("nativeSha256", sha256(nativeBytes)));
    }

    private static ObjectNode imported(byte[] form, byte[] manifest) {
        return importModel(form, manifest, sha256(manifest), "sdc", "extended", DATE);
    }

    private static ObjectNode toOpt(byte[] form, byte[] manifest) {
        return transfer(form, manifest, sha256(manifest), "sdc", "extended", DATE, "clinical");
    }

    private static void stale(ObjectNode form, byte[] manifest) {
        var bytes = compact(form);
        var revised = revise(manifest, bytes);
        blocked(inspect(bytes, "sdc", DATE), "FHIR_NARRATIVE");
        blocked(imported(bytes, revised), "FHIR_NARRATIVE");
        var transfer = toOpt(bytes, revised);
        blocked(transfer, "IMPORT_BLOCKED");
        check("FHIR_NARRATIVE".equals(transfer.at("/report/incoming/issues/0/code").asText()));
    }

    private static void edited(byte[] form, byte[] manifest, JsonNode legacy) {
        var original = parse(form);
        var text = at(original, "/text");
        stale(original.deepCopy().put("experimental", true), manifest);
        stale(original.deepCopy().put("url", "https://example.invalid/review"), manifest);
        for (var altered : List.of(legacy, text.deepCopy().put("status", "generated"), text.deepCopy().put("id", "untrusted"),
                text.deepCopy().put("div", XHTML.replace("is yes", "is no")),
                text.deepCopy().put("div", XHTML.replace("</div>", "<script>untrusted()</script></div>")))) {
            var changed = original.deepCopy();
            changed.set("text", altered);
            stale(changed, manifest);
            var bytes = compact(changed);
            var revised = revise(manifest, bytes);
            blocked(narrate(bytes, revised, sha256(revised), "sdc", "extended", DATE), "FHIR_NARRATIVE_EXISTS");
        }
        var changed = original.deepCopy();
        at(changed, RULE).put("answerBoolean", false);
        stale(changed, manifest);
        at(changed, "/text").put("div", XHTML.replace("is yes", "is no"));
        stale(changed, manifest);
        changed = original.deepCopy();
        at(changed, "/item/0/item/0").put("text", "Did you walk indoors?");
        stale(changed, manifest);
        at(changed, "/text").put("div", XHTML.replace("outdoors", "indoors"));
        stale(changed, manifest);
    }

    private static void preservation(byte[] source, byte[] manifest, byte[] form) {
        // Independently revised clinical labels and definitions remain in the model, never the XHTML.
        var revised = parse(manifest);
        at(revised, "/links/1").put("label", "New clinical label").put("definition", "New proposed meaning.");
        var declarations = compact(revised);
        blocked(narrate(source, declarations, sha256(manifest), "sdc", "extended", DATE), "MANIFEST_LOCK");
        var result = narrate(source, declarations, sha256(declarations), "sdc", "extended", DATE);
        check(Arrays.equals(form, compact(result.required("native"))));
        check(Arrays.equals(revise(declarations, form), compact(result.required("manifest"))));
        check(imported(source, declarations).required("model").equals(result.required("model")));
        check(!imported(source, manifest).required("model").equals(result.required("model")));

        // Explicit R4 defaults convey the same facts but must survive unchanged in the native copy.
        var explicit = parse(source);
        at(explicit, "/item/0/item/1").put("required", false).put("repeats", false);
        var bytes = compact(explicit);
        var pinned = revise(manifest, bytes);
        var copy = narrate(bytes, pinned, sha256(pinned), "sdc", "extended", DATE);
        var stripped = at(copy, "/native");
        check(stripped.remove("text").equals(parse(form).get("text")));
        check(Arrays.equals(compact(stripped), bytes));
    }

    private static void scope(byte[] form, byte[] manifest, ObjectNode projection) {
        var source = parse(form);
        var rule = source.deepCopy();
        at(rule, RULE).put("answerBoolean", false);
        var markup = source.deepCopy();
        at(markup, "/item/0/item/1").put("text", "<script>untrusted()</script>");
        var algorithm = source.deepCopy();
        algorithm.set("extension", projection.get("extension"));
        for (var changed : List.of(rule, markup, algorithm, source.deepCopy().put("experimental", true),
                source.deepCopy().put("url", "https://example.invalid/review"), source.deepCopy().put("language", "nb"),
                source.deepCopy().put("version", "1.2.1"), source.deepCopy().put("title", "A different draft"))) {
            var bytes = compact(changed);
            var revised = revise(manifest, bytes);
            check(imported(bytes, revised).has("model"));
            blocked(narrate(bytes, revised, sha256(revised), "sdc", "extended", DATE), "FHIR_NARRATIVE_SCOPE");
        }
    }

    public static void main(String[] args) throws Exception {
        var source = JsonIO.read(Path.of("examples/scoped-inputs/independent.json"));
        var manifest = JsonIO.read(Path.of("examples/scoped-manifests/independent-sdc.json"));
        var before = source.clone();
        var declarations = manifest.clone();
        var pin = sha256(manifest);
        var baseline = imported(source, manifest);
        var result = narrate(source, manifest, pin, "sdc", "extended", DATE);
        var report = result.required("report");
        check(result.findValues("operationOutcome").isEmpty());
        check(result.size() == 5 && "review".equals(report.path("status").asText()));
        check("scoped-narrative/1.0.0".equals(report.path("policy").asText()));
        check(!report.path("clinicalApproval").asBoolean(true) && "not-assessed".equals(report.path("semanticEquivalence").asText()));
        check(sha256(source).equals(report.path("sourceSha256").asText()) && pin.equals(report.path("manifestSha256").asText()));
        check(baseline.required("model").equals(result.required("model")));
        check(baseline.at("/report/properties").equals(report.get("properties")));
        var receipt = compact(result);
        var form = extractNarrative(source, manifest, pin, receipt, "native");
        var revised = extractNarrative(source, manifest, pin, receipt, "manifest");
        var model = extractNarrative(source, manifest, pin, receipt, "model");
        check(Arrays.equals(model, compact(baseline.required("model"))));
        check(sha256(form).equals(report.path("targetNativeSha256").asText()));
        check(sha256(revised).equals(report.path("targetManifestSha256").asText()));
        check(Arrays.equals(revised, revise(manifest, form)));
        var stripped = parse(form);
        var text = stripped.remove("text");
        check(text.size() == 2 && "additional".equals(text.path("status").asText()) && XHTML.equals(text.path("div").asText()));
        check(Arrays.equals(compact(stripped), compact(parse(source))));
        check(ScopedFhir.read(source).equals(ScopedFhir.read(form)));
        check(imported(form, revised).required("model").equals(baseline.get("model")));
        var originalOpt = toOpt(source, manifest);
        var narratedOpt = toOpt(form, revised);
        for (var part : List.of("native", "manifest", "model"))
            check(originalOpt.required(part).equals(narratedOpt.required(part)));

        // The generated form has a URL and still uses the original title-only narrative.
        var projected = project(model, "sdc", "extended", DATE);
        var draft = at(projected, "/native");
        check(draft.has("url") && draft.at("/text/div").asText().endsWith("<p>Draft for review. No clinical use.</p></div>"));
        check(imported(compact(draft), compact(projected.required("manifest"))).required("model").equals(baseline.get("model")));
        edited(form, revised, draft.required("text"));
        scope(source, manifest, draft);
        preservation(source, manifest, form);

        var strict = narrate(source, manifest, pin, "sdc", "strict", DATE);
        blocked(strict, "STRICT_REQUIRES_NATIVE");
        blocked(narrate(source, null, null, "sdc", "extended", DATE), "MAPPING_REQUIRED");
        blocked(narrate(source, manifest, pin, "opt", "extended", DATE), "FHIR_NARRATIVE_SCOPE");
        blocked(narrate(source, manifest, "0".repeat(64), "sdc", "extended", DATE), "MANIFEST_LOCK");
        blocked(narrate(compact(parse(source)), manifest, pin, "sdc", "extended", DATE), "NATIVE_HASH_MISMATCH");
        blocked(narrate(form, revised, sha256(revised), "sdc", "extended", DATE), "FHIR_NARRATIVE_EXISTS");
        var invalid = compact(parse(source).putNull("text"));
        var invalidManifest = revise(manifest, invalid);
        blocked(narrate(invalid, invalidManifest, sha256(invalidManifest), "sdc", "extended", DATE), "FHIR_NARRATIVE_EXISTS");
        blocked(imported(form, manifest), "NATIVE_HASH_MISMATCH");
        refuses(() -> extractNarrative(source, manifest, pin, compact(strict), "native"), "BLOCKED");
        refuses(() -> extractNarrative(source, manifest, pin, receipt, "data"), "INVALID_PART");
        refuses(() -> extractNarrative(source, manifest, pin, compact(originalOpt), "model"), "CHANGED_RESULT");
        at(result, "/report").put("clinicalApproval", true);
        refuses(() -> extractNarrative(source, manifest, pin, compact(result), "native"), "CHANGED_RESULT");
        check(Arrays.equals(source, before) && Arrays.equals(manifest, declarations));
        System.out.println(checks + " scoped narrative checks passed.");
    }
}
