package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.List;
import java.util.function.Consumer;

import static java.nio.charset.StandardCharsets.UTF_8;
import static org.openehr.bridge.Conversions.compact;

/** The same wording can refer to different subjects. No clinical state follows from silence. */
public final class AbsenceTests {
    private static int checks;
    private static final String DATE = "2026-12-18";
    private static final String EXTENDED = "extended";
    private static final String ZERO = "0".repeat(64);

    private static void check(boolean value) {
        if (!value) throw new AssertionError("Absence check " + (checks + 1));
        checks++;
    }

    private static void refuses(Runnable call) {
        try { call.run(); } catch (IllegalArgumentException expected) { checks++; return; }
        throw new AssertionError("Expected extract refusal");
    }

    private static void blocked(JsonNode result, String code) {
        check(ScopedMappingTests.warningScope(result));
        check(result.size() == 2 && result.has("schemaVersion") && result.at("/report/status").asText().equals("blocked"));
        check(!result.at("/report/clinicalApproval").asBoolean(true));
        if (code != null && !code.equals(result.at("/report/issues/0/code").asText()))
            throw new AssertionError("Expected " + code + ", got " + result.at("/report/issues/0/code"));
        check(!result.at("/report/issues").isEmpty());
    }

    private static void review(JsonNode result) {
        check(ScopedMappingTests.warningScope(result));
        var report = result.get("report");
        if (!report.get("status").asText().equals("review")) throw new AssertionError(report.at("/issues/0/code").asText());
        check(!report.get("clinicalApproval").asBoolean(true));
        check(!report.get("standaloneEquivalent").asBoolean(true));
        check(!report.get("sourceReconstruction").asBoolean(true));
        check(report.get("semanticEquivalence").asText().equals("not-assessed"));
        check(report.get("behaviouralEquivalence").asText().equals("not-assessed"));
        check(!report.get("markdown").asText().isBlank());
    }

    private static ObjectNode at(JsonNode doc, String path) { return (ObjectNode)doc.at(path); }
    private static ObjectNode read(String dir) throws Exception {
        return (ObjectNode) JsonIO.parse(JsonIO.read(Path.of("examples", dir, "family-history.json")));
    }

    private record Draft(String fmt, byte[] definition, byte[] manifest, String pin) {
        boolean sdc() { return fmt.equals("sdc"); }
        ObjectNode encode(JsonNode sample) {
            return AbsenceSamples.encode(fmt, DATE, definition, manifest, pin, compact(sample));
        }
        ObjectNode decode(byte[] data, byte[] side) {
            return AbsenceSamples.decode(fmt, DATE, definition, manifest, pin, data, side, Bridge.sha256(side));
        }
        void altered(Consumer<ObjectNode> change) {
            ObjectNode modified = (ObjectNode)JsonIO.parse(manifest);
            change.accept(modified);
            var raw = compact(modified);
            blocked(AbsenceMappings.importModel(definition, raw, Bridge.sha256(raw), fmt, EXTENDED, DATE), null);
        }
        ObjectNode cross(AbsenceTransfer.Inputs input) {
            return AbsenceTransfer.transfer(input, fmt, EXTENDED, DATE, sdc() ? "clinical" : "clinical-order");
        }
        byte[] nativeRows(ObjectNode result) {
            return sdc() ? compact(result.get("native")) : result.get("native").asText().getBytes(UTF_8);
        }
    }

    private static ObjectNode project(ObjectNode model, String fmt) {
        return AbsenceMappings.project(compact(model), fmt, EXTENDED, DATE, fmt.equals("sdc") ? "clinical-order" : "clinical");
    }

    private static Draft draft(ObjectNode model, String fmt) {
        ObjectNode result = project(model, fmt);
        review(result);
        check(result.at("/report/coverage/structurallyBound").intValue() == model.get("clinical").size());
        check(result.at("/report/coverage/verifiedClinicalBindings").intValue() == 0);
        byte[] input = compact(model), receipt = compact(result);
        byte[] nativeBytes = AbsenceMappings.extract(input, receipt, "native");
        byte[] manifest = AbsenceMappings.extract(input, receipt, "manifest");
        String pin = Bridge.sha256(manifest);
        var restored = AbsenceMappings.importModel(nativeBytes, manifest, pin, fmt, EXTENDED, DATE);
        review(restored);
        check(model.equals(restored.get("model")));
        check(pin.equals(result.at("/report/manifestSha256").asText()));
        check(Bridge.sha256(nativeBytes).equals(result.at("/report/nativeSha256").asText()));
        return new Draft(fmt, nativeBytes, manifest, pin);
    }

