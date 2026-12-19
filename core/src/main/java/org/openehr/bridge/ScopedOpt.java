package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.io.StringReader;
import java.nio.ByteBuffer;
import java.util.*;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Element;
import org.w3c.dom.Node;
import org.xml.sax.InputSource;
import org.xml.sax.helpers.DefaultHandler;

import static java.nio.charset.StandardCharsets.UTF_8;

/**
 * The structural part of the scoped review mapping. The coordinator must separately account for
 * subject, timing, definitions, terms, absence semantics, numeric domains and presentation.
 * No answer, null flavour, default, conversion or clinical approval is generated here.
 */
final class ScopedOpt {
    private ScopedOpt() {}

    static String write(JsonNode model, String clinicalDigest) {
        if (!(model instanceof ObjectNode root) || !ClinicalRules.applies(model)) throw refused();
        var source = JsonIO.MAPPER.createObjectNode();
        source.setAll(root);
        for (var view : List.of("presentation", "bindings", "rules")) source.putArray(view);
        if (!Bridge.validate("authoring", source).isEmpty()) throw refused();
        var clinical = Authoring.clinicalPart(source);
        if (!Authoring.digest(clinical).equals(clinicalDigest)) throw refused();
        return AuthoringOpt.scopedDraft(clinical, clinicalDigest);
    }

    private static IllegalArgumentException refused() {
        return new IllegalArgumentException("SCOPED_OPT_UNSUPPORTED");
    }

    private static void require(boolean condition) {
        if (!condition) throw refused();
    }

    /** Read only facts independently present in an unmanaged draft. There is no companion input. */
    static ObjectNode read(byte[] bytes) {
        var root = parse(bytes);
        var language = language(root);
        var result = JsonIO.MAPPER.createObjectNode().put("language", language);
        var description = root.take("description");
        String generator = description.entry("original_author", "generator");
        require(generator.matches("[A-Za-z0-9][A-Za-z0-9 ._-]{0,63}"));
        result.put("generator", generator);
        description.expect("lifecycle_state", "unmanaged");
        require("draft".equals(description.entry("other_details", "status")));
        if (description.has("other_details")) {
            String digest = description.entry("other_details", "source_sha256");
            require(digest.matches("[0-9a-f]{64}"));
            result.put("sourceSha256", digest);
        }
        var details = description.take("details");
        require(language.equals(language(details)));
        details.expect("purpose", OptDraftExporter.PURPOSE.get(language));
        details.end();
        description.end();
        result.put("templateId", root.identifier("template_id"));
        String title = root.text("concept");
        result.put("title", title);

        var composition = root.take("definition");
        root.end();
        wrapper(composition, "COMPOSITION", "at0000");
        var content = attribute(composition, "content", true);
        require(exists(content));
        var evaluation = content.typed("children", "C_ARCHETYPE_ROOT");
        require(cardinality(content).equals(ONE));
        content.end();
        result.put("compositionId", composition.identifier("archetype_id"));
        require(terms(composition).equals(Map.of("at0000", title)));
        composition.end();

        wrapper(evaluation, "EVALUATION", "at0000");
        var data = attribute(evaluation, "data", false);
        require(exists(data));
        var tree = data.typed("children", "C_COMPLEX_OBJECT");
        data.end();
        String evaluationId = evaluation.identifier("archetype_id");
        result.put("evaluationId", evaluationId);
        identifiers(result);
        var labels = terms(evaluation);
        evaluation.end();
        require((language.equals("en") ? "Evaluation" : "Vurdering").equals(labels.remove("at0000")));
        require("Data".equals(labels.remove("at0001")));
        wrapper(tree, "ITEM_TREE", "at0001");
        items(tree, "/content[" + evaluationId + "]/data[at0001]", null, labels, result.putArray("nodes"), 1);
        tree.end();
        require(labels.isEmpty());
        return result;
    }

    // The generator's private naming convention is a provenance check only. Independently authored
    // drafts use their own identifiers and dictionary codes, with no claim about a clinical digest.
    private static void identifiers(ObjectNode result) {
        String template = result.get("templateId").textValue();
        String composition = result.get("compositionId").textValue();
        String evaluation = result.get("evaluationId").textValue();
        boolean bridge = result.get("generator").textValue().equals("openEHR bridge");
        if (result.has("sourceSha256")) {
            String digest = result.get("sourceSha256").textValue();
            require(bridge && template.equals(OptDraftExporter.templateId(digest))
                    && composition.equals(OptDraftExporter.archetypeId("COMPOSITION", digest))
                    && evaluation.equals(OptDraftExporter.archetypeId("EVALUATION", digest)));
        } else {
            require(!bridge && !template.startsWith("bridge-draft-")
                    && template.matches("[a-z][a-z0-9_-]{0,63}\\.v0"));
            for (String rm : List.of("COMPOSITION", "EVALUATION")) {
                String id = rm.equals("COMPOSITION") ? composition : evaluation;
                require(id.matches("openEHR-EHR-" + rm + "\\.[a-z][a-z0-9_]{0,63}\\.v0")
                        && !id.contains(".bridge_draft_"));
            }
        }
    }

