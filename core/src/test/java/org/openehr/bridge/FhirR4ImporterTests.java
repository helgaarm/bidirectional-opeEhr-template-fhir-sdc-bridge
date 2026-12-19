package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.nio.file.Path;
import java.util.*;
import java.util.function.Consumer;

import static java.nio.charset.StandardCharsets.UTF_8;

/** Synthetic definition checks for the R4 adapter, independent of any OPT policy or renderer. */
public final class FhirR4ImporterTests {
    private static final String BASE = "http://hl7.org/fhir/StructureDefinition/Questionnaire";
    private static final String SENTINEL = "synthetic-opaque-marker";
    private static final String FORM = """
            {"resourceType":"Questionnaire","id":"q1","title":"Test < & >","language":"en",
             "status":"active","url":"https://example.org/q","version":"5.0.0",
             "meta":{"versionId":"42","profile":["http://hl7.org/fhir/StructureDefinition/Questionnaire|4.0.1"]},
             "item":[
              {"linkId":"review","type":"group","text":"Review","repeats":true,"item":[
                {"linkId":"now","type":"boolean","text":"Same","required":true,
                 "code":[{"system":"https://example.org/system","code":"CaseX","version":"v1"}]},
                {"linkId":"prior","type":"string","text":"Same","readOnly":false}]},
              {"linkId":"notes","type":"text","text":"One's <note> & more","repeats":false}]}
            """;
    private static int checks;

    public static void main(String[] args) throws Exception {
        independent();
        reservedChoices();
        existingDefinitions();
        syntax();
        scope();
        conditions();
        malformed();
        System.out.println("Java R4 import checks passed: " + checks);
    }

    private static void check(boolean ok, String label) {
        checks++;
        if (!ok) throw new AssertionError(label);
    }

    private static ObjectNode form() { return (ObjectNode) JsonIO.parse(FORM.getBytes(UTF_8)); }
    private static ObjectNode edit(Consumer<ObjectNode> mutate) {
        var q = form();
        mutate.accept(q);
        return q;
    }
    private static ObjectNode group(JsonNode q) { return (ObjectNode) q.requiredAt("/item/0"); }
    private static ObjectNode first(JsonNode q) { return (ObjectNode) q.requiredAt("/item/0/item/0"); }
    private static ObjectNode last(JsonNode q) { return (ObjectNode) q.requiredAt("/item/1"); }
    private static ObjectNode code(JsonNode q) { return (ObjectNode) first(q).requiredAt("/code/0"); }
    private static FhirR4Importer.Result read(JsonNode q) {
        return FhirR4Importer.importQuestionnaire(q.toString().getBytes(UTF_8));
    }
    private static JsonNode item(FhirR4Importer.Result imported, String link) {
        for (var i : imported.model().requiredAt("/form/items"))
            if (i.path("linkId").asText().equals(link)) return i;
        throw new AssertionError("missing form item");
    }
    private static void exclusions(FhirR4Importer.Result result, String... links) {
        var expected = new HashSet<String>();
        for (String link : links) expected.add(item(result,link).get("id").asText());
        check(expected.equals(result.excluded()),"exact excluded item set");
    }

