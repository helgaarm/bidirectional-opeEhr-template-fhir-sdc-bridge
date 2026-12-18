import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.io.ByteArrayInputStream;
import java.math.BigDecimal;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.*;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilderFactory;
import org.apache.xmlbeans.XmlObject;
import org.apache.xmlbeans.XmlOptions;
import org.openehr.schemas.v1.*;
import org.xml.sax.SAXException;
import org.xml.sax.helpers.DefaultHandler;

/**
 * Isolated, definition-only OPT XML v1 reader. The caller independently validates
 * the same bytes against the locked ITS-XML 1.0.2 closure before invoking this process.
 */
public final class OptReader {
    private static final ObjectMapper JSON = new ObjectMapper();
    private static final String NS = "http://schemas.openehr.org/v1";
    private static final int LIMIT = 1 << 20;
    private final ObjectNode result = JSON.createObjectNode();
    private final ObjectNode model = result.putObject("canonical");
    private final ArrayNode losses = result.putArray("losses");
    private final ArrayNode nodes = model.putObject("clinical").putArray("nodes");
    private final ArrayNode constructs = model.putArray("constructs");
    private final Set<String> excluded = new HashSet<>();
    private final Set<String> archetypes = new HashSet<>();
    private int termCount;
    private int labelCount;
    private final String language;
    private final OPERATIONALTEMPLATE opt;

    private static void require(boolean ok) {
        if (!ok) throw new IllegalArgumentException();
    }