    private static String language(Tag parent) {
        var tag = parent.take("language");
        require("ISO_639-1".equals(tag.identifier("terminology_id")));
        String language = tag.text("code_string");
        require(OptDraftExporter.PURPOSE.containsKey(language));
        tag.end();
        return language;
    }

    private static Map<String,String> terms(Tag root) {
        var terms = new HashMap<String,String>();
        while (root.has("term_definitions")) {
            var term = root.take("term_definitions", "code");
            String code = term.attribute;
            String label = term.entry("items", "text");
            require(code.matches("at[0-9]{4}") && terms.put(code, label) == null);
            require(label.codePointCount(0, label.length()) <= 200 && label.equals(term.entry("items", "description")));
            var errors = new ArrayList<Bridge.Diagnostic>();
            AuthoringGraph.checkText(JsonIO.MAPPER.getNodeFactory().textNode(label), "", errors, true);
            require(errors.isEmpty());
            term.end();
        }
        return terms;
    }

    private record Bounds(int min, Integer max) {
        ObjectNode json() {
            return JsonIO.MAPPER.createObjectNode().put("min", min).put("max", max);
        }
    }

    private static final Bounds ONE = new Bounds(1, 1);

    private static int number(String value) {
        require(value.matches("0|[1-9][0-9]{0,2}"));
        return Integer.parseInt(value);
    }

    private static Bounds interval(Tag parent, String name) {
        var tag = parent.take(name);
        tag.expect("lower_included", "true");
        boolean bounded = tag.has("upper_included");
        if (bounded) tag.expect("upper_included", "true");
        tag.expect("lower_unbounded", "false");
        tag.expect("upper_unbounded", Boolean.toString(!bounded));
        int lower = number(tag.text("lower"));
        Integer upper = bounded ? number(tag.text("upper")) : null;
        require(upper == null || upper >= Math.max(1, lower));
        tag.end();
        return new Bounds(lower, upper);
    }

    private static boolean exists(Tag attribute) {
        var presence = interval(attribute, "existence");
        require(Integer.valueOf(1).equals(presence.max));
        return presence.min == 1;
    }

    private static Bounds cardinality(Tag attribute) {
        var card = attribute.take("cardinality");
        card.expect("is_ordered", "true");
        card.expect("is_unique", "false");
        var bounds = interval(card, "interval");
        require(bounds.min > 0);
        card.end();
        return bounds;
    }

    private static void wrapper(Tag object, String rm, String code) {
        object.expect("rm_type_name", rm);
        require(interval(object, "occurrences").equals(ONE));
        object.expect("node_id", code);
    }

    private static Tag attribute(Tag object, String name, boolean multiple) {
        var attr = object.typed("attributes", multiple ? "C_MULTIPLE_ATTRIBUTE" : "C_SINGLE_ATTRIBUTE");
        attr.expect("rm_attribute_name", name);
        return attr;
    }

    private static void items(Tag object, String path, ObjectNode parent, Map<String,String> labels,
                              ArrayNode nodes, int depth) {
        var attr = attribute(object, "items", true);
        boolean required = exists(attr);
        int minimum = 0;
        long capacity = 0;
        do {
            require(nodes.size() < 64 && depth <= 16);
            var item = attr.typed("children", "C_COMPLEX_OBJECT");
            String type = item.text("rm_type_name");
            boolean group = type.equals("CLUSTER");
            require(group || type.equals("ELEMENT"));
            var occurs = interval(item, "occurrences");
            minimum += occurs.min;
            capacity += occurs.max == null ? Integer.MAX_VALUE : occurs.max;
            String code = item.text("node_id");
            String label = labels.remove(code);
            require(label != null);
            String key = path + "/items[" + code + "]" + (group ? "" : "/value");
            var row = nodes.addObject().put("key", key).put("kind", group ? "group" : "field").put("label", label);
            if (parent != null) row.put("parentKey", path);
            row.set("occurs", occurs.json());
            if (group) items(item, key, row, labels, nodes, depth + 1);
            else value(item, row);
            item.end();
        } while (attr.has("children"));
        var count = cardinality(attr);
        attr.end();
        if (parent == null) {
            require(required == (minimum > 0) && count.min == 1 && count.max == null);
        } else {
            require(required && capacity >= count.min && (count.max == null || minimum <= count.max));
            parent.putObject("collection").put("required", required).set("count", count.json());
        }
    }

