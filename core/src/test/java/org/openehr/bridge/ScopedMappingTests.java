package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.nio.file.Path;
import java.util.*;
import java.util.function.Consumer;
import static java.nio.charset.StandardCharsets.UTF_8;
import static org.openehr.bridge.Conversions.compact;
import static org.openehr.bridge.ScopedMappings.*;

/** Definition, manifest and native file are separate inputs. No patient data or clinical claims. */
public final class ScopedMappingTests {
    private static final String DATE = "2026-12-18";
    private static int checks;

    private static void check(boolean ok) {
        if (!ok) throw new AssertionError("Scoped mapping check " + (checks + 1));
        checks++;
    }

    private static byte[] file(String folder, String name) throws Exception {
        return JsonIO.read(Path.of("examples", folder, name));
    }

    private static ObjectNode object(JsonNode row, String pointer) { return (ObjectNode) row.at(pointer); }

    private static void refuses(Runnable call) {
        try { call.run(); } catch (IllegalArgumentException expected) { checks++; return; }
        throw new AssertionError("Expected refusal");
    }

    private static void blocked(JsonNode result, String code) {
        check(warningScope(result));
        check(result.size() == 2 && result.at("/report/status").asText().equals("blocked"));
        check(!result.has("native") && !result.has("manifest") && !result.has("model"));
        check(code == null || result.at("/report/issues/0/code").asText().equals(code));
    }

    private static void review(JsonNode reply) {
        check(warningScope(reply));
        var report = reply.get("report");
        check(report.get("status").asText().equals("review"));
        for (var key : List.of("clinicalApproval", "standaloneEquivalent", "sourceReconstruction"))
            check(report.get(key).isBoolean() && !report.get(key).booleanValue());
        for (var key : List.of("semanticEquivalence", "behaviouralEquivalence"))
            check(report.get(key).asText().equals("not-assessed"));
        check(!report.get("markdown").asText().isBlank());
    }

    // A transfer has one warning on the summary. Embedded legs and independent single-format receipts have none.
    static boolean warningScope(JsonNode result) {
        var notices = result.findValues("operationOutcome");
        var markdown = result.at("/report/markdown").asText();
        if (!"transfer".equals(result.at("/report/operation").asText()))
            return notices.isEmpty() && !markdown.contains(ConversionWarning.TEXT);
        return notices.size() == 1 && result.at("/report/operationOutcome").equals(ConversionWarning.outcome())
                && markdown.contains("**Warning.** " + ConversionWarning.TEXT)
                && markdown.indexOf(ConversionWarning.TEXT) == markdown.lastIndexOf(ConversionWarning.TEXT);
    }

    private static ObjectNode pinned(byte[] nativeBytes, byte[] links, String fmt) {
        return importModel(nativeBytes, links, Bridge.sha256(links), fmt, "extended", DATE);
    }

    private static void edited(byte[] bytes, ObjectNode links, String fmt, Consumer<ObjectNode> mutation) {
        var altered = links.deepCopy();
        mutation.accept(altered);
        check(!altered.equals(links));
        blocked(pinned(bytes, compact(altered), fmt), null);
    }

