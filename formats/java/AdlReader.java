import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.JsonNodeFactory;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.nedap.archie.adl14.*;
import com.nedap.archie.adlparser.ADLParser;
import com.nedap.archie.adlparser.antlr.Adl14Parser;
import com.nedap.archie.adlparser.antlr.AdlParser;
import com.nedap.archie.aom.*;
import com.nedap.archie.aom.utils.ArchetypeParsePostProcessor;
import com.nedap.archie.archetypevalidator.ArchetypeValidator;
import com.nedap.archie.base.MultiplicityInterval;
import com.nedap.archie.rminfo.ArchieRMInfoLookup;
import com.nedap.archie.rminfo.MetaModels;
import com.nedap.archie.rminfo.ReferenceModels;
import java.io.OutputStream;
import java.io.PrintStream;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.*;
import org.antlr.v4.runtime.tree.ParseTree;

/** Isolated, offline reader for standalone ADL definitions. No repository or instance input. */
public final class AdlReader {
    private static final int LIMIT = 1 << 20;
    private static final String RM = "1.1.0";
    private static final String ADL = "2.0.6";
    private static final Set<String> VALUES = Set.of("DV_BOOLEAN", "DV_TEXT", "DV_COUNT", "DV_QUANTITY");
    private final ReferenceModels models = new ReferenceModels(ArchieRMInfoLookup.getInstance());
    private final MetaModels meta = new MetaModels(models, null);
    private final ADL14ConversionConfiguration settings = new ADL14ConversionConfiguration();
    private final ObjectNode result = JsonNodeFactory.instance.objectNode();
    private final ObjectNode model = result.putObject("canonical");
    private final ArrayNode nodes = model.putObject("clinical").putArray("nodes");
    private final ArrayNode losses = result.putArray("losses");
    private final Set<String> codes = new HashSet<>();
    private final Set<String> excluded = new HashSet<>();
    private final boolean legacy, opt;
    private final Archetype source;
    private final String language, artifact;

    private static void require(boolean ok) {
        if (!ok) throw new IllegalArgumentException();
    }

    /** Reject ambiguous keys before relying on maps, which may coalesce duplicates. */
    private static void checkTree(ParseTree tree, int depth) {
        require(depth <= 256);
        // Both parsers otherwise materialise ordered=true when the declaration is absent.
        if (tree instanceof AdlParser.CardinalityContext c) {
            require(c.multiplicity_mod().stream().filter(m -> m.ordering_mod() != null).count() == 1
                    && c.multiplicity_mod().size() <= 2);
        }
        if (tree instanceof Adl14Parser.CardinalityContext c) {
            require(c.multiplicity_mod().stream().filter(m -> m.ordering_mod() != null).count() == 1
                    && c.multiplicity_mod().size() <= 2);
        }
        Set<String> seen = null;
        for (int i = 0; i < tree.getChildCount(); i++) {
            var child = tree.getChild(i);
            String key = switch (child) {
                case AdlParser.Attr_valContext a -> a.odin_object_key().getText();
                case Adl14Parser.Attr_valContext a -> a.odin_object_key().getText();
                case AdlParser.Keyed_objectContext k -> k.primitive_value().getText();
                case Adl14Parser.Keyed_objectContext k -> k.primitive_value().getText();
                default -> null;
            };
            if (key != null) {
                if (seen == null) seen = new HashSet<>();
                require(!key.contains("\\") && seen.add(key));
            }
            checkTree(child, depth + 1);
        }
    }