    private static void independent() {
        byte[] bytes = FORM.getBytes(UTF_8);
        var result = FhirR4Importer.importQuestionnaire(bytes);
        var model = result.model();
        check(Bridge.validate("model",model).isEmpty(), "canonical contract");
        check(model.requiredAt("/clinical/nodes").isEmpty() && model.required("bindings").isEmpty()
                && model.required("dependencies").isEmpty(), "no inferred graph, bindings or dependency locks");
        var src = model.requiredAt("/sources/0");
        check(src.path("sha256").asText().equals(Bridge.sha256(bytes)) && src.path("version").asText().equals("4.0.1")
                && src.path("artifactId").asText().equals("q1") && src.path("artifactVersion").asText().equals("5.0.0")
                && src.path("canonical").asText().equals("https://example.org/q"),"independent identity axes");
        check(model.at("/metadata/status").asText().equals("draft")
                && model.at("/metadata/title/0/text").asText().equals("Test < & >"),"draft package lifecycle");
        check(!src.path("sha256").equals(read(form()).model().at("/sources/0/sha256")), "whitespace affects source digest");
        exclusions(result);
        var group = item(result,"review");
        var one = item(result,"now");
        var two = item(result,"prior");
        check(group.path("repeats").asBoolean() && group.get("id").equals(one.path("parentId"))
                && group.get("id").equals(two.path("parentId")),"parent links and group repetition");
        check(one.path("required").asBoolean() && !two.has("required") && two.has("readOnly")
                && !two.get("readOnly").booleanValue() && !item(result,"notes").get("repeats").booleanValue(),
                "explicit false and absent properties stay distinct");
        check(one.get("order").asInt() == 0 && two.get("order").asInt() == 1
                && item(result,"notes").get("order").asInt() == 1, "sibling order");
        check(one.get("labels").equals(two.get("labels")) && !one.get("id").equals(two.get("id"))
                && !two.has("concepts"),"no label inference");
        var term = one.requiredAt("/concepts/0");
        check(term.path("code").asText().equals("CaseX") && term.path("version").asText().equals("v1")
                && term.path("system").asText().equals("https://example.org/system")
                && term.path("status").asText().equals("unresolved"),"verbatim unresolved coding");
        var reordered = read(edit(q -> {
            first(q).put("text","Reworded");
            var rows = group(q).withArray("item");
            rows.add(rows.remove(0));
        }));
        check(one.get("id").equals(item(reordered,"now").get("id")), "stable identity within form");
        check(result.equals(FhirR4Importer.importQuestionnaire(bytes)), "deterministic replay");
        evidence(result,form());
        var versioned = edit(q -> q.put("version","Test release 1"));
        var unparseableVersion = read(versioned);
        check(!unparseableVersion.model().at("/sources/0").has("artifactVersion")
                && unparseableVersion.issues().stream().anyMatch(i -> i.code().equals("Q_VERSION_METADATA_ONLY")),
                "noncanonical business version remains evidence");
        evidence(unparseableVersion,versioned);
    }

    private static void evidence(FhirR4Importer.Result result, JsonNode source) {
        var constructs = result.model().required("constructs");
        check(constructs.size() == result.model().requiredAt("/form/items").size() + 1, "root and item fields");
        Set<String> pointers = new HashSet<>();
        for (var row : constructs) {
            String pointer = row.requiredAt("/sourceRefs/0/pointer").asText();
            var fields = ((ObjectNode) source.requiredAt(pointer)).deepCopy();
            fields.remove("item");
            byte[] payload = row.required("payload").asText().getBytes(UTF_8);
            check(pointers.add(pointer) && fields.equals(JsonIO.parseDefinition(payload))
                    && row.path("sha256").asText().equals(Bridge.sha256(payload)), "source fields and digest");
        }
        for (var issue : result.issues()) {
            check(issue.document().equals("source") && !source.at(issue.pointer()).isMissingNode()
                    && !issue.toString().contains(SENTINEL), "value-free resolvable diagnostic");
        }
    }

    private static void existingDefinitions() throws Exception {
        for (String name : List.of("simple","measurements")) {
            var envelope = JsonIO.parse(JsonIO.read(Path.of("examples/conversion/generated-" + name + ".json")));
            var q = envelope.required("questionnaire");
            var result = read(q);
            exclusions(result);
            check(q.findValuesAsText("linkId").equals(result.model().requiredAt("/form/items").findValuesAsText("linkId")),
                    "M2 link IDs in traversal order");
            evidence(result,q);
        }
        var independent = JsonIO.read(Path.of("examples/canonical/evidence/questionnaire.json"));
        var result = FhirR4Importer.importQuestionnaire(independent);
        exclusions(result,"prior");
        var expression = result.model().requiredAt("/expressions/0");
        check(expression.path("version").asText().equals("unknown") && !expression.required("executable").asBoolean()
                && expression.get("id").equals(item(result,"prior").at("/expressionIds/0"))
                && expression.at("/sourceRefs/0/pointer").asText().equals("/item/1/extension/0/valueExpression"),
                "unknown expression remains inert and scoped");
    }