    private static void projection(String name, String fmt) throws Exception {
        byte[] input = file("clinical-models", name + ".json");
        var model = JsonIO.parse(input);
        boolean sdc = fmt.equals("sdc");
        String layout = sdc ? (model.get("presentation").isEmpty() ? "clinical-order" : "authored") : "clinical";
        blocked(project(input, fmt, "strict", DATE, layout), "STRICT_REQUIRES_NATIVE");
        var draft = project(input, fmt, "extended", DATE, layout);
        byte[] receipt = compact(draft);
        check(verify(input, receipt));
        check(!verify(input, compact(draft.deepCopy().put("other", true))));
        if (name.equals("family-history")) {
            blocked(draft, sdc ? "FHIR_EMPTY_GROUP" : "OPT_COLLECTION");
            check(draft.at("/report/issues/0/path").asText().equals("/clinical/2/collection"));
            refuses(() -> extract(input, receipt, "native"));
            refuses(() -> extract(input, receipt, "manifest"));
            return;
        }
        review(draft);
        var links = object(draft, "/manifest");
        check(!links.has("clinical") && !links.has("model") && !links.has("source"));
        check(draft.at("/report/declaredPropertiesEqual").booleanValue());
        var bound = draft.at("/report/coverage");
        check(bound.get("verifiedClinicalBindings").intValue() == 0);
        check(bound.get("structurallyBound").intValue() == model.get("clinical").size());
        var seen = new HashSet<String>();
        for (var row : draft.at("/report/properties")) {
            check(Set.of("native", "contract", "combined", "companion").contains(row.get("carrier").asText()));
            check(seen.add(row.get("path").asText()) && !model.at(row.get("path").asText()).isMissingNode());
        }
        int count = model.size() - 1;
        for (var node : model.get("clinical")) count += node.size();
        check(count == seen.size());
        byte[] bytes = extract(input, receipt, "native");
        byte[] manifest = extract(input, receipt, "manifest");
        String pin = Bridge.sha256(manifest);
        check(pin.equals(draft.at("/report/manifestSha256").asText()));
        var inspected = inspect(bytes, fmt, DATE);
        review(inspected);
        check(inspected.has("facts") && !inspected.has("model") && inspected.at("/report/mappingRequired").booleanValue());
        var back = pinned(bytes, manifest, fmt);
        review(back);
        check(back.get("model").equals(model));
        check(back.at("/report/definitionHashMatched").booleanValue());
        check(AuthoringDiff.compare(input, compact(back.get("model"))).get("changes").isEmpty());
        var sample = (ObjectNode) JsonIO.parse(file("clinical-samples", name + ".json"));
        check(ClinicalSamples.check(compact(back.get("model")), compact(sample)).get("valid").booleanValue());
        switch (name) {
            case "episode-review" -> object(sample, "/occurrences/2").put("countValue", 13);
            case "paired-measurements" -> object(sample, "/occurrences/1/quantity").put("magnitude", "72.5");
            case "activity-window" -> object(sample, "/occurrences/1/context/effective").put("at", "2024-03-01");
        }
        check(!ClinicalSamples.check(compact(back.get("model")), compact(sample)).get("valid").booleanValue());
        blocked(importModel(bytes, null, null, fmt, "extended", DATE), "MAPPING_REQUIRED");
        blocked(importModel(bytes, manifest, pin, fmt, "strict", DATE), "STRICT_REQUIRES_NATIVE");
        var mismatch = importModel(bytes, manifest, "0".repeat(64), fmt, "extended", DATE);
        blocked(mismatch, "MANIFEST_LOCK");
        check(!mismatch.at("/report/id").equals(back.at("/report/id")));
        blocked(pinned((new String(bytes, UTF_8) + "\n").getBytes(UTF_8), manifest, fmt), "NATIVE_HASH_MISMATCH");
        edited(bytes, links, fmt, m -> m.put("source", "opaque"));
        edited(bytes, links, fmt, m -> m.put("modelId", "unrelated"));
        edited(bytes, links, fmt, m -> m.put("definitionSha256", "0".repeat(64)));
        edited(bytes, links, fmt, m -> object(m, "/links/0").put("key", m.at("/links/1/key").asText()));
        edited(bytes, links, fmt, m -> object(m, "/links/0/scope").remove("effective"));
        edited(bytes, links, fmt, m -> m.withArray("links").remove(1));
        if (name.equals("paired-measurements")) {
            String field = sdc ? "unitLimits" : "units";
            edited(bytes, links, fmt, m -> object(m, "/links/1").remove(field));
            edited(bytes, links, fmt, m -> object(m, "/links/1/" + field + "/1").put("precision", 2));
            edited(bytes, links, fmt, m -> object(m, "/links/1/absence").remove("reasons"));
            if (sdc) edited(bytes, links, fmt, m -> object(m, "/links/1").remove("presentMin"));
        }
        if (name.equals("episode-review")) {
            if (!sdc) edited(bytes, links, fmt, m -> object(m, "/links/2/countRange").put("max", 13));
            else {
                var changed = object(draft, "/native").deepCopy();
                object(changed, "/item/0/item/1/enableWhen/0").put("answerBoolean", true);
                var modified = compact(changed);
                blocked(pinned(modified, compact(links.deepCopy().put("nativeSha256", Bridge.sha256(modified))), fmt),
                        "MANIFEST_CONFLICT");
                var alternate = new String(bytes, UTF_8).replace("example.org", "EXAMPLE.ORG").getBytes(UTF_8);
                var fake = links.deepCopy().put("origin", "independent").put("nativeSha256", Bridge.sha256(alternate));
                fake.remove(List.of("clinicalSha256", "definitionSha256"));
                blocked(pinned(alternate, compact(fake), fmt), "PROVENANCE_CONFLICT");
            }
        }
    }

