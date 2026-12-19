package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.List;
import java.util.Map;

import static java.nio.charset.StandardCharsets.UTF_8;
import static org.openehr.bridge.Bridge.sha256;
import static org.openehr.bridge.Conversions.compact;

/** Exercise the closed capture boundary separately from the absence converters' permutation tests. */
public final class FamilyInterviewTests {
    private static final String BASELINE = """
            {"policy":"family-interview/1.0.0","personal":"no","relatives":[
              {"id":"a","choice":"withheld"},{"id":"b","choice":"absent"}]}
            """;
    private static final Map<String,String> DAYS = Map.of("a", "2024-05-01", "b", "2023-06-01", "c", "2025-06-12");
    private static final Map<String,String> FIELDS = Map.of("a", "statement", "b", "answer-b", "c", "answer-c");
    private static int checks;

    private static void check(boolean ok) {
        if (!ok) throw new AssertionError("Family interview check " + (checks + 1));
        checks++;
    }

    private static byte[] example(String name) throws Exception {
        return JsonIO.read(Path.of("examples", name + ".json"));
    }

    private static byte[] bytes(JsonNode value) {
        return value.isTextual() ? value.textValue().getBytes(UTF_8) : compact(value);
    }

    private static void refused(byte[] input) {
        try {
            FamilyInterview.review(input);
            throw new AssertionError("Unsafe interview accepted");
        } catch (IllegalArgumentException blocked) {
            check("INTERVIEW_REQUEST".equals(blocked.getMessage()) && blocked.getCause() == null);
        }
    }

    private static void controls() {
        refused(null);
        refused(new byte[]{(byte) 0xff});
        refused((BASELINE + " ".repeat(FamilyInterview.MAX_BYTES)).getBytes(UTF_8));
        for (String bad : List.of("", "{}", "[]", "null", BASELINE + "{}", BASELINE.replace("1.0.0", "1.0.1"),
                BASELINE.replace("\"no\"", "false"), BASELINE.replace("\"no\"", "null"),
                BASELINE.replace("\"no\"", "\"yes\",\"personal\":\"no\""), BASELINE.replace("no", "withheld"),
                BASELINE.replace("personal", "renamed"), BASELINE.replace("relatives", "execution"),
                BASELINE.replace("\"policy\"", "\"extra\":\"synthetic-private\",\"policy\""),
                BASELINE.replace("\"b\"", "\"a\""), BASELINE.replace("\"b\"", "\"d\""),
                BASELINE.replace("\"a\"", "1"), BASELINE.replace("\"absent\"", "true"),
                BASELINE.replace("withheld", "masked"), BASELINE.replace("withheld", "bridge-reason-1"),
                BASELINE.replace("absent", ""), BASELINE.replace("absent", " no "),
                BASELINE.replace("\"choice\"", "\"respondent\":\"relative-a\",\"choice\""),
                BASELINE.replace("\"choice\"", "\"choice\":\"no\",\"choice\""),
                BASELINE.replace("\"choice\"", "\"booleanValue\"")))
            refused(bad.getBytes(UTF_8));
        var request = (ObjectNode) JsonIO.parse(BASELINE.getBytes(UTF_8));
        for (String key : List.of("execution", "sample", "model", "response", "composition", "context", "clinicalApproval"))
            refused(compact(request.deepCopy().put(key, "synthetic-private")));
        var four = request.deepCopy();
        for (String id : List.of("c", "a"))
            four.withArray("relatives").addObject().put("id", id).put("choice", "yes");
        refused(compact(four));
        var relatives = request.putArray("relatives");
        refused(compact(request));
        relatives.addNull();
        refused(compact(request));
        var relative = request.putArray("relatives").addObject().put("id", "c");
        refused(compact(request));
        relative.putNull("choice");
        refused(compact(request));
    }

    private static void replay(JsonNode out, String source, String target) {
        boolean sdc = source.equals("sdc");
        var report = out.get("report");
        var input = new AbsenceTransfer.Inputs(bytes(out.required(sdc ? "questionnaire" : "opt")),
                compact(out.required(source + "Manifest")), report.required(source + "ManifestSha256").textValue(),
                compact(out.required(sdc ? "response" : "composition")), compact(out.required(source + "Context")),
                report.required(source + "ContextSha256").textValue());
        var returned = AbsenceTransfer.transferNarrative(input, source, report.get("mode").textValue(),
                report.get("date").textValue(), sdc ? "clinical" : "clinical-order",
                compact(out.required("execution")), report.required("executionSha256").textValue());
        check(returned.required("sample").equals(out.get("sample")) && returned.required("model").equals(out.get("model")));
        check(Arrays.equals(bytes(returned.required("definition")), bytes(out.get(sdc ? "opt" : "questionnaire"))));
        check(Arrays.equals(compact(returned.required("manifest")), compact(out.get(target + "Manifest"))));
        check(Arrays.equals(compact(returned.required("data")), compact(out.get(sdc ? "composition" : "response"))));
        check(Arrays.equals(compact(returned.required("context")), compact(out.get(target + "Context"))));
    }

