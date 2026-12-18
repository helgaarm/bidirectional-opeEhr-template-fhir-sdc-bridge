package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.nio.file.Path;
import java.util.List;

import static java.nio.charset.StandardCharsets.UTF_8;

/** Synthetic XML syntax and identity controls. The caller separately tests marker semantics. */
public final class AbsenceTreeTests {
    private static int checks;

    private static void check(boolean ok) {
        if (!ok) throw new AssertionError("ITEM_TREE check " + (checks + 1));
        checks++;
    }

    private static void refused(Runnable call) {
        try {
            call.run();
        } catch (IllegalArgumentException error) {
            check("ABSENCE_TREE_UNSUPPORTED".equals(error.getMessage()));
            return;
        }
        throw new AssertionError("Expected ITEM_TREE refusal at " + (checks + 1));
    }

    private static String key(JsonNode facts, int index) {
        return facts.get("nodes").get(index).get("key").textValue();
    }

    private static ObjectNode at(JsonNode doc, String path) { return (ObjectNode) doc.requiredAt(path); }

    public static void main(String[] args) throws Exception {
        independent();
        // A variation with the details collection present for each relative needs no technical markers.
        var model = (ObjectNode) JsonIO.parse(JsonIO.read(Path.of("examples/clinical-models/family-history.json")));
        at(model, "/clinical/2/collection").put("required", true);
        at(model, "/clinical/2").put("label", "A & <B> 🧪");
        var xml = ScopedOpt.write(model, Authoring.digest(Authoring.clinicalPart(model)));
        var facts = ScopedOpt.read(xml.getBytes(UTF_8));
        var rows = JsonIO.MAPPER.createArrayNode();
        var children = rows.addObject().put("key", key(facts, 0)).putArray("children");
        children.addObject().put("key", key(facts, 1)).put("answer", false);
        for (var answer : List.of(true, false)) {
            var relative = children.addObject().put("key", key(facts, 2)).putArray("children");
            relative.addObject().put("key", key(facts, 3)).put("answer", answer);
        }
        var bytes = AbsenceTree.write(facts, rows);
        check(rows.equals(AbsenceTree.read(bytes, facts)));
        String instance = new String(bytes, UTF_8);
        check(instance.contains("A &amp; &lt;B&gt;") && !instance.contains("COMPOSITION"));
        check(instance.indexOf("at0004") != instance.lastIndexOf("at0004"));
        check(instance.equals(new String(AbsenceTree.write(facts, rows), UTF_8)));
        invalidRows(facts, rows);
        invalidXml(facts, instance);
        System.out.println(checks + " ITEM_TREE checks passed.");
    }

    private static void independent() throws Exception {
        var facts = ScopedOpt.read(JsonIO.read(Path.of("examples/scoped-inputs/independent.opt")));
        String input = """
                <items xmlns="http://schemas.openehr.org/v1" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
                       archetype_node_id="at0001" xsi:type="ITEM_TREE">
                  <name><value>Data</value></name>
                  <items xsi:type="ELEMENT" archetype_node_id="at0042">
                    <name><value>Walked outdoors</value></name>
                    <value xsi:type="DV_BOOLEAN"><value>false</value></value>
                  </items>
                </items>
                """;
        var rows = AbsenceTree.read(input.getBytes(UTF_8), facts);
        check(rows.size() == 1 && rows.get(0).size() == 2);
        check(rows.at("/0/key").textValue().equals(key(facts, 0)));
        check(rows.at("/0/answer").isBoolean() && !rows.at("/0/answer").booleanValue());
        var changed = AbsenceTree.read(input.replace("false", "true").getBytes(UTF_8), facts);
        check(changed.at("/0/answer").booleanValue());
        check(AbsenceTree.read(AbsenceTree.write(facts, changed), facts).equals(changed));
        var other = facts.deepCopy();
        at(other, "/nodes/0").put("valueType", "text");
        refused(() -> AbsenceTree.read(input.getBytes(UTF_8), other));
        refused(() -> AbsenceTree.write(other, rows));
        var large = JsonIO.MAPPER.createArrayNode();
        for (int i = 0; i < 600; i++) large.add(rows.get(0));
        refused(() -> AbsenceTree.write(facts, large));
    }