    private Archetype parse14(String text) throws Exception {
        var parser = new ADL14Parser(meta);
        parser.setLogEnabled(false);
        settings.setAllowDuplicateFieldNames(false);
        settings.setRmRelease(RM);
        var a = parser.parse(text, settings);
        require(parser.getErrors().hasNoMessages() && parser.getTree().EOF() != null);
        var tree = parser.getTree().archetype();
        checkTree(tree, 0);
        require(tree.meta_data().getText().equals("(adl_version=1.4)")
                && tree.specialization_section() == null && tree.rules_section() == null
                && tree.concept_section().AT_CODE().getText().equals(a.getDefinition().getNodeId())
                && tree.ARCHETYPE_HRID().getText().equals(a.getArchetypeId().getFullId()));
        var terms = tree.terminology_section().odin_text().attr_vals().attr_val();
        require(terms.size() == 1 && terms.getFirst().odin_object_key().getText().equals("term_definitions"));
        require("1.4".equals(a.getAdlVersion()) && a.getRmRelease() == null);
        return a;
    }

    private Archetype parse2(String text) throws Exception {
        var parser = new ADLParser(meta);
        parser.setLogEnabled(false);
        var a = parser.parse(text);
        var tree = parser.getTree();
        require(parser.getErrors().hasNoErrors() && tree.EOF() != null);
        checkTree(tree, 0);
        var adl = tree.archetype();
        var template = tree.operationalTemplate();
        if (opt) {
            require(a instanceof OperationalTemplate && template != null && !a.isDifferential()
                    && template.specializationSection() == null && template.rulesSection() == null
                    && template.rmOverlaySection() == null);
            // Archie 3.13.0 flags ODIN <> as ambiguous. Admit only the empty dictionary,
            // with exactly this warning on its final token, in a single-archetype OPT.
            var section = template.componentTerminologiesSection();
            require(section.getText().strip().equals("component_terminologiescomponent_terminologies=<>"));
            int token = section.getStop().getTokenIndex();
            var warnings = parser.getErrors().getWarnings();
            require(warnings.size() == 1 && warnings.getFirst().getMessage().equals(
                    "FULL AMBIGUITY: " + token + "-" + token + ", exact: false, input: >"));
            var t = (OperationalTemplate) a;
            require((t.getComponentTerminologies() == null || t.getComponentTerminologies().isEmpty())
                    && t.getTerminologyExtracts().isEmpty());
        } else {
            require(a.getClass() == AuthoredArchetype.class && adl != null && a.isDifferential()
                    && adl.specializationSection() == null && adl.rulesSection() == null
                    && adl.rmOverlaySection() == null && parser.getErrors().hasNoMessages());
        }
        var header = opt ? template.metaData() : adl.metaData();
        var hrid = opt ? template.ARCHETYPE_HRID() : adl.ARCHETYPE_HRID();
        var terminology = opt ? template.terminologySection() : adl.terminologySection();
        var terms = terminology.odin_text().attr_vals().attr_val();
        require(terms.size() == 1 && terms.getFirst().odin_object_key().getText().equals("term_definitions"));
        var fields = new HashSet<String>();
        for (var field : header.metaDataItem()) require(fields.add(field.getText()));
        require(fields.remove("adl_version=" + ADL) && fields.remove("rm_release=" + RM));
        require(fields.isEmpty() || fields.equals(Set.of("generated")));
        require(hrid.getText().equals(a.getArchetypeId().getFullId())
                && ADL.equals(a.getAdlVersion()) && RM.equals(a.getRmRelease()));
        return a;
    }

    /** Validation copy only. Never export generated id codes or a fabricated release as source data. */
    private Archetype validationCopy() {
        var copy = source.clone();
        if (legacy) {
            copy.setAdlVersion(ADL);
            copy.setRmRelease(RM);
            var hrid = copy.getArchetypeId();
            hrid.setReleaseVersion(hrid.getReleaseVersion() + ".0.0");
            meta.selectModel(copy);
            new ADL14DescriptionConverter().convert(copy);
            new ADL14DefaultMultiplicitiesSetter(meta).setDefaults(copy);
            var conversion = new ADL2ConversionResult(copy);
            new ADL14NodeIDConverter(meta, copy, null, settings, null, conversion).convert();
            require(!conversion.getLog().hasErrorsOrWarnings());
            ArchetypeParsePostProcessor.fixArchetype(copy);
        }
        return copy;
    }

