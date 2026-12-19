package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.math.BigDecimal;
import java.nio.file.Path;
import java.util.*;
import java.util.function.Consumer;

import static java.nio.charset.StandardCharsets.UTF_8;
import static org.openehr.bridge.Conversions.compact;

/** End-to-end assertions across the prefill, policy, source and native submission boundaries. */
public final class SdcPopulationTests {
    static final String DATE = "2026-12-18";
    static final String SOURCE = "/source/records/0/composition";
    static final Path ROOT = Path.of("examples/sdc/population");
    static int checks;

    static void check(boolean ok) {
        if (!ok) throw new AssertionError("population check " + checks);
        checks++;
    }

    static ObjectNode obj(JsonNode n, String path) { return (ObjectNode)n.at(path); }
    static ArrayNode array(JsonNode n, String path) { return (ArrayNode)n.at(path); }
    static ObjectNode read(String name, String file) throws Exception {
        return (ObjectNode)JsonIO.parseDefinition(JsonIO.read(ROOT.resolve(name).resolve(file + ".json")));
    }
    static ObjectNode run(ObjectNode input) {
        return SdcBridge.run(input.has("population") ? "compose" : "populate", compact(input), DATE);
    }
    static void refused(ObjectNode original, String expected, Consumer<ObjectNode> edit) {
        var request = original.deepCopy();
        edit.accept(request);
        try { run(request); throw new AssertionError("expected refusal " + checks); }
        catch (IllegalArgumentException e) {
            check(e.getMessage().matches("[A-Z0-9_]{3,70}"));
            if (expected != null) check(expected.equals(e.getMessage()));
        }
    }
    static boolean same(JsonNode a, JsonNode b) {
        return SdcBridge.fingerprint(a).equals(SdcBridge.fingerprint(b));
    }

    static void roundtrip(String name) throws Exception {
        var source = read(name, "request");
        var issued = run(source);
        check(issued.at("/report/operationOutcome").equals(ConversionWarning.outcome()));
        check(same(issued.get("resource"),read(name, "resource")));
        check(issued.at("/resource/status").asText().equals("in-progress"));
        check(issued.at("/resource/authored").equals(source.at("/launch/authored")));
        check(issued.at("/sources/0/ageSeconds").asInt() == 87300);
        check(issued.at("/coverage/missingOptional").asInt() == 1);
        check(issued.get("trace").size() == 8);
        for (var row : issued.get("trace")) {
            check(row.get("sourceId").asText().equals("snapshot-1"));
            check(issued.get("resource").at(row.get("responsePointer").asText()).isObject());
            check(source.at(SOURCE).at(row.get("compositionPointer").asText()).isObject());
        }
        var next = read(name, "submit");
        check(same(next.get("population"), source));
        check(next.get("populationId").equals(issued.get("populationId")));
        var composed = run(next);
        check(composed.at("/report/operationOutcome").equals(ConversionWarning.outcome()));
        check(composed.at("/conversion/operationOutcome").equals(ConversionWarning.outcome()));
        check(!composed.at("/report/persisted").asBoolean(true));
        var agreed = JsonIO.read(Path.of("examples/data", name, "composition.json"));
        check(same(composed.get("resource"), JsonIO.parseDefinition(agreed)));
        check(!same(composed.get("resource"), source.at(SOURCE))); // the previous event is not restored
        check(composed.at("/resource/context/start_time/value").equals(next.at("/context/startTime")));
        check(composed.at("/edits/0/action").asText().equals("retained"));
        refused(next, "POPULATION_BINDING", n -> n.put("populationId", "changed"));
        refused(next, "POPULATION_RELEASE", n -> n.put("sdcVersion", "3.0.0"));
        refused(next, "POPULATION_BINDING", n -> obj(n,"/population/policy").put("maxAgeHours",49));
        refused(next, "POPULATION_BINDING", n -> obj(n,"/population/contexts/snapshot-1")
                .put("authored", "2026-12-17T10:21:00+01:00"));
        refused(next, "SUBMITTED_BEFORE_LAUNCH", n -> {
            obj(n,"/response").put("authored","2026-12-18T10:11:00+01:00");
            obj(n,"/context").put("authored","2026-12-18T10:11:00+01:00");
        });
        refused(next,null,n -> obj(n,"/response").put("status","in-progress"));
        refused(next,null,n -> obj(n,"/response/subject").put("reference","Patient/synthetic-2"));
        refused(next,null,n -> obj(n,"/context").remove("composerName"));
        refused(next,null,n -> obj(n,"/response").put("questionnaire","https://example.org/unrelated"));
    }

