package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.*;
import java.nio.file.*;
import java.math.BigDecimal;
import java.util.*;
import java.util.function.Consumer;

import static java.nio.charset.StandardCharsets.UTF_8;
import static org.openehr.bridge.Conversions.compact;

/** Cross-adapter, replay, negative and deterministic generative tests. No patient data. */
public final class ClinicalDataTests {
    static final String DAY = "2026-12-18";
    static int checks;
    static void check(boolean ok) {
        if (!ok) throw new AssertionError("data check " + checks);
        checks++;
    }
    static void reject(Runnable action) {
        try { action.run(); throw new AssertionError("expected refusal " + checks); }
        catch (IllegalArgumentException ex) {
            check(ex.getMessage().matches("[A-Z_]{3,60}"));
        }
    }

    static boolean same(JsonNode a, JsonNode b) {
        return a.equals((x,y) -> x.isNumber() && y.isNumber()
                ? (x.decimalValue().equals(y.decimalValue()) ? 0 : 1) : (x.equals(y) ? 0 : 1), b);
    }

    static final class Fixture {
        final byte[] mapping, q, model, context, response, composition;
        final ClinicalData bridge;
        Fixture(String name) throws Exception {
            var folder = Path.of("examples/data", name);
            var medicines = name.equals("medicines");
            q = JsonIO.read(medicines ? Path.of("examples/reverse/inputs/medication-intake.json") : folder.resolve("questionnaire.json"));
            model = JsonIO.read(medicines ? Path.of("examples/reverse/generated-intake.json") : folder.resolve("model.json"));
            mapping = JsonIO.read(folder.resolve("mapping.json"));
            context = JsonIO.read(folder.resolve("context.json"));
            response = JsonIO.read(folder.resolve("response.json"));
            composition = JsonIO.read(folder.resolve("composition.json"));
            bridge = new ClinicalData(mapping,q,model,context);
        }
        void invalid(Consumer<ObjectNode> edit) {
            var input = (ObjectNode) JsonIO.parseDefinition(response);
            edit.accept(input);
            reject(() -> bridge.convert("response", compact(input), DAY));
        }
        void invalidContext(String field, String value) {
            var c = (ObjectNode) JsonIO.parse(context);
            c.put(field,value);
            reject(() -> new ClinicalData(mapping,q,model,compact(c)));
        }
        void roundtrip(int count, int groups) {
            for (boolean forward : List.of(true,false)) {
                String from = forward ? "response" : "composition";
                String to = forward ? "composition" : "response";
                byte[] input = forward ? response : composition;
                var result = bridge.convert(from,input,DAY);
                var resource = result.required("resource");
                var other = JsonIO.parseDefinition(forward ? composition : response);
                check(same(other,resource));
                var bytes = compact(result);
                check(bridge.verify(from,input,DAY,bytes));
                check(!bridge.verify(from,input,"2026-12-19",bytes));
                check(!bridge.verify(from,input,DAY,Arrays.copyOf(bytes, bytes.length-1)));
                check(result.at("/report/contextSha256").asText().equals(Bridge.sha256(context)));
                check(result.at("/report/target/sha256").asText().equals(Bridge.sha256(compact(resource))));
                check(result.at("/report/coverage/answers").asInt() == count);
                check(result.at("/report/coverage/groups").asInt() == groups);
                check(result.at("/report/coverage/missingOptional").asInt() == 1);
                check(result.path("trace").size() == groups + count);
                check(result.at("/report/coverage/semantic").asText().equals("not-assessed"));
                check(result.at("/report/validation/independent").asText().equals("not-run"));
                check(result.at("/report/operationOutcome").equals(ConversionWarning.outcome()));
                var incomplete = result.deepCopy();
                ((ObjectNode) incomplete.path("report")).remove("operationOutcome");
                check(!bridge.verify(from,input,DAY,compact(incomplete)));
                JsonNode original = JsonIO.parseDefinition(input);
                var back = bridge.convert(to, compact(resource), DAY);
                check(same(original,back.path("resource")));
                check(back.path("trace").equals(result.path("trace")));
                for (var entry : result.path("trace")) {
                    var responseNode = (forward ? original : other).at(entry.path("responsePointer").asText());
                    var rm = (forward ? other : original).at(entry.path("compositionPointer").asText());
                    check(responseNode.isObject() && rm.isObject());
                }
                ((ObjectNode) result.path("report")).put("clinicalApproval",true);
                check(!bridge.verify(from,input,DAY,compact(result)));
            }
        }
    }

