package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.nio.file.Path;
import java.util.List;

import static org.openehr.bridge.Conversions.compact;

/** Synthetic Helsenorge QR observations. A typed value cannot establish who supplied it. */
public final class HelsenorgeIntentTest {
    private static final String ITEMS = "/item/0/item/0/item";
    private static final String BOOLEAN = ITEMS + "/0";
    private static final String INTENT = "QR_BOOLEAN_INTENT_UNVERIFIED";
    private static final String MISSING = "QR_BOOLEAN_UNANSWERED";
    private static final String DRAFT = "QR_COMPLETED_AGAINST_DRAFT";
    private static int checks;

    private static void check(boolean ok, String reason) {
        if (!ok) throw new AssertionError(reason);
        checks++;
    }

    private static ObjectNode at(JsonNode tree, String path) { return (ObjectNode) tree.requiredAt(path); }

    private static ObjectNode example(String name) throws Exception {
        return (ObjectNode) JsonIO.parseDefinition(JsonIO.read(Path.of("examples/helsenorge/nb", name + ".json")));
    }

    private static int count(JsonNode result, String code) {
        int count = 0;
        for (var issue : result.required("issues")) {
            if (!code.equals(issue.path("code").textValue())) continue;
            if (List.of(INTENT, MISSING, DRAFT).contains(code)) {
                check("warning".equals(issue.path("severity").textValue()), "review warning");
                check((code.equals(DRAFT) ? "/status" : "/item").equals(issue.path("pointer").textValue()),
                        "aggregate pointer");
                check("response".equals(issue.path("document").asText("response")), "response finding");
            }
            count++;
        }
        return count;
    }

    private static ObjectNode inspect(ObjectNode q, ObjectNode qr, String expected) {
        var before = qr.deepCopy();
        var result = HelsenorgeResponse.inspect(q, qr);
        check(before.equals(qr), "original answers preserved");
        check(expected.equals(result.path("status").textValue()), "pair status");
        check(!result.toString().contains("\"valueBoolean\":"), "no raw answers");
        check(result.has("answerCount") == expected.equals("review"), "counts only on review");
        return result;
    }

    private static void values() throws Exception {
        for (boolean required : List.of(false, true)) for (String status : List.of("in-progress", "completed")) {
            var q = example("questionnaire");
            at(q, BOOLEAN).put("required", required);
            var qr = example("response").put("status", status);
            var yes = inspect(q, qr, "review");
            at(qr, BOOLEAN + "/answer/0").put("valueBoolean", false);
            var no = inspect(q, qr, "review");
            check(yes.equals(no), "same diagnostic for either polarity");
            check(count(no, INTENT) == 1 && count(no, MISSING) == 0, "unverified Boolean");
            check(no.path("answerCount").asInt() == 1, "false still present");
            check(count(no, DRAFT) == (status.equals("completed") ? 1 : 0), "distinct lifecycles");

            // An omitted Boolean beside an answered text question is distinct from a negative answer.
            var rows = (ArrayNode) qr.requiredAt(ITEMS);
            var comment = at(q, ITEMS + "/1").deepCopy();
            comment.remove(List.of("type", "required", "repeats"));
            comment.putArray("answer").addObject().put("valueString", "Synthetic");
            rows.remove(0);
            rows.add(comment);
            var absent = inspect(q, qr, required && status.equals("completed") ? "blocked" : "review");
            check(count(absent, INTENT) == 0 && count(absent, MISSING) == 1, "no inferred value");
            check(count(absent, "QR_REQUIRED") == (required ? 1 : 0), "requiredness retained");
        }
    }

    private static void renderer() throws Exception {
        var directory = Path.of("examples/helsenorge/authoring");
        var fresh = JsonIO.read(directory.resolve("fresh-response.json"));
        var value = JsonIO.parseDefinition(fresh).requiredAt(BOOLEAN + "/answer/0/valueBoolean");
        check(value.isBoolean() && !value.booleanValue(), "fresh renderer fixture has a typed negative");
        for (String file : List.of("regional-input.json", "regional-output.json")) {
            var bundle = JsonIO.parseDefinition(JsonIO.read(directory.resolve(file)));
            var q = bundle.requiredAt("/entry/0/resource");
            var result = Helsenorge.run(new Helsenorge.Request("response", "4.0.1", "extended", "2026-12-18",
                    compact(q), null, null, fresh));
            check("blocked".equals(result.path("status").textValue())
                    && !result.path("responseCheck").has("answerCount"), "blocked checks omit counts");
            check(Bridge.sha256(fresh).equals(result.path("responseSha256").textValue()), "original QR bytes");
            if (file.equals("regional-input.json")) {
                check(count(result, INTENT) == 1 && count(result, "QR_QUESTIONNAIRE") == 1
                        && count(result, "QR_LANGUAGE_UNAVAILABLE") == 1, "fresh renderer findings");
            } else {
                check(count(result, "ACCESS_POLICY_UNRESOLVED") == 1
                        && count(result, "QR_CHECK_WITHHELD_FOR_FORM") == 1 && !result.has("responseCheck"),
                        "form block takes priority over QR diagnostics");
            }
        }
    }

