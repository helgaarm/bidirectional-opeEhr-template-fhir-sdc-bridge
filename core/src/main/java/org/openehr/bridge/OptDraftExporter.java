package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import java.io.StringWriter;
import java.util.*;
import javax.xml.XMLConstants;
import javax.xml.stream.XMLOutputFactory;
import javax.xml.stream.XMLStreamException;
import javax.xml.stream.XMLStreamWriter;

import static java.nio.charset.StandardCharsets.UTF_8;

/**
 * Writes only the bridge's unmanaged generic-storage candidate in OPT 1.4 XML.
 * The coordinator owns source exclusions, mode, loss accounting and review gates.
 */
final class OptDraftExporter {
    public record Result(String xml, String templateId, List<ConversionIssue> issues) {}

    static final String NS = "http://schemas.openehr.org/v1";
    private static final String XSI = XMLConstants.W3C_XML_SCHEMA_INSTANCE_NS_URI;
    static final int XML_LIMIT = 65_536;
    private static final int MAX_DEPTH = 20; // 16 source levels plus COMPOSITION, EVALUATION, ITEM_TREE and value.
    static final Map<String, String> PURPOSE = Map.of(
            "en", "Generated draft for review only. No clinical approval.",
            "nb", "Generert utkast kun for vurdering. Ingen klinisk godkjenning.",
            "nn", "Generert utkast berre for vurdering. Inga klinisk godkjenning.");
    private static final Set<String> VALUES = Set.of("DV_BOOLEAN", "DV_TEXT", "DV_COUNT", "DV_QUANTITY");
    private static final Set<String> FIELDS = Set.of("id", "parentId", "rmClass", "sourceRefs", "semantics",
            "archetypeId", "nodeId", "path", "attribute", "order", "labels", "occurrences", "existence", "cardinality");

    private record Node(JsonNode data, String pointer) {
        String id() { return data.path("id").asText(); }
        String rm() { return data.path("rmClass").asText(); }
        int order() { return data.path("order").asInt(-1); }
        int min() { return data.at("/occurrences/min").asInt(-1); }
    }

    private final String digest;
    private final String language;
    private final boolean scoped;
    private final Map<String,List<Node>> children = new HashMap<>();
    private final StringWriter buffer = new StringWriter();
    private final XMLStreamWriter xml;
    private final List<ConversionIssue> issues = new ArrayList<>();

    private OptDraftExporter(JsonNode model, boolean scoped) throws XMLStreamException {
        this.scoped = scoped;
        digest = model.at("/sources/0/sha256").asText();
        language = model.at("/metadata/language").asText().toLowerCase(Locale.ROOT);
        xml = XMLOutputFactory.newDefaultFactory().createXMLStreamWriter(buffer);
        int index = 0;
        for (var node : model.at("/clinical/nodes")) {
            children.computeIfAbsent(node.path("parentId").asText(""), key -> new ArrayList<>())
                    .add(new Node(node, "/clinical/nodes/" + index++));
        }
        children.values().forEach(rows -> rows.sort(Comparator.comparingInt(Node::order)));
    }

    static String templateId(String digest) {
        return "bridge-draft-" + digest.substring(0, 16) + ".v0";
    }

    static String archetypeId(String rmClass, String digest) {
        return "openEHR-EHR-" + rmClass + ".bridge_draft_" + digest.substring(0, 16) + ".v0";
    }

    /** An invalid package is rejected. An unsupported clinical graph yields no partial XML. */
    static Result export(JsonNode model) {
        return export(model, false);
    }

    /** Only the validated scoped authoring adapter can opt into wider structural constraints. */
    static Result exportScopedDraft(JsonNode model) {
        if (!"authoring-clinical".equals(model.at("/sources/0/format").textValue())
                || !ClinicalRules.VERSION.equals(model.at("/sources/0/version").textValue()))
            throw new IllegalArgumentException("invalid-scoped-source");
        return export(model, true);
    }

    private static Result export(JsonNode model, boolean scoped) {
        if (!Bridge.validate("model", model).isEmpty()) throw new IllegalArgumentException("invalid-model");
        try {
            return new OptDraftExporter(model, scoped).write(model);
        } catch (XMLStreamException ex) {
            throw new IllegalStateException("opt-writer-failed");
        }
    }

