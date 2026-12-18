package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.Set;
import java.util.function.Consumer;

import static java.nio.charset.StandardCharsets.UTF_8;
import static org.openehr.bridge.Conversions.compact;

public final class SemanticTerminologyTests {
    private static final String GROUP = "/group/0";
    private static final String ELEMENT = GROUP + "/element/0";
    private static final String TARGET = ELEMENT + "/target/0";
    private static final String SYSTEM = "https://example.org/bridge/CodeSystem/equipment";
    private static int checks;
    private static ObjectNode fixture, source, target;

    public static void main(String[] args) throws Exception {
        byte[] bytes = JsonIO.read(Path.of("examples/semantic/concept-map.json"));
        fixture = (ObjectNode) JsonIO.parse(bytes);
        var questionnaire = JsonIO.parse(JsonIO.read(Path.of("mappings/openehr/reuse-demo-questionnaire.json")));
        source = object(questionnaire,"/item/0/item/0/code/0");
        target = JsonIO.MAPPER.createObjectNode().put("system",SYSTEM).put("version","1.0.0").put("code","inspected");
        var map = SemanticTerminology.parse(bytes);
        var first = expect(map,source,target,"equivalent");
        var second = expect(map,questionnaire.at("/item/0/item/1/code/0"),target.deepCopy().put("code","comment"),
                "equivalent");
        check(first.path("source").equals(source) && first.path("target").equals(target)
                && first.path("equivalence").asText().equals("equivalent"),"scoped codes and R4 equivalence");
        var origin = first.get("provenance");
        check(origin.path("url").equals(fixture.get("url")) && origin.path("version").equals(fixture.get("version"))
                && origin.path("status").asText().equals("draft") && origin.path("experimental").asBoolean()
                && origin.path("fhirVersion").asText().equals("4.0.1")
                && origin.path("sha256").asText().equals(Bridge.sha256(bytes)),"exact map bytes and metadata");
        check(origin.path("pointer").asText().equals(TARGET)
                && fixture.at(second.at("/provenance/pointer").asText()).path("code").asText().equals("comment"),
                "review pointers");
        byte[] expected = compact(first);
        Arrays.fill(bytes,(byte)0);
        ((ObjectNode) origin).removeAll();
        check(Arrays.equals(expected,compact(map.evidence(source,target))),"immutable replay after caller mutation");
        identityAndScope(map);
        assertions();
        ambiguous();
        invalid();
        limits();
        System.out.println("Java semantic terminology checks passed: " + checks);
    }

    private static void identityAndScope(SemanticTerminology map) {
        var none = SemanticTerminology.parse(null);
        check(SemanticTerminology.validCoding(source) && SemanticTerminology.validCoding(target)
                && !SemanticTerminology.validCoding(null), "catalogue coding boundary");
        expect(none,source,target,"unresolved");
        expect(none,source,source.deepCopy().put("display","Different label"),"identity");
        expect(none,source,source.deepCopy().put("version","v2"),"unresolved");
        expect(none,source,source.deepCopy().put("code","AT0002"),"unresolved");
        expect(none,source,source.deepCopy().put("system",SYSTEM),"unresolved");
        expect(map,source,source,"identity");
        expect(map,target,source,"unresolved");
        expect(map,source,target.deepCopy().put("code","comment"),"unresolved");
        expect(map,source,target.deepCopy().put("version","1.0.1"),"unresolved");
        var stale = change(m -> object(m,GROUP).put("sourceVersion","v2"));
        check(expect(stale,source,target,"unresolved").path("reason").asText().equals("VERSION_MISMATCH"),
                "version diagnostic without selecting a stale row");
        expect(change(m -> object(m,GROUP).put("targetVersion","1.1.0")),source,target,"unresolved");
        expect(map,null,target,"unresolved");
        expect(map,source,null,"unresolved");
        expect(map,source,source.path("absent"),"unresolved");
        expect(map,JsonIO.MAPPER.nullNode(),target,"unresolved");
        for (var key : new String[]{"system","version","code"}) {
            var incomplete = source.deepCopy();
            incomplete.remove(key);
            expect(none,incomplete,incomplete,"unresolved");
        }
        for (var bad : new ObjectNode[]{source.deepCopy().put("extra",true),source.deepCopy().put("version",1),
                source.deepCopy().put("code","at0002 "),source.deepCopy().put("system","relative")}) {
            check(!SemanticTerminology.validCoding(bad),"invalid catalogue coding");
            expect(none,bad,bad,"unresolved");
        }
        var labels = change(m -> {
            object(m,ELEMENT).put("display","Never echoed");
            object(m,TARGET).put("display","Never echoed").put("comment","Never echoed");
        });
        var labelled = source.deepCopy().put("display","Never echoed");
        check(!expect(labels,labelled,target,"equivalent").toString().contains("Never echoed"),"ignore labels");
        expect(labels,labelled,target.deepCopy().put("display","Never echoed").put("code","other"),"unresolved");
    }

