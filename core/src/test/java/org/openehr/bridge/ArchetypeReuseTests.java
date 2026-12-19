package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.function.Consumer;

import static org.openehr.bridge.Conversions.compact;

/** Only the in-memory synthetic equipment test gets a mock review. No clinical rule is approved here. */
public final class ArchetypeReuseTests {
    private static final String DEMO = "0eb380b71595b397fe27d797b512778302c438e2721bd29f9fab356ce2cc1601";
    private static final String MOCK = "75f1cee3a3f19074708ec485473e6bae708b54503c02635aff5133e3ca763c6b";
    private static final String TEMPERATURE = "b4671f642149cfe3fccf85ffbb31223a7a7b3585d44fd52024c0c29928f63bb5";
    private static final String DIR = "mappings/openehr/reuse-";
    private static final String FLAG = "/item/0/item/0";
    private static final String VALUE = "/tree/children/0/children/0";
    private static int checks;

    public static void main(String[] args) throws Exception {
        byte[] q = read(DIR + "demo-questionnaire.json");
        byte[] wt = read("examples/poc/template.json");
        byte[] proposal = read(DIR + "demo.json");
        var candidates = ArchetypeReuse.plan(q, wt, proposal, DEMO);
        proposed(candidates, 2);
        check(candidates.at("/candidates/0/source/linkId").asText().equals("inspected"), "independent link");
        var rules = (ObjectNode) JsonIO.parse(proposal);
        rules.put("version","0.1.1");
        for (var rule : rules.get("rules")) {
            object(rule,"/approval").put("status","approved").put("scope","review-only")
                    .put("reviewer","synthetic-test-actor").put("reviewedAt","2024-02-29")
                    .put("rationale","Exercise the local reference gate only.").put("evidence","synthetic-test-fixture");
        }
        byte[] mock = compact(rules);
        var result = ArchetypeReuse.plan(q, wt, mock, MOCK);
        check(result.path("status").asText().equals("review") && result.get("matches").size() == 2
                && result.get("candidates").isEmpty(), "all mock rules selected together");
        check(Arrays.equals(compact(result),compact(ArchetypeReuse.plan(q, wt, mock, MOCK))), "determinism");
        check(result.at("/manifest/items").size() == 3 && result.at("/manifest/source").equals(rules.get("source"))
                && result.at("/manifest/target").equals(rules.get("target"))
                && result.at("/manifest/mapping/sha256").asText().equals(MOCK), "manifest");
        check(result.at("/coverage/semantic/status").asText().equals("not-assessed")
                && result.get("clinicalApproval").asText().equals("not-assessed")
                && result.get("conformanceClaims").isEmpty() && result.at("/validation/status").asText().equals("not-run")
                && !result.get("unresolved").isEmpty() && hasLoss(result,"WEB_TEMPLATE_RM_INCOMPLETE")
                && hasLoss(result,"TERMINOLOGY_UNVERIFIED"), "clinical obligations remain");
        check(!result.has("opt") && !result.has("canonical") && !result.has("questionnaire")
                && !result.toString().contains("equipment been checked")
                && !result.toString().contains("synthetic-test-actor"), "no reconstructed sources or review text");
        for (var ref : result.get("matches")) {
            var item = JsonIO.parse(q).requiredAt(ref.at("/source/pointer").asText());
            var node = JsonIO.parseWebTemplate(wt).requiredAt(ref.at("/target/pointer").asText());
            check(item.get("linkId").equals(ref.at("/source/linkId")) && item.at("/code/0").equals(ref.at("/source/code"))
                    && node.get("nodeId").equals(ref.at("/target/nodeId"))
                    && node.get("aqlPath").equals(ref.at("/target/path"))
                    && node.get("rmType").equals(ref.at("/target/rmClass"))
                    && ref.at("/target/archetypeId").equals(JsonIO.parseWebTemplate(wt).at("/tree/children/0/nodeId")),
                    "independent pointer and scope");
        }
        blocked(ArchetypeReuse.plan(q,wt,mock,null),"UNTRUSTED_MAPPING");
        blocked(ArchetypeReuse.plan(q,wt,mock,DEMO),"UNTRUSTED_MAPPING");
        blocked(ArchetypeReuse.plan(q,wt,compact(rules.deepCopy().put("version","0.1.2")),MOCK),"UNTRUSTED_MAPPING");
        blocked(ArchetypeReuse.plan(compact(JsonIO.parse(q)),wt,mock,MOCK),"SOURCE_LOCK_MISMATCH");
        blocked(ArchetypeReuse.plan(q,compact(JsonIO.parseWebTemplate(wt)),mock,MOCK),"TARGET_LOCK_MISMATCH");

        negativeRules(q,wt,rules);
        negativeInputs(q,wt,rules);

        var temperature = read(DIR + "temperature.json");
        var independent = read(DIR + "temperature-questionnaire.json");
        check(Bridge.sha256(temperature).equals(TEMPERATURE)
                && Bridge.sha256(independent).equals(JsonIO.parse(temperature).at("/source/sha256").textValue())
                && Bridge.sha256(compact(FhirR4Importer.importQuestionnaire(independent).model()))
                    .equals(JsonIO.parse(temperature).at("/source/modelSha256").textValue()), "SDK proposal lock");
        if (args.length == 1) {
            var sdk = ArchetypeReuse.plan(independent,read(args[0]),temperature,TEMPERATURE);
            proposed(sdk,1);
            check(sdk.at("/candidates/0/target/groups").size() == 2
                    && sdk.at("/candidates/0/target/nodeId").asText().equals("at0004")
                    && hasLoss(sdk,"WT_CONTEXT_REQUIRED") && hasLoss(sdk,"QUANTITY_DOMAIN_UNVERIFIED")
                    && hasLoss(sdk,"WT_TERMINOLOGY_UNMAPPED"), "independent temperature scope");
        }
        System.out.println("Java archetype reuse checks passed: " + checks);
    }

