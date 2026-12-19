package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.*;
import java.nio.file.Path;
import java.util.*;
import java.util.function.Consumer;

import static org.openehr.bridge.SdcExpressions.run;

/** Both published guide selectors, synthetic forms, edited sessions and hostile input boundaries. */
public final class SdcExpressionTests {
    private static final Path EXAMPLES = Path.of("examples/sdc/expressions");
    private static final String ITEMS = "/questionnaire/item";
    private static final String VAR = "/questionnaire/extension/1/valueExpression";
    private static final String INITIAL = ITEMS + "/0/extension/0/valueExpression";
    private static final String CALC = ITEMS + "/3/extension/0/valueExpression";
    private static final String GATE = ITEMS + "/4/extension/0/valueExpression";
    private static final String SIMPLE = ITEMS + "/5/enableWhen/0";
    private static final String QR = "/response/item";
    private static final String FIRST = QR + "/0/answer/0";
    private static final String TOTAL = "/resource/item/3/answer/0/valueInteger";
    private static final String TYPE = "SDC_EXPRESSION_TYPE", SHAPE = "SDC_EXPRESSION_SHAPE";
    private static int checks, refusals;

    private static ObjectNode fixture(String name) throws Exception {
        return (ObjectNode) JsonIO.parse(JsonIO.read(EXAMPLES.resolve(name + ".json")));
    }

    private static ObjectNode at(JsonNode node, String pointer) { return (ObjectNode) node.requiredAt(pointer); }
    private static ArrayNode list(JsonNode node, String pointer) { return (ArrayNode) node.requiredAt(pointer); }

    private static void check(boolean valid, String message) {
        if (!valid) throw new AssertionError(message);
        checks++;
    }

    private static void reject(ObjectNode original, String code, Consumer<ObjectNode> change) {
        var modified = original.deepCopy();
        change.accept(modified);
        var before = modified.deepCopy();
        try { run(modified); throw new AssertionError("expected " + code); }
        catch (IllegalArgumentException refused) {
            check(code.equals(refused.getMessage()), "expected " + code + " at refusal " + refusals);
            check(before.equals(modified), "partial mutation on refusal");
            refusals++;
        }
    }

    private static void status(JsonNode result, String role, String expected) {
        for (var entry : result.required("trace")) {
            if (entry.path("role").asText().equals(role)) {
                check(entry.path("status").asText().equals(expected), role);
                return;
            }
        }
        throw new AssertionError("absent " + role);
    }

    private static void example(ObjectNode request, ObjectNode expected) {
        var source = request.deepCopy();
        var first = run(request);
        check(first.required("resource").equals(expected), "expected generated draft");
        check(source.equals(request), "immutable request");
        check(first.equals(run(request)), "deterministic trace and result");
        check(first.required("trace").size() == 10, "context and rule count");
        for (var entry : first.path("trace")) {
            var part = request.requiredAt(entry.required("pointer").textValue());
            check(entry.required("sha256").textValue().equals(Bridge.sha256(Conversions.compact(part))), "input digest");
        }
        check(!first.path("trace").toString().contains("synthetic-demo"), "no subject disclosure");
        status(first, "enableWhen", "ENABLED");
        status(first, "enableWhenExpression", "ENABLED");
        status(first, "initialExpression", "EVALUATED");
        check(first.path("warnings").toString().contains("SDC_INITIAL_REVIEW"), "confirm prefill");

        var resumed = request.deepCopy();
        resumed.set("response", expected.deepCopy());
        resumed.put("phase", "recalculate");
        check(run(resumed).required("resource").equals(expected), "stable recalculation");
        at(resumed, FIRST).put("valueBoolean", true);
        at(resumed, QR + "/1/answer/0").put("valueInteger", 1);
        var changed = run(resumed);
        check(changed.at("/resource/item/0/answer/0/valueBoolean").equals(BooleanNode.TRUE), "preserve edit");
        check(changed.at(TOTAL).equals(IntNode.valueOf(1)), "update calculated value");
        status(changed, "initialExpression", "PRESERVED");
        status(changed, "calculatedExpression", "UPDATED");
        check(changed.path("warnings").toString().contains("SDC_CALCULATION_UPDATED"), "report replacement");
        status(changed, "enableWhenExpression", "DISABLED");
        status(changed, "enableWhen", "DISABLED");
        list(resumed, QR).addObject().put("linkId", "combined");
        var omitted = run(resumed);
        check(omitted.path("resource").equals(changed.path("resource")), "omit disabled empty shell");
        check(omitted.path("warnings").toString().contains("SDC_DISABLED_EMPTY_ITEM_REMOVED"), "report shell");
        list(resumed, QR).remove(4);
        reject(resumed, "SDC_CALCULATED_CONFLICT", r -> r.put("phase", "initialize"));
        resumed.set("response", changed.path("resource").deepCopy());
        resumed.put("phase", "initialize");
        check(run(resumed).path("resource").equals(changed.path("resource")), "do not overwrite supplied edit");
        at(resumed, QR + "/0").remove("answer");
        check(!run(resumed).at("/resource/item/0").has("answer"), "preserve explicit empty item");
        resumed.put("phase", "recalculate");
        list(resumed, QR).remove(0);
        at(resumed, QR + "/1").remove("answer");
        var cleared = run(resumed);
        check(cleared.at("/resource/item/0/linkId").asText().equals("packets"), "no new initial on resume");
        check(!cleared.at("/resource/item/2").has("answer"), "clear stale calculated answer");
        status(cleared, "calculatedExpression", "CLEARED");
        status(cleared, "enableWhenExpression", "DISABLED_EMPTY");
        check(cleared.path("warnings").toString().contains("SDC_STALE_CALCULATION_CLEARED"), "report clearing");

        var missing = request.deepCopy();
        at(missing, "/launch/patient").remove("active");
        at(missing, "/response").remove("item");
        var blank = run(missing);
        check(!blank.path("resource").has("item"), "no manufactured answers");
        status(blank, "variable", "EMPTY");
        status(blank, "initialExpression", "EMPTY");
        status(blank, "enableWhen", "DISABLED_EMPTY");
        status(blank, "enableWhenExpression", "DISABLED_EMPTY");
        check(blank.path("warnings").toString().contains("SDC_STU3_EMPTY_ENABLEMENT")
            == request.path("sdcVersion").asText().equals("3.0.0"), "release-specific empty enablement");
        var exists = at(missing, SIMPLE);
        exists.put("operator", "exists");
        status(run(missing), "enableWhen", "ENABLED");
        at(missing, "/launch/patient").put("active", false);
        status(run(missing), "enableWhen", "DISABLED");
    }

