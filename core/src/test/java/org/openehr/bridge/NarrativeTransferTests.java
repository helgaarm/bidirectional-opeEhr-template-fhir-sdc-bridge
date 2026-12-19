package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.List;
import org.openehr.bridge.AbsenceTransfer.Inputs;

import static java.nio.charset.StandardCharsets.UTF_8;
import static org.openehr.bridge.Bridge.sha256;
import static org.openehr.bridge.Conversions.compact;
import static org.openehr.bridge.ScopedManifest.definitionHash;

/** The narrative must agree with the independently recovered sample, even after re-pinning. */
public final class NarrativeTransferTests {
    private static final String DATE = "2026-12-18";
    private static final String ZERO = "0".repeat(64);
    private static int checks;

    private static void check(boolean ok) {
        if (!ok) throw new AssertionError("Narrative transfer check " + (checks + 1));
        checks++;
    }

    private static void blocked(JsonNode result, String code) {
        check(ScopedMappingTests.warningScope(result));
        check(result.size() == 2 && result.has("schemaVersion")
                && "blocked".equals(result.at("/report/status").asText()));
        var actual = result.at("/report/issues/0/code").asText();
        if (!code.equals(actual)) throw new AssertionError("Expected " + code + ", got " + actual);
        checks++;
    }

    private static void refuses(Runnable action) {
        try { action.run(); } catch (IllegalArgumentException expected) { checks++; return; }
        throw new AssertionError("Expected narrative extraction refusal");
    }

    private static ObjectNode parse(byte[] bytes) { return (ObjectNode) JsonIO.parse(bytes); }
    private static ObjectNode at(JsonNode node, String path) { return (ObjectNode) node.requiredAt(path); }
    private static byte[] bytes(JsonNode node) {
        return node.isTextual() ? node.asText().getBytes(UTF_8) : compact(node);
    }

    private static Inputs original(String format, byte[] model, byte[] sample, byte[] execution) throws Exception {
        boolean opt = format.equals("opt");
        var draft = AbsenceMappings.project(model, format, "extended", DATE, opt ? "clinical" : "clinical-order");
        var definition = bytes(draft.required("native"));
        var manifest = JsonIO.read(Path.of("examples/absence-manifests/" + format + ".json"));
        var context = JsonIO.read(Path.of("examples/absence-contexts/" + (opt ? "composition" : "sdc") + ".json"));
        String pin = sha256(manifest);
        var result = opt ? AbsenceSamples.encodeRecord(DATE, definition, manifest, pin, sample, execution, sha256(execution))
                : AbsenceSamples.encode(format, DATE, definition, manifest, pin, sample);
        check(Arrays.equals(context, compact(result.required("context"))));
        return new Inputs(definition, manifest, pin, compact(result.required("native")), context, sha256(context));
    }

    private static Inputs repin(Inputs source, ObjectNode response, ObjectNode context) {
        var data = compact(response);
        var identities = compact(context.put("nativeSha256", sha256(data)));
        return new Inputs(source.definition(), source.manifest(), source.manifestPin(), data,
                identities, sha256(identities));
    }

    private static void compare(String format, Inputs source, Inputs plain, Inputs target, byte[] execution,
                                byte[] model, byte[] sample) {
        String layout = format.equals("opt") ? "clinical-order" : "clinical";
        String pin = sha256(execution);
        byte[][] inputs = {source.definition(), source.manifest(), source.data(), source.context(), execution};
        var before = Arrays.stream(inputs).map(byte[]::clone).toArray(byte[][]::new);
        var baseline = AbsenceTransfer.transferRecord(plain, format, "extended", DATE, layout, execution, pin);
        var result = AbsenceTransfer.transferNarrative(source, format, "extended", DATE, layout, execution, pin);
        check(ScopedMappingTests.warningScope(result));
        var report = result.required("report");
        check(report.path("operationOutcome").equals(ConversionWarning.outcome()));
        check("review".equals(report.path("status").asText()) && !report.path("clinicalApproval").asBoolean(true));
        check("absence-narrative/1.0.0".equals(report.path("policy").asText()));
        check(sha256(source.data()).equals(report.path("sourceDataSha256").asText()));
        check(sha256(target.data()).equals(report.path("targetDataSha256").asText()));
        check(target.contextPin().equals(report.path("targetContextSha256").asText()));
        check(parse(model).equals(result.get("model")) && parse(sample).equals(result.get("sample")));
        for (String part : List.of("model", "sample", "definition", "manifest"))
            check(Arrays.equals(bytes(baseline.required(part)), bytes(result.required(part))));
        check(Arrays.equals(target.definition(), bytes(result.required("definition"))));
        check(Arrays.equals(target.manifest(), compact(result.required("manifest"))));
        check(Arrays.equals(target.data(), compact(result.required("data"))));
        check(Arrays.equals(target.context(), compact(result.required("context"))));
        if (format.equals("opt")) {
            var stripped = parse(target.data());
            stripped.remove("text");
            check(Arrays.equals(compact(stripped), compact(baseline.required("data"))));
        }

        var receipt = compact(result);
        check(Arrays.equals(target.data(), AbsenceTransfer.extractNarrative(source, execution, pin, receipt, "data")));
        refuses(() -> AbsenceTransfer.extractRecord(source, execution, pin, receipt, "data"));
        refuses(() -> AbsenceTransfer.extractNarrative(source, execution, pin, compact(baseline), "data"));
        var changed = result.deepCopy();
        at(changed, "/report/operationOutcome/issue/0").put("severity", "error");
        refuses(() -> AbsenceTransfer.extractNarrative(source, execution, pin, compact(changed), "data"));
        at(result, "/report/decoded").put("clinicalApproval", true);
        refuses(() -> AbsenceTransfer.extractNarrative(source, execution, pin, compact(result), "context"));
        blocked(AbsenceTransfer.transferNarrative(source, format, "strict", DATE, layout, execution, pin),
                "STRICT_REQUIRES_NATIVE");
        blocked(AbsenceTransfer.transferNarrative(source, format, "extended", DATE, layout, execution, ZERO),
                "EXECUTION_LOCK");
        check(Arrays.deepEquals(before, inputs));
    }