    private static String checked(String s, int limit) {
        require(s != null && s.length() <= limit && s.codePoints().noneMatch(Character::isISOControl)
                && s.codePoints().anyMatch(c -> c > 32 && c != 0xfeff && !Character.isSpaceChar(c)));
        return s;
    }

    private static ObjectNode bounds(MultiplicityInterval interval) {
        require(!interval.isLowerUnbounded() && interval.isLowerIncluded() && interval.getLower() >= 0);
        var b = JsonNodeFactory.instance.objectNode().put("min", interval.getLower());
        if (interval.isUpperUnbounded()) return b.putNull("max");
        require(interval.isUpperIncluded() && interval.getUpper() >= interval.getLower());
        return b.put("max", interval.getUpper());
    }

    private void loss(ObjectNode n, String field, String code, boolean unsafe) {
        String id = n.get("id").asText();
        losses.addObject().put("sourceId", id).put("property", field).put("code", code)
                .put("pointer", n.get("path").asText()).put("required", unsafe).put("document", "source");
        if (unsafe) excluded.add(id);
    }

    private void labels(ObjectNode n, String code, boolean required) {
        var semantics = n.putObject("semantics").put("status", "unresolved");
        if (code == null) {
            require(legacy && !required);
            return;
        }
        require(code.matches(legacy ? "at[0-9]{4}" : "id[1-9][0-9]{0,8}") && codes.add(code));
        n.put("nodeId", code);
        var terms = source.getTerminology().getTermDefinitions();
        var original = terms.get(language).get(code);
        if (original == null) {
            require(!required);
            return;
        }
        semantics.put("description", checked(original.getDescription(), 1024));
        var translations = n.putArray("labels");
        var languages = new TreeSet<>(terms.keySet());
        languages.remove(language);
        var sorted = new ArrayList<>(languages);
        sorted.addFirst(language);
        for (var lang : sorted) {
            var term = terms.get(lang).get(code);
            String label = checked(term.getText(), 2048);
            var t = translations.addObject().put("language", lang).put("text", label);
            String prefix = legacy ? "ontology" : "terminology";
            t.putArray("sourceRefs").addObject().put("sourceId", "source").put("syntax", "opaque")
                    .put("pointer", prefix + "/term_definitions[" + lang + "]/" +
                            (legacy ? "items" : "") + "[" + code + "]/text");
            semantics.withArray("terms").addObject().put("scope", "local").put("code", code)
                    .put("language", lang).put("archetypeId", artifact).put("display", label)
                    .put("purpose", "concept").put("status", "unresolved");
        }
    }

    private void checkCollection(CAttribute attribute) {
        if (attribute.getCardinality() == null) return;
        var card = attribute.getCardinality().getInterval();
        long lower = 0, upper = 0;
        boolean open = false;
        for (var child : attribute.getChildren()) {
            var count = child.getOccurrences();
            if (count == null) return; // All implicit counts are marked unsafe during traversal.
            lower += count.getLower();
            if (count.isUpperUnbounded()) open = true;
            else upper += count.getUpper();
        }
        require((open || upper >= card.getLower()) && (card.isUpperUnbounded() || lower <= card.getUpper()));
        if (legacy) {
            // ADL 1.4 §5.3.4 VCOC is stricter than ADL2 §4.3.4.2.
            require(lower >= card.getLower() && (card.isUpperUnbounded() || !open && upper <= card.getUpper()));
        }
    }