    private static void equivalent(ObjectNode base) {
        var direct = base.deepCopy();
        var derived = base.deepCopy();
        at(direct, CALC).put("expression", " %resource.item.where(linkId='packets').answer.value + "
            + "%resource.item.where(linkId='spares').answer.value ");
        list(direct, "/questionnaire/extension").remove(1);
        at(derived, CALC).put("expression", "(%requested * 2 - %requested) + "
            + "%resource.item.where(linkId = 'spares').answer.value");
        var rng = new Random(2606);
        for (int i = 0; i < 128; i++) {
            int x = rng.nextInt(-100, 101), y = rng.nextInt(-100, 101);
            for (var input : List.of(direct, derived)) {
                at(input, FIRST).put("valueInteger", x);
                at(input, QR + "/1/answer/0").put("valueInteger", y);
                var result = run(input);
                check(result.at(TOTAL).equals(IntNode.valueOf(x + y)), "reference sum");
                status(result, "enableWhenExpression", x + y > 1 ? "ENABLED" : "DISABLED");
            }
        }
        var chain = base.deepCopy();
        var next = list(chain, "/questionnaire/extension").addObject();
        next.put("url", "http://hl7.org/fhir/StructureDefinition/variable");
        next.putObject("valueExpression").put("language", "text/fhirpath").put("name", "twice")
            .put("expression", "%requested * 2");
        at(chain, CALC).put("expression", "%twice - 2");
        check(run(chain).path("resource").equals(run(base).path("resource")), "variable scope");
        // A variable and calculation can depend on a later item, but output order remains the form order.
        var forward = base.deepCopy();
        var questions = list(forward, ITEMS);
        questions.insert(0, questions.remove(3));
        check(run(forward).at("/resource/item/0/answer/0/valueInteger").asInt() == 2, "topological order");

        var predicates = base.deepCopy();
        for (var expression : List.of("true", "false = false", "%requested >= 2", "3 >= 3", "1 < 2", "2 <= 2",
            "%requested.exists()", "%resource.item.where(linkId='active').answer.value != true", "1 + 2 * 3 = 7", "9 - 2 - 3 = 4", "(1 + 2) * 3 = 9")) {
            at(predicates, GATE).put("expression", expression);
            status(run(predicates), "enableWhenExpression", "ENABLED");
        }
        var simple = at(predicates, SIMPLE);
        simple.remove("answerBoolean");
        simple.put("answerInteger", 0).put("question", "spares").put("operator", ">=");
        status(run(predicates), "enableWhen", "ENABLED");
        simple.put("operator", "<");
        status(run(predicates), "enableWhen", "DISABLED");
    }