    private static ObjectNode reverse(Inputs response, byte[] execution) {
        return AbsenceTransfer.transferNarrative(response, "sdc", "extended", DATE, "clinical",
                execution, sha256(execution));
    }

    private static void tampering(Inputs source, Inputs plain, byte[] execution) {
        blocked(reverse(plain, execution), "NARRATIVE_REQUIRED");
        blocked(reverse(new Inputs(source.definition(), source.manifest(), source.manifestPin(), source.data(),
                plain.context(), plain.contextPin()), execution), "DATA_LOCK");
        blocked(reverse(new Inputs(source.definition(), source.manifest(), source.manifestPin(), source.data(),
                source.context(), ZERO), execution), "CONTEXT_LOCK");
        blocked(AbsenceTransfer.transferRecord(source, "sdc", "extended", DATE, "clinical", execution,
                sha256(execution)), "QR_HEADER");
        blocked(AbsenceTransfer.transfer(source, "sdc", "extended", DATE, "clinical"), "QR_HEADER");

        var original = at(parse(source.data()), "/text");
        String html = original.required("div").asText();
        blocked(reverse(repin(source, parse(source.data()).put("text", html), parse(source.context())), execution),
                "NARRATIVE_REQUIRED");
        var completed = parse(source.data()).put("status", "completed");
        blocked(reverse(repin(source, completed, parse(source.context())), execution), "QR_HEADER");
        for (var altered : List.of(original.deepCopy().put("status", "generated"),
                original.deepCopy().put("div", html.replace("2024-05-01", "2024-05-02")),
                original.deepCopy().put("div", html.replace("</div>", "<script>untrusted()</script></div>")),
                original.deepCopy().put("id", "untrusted"))) {
            var response = parse(source.data());
            response.set("text", altered);
            var refusal = reverse(repin(source, response, parse(source.context())), execution);
            blocked(refusal, "NARRATIVE_MISMATCH");
            check(!refusal.toString().contains("untrusted"));
        }
        var response = parse(source.data());
        response.set("text", response.remove("text")); // Same JSON values, different native bytes.
        blocked(reverse(repin(source, response, parse(source.context())), execution), "NATIVE_REPLAY");
        response = parse(source.data());
        response.putObject("meta").put("versionId", "2");
        blocked(reverse(repin(source, response, parse(source.context())), execution), "QR_HEADER");
    }

    private static void stale(Inputs source, byte[] execution, byte[] model, byte[] sample) {
        // Change either an answer or a date held only by the context. Refresh every binding except the text.
        for (boolean answer : List.of(true, false)) {
            var changed = parse(sample);
            var response = parse(source.data());
            var context = parse(source.context());
            if (answer) {
                at(changed, "/occurrences/1").put("booleanValue", true);
                at(response, "/item/0/item/0/answer/0").put("valueBoolean", true);
            } else {
                at(changed, "/occurrences/2/context/effective").put("at", "2024-05-02");
                at(context, "/rows/2/context/effective").put("at", "2024-05-02");
            }
            context.put("sampleSha256", definitionHash(changed));
            var rebound = compact(parse(execution).put("sampleSha256", definitionHash(changed)));
            blocked(reverse(repin(source, response, context), rebound), "NARRATIVE_MISMATCH");
            response.set("text", FamilyNarrative.render(parse(model), changed));
            check(changed.equals(reverse(repin(source, response, context), rebound).get("sample")));
        }
    }

    public static void main(String[] args) throws Exception {
        var model = JsonIO.read(Path.of("examples/clinical-models/family-history.json"));
        var sample = JsonIO.read(Path.of("examples/clinical-samples/family-history.json"));
        var execution = JsonIO.read(Path.of("examples/absence-execution/family-history.json"));
        var composition = original("opt", model, sample, execution);
        var plain = original("sdc", model, sample, execution);
        var data = parse(plain.data());
        check(!data.has("text"));
        var items = data.remove("item");
        data.set("text", FamilyNarrative.render(parse(model), parse(sample)));
        data.set("item", items);
        var response = repin(plain, data, parse(plain.context()));
        compare("opt", composition, composition, response, execution, model, sample);
        compare("sdc", response, plain, composition, execution, model, sample);
        tampering(response, plain, execution);
        stale(response, execution, model, sample);
        System.out.println(checks + " narrative transfer checks passed.");
    }
}