    private static void syntax() {
        var q = form();
        var rows = q.withArray("item");
        for (String type : List.of("display","quantity","integer","decimal","date","dateTime","time","url",
                "choice","open-choice","reference","attachment")) {
            rows.addObject().put("type",type).put("linkId",type).put("text","Example");
        }
        var all = read(q);
        exclusions(all,"display","decimal","date","dateTime","time","url","choice","open-choice","reference","attachment");
        check(item(all,"display").get("kind").asText().equals("display")
                && item(all,"open-choice").get("answerType").asText().equals("open-choice"),"answer type retained");
        var exact = FORM.replace("\"type\":\"text\"",
                "\"type\":\"decimal\",\"initial\":[{\"valueDecimal\":-1.2345678901234567800}]");
        var result = FhirR4Importer.importQuestionnaire(exact.getBytes(UTF_8));
        check(result.model().path("constructs").toString().contains("-1.2345678901234567800"),"decimal precision and scale");
        exclusions(result,"notes");
        var options = edit(n -> last(n).put("type","choice").putArray("answerOption").addObject()
                .put("initialSelected",true).putObject("valueCoding").put("code","x"));
        var choice = read(options);
        exclusions(choice,"notes");
        evidence(choice,options);
        var missing = read(edit(n -> {
            n.remove(List.of("language","title"));
            last(n).remove("text");
        }));
        exclusions(missing,"notes");
        check(missing.model().at("/metadata/language").asText().equals("und")
                && missing.issues().stream().map(ConversionIssue::code).toList()
                .containsAll(List.of("Q_MISSING_TITLE","Q_MISSING_LABEL","Q_MISSING_LANGUAGE")),"explicit missing fields");
    }