    private static void value(Tag item, ObjectNode row) {
        var attr = attribute(item, "value", false);
        row.put("valueRequired", exists(attr));
        var value = attr.typed("children", "C_COMPLEX_OBJECT");
        row.put("valueType", switch (value.text("rm_type_name")) {
            case "DV_BOOLEAN" -> "boolean";
            case "DV_TEXT" -> "text";
            case "DV_COUNT" -> "count";
            case "DV_QUANTITY" -> "quantity";
            default -> throw refused();
        });
        require(interval(value, "occurrences").equals(ONE));
        value.expect("node_id", "");
        value.end();
        attr.end();
    }

    private static Tag parse(byte[] bytes) {
        require(bytes != null && bytes.length > 0 && bytes.length <= OptDraftExporter.XML_LIMIT);
        try {
            var factory = DocumentBuilderFactory.newDefaultNSInstance();
            factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
            factory.setFeature("http://apache.org/xml/features/disallow-doctype-decl", true);
            factory.setFeature("http://xml.org/sax/features/external-general-entities", false);
            factory.setFeature("http://xml.org/sax/features/external-parameter-entities", false);
            factory.setFeature("http://apache.org/xml/features/nonvalidating/load-external-dtd", false);
            factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
            factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
            factory.setAttribute("jdk.xml.maxElementDepth", "48");
            factory.setAttribute("jdk.xml.elementAttributeLimit", "2");
            factory.setXIncludeAware(false);
            factory.setExpandEntityReferences(false);
            var parser = factory.newDocumentBuilder();
            parser.setErrorHandler(new DefaultHandler()); // Suppress the default stderr handler on malformed input.
            var text = UTF_8.newDecoder().decode(ByteBuffer.wrap(bytes)).toString();
            var doc = parser.parse(new InputSource(new StringReader(text)));
            require("1.0".equals(doc.getXmlVersion()) && doc.getChildNodes().getLength() == 1
                    && (doc.getXmlEncoding() == null || "UTF-8".equalsIgnoreCase(doc.getXmlEncoding())));
            var root = doc.getDocumentElement();
            require(root.getTagName().equals("template") && root.getAttributes().getLength() == 2
                    && OptDraftExporter.NS.equals(root.getAttribute("xmlns"))
                    && XMLConstants.W3C_XML_SCHEMA_INSTANCE_NS_URI.equals(root.getAttribute("xmlns:xsi")));
            return new Tag(root, null);
        } catch (Exception ignored) {
            throw refused(); // Never return parser messages, document contents or file names.
        }
    }

    /** Consume every child, attribute and scalar once. Whitespace between elements is insignificant.
     * The namespace pair is fixed on the root, with no redeclarations or extra attributes below it. */
    private static final class Tag {
        private final String attribute;
        private Node next;

        Tag(Element element, String attribute) {
            this.attribute = attribute;
            next = element.getFirstChild();
        }

        private void skipSpace() {
            while (next != null && next.getNodeType() == Node.TEXT_NODE && next.getNodeValue().matches("[ \t\r\n]*"))
                next = next.getNextSibling();
        }

        boolean has(String name) {
            skipSpace();
            return next instanceof Element child && name.equals(child.getTagName())
                    && OptDraftExporter.NS.equals(child.getNamespaceURI());
        }

        Tag take(String name) { return take(name, null); }

        Tag take(String name, String key) {
            require(has(name));
            var child = (Element) next;
            next = child.getNextSibling();
            require(child.getAttributes().getLength() == (key == null ? 0 : 1));
            require(key == null || child.hasAttribute(key));
            return new Tag(child, key == null ? null : child.getAttribute(key));
        }

        Tag typed(String name, String type) {
            var tag = take(name, "xsi:type");
            require(type.equals(tag.attribute));
            return tag;
        }

        String entry(String name, String id) {
            var tag = take(name, "id");
            require(id.equals(tag.attribute));
            return tag.value();
        }

        String identifier(String name) {
            var tag = take(name);
            String id = tag.text("value");
            tag.end();
            return id;
        }

        private String value() {
            if (next == null) return "";
            require(next.getNodeType() == Node.TEXT_NODE && next.getNextSibling() == null);
            return next.getNodeValue();
        }

        String text(String name) { return take(name).value(); }

        void expect(String name, String expected) { require(expected.equals(text(name))); }

        void end() {
            skipSpace();
            require(next == null);
        }
    }
}