    private static void mutations(Fixture f) {
        var edited = (ObjectNode) JsonIO.parse(f.mapping);
        ((ObjectNode)edited.at("/items/1")).put("path", edited.at("/items/2/path").asText());
        reject(() -> new ClinicalData(compact(edited),f.q,f.model,f.context));
        var model = (ObjectNode) JsonIO.parse(f.model);
        var xml = model.at("/opt/xml").asText().replace("Height in centimetres","Same-looking question");
        ((ObjectNode)model.path("opt")).put("xml",xml).put("sha256",Bridge.sha256(xml.getBytes(UTF_8)));
        reject(() -> new ClinicalData(f.mapping,f.q,compact(model),f.context));
        reject(() -> new ClinicalData(f.mapping,(new String(f.q, UTF_8)+" ").getBytes(UTF_8),f.model,f.context));
        for (String key : List.of("subject", "authored", "rmVersion", "subjectRole", "composerName", "startTime",
                "encoding", "language", "territory", "settingCode", "categoryCode", "status", "unexpected"))
            f.invalidContext(key,"NEVER_ECHO_THIS");
        f.invalidContext("startTime","2026-02-29T11:00:00Z");
        f.invalidContext("authored","2026-01-01T11:00:00+14:01");
        f.invalidContext("authored","2026-01-01T11:00:00-00:00");
        f.invalidContext("authored","2026-01-01T11:00:00");
        reject(() -> f.bridge.convert("response",f.response,"2026-02-29"));
        reject(() -> f.bridge.convert("response",new byte[262145],DAY));
        reject(() -> f.bridge.convert("composition",f.response,DAY));
        reject(() -> f.bridge.convert("response",f.composition,DAY));
        reject(() -> f.bridge.convert("unknown",f.composition,DAY));
        f.invalid(root -> root.put("questionnaire",root.path("questionnaire").asText().split("\\|")[0]));
        f.invalid(root -> ((ArrayNode)root.at("/item/1/item")).remove(0));
        f.invalid(root -> ((ArrayNode)root.at("/item/0/item")).add(root.at("/item/0/item/1").deepCopy()));
        f.invalid(root -> ((ArrayNode)root.at("/item/0/item/0/answer")).add(root.at("/item/0/item/0/answer/0").deepCopy()));
        f.invalid(root -> ((ArrayNode)root.at("/item/1/item")).add(root.at("/item/1/item/1").deepCopy()));
        f.invalid(root -> ((ObjectNode)root.at("/item/0/item/1/answer/0")).put("valueInteger",-1));
        f.invalid(root -> ((ObjectNode)root.at("/item/0/item/1/answer/0")).put("valueInteger",2147483648L));
        f.invalid(root -> ((ObjectNode)root.at("/item/0/item/1/answer/0")).put("valueInteger",1.25));
        f.invalid(root -> ((ObjectNode)root.at("/item/0/item/2/answer/0")).put("valueString","x".repeat(4097)));
        f.invalid(root -> ((ObjectNode)root.at("/item/0/item/2/answer/0")).put("valueString","a\rb"));
        f.invalid(root -> ((ObjectNode)root.at("/item/0/item/0/answer/0/valueQuantity")).put("unit","kg").put("code","kg"));
        String wire = new String(f.response, UTF_8);
        for (var token : List.of("null", "0.00","-0", "1.7120e2", "1.71200", "171.2099999999", "\"171.20\"",
                "171.20,\"value\":171.20"))
            reject(() -> f.bridge.convert("response",wire.replace("171.20",token).getBytes(UTF_8),DAY));
        var labeled = (ObjectNode) JsonIO.parseDefinition(f.response);
        ((ObjectNode)labeled.at("/item/0")).put("text","One reading");
        var normalized = f.bridge.convert("response",compact(labeled),DAY);
        check(normalized.at("/report/warnings").toString().contains("MATCHING_ITEM_TEXT_NORMALIZED"));
        check(same(normalized.path("resource"), JsonIO.parseDefinition(f.composition)));
        var trace = f.bridge.convert("response",f.response,DAY).path("trace");
        check(trace.get(4).path("occurrence").asInt() == 1);
        check(trace.get(7).path("occurrence").asInt() == 0);
    }

    private static void repetitions(Fixture f) {
        Random random = new Random(501);
        for (int trial=0; trial<32; trial++) {
            var src = (ObjectNode) JsonIO.parseDefinition(f.response);
            var template = src.at("/item/0");
            var rows = src.putArray("item");
            int n = 1 + random.nextInt(12);
            for (int i=0; i<n; i++) {
                var row = template.deepCopy();
                var qty = (ObjectNode)row.at("/item/0/answer/0/valueQuantity");
                qty.put("value", BigDecimal.valueOf(random.nextInt(100000) + 1, random.nextInt(5)));
                var remarks = ((ObjectNode)row.at("/item/2")).putArray("answer");
                int length = 1 + random.nextInt(5);
                for (int k=0; k<length; k++)
                    remarks.addObject().put("valueString", "Synthetic only " + i + "/" + k + " · åø £");
                if (random.nextBoolean()) ((ArrayNode)row.path("item")).remove(1);
                rows.add(row);
            }
            var result = f.bridge.convert("response",compact(src),DAY);
            var back = f.bridge.convert("composition",compact(result.path("resource")),DAY);
            check(same(src,back.path("resource")));
            check(result.path("trace").equals(back.path("trace")));
            check(!result.path("trace").toString().contains("Synthetic only"));
            check(!result.path("report").toString().contains("Synthetic only"));
        }
    }

    public static void main(String[] args) throws Exception {
        var med = new Fixture("medicines");
        var measure = new Fixture("measurements");
        med.roundtrip(5,3);
        measure.roundtrip(6,2);
        mutations(measure);
        repetitions(measure);
        med.invalid(root -> ((ArrayNode)root.at("/item/0/item/2/item")).removeAll());
        med.invalid(root -> ((ArrayNode)root.at("/item/0/item/1/item")).remove(0));
        med.invalid(root -> ((ArrayNode)root.path("item")).insert(0,root.at("/item/1").deepCopy()));
        med.invalid(root -> ((ArrayNode)root.at("/item/0/item")).add(root.at("/item/0/item/0").deepCopy()));
        med.invalid(root -> ((ArrayNode)root.at("/item/0/item")).remove(0));
        reject(() -> new ClinicalData(med.mapping,measure.q,measure.model,med.context));
        System.out.println("Clinical data integration checks passed: " + checks);
    }
}