    private static void independent(String fmt) throws Exception {
        boolean sdc = fmt.equals("sdc");
        String layout = sdc ? "clinical" : "clinical-order";
        byte[] input = file("scoped-inputs", sdc ? "independent.json" : "independent.opt");
        byte[] declarations = file("scoped-manifests", "independent-" + fmt + ".json");
        String pin = Bridge.sha256(declarations);
        var imported = pinned(input, declarations, fmt);
        review(imported);
        check(!imported.get("report").has("definitionHashMatched"));
        var transfer = transfer(input, declarations, pin, fmt, "extended", DATE, layout);
        review(transfer);
        check(transfer.at("/report/operationOutcome").equals(JsonIO.parse(JsonIO.read(Path.of("contracts/conversion-warning.json")))));
        var stripped = transfer.deepCopy();
        object(stripped, "/report").remove("operationOutcome");
        refuses(() -> extractTransfer(input, declarations, pin, compact(stripped), "native"));
        check(transfer.get("model").equals(imported.get("model")));
        check(transfer.at("/report/incoming").equals(imported.get("report")));
        check(transfer.at("/report/incoming/definitionSha256").equals(transfer.at("/report/outgoing/definitionSha256")));
        check(transfer.at("/report/issues/0/code").asText().equals("NEW_NATIVE_IDENTITY"));
        byte[] receipt = compact(transfer);
        byte[] draft = extractTransfer(input, declarations, pin, receipt, "native");
        byte[] links = extractTransfer(input, declarations, pin, receipt, "manifest");
        check(Bridge.sha256(links).equals(transfer.at("/report/targetManifestSha256").asText()));
        check(Bridge.sha256(draft).equals(transfer.at("/report/targetNativeSha256").asText()));
        check(JsonIO.parse(extractTransfer(input, declarations, pin, receipt, "model")).equals(imported.get("model")));
        String target = sdc ? "opt" : "sdc";
        var back = pinned(draft, links, target);
        review(back);
        check(back.get("model").equals(imported.get("model")));
        var loop = transfer(draft, links, Bridge.sha256(links), target, "extended", DATE, sdc ? "authored" : "clinical");
        review(loop);
        check(imported.get("model").equals(loop.get("model")));
        check(!loop.at("/report/targetNativeSha256").asText().equals(Bridge.sha256(input)));
        check(loop.at("/report/outgoing/definitionSha256").equals(imported.at("/report/definitionSha256")));
        blocked(pinned(draft, declarations, target), "FORMAT_MISMATCH");
        blocked(transfer(input, declarations, pin, fmt, "strict", DATE, layout), "IMPORT_BLOCKED");
        blocked(transfer(input, declarations, "1".repeat(64), fmt, "extended", DATE, layout), "IMPORT_BLOCKED");
        if (!sdc) blocked(transfer(input, declarations, pin, fmt, "extended", DATE, "authored"), "PROJECTION_BLOCKED");
        object(transfer, "/report/incoming").put("clinicalApproval", true);
        refuses(() -> extractTransfer(input, declarations, pin, compact(transfer), "native"));
        // A reviewer may author new declarations. That is a different, still unapproved definition.
        ObjectNode revision = (ObjectNode) JsonIO.parse(declarations);
        object(revision, "/links/0").put("definition", "A different proposed meaning.");
        var update = compact(revision);
        blocked(importModel(input, update, pin, fmt, "extended", DATE), "MANIFEST_LOCK");
        var revised = pinned(input, update, fmt);
        review(revised);
        check(!revised.at("/report/clinicalSha256").equals(imported.at("/report/clinicalSha256")));
    }

    private static void terms() throws Exception {
        var model = (ObjectNode) JsonIO.parse(file("clinical-models", "episode-review.json"));
        var term = object(model, "/clinical/1").putArray("terms").addObject().put("system", "urn:example:unverified")
                .put("code", "synthetic").put("version", "1").put("status", "proposed");
        for (var fmt : List.of("sdc", "opt")) {
            var proposal = project(compact(model), fmt, "extended", DATE);
            review(proposal);
            check(proposal.at("/report/markdown").asText().contains("UNVERIFIED_TERMS"));
            check(proposal.at("/manifest/links/1/terms/0").equals(term));
            check(!proposal.get("native").toString().contains("urn:example:unverified"));
            term.put("status", "verified");
            blocked(project(compact(model), fmt, "extended", DATE), null);
            term.put("status", "proposed");
        }
    }

    public static void main(String[] args) throws Exception {
        terms();
        for (var fmt : List.of("sdc", "opt")) {
            for (var name : List.of("activity-window", "episode-review", "paired-measurements", "family-history"))
                projection(name, fmt);
            independent(fmt);
        }
        var model = (ObjectNode) JsonIO.parse(file("clinical-models", "activity-window.json"));
        object(model, "/clinical/1/collection/count").put("min", 0);
        object(model, "/clinical/2/occurs").put("min", 0);
        blocked(project(compact(model), "sdc", "extended", DATE, "clinical-order"), "FHIR_EMPTY_GROUP");
        blocked(project(compact(model), "opt", "extended", DATE), "OPT_COLLECTION");
        var lower = file("authoring", "episode-review.json");
        blocked(project(lower, "sdc", "extended", DATE), "SCOPED_DEFINITION_REQUIRED");
        var invalid = "{\"private-synthetic-marker\":1}".getBytes(UTF_8);
        for (var fmt : List.of("sdc", "opt")) {
            var refusal = inspect(invalid, fmt, DATE);
            blocked(refusal, null);
            check(!refusal.toString().contains("private-synthetic-marker"));
        }
        System.out.println(checks + " scoped mapping checks passed.");
    }
}