    private Result write(JsonNode model) throws XMLStreamException {
        var input = new Node(model, "");
        var roots = children.getOrDefault("", List.of());
        if (!PURPOSE.containsKey(language))
            reject(input, "language", "OPT_LANGUAGE", "/metadata/language");
        else if (!label(model.at("/metadata/title")))
            reject(input, "title", "OPT_LABEL", "/metadata/title");
        else if (!"draft".equals(model.at("/metadata/status").asText()))
            reject(input, "status", "OPT_DRAFT_STRUCTURE", "/metadata/status");
        else if (model.path("sources").size() != 1)
            reject(input, "sources", "OPT_DRAFT_STRUCTURE", "/sources");
        else if (roots.size() != 1 || !roots.getFirst().rm().equals("COMPOSITION"))
            reject(input, "structure", "OPT_DRAFT_STRUCTURE", "/clinical/nodes");
        else {
            xml.writeStartDocument("UTF-8", "1.0");
            start("template");
            xml.writeDefaultNamespace(NS);
            xml.writeNamespace("xsi", XSI);
            language(language);
            start("description");
            dictionary("original_author", "generator", "openEHR bridge");
            text("lifecycle_state", "unmanaged");
            dictionary("other_details", "status", "draft");
            dictionary("other_details", "source_sha256", digest);
            start("details");
            language(language);
            text("purpose", PURPOSE.get(language));
            end();
            end();
            identifier("template_id", templateId(digest));
            text("concept", model.at("/metadata/title/0/text").asText());
            start("definition");
            if (object(roots.getFirst(), "", 1, List.of())) {
                end();
                end();
                xml.writeEndDocument();
                xml.close();
                String output = buffer.toString();
                if (output.getBytes(UTF_8).length <= XML_LIMIT)
                    return new Result(output, templateId(digest), List.of());
                reject(input, "structure", "OPT_SIZE_LIMIT", "/clinical/nodes");
            }
        }
        return new Result(null, null, List.copyOf(issues));
    }

    private boolean reject(Node node, String field, String code, String suffix) {
        issues.add(new ConversionIssue(node.id(), field, code, node.pointer() + suffix, true, "canonical"));
        return false;
    }

    private boolean label(JsonNode labels) {
        if (labels.size() != 1 || !language.equalsIgnoreCase(labels.at("/0/language").asText())
                || labels.get(0).has("attribution")) return false;
        String value = labels.at("/0/text").asText();
        return !value.isBlank() && value.codePoints().noneMatch(c ->
                (c < 32 && c != '\t' && c != '\n' && c != '\r') || c == 0xfffe || c == 0xffff);
    }

    private boolean validOccurrences(Node node) {
        boolean item = node.rm().equals("CLUSTER") || node.rm().equals("ELEMENT");
        var bounds = node.data().path("occurrences");
        if (scoped && item) return scopedBounds(bounds, 0);
        var max = bounds.path("max");
        return node.min() >= (item ? 0 : 1) && node.min() <= 1 && (max.asInt(-1) == 1 || item && max.isNull());
    }

    private static boolean scopedBounds(JsonNode bounds, int minimum) {
        int min = bounds.path("min").asInt(-1);
        var max = bounds.path("max");
        return min >= minimum && min <= 999 && (max.isNull() || max.asInt() >= Math.max(min, 1) && max.asInt() <= 999);
    }

    private boolean object(Node node, String path, int depth, List<Node> terms) throws XMLStreamException {
        var n = node.data();
        String rm = node.rm();
        boolean value = VALUES.contains(rm);
        boolean root = rm.equals("COMPOSITION");
        boolean archetype = root || rm.equals("EVALUATION");
        var nested = children.getOrDefault(node.id(), List.of());
        if (depth > MAX_DEPTH || !validOccurrences(node) || n.has("path") && !path.equals(n.get("path").asText()) ||
                root && (n.has("attribute") || n.has("existence") || n.has("cardinality")) ||
                (archetype ? !archetypeId(rm, digest).equals(n.path("archetypeId").asText()) : n.has("archetypeId")) ||
                value && (!nested.isEmpty() || n.has("labels") || n.has("nodeId")))
            return reject(node, "structure", "OPT_DRAFT_STRUCTURE", "");
        if (n.properties().stream().anyMatch(entry -> !FIELDS.contains(entry.getKey())) ||
                n.path("semantics").size() != 1 ||
                !n.at("/semantics/status").asText().equals("unresolved"))
            return reject(node, "structure", "OPT_UNSUPPORTED_CONSTRAINT", "");
        if (!value) {
            if (!label(n.path("labels"))) return reject(node, "labels", "OPT_LABEL", "");
            // Each archetype owns an independent term dictionary, including its at0000.
            if (archetype) terms = new ArrayList<>();
            String code = String.format(Locale.ROOT, "at%04d", terms.size());
            if (!code.equals(n.path("nodeId").asText()))
                return reject(node, "nodeId", "OPT_DRAFT_STRUCTURE", "");
            terms.add(node);
        }
        text("rm_type_name", rm);
        interval("occurrences", n.get("occurrences"));
        text("node_id", n.path("nodeId").asText());
        if (!value && !attribute(node, nested, path, depth, terms)) return false;
        if (archetype) {
            identifier("archetype_id", n.get("archetypeId").asText());
            for (var term : terms) {
                start("term_definitions");
                xml.writeAttribute("code", term.data().get("nodeId").asText());
                String label = term.data().at("/labels/0/text").asText();
                dictionary("items", "text", label);
                dictionary("items", "description", label);
                end();
                if (buffer.getBuffer().length() > XML_LIMIT) return reject(term, "labels", "OPT_SIZE_LIMIT", "");
            }
        }
        return buffer.getBuffer().length() <= XML_LIMIT || reject(node, "structure", "OPT_SIZE_LIMIT", "");
    }