    private static void assertions() {
        var versioned = change(m -> {
            m.put("status","active");
            object(m,GROUP).put("target",source.path("system").asText()).put("targetVersion","v2");
            object(m,TARGET).put("code",source.path("code").asText());
        });
        expect(versioned,source,source.deepCopy().put("version","v2"),"equivalent");
        for (String relation : new String[]{"equal","wider","subsumes","narrower","specializes","relatedto",
                "inexact","disjoint","unmatched"}) {
            var map = change(m -> {
                var t = object(m,TARGET).put("equivalence",relation);
                if (relation.equals("unmatched")) t.remove("code");
                if (relation.equals("inexact") || relation.equals("narrower")) t.put("comment","Test difference");
            });
            String kind = switch (relation) {
                case "equal" -> "equivalent";
                case "unmatched","disjoint" -> "conflict";
                default -> "related";
            };
            check(expect(map,source,target,kind).path("equivalence").asText().equals(relation),"relation retained");
        }
        for (String key : new String[]{"dependsOn","product"}) {
            var map = change(m -> object(m,TARGET).putArray(key).addObject()
                    .put("property","urn:test:property").put("value","other detail"));
            var result = expect(map,source,target,"unresolved");
            check(result.path(key).asBoolean() && !result.toString().contains("other detail"),"context unverified");
        }
        expect(change(m -> object(m,ELEMENT).remove("target")),source,target,"unresolved");
        for (String relation : new String[]{"disjoint","unmatched","other"}) {
            var map = change(m -> {
                object(m,GROUP).put("target",source.get("system").asText()).put("targetVersion","v1");
                var t = object(m,TARGET);
                if (relation.equals("unmatched")) t.put("equivalence",relation).remove("code");
                if (relation.equals("disjoint")) t.put("equivalence",relation).put("code","at0002");
            });
            expect(map,source,source,"conflict");
        }
    }

    private static void ambiguous() {
        var split = change(m -> array(m,ELEMENT + "/target").add(object(m,TARGET).deepCopy().put("code","other")));
        var result = expect(split,source,target,"ambiguous");
        check(result.at("/alternatives/1/pointer").asText().equals(ELEMENT + "/target/1")
                && result.at("/alternatives/0/mappedCode").asText().equals("inspected")
                && !result.has("equivalence"),"no preferred row");
        expect(split,source,target.deepCopy().put("code","other"),"ambiguous");
        expect(change(m -> array(m,GROUP + "/element").add(m.at(ELEMENT))),source,target,"ambiguous");
        expect(change(m -> array(m,"/group").add(m.at(GROUP))),source,target,"ambiguous");
        expect(change(m -> array(m,"/group").add(object(m,GROUP).deepCopy().put("sourceVersion","v2"))),
                source,target,"equivalent");
        expect(change(m -> array(m,ELEMENT + "/target").addObject().put("equivalence","unmatched")),
                source,target,"conflict");
        expect(change(m -> {
            var copy = object(m,GROUP).deepCopy();
            object(copy,"/element/0/target/0").put("equivalence","disjoint");
            array(m,"/group").add(copy);
        }),source,target,"conflict");
    }

