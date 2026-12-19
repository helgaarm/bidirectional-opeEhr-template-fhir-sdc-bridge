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

/** Both directions must recover the same clinical declarations, including each relative's own state. */
public final class AbsenceRecordTests {
    private static final String DATE = "2026-12-18";
    private static final String ZERO = "0".repeat(64);
    private static int checks;

    private static void check(boolean ok) {
        if (!ok) throw new AssertionError("Absence record check " + (checks + 1));
        checks++;
    }

    private static ObjectNode at(JsonNode root, String path) { return (ObjectNode) root.requiredAt(path); }
    private static ObjectNode parse(byte[] bytes) { return (ObjectNode) JsonIO.parse(bytes); }

    private static void review(JsonNode result) {
        check(ScopedMappingTests.warningScope(result));
        var report = result.get("report");
        if (!"review".equals(report.path("status").textValue()))
            throw new AssertionError("Unexpected refusal " + report.at("/issues/0/code").asText());
        check(!report.path("clinicalApproval").asBoolean(true));
        check(!report.path("standaloneEquivalent").asBoolean(true));
        check(!report.path("sourceReconstruction").asBoolean(true));
        check("not-assessed".equals(report.path("semanticEquivalence").asText()));
    }

    private static void blocked(JsonNode result, String code) {
        check(ScopedMappingTests.warningScope(result));
        check(result.has("schemaVersion") && result.size() == 2 && "blocked".equals(result.at("/report/status").asText()));
        check(!result.at("/report/clinicalApproval").asBoolean(true));
        var actual = result.at("/report/issues/0/code").asText();
        if (!code.equals(actual)) throw new AssertionError("Expected " + code + ", got " + actual);
        checks++;
    }

    private static void refuses(Runnable extract) {
        try { extract.run(); } catch (IllegalArgumentException expected) { checks++; return; }
        throw new AssertionError("Expected record extraction refusal");
    }

    private record Draft(String format, byte[] definition, byte[] manifest, String pin) {
        boolean opt() { return format.equals("opt"); }
        String targetLayout() { return opt() ? "clinical-order" : "clinical"; }

        Inputs bind(byte[] data, byte[] context) {
            return new Inputs(definition, manifest, pin, data, context, sha256(context));
        }

        ObjectNode encode(ObjectNode sample, byte[] execution) {
            return opt() ? AbsenceSamples.encodeRecord(DATE, definition, manifest, pin, compact(sample),
                    execution, sha256(execution))
                    : AbsenceSamples.encode(format, DATE, definition, manifest, pin, compact(sample));
        }

        Inputs inputs(ObjectNode sample, byte[] execution) {
            var result = encode(sample, execution);
            review(result);
            var data = compact(result.get("native"));
            var context = compact(result.get("context"));
            check(sha256(data).equals(result.at("/context/nativeSha256").asText()));
            check(definitionHash(sample).equals(result.at("/context/sampleSha256").asText()));
            check(sha256(context).equals(result.at("/report/contextSha256").asText()));
            var identities = result.at("/context/rows");
            check(identities.size() == sample.get("occurrences").size());
            for (int i = 0; i < identities.size(); i++) {
                var row = sample.get("occurrences").get(i);
                var expected = JsonIO.MAPPER.createObjectNode().put("id", row.get("id").asText());
                if (row.has("context")) expected.set("context", row.get("context"));
                check(identities.get(i).equals(expected));
            }
            var returned = opt() ? AbsenceSamples.decodeRecord(DATE, definition, manifest, pin, data,
                    context, sha256(context), execution, sha256(execution))
                    : AbsenceSamples.decode(format, DATE, definition, manifest, pin, data, context, sha256(context));
            review(returned);
            check(sample.equals(returned.get("sample")));
            return bind(data, context);
        }

        ObjectNode transfer(Inputs source, byte[] execution) {
            return AbsenceTransfer.transferRecord(source, format, "extended", DATE, targetLayout(),
                    execution, sha256(execution));
        }
    }

    private static Draft project(ObjectNode model, String format) {
        var result = AbsenceMappings.project(compact(model), format, "extended", DATE,
                format.equals("opt") ? "clinical" : "clinical-order");
        review(result);
        var nativeDefinition = result.get("native");
        var manifest = compact(result.get("manifest"));
        return new Draft(format, nativeDefinition.isTextual() ? nativeDefinition.textValue().getBytes(UTF_8)
                : compact(nativeDefinition), manifest, sha256(manifest));
    }

