package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.JsonNodeFactory;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.function.Consumer;
import static org.openehr.bridge.Conversions.compact;
import static org.openehr.bridge.SemanticIndex.*;

/** Only synthetic definition inputs. Optionally exercise the separately pinned SDK test template. */
public final class SemanticIndexTests {
    private static final String DIR = "mappings/openehr/reuse-";
    private static final String GROUP = "/item/0", ITEM = GROUP + "/item/0";
    private static final String ENTRY = "/tree/children/0", VALUE = ENTRY + "/children/0";
    private static final String QUESTION = "/questions/0", ELEMENT = "/elements/0";
    private static final String CODING = "AMBIGUOUS_OR_INCOMPLETE_CODE";
    private static final String COUNTS = "OCCURRENCE_MISMATCH";
    private static int checks;

    public static void main(String[] args) throws Exception {
        var q = read(DIR + "demo-questionnaire.json");
        var wt = read("examples/poc/template.json");
        var equipment = paired(q,wt,"demo");
        check(equipment.get("questions").size() == 2 && equipment.get("elements").size() == 2,
                "independent leaves");
        check(equipment.at(QUESTION + "/pointer").asText().equals(ITEM)
                && equipment.at(ELEMENT + "/pointer").asText().equals(VALUE),"source pointers");
        check(has(equipment,"CLINICAL_INTENT_UNVERIFIED") && has(equipment,"WEB_TEMPLATE_RM_INCOMPLETE")
                && has(equipment,"Q_METADATA_ONLY") && has(equipment,"WT_OCCURRENCE_NOT_VALUE_EXISTENCE"),
                "importer and interpretation losses");
        check(!equipment.has("matches") && !equipment.has("approval") && !equipment.toString().contains("payload"),
                "evidence only");
        check(lexicalScore(equipment.at(QUESTION),equipment.at(ELEMENT),null) == 57,"two common tokens");
        codesAndScope(q,wt);
        clinicalScope(q,wt);
        repeated(q,wt);
        lexical(q,wt);
        invalid(q,wt);
        if (args.length == 1) {
            var sdk = paired(read(DIR + "temperature-questionnaire.json"),read(args[0]),"temperature");
            check(sdk.get("elements").size() == 1 && sdk.at(ELEMENT + "/target/groups").size() == 2
                    && sdk.at(ELEMENT + "/quantity/units").size() == 2,"only the supported SDK value");
            check(has(sdk,"WT_TERMINOLOGY_UNMAPPED") && has(sdk,"WT_CONTEXT_REQUIRED")
                    && has(sdk,"WT_DEPENDENCY_UNSUPPORTED") && has(sdk,"QUANTITY_DOMAIN_UNVERIFIED"),
                    "SDK obligations");
        }
        System.out.println("Java semantic index checks passed: " + checks);
    }

    private static ObjectNode paired(byte[] q, byte[] wt, String name) throws Exception {
        var index = build(q,wt);
        var rules = JsonIO.parse(read(DIR + name + ".json"));
        check(Arrays.equals(compact(index),compact(build(q,wt))),"deterministic replay");
        for (String key : new String[]{"source","target"})
            check(index.get(key).equals(rules.get(key)),key + " header");
        int i = 0;
        for (var rule : rules.get("rules")) {
            var question = index.get("questions").get(i);
            var element = index.get("elements").get(i++);
            check(question.get("source").equals(rule.get("source"))
                    && element.get("target").equals(rule.get("target")),"exact M3 selectors");
            check(blockers(question,element).isEmpty(),"pair clears structural checks");
        }
        return index;
    }

    private static void codesAndScope(byte[] q, byte[] wt) {
        for (String key : new String[]{"system","code","version"}) {
            var index = build(edit(q,r -> object(r,ITEM + "/code/0").remove(key)),wt);
            check(!index.at(QUESTION + "/source").has("code") && has(index,CODING) && blocked(index,CODING),
                    "incomplete " + key);
        }
        check(blocked(build(edit(q,r -> object(r,ITEM + "/code/0").put("system","relative")),wt),CODING),
                "relative system");
        check(blocked(build(edit(q,r -> array(r,ITEM + "/code").add(r.at(ITEM + "/code/0"))),wt),CODING),
                "duplicate coding");
        var missing = build(edit(q,r -> {
            object(r,ITEM).remove("code");
            object(r,ITEM).put("type","integer");
        }),wt);
        check(blocked(missing,CODING) && blocked(missing,"DATATYPE_MISMATCH"),"independent refusals");
        check(blocked(build(edit(q,r -> r.remove("version")),wt),"UNSCOPED_SOURCE"),"business version");
        check(blocked(build(edit(q,r -> r.put("url","relative")),wt),"UNSCOPED_SOURCE"),"canonical URL");
        check(blocked(build(edit(q,r -> r.put("publisher","Example")),wt),"UNSUPPORTED_SOURCE_CONTEXT"),
                "extra root context");
        check(blocked(build(edit(q,r -> object(r,GROUP).set("code",r.at(ITEM + "/code"))),wt),
                "UNSUPPORTED_GROUP"),"coded group");
        var sibling = build(edit(q,r -> object(r,GROUP + "/item/1").put("readOnly",true)),wt);
        check(has(sibling,"Q_READ_ONLY") && blocked(sibling,"UNSUPPORTED_SOURCE_CONTEXT"),
                "a sibling exclusion blocks the source");
        var flat = build(edit(q,r -> r.set("item",r.at(GROUP + "/item"))),wt);
        check(blocked(flat,"CONTEXT_MISMATCH"),"no ancestor inference");
        check(blocked(build(edit(q,r -> object(r,GROUP).put("required",false)),wt),COUNTS),"parent minimum");
        check(blocked(build(edit(q,r -> object(r,ITEM).put("repeats",true)),wt),COUNTS),"leaf repeats");
        var asString = build(edit(q,r -> object(r,GROUP + "/item/1").put("type","string")),wt);
        check(blockers(asString.at("/questions/1"),asString.at("/elements/1")).isEmpty(),"string and DV_TEXT");
    }

