package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.PrintStream;
import java.nio.file.Path;
import java.util.Arrays;

import static java.nio.charset.StandardCharsets.UTF_8;
import static org.openehr.bridge.Conversions.compact;

/** Run from the repository root. All inputs are synthetic, including the fixed test review pins. */
public final class WorkbenchTests {
    private static final String DATE = "2026-12-18";
    private static final String INVALID = "WORKBENCH_INVALID_REQUEST";
    private static final String PIN = "55708127de014bb4399a4e30cb0f75eb4f697757e06788fff95e249cadd2c12e";
    private static final String REJECT_ALL = "648ed77d1b6d36985d564e7b086ebe7cd3191e4f3a07c5c2538acd5864c5fb52";
    private static int checks;

    public static void main(String[] args) throws Exception {
        definition("wt", "4.0.1", "examples/conversion/measurements.json",
                "examples/conversion/generated-measurements.json");
        definition("fhir", "4.0.1", "examples/reverse/inputs/medication-intake.json",
                "examples/reverse/generated-intake.json");
        String dir = "examples/formats/fhir/";
        definition("fhir", "4.3.0", dir + "intake-r4b.json", dir + "generated-intake-r4b.json");
        definition("fhir", "5.0.0", dir + "intake-r5.json", dir + "generated-intake-r5.json");
        var choices = command("convert", dir + "choices-r5.json").put("format", "fhir")
                .put("release", "5.0.0").put("mode", "extended").put("date", DATE);
        var excluded = success(choices);
        check(excluded.target.isEmpty() && excluded.result.at("/report/status").asText().equals("blocked")
                && !excluded.result.has("opt"), "extended also withholds unsafe targets");
        refuse(choices.put("release", "4.0.1"), "INVALID_QUESTIONNAIRE");
        semantic();
        expressions();
        var family = command("family", "examples/family-interview/choices.json");
        var review = success(family);
        check(review.target.isEmpty() && review.explanation.isEmpty(), "no standalone target");
        check(review.result.at("/report/bidirectionalReplay").asBoolean()
                && review.result.at("/response/status").asText().equals("in-progress"), "verified synthetic pair");
        refuse(family.deepCopy().put("model", "replacement"), INVALID);
        refuse(family.deepCopy().put("source", "x".repeat(FamilyInterview.MAX_BYTES + 1)), "INPUT_LIMIT");
        refuse(family.put("source", "{\"personal\":\"synthetic-secret\"}"), "INTERVIEW_REQUEST");
        refusals();
        System.out.println("Workbench worker checks passed: " + checks);
    }

    private static void definition(String format, String version, String file, String golden) throws IOException {
        boolean wt = format.equals("wt");
        var command = command("inspect", file).put("format", format).put("release", version);
        var inspected = success(command);
        check(inspected.target.isEmpty() && inspected.explanation.isEmpty(), "inspection has no export");
        check(inspected.result.at(wt ? "/version" : "/model/sources/0/version").asText().equals(wt ? "2.3" : version)
                && inspected.result.has("issues") && (wt || inspected.result.has("excluded")), "inspect release and issues");

        command.put("op", "convert").put("mode", "extended").put("date", DATE);
        var draft = success(command);
        check(draft.raw.equals(read(golden)), "exact conversion fixture");
        check(!draft.explanation.isEmpty() && draft.explanation.contains(version), "replayed explanation");
        String digest = draft.result.at(wt ? "/report/target/sha256" : "/opt/sha256").asText();
        check(digest.equals(Bridge.sha256(draft.target.getBytes(UTF_8))), "exact target bytes");
        if (wt) {
            var q = JsonIO.parse(draft.target.getBytes(UTF_8));
            check(q.path("resourceType").asText().equals("Questionnaire")
                    && !q.has("url") && !q.has("version"), "no invented canonical");
        } else {
            check(draft.target.equals(draft.result.at("/opt/xml").textValue()), "raw XML");
        }
        var blocked = success(command.put("mode", "strict"));
        check(blocked.target.isEmpty() && blocked.explanation.contains("blocked")
                && !blocked.result.has(wt ? "questionnaire" : "opt")
                && !blocked.result.at("/report/losses").isEmpty(), "blocked report preserved");
    }

