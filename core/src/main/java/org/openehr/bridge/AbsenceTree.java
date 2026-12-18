package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import java.io.ByteArrayOutputStream;
import java.io.StringReader;
import java.nio.ByteBuffer;
import java.util.*;
import java.util.regex.Pattern;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.stream.XMLOutputFactory;
import javax.xml.stream.XMLStreamException;
import javax.xml.stream.XMLStreamWriter;
import org.w3c.dom.Element;
import org.w3c.dom.Node;
import org.xml.sax.InputSource;
import org.xml.sax.helpers.DefaultHandler;

import static java.nio.charset.StandardCharsets.UTF_8;

/**
 * Synthetic ITEM_TREE fragment for a Boolean-only review OPT. Native node identity, label and
 * ancestry come from ScopedOpt.read. The caller checks per-parent counts and marker semantics.
 */
final class AbsenceTree {
    private static final String NS = OptDraftExporter.NS;
    private static final String XSI = XMLConstants.W3C_XML_SCHEMA_INSTANCE_NS_URI;
    private static final Pattern ITEM = Pattern.compile("/items\\[(at[0-9]{4})](?:/value)?\\z");
    static final int LIMIT = 65_536;
    static final int MAX_ITEMS = 1024;
    static final int MAX_DEPTH = 16;

    record Term(String key, String parent, String code, String label, String type, int order) {}
    static final Term ROOT = new Term("", null, "at0001", "Data", "ITEM_TREE", -1);
    private final Map<String,Term> keys = new HashMap<>();
    private final Map<String,Term> codes = new HashMap<>();
    private int remaining = MAX_ITEMS;

    private static IllegalArgumentException refused() {
        return new IllegalArgumentException("ABSENCE_TREE_UNSUPPORTED");
    }

    private static void require(boolean condition) {
        if (!condition) throw refused();
    }

    /** Both native codecs use the same OPT paths, local codes and labels. */
    AbsenceTree(JsonNode facts) {
        require(facts != null && facts.path("evaluationId").isTextual());
        String base = "/content[" + facts.get("evaluationId").textValue() + "]/data[at0001]";
        var nodes = facts.path("nodes");
        require(nodes.isArray() && !nodes.isEmpty() && nodes.size() <= 64);
        for (var node : nodes) {
            String key = node.path("key").asText("");
            String parent = node.path("parentKey").asText("");
            boolean group = "group".equals(node.path("kind").textValue());
            require(group || "field".equals(node.path("kind").textValue())
                    && "boolean".equals(node.path("valueType").textValue()));
            require(!node.has("parentKey") || keys.containsKey(parent) && keys.get(parent).type.equals("CLUSTER"));
            var match = ITEM.matcher(key);
            require(match.find() && key.substring(0, match.start()).equals(parent.isEmpty() ? base : parent));
            String code = match.group(1);
            require(group != key.endsWith("/value") && !code.equals("at0000") && !code.equals(ROOT.code));
            String label = node.path("label").textValue();
            require(label != null && !label.isBlank() && label.codePointCount(0, label.length()) <= 200);
            var term = new Term(key, parent, code, label, group ? "CLUSTER" : "ELEMENT", keys.size());
            require(keys.put(key, term) == null && codes.put(code, term) == null);
        }
    }

    Term byKey(String key) { return keys.get(key); }
    Term byCode(String code) { return codes.get(code); }

    private void check(Term child, Term parent, int depth) {
        require(child != null && child.parent.equals(parent.key) && depth <= MAX_DEPTH && remaining-- > 0);
    }

    static byte[] write(JsonNode facts, JsonNode rows) {
        var tree = new AbsenceTree(facts);
        try {
            var bytes = new ByteArrayOutputStream();
            var xml = XMLOutputFactory.newDefaultFactory().createXMLStreamWriter(bytes, "UTF-8");
            xml.writeStartDocument("UTF-8", "1.0");
            start(xml, ROOT);
            tree.children(xml, ROOT, rows, 1);
            xml.writeEndElement();
            xml.writeEndDocument();
            xml.close();
            require(bytes.size() <= LIMIT);
            return bytes.toByteArray();
        } catch (XMLStreamException ignored) {
            throw refused();
        }
    }

    private static void start(XMLStreamWriter xml, Term term) throws XMLStreamException {
        xml.writeStartElement("items");
        if (term == ROOT) {
            xml.writeDefaultNamespace(NS);
            xml.writeNamespace("xsi", XSI);
        }
        xml.writeAttribute("xsi", XSI, "type", term.type);
        xml.writeAttribute("archetype_node_id", term.code);
        xml.writeStartElement("name");
        scalar(xml, term.label);
        xml.writeEndElement();
    }

    private static void scalar(XMLStreamWriter xml, String value) throws XMLStreamException {
        xml.writeStartElement("value");
        xml.writeCharacters(value);
        xml.writeEndElement();
    }