    private static void clinicalScope(byte[] q, byte[] wt) throws Exception {
        check(blocked(build(q,edit(wt,r -> object(r,"/tree").put("nodeId","at0000"))),"UNSCOPED_TARGET"),
                "composition lock");
        check(blocked(build(q,edit(wt,r -> object(r,VALUE).put("max",2))),COUNTS),"finite maximum");
        var inContext = build(q,edit(wt,r -> object(r,ENTRY).put("inContext",true)));
        check(inContext.get("elements").isEmpty() && has(inContext,"WT_CONTEXT_REQUIRED")
                && has(inContext,"WT_ANCESTOR_OMITTED"),"never lift a hidden subtree");
        var dependency = build(q,edit(wt,r -> object(r,VALUE).putArray("dependsOn").add("note")));
        check(dependency.get("elements").size() == 1 && has(dependency,"WT_DEPENDENCY_UNSUPPORTED")
                && dependency.at(ELEMENT + "/target/nodeId").asText().equals("at0003"),"dependent leaf omitted");
        var prohibited = build(q,edit(wt,r -> object(r,VALUE).put("min",0).put("max",0)));
        check(prohibited.get("elements").size() == 1 && has(prohibited,"WT_PROHIBITED"),"prohibited leaf");
        var changed = build(q,edit(wt,r -> object(r,VALUE).put("aqlPath",
                r.at(VALUE + "/aqlPath").asText().replace("/data[","/protocol["))));
        check(changed.get("elements").size() == 1 && has(changed,"INVALID_VALUE_SCOPE"),"wrong value path");
        var bench = build(q,read("examples/conversion/measurements.json"));
        check(bench.get("elements").size() == 4 && has(bench,"WT_UNSUPPORTED_RM_CLASS")
                && has(bench,"COUNT_DOMAIN_NARROWER") && has(bench,"QUANTITY_DOMAIN_UNVERIFIED")
                && bench.at("/elements/3/quantity/units/0/range/min/value").asText().equals("-0.0100"),
                "preserve quantity precision and type losses");
    }

    private static void repeated(byte[] q, byte[] wt) {
        var nested = edit(q,r -> {
            var group = object(r,GROUP);
            var child = group.deepCopy().put("linkId","event").put("required",false).put("repeats",true);
            group.putArray("item").add(child);
        });
        var tree = edit(wt,r -> {
            var entry = object(r,ENTRY);
            var archetype = "openEHR-EHR-OBSERVATION.synthetic.v1";
            String path = "/content[" + archetype + "]";
            entry.put("rmType","OBSERVATION").put("nodeId",archetype).put("aqlPath",path);
            var values = entry.get("children");
            String eventPath = path + "/data[at0001]/events[at0007]";
            entry.putArray("children").addObject().put("id","event").put("rmType","EVENT").put("min",0)
                    .put("max",-1).put("name","Event").put("nodeId","at0007").put("aqlPath",eventPath)
                    .set("children",values);
            for (var child : values) ((ObjectNode)child).put("aqlPath",eventPath + "/data[at0001]/items["
                    + child.get("nodeId").textValue() + "]/value");
        });
        var index = build(nested,tree);
        check(blockers(index.at(QUESTION),index.at(ELEMENT)).isEmpty()
                && index.at(ELEMENT + "/target/groups/1/occurrences/max").isNull(),"event repeat scope");
        var switched = edit(nested,r -> {
            object(r,GROUP).put("required",false).put("repeats",true);
            object(r,ITEM).put("required",true).put("repeats",false);
        });
        check(blocked(build(switched,tree),COUNTS),"ordered group cardinality");
        check(blocked(build(nested,edit(tree,r -> object(r,VALUE).put("max",3))),COUNTS),"bounded event repeat");
        var bad = build(nested,edit(tree,r -> object(r,VALUE).put("rmType","CLUSTER")));
        check(bad.get("elements").isEmpty() && has(bad,"INVALID_EVENT_SCOPE"),"event must be an EVENT");
    }