    private static void controls(ObjectNode model, Draft d) {
        byte[] src = compact(model);
        String layout = d.sdc() ? "clinical-order" : "clinical";
        blocked(ScopedMappings.project(src, d.fmt, EXTENDED, DATE, layout), d.sdc() ? "FHIR_EMPTY_GROUP" : "OPT_COLLECTION");
        blocked(AbsenceMappings.project(src, d.fmt, "strict", DATE, layout), "STRICT_REQUIRES_NATIVE");
        blocked(AbsenceMappings.importModel(d.definition, d.manifest, d.pin, d.fmt, "strict", DATE), "STRICT_REQUIRES_NATIVE");
        blocked(AbsenceMappings.importModel(d.definition, d.manifest, ZERO, d.fmt, EXTENDED, DATE), "MANIFEST_LOCK");
        blocked(AbsenceMappings.importModel(d.definition, null, null, d.fmt, EXTENDED, DATE), "MAPPING_REQUIRED");
        blocked(AbsenceMappings.importModel((new String(d.definition, UTF_8) + "\n").getBytes(UTF_8),
                d.manifest, d.pin, d.fmt, EXTENDED, DATE), "NATIVE_HASH_MISMATCH");
        d.altered(m -> m.put("source", "opaque"));
        d.altered(m -> m.put("modelId", "different-id"));
        d.altered(m -> at(m, "/branch/collection").put("required", true));
        d.altered(m -> at(m, "/branch/occurs").put("min", 0));
        d.altered(m -> at(m, "/branch/markers/0").put("key", m.at("/branch/markers/1/key").asText()));
        d.altered(m -> at(m, "/branch/markers/1").put("reasonIndex", 1));
        d.altered(m -> at(m, "/branch/absence/reasons/0").put("version", "2"));
        d.altered(m -> at(m, "/branch/markers/0").put("state", "empty"));
        d.altered(m -> at(m, "/structure/links/3").put("scopeId", "history"));
        d.altered(m -> at(m, "/structure").put("origin", "independent"));
        var inner = compact(JsonIO.parse(d.manifest).get("structure"));
        blocked(ScopedMappings.importModel(d.definition, inner, Bridge.sha256(inner), d.fmt, EXTENDED, DATE),
                "ABSENCE_POLICY_REQUIRED");
        var collision = model.deepCopy();
        at(collision, "/clinical/3").put("label", "[Bridge] Details collection absent");
        blocked(project(collision, d.fmt), "RESERVED_MARKER");
        var renamed = AbsenceBranch.expand(model).structure().put("id", "renamed");
        blocked(ScopedMappings.project(compact(renamed), d.fmt, EXTENDED, DATE, layout), "ABSENCE_POLICY_REQUIRED");
        if (d.sdc()) {
            var resource = (ObjectNode)JsonIO.parse(d.definition);
            resource.remove("url");
            blocked(ScopedMappings.importModel(compact(resource), inner, Bridge.sha256(inner), d.fmt, EXTENDED, DATE),
                    "ABSENCE_POLICY_REQUIRED");
            blocked(AbsenceMappings.project(src, d.fmt, EXTENDED, DATE, "authored"), "LAYOUT");
        }
        var changed = project(model, d.fmt);
        at(changed, "/report").put("clinicalApproval", true);
        refuses(() -> AbsenceMappings.extract(src, compact(changed), "native"));
    }