    private static void negativeRules(byte[] q, byte[] wt, ObjectNode rules) {
        mutate(q,wt,rules,r -> r.put("schemaVersion","0.2.0"),"INVALID_MAPPING");
        mutate(q,wt,rules,r -> r.put("trustedSha256",MOCK),"INVALID_MAPPING");
        mutate(q,wt,rules,r -> r.put("intent","clinical-storage"),"INVALID_MAPPING");
        mutate(q,wt,rules,r -> object(r,"/rules/0/approval").remove("evidence"),"INVALID_REVIEW");
        mutate(q,wt,rules,r -> object(r,"/rules/0/approval").put("rationale","\u00a0\u200b\u3000"),"INVALID_REVIEW");
        mutate(q,wt,rules,r -> object(r,"/rules/0/approval").put("reviewedAt","2025-02-29"),"INVALID_REVIEW");
        mutate(q,wt,rules,r -> object(r,"/rules/1/approval").put("scope","clinical"),"INVALID_REVIEW");
        mutate(q,wt,rules,r -> object(r,"/rules/1").put("id","check"),"RULE_CONFLICT");
        mutate(q,wt,rules,r -> object(r,"/rules/1").set("source",r.at("/rules/0/source")),"RULE_CONFLICT");
        mutate(q,wt,rules,r -> object(r,"/rules/1").set("target",r.at("/rules/0/target")),"RULE_CONFLICT");
        mutate(q,wt,rules,r -> ((ArrayNode)r.get("rules")).remove(1),"INCOMPLETE_SOURCE_SCOPE");
        for (String key : new String[]{"url","version","fhirVersion","sha256","modelSha256"})
            mutate(q,wt,rules,r -> object(r,"/source").put(key,"other"),"SOURCE_LOCK_MISMATCH");
        for (String key : new String[]{"templateId","compositionArchetypeId","webTemplateVersion","sha256","modelSha256"})
            mutate(q,wt,rules,r -> object(r,"/target").put(key,"other"),"TARGET_LOCK_MISMATCH");
        for (String key : new String[]{"system","version","code"})
            mutate(q,wt,rules,r -> object(r,"/rules/0/source/code").put(key,"other"),"SOURCE_SELECTOR_MISMATCH");
        for (String key : new String[]{"questionnaireSha256","type","required","repeats","groups"})
            mutate(q,wt,rules,r -> object(r,"/rules/0/source").remove(key),"SOURCE_SELECTOR_MISMATCH");
        for (String key : new String[]{"nodeId","archetypeId","rmClass","occurrences","groups"})
            mutate(q,wt,rules,r -> object(r,"/rules/0/target").remove(key),"TARGET_SELECTOR_MISMATCH");
        mutate(q,wt,rules,r -> object(r,"/rules/0/target").put("path","/items[at0002]/value"),"TARGET_UNAVAILABLE");
    }