    static void policy() throws Exception {
        var m = read("measurements","submit");
        String qty = "/response/item/0/item/0/answer/0/valueQuantity";
        refused(m,"PROTECTED_ANSWER_CHANGED",n -> obj(n,qty).put("value",new BigDecimal("171.2")));
        refused(m,"PROTECTED_ANSWER_CHANGED",n -> obj(n,qty).put("value",new BigDecimal("170.20")));
        refused(m,"PROTECTED_ANSWER_CHANGED",n -> array(n,"/response/item/0/item").remove(1));
        refused(m,"PROTECTED_ANSWER_CHANGED",n -> array(n,"/response/item").remove(1));
        refused(m,"PROTECTED_ANSWER_CHANGED",n -> {
            var readings = array(n,"/response/item");
            readings.add(readings.remove(0));
        });
        // Insert an absent count before an existing remark in the second reading.
        var count = obj(m,"/response/item/0/item/1").deepCopy();
        obj(count,"/answer/0").put("valueInteger",54);
        array(m,"/response/item/1/item").insert(1,count);
        obj(m,"/response/item/0/item/2/answer/1").put("valueString","Edited synthetic note");
        var updated = run(m);
        check(updated.at("/resource/content/0/data/items/1/items/1/value/magnitude").asInt()==54);
        check(updated.at("/resource/content/0/data/items/0/items/3/value/value").asText().equals("Edited synthetic note"));
        check(updated.path("edits").findValuesAsText("action").containsAll(List.of("retained","added","changed")));
        check(!updated.get("edits").toString().contains("Edited synthetic note"));
        var med = read("medicines","submit");
        refused(med,"PROTECTED_ANSWER_CHANGED",n ->
                obj(n,"/response/item/0/item/2/item/0/answer/0").put("valueString","New synthetic label"));
        refused(med,"PROTECTED_ANSWER_CHANGED",n -> array(n,"/response/item/0/item/1/item").remove(1));
        array(med,"/response/item/0/item/2/item").add(med.at("/response/item/0/item/1/item/1").deepCopy());
        array(med,"/response/item").remove(1);
        var edited = run(med);
        check(edited.get("edits").findValuesAsText("action").containsAll(List.of("added","removed")));
        check(edited.at("/resource/content/0/data/items/0/items/2/items/1/value/value").isTextual());
    }

    static void chronology(String name) throws Exception {
        var source = read(name, "request");
        // The historical event began at 09:00Z. A later launch cannot repair an
        // impossible source chronology, even when the policy would exclude it.
        obj(source, "/contexts/snapshot-1").put("authored", "2026-12-17T09:00:00Z");
        check(run(source).at("/sources/0/decision").asText().equals("selected"));
        for (int hours : List.of(48, 24)) {
            obj(source, "/policy").put("maxAgeHours", hours);
            refused(source, "EXECUTION_CONTEXT_REFUSED", n ->
                    obj(n, "/contexts/snapshot-1").put("authored", "2026-12-17T10:59:59+02:00"));
        }

        var submission = read(name, "submit");
        // 09:30Z is exactly the completed response's authored instant. Preserve its
        // original spelling in the response and the supplied event offset in the draft.
        obj(submission, "/context").put("startTime", "2026-12-18T11:30:00+02:00");
        check(run(submission).at("/resource/context/start_time/value").equals(submission.at("/context/startTime")));
        refused(submission, "EXECUTION_CONTEXT_REFUSED", n ->
                obj(n, "/context").put("startTime", "2026-12-18T09:30:01Z"));
        refused(submission, "EXECUTION_CONTEXT_REFUSED", n -> obj(n, "/context").remove("subject"));
    }

    static void freshness() throws Exception {
        var req = read("measurements","request");
        refused(req,"POPULATION_SUBJECT",n->obj(n,"/launch").put("subject","Patient/other"));
        refused(req,"POPULATION_TIME",n->obj(n,"/launch").put("authored","2026-12-18T10:15:00-00:00"));
        refused(req,"POPULATION_TIME",n->obj(n,"/launch").put("authored","2026-02-29T10:15:00Z"));
        refused(req,"FUTURE_SOURCE",n->obj(n,"/launch").put("authored","2026-12-17T10:25:00+01:00"));
        refused(req,"POPULATION_FIELDS",n->obj(n,"/policy/fields").put("unknown","editable"));
        refused(req,"POPULATION_OPTION",n->obj(n,"/policy/fields").remove("height"));
        refused(req,"POPULATION_AGE",n->obj(n,"/policy").put("maxAgeHours",8761));
        refused(req,"POPULATION_SOURCES",n->obj(n,"/contexts").removeAll());
        refused(req,"POPULATION_SHAPE",n->n.put("launchUrl","https://example.invalid/"));
        refused(req,"STALE_SOURCE",n->obj(n,"/policy").put("maxAgeHours",24).put("stale","reject"));
        var noData = req.deepCopy();
        array(noData,"/source/records").removeAll();
        obj(noData,"/contexts").removeAll();
        check(!run(noData).get("resource").has("item"));
        obj(req,"/policy").put("maxAgeHours",24);
        var excluded = run(req);
        check(!excluded.get("resource").has("item"));
        check(excluded.at("/sources/0/decision").asText().equals("excluded-stale"));
        check(excluded.get("trace").isEmpty());
        // A stale malformed record may not bypass validation just because it will be skipped.
        refused(req,null,n->obj(n,SOURCE+"/content/0/data/items/0/items/0/value").put("units","kg"));
        obj(req,"/launch").put("authored","2026-12-18T09:00:00Z");
        check(run(req).get("resource").has("item")); // exactly 24 hours, different offset
        obj(req,"/launch").put("authored","2026-12-18T09:00:01Z");
        check(!run(req).get("resource").has("item"));

        obj(req,"/policy").put("maxAgeHours",48);
        var second = obj(req,"/source/records/0").deepCopy();
        array(req,"/source/records").add(second);
        var context = obj(req,"/contexts/snapshot-1").deepCopy();
        obj(req,"/contexts").set("snapshot-2",context);
        refused(req,"POPULATION_ID",n->{});
        second.put("id","snapshot-2");
        obj(second,"/composition/content/0/data/items/0/items/1/value").put("magnitude",345);
        refused(req,"SOURCE_CONFLICT",n->{});
        obj(req,"/policy").put("conflict","newest");
        refused(req,"SOURCE_TIME_TIE",n->{});
        context.put("startTime","2026-12-17T10:01:00+01:00");
        obj(second,"/composition/context/start_time").set("value",context.get("startTime"));
        var newer = run(req);
        check(newer.at("/sources/1/decision").asText().equals("selected"));
        check(newer.at("/sources/0/decision").asText().equals("older"));
        check(newer.at("/resource/item/0/item/1/answer/0/valueInteger").asInt()==345);
        check(newer.get("trace").findValuesAsText("sourceId").stream().allMatch("snapshot-2"::equals));
        var records = array(req,"/source/records");
        records.add(records.remove(0));
        check(same(newer.get("resource"),run(req).get("resource")));
    }