    private static void compare(Draft draft, Inputs source, Inputs target, byte[] execution,
                                ObjectNode model, ObjectNode sample, boolean controls) {
        var result = draft.transfer(source, execution);
        review(result);
        var report = result.get("report");
        check("absence-record/1.0.0".equals(report.path("policy").textValue()));
        check(report.path("operationOutcome").equals(ConversionWarning.outcome()));
        check("independent-check-required".equals(report.path("recordValidation").textValue()));
        check((draft.opt() ? "COMPOSITION" : "QuestionnaireResponse").equals(report.path("sourceDataType").textValue()));
        check((draft.opt() ? "QuestionnaireResponse" : "COMPOSITION").equals(report.path("targetDataType").textValue()));
        check(sha256(execution).equals(report.path("executionSha256").textValue()));
        check(sha256(source.data()).equals(report.path("sourceDataSha256").textValue()));
        check(sha256(target.data()).equals(report.path("targetDataSha256").textValue()));
        check(target.contextPin().equals(report.path("targetContextSha256").textValue()));
        check(definitionHash(model).equals(report.path("definitionSha256").textValue()));
        check(definitionHash(sample).equals(report.path("sampleSha256").textValue()));
        check(model.equals(result.get("model")) && sample.equals(result.get("sample")));
        var definition = result.get("definition");
        check(Arrays.equals(target.definition(), definition.isTextual() ? definition.asText().getBytes(UTF_8)
                : compact(definition)));
        check(Arrays.equals(target.manifest(), compact(result.get("manifest"))));
        check(Arrays.equals(target.data(), compact(result.get("data"))));
        check(Arrays.equals(target.context(), compact(result.get("context"))));
        if (controls) {
            var receipt = compact(result);
            check(Arrays.equals(target.data(), AbsenceTransfer.extractRecord(source, execution, sha256(execution),
                    receipt, "data")));
            refuses(() -> AbsenceTransfer.extractRecord(source, execution, ZERO, receipt, "sample"));
            refuses(() -> AbsenceTransfer.extract(source, receipt, "data"));
            at(result, "/report/decoded").put("clinicalApproval", true);
            refuses(() -> AbsenceTransfer.extractRecord(source, execution, sha256(execution), compact(result), "data"));
            controls(draft, source, execution, sample);
        }
    }