    private static void boundaries(ObjectNode base) {
        for (int limit : List.of(-2147483647, 0, 2147483647)) {
            var test = base.deepCopy();
            at(test, FIRST).put("valueInteger", limit);
            check(run(test).at(TOTAL).equals(IntNode.valueOf(limit)), "integer boundary");
        }
        for (var program : List.of("2147483647 + 1", "0 - 2147483647 - 1", "46341 * 46341",
            "2147483648", "10000000000000000000", "2147483647 * 2 - 2147483647"))
            reject(base, "SDC_INTEGER_RANGE", r -> at(r, CALC).put("expression", program));
        reject(base, "SDC_INTEGER_RANGE", r -> at(r, FIRST).put("valueInteger", Integer.MIN_VALUE));
        reject(base, "SDC_INTEGER_RANGE", r -> at(r, FIRST).put("valueInteger", 2147483648L));
        var valid = base.deepCopy();
        at(valid, CALC).put("expression", "(".repeat(16) + "2" + ")".repeat(16) + " ".repeat(479));
        check(run(valid).at(TOTAL).asInt() == 2, "depth and length boundary");
        for (var program : List.of("(".repeat(17) + "1" + ")".repeat(17), "2" + " ".repeat(512), "1+".repeat(64)+"1"))
            reject(base, "SDC_EXPRESSION_LIMIT", r -> at(r, CALC).put("expression", program));
        var wide = list(valid, ITEMS);
        while (wide.size() < 64) wide.addObject().put("linkId", "q" + wide.size()).put("type", "integer").put("text", "Item");
        check(run(valid).at(TOTAL).asInt() == 2, "item count boundary");
        reject(valid, SHAPE, r -> list(r, ITEMS).addObject());
    }

    private static void unsupported(ObjectNode base) {
        for (String source : List.of("%resource.resolve()", "%patient.name", "1 / 2", "1.0", "1 +", "1 2",
            "%resource.item.where(linkId='packets' or true).answer.value", "%requested.toInteger()",
            "%resource.item.where(linkId='packets').answer.valueInteger", "1 /* hidden */", "02", "'inline'",
            "%patient.active.exists(1)", "1; import java.lang.Runtime", "1 + {{x}}", "1 + ２", "1\u0000"))
            reject(base, "SDC_EXPRESSION_SYNTAX", r -> at(r, CALC).put("expression", source));
        for (String source : List.of("%requested + true", "true", "1 > 0", "false = 0", "true < false", "%patient.active * 2"))
            reject(base, TYPE, r -> at(r, CALC).put("expression", source));
        reject(base, TYPE, r -> at(r, GATE).put("expression", "0"));
        reject(base, TYPE, r -> at(r, INITIAL).put("expression", "1"));
        for (String source : List.of("%unknown", "%context", "%resource.item.where(linkId='unknown').answer.value"))
            reject(base, "SDC_EXPRESSION_REFERENCE", r -> at(r, CALC).put("expression", source));
        for (String lang : List.of("text/cql-expression", "application/x-fhir-query", "javascript", "text/fhirpath; version=2"))
            reject(base, "SDC_EXPRESSION_LANGUAGE", r -> at(r, VAR).put("language", lang));
        reject(base, TYPE, r -> {
            r.put("phase", "recalculate");
            at(r, INITIAL).put("expression", "1");
        });
        reject(base, TYPE, r -> {
            at(r, GATE).put("expression", "false");
            list(r, ITEMS + "/4/extension").add(r.at(ITEMS + "/3/extension/0"));
            at(r, ITEMS + "/4").put("readOnly", true);
        });
        reject(base, SHAPE, r -> at(r, CALC).put("reference", "https://example.org/never"));
        reject(base, SHAPE, r -> at(r, CALC).put("name", "extra"));
        reject(base, "SDC_VARIABLE_SCOPE", r -> at(r, VAR).put("name", "resource"));
        reject(base, "SDC_LAUNCH_CONTEXT", r -> at(r, GATE).put("expression", "%patient.active"));
        reject(base, "SDC_LAUNCH_CONTEXT", r -> {
            at(r, VAR).put("expression", "%patient.active");
            at(r, CALC).put("expression", "2");
            at(r, GATE).put("expression", "%requested");
        });
        reject(base, "SDC_CONDITIONAL_INITIAL", r -> at(r, ITEMS + "/0").putArray("enableWhen").add(r.at(SIMPLE)));
        reject(base, "SDC_VARIABLE_SCOPE", r -> list(r, "/questionnaire/extension").add(r.at("/questionnaire/extension/1")));
        reject(base, "SDC_EXPRESSION_REFERENCE", r -> at(r, VAR).put("expression", "%requested"));
        reject(base, "SDC_EXPRESSION_CYCLE", r -> at(r, CALC).put("expression", "%resource.item.where(linkId='total').answer.value"));
        reject(base, "SDC_EXPRESSION_CYCLE", r -> at(r, VAR).put("expression", "%resource.item.where(linkId='total').answer.value"));
        reject(base, "SDC_EXPRESSION_CYCLE", r -> {
            r.put("phase", "recalculate");
            at(r, INITIAL).put("expression", "%resource.item.where(linkId='review').answer.value");
        });
        reject(base, "SDC_EXPRESSION_CONFLICT", r -> at(r, ITEMS + "/4").putArray("enableWhen").add(r.at(SIMPLE)));
        reject(base, "SDC_EXPRESSION_CONFLICT", r -> list(r, ITEMS + "/0/extension").add(r.at(ITEMS + "/0/extension/0")));
        reject(base, "SDC_ENABLE_OPERATOR", r -> at(r, SIMPLE).put("operator", "contains"));
        reject(base, "SDC_EXPRESSION_REFERENCE", r -> at(r, SIMPLE).put("question", "unknown"));
        reject(base, "SDC_EXPRESSION_EXTENSION", r -> at(r, ITEMS + "/0/extension/0").put("url", "https://example.org/x"));
        reject(base, "SDC_CALCULATED_OWNERSHIP", r -> at(r, ITEMS + "/3").remove("readOnly"));
        reject(base, "SDC_DISABLED_ANSWER", r -> {
            at(r, FIRST).put("valueInteger", 0);
            list(r, QR).addObject().put("linkId", "combined").putArray("answer").addObject().put("valueBoolean", false);
        });
    }