    private static void scope() {
        for (var edit : List.<Consumer<ObjectNode>>of(
                q -> q.put("implicitRules","https://example.org/rules"),
                q -> q.put("status","retired"),
                q -> q.put(SENTINEL,true),
                q -> q.withObject("meta").put(SENTINEL,true),
                q -> q.withObject("meta").putArray("security").addObject().put("code","test"),
                q -> q.withObject("meta").putArray("tag").addObject()
                        .put("system","http://terminology.hl7.org/CodeSystem/v3-ObservationValue").put("code","SUBSETTED"),
                q -> q.putArray("contained").addObject().put("resourceType","ValueSet").put("id","local"),
                q -> {
                    q.putArray("subjectType").add("Patient").add("Group");
                    q.putArray("_subjectType").addNull().addObject().put("id","metadata");
                },
                q -> q.putArray("modifierExtension").addObject().put("url","urn:test").put("valueBoolean",true),
                q -> q.withObject("meta").putArray("profile").add("https://example.org/custom|1"))) {
            var changed = edit(edit);
            var result = read(changed);
            exclusions(result,"review","now","prior","notes");
            evidence(result,changed);
        }
        for (var edit : List.<Consumer<ObjectNode>>of(
                g -> g.put("readOnly",true),
                g -> g.put("definition","https://example.org/Element#item"),
                g -> g.put(SENTINEL,"unrecognised"),
                g -> g.putArray("extension").addObject().put("url","http://hl7.org/fhir/StructureDefinition/questionnaire-hidden")
                        .put("valueBoolean",true),
                g -> g.putObject("_text").putArray("extension").addObject().put("url","urn:test").put("valueString",SENTINEL),
                g -> g.putArray("modifierExtension").addObject().put("url","urn:test").put("valueBoolean",true))) {
            var q = form();
            edit.accept(group(q));
            var result = read(q);
            exclusions(result,"review","now","prior");
            evidence(result,q);
            if (group(q).has("modifierExtension"))
                check(result.model().at("/constructs/1/modifier").asBoolean(), "scoped modifier flag");
            if (group(q).has("extension")) check(item(result,"review").path("hidden").asBoolean(),"hidden retained");
        }
        for (var edit : List.<Consumer<ObjectNode>>of(
                q -> code(q).put("version","v1 / special"),
                q -> code(q).put("unsupported",true),
                q -> first(q).withArray("code").addObject().put("code","partial"),
                q -> code(q).remove("system"))) {
            var result = read(edit(edit));
            exclusions(result,"now");
            check(!item(result,"now").has("concepts"), "no partial coding used for matching");
        }
        var nested = read(edit(q -> first(q).putArray("initial").addObject().put("valueBoolean",false)
                .putArray("modifierExtension").addObject().put("url","urn:test").put("valueBoolean",true)));
        exclusions(nested,"now");
        check(nested.model().at("/constructs/2/modifier").asBoolean(),"nested modifier flag");
        exclusions(read(edit(q -> last(q).put("maxLength",20))), "notes");
        exclusions(read(edit(q -> last(q).put("type","choice").put("answerValueSet","https://example.org/v|1"))),"notes");
        exclusions(read(edit(q -> last(q).putArray("item").addObject().put("linkId","child")
                .put("type","boolean").put("text","Per answer"))),"notes","child");
        var reference = edit(q -> last(q).putArray("extension").addObject().put("url","urn:test")
                .putObject("valueExpression").put("language","text/fhirpath")
                .put("reference","https://example.org/" + SENTINEL));
        var inert = read(reference);
        exclusions(inert,"notes");
        check(inert.model().required("expressions").isEmpty(),"no inline text inferred from reference");
        evidence(inert,reference);
    }

    private static ObjectNode enable(ObjectNode item, String link) {
        return item.withArray("enableWhen").addObject().put("question",link).put("operator","exists")
                .put("answerBoolean",true);
    }

    private static void conditions() {
        var forward = read(edit(q -> enable(group(q),"notes")));
        exclusions(forward,"review","now","prior");
        check(forward.model().at("/constructs/1/modifier").asBoolean(), "enablement is a modifier");
        var both = read(edit(q -> {
            last(q).put("enableBehavior","all");
            enable(last(q),"now");
            enable(last(q),"prior");
        }));
        exclusions(both,"notes");
        for (var mutate : List.<Consumer<ObjectNode>>of(
                q -> enable(group(q),"now"),
                q -> enable(last(q),"notes"),
                q -> enable(last(q),"missing"),
                q -> enable(last(q),"review"),
                q -> { enable(last(q),"now"); enable(first(q),"notes"); },
                q -> { enable(last(q),"now"); enable(last(q),"prior"); },
                q -> enable(last(q),"now").put("operator","unknown"),
                q -> enable(last(q),"now").put("answerBoolean","false"),
                q -> enable(last(q),"now").put("answerString","yes"),
                q -> enable(last(q),"prior").put("operator","="),
                q -> enable(last(q),"now").remove("answerBoolean"),
                q -> last(q).put("enableBehavior","all"))) reject(edit(mutate).toString());
    }