    private static boolean validChild(String attribute, Node child, int min, boolean scopedCluster) {
        var data = child.data();
        if (!attribute.equals(data.path("attribute").asText()) ||
                data.at("/existence/min").asInt(-1) != min || data.at("/existence/max").asInt(-1) != 1)
            return false;
        var card = data.path("cardinality");
        boolean collection = (scopedCluster ? scopedBounds(card, 1) : card.path("min").asInt() == 1) &&
                card.path("ordered").asBoolean() && !card.path("unique").asBoolean();
        return switch (attribute) {
            case "content" -> child.rm().equals("EVALUATION") && collection && card.path("max").asInt() == 1;
            case "data" -> child.rm().equals("ITEM_TREE") && card.isMissingNode();
            case "value" -> VALUES.contains(child.rm()) && card.isMissingNode();
            case "items" -> (child.rm().equals("ELEMENT") || child.rm().equals("CLUSTER"))
                    && collection && (scopedCluster || card.path("max").isNull());
            default -> false;
        };
    }

    // Existence and cardinality belong to the shared attribute, occurrences to each child.
    private boolean attribute(Node parent, List<Node> siblings, String path, int depth, List<Node> terms)
            throws XMLStreamException {
        String name = switch (parent.rm()) {
            case "COMPOSITION" -> "content";
            case "EVALUATION" -> "data";
            case "ELEMENT" -> "value";
            default -> "items";
        };
        boolean items = name.equals("items");
        boolean multiple = items || name.equals("content");
        if (siblings.isEmpty() || !items && siblings.size() != 1)
            return reject(parent, "structure", "OPT_DRAFT_STRUCTURE", "");
        int min = parent.rm().equals("ITEM_TREE") && siblings.stream().allMatch(s -> s.min() == 0) ? 0 : 1;
        var first = siblings.getFirst().data();
        boolean scopedCluster = scoped && parent.rm().equals("CLUSTER");
        if (scoped && name.equals("value") && first.at("/existence/min").asInt(-1) == 0) min = 0;
        start("attributes");
        type(multiple ? "C_MULTIPLE_ATTRIBUTE" : "C_SINGLE_ATTRIBUTE");
        text("rm_attribute_name", name);
        int previous = -1;
        for (var node : siblings) {
            var n = node.data();
            if (node.order() <= previous || !validChild(name, node, min, scopedCluster)
                    || scopedCluster && !n.path("cardinality").equals(first.path("cardinality")))
                return reject(node, "structure", "OPT_DRAFT_STRUCTURE", "");
            if (previous < 0) interval("existence", first.get("existence"));
            previous = node.order();
            start("children");
            type(name.equals("content") ? "C_ARCHETYPE_ROOT" : "C_COMPLEX_OBJECT");
            String predicate = switch (name) {
                case "content" -> "[" + n.path("archetypeId").asText() + "]";
                case "value" -> "";
                default -> "[" + n.path("nodeId").asText() + "]";
            };
            if (!object(node, path + "/" + name + predicate, depth + 1, terms)) return false;
            end();
        }
        if (multiple) {
            start("cardinality");
            text("is_ordered", "true");
            text("is_unique", "false");
            interval("interval", first.get("cardinality"));
            end();
        }
        end();
        return true;
    }

    private void interval(String field, JsonNode bounds) throws XMLStreamException {
        boolean unbounded = bounds.get("max").isNull();
        start(field);
        text("lower_included", "true");
        if (!unbounded) text("upper_included", "true");
        text("lower_unbounded", "false");
        text("upper_unbounded", Boolean.toString(unbounded));
        text("lower", Integer.toString(bounds.get("min").asInt()));
        if (!unbounded) text("upper", Integer.toString(bounds.get("max").asInt()));
        end();
    }

    private void language(String code) throws XMLStreamException {
        start("language");
        identifier("terminology_id", "ISO_639-1");
        text("code_string", code);
        end();
    }

    private void identifier(String name, String value) throws XMLStreamException {
        start(name);
        text("value", value);
        end();
    }

    private void dictionary(String name, String id, String value) throws XMLStreamException {
        start(name);
        xml.writeAttribute("id", id);
        characters(value);
        end();
    }

    private void text(String name, String value) throws XMLStreamException {
        start(name);
        characters(value);
        end();
    }

    // XML processors normalize literal CR to LF. Preserve the canonical text via a character reference.
    private void characters(String value) throws XMLStreamException {
        int offset = 0;
        for (int i; (i = value.indexOf('\r', offset)) >= 0; offset = i + 1) {
            xml.writeCharacters(value.substring(offset, i));
            xml.writeEntityRef("#13");
        }
        xml.writeCharacters(value.substring(offset));
    }

    private void start(String name) throws XMLStreamException { xml.writeStartElement(name); }
    private void end() throws XMLStreamException { xml.writeEndElement(); }
    private void type(String name) throws XMLStreamException { xml.writeAttribute("xsi", XSI, "type", name); }
}