    private static void baseline() throws Exception {
        var input = BASELINE.getBytes(UTF_8);
        var out = FamilyInterview.review(input);
        check("family-interview/1.0.0".equals(out.path("policy").textValue())
                && "review".equals(out.path("status").textValue()) && !out.path("clinicalApproval").asBoolean(true));
        check(out.required("request").equals(JsonIO.parse(input)));
        check(out.required("model").equals(JsonIO.parse(example("clinical-models/family-history"))));
        check(out.required("sample").equals(JsonIO.parse(example("clinical-samples/family-history"))));
        check(out.required("execution").equals(JsonIO.parse(example("absence-execution/family-history"))));
        check(Arrays.equals(compact(out.required("optContext")), example("absence-contexts/composition")));
        for (String format : List.of("sdc", "opt"))
            check(Arrays.equals(compact(out.required(format + "Manifest")), example("absence-manifests/" + format)));
        var report = out.required("report");
        check(out.findValues("operationOutcome").size() == 1);
        check(report.path("operationOutcome").equals(JsonIO.parse(JsonIO.read(Path.of("contracts/conversion-warning.json")))));
        check("absence-narrative/1.0.0".equals(report.path("transferPolicy").textValue()));
        check(report.path("bidirectionalReplay").asBoolean() && report.path("verifiedClinicalBindings").asInt(-1) == 0
                && "not-run-in-core".equals(report.path("externalValidation").textValue())
                && "independent-check-required".equals(report.path("recordValidation").textValue()));
        for (String key : List.of("model", "sample", "execution", "opt", "composition", "questionnaire", "response",
                "sdcManifest", "optManifest", "sdcContext", "optContext"))
            check(sha256(bytes(out.required(key))).equals(report.path((key.equals("model") ? "definition" : key) + "Sha256").textValue()));
        check("in-progress".equals(out.at("/response/status").textValue()));
        check("additional".equals(out.at("/response/text/status").textValue()));
        check(out.at("/response/text/div").asText().contains("The patient answered interview questions about themselves and their relatives."));
        replay(out, "sdc", "opt");
        replay(out, "opt", "sdc");
        refused(compact(out));
        check(Arrays.equals(compact(out), compact(FamilyInterview.review(compact(out.get("request"))))));
    }

    private static void capture(String order, String... choices) throws Exception {
        var request = JsonIO.MAPPER.createObjectNode().put("policy", "family-interview/1.0.0").put("personal", "yes");
        var rows = request.putArray("relatives");
        for (int i = 0; i < order.length(); i++)
            rows.addObject().put("id", order.substring(i, i + 1)).put("choice", choices[i]);
        var out = FamilyInterview.review(compact(request));
        var sample = out.required("sample");
        var header = (ObjectNode) JsonIO.parse(example("absence-execution/family-history"));
        check(header.put("sampleSha256", sha256(compact(sample))).equals(out.get("execution")));
        check(sample.at("/occurrences/1/booleanValue").asBoolean());
        var occurrences = sample.required("occurrences");
        var context = out.at("/sdcContext/rows");
        check(context.equals(out.at("/optContext/rows")) && context.size() == occurrences.size());
        int index = 2, entry = 0;
        for (var row : rows) {
            String id = row.get("id").textValue(), choice = row.get("choice").textValue();
            var qr = out.at("/response/item/0/item/" + ++entry + "/item");
            var rm = out.at("/composition/content/0/data/items/0/items/" + entry + "/items");
            check(qr.size() == 1 && rm.size() == 1);
            check(qr.at("/0/linkId").textValue().equals(switch (choice) {
                case "withheld" -> "bridge-reason-1";
                case "absent" -> "bridge-absent";
                default -> "related";
            }));
            check(rm.at("/0/archetype_node_id").textValue().equals(switch (choice) {
                case "withheld" -> "at0007";
                case "absent" -> "at0006";
                default -> "at0005";
            }));
            var selected = qr.at("/0/answer/0/valueBoolean");
            check(selected.isBoolean() && selected.booleanValue() == !choice.equals("no")
                    && selected.equals(rm.at("/0/value/value")));
            var group = occurrences.required(index++);
            boolean absent = choice.equals("absent");
            check(("family-" + id).equals(group.path("id").textValue())
                    && group.required("collectionPresent").booleanValue() != absent);
            check(("relative-" + id).equals(group.at("/context/subjectId").textValue())
                    && ("event-relative-" + id).equals(group.at("/context/eventId").textValue())
                    && DAYS.get(id).equals(group.at("/context/effective/at").textValue())
                    && "index".equals(group.at("/context/respondent").textValue()));
            if (absent) continue;
            var field = occurrences.required(index);
            check(context.required(index++).size() == 1 && field.size() == 4 && field.get("parentId").equals(group.get("id"))
                    && FIELDS.get(id).equals(field.get("id").textValue()));
            if (choice.equals("withheld"))
                check(field.required("absentReason").equals(out.at("/model/clinical/3/absence/reasons/0")));
            else check(field.required("booleanValue").isBoolean() && field.get("booleanValue").booleanValue() == choice.equals("yes"));
        }
        check(index == occurrences.size());
    }

    public static void main(String[] args) throws Exception {
        controls();
        baseline();
        capture("c", "absent");
        capture("ba", "withheld", "yes");
        capture("cba", "no", "absent", "withheld");
        capture("bac", "no", "absent", "withheld");
        capture("acb", "no", "yes", "yes");
        System.out.println(checks + " family interview checks passed.");
    }
}