    private static void boundaries() throws Exception {
        var q = example("questionnaire");
        var qr = example("response");
        at(qr, BOOLEAN + "/answer/0").put("valueBoolean", "false");
        var wrong = inspect(q, qr, "blocked");
        check(count(wrong, INTENT) == 0 && count(wrong, "QR_VALUE") == 1, "no coercion");
        at(qr, BOOLEAN).remove("answer");
        qr.putArray("extension").addObject().put("valueBoolean", true);
        check(count(inspect(q, qr, "blocked"), INTENT) == 0, "extension is not an answer");
        qr.remove("extension");
        var blank = inspect(q, qr, "blocked");
        check(count(blank, MISSING) == 1 && count(blank, "QR_ANSWERS") == 1, "blank supplied row");

        qr = example("response");
        at(q, BOOLEAN).put("repeats", true);
        var answers = (ArrayNode) qr.requiredAt(BOOLEAN + "/answer");
        for (int i = 1; i < 256; i++) answers.addObject().put("valueBoolean", false);
        check(count(inspect(q, qr, "review"), INTENT) == 1, "one warning across repetitions");
    }

    private static void nested() throws Exception {
        var q = example("questionnaire");
        var qr = example("response");
        var question = at(q, BOOLEAN);
        var nested = question.putArray("item").addObject().put("type", "boolean").put("text", "B").put("linkId", "b");
        question.put("type", "integer");
        var parent = at(qr, BOOLEAN + "/answer/0");
        parent.remove("valueBoolean");
        parent.put("valueInteger", 0);
        var child = parent.putArray("item").addObject().put("text", "B").put("linkId", "b");
        child.putArray("answer").addObject().put("valueBoolean", true);
        check(count(inspect(q, qr, "review"), INTENT) == 1, "typed Boolean inside answer.item");

        parent.remove("item");
        check(count(inspect(q, qr, "review"), MISSING) == 1, "unanswered child of supplied answer");
        nested.putArray("enableWhen").addObject().put("question", "c").put("operator", "=").put("answerBoolean", true);
        ((ArrayNode) question.path("item")).addObject().put("type", "boolean").put("text", "C").put("linkId", "c");
        parent.putArray("item").addObject().put("text", "C").put("linkId", "c")
                .putArray("answer").addObject().put("valueBoolean", false);
        var disabled = inspect(q, qr, "review");
        check(count(disabled, INTENT) == 1 && count(disabled, MISSING) == 0, "disabled child excluded");
    }

    private static void entryPoint() throws Exception {
        var q = example("questionnaire").put("status", "active");
        var qr = example("response").put("status", "completed");
        at(qr, BOOLEAN + "/answer/0").put("valueBoolean", false);
        var request = new Helsenorge.Request("response", "4.0.1", "extended", "2026-12-18",
                compact(q), null, null, compact(qr));
        var result = Helsenorge.run(request);
        check("review".equals(result.path("status").textValue()) && count(result, INTENT) == 1
                && count(result, DRAFT) == 0, "active form and completion cannot confirm intent");
        check(Bridge.sha256(compact(qr)).equals(result.path("responseSha256").textValue()), "original digest");
        check(!result.path("productionReady").asBoolean(true)
                && !result.at("/policy/capabilities/clinicalUse").asBoolean(true)
                && "not-assessed".equals(result.path("clinicalEquivalence").textValue()), "diagnostic only");
        try {
            Helsenorge.export(request, compact(result));
            throw new AssertionError("response export");
        } catch (IllegalArgumentException expected) {
            check("HN_EXPORT_REFUSED".equals(expected.getMessage()), "no export from response review");
        }

        at(q, BOOLEAN).putArray("initial").addObject().put("valueBoolean", true);
        var withheld = Helsenorge.run(new Helsenorge.Request("response", "4.0.1", "extended", "2026-12-18",
                compact(q), null, null, compact(qr)));
        check("blocked".equals(withheld.path("status").textValue()) && !withheld.has("responseCheck")
                && count(withheld, "QR_CHECK_WITHHELD_FOR_FORM") == 1, "unsupported initialization stays blocked");
        check(Bridge.sha256(compact(qr)).equals(withheld.path("responseSha256").textValue()), "no reconciliation");
    }

    public static void main(String... args) throws Exception {
        values();
        renderer();
        boundaries();
        nested();
        entryPoint();
        System.out.println("Helsenorge Boolean intent checks passed (" + checks + ")");
    }
}