    private static void negativeInputs(byte[] q, byte[] wt, ObjectNode rules) {
        // Refresh both digests to exercise independent checks beyond the input byte locks.
        changedSource(q,wt,rules,r -> object(r,FLAG).remove("code"),"AMBIGUOUS_OR_INCOMPLETE_CODE");
        changedSource(q,wt,rules,r -> object(r,FLAG + "/code/0").remove("version"),"AMBIGUOUS_OR_INCOMPLETE_CODE");
        changedSource(q,wt,rules,r -> ((ArrayNode)r.at(FLAG + "/code")).add(r.at(FLAG + "/code/0")),
                "Q_DUPLICATE_CODING");
        changedSource(q,wt,rules,r -> ((ArrayNode)r.at(FLAG + "/code")).add(
                object(r, FLAG + "/code/0").deepCopy().put("code", "other")), "AMBIGUOUS_OR_INCOMPLETE_CODE");
        changedSource(q,wt,rules,r -> object(r,FLAG).put("prefix","Before cleaning"),"UNACCOUNTED_ITEM_PREFIX");
        changedSource(q,wt,rules,r -> object(r,"/item/0").put("prefix","1"),"UNACCOUNTED_ITEM_PREFIX");
        changedSource(q,wt,rules,r -> object(r,FLAG + "/code/0").put("display","After cleaning"),
                "UNACCOUNTED_CODING_DISPLAY");
        changedSource(q,wt,rules,r -> object(r,FLAG).put("type","integer"),"DATATYPE_MISMATCH");
        changedSource(q,wt,rules,r -> object(r,FLAG).put("required",false),"OCCURRENCE_MISMATCH");
        changedSource(q,wt,rules,r -> object(r,"/item/0").put("repeats",true),"OCCURRENCE_MISMATCH");
        changedSource(q,wt,rules,r -> object(r,"/item/0").put("linkId","other"),"SOURCE_SELECTOR_MISMATCH");
        changedSource(q,wt,rules,r -> object(r,FLAG).put("readOnly",true),"UNSUPPORTED_SOURCE_CONTEXT");
        changedSource(q,wt,rules,r -> object(r,"/item/0").putArray("modifierExtension").addObject()
                .put("url","https://example.org/synthetic").put("valueBoolean",true),"UNSUPPORTED_SOURCE_CONTEXT");
        changedSource(q,wt,rules,r -> r.remove("version"),"UNSCOPED_SOURCE");
        changedSource(q,wt,rules,r -> {
            var other = object(r,"/item/0").deepCopy().put("linkId","other");
            ((ArrayNode)other.get("item")).remove(0);
            ((ArrayNode)r.at("/item/0/item")).remove(1);
            ((ArrayNode)r.get("item")).add(other);
        }, "GROUP_CONFLICT");

        changedTarget(q,wt,rules,r -> object(r,VALUE).put("max",2),"OCCURRENCE_MISMATCH");
        changedTarget(q,wt,rules,r -> object(r,"/tree/children/0").put("inContext",true),"TARGET_UNAVAILABLE");
        changedTarget(q,wt,rules,r -> object(r,VALUE).putArray("dependsOn").add("note"),"TARGET_UNAVAILABLE");
        changedTarget(q,wt,rules,r -> object(r,VALUE).put("aqlPath",
                r.at(VALUE + "/aqlPath").asText().replace("/data[","/protocol[")), "INVALID_VALUE_SCOPE");
    }

    private static void changedSource(byte[] q, byte[] wt, ObjectNode rules, Consumer<ObjectNode> change, String error) {
        var raw = (ObjectNode)JsonIO.parse(q);
        change.accept(raw);
        byte[] changed = compact(raw);
        mutate(changed,wt,rules,r -> {
            object(r,"/source").put("sha256",Bridge.sha256(changed))
                    .put("modelSha256",Bridge.sha256(compact(FhirR4Importer.importQuestionnaire(changed).model())));
            for (var rule : r.get("rules")) object(rule,"/source").put("questionnaireSha256",Bridge.sha256(changed));
        },error);
    }

    private static void changedTarget(byte[] q, byte[] wt, ObjectNode rules, Consumer<ObjectNode> change, String error) {
        var raw = (ObjectNode)JsonIO.parseWebTemplate(wt);
        change.accept(raw);
        byte[] changed = compact(raw);
        mutate(q,changed,rules,r -> {
            object(r,"/target").put("sha256",Bridge.sha256(changed))
                    .put("modelSha256",Bridge.sha256(compact(WebTemplateImporter.importTemplate(changed).model())));
            object(r,"/rules/0/target").set("path",raw.at(VALUE + "/aqlPath"));
        },error);
    }

    private static void mutate(byte[] q, byte[] wt, ObjectNode rules, Consumer<ObjectNode> edit, String code) {
        var changed = rules.deepCopy();
        edit.accept(changed);
        byte[] mapping = compact(changed);
        // Even with an independently matching digest, a malformed rule or wrong scope must fail.
        blocked(ArchetypeReuse.plan(q,wt,mapping,Bridge.sha256(mapping)),code);
    }

    private static void proposed(JsonNode plan, int count) {
        check(plan.get("status").asText().equals("blocked") && plan.get("matches").isEmpty()
                && plan.get("candidates").size() == count && hasLoss(plan,"REVIEW_REQUIRED"), "proposals only");
    }
    private static void blocked(JsonNode plan, String code) {
        check(plan.get("status").asText().equals("blocked") && plan.get("matches").isEmpty()
                && plan.get("candidates").isEmpty() && hasLoss(plan,code),code);
    }
    private static boolean hasLoss(JsonNode plan, String code) {
        return plan.get("losses").valueStream().anyMatch(loss -> loss.path("code").asText().equals(code));
    }
    private static byte[] read(String path) throws Exception { return JsonIO.read(Path.of(path)); }
    private static ObjectNode object(JsonNode node, String path) { return (ObjectNode)node.requiredAt(path); }
    private static void check(boolean condition, String label) {
        if (!condition) throw new AssertionError(label);
        checks++;
    }
}