    private static void malformed(ObjectNode base) {
        reject(base, "SDC_EXPRESSION_VERSION", r -> r.put("sdcVersion", "3.0.0"));
        reject(base, "SDC_EXPRESSION_VERSION", r -> r.put("sdcVersion", "current"));
        reject(base, "SDC_EXPRESSION_PHASE", r -> r.put("phase", "finished"));
        reject(base, "SDC_LAUNCH_CONTEXT", r -> at(r, "/launch/patient").put("resourceType", "Observation"));
        reject(base, TYPE, r -> at(r, "/launch/patient").put("active", "false"));
        reject(base, "SDC_EXPRESSION_RESPONSE", r -> at(r, "/response/subject").put("reference", "Patient/other"));
        reject(base, "SDC_EXPRESSION_RESPONSE", r -> at(r, "/response").put("status", "completed"));
        reject(base, "SDC_EXPRESSION_RESPONSE", r -> at(r, "/response").put("questionnaire", r.at("/questionnaire/url").textValue()));
        reject(base, SHAPE, r -> at(r, "/response").put("authored", "2026-02-30T10:00:00Z"));
        reject(base, SHAPE, r -> at(r, "/questionnaire").putArray("modifierExtension"));
        reject(base, SHAPE, r -> at(r, ITEMS + "/0").putArray("initial"));
        reject(base, SHAPE, r -> at(r, ITEMS + "/0").putArray("item"));
        reject(base, SHAPE, r -> at(r, ITEMS + "/0").put("repeats", true));
        reject(base, "SDC_EXPRESSION_ITEM", r -> at(r, ITEMS + "/1").put("type", "decimal"));
        reject(base, "SDC_EXPRESSION_LINK", r -> at(r, ITEMS + "/1").put("linkId", "active"));
        reject(base, "SDC_RESPONSE_ORDER", r -> list(r, QR).add(r.at(QR + "/0")));
        reject(base, "SDC_RESPONSE_ORDER", r -> at(r, QR + "/0").put("linkId", "unknown"));
        reject(base, "SDC_RESPONSE_TEXT", r -> at(r, QR + "/0").put("text", "Another title"));
        reject(base, SHAPE, r -> list(r, QR + "/0/answer").add(r.at(FIRST)));
        reject(base, SHAPE, r -> at(r, QR + "/0").putArray("answer"));
        reject(base, SHAPE, r -> at(r, FIRST).put("valueBoolean", false));
        reject(base, TYPE, r -> at(r, FIRST).put("valueInteger", 1.0));
        reject(base, TYPE, r -> at(r, FIRST).putNull("valueInteger"));
    }

    public static void main(String[] args) throws Exception {
        var request = fixture("request");
        var expected = fixture("resource");
        example(request, expected);
        example(fixture("request-stu3"), expected);
        reject(request, "SDC_EXPRESSION_QUESTIONNAIRE", q -> at(q, ITEMS + "/0").put("linkId", "bridge-empty"));
        reject(request, "SDC_EXPRESSION_QUESTIONNAIRE", q -> at(q, ITEMS + "/1").put("text", "[Bridge] marker"));
        equivalent(request);
        boundaries(request);
        unsupported(request);
        malformed(request);
        System.out.println("SDC expression checks " + checks + ", refusals " + refusals);
    }
}