    private static void invalidRows(ObjectNode facts, ArrayNode rows) {
        String personal = "/0/children/0";
        String relative = "/0/children/1";
        refused(() -> AbsenceTree.write(facts, rows.get(0)));
        refused(() -> AbsenceTree.write(facts, rows.at("/0/children")));
        refused(() -> AbsenceTree.write(facts, null));
        var answer = rows.deepCopy();
        var field = at(answer, personal);
        field.put("key", key(facts, 3)); // Same label and type, different parent.
        refused(() -> AbsenceTree.write(facts, answer));
        field.put("key", "/items[at0003]/value");
        refused(() -> AbsenceTree.write(facts, answer));
        field.put("key", key(facts, 1)).put("answer", "false");
        refused(() -> AbsenceTree.write(facts, answer));
        field.put("answer", 0);
        refused(() -> AbsenceTree.write(facts, answer));
        field.putNull("answer");
        refused(() -> AbsenceTree.write(facts, answer));
        field.remove("answer");
        refused(() -> AbsenceTree.write(facts, answer));
        field.put("answer", false).put("extra", true);
        refused(() -> AbsenceTree.write(facts, answer));
        var grouped = rows.deepCopy();
        at(grouped, relative).putArray("children");
        refused(() -> AbsenceTree.write(facts, grouped));
        at(grouped, relative).remove("children");
        at(grouped, relative).put("answer", false);
        refused(() -> AbsenceTree.write(facts, grouped));
    }

    private static void reject(ObjectNode facts, String xml, String before, String after) {
        String changed = xml.replace(before, after);
        check(!changed.equals(xml));
        refused(() -> AbsenceTree.read(changed.getBytes(UTF_8), facts));
    }

    private static void invalidXml(ObjectNode facts, String xml) {
        refused(() -> AbsenceTree.read(null, facts));
        refused(() -> AbsenceTree.read(new byte[]{(byte) 0xff}, facts));
        refused(() -> AbsenceTree.read(new byte[65_537], facts));
        refused(() -> AbsenceTree.read((xml + "<!--hidden-->").getBytes(UTF_8), facts));
        reject(facts, xml, "UTF-8", "ISO-8859-1");
        reject(facts, xml, "version=\"1.0\"", "version=\"1.1\"");
        reject(facts, xml, "<items xmlns", "<!DOCTYPE items [<!ENTITY test SYSTEM \"urn:synthetic\">]><items xmlns");
        reject(facts, xml, "schemas.openehr.org", "schemas.invalid");
        reject(facts, xml, "XMLSchema-instance", "XMLSchema-forged");
        reject(facts, xml, "ITEM_TREE", "COMPOSITION");
        reject(facts, xml, "CLUSTER", "ELEMENT");
        reject(facts, xml, "DV_BOOLEAN", "DV_COUNT");
        reject(facts, xml, "at0001", "at0000");
        reject(facts, xml, "at0003", "at0005");
        reject(facts, xml, "at0005", "at0003");
        reject(facts, xml, "at0005", "at9999");
        reject(facts, xml, "Data", "Edited");
        reject(facts, xml, "Prior symptom", "Wrong");
        reject(facts, xml, "<name>", "<name extra=\"invalid\">");
        reject(facts, xml, "<name>", "<!--hidden--><name>");
        reject(facts, xml, "<name>", "<?hint test?><name>");
        reject(facts, xml, "<name>", "<uid/><name>");
        reject(facts, xml, "<name>", "extra<name>");
        reject(facts, xml, "false", "<![CDATA[false]]>");
        reject(facts, xml, "false", "0");
        reject(facts, xml, "false", "");
        reject(facts, xml, "false", "true</value><value>false");
        reject(facts, xml, "</items>", "<null_flavour/></items>");
        reject(facts, xml, "<value xsi:type=\"DV_BOOLEAN\"><value>false</value></value>", "");
        reject(facts, xml, "<name>", "<x>".repeat(40) + "</x>".repeat(40) + "<name>");
    }
}
