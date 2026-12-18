import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.nedap.archie.adlparser.ADLParseException;
import com.nedap.archie.adlparser.ADLParser;
import com.nedap.archie.aom.*;
import com.nedap.archie.aom.terminology.ArchetypeTerm;
import com.nedap.archie.aom.terminology.ArchetypeTerminology;
import com.nedap.archie.archetypevalidator.ArchetypeValidator;
import com.nedap.archie.archetypevalidator.ErrorType;
import com.nedap.archie.base.Cardinality;
import com.nedap.archie.base.MultiplicityInterval;
import com.nedap.archie.base.terminology.TerminologyCode;
import com.nedap.archie.rminfo.ArchieRMInfoLookup;
import com.nedap.archie.rminfo.MetaModels;
import com.nedap.archie.rminfo.ReferenceModels;
import com.nedap.archie.serializer.adl.ADLArchetypeSerializer;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.*;
import java.util.regex.Pattern;

/** Internal stage of reverse-archetype.py. Consumes only a replay-verified reverse result. */
final class Draft {
    private static final String ADL_VERSION = "2.0.6";
    private static final String RM_VERSION = ArchieRMInfoLookup.RM_VERSION;
    private static final Set<String> VALUES = Set.of("DV_TEXT", "DV_BOOLEAN", "DV_COUNT", "DV_QUANTITY");
    private static final Map<String, String> PURPOSE = Map.of(
        "en", "Generated draft for review only. No clinical approval.",
        "nb", "Generert utkast kun for vurdering. Ingen klinisk godkjenning.",
        "nn", "Generert utkast berre for vurdering. Inga klinisk godkjenning.");
    private final ReferenceModels models = new ReferenceModels(ArchieRMInfoLookup.getInstance());
    private final Map<String, List<JsonNode>> children = new HashMap<>();
    private final Map<String, ArchetypeTerm> terms = new LinkedHashMap<>();
    private final JsonNode root;
    private final String sourceHash, canonicalHash, optHash, language, hrid;
    private int objects;

    private static void require(boolean ok) {
        if (!ok) throw new IllegalArgumentException();
    }

    private Draft(JsonNode result) {
        JsonNode report = result.required("report");
        JsonNode canonical = result.required("canonical");
        require(report.path("mode").asText().equals("extended") && report.path("status").asText().equals("review"));
        require(report.path("strategy").asText().equals("generic-storage"));
        require(canonical.at("/metadata/status").asText().equals("draft"));
        require(result.at("/opt/status").asText().equals("draft"));
        sourceHash = report.at("/source/sha256").asText();
        canonicalHash = report.required("canonicalSha256").asText();
        optHash = result.at("/opt/sha256").asText();
        for (String s : List.of(sourceHash, canonicalHash, optHash)) require(s.matches("[a-f0-9]{64}"));
        require(sourceHash.equals(canonical.at("/sources/0/sha256").asText()));
        language = canonical.at("/metadata/language").asText().toLowerCase(Locale.ROOT);
        require(PURPOSE.containsKey(language));
        for (JsonNode n : canonical.at("/clinical/nodes")) {
            require(n.at("/semantics/status").asText().equals("unresolved"));
            children.computeIfAbsent(n.path("parentId").asText(), k -> new ArrayList<>()).add(n);
        }
        // An entry archetype starts at EVALUATION. COMPOSITION.content belongs to the OPT.
        JsonNode composition = children.get("").getFirst();
        require(children.get("").size() == 1 && composition.path("rmClass").asText().equals("COMPOSITION"));
        var entries = children.get(composition.required("id").asText());
        root = entries.getFirst();
        require(entries.size() == 1 && root.path("rmClass").asText().equals("EVALUATION"));
        String id = "openEHR-EHR-EVALUATION.bridge_draft_" + sourceHash.substring(0, 16) + ".v0";
        require(root.path("archetypeId").asText().equals(id));
        hrid = id + ".1.0";
    }

    private List<JsonNode> nested(JsonNode node) {
        return children.getOrDefault(node.required("id").asText(), List.of());
    }

    private static MultiplicityInterval bounds(JsonNode limits) {
        int min = limits.required("min").intValue();
        JsonNode max = limits.required("max");
        return max.isNull() ? MultiplicityInterval.createUpperUnbounded(min)
                            : MultiplicityInterval.createBounded(min, max.intValue());
    }