    static void query() throws Exception {
        var req = read("measurements","request-aql");
        var prefill = run(req);
        var data = read("measurements", "resource");
        check(same(prefill.at("/resource/item"),data.get("item")));
        check(prefill.at("/aqlProvenance/rowCount").asInt()==1);
        check(prefill.at("/aqlTrace/0/compositionSha256").equals(prefill.at("/sources/0/compositionSha256")));
        refused(req,"AQL_POPULATION_BINDING",n -> obj(n,"/source/aql").put("case","medicines"));
        refused(req,"AQL_POPULATION_BINDING",n -> n.put("sdcVersion","3.0.0"));
        refused(req,"EXECUTION_CONTEXT_REFUSED",n ->
                obj(n,"/contexts/snapshot-1").put("authored","2026-12-18T08:59:59Z"));
        refused(req,null,n -> obj(n,"/source/aql/query").put("q","SELECT e FROM EHR e"));
        refused(req,null,n -> obj(n,"/source/aql/resultSet/rows/0/1/content/0/data/items/0/items/0/value")
                .put("units","kg"));
        refused(req,"POPULATION_SHAPE",n->obj(n,"/source").putArray("records"));
    }

    static void missingAndEmbedded() throws Exception {
        var m = read("measurements", "submit");
        var source = obj(m, "/population");
        array(source,"/source/records").removeAll();
        obj(source,"/contexts").removeAll();
        var empty = run(source);
        check(empty.get("warnings").toString().contains("READ_ONLY_WITHOUT_SOURCE"));
        m.set("populationId",empty.get("populationId"));
        refused(m,"PROTECTED_ANSWER_CHANGED",n->{});
        obj(source,"/policy/fields").put("height","when-absent");
        source.put("sdcVersion","3.0.0");
        m.put("sdcVersion","3.0.0");
        var fresh = run(source);
        check(!fresh.get("resource").has("item"));
        check(!fresh.get("warnings").toString().contains("READ_ONLY_WITHOUT_SOURCE"));
        m.set("populationId", fresh.get("populationId"));
        var filled = run(m);
        check(filled.get("edits").size() == 5);
        check(filled.get("edits").findValuesAsText("action").stream().allMatch("added"::equals));
        check(filled.at("/report/sdcVersion").asText().equals("3.0.0"));
        var folder = Path.of("examples/data/measurements");
        var agreement = JsonIO.read(folder.resolve("mapping.json"));
        var form = JsonIO.read(folder.resolve("questionnaire.json"));
        var draft = JsonIO.read(folder.resolve("model.json"));
        check(same(fresh,SdcBridge.runWithModel("populate",compact(source),DATE,agreement,form,draft)));
        check(same(filled,SdcBridge.runWithModel("compose",compact(m),DATE,agreement,form,draft)));
        try {
            SdcBridge.runWithModel("populate",compact(source),DATE,agreement,form,form);
            throw new AssertionError("substituted model");
        } catch (IllegalArgumentException expected) { check(true); }
    }

    public static void main(String[] args) throws Exception {
        roundtrip("medicines");
        roundtrip("measurements");
        chronology("medicines");
        chronology("measurements");
        policy();
        freshness();
        query();
        missingAndEmbedded();
        System.out.println("SDC population and submission checks passed: " + checks);
    }
}