    private ObjectNode visit(CObject object, ObjectNode parent, int order, int depth) {
        require(depth <= 24 && nodes.size() < 1024);
        String rm = object.getRmTypeName();
        String path = checked(object.getPath(), 2048);
        String id = "c" + (nodes.size() + 1);
        var n = nodes.addObject().put("id", id).put("rmClass", rm)
                .put("archetypeId", artifact).put("path", path).put("order", order);
        n.putArray("sourceRefs").addObject().put("sourceId", "source").put("pointer", path)
                .put("syntax", "archetype-path");
        require(object.getSiblingOrder() == null && !Boolean.TRUE.equals(object.getDeprecated()));
        if (object.getOccurrences() != null) n.set("occurrences", bounds(object.getOccurrences()));
        if (parent == null) {
            var count = object.getOccurrences();
            require(count == null || !count.isUpperUnbounded() && count.getLower() == 1 && count.getUpper() == 1);
        } else {
            var a = object.getParent();
            n.put("parentId", parent.get("id").asText()).put("attribute", a.getRmAttributeName());
            if (a.getExistence() != null) n.set("existence", bounds(a.getExistence()));
            var c = a.getCardinality();
            if (c != null) n.set("cardinality", bounds(c.getInterval())
                    .put("ordered", c.isOrdered()).put("unique", c.isUnique()));
            if (a.getExistence() == null || object.getOccurrences() == null || (a.isMultiple() && c == null))
                loss(n, "implicitBounds", "ADL_IMPLICIT_LIMITS", true);
            if (object.isProhibited() || a.isProhibited()) {
                require(!opt);
                loss(n, "prohibition", "ADL_PROHIBITED", true);
            }
        }
        labels(n, object.getNodeId(), !rm.startsWith("DV_"));
        if (object instanceof ArchetypeSlot) {
            require(!opt);
            loss(n, "slot", "ADL_UNRESOLVED_SLOT", true);
            excluded.add("c1");
            return n;
        }
        // A proxy or external archetype root cannot safely become a plain containment edge.
        require(object.getClass() == CComplexObject.class);
        var complex = (CComplexObject) object;
        if (complex.hasDefaultValue() || !complex.getAttributeTuples().isEmpty()) {
            loss(n, "valueConstraint", "ADL_DEFAULT_OR_TUPLE", true);
            return n;
        }
        String expected = switch (rm) {
            case "EVALUATION" -> "data";
            case "ITEM_TREE", "CLUSTER" -> "items";
            case "ELEMENT" -> "value";
            default -> null;
        };
        var attrs = object.getAttributes();
        if (expected == null) {
            if (!VALUES.contains(rm)) loss(n, "valueType", "ADL_UNSUPPORTED_TYPE", true);
            if (!attrs.isEmpty()) loss(n, "valueConstraint", "ADL_CONSTRAINED_VALUE", true);
            return n;
        }
        if (attrs.size() != 1 || !expected.equals(attrs.getFirst().getRmAttributeName())) {
            loss(n, "attributes", "ADL_UNSUPPORTED_ATTRIBUTES", true);
            return n;
        }
        var attr = attrs.getFirst();
        require(attr.getDifferentialPath() == null && attr.isMultiple() == expected.equals("items"));
        var children = attr.getChildren();
        if (children.isEmpty() || !attr.isMultiple() && children.size() != 1) {
            loss(n, "alternatives", "ADL_UNRESOLVED_CHOICE", true);
            return n;
        }
        if (attr.isMultiple()) checkCollection(attr);
        int index = 0;
        for (var child : children) {
            var nested = visit(child, n, index++, depth + 1);
            if (rm.equals("ELEMENT") && excluded.contains(nested.get("id").asText()))
                excluded.add(n.get("id").asText());
        }
        return n;
    }