    private CComplexObject definition(JsonNode node) {
        CComplexObject object = new CComplexObject();
        String rm = node.required("rmClass").asText();
        object.setRmTypeName(rm);
        object.setNodeId("id" + (++objects));
        if (node != root) object.setOccurrences(bounds(node.required("occurrences")));
        var items = nested(node);
        if (VALUES.contains(rm)) {
            require(items.isEmpty());
            return object;
        }
        require(!items.isEmpty() && Set.of("EVALUATION", "ITEM_TREE", "CLUSTER", "ELEMENT").contains(rm));
        String label = node.at("/labels/0/text").asText();
        require(node.path("labels").size() == 1 && language.equalsIgnoreCase(node.at("/labels/0/language").asText()));
        // Archie copies the rubric into an ADL line comment as well as an ODIN string.
        require(!label.isBlank() && !label.matches("(?s).*[\\p{Cc}\\p{Zl}\\p{Zp}].*"));
        terms.put(object.getNodeId(), new ArchetypeTerm(object.getNodeId(), label,
                  "OPT 1.4 " + node.required("nodeId").asText()));
        // The replayed generic model has one outgoing RM attribute per non-leaf object.
        JsonNode first = items.getFirst();
        var attribute = new CAttribute(first.required("attribute").asText());
        attribute.setExistence(bounds(first.required("existence")));
        if (first.has("cardinality")) {
            JsonNode limits = first.get("cardinality");
            var cardinality = new Cardinality();
            require(limits.required("ordered").booleanValue() && !limits.required("unique").booleanValue());
            cardinality.setInterval(bounds(limits));
            cardinality.setOrdered(limits.required("ordered").booleanValue());
            cardinality.setUnique(limits.required("unique").booleanValue());
            attribute.setMultiple(true);
            attribute.setCardinality(cardinality);
        }
        object.addAttribute(attribute);
        for (JsonNode child : items) attribute.addChild(definition(child));
        return object;
    }

    private String serialize() {
        var a = new AuthoredArchetype();
        a.setArchetypeId(new ArchetypeHRID(hrid));
        a.setAdlVersion(ADL_VERSION);
        a.setRmRelease(RM_VERSION);
        a.setGenerated(true);
        a.setDifferential(true);
        a.setOriginalLanguage(TerminologyCode.createFromString("ISO_639-1", null, language));
        var description = new ResourceDescription();
        description.getOriginalAuthor().put("generator", "openEHR bridge");
        description.setLifecycleState(TerminologyCode.createFromString("openehr", null, "unmanaged"));
        description.getOtherDetails().put("status", "draft");
        description.getOtherDetails().put("source_sha256", sourceHash);
        description.getOtherDetails().put("canonical_sha256", canonicalHash);
        description.getOtherDetails().put("opt_sha256", optHash);
        var detail = new ResourceDescriptionItem();
        detail.setLanguage(a.getOriginalLanguage());
        detail.setPurpose(PURPOSE.get(language));
        description.getDetails().put(language, detail);
        a.setDescription(description);
        a.setDefinition(definition(root));
        var terminology = new ArchetypeTerminology();
        terminology.setConceptCode("id1");
        terminology.setOriginalLanguage(language);
        terminology.getTermDefinitions().put(language, terms);
        a.setTerminology(terminology);
        return normalized(a);
    }

    // Archie omits its ordered default. Ehrtslib leaves that flag unset without the keyword.
    // Match only the generated items constraint line, never a label or comment.
    private static String normalized(Archetype a) {
        return ADLArchetypeSerializer.serialize(a).replaceAll(
                "(?m)^( +items existence matches \\{(?:0\\.\\.1|1)} cardinality matches \\{1\\.\\.\\*)} matches \\{$",
                "$1; ordered} matches {");
    }

    private ADLParser parser() {
        var p = new ADLParser(new MetaModels(models, null));
        p.setLogEnabled(false);
        return p;
    }

    private Archetype parse(String text) throws ADLParseException {
        var p = parser();
        Archetype parsed = p.parse(text);
        require(p.getErrors().hasNoMessages());
        return parsed;
    }

    private static void compareInterval(JsonNode limits, MultiplicityInterval actual) {
        require(limits.required("min").intValue() == actual.getLower());
        JsonNode max = limits.required("max");
        require(max.isNull() == actual.isUpperUnbounded());
        if (!max.isNull()) require(max.intValue() == actual.getUpper());
    }