    private void children(XMLStreamWriter xml, Term parent, JsonNode rows, int depth) throws XMLStreamException {
        require(rows != null && rows.isArray() && (parent == ROOT || !rows.isEmpty()));
        for (var row : rows) {
            require(row.isObject() && row.size() == 2 && row.path("key").isTextual());
            var child = keys.get(row.get("key").textValue());
            check(child, parent, depth);
            start(xml, child);
            if (child.type.equals("CLUSTER")) {
                children(xml, child, row.get("children"), depth + 1);
            } else {
                require(row.path("answer").isBoolean());
                xml.writeStartElement("value");
                xml.writeAttribute("xsi", XSI, "type", "DV_BOOLEAN");
                scalar(xml, Boolean.toString(row.get("answer").booleanValue()));
                xml.writeEndElement();
            }
            xml.writeEndElement();
        }
    }

    static ArrayNode read(byte[] raw, JsonNode facts) {
        var tree = new AbsenceTree(facts);
        var root = parse(raw);
        require(NS.equals(root.getAttribute("xmlns")) && XSI.equals(root.getAttribute("xmlns:xsi")));
        return tree.rows(ROOT, contents(root, ROOT), 1);
    }

    private ArrayNode rows(Term parent, List<Element> items, int depth) {
        var rows = JsonIO.MAPPER.createArrayNode();
        for (var item : items) {
            var child = codes.get(item.getAttribute("archetype_node_id"));
            check(child, parent, depth);
            var fields = contents(item, child);
            var row = rows.addObject().put("key", child.key);
            if (child.type.equals("CLUSTER")) {
                require(!fields.isEmpty());
                row.set("children", rows(child, fields, depth + 1));
            } else {
                require(fields.size() == 1);
                var value = fields.getFirst();
                require(tag(value, "value", 1) && "DV_BOOLEAN".equals(value.getAttribute("xsi:type")));
                String text = scalar(value);
                require(text.equals("true") || text.equals("false"));
                row.put("answer", text.equals("true"));
            }
        }
        return rows;
    }

    private static List<Element> contents(Element item, Term term) {
        require(tag(item, "items", term == ROOT ? 4 : 2) && term.type.equals(item.getAttribute("xsi:type"))
                && term.code.equals(item.getAttribute("archetype_node_id")));
        var parts = elements(item);
        require(!parts.isEmpty() && tag(parts.getFirst(), "name", 0) && term.label.equals(scalar(parts.getFirst())));
        return parts.subList(1, parts.size());
    }

    private static boolean tag(Element element, String name, int attributes) {
        return name.equals(element.getTagName()) && NS.equals(element.getNamespaceURI())
                && element.getAttributes().getLength() == attributes;
    }

    private static String scalar(Element wrapper) {
        var parts = elements(wrapper);
        require(parts.size() == 1 && tag(parts.getFirst(), "value", 0));
        var text = parts.getFirst().getFirstChild();
        require(text != null && text.getNodeType() == Node.TEXT_NODE && text.getNextSibling() == null);
        return text.getNodeValue();
    }

    private static List<Element> elements(Element parent) {
        var parts = new ArrayList<Element>();
        for (var child = parent.getFirstChild(); child != null; child = child.getNextSibling()) {
            if (child instanceof Element element) parts.add(element);
            else require(child.getNodeType() == Node.TEXT_NODE && child.getNodeValue().matches("[ \t\r\n]*"));
        }
        return parts;
    }

    private static Element parse(byte[] raw) {
        require(raw != null && raw.length > 0 && raw.length <= LIMIT);
        try {
            var factory = DocumentBuilderFactory.newDefaultNSInstance();
            factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
            factory.setFeature("http://apache.org/xml/features/disallow-doctype-decl", true);
            factory.setFeature("http://xml.org/sax/features/external-general-entities", false);
            factory.setFeature("http://xml.org/sax/features/external-parameter-entities", false);
            factory.setFeature("http://apache.org/xml/features/nonvalidating/load-external-dtd", false);
            factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
            factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
            factory.setAttribute("jdk.xml.maxElementDepth", "19");
            factory.setAttribute("jdk.xml.elementAttributeLimit", "4");
            factory.setXIncludeAware(false);
            factory.setExpandEntityReferences(false);
            var parser = factory.newDocumentBuilder();
            parser.setErrorHandler(new DefaultHandler());
            var xml = UTF_8.newDecoder().decode(ByteBuffer.wrap(raw)).toString();
            var doc = parser.parse(new InputSource(new StringReader(xml)));
            require("1.0".equals(doc.getXmlVersion()) && doc.getChildNodes().getLength() == 1
                    && (doc.getXmlEncoding() == null || "UTF-8".equalsIgnoreCase(doc.getXmlEncoding())));
            return doc.getDocumentElement();
        } catch (Exception ignored) {
            throw refused(); // Never log input-derived parser diagnostics.
        }
    }
}