    private static void dataControls(Draft d, ObjectNode sample, ObjectNode result) {
        byte[] raw = d.nativeRows(result), side = compact(result.get("context"));
        String pin = Bridge.sha256(side);
        check(result.at("/report/contextSha256").asText().equals(pin));
        check(Arrays.equals(raw, AbsenceSamples.extract(d.definition, d.manifest, d.pin, compact(sample),
                compact(result), "native")));
        blocked(AbsenceSamples.decode(d.fmt, DATE, d.definition, d.manifest, d.pin, raw, side, ZERO), "CONTEXT_LOCK");
        var context = at(result, "/context");
        blocked(d.decode(raw, compact(context.deepCopy().put("manifestSha256", ZERO))), "BINDING_LOCK");
        var changed = context.deepCopy();
        at(changed, "/rows/2/context").put("subjectId", "private-synthetic-probe");
        var conflict = d.decode(raw, compact(changed));
        blocked(conflict, "SAMPLE_LOCK");
        check(!conflict.toString().contains("private-synthetic-probe"));
        changed = context.deepCopy();
        at(changed, "/rows/3").put("booleanValue", false);
        blocked(d.decode(raw, compact(changed)), "CONTEXT_SCHEMA");
        changed = context.deepCopy();
        changed.withArray("rows").remove(3);
        blocked(d.decode(raw, compact(changed)), null);
        var facts = ScopedMappings.read(d.fmt, d.definition);
        var tree = d.sdc() ? AbsenceResponse.read(raw, facts) : AbsenceTree.read(raw, facts);
        var alternatives = tree.at("/0/children/1/children");
        var other = tree.at("/0/children/2/children");
        String original = alternatives.get(0).get("key").asText();
        check(!original.equals(other.get(0).get("key").asText()));
        for (String mutation : List.of("marker-false", "multiple", "swapped", "personal-true")) {
            var modified = tree.deepCopy();
            switch (mutation) {
                case "marker-false" -> at(modified, "/0/children/1/children/0").put("answer", false);
                case "multiple" -> at(modified, "/0/children/1").withArray("children").insert(0, other.get(0));
                case "swapped" -> {
                    at(modified, "/0/children/1").set("children", other);
                    at(modified, "/0/children/2").set("children", alternatives);
                }
                case "personal-true" -> at(modified, "/0/children/0").put("answer", true);
            }
            var altered = d.sdc() ? AbsenceResponse.write(facts, modified) : AbsenceTree.write(facts, modified);
            blocked(d.decode(altered, side), "DATA_LOCK");
            var updated = compact(context.deepCopy().put("nativeSha256", Bridge.sha256(altered)));
            blocked(d.decode(altered, updated), switch (mutation) {
                case "marker-false" -> "MARKER_MUST_BE_TRUE";
                case "multiple" -> "ALTERNATIVE_COUNT";
                case "personal-true" -> "SAMPLE_LOCK";
                default -> null;
            });
            var input = new AbsenceTransfer.Inputs(d.definition, d.manifest, d.pin, altered, updated, Bridge.sha256(updated));
            var refused = d.cross(input);
            blocked(refused, null);
            check(!refused.has("sample") && !refused.has("context") && !refused.has("data"));
        }
    }

    private static void transfer(ObjectNode model, ObjectNode sample, Draft source, Draft target, boolean controls) {
        var result = source.encode(sample);
        review(result);
        byte[] raw = source.nativeRows(result), side = compact(result.get("context"));
        var back = source.decode(raw, side);
        review(back);
        check(back.get("sample").equals(sample));
        var input = new AbsenceTransfer.Inputs(source.definition, source.manifest, source.pin, raw, side, Bridge.sha256(side));
        var route = source.cross(input);
        review(route);
        check(route.at("/report/operationOutcome").equals(ConversionWarning.outcome()));
        check(route.get("model").equals(model) && route.get("sample").equals(sample));
        check(route.get("manifest").equals(JsonIO.parse(target.manifest)));
        var goal = target.encode(sample);
        check(route.get("data").equals(goal.get("native")) && route.get("context").equals(goal.get("context")));
        check(route.at("/report/targetNativeSha256").asText().equals(Bridge.sha256(target.definition)));
        check(target.decode(target.nativeRows(goal), compact(route.get("context"))).get("sample").equals(sample));
        if (controls) {
            dataControls(source, sample, result);
            check(Arrays.equals(target.definition, AbsenceTransfer.extract(input, compact(route), "definition")));
            if (!source.sdc()) blocked(AbsenceTransfer.transfer(input, source.fmt, EXTENDED, DATE, "authored"), "LAYOUT");
            blocked(AbsenceTransfer.transfer(input, source.fmt, "strict", DATE, "clinical"), "STRICT_REQUIRES_NATIVE");
            at(route, "/report/decoded").put("clinicalApproval", true);
            refuses(() -> AbsenceTransfer.extract(input, compact(route), "sample"));
        }
    }