    /** Compare parsed constraints directly to the canonical rows, including each sibling's edge. */
    private int compare(JsonNode expected, CObject parsed, int index) {
        require(expected.required("rmClass").asText().equals(parsed.getRmTypeName()));
        require(parsed.getNodeId().equals("id" + index));
        if (expected != root) compareInterval(expected.required("occurrences"), parsed.getOccurrences());
        var items = nested(expected);
        require(parsed.getAttributes().size() == (items.isEmpty() ? 0 : 1));
        if (items.isEmpty()) return index;
        var term = parsed.getTerm();
        require(expected.at("/labels/0/text").asText().equals(term.getText()));
        require(term.getDescription().equals("OPT 1.4 " + expected.required("nodeId").asText()));
        var attr = parsed.getAttributes().getFirst();
        require(attr.getChildren().size() == items.size());
        for (int i = 0; i < items.size(); i++) {
            var item = items.get(i);
            // Omitted source siblings may leave gaps in the original form order.
            require(i == 0 || items.get(i - 1).required("order").intValue() < item.required("order").intValue());
            require(item.required("attribute").asText().equals(attr.getRmAttributeName()));
            compareInterval(item.required("existence"), attr.getExistence());
            Cardinality c = attr.getCardinality();
            require(item.has("cardinality") == attr.isMultiple() && attr.isMultiple() == (c != null));
            if (c != null) {
                var requested = item.get("cardinality");
                compareInterval(requested, c.getInterval());
                require(requested.required("ordered").booleanValue() == c.isOrdered());
                require(requested.required("unique").booleanValue() == c.isUnique());
            }
            index = compare(item, attr.getChildren().get(i), index + 1);
        }
        return index;
    }

    private Archetype validate(String text) throws ADLParseException {
        var parsed = parse(text);
        var validation = new ArchetypeValidator(models).validate(parsed);
        require(validation.passes() && !validation.hasWarningsOrErrors() && validation.getFlattened() != null);
        return parsed;
    }

    private void controls(String text) throws ADLParseException {
        var p = parser();
        try {
            p.parse(text.substring(text.indexOf("language")));
            require(p.getErrors().hasErrors());
        } catch (ADLParseException syntaxError) {
            require(p.getErrors().hasErrors());
        }
        var validator = new ArchetypeValidator(models);
        var value = Pattern.compile("(?m)^ +(?<rm>DV_[A-Z]+)\\[").matcher(text);
        require(value.find());
        String badRm = text.substring(0, value.start("rm")) + "ITEM_TREE" + text.substring(value.end("rm"));
        var wrongType = validator.validate(parse(badRm));
        require(!wrongType.passes() && wrongType.getErrors().stream().anyMatch(e -> e.getType() == ErrorType.VCORMT));
        var missing = validator.validate(parse(text.replace("[\"id3\"]", "[\"id99999\"]")));
        require(!missing.passes() && missing.getErrors().stream().anyMatch(e -> e.getType() == ErrorType.VATID));
        String replacement = value.group("rm").equals("DV_TEXT") ? "DV_BOOLEAN" : "DV_TEXT";
        var changed = validate(text.substring(0, value.start("rm")) + replacement + text.substring(value.end("rm")));
        try {
            compare(root, changed.getDefinition(), 1);
        } catch (IllegalArgumentException expected) {
            return;
        }
        throw new IllegalStateException("Changed answer type escaped comparison");
    }

    public static void main(String[] args) throws Exception {
        var mapper = new ObjectMapper();
        var draft = new Draft(mapper.readTree(System.in));
        String text = draft.serialize();
        var parsed = draft.validate(text);
        require(draft.compare(draft.root, parsed.getDefinition(), 1) == draft.objects);
        require(text.equals(normalized(parsed)));
        byte[] adl = text.getBytes(StandardCharsets.UTF_8);
        if (args.length == 0) {
            System.out.write(adl);
        } else {
            draft.controls(text);
            var evidence = mapper.createObjectNode();
            evidence.put("sourceSha256", draft.sourceHash).put("canonicalSha256", draft.canonicalHash)
                    .put("optSha256", draft.optHash).put("archetypeId", draft.hrid)
                    .put("adlSha256", HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(adl)))
                    .put("archie", "3.13.0").put("adlVersion", ADL_VERSION).put("rmRelease", RM_VERSION)
                    .put("objectsChecked", draft.objects).put("termsChecked", draft.terms.size())
                    .put("syntax", "passed").put("aomAndRm", "passed").put("stableNormalizedSerialization", true)
                    .put("clinicalEquivalence", "not-assessed");
            evidence.putObject("negativeControls")
                    .put("missingHeader", "syntax-error").put("invalidValueType", "VCORMT")
                    .put("missingTerm", "VATID").put("changedValueType", "comparison-rejected");
            mapper.writerWithDefaultPrettyPrinter().writeValue(System.out, evidence);
        }
    }
}