    private static void invalid() {
        refuse(m -> m.put("resourceType","Questionnaire"));
        refuse(m -> m.put("url","file:///private"));
        refuse(m -> m.put("url","https://user:secret@example.org"));
        refuse(m -> m.put("url","https://invalid address"));
        refuse(m -> m.put("version","*"));
        refuse(m -> m.put("experimental","true"));
        refuse(m -> m.put("status","retired"));
        refuse(m -> m.put("status","unknown"));
        refuse(m -> m.put("approved",true));
        refuse(m -> m.put("sourceCanonical","urn:test:context"));
        refuse(m -> m.putArray("modifierExtension").addObject().put("url","https://example.org"));
        refuse(m -> m.putArray("group"));
        for (String key : new String[]{"source","target","sourceVersion","targetVersion","element"})
            refuse(m -> object(m,GROUP).remove(key));
        refuse(m -> object(m,GROUP).putObject("unmapped").put("mode","other-map").put("url","http://127.0.0.1"));
        refuse(m -> object(m,GROUP).put("source","relative"));
        refuse(m -> object(m,ELEMENT).put("code","at\u200b0002"));
        refuse(m -> object(m,ELEMENT).put("code","at0002\uffff"));
        refuse(m -> object(m,ELEMENT).putArray("target"));
        refuse(m -> object(m,TARGET).put("equivalence","related-to"));
        refuse(m -> object(m,TARGET).remove("equivalence"));
        refuse(m -> object(m,TARGET).put("relationship","equivalent"));
        refuse(m -> object(m,TARGET).putObject("_code"));
        refuse(m -> object(m,TARGET).remove("code"));
        refuse(m -> object(m,TARGET).put("code",42));
        refuse(m -> object(m,TARGET).put("code","a  b"));
        refuse(m -> object(m,TARGET).put("equivalence","unmatched"));
        refuse(m -> object(m,TARGET).put("equivalence","narrower"));
        refuse(m -> object(m,TARGET).put("equivalence","inexact").put("comment","  "));
        refuse(m -> object(m,TARGET).putArray("dependsOn").addObject().put("property","urn:test:property"));
        refuse(m -> object(m,TARGET).putArray("product").addObject().put("value","a"));
        refuse(m -> object(m,TARGET).putArray("dependsOn").addObject()
                .put("property","urn:test:property").put("value","a").put("unknown",true));
        refuse(("{\"status\":\"active\"," + fixture.toString().substring(1)).getBytes(UTF_8));
        refuse((fixture + "{}").getBytes(UTF_8));
        refuse(new byte[]{(byte)0xc0,(byte)0x80});
        refuse(("[".repeat(49) + "]".repeat(49)).getBytes(UTF_8));
    }

    private static void limits() {
        refuse(new byte[256 * 1024 + 1]);
        refuse(m -> object(m,TARGET).put("code","a".repeat(257)));
        refuse(m -> object(m,TARGET).put("display","a".repeat(2049)));
        refuse(m -> object(m,GROUP).put("targetVersion","v".repeat(97)));
        var m = fixture.deepCopy();
        var targets = array(m,ELEMENT + "/target");
        while (targets.size() < 16) targets.add(m.at(TARGET));
        expect(SemanticTerminology.parse(compact(m)),source,target,"ambiguous");
        targets.add(m.at(TARGET));
        refuse(compact(m));
        m = fixture.deepCopy();
        var groups = array(m,"/group");
        while (groups.size() < 32) groups.add(object(m,GROUP).deepCopy().put("sourceVersion","x" + groups.size()));
        expect(SemanticTerminology.parse(compact(m)),source,target,"equivalent");
        groups.add(m.at(GROUP));
        refuse(compact(m));
        m = fixture.deepCopy();
        var elements = array(m,GROUP + "/element");
        while (elements.size() < 256) elements.addObject().put("code","test" + elements.size());
        expect(SemanticTerminology.parse(compact(m)),source,target,"equivalent");
        groups = array(m,"/group");
        groups.add(fixture.at(GROUP));
        refuse(compact(m));
    }

    private static ObjectNode expect(SemanticTerminology map, JsonNode from, JsonNode to, String kind) {
        var result = map.evidence(from,to);
        check(result.path("kind").asText().equals(kind) && result.path("direction").asText().equals("source-to-target")
                && result.path("trust").asText().equals("untrusted") && !result.path("reason").asText().isBlank()
                && !result.has("approved"),kind);
        return result;
    }

    private static ObjectNode object(JsonNode node, String path) { return (ObjectNode) node.requiredAt(path); }
    private static ArrayNode array(JsonNode node, String path) { return (ArrayNode) node.requiredAt(path); }
    private static byte[] editedBytes(Consumer<ObjectNode> change) {
        var m = fixture.deepCopy();
        change.accept(m);
        return compact(m);
    }
    private static SemanticTerminology change(Consumer<ObjectNode> edit) {
        return SemanticTerminology.parse(editedBytes(edit));
    }
    private static void refuse(Consumer<ObjectNode> edit) { refuse(editedBytes(edit)); }
    private static void refuse(byte[] bytes) {
        try {
            SemanticTerminology.parse(bytes);
            throw new AssertionError("accepted invalid map");
        } catch (IllegalArgumentException ex) {
            check(Set.of("invalid-concept-map","concept-map-limit","invalid-json").contains(ex.getMessage())
                    && ex.getCause() == null,"sanitized rejection");
        }
    }
    private static void check(boolean ok, String label) {
        if (!ok) throw new AssertionError(label);
        checks++;
    }
}