    private static String digest(byte[] bytes) throws Exception {
        return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(bytes));
    }

    private static OPERATIONALTEMPLATE parse(byte[] bytes) throws Exception {
        require(bytes.length <= LIMIT);
        String xml = StandardCharsets.UTF_8.newDecoder().decode(ByteBuffer.wrap(bytes)).toString();
        require(!xml.contains("<!DOCTYPE") && xml.indexOf(0) < 0);
        // XMLBeans receives a DOM, never an untrusted URL or byte stream. Bound depth before validation.
        var factory = DocumentBuilderFactory.newDefaultNSInstance();
        factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        factory.setFeature("http://apache.org/xml/features/disallow-doctype-decl", true);
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
        factory.setAttribute("jdk.xml.maxElementDepth", "96");
        factory.setXIncludeAware(false);
        factory.setExpandEntityReferences(false);
        var builder = factory.newDocumentBuilder();
        builder.setErrorHandler(new DefaultHandler());
        builder.setEntityResolver((pub, sys) -> { throw new SAXException(); });
        var dom = builder.parse(new ByteArrayInputStream(bytes));
        require(dom.getXmlEncoding() == null || dom.getXmlEncoding().equalsIgnoreCase("UTF-8"));
        var root = dom.getDocumentElement();
        require(NS.equals(root.getNamespaceURI()) && "template".equals(root.getLocalName()));
        var options = new XmlOptions().setLoadDTDGrammar(false).setLoadExternalDTD(false)
                .setEntityResolver((pub, sys) -> { throw new SAXException(); });
        var doc = TemplateDocument.Factory.parse(dom, options);
        require(doc.validate());
        return doc.getTemplate();
    }

    private static String text(String value, int limit) {
        require(value != null && value.length() <= limit && !value.isBlank()
                && value.codePoints().anyMatch(c -> c > 32 && c != 0xfeff && !Character.isSpaceChar(c)
                    && (c < 127 || c > 160)));
        return value;
    }

    private static boolean languageTag(String tag) {
        return tag.length() <= 48 && tag.matches("[A-Za-z]{2,8}(-[a-zA-Z0-9]{1,8})*");
    }

    private static void reference(ObjectNode object, String pointer) {
        object.withArray("sourceRefs").addObject().put("sourceId", "source")
                .put("pointer", text(pointer, 2048)).put("syntax", "xml-path");
    }

    private void translation(ArrayNode out, String language, String value, String pointer) {
        require(++labelCount <= 4096);
        reference(out.addObject().put("language", language).put("text", text(value, 8192)), pointer);
    }

    private OptReader(byte[] bytes) throws Exception {
        opt = parse(bytes);
        String sha = digest(bytes);
        language = opt.getLanguage().getCodeString();
        require(languageTag(language));
        model.put("schemaVersion", "0.1.0").put("id", "opt-" + sha.substring(0, 24)).put("version", "0.1.0");
        var metadata = model.putObject("metadata").put("language", language).put("status", "draft");
        translation(metadata.putArray("title"), language, opt.getConcept(), "/template/concept");
        model.putArray("sources").addObject().put("id", "source").put("format", "openEHR-OPT")
                .put("version", "XML-v1").put("artifactId", text(opt.getTemplateId().getValue(), 256))
                .put("sha256", sha);
        model.putObject("form").putArray("items");
        for (String field : List.of("bindings", "context", "dependencies", "expressions")) model.putArray(field);
        var root = visit(opt.getDefinition(), null, null, 0, "/template/definition", null);
        if (!"ISO_639-1".equals(opt.getLanguage().getTerminologyId().getValue()))
            unsafe(root, "language", "OPT_LANGUAGE_SYSTEM", "/template/language/terminology_id/value");
        int i = 0;
        for (var ontology : opt.getComponentOntologiesArray()) {
            i++;
            if (!archetypes.contains(ontology.getArchetypeId()))
                loss(root, "ontology", "OPT_UNMATCHED_ONTOLOGY", "/template/component_ontologies[" + i + "]", false);
        }
        if (opt.isSetUid()) identifier(root, "uid", opt.getUid().getValue(), "/template/uid/value");
        if (opt.isSetConstraints()) unsafe(root, "constraints", "OPT_DIFFERENTIAL", "/template/constraints");
        if (opt.isSetView()) loss(root, "view", "OPT_VIEW", "/template/view", false);
        if (opt.sizeOfAnnotationsArray() > 0) loss(root, "annotations", "OPT_ANNOTATIONS", "/template/annotations[1]", false);
        if (opt.isSetDescription() || opt.isSetRevisionHistory() || opt.isSetIsControlled())
            loss(root, "metadata", "OPT_METADATA", "/template", false);
        // Withhold an entire answer if any of its component restrictions was unsafe.
        for (int index = nodes.size() - 1; index >= 0; index--) {
            var node = nodes.get(index);
            if (excluded.contains(node.get("id").asText())
                    && Set.of("value", "defining_code").contains(node.path("attribute").asText()))
                excluded.add(node.path("parentId").asText());
        }
        var omit = result.putArray("excluded");
        for (var node : nodes) {
            String id = node.get("id").asText();
            if (excluded.contains(node.path("parentId").asText())) excluded.add(id);
            if (excluded.contains(id)) omit.add(id);
        }
        result.put("blocked", excluded.contains(root.get("id").asText()));
    }

    private void identifier(ObjectNode node, String kind, String value, String pointer) throws Exception {
        String id = "opt-id-" + constructs.size();
        var record = constructs.addObject().put("id", id).put("namespace", NS + "#" + kind)
                .put("version", "XML-v1").put("mediaType", "text/plain").put("preservation", "metadata")
                .put("modifier", false).put("required", false).put("payload", text(value, 256))
                .put("sha256", digest(value.getBytes(StandardCharsets.UTF_8)));
        reference(record, pointer);
        node.withArray("constructIds").add(id);
    }

    private void loss(ObjectNode node, String field, String code, String pointer, boolean required) {
        require(losses.size() < 2048);
        losses.addObject().put("sourceId", node.path("id").asText()).put("property", field)
                .put("code", code).put("pointer", pointer).put("required", required).put("document", "source");
    }

    private void unsafe(ObjectNode node, String field, String code, String pointer) {
        excluded.add(node.get("id").asText());
        loss(node, field, code, pointer, true);
    }

    // A finite count must be explicit, non-negative and inclusive. Never supply an implicit 0 or infinity.
    private static ObjectNode counts(IntervalOfInteger x) {
        require(!x.getLowerUnbounded() && x.isSetLower() && x.getLowerIncluded() && x.getLower() >= 0);
        var out = JSON.createObjectNode().put("min", x.getLower());
        if (x.getUpperUnbounded()) {
            require(!x.isSetUpper() && !x.getUpperIncluded());
            return out.putNull("max");
        }
        require(x.isSetUpper() && x.getUpperIncluded() && x.getUpper() >= x.getLower());
        return out.put("max", x.getUpper());
    }

    private static String lexical(XmlObject object) {
        // IntervalOfReal is xs:float. Its Java float getter would round and erase source scale.
        var cursor = object.newCursor();
        try { return cursor.getTextValue().trim(); }
        finally { cursor.dispose(); }
    }

    private static void endpoint(ObjectNode range, String key, XmlObject value, boolean included) {
        String s = text(lexical(value), 128);
        require(s.matches("-?(0|[1-9][0-9]*)([.][0-9]+)?"));
        range.putObject(key).put("value", s).put("inclusive", included);
    }

    private static ObjectNode range(Interval x, XmlObject lower, XmlObject upper) {
        var out = JSON.createObjectNode();
        require(x.getLowerUnbounded() == (lower == null) && x.getUpperUnbounded() == (upper == null));
        require(lower == null ? !x.getLowerIncluded() : x.isSetLowerIncluded());
        require(upper == null ? !x.getUpperIncluded() : x.isSetUpperIncluded());
        if (lower != null) endpoint(out, "min", lower, x.getLowerIncluded());
        if (upper != null) endpoint(out, "max", upper, x.getUpperIncluded());
        if (lower != null && upper != null) {
            int order = new BigDecimal(lexical(lower)).compareTo(new BigDecimal(lexical(upper)));
            require(order < 0 || order == 0 && x.getLowerIncluded() && x.getUpperIncluded());
        }
        return out;
    }

    private void quantity(ObjectNode node, CDVQUANTITY q, String pointer, Dictionary dictionary) {
        if (q.isSetProperty()) {
            var code = q.getProperty();
            term(node, code.getTerminologyId().getValue(), code.getCodeString(), "concept",
                    language, dictionary.archetype);
        }
        if (q.isSetAssumedValue()) unsafe(node, "assumedValue", "OPT_ASSUMED_QUANTITY", pointer + "/assumed_value");
        var quantity = JSON.createObjectNode();
        var units = quantity.putArray("units");
        var symbols = new HashSet<String>();
        try {
            require(q.sizeOfListArray() > 0 && q.sizeOfListArray() <= 256);
            for (var option : q.getListArray()) {
                String symbol = text(option.getUnits(), 128);
                require(symbols.add(symbol));
                var unit = units.addObject().put("symbol", symbol);
                if (option.isSetMagnitude()) {
                    var m = option.getMagnitude();
                    var r = range(m, m.xgetLower(), m.xgetUpper());
                    if (!r.isEmpty()) unit.set("range", r);
                }
                if (option.isSetPrecision()) unit.set("precision", counts(option.getPrecision()));
            }
            node.set("quantity", quantity);
        } catch (IllegalArgumentException invalid) {
            unsafe(node, "quantity", "OPT_UNIT_CONSTRAINT", pointer);
        }
    }

    private record Label(String language, String value, String pointer) {}
    private record Binding(String system, String code, String pointer) {}

    /** Never join by at-code alone. A nested archetype starts a fresh dictionary. */
    private final class Dictionary {
        final String archetype;
        final Map<String, Map<String, Label>> labels = new LinkedHashMap<>();
        final Map<String, String> descriptions = new HashMap<>();
        final Map<String, Set<Binding>> mappings = new LinkedHashMap<>();
        final Set<String> ambiguous = new HashSet<>();

        Dictionary(CARCHETYPEROOT root, ObjectNode node, String pointer) {
            archetype = text(root.getArchetypeId().getValue(), 256);
            node.put("archetypeId", archetype);
            archetypes.add(archetype);
            if (!Set.of("COMPOSITION", "SECTION", "OBSERVATION", "EVALUATION", "CLUSTER").contains(root.getRmTypeName())
                    || !archetype.startsWith("openEHR-EHR-" + root.getRmTypeName() + ".")
                    || !"at0000".equals(root.getNodeId()))
                unsafe(node, "archetypeId", "OPT_ARCHETYPE_ID", pointer + "/archetype_id/value");
            definitions(root.getTermDefinitionsArray(), language, pointer + "/term_definitions");
            bindings(root.getTermBindingsArray(), node, pointer);
            if ("/template/definition".equals(pointer) && opt.isSetOntology()) {
                if (!opt.getOntology().getArchetypeId().equals(archetype))
                    unsafe(node, "ontology", "OPT_ONTOLOGY_SCOPE", "/template/ontology");
                else ontology(opt.getOntology(), node, "/template/ontology");
            }
            int i = 0;
            for (var ontology : opt.getComponentOntologiesArray()) {
                String location = "/template/component_ontologies[" + (++i) + "]";
                if (archetype.equals(ontology.getArchetypeId())) ontology(ontology, node, location);
            }
        }

        private void definitions(ARCHETYPETERM[] terms, String tag, String pointer) {
            require(languageTag(tag));
            var codes = new HashSet<String>();
            int i = 0;
            for (var term : terms) {
                String path = pointer + "[" + (++i) + "]";
                String code = text(term.getCode(), 256);
                if (!codes.add(code)) ambiguous.add(code);
                var labelsByLanguage = labels.computeIfAbsent(code, k -> new LinkedHashMap<>());
                int j = 0;
                boolean seen = false;
                for (var item : term.getItemsArray()) {
                    String location = path + "/items[" + (++j) + "]";
                    String content = item.getStringValue();
                    if ("text".equals(item.getId()) && !content.isBlank()) {
                        var label = new Label(tag, text(content, 8192), location);
                        var prior = labelsByLanguage.putIfAbsent(tag.toLowerCase(Locale.ROOT), label);
                        if (seen || prior != null && !prior.value().equals(content)) ambiguous.add(code);
                        seen = true;
                    } else if ("description".equals(item.getId()) && tag.equalsIgnoreCase(language)
                            && !content.isBlank() && content.length() <= 1024) {
                        descriptions.putIfAbsent(code, content);
                    }
                }
                require(labelsByLanguage.size() <= 128);
            }
        }

        private void bindings(TermBindingSet[] bindings, ObjectNode node, String pointer) {
            int i = 0;
            for (var binding : bindings) {
                String path = pointer + "/term_bindings[" + (++i) + "]";
                int j = 0;
                for (var item : binding.getItemsArray()) {
                    String location = path + "/items[" + (++j) + "]";
                    var phrase = item.getValue();
                    String system = phrase.getTerminologyId().getValue();
                    if (!system.equals(binding.getTerminology())) {
                        loss(node, "termBindings", "OPT_BINDING_SYSTEM", location, true);
                        ambiguous.add(item.getCode());
                        continue;
                    }
                    var set = mappings.computeIfAbsent(item.getCode(), k -> new LinkedHashSet<>());
                    if (set.stream().anyMatch(b -> b.system().equals(system) && b.code().equals(phrase.getCodeString()))) {
                        loss(node, "termBindings", "OPT_DUPLICATE_BINDING", location, false);
                    } else set.add(new Binding(system, phrase.getCodeString(), location));
                }
            }
        }

        private void ontology(FLATARCHETYPEONTOLOGY ontology, ObjectNode node, String pointer) {
            int i = 0;
            for (var definitions : ontology.getTermDefinitionsArray()) {
                String path = pointer + "/term_definitions[" + (++i) + "]/items";
                definitions(definitions.getItemsArray(), definitions.getLanguage(), path);
            }
            bindings(ontology.getTermBindingsArray(), node, pointer);
            if (ontology.sizeOfConstraintBindingsArray() > 0 || ontology.sizeOfConstraintDefinitionsArray() > 0)
                unsafe(node, "ontology", "OPT_ONTOLOGY_CONSTRAINT", pointer);
        }

        void describe(ObjectNode node, String code, String pointer) {
            node.put("nodeId", text(code, 256));
            if (!code.matches("at[0-9]+([.][0-9]+)*"))
                unsafe(node, "nodeId", "OPT_NODE_ID", pointer + "/node_id");
            var terms = labels.getOrDefault(code, Map.of());
            if (ambiguous.contains(code) || !terms.containsKey(language.toLowerCase(Locale.ROOT))) {
                unsafe(node, "labels", "OPT_UNRESOLVED_LABEL", pointer + "/node_id");
                return;
            }
            var out = node.putArray("labels");
            for (var label : terms.values())
                translation(out, label.language(), label.value(), label.pointer());
            String description = descriptions.get(code);
            if (description != null) ((ObjectNode) node.get("semantics")).put("description", description);
            var label = terms.get(language.toLowerCase(Locale.ROOT));
            var concept = term(node, "local", code, "concept", language, archetype);
            if (label.value().length() <= 2048) concept.put("display", label.value());
            for (var mapping : mappings.getOrDefault(code, Set.of())) {
                var output = term(node, mapping.system(), mapping.code(), "mapping", language, archetype);
                output.put("equivalence", "unknown");
                reference(node, mapping.pointer());
                loss(node, "termBindings", "OPT_BINDING_UNVERIFIED", mapping.pointer(), false);
            }
        }
    }

    private ObjectNode term(ObjectNode node, String system, String code,
                                   String purpose, String tag, String archetype) {
        var terms = ((ObjectNode) node.get("semantics")).withArray("terms");
        require(++termCount <= 4096);
        var value = terms.addObject().put("code", text(code, 256)).put("language", tag)
                .put("status", "unresolved").put("purpose", purpose);
        if ("local".equals(system)) value.put("scope", "local").put("archetypeId", text(archetype, 256));
        else value.put("scope", "system").put("system", text(system, 1024));
        return value;
    }

    private void codes(ObjectNode node, CCODEPHRASE constraint, String pointer, Dictionary dictionary) {
        if (constraint instanceof CCODEREFERENCE || !constraint.isSetTerminologyId()
                || constraint.sizeOfCodeListArray() == 0) {
            unsafe(node, "codes", "OPT_CODE_REFERENCE", pointer);
            return;
        }
        String system = constraint.getTerminologyId().getValue();
        var seen = new HashSet<String>();
        int i = 0;
        for (String code : constraint.getCodeListArray()) {
            String location = pointer + "/code_list[" + (++i) + "]";
            if (!seen.add(code)) {
                unsafe(node, "codes", "OPT_DUPLICATE_CODE", location);
                continue;
            }
            var answer = term(node, system, code, "answer", language, dictionary.archetype);
            if ("local".equals(system)) {
                var terms = dictionary.labels.getOrDefault(code, Map.of());
                var label = terms.get(language.toLowerCase(Locale.ROOT));
                if (dictionary.ambiguous.contains(code) || label == null) {
                    unsafe(node, "codes", "OPT_UNRESOLVED_CODE", location);
                    continue;
                }
                answer.put("display", text(label.value(), 2048));
                for (var other : terms.values()) {
                    if (other != label) term(node, system, code, "answer", other.language(), dictionary.archetype)
                            .put("display", text(other.value(), 2048));
                }
                if (dictionary.mappings.containsKey(code))
                    loss(node, "termBindings", "OPT_ANSWER_BINDING", location, false);
            } else unsafe(node, "codes", "OPT_EXTERNAL_CODES", location);
        }
        if (constraint.isSetAssumedValue()) {
            var assumed = constraint.getAssumedValue();
            if (system.equals(assumed.getTerminologyId().getValue()) && seen.contains(assumed.getCodeString())) {
                var literal = node.putArray("values").addObject().put("purpose", "assumed")
                        .put("type", "CODE_PHRASE").put("lexical", assumed.getCodeString());
                reference(literal, pointer + "/assumed_value/code_string");
            }
            unsafe(node, "assumedValue", "OPT_ASSUMED_CODE", pointer + "/assumed_value");
        }
    }

    private static String predicate(COBJECT object) {
        String id = object instanceof CARCHETYPEROOT root ? root.getArchetypeId().getValue() : object.getNodeId();
        require(id.length() <= 256 && (id.isEmpty() || id.matches("[A-Za-z0-9][A-Za-z0-9_.-]*")));
        return id.isEmpty() ? "" : "[" + id + "]";
    }

    private static boolean edge(String parent, String name, String rm, boolean multiple) {
        if (multiple != Set.of("items", "content", "events").contains(name)) return false;
        return switch (parent + "/" + name) {
            case "COMPOSITION/content", "SECTION/items" -> Set.of("OBSERVATION", "EVALUATION", "SECTION").contains(rm);
            case "OBSERVATION/data" -> rm.equals("HISTORY");
            case "HISTORY/events" -> Set.of("EVENT", "INTERVAL_EVENT", "POINT_EVENT").contains(rm);
            case "EVALUATION/data", "EVENT/data", "INTERVAL_EVENT/data", "POINT_EVENT/data" -> rm.equals("ITEM_TREE");
            case "ITEM_TREE/items", "CLUSTER/items" -> Set.of("ELEMENT", "CLUSTER").contains(rm);
            case "ELEMENT/value" -> Set.of("DV_BOOLEAN", "DV_COUNT", "DV_TEXT", "DV_CODED_TEXT", "DV_QUANTITY").contains(rm);
            case "DV_CODED_TEXT/defining_code" -> rm.equals("CODE_PHRASE");
            default -> false;
        };
    }

    private void incoming(ObjectNode node, COBJECT object, ObjectNode parent, CATTRIBUTE attribute, String pointer) {
        String name = attribute.getRmAttributeName();
        String rm = object.getRmTypeName();
        String path = parent.get("path").asText();
        node.put("parentId", parent.get("id").asText()).put("attribute", name);
        node.put("path", text((path.equals("/") ? "" : path) + "/" + name + predicate(object), 2048));
        if (!edge(parent.get("rmClass").asText(), name, rm, attribute instanceof CMULTIPLEATTRIBUTE))
            unsafe(node, "attribute", "OPT_ROLE", pointer);
        var existence = counts(attribute.getExistence());
        require(existence.get("max").isInt() && existence.get("max").intValue() <= 1);
        node.set("existence", existence);
        if (attribute instanceof CMULTIPLEATTRIBUTE multiple) {
            var card = multiple.getCardinality();
            var bounds = counts(card.getInterval()).put("ordered", card.getIsOrdered()).put("unique", card.getIsUnique());
            node.set("cardinality", bounds);
            if (bounds.path("max").asInt(-1) == 0) unsafe(node, "cardinality", "OPT_PROHIBITED", pointer);
        } else if (attribute.sizeOfChildrenArray() != 1) {
            node.put("choiceGroup", parent.get("id").asText() + "-choice-" + name);
            unsafe(node, "choiceGroup", "OPT_CHOICE", pointer);
        } else if (node.at("/occurrences/max").asInt(-1) != 1) {
            unsafe(node, "occurrences", "OPT_SINGLE_COUNT", pointer);
        }
        if (existence.get("max").asInt() == 0) unsafe(node, "existence", "OPT_PROHIBITED", pointer);
    }

    // Only check obvious contradictions within one collection. This is not a full AOM/RM validator.
    private static boolean impossible(CMULTIPLEATTRIBUTE attribute) {
        var interval = attribute.getCardinality().getInterval();
        long lower = 0, upper = 0;
        boolean unbounded = false;
        for (var child : attribute.getChildrenArray()) {
            var occurrences = child.getOccurrences();
            lower += occurrences.getLower();
            unbounded |= occurrences.getUpperUnbounded();
            upper += occurrences.getUpper();
        }
        return (!interval.getUpperUnbounded() && lower > interval.getUpper())
                || (!unbounded && upper < interval.getLower());
    }

    private void descend(ObjectNode node, CCOMPLEXOBJECT object, String pointer, Dictionary dictionary) throws Exception {
        int i = 0, order = 0;
        var names = new HashSet<String>();
        var attributes = object.getAttributesArray();
        var paths = new HashMap<String, Integer>();
        for (var a : attributes) {
            String name = a.getRmAttributeName();
            require(name.length() <= 96 && name.matches("[A-Za-z][A-Za-z0-9_]*"));
            if (!names.add(name)) unsafe(node, "attribute", "OPT_DUPLICATE_ATTRIBUTE", pointer);
            for (var child : a.getChildrenArray()) paths.merge(name + predicate(child), 1, Integer::sum);
        }
        for (var a : attributes) {
            String attribute = pointer + "/attributes[" + (++i) + "]";
            if (a.sizeOfChildrenArray() == 0) unsafe(node, "attribute", "OPT_EMPTY_ATTRIBUTE", attribute);
            boolean conflict = a instanceof CMULTIPLEATTRIBUTE multiple && impossible(multiple);
            int j = 0;
            for (var child : a.getChildrenArray()) {
                String location = attribute + "/children[" + (++j) + "]";
                var out = visit(child, node, a, order++, location, dictionary);
                if (conflict) unsafe(out, "cardinality", "OPT_INCONSISTENT_COUNTS", attribute + "/cardinality");
                if (paths.get(a.getRmAttributeName() + predicate(child)) > 1)
                    unsafe(out, "path", "OPT_AMBIGUOUS_PATH", location);
            }
        }
    }

    private ObjectNode visit(COBJECT object, ObjectNode parent, CATTRIBUTE attribute,
                             int order, String pointer, Dictionary dictionary) throws Exception {
        String rm = text(object.getRmTypeName(), 128);
        require(nodes.size() < 512 && rm.matches("[A-Za-z][A-Za-z0-9_]*"));
        String id = "opt-" + (nodes.size() + 1);
        var node = nodes.addObject().put("id", id).put("rmClass", rm).put("order", order);
        node.putObject("semantics").put("status", "unresolved");
        reference(node, pointer);
        node.set("occurrences", counts(object.getOccurrences()));
        if (node.at("/occurrences/max").asInt(-1) == 0) unsafe(node, "occurrences", "OPT_PROHIBITED", pointer);
        if (parent == null) {
            node.put("path", "/");
            if (!"COMPOSITION".equals(rm) || node.at("/occurrences/min").asInt() != 1
                    || node.at("/occurrences/max").asInt(-1) != 1)
                unsafe(node, "root", "OPT_ROOT", pointer);
        } else incoming(node, object, parent, attribute, pointer);

        if (object instanceof CARCHETYPEROOT root) {
            dictionary = new Dictionary(root, node, pointer);
            if (root.isSetTemplateId()) {
                String value = root.getTemplateId().getValue();
                identifier(node, "template_id", value, pointer + "/template_id/value");
                if (!value.equals(opt.getTemplateId().getValue()))
                    loss(node, "templateId", "OPT_COMPONENT_TEMPLATE_ID", pointer + "/template_id/value", false);
            }
        }
        if (!object.getNodeId().isEmpty()) dictionary.describe(node, object.getNodeId(), pointer);
        else if (!rm.startsWith("DV_") && !rm.equals("CODE_PHRASE"))
            unsafe(node, "nodeId", "OPT_MISSING_NODE_ID", pointer + "/node_id");

        if (Set.of("EVALUATION", "OBSERVATION").contains(rm) && !(object instanceof CARCHETYPEROOT))
            unsafe(node, "archetypeId", "OPT_ENTRY_SCOPE", pointer);
        if (object instanceof ARCHETYPESLOT) {
            unsafe(node, "slot", "OPT_UNRESOLVED_SLOT", pointer);
        } else if (object instanceof CDVQUANTITY q && rm.equals("DV_QUANTITY")) {
            quantity(node, q, pointer, dictionary);
        } else if (object instanceof CCODEPHRASE cp && rm.equals("CODE_PHRASE")) {
            codes(node, cp, pointer, dictionary);
        } else if (object instanceof CCOMPLEXOBJECT complex) {
            if (object instanceof TCOMPLEXOBJECT) unsafe(node, "defaultValue", "OPT_TEMPLATE_OBJECT", pointer);
            if (rm.equals("DV_QUANTITY")) unsafe(node, "quantity", "OPT_UNCONSTRAINED_QUANTITY", pointer);
            if (rm.equals("CODE_PHRASE")) unsafe(node, "codes", "OPT_UNCONSTRAINED_CODES", pointer);
            if (rm.startsWith("DV_") && !rm.equals("DV_CODED_TEXT")) {
                if (complex.sizeOfAttributesArray() > 0) unsafe(node, "constraint", "OPT_VALUE_CONSTRAINT", pointer);
            } else if (complex.sizeOfAttributesArray() == 0)
                unsafe(node, "structure", "OPT_EMPTY_BRANCH", pointer);
            if (rm.equals("ELEMENT") || rm.equals("DV_CODED_TEXT")) {
                String requiredAttribute = rm.equals("ELEMENT") ? "value" : "defining_code";
                if (complex.sizeOfAttributesArray() != 1
                        || !requiredAttribute.equals(complex.getAttributesArray(0).getRmAttributeName()))
                    unsafe(node, "attribute", "OPT_ANSWER_STRUCTURE", pointer);
            }
            descend(node, complex, pointer, dictionary);
        } else {
            if (object instanceof CPRIMITIVEOBJECT primitive && primitive.getItem() instanceof CINTEGER item
                    && item.isSetRange()) {
                var x = item.getRange();
                var r = range(x, x.xgetLower(), x.xgetUpper());
                if (!r.isEmpty()) node.set("range", r);
            }
            unsafe(node, "constraint", "OPT_UNSUPPORTED_OBJECT", pointer);
        }
        return node;
    }

    public static void main(String[] args) {
        try {
            var reader = new OptReader(System.in.readNBytes(LIMIT + 1));
            byte[] output = JSON.writeValueAsBytes(reader.result);
            require(output.length <= LIMIT);
            System.out.write(output);
        } catch (Exception e) {
            System.exit(2); // Never disclose input values or parser messages.
        }
    }
}