    private static void malformed() {
        for (var mutate : List.<Consumer<ObjectNode>>of(
                q -> q.put("resourceType","QuestionnaireResponse"),
                q -> q.put("fhirVersion","4.3.0"),
                q -> q.withObject("meta").putArray("profile").add(BASE + "|5.0.0"),
                q -> q.put("versionAlgorithmString","semver"),
                q -> q.put("status","published"),
                q -> q.putNull("publisher"),
                q -> q.put("text","plain"),
                q -> q.withObject("meta").put("versionId",1),
                q -> q.remove("status"),
                q -> q.remove("item"),
                q -> q.putArray("item"),
                q -> q.put("language","en_UK"),
                q -> group(q).remove("item"),
                q -> group(q).put("type","display"),
                q -> group(q).putArray("initial").addObject().put("valueBoolean",true),
                q -> first(q).put("linkId","notes"),
                q -> first(q).put("linkId"," space"),
                q -> first(q).put("linkId","a  b"),
                q -> first(q).put("linkId","a\u00a0b"),
                q -> first(q).put("id",false),
                q -> first(q).put("linkId","x".repeat(256)),
                q -> first(q).put("required","true"),
                q -> first(q).putNull("repeats"),
                q -> first(q).put("type","coding"),
                q -> first(q).put("type","display"),
                q -> first(q).put("answerConstraint","optionsOnly"),
                q -> first(q).put("answerValueSet","urn:example"),
                q -> last(q).put("maxLength",1.5),
                q -> last(q).put("type","display").put("readOnly",false),
                q -> last(q).put("type","choice").put("answerValueSet","urn:test").putArray("answerOption")
                        .addObject().putObject("valueCoding").put("code","x"),
                q -> last(q).put("type","integer").putArray("answerOption").addObject().put("valueString","wrong"),
                q -> last(q).putArray("initial").addObject().put("valueInteger",1),
                q -> last(q).putArray("initial").addObject().put("valueString","a").put("valueInteger",1),
                q -> { var rows = last(q).putArray("initial"); rows.addObject().put("valueString","a");
                    rows.addObject().put("valueString","b"); },
                q -> last(q).putArray("extension").addObject().put("url","urn:unknown"),
                q -> last(q).putArray("extension").addObject().put("url","urn:unknown")
                        .put("valueBoolean",true).put("valueString","x"),
                q -> last(q).put("text",SENTINEL + "\u0000"),
                q -> { var rows = q.withArray("item"); for(int i = 0; i < 253; i++)
                    rows.addObject().put("linkId","n" + i).put("text","Example").put("type","text"); },
                q -> { var node = group(q); for (int i = 0; i < 16; i++)
                    node = node.withArray("item").addObject().put("linkId","n" + i).put("text","x").put("type","group");
                    node.put("type","text"); })) reject(edit(mutate).toString());
        for (String input : List.of(FORM + " {}", FORM.replace("\"status\":","\"status\":\"draft\",\"status\":"),
                FORM + " ".repeat(256 * 1024),FORM.replace("Same","\\ud800"), FORM.replace("Same","x".repeat(65537)),
                FORM.replace("\"status\":","\"extra\":1e-9999,\"status\":"))) reject(input);
    }

    private static void reservedChoices() {
        for (String example : List.of(FORM.replace("now", "bridge-absent"),
                FORM.replace("prior", "BRIDGE-reason-2"), FORM.replace("Same", " [Bridge] Changed ID"),
                FORM.replace("https://example.org/q", "https://example.org/bridge-absence-" + "a".repeat(24)))) {
            var source = example.getBytes(UTF_8);
            var retained = FhirR4Importer.importQuestionnaire(source);
            check(retained.excluded().size() == 4 && retained.issues().stream()
                    .anyMatch(i -> i.code().equals("Q_ABSENCE_POLICY_REQUIRED")), "exclude entire technical form");
            var draft = ReverseConversions.convert(source, "extended", "2026-12-19");
            check(draft.at("/report/status").asText().equals("blocked") && !draft.has("opt"),
                    "never turn markers into clinical fields");
        }
    }

    private static void reject(String input) {
        try {
            FhirR4Importer.importQuestionnaire(input.getBytes(UTF_8));
            throw new AssertionError("expected import refusal");
        } catch (IllegalArgumentException ex) {
            check(ex.getCause() == null && ex.getMessage().matches("[a-z][a-z-]*"),"sanitized refusal");
        }
    }
}