    private static void semantic() throws IOException {
        var query = command("discover", "mappings/openehr/reuse-demo-questionnaire.json")
                .put("catalog", read("examples/semantic/catalog.json"))
                .put("conceptMap", read("examples/semantic/concept-map.json"));
        query.putArray("templates").add(read("examples/poc/template.json"));
        var discovery = success(query);
        check(discovery.target.isEmpty() && discovery.result.path("candidates").size() == 4, "all pairs");
        var suggestion = success(query.deepCopy().put("op", "suggest"));
        check(suggestion.target.isEmpty() && !suggestion.result.has("mapping")
                && suggestion.result.get("discoveryId").equals(discovery.result.get("discoveryId"))
                && suggestion.result.at("/suggestions/0/approval").asText().equals("human-review-required"),
                "local suggestions only");
        var noMap = query.deepCopy();
        noMap.remove("conceptMap");
        check(success(noMap).result.path("status").asText().equals("unresolved"), "no inferred terminology");
        var history = command("discover", "examples/semantic/history/questionnaire.json")
                .put("catalog", read("examples/semantic/history/catalog.json"));
        history.putArray("templates").add(read("examples/semantic/history/family.json"))
                .add(read("examples/semantic/history/personal.json"));
        check(success(history).result.path("candidates").size() == 2, "multiple templates retained");

        String record = read("examples/semantic/fixture-review.json");
        var review = query.deepCopy().put("op", "review").put("decisions", record);
        refuse(review, INVALID);
        refuse(review.put("pin", "0".repeat(64)), "UNTRUSTED_REVIEW");
        var verified = success(review.put("pin", PIN));
        check(verified.target.equals(read("mappings/openehr/semantic-equipment-test.json"))
                && !verified.result.path("clinicalApproval").asBoolean(true), "review-only mapping");
        refuse(review.deepCopy().put("decisions", record + "\n"), "UNTRUSTED_REVIEW");
        refuse(review.deepCopy().put("source", query.path("source").textValue() + "\n"), "STALE_REVIEW");
        var blocked = success(review.put("decisions", record.replace("approved", "rejected")).put("pin", REJECT_ALL));
        check(blocked.target.isEmpty() && !blocked.result.has("mapping")
                && blocked.result.at("/blockers/0").asText().equals("UNRESOLVED_FORM"), "rejections survive");
        refuse(query.deepCopy().put("pin", PIN), INVALID);
        refuse(query.deepCopy().put("op", "suggest").put("provider", "untrusted"), INVALID);
        refuse(query.deepCopy().put("templates", "[]"), "TEMPLATE_COUNT");
        var extra = query.deepCopy();
        var templates = extra.putArray("templates");
        for (int i = 0; i < 9; i++) templates.add("{}");
        refuse(extra, "TEMPLATE_COUNT");
        refuse(query.deepCopy().putNull("conceptMap"), INVALID);
    }

    private static void expressions() throws IOException {
        var request = command("expressions", "examples/sdc/expressions/request.json").put("date", DATE);
        var evaluated = success(request);
        var expected = JsonIO.parse(JsonIO.read(Path.of("examples/sdc/expressions/resource.json")));
        byte[] target = evaluated.target.getBytes(UTF_8);
        check(evaluated.result.at("/report/targetSha256").asText().equals(Bridge.sha256(target))
                && JsonIO.parse(target).equals(expected) && !evaluated.result.path("trace").isEmpty(),
                "replayed response and trace");
        var stu3 = success(command("expressions", "examples/sdc/expressions/request-stu3.json").put("date", DATE));
        check(stu3.result.at("/report/sdcVersion").asText().equals("3.0.0"), "explicit SDC version");
        String raw = request.get("source").textValue();
        refuse(request.deepCopy().put("source", raw.replace("%patient.active", "%patient.active.resolve()")),
                "SDC_EXPRESSION_SYNTAX");
        refuse(request.deepCopy().put("source", raw.replace("synthetic-demo", "other")), "SDC_LAUNCH_CONTEXT");
        refuse(request.deepCopy().put("source", " ".repeat(512 * 1024) + "{}"), "INPUT_LIMIT");
        refuse(request.put("op", "populate"), "INVALID_OPERATION");
    }