    private static ObjectNode revised(ObjectNode model, ObjectNode sample) {
        return sample.deepCopy().put("clinicalSha256", ScopedManifest.clinicalHash(model))
                .put("modelId", model.get("id").asText());
    }

    private static void variants(ObjectNode original, ObjectNode initial) {
        var model = original.deepCopy().put("id", "synthetic-alternatives");
        at(model, "/clinical/2/collection/count").put("min", 0);
        at(model, "/clinical/3/occurs").put("min", 0);
        var absence = at(model, "/clinical/3/absence").put("allowEmpty", true);
        absence.withArray("reasons").add(at(absence, "/reasons/0").deepCopy().put("version", "2"));
        var q = draft(model, "sdc");
        var opt = draft(model, "opt");
        var seen = new java.util.HashSet<String>();
        for (String state : List.of("absent", "present-empty", "field-empty", "version-1", "version-2", "true", "false")) {
            var sample = revised(model, initial);
            var child = at(sample, "/occurrences/3");
            switch (state) {
                case "absent", "present-empty" -> {
                    at(sample, "/occurrences/2").put("collectionPresent", state.equals("present-empty"));
                    sample.withArray("occurrences").remove(3);
                }
                case "field-empty" -> { child.remove("absentReason"); child.put("empty", true); }
                case "version-2" -> at(child, "/absentReason").put("version", "2");
                case "true", "false" -> { child.remove("absentReason"); child.put("booleanValue", state.equals("true")); }
            }
            for (var d : List.of(q, opt)) {
                var encoded = d.encode(sample);
                review(encoded);
                check(seen.add(Bridge.sha256(d.nativeRows(encoded))));
                var returned = d.decode(d.nativeRows(encoded), compact(encoded.get("context")));
                check(sample.equals(returned.get("sample")));
            }
        }
        check(seen.size() == 14);
        for (var d : List.of(q, opt)) {
            var invalid = revised(model, initial);
            at(invalid, "/occurrences/3/absentReason").put("version", "3");
            blocked(d.encode(invalid), "UNKNOWN_ABSENCE_REASON");
            invalid = revised(model, initial);
            at(invalid, "/occurrences/2").put("collectionPresent", false);
            blocked(d.encode(invalid), "ABSENT_COLLECTION");
            invalid = revised(model, initial);
            at(invalid, "/occurrences/3").put("booleanValue", false);
            blocked(d.encode(invalid), null);
            blocked(d.encode(initial), "CLINICAL_REVISION_MISMATCH");
        }
    }

    public static void main(String[] args) throws Exception {
        var model = read("clinical-models");
        var sample = read("clinical-samples");
        var fhir = draft(model, "sdc");
        var opt = draft(model, "opt");
        for (var d : List.of(fhir, opt)) {
            controls(model, d);
            var target = d.sdc() ? opt : fhir;
            transfer(model, sample, d, target, true);
            var stated = sample.deepCopy();
            var child = at(stated, "/occurrences/3");
            child.remove("absentReason");
            child.put("booleanValue", false);
            transfer(model, stated, d, target, false);
            child.remove("booleanValue");
            child.put("empty", true);
            blocked(d.encode(stated), "EMPTY_FIELD_FORBIDDEN");
            var missing = sample.deepCopy();
            missing.withArray("occurrences").remove(3);
            blocked(d.encode(missing), "COLLECTION_COUNT");
            var changed = model.deepCopy();
            at(changed, "/clinical/0/collection").put("required", false);
            blocked(project(changed, d.fmt), "MULTIPLE_OPTIONAL_COLLECTIONS");
            blocked(project(readEpisode(), d.fmt), "AUTHORED_VIEW_UNSUPPORTED");
        }
        variants(model, sample);
        System.out.println(checks + " explicit absence checks passed.");
    }

    private static ObjectNode readEpisode() throws Exception {
        return (ObjectNode) JsonIO.parse(JsonIO.read(Path.of("examples/clinical-models/episode-review.json")));
    }
}