    private static void lexical(byte[] q, byte[] wt) {
        var identical = edit(q,r -> {
            object(r,ITEM).put("text","Equipment checked");
            object(r,ITEM).remove("code");
        });
        var twins = build(identical,edit(wt,r -> object(r,ENTRY + "/children/1").put("name","Equipment checked")));
        var question = twins.at(QUESTION);
        var first = twins.at(ELEMENT);
        var second = twins.at("/elements/1");
        check(lexicalScore(question,first,null) == 100 && lexicalScore(question,second,null) == 100
                && !first.get("target").equals(second.get("target")),"same caption preserves both identities");
        check(blocked(twins,CODING) && blockers(question,second).valueStream()
                .anyMatch(n -> n.asText().equals("DATATYPE_MISMATCH")),"no caption override");
        var translated = edit(q,r -> object(r,ITEM).put("text","E\u0301QUIPEMENT vérifié!"));
        var localized = edit(wt,r -> {
            array(r,"/languages").add("fr");
            object(r,VALUE).putObject("localizedNames").put("fr","Équipement vérifié");
            object(r,ENTRY + "/children/1").putObject("localizedDescriptions").put("fr","Équipement vérifié");
        });
        var index = build(translated,localized);
        var label = index.at(QUESTION);
        check(lexicalScore(label,index.at(ELEMENT),null) == 100,"Unicode NFC and translated label");
        check(lexicalScore(label,index.at("/elements/1"),null) == 75,"weighted description");
        var withTranslation = edit(q,r -> {
            var translation = object(r,ITEM).putObject("_text").putArray("extension").addObject()
                    .put("url","http://hl7.org/fhir/StructureDefinition/translation").putArray("extension");
            translation.addObject().put("url","lang").put("valueCode","fr");
            translation.addObject().put("url","content").put("valueString","Équipement vérifié");
        });
        var evidence = build(withTranslation,localized);
        check(lexicalScore(evidence.at(QUESTION),evidence.at(ELEMENT),null) == 100
                && blocked(evidence,"UNSUPPORTED_SOURCE_CONTEXT") && has(evidence,"Q_TRANSLATION_NOT_IN_OPT"),
                "translation available for search despite the M3 exclusion");
        var aliases = JsonNodeFactory.instance.arrayNode().add("vérifié équipement équipement");
        check(lexicalScore(label,first,null) == 0 && lexicalScore(label,first,aliases) == 100,
                "explicit alias as distinct tokens");
        check(lexicalScore(label,first,null) == 0,"aliases are local");
        var missing = build(edit(q,r -> object(r,ITEM).remove("text")),wt);
        check(has(missing,"Q_MISSING_LABEL") && lexicalScore(missing.at(QUESTION),first,
                aliases.add("Unlabelled item")) == 0,"never score a generated placeholder");
        reject(() -> lexicalScore(label,first,aliases.deepCopy().add(5)));
        reject(() -> lexicalScore(label,first,aliases.deepCopy().add("x".repeat(257))));
        while (aliases.size() < 17) aliases.add("alias");
        reject(() -> lexicalScore(label,first,aliases));
        var forged = question.deepCopy();
        array(forged,"/blockers").add("arbitrary");
        reject(() -> blockers(forged,first));
    }

    private static void invalid(byte[] q, byte[] wt) {
        reject(() -> build(null,wt));
        reject(() -> build(new byte[256 * 1024 + 1],wt));
        reject(() -> build(q,new byte[256 * 1024 + 1]));
        reject(() -> build(edit(q,r -> r.put("resourceType","QuestionnaireResponse")),wt));
        reject(() -> build(edit(q,r -> object(r,ITEM).put("linkId","remarks")),wt));
        reject(() -> build(q,edit(wt,r -> r.put("version","2.4"))));
        reject(() -> build(q,edit(wt,r -> object(r,VALUE).put("aqlPath","/unrelated"))));
        reject(() -> build(q,edit(wt,r -> object(r,VALUE).put("min",-1))));
    }

    private static boolean blocked(JsonNode index, String code) {
        return blockers(index.at(QUESTION),index.at(ELEMENT)).valueStream().anyMatch(n -> code.equals(n.asText()));
    }
    private static boolean has(JsonNode index, String code) {
        return index.get("losses").valueStream().anyMatch(row -> code.equals(row.path("code").textValue()));
    }
    private static byte[] edit(byte[] bytes, Consumer<ObjectNode> edit) {
        var root = (ObjectNode)JsonIO.parseDefinition(bytes);
        edit.accept(root);
        return compact(root);
    }
    private static ObjectNode object(JsonNode node, String path) { return (ObjectNode)node.requiredAt(path); }
    private static ArrayNode array(JsonNode node, String path) { return (ArrayNode)node.requiredAt(path); }
    private static byte[] read(String path) throws Exception { return JsonIO.read(Path.of(path)); }
    private static void reject(Runnable run) {
        try { run.run(); }
        catch (IllegalArgumentException ex) { checks++; return; }
        throw new AssertionError("expected rejection");
    }
    private static void check(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
        checks++;
    }
}