    private static void controls(Draft draft, Inputs source, byte[] execution, ObjectNode sample) {
        blocked(AbsenceTransfer.transferRecord(source, draft.format, "strict", DATE, draft.targetLayout(),
                execution, sha256(execution)), "STRICT_REQUIRES_NATIVE");
        blocked(AbsenceTransfer.transferRecord(source, draft.format, "extended", DATE, draft.targetLayout(),
                execution, ZERO), "EXECUTION_LOCK");
        blocked(AbsenceTransfer.transferRecord(source, draft.format, "extended", DATE, draft.targetLayout(),
                null, null), "EXECUTION_LOCK");
        blocked(draft.transfer(new Inputs(source.definition(), source.manifest(), ZERO, source.data(),
                source.context(), source.contextPin()), execution), "MANIFEST_LOCK");
        blocked(draft.transfer(new Inputs(source.definition(), source.manifest(), source.manifestPin(), source.data(),
                source.context(), ZERO), execution), "CONTEXT_LOCK");
        blocked(draft.transfer(source, compact(parse(execution).put("indexSubjectId", "relative-a"))), "RECORD_SUBJECT");
        for (String hash : List.of("definitionSha256", "sampleSha256"))
            blocked(draft.transfer(source, compact(parse(execution).put(hash, ZERO))), "EXECUTION_BINDING");
        for (String date : List.of("2025-02-29T10:00:00+01:00", "2026-12-18T10:00:00", "2026-12-18T10:00:00-00:00"))
            blocked(draft.transfer(source, compact(parse(execution).put("startTime", date))), "EXECUTION_SCHEMA");

        var context = parse(source.context());
        at(context, "/rows/2/context").put("subjectId", "synthetic-other-relative");
        var refusal = draft.transfer(draft.bind(source.data(), compact(context)), execution);
        blocked(refusal, "SAMPLE_LOCK");
        check(!refusal.toString().contains("synthetic-other-relative"));

        // A fresh pin on a changed native answer and context still cannot authorize a new clinical sample.
        var nativeData = parse(source.data());
        if (draft.opt()) at(nativeData, "/content/0/data/items/0/items/0/value").put("value", true);
        else at(nativeData, "/item/0/item/0/answer/0").put("valueBoolean", true);
        var altered = compact(nativeData);
        blocked(draft.transfer(draft.bind(altered, source.context()), execution), "DATA_LOCK");
        context = parse(source.context()).put("nativeSha256", sha256(altered));
        blocked(draft.transfer(draft.bind(altered, compact(context)), execution), "SAMPLE_LOCK");
        var changed = sample.deepCopy();
        at(changed, "/occurrences/1").put("booleanValue", true);
        context.put("sampleSha256", definitionHash(changed));
        blocked(draft.transfer(draft.bind(altered, compact(context)), execution), "EXECUTION_BINDING");

        if (draft.opt()) {
            extraction(draft, source, sample, execution);
            blocked(draft.transfer(source, compact(parse(execution).put("composerName", "Synthetic alternate"))),
                    "ABSENCE_COMPOSITION_HEADER");
            var misleading = parse(source.data());
            at(misleading, "/content/0/data/items/0/items/1/items/0/value").put("value", false);
            var marker = compact(misleading);
            var updated = compact(parse(source.context()).put("nativeSha256", sha256(marker)));
            blocked(draft.transfer(draft.bind(marker, updated), execution), "MARKER_MUST_BE_TRUE");
            blocked(AbsenceTransfer.transfer(source, "opt", "extended", DATE, "clinical-order"), "ABSENCE_TREE_UNSUPPORTED");
            var fragment = AbsenceSamples.encode("opt", DATE, draft.definition, draft.manifest, draft.pin, compact(sample));
            review(fragment);
            blocked(draft.transfer(draft.bind(fragment.get("native").asText().getBytes(UTF_8),
                    compact(fragment.get("context"))), execution), "ABSENCE_COMPOSITION_JSON");
        } else {
            var canonical = parse(source.definition()).get("url").asText();
            var changedVersion = parse(source.data()).put("questionnaire", canonical + "|2.0.0");
            var bytes = compact(changedVersion);
            var updated = compact(parse(source.context()).put("nativeSha256", sha256(bytes)));
            blocked(draft.transfer(draft.bind(bytes, updated), execution), "QR_HEADER");
        }
    }

    private static void extraction(Draft opt, Inputs source, ObjectNode sample, byte[] execution) {
        var result = opt.encode(sample, execution);
        var receipt = compact(result);
        var raw = compact(sample);
        var pin = sha256(execution);
        check(Arrays.equals(source.data(), AbsenceSamples.extractRecord(opt.definition, opt.manifest, opt.pin, raw,
                execution, pin, receipt, "native")));
        check(Arrays.equals(source.context(), AbsenceSamples.extractRecord(opt.definition, opt.manifest, opt.pin, raw,
                execution, pin, receipt, "context")));
        refuses(() -> AbsenceSamples.extract(opt.definition, opt.manifest, opt.pin, raw, receipt, "native"));
        at(result, "/native/composer").put("name", "Synthetic alternate");
        refuses(() -> AbsenceSamples.extractRecord(opt.definition, opt.manifest, opt.pin, raw,
                execution, pin, compact(result), "context"));
    }

    private record Pair(ObjectNode model, Draft opt, Draft sdc) {
        Pair(ObjectNode model) { this(model, project(model, "opt"), project(model, "sdc")); }

        void roundTrip(ObjectNode sample, byte[] execution, boolean controls) {
            var composition = opt.inputs(sample, execution);
            var response = sdc.inputs(sample, execution);
            var record = parse(composition.data());
            check("COMPOSITION".equals(record.path("_type").asText()));
            check(parse(execution).get("startTime").equals(record.at("/context/start_time/value")));
            check(parse(execution).get("composerName").equals(record.at("/composer/name")));
            check("in-progress".equals(parse(response.data()).path("status").asText()));
            compare(opt, composition, response, execution, model, sample, controls);
            compare(sdc, response, composition, execution, model, sample, controls);
        }
    }