    private static void refusals() throws IOException {
        var request = command("inspect", "examples/conversion/measurements.json").put("format", "wt")
                .put("release", "4.0.1");
        String raw = request.path("source").asText().replace("Equipment note", "Þrýstingur 🌡")
                .replace("\n", "\r\n");
        String padded = raw + " ".repeat(256 * 1024 - raw.getBytes(UTF_8).length);
        var boundary = success(request.deepCopy().put("source", padded));
        check(boundary.result.get("sourceSha256").asText().equals(Bridge.sha256(padded.getBytes(UTF_8))),
                "UTF-8, original line endings and decimal lexemes");
        refuse(request.deepCopy().put("source", padded + " "), "INPUT_LIMIT");
        refuse(request.deepCopy().put("source", "{\"x\":0,\"x\":1}"), "INVALID_JSON");
        refuse(request.deepCopy().put("source", "{} {}"), "INVALID_JSON");
        refuse(request.deepCopy().put("source", "examples/poc/template.json"), "INVALID_JSON");
        refuse(request.deepCopy().put("source", "https://example.org/private"), "INVALID_JSON");
        refuse(request.deepCopy().put("source", "{}"), "INVALID_WEB_TEMPLATE");
        refuse(request.deepCopy().put("release", "5.0.0"), "INVALID_RELEASE");
        refuse(request.deepCopy().put("format", "fhir").put("release", "4.0.0"), "INVALID_RELEASE");
        refuse(request.deepCopy().put("source", false), INVALID);
        refuse(request.deepCopy().put("result", "untrusted"), INVALID);
        refuse(request.deepCopy().put("op", "convert").put("date", "2026-02-29").put("mode", "strict"), "INVALID_DATE");
        refuse(request.deepCopy().put("op", "convert").put("date", DATE).put("mode", "automatic"), "INVALID_MODE");
        refuse("{\"op\":\"inspect\",\"op\":\"convert\"}".getBytes(UTF_8), INVALID);
        refuse((request + " {}").getBytes(UTF_8), INVALID);
        refuse(request.toString().replace("Equipment note", "\\ud800").getBytes(UTF_8), INVALID);
        refuse(new byte[]{(byte)0xff}, INVALID);
        refuse(new byte[Workbench.LIMIT + 1], "INPUT_LIMIT");
    }

    private record Reply(String raw, JsonNode result, String target, String explanation) {}

    private static Reply success(ObjectNode cmd) {
        JsonNode response = JsonIO.parse(exchange(compact(cmd), 0));
        check(response.size() == 3 && response.path("result").isTextual()
                && response.path("target").isTextual() && response.path("explanation").isTextual(), "reply shape");
        String raw = response.get("result").textValue();
        return new Reply(raw, JsonIO.parse(raw.getBytes(UTF_8)), response.get("target").textValue(),
                response.get("explanation").textValue());
    }

    private static void refuse(ObjectNode command, String code) { refuse(compact(command), code); }

    private static void refuse(byte[] command, String code) {
        byte[] expected = compact(JsonIO.MAPPER.createObjectNode().put("error", code));
        check(Arrays.equals(exchange(command, 3), expected), "fixed refusal only, expected " + code);
    }

    private static byte[] exchange(byte[] input, int expected) {
        var output = new ByteArrayOutputStream();
        int status = Workbench.process(new String[0], new ByteArrayInputStream(input), new PrintStream(output));
        check(status == expected, "worker exit status " + expected);
        return output.toByteArray();
    }

    private static ObjectNode command(String op, String file) throws IOException {
        return JsonIO.MAPPER.createObjectNode().put("op", op).put("source", read(file));
    }

    private static String read(String path) throws IOException { return new String(JsonIO.read(Path.of(path)), UTF_8); }

    private static void check(boolean valid, String message) {
        if (!valid) throw new AssertionError(message);
        checks++;
    }
}
