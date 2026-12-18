package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.nio.file.Path;
import java.util.List;
import java.util.function.Consumer;

/** Guard tests for the candidate writer. The external XSD and SDK checks run separately. */
public final class OptDraftTests {
    private static int checks;

    private static void check(boolean condition, String label) {
        if (!condition) throw new AssertionError(label);
        checks++;
    }

    private static ObjectNode at(JsonNode value, String pointer) {
        return (ObjectNode) value.requiredAt(pointer);
    }

    private static ObjectNode node(JsonNode model, String code) {
        for (var n : model.requiredAt("/clinical/nodes"))
            if (code.equals(n.path("nodeId").asText()) || code.equals(n.path("rmClass").asText()))
                return (ObjectNode) n;
        throw new AssertionError("missing fixture node");
    }

    private static String accepted(JsonNode model) {
        var result = OptDraftExporter.export(model);
        check(result.xml() != null && result.issues().isEmpty(), "valid draft");
        return result.xml();
    }

    private static void rejected(ObjectNode valid, String reason, Consumer<ObjectNode> mutation) {
        var changed = valid.deepCopy();
        mutation.accept(changed);
        var result = OptDraftExporter.export(changed);
        check(result.xml() == null && result.templateId() == null && result.issues().size() == 1, "no partial XML");
        var issue = result.issues().getFirst();
        check(reason.equals(issue.code()) && issue.required() && issue.document().equals("canonical")
                && !changed.at(issue.pointer()).isMissingNode(), reason);
    }

    public static void main(String[] args) throws Exception {
        byte[] source = JsonIO.read(Path.of("examples/reverse/inputs/medication-intake.json"));
        var model = at(ReverseConversions.convert(source, "extended", "2026-12-18"), "/canonical");
        String xml = accepted(model);
        check(xml.contains("<lifecycle_state>unmanaged</lifecycle_state>") &&
                xml.contains("<other_details id=\"status\">draft</other_details>") &&
                xml.contains("<other_details id=\"source_sha256\">" + Bridge.sha256(source) + "</other_details>"),
                "unmanaged draft with exact source digest");
        check(!xml.contains("term_bindings") && !xml.contains("https://example.org"), "no promoted source coding");

        // Discard form and preservation data, then permute storage order without changing sibling order.
        var isolated = model.deepCopy();
        at(isolated, "/form").putArray("items");
        for (String field : List.of("bindings", "constructs", "expressions")) isolated.putArray(field);
        var nodes = (ArrayNode) isolated.requiredAt("/clinical/nodes");
        var shuffled = at(isolated, "/clinical").putArray("nodes");
        for (int i = nodes.size() - 1; i >= 0; i--) shuffled.add(nodes.get(i));
        check(xml.equals(accepted(isolated)), "clinical projection independent of source and array order");

        var repeated = model.deepCopy();
        for (String code : List.of("at0005", "at0006"))
            at(node(repeated, code), "/labels/0").put("text", "Same label");
        String terms = accepted(repeated);
        for (String code : List.of("at0005", "at0006"))
            check(terms.contains("<term_definitions code=\"" + code + "\"><items id=\"text\">Same label</items>"),
                    "equal labels retain distinct local codes");

        var escaped = model.deepCopy();
        at(node(escaped, "at0003"), "/labels/0").put("text", "Å & <tag>\r\n<!DOCTYPE test>");
        String output = accepted(escaped);
        check(output.contains("Å &amp; &lt;tag&gt;&#13;\n&lt;!DOCTYPE test&gt;") &&
                !output.contains("<!DOCTYPE"), "label escaping without CR normalization");

        String structure = "OPT_DRAFT_STRUCTURE";
        rejected(model, structure, m -> at(m, "/metadata").put("status", "active"));
        rejected(model, structure, m -> node(m, "EVALUATION").put("archetypeId", "openEHR-EHR-EVALUATION.other.v0"));
        rejected(model, structure, m -> node(m, "at0003").put("nodeId", "at0002"));
        rejected(model, structure, m -> node(m, "at0004").put("path", "/items[at0007]"));
        rejected(model, structure, m -> node(m, "at0004").put("order", node(m, "at0003").get("order").asInt()));
        rejected(model, structure, m -> at(node(m, "at0004"), "/existence").put("min", 0));
        rejected(model, structure, m -> at(node(m, "at0004"), "/cardinality").put("ordered", false));
        rejected(model, structure, m -> at(node(m, "at0004"), "/occurrences").put("max", 2));
        rejected(model, structure, m -> node(m, "DV_BOOLEAN").put("rmClass", "DV_CODED_TEXT"));
        rejected(model, structure, m -> node(m, "DV_BOOLEAN").remove("occurrences"));
        rejected(model, structure, m -> at(node(m, "DV_BOOLEAN"), "/existence").put("min", 0));
        rejected(model, "OPT_UNSUPPORTED_CONSTRAINT", m -> node(m, "DV_TEXT").put("nullPolicy", "optional"));
        rejected(model, "OPT_UNSUPPORTED_CONSTRAINT", m -> at(node(m, "at0003"), "/semantics").put("status", "rejected"));
        rejected(model, "OPT_LANGUAGE", m -> at(m, "/metadata").put("language", "und"));
        rejected(model, "OPT_LABEL", m -> at(node(m, "at0003"), "/labels/0").put("text", "unsafe\u0001text"));
        rejected(model, "OPT_LABEL", m -> at(node(m, "at0003"), "/labels/0").put("language", "nb"));
        rejected(model, "OPT_SIZE_LIMIT", m -> {
            for (String id : List.of("at0003", "at0005")) at(node(m, id), "/labels/0").put("text", "€".repeat(6000));
        });
        System.out.println("Java draft OPT checks passed: " + checks);
    }
}