    private static byte[] bind(byte[] execution, ObjectNode model, ObjectNode sample) {
        return compact(parse(execution).put("definitionSha256", definitionHash(model))
                .put("sampleSha256", definitionHash(sample)));
    }

    private static void variants(Pair pair, ObjectNode original, byte[] execution) {
        for (boolean value : List.of(true, false)) {
            var sample = original.deepCopy();
            var field = at(sample, "/occurrences/3");
            field.remove("absentReason");
            field.put("booleanValue", value);
            pair.roundTrip(sample, bind(execution, pair.model, sample), false);
        }
        var reordered = original.deepCopy();
        var rows = reordered.withArray("occurrences");
        rows.insert(2, rows.remove(4)); // The absent collection must not consume the next relative's field identity.
        var later = parse(execution).put("startTime", "2026-12-18T09:07:00-04:30").put("composerName", "Synthetic alternate");
        pair.roundTrip(reordered, bind(compact(later), pair.model, reordered), false);

        var model = pair.model.deepCopy().put("id", "synthetic-empty-details");
        at(model, "/clinical/2/collection/count").put("min", 0);
        at(model, "/clinical/3/occurs").put("min", 0);
        at(model, "/clinical/3/absence").put("allowEmpty", true);
        var optional = new Pair(model);
        var sample = original.deepCopy().put("modelId", model.get("id").asText())
                .put("clinicalSha256", ScopedManifest.clinicalHash(model));
        var field = at(sample, "/occurrences/3");
        field.remove("absentReason");
        field.put("empty", true);
        optional.roundTrip(sample, bind(execution, model, sample), false);
        sample.withArray("occurrences").remove(3);
        optional.roundTrip(sample, bind(execution, model, sample), false);
    }

    private static void invalidSamples(Pair pair, ObjectNode original, byte[] execution) {
        for (int i : new int[] {0, 2, 4}) {
            var other = original.deepCopy();
            at(other, "/occurrences/" + i + "/context").put("respondent", "relative-a");
            var changed = bind(execution, pair.model, other);
            blocked(pair.opt.encode(other, changed), "RECORD_RESPONDENT");
            // The general fragment can record another reporter. A transfer to this policy cannot.
            blocked(pair.sdc.transfer(pair.sdc.inputs(other, changed), changed), "RECORD_RESPONDENT");
        }
        var sample = original.deepCopy();
        at(sample, "/occurrences/3/absentReason").put("version", "2");
        blocked(pair.opt.encode(sample, bind(execution, pair.model, sample)), "UNKNOWN_ABSENCE_REASON");
        sample = original.deepCopy();
        at(sample, "/occurrences/2/context").put("subjectId", "index");
        blocked(pair.opt.encode(sample, bind(execution, pair.model, sample)), "SUBJECT_MISMATCH");
        sample = original.deepCopy();
        at(sample, "/occurrences/2/context/effective").put("at", "2024-02-30");
        blocked(pair.opt.encode(sample, bind(execution, pair.model, sample)), "INVALID_EVENT_TIME");
        sample = original.deepCopy();
        at(sample, "/occurrences/4/context/effective").put("at", "2026-03-01");
        blocked(pair.opt.encode(sample, bind(execution, pair.model, sample)), "OUTSIDE_PARENT_TIME");

        // A valid scoped model and response can still lie outside this historical EVALUATION policy.
        var current = pair.model.deepCopy();
        at(current, "/clinical/0").put("timing", "current");
        at(current, "/clinical/1").put("timing", "current");
        var draft = project(current, "sdc");
        sample = original.deepCopy().put("clinicalSha256", ScopedManifest.clinicalHash(current));
        var rebound = bind(execution, current, sample);
        blocked(draft.transfer(draft.inputs(sample, rebound), rebound), "RECORD_SUBJECT");
    }

    public static void main(String[] args) throws Exception {
        var model = parse(JsonIO.read(Path.of("examples/clinical-models/family-history.json")));
        var sample = parse(JsonIO.read(Path.of("examples/clinical-samples/family-history.json")));
        var execution = JsonIO.read(Path.of("examples/absence-execution/family-history.json"));
        var pair = new Pair(model);
        pair.roundTrip(sample, execution, true);
        variants(pair, sample, execution);
        invalidSamples(pair, sample, execution);
        System.out.println(checks + " absence record checks passed.");
    }
}