    private AdlReader(String kind, byte[] bytes) throws Exception {
        require(bytes.length > 0 && bytes.length <= LIMIT && Set.of("adl14", "adl2", "opt2").contains(kind));
        String text = StandardCharsets.UTF_8.newDecoder().decode(ByteBuffer.wrap(bytes)).toString();
        require(text.indexOf(0) < 0 && RM.equals(ArchieRMInfoLookup.RM_VERSION));
        legacy = kind.equals("adl14");
        opt = kind.equals("opt2");
        source = legacy ? parse14(text) : parse2(text);
        artifact = checked(source.getArchetypeId().getFullId(), 256);
        require(artifact.matches("openEHR-EHR-EVALUATION[.][a-z][a-z0-9_]*[.]v[0-9]+"
                        + (legacy ? "" : "[.][0-9]+[.][0-9]+"))
                && "EVALUATION".equals(source.getDefinition().getRmTypeName())
                && !source.isSpecialized() && source.getParentArchetypeId() == null
                && source.getRules() == null && source.getRmOverlay() == null
                && source.getDescription() != null);
        var dictionary = source.getTerminology();
        require(dictionary.getConceptCode().equals(source.getDefinition().getNodeId())
                && dictionary.getTermBindings().isEmpty() && dictionary.getValueSets().isEmpty()
                && dictionary.getTerminologyExtracts().isEmpty());
        language = source.getOriginalLanguage().getCodeString();
        require("ISO_639-1".equals(source.getOriginalLanguage().getTerminologyId()));
        var languages = dictionary.getTermDefinitions().keySet();
        require(languages.contains(language) && languages.size() <= 16);
        var translations = new HashSet<>(languages);
        translations.remove(language);
        require(translations.equals(source.getTranslations().keySet())
                && languages.equals(source.getDescription().getDetails().keySet()));
        for (String lang : languages) {
            require(lang.matches("[a-z]{2}") && dictionary.getTermDefinitions().get(lang).keySet()
                    .equals(dictionary.getTermDefinitions().get(language).keySet()));
            var declared = lang.equals(language) ? source.getOriginalLanguage()
                    : source.getTranslations().get(lang).getLanguage();
            var detail = source.getDescription().getDetails().get(lang).getLanguage();
            require(lang.equals(declared.getCodeString()) && lang.equals(detail.getCodeString())
                    && "ISO_639-1".equals(declared.getTerminologyId())
                    && "ISO_639-1".equals(detail.getTerminologyId()));
        }
        String hash = HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(bytes));
        model.put("schemaVersion", "0.1.0").put("id", kind + "-" + hash.substring(0, 24)).put("version", "0.1.0");
        model.putArray("sources").addObject().put("id", "source").put("format", opt ? "openEHR-OPT" : "openEHR-ADL")
                .put("version", source.getAdlVersion()).put("artifactId", artifact)
                .put("artifactVersion", source.getArchetypeId().getReleaseVersion()).put("sha256", hash);
        for (String key : List.of("dependencies", "bindings", "context", "constructs", "expressions"))
            model.putArray(key);
        model.putObject("form").putArray("items");
        var root = visit(source.getDefinition(), null, 0, 0);
        var validation = new ArchetypeValidator(models).validate(validationCopy());
        require(validation.passes() && !validation.hasWarningsOrErrors() && validation.getFlattened() != null);
        model.putObject("metadata").put("language", language).put("status", "draft").set("title", root.get("labels"));
        loss(root, "metadata", "ADL_SOURCE_METADATA", false);
        if (languages.size() > 1) loss(root, "descriptions", "ADL_TRANSLATED_DESCRIPTIONS", false);
        if (legacy) loss(root, "rmRelease", "ADL14_RM_UNDECLARED", false);
        if (opt) loss(root, "componentTerminologies", "OPT2_EMPTY_MAP_AMBIGUITY", false);
        var omitted = result.putArray("excluded");
        for (var n : nodes) {
            String id = n.get("id").asText();
            if (excluded.contains(n.path("parentId").asText())) excluded.add(id);
            if (excluded.contains(id)) omitted.add(id);
        }
        result.put("blocked", excluded.contains(root.get("id").asText()));
    }

    static ObjectNode read(String kind, byte[] bytes) throws Exception {
        return new AdlReader(kind, bytes).result;
    }

    public static void main(String[] args) {
        // Third-party parser diagnostics can include source text.
        var output = System.out;
        var discard = new PrintStream(OutputStream.nullOutputStream());
        System.setErr(discard);
        System.setOut(discard);
        try {
            require(args.length == 1);
            var parsed = read(args[0], System.in.readNBytes(LIMIT + 1));
            output.write(parsed.toString().getBytes(StandardCharsets.UTF_8));
            output.flush();
        } catch (Exception | StackOverflowError refused) {
            System.exit(2);
        }
    }
}
