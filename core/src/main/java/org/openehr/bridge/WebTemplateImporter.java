package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.JsonNodeFactory;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.util.*;
import java.util.regex.Pattern;

/** Bounded Web Template 2.3 adapter. RM constraints absent from WT are never synthesized. */
public final class WebTemplateImporter {
    public record Result(ObjectNode model, List<ConversionIssue> issues) {}
    private record Parent(String clinicalId, String itemId, String webPath, String aqlPath, boolean projected) {}

    private static final JsonNodeFactory JSON = JsonNodeFactory.instance;
    private static final Set<String> ENVELOPE = Set.of("templateId", "version", "defaultLanguage", "languages", "tree");
    private static final Set<String> FIELDS = Set.of("id", "nodeId", "name", "localizedName", "localizedNames",
        "localizedDescriptions", "rmType", "min", "max", "aqlPath", "inputs", "children", "termBindings",
        "inContext", "dependsOn");
    private static final Set<String> GROUPS = Set.of("COMPOSITION", "OBSERVATION", "EVALUATION", "CLUSTER",
        "EVENT", "SECTION");
    private static final Map<String, String> INPUTS = Map.of("DV_BOOLEAN","BOOLEAN","DV_TEXT","TEXT","DV_COUNT","INTEGER");
    private static final Map<String, String> QUESTIONS = Map.of("DV_BOOLEAN","boolean","DV_TEXT","text",
        "DV_COUNT","integer","DV_QUANTITY","quantity");
    private static final Pattern SEGMENT = Pattern.compile("[a-zA-Z_][a-zA-Z0-9_]*(?:\\[[a-zA-Z0-9_.-]+])?");
    private static final Pattern LANGUAGE = Pattern.compile("[A-Za-z]{2,8}(?:-[A-Za-z0-9]{1,8})*");

    private final ObjectNode model = JSON.objectNode();
    private final ArrayNode nodes = model.putObject("clinical").putArray("nodes");
    private final ArrayNode items = model.putObject("form").putArray("items");
    private final ArrayNode bindings = model.putArray("bindings");
    private final ArrayNode constructs = model.putArray("constructs");
    private final ArrayNode context = model.putArray("context");
    private final List<ConversionIssue> issues = new ArrayList<>();
    private final Set<String> webPaths = new HashSet<>(), aqlPaths = new HashSet<>();
    private final Set<String> languages = new LinkedHashSet<>();
    private final String templateId, language;
    private final ObjectNode source;
    private final boolean unknownEnvelope;

    public static Result importTemplate(byte[] bytes) {
        require(bytes != null && bytes.length <= 256 * 1024);
        return new WebTemplateImporter(bytes).read();
    }

    private WebTemplateImporter(byte[] bytes) {
        JsonNode parsed = JsonIO.parseWebTemplate(bytes);
        require(parsed.isObject() && "2.3".equals(parsed.path("version").textValue()));
        source = (ObjectNode) parsed;
        templateId = text(source.path("templateId"), 256);
        language = text(source.path("defaultLanguage"), 48);
        require(source.path("languages").isArray() && source.path("languages").size() <= 32);
        Set<String> tags = new HashSet<>();
        for (JsonNode value : source.path("languages")) {
            String tag = text(value, 48);
            require(LANGUAGE.matcher(tag).matches() && tags.add(tag.toLowerCase(Locale.ROOT)));
            languages.add(tag);
        }
        require(languages.contains(language));
        unknownEnvelope = !only(source, ENVELOPE);
        String digest = Bridge.sha256(bytes);
        model.put("schemaVersion","0.1.0").put("id","wt-" + digest).put("version","0.1.0");
        model.putArray("sources").addObject().put("id","wt").put("format","openEHR-WebTemplate")
            .put("version","2.3").put("sha256",digest).put("artifactId",templateId);
        model.putArray("dependencies");
        model.putArray("expressions");
    }

    private Result read() {
        visit(source.path("tree"), null, "/tree", 0, 1);
        ArrayNode title = (ArrayNode) nodes.get(0).get("labels");
        require(title != null);
        model.putObject("metadata").put("language",language).put("status","draft").set("title",title.deepCopy());
        require(model.toString().getBytes(StandardCharsets.UTF_8).length <= JsonIO.MAX_BYTES);
        if (!Bridge.validate("model", model).isEmpty()) throw new IllegalArgumentException("invalid-canonical-model");
        return new Result(model, List.copyOf(issues));
    }

    /** Traverse every clinical node, including whole subtrees omitted from the form. */
    private boolean visit(JsonNode raw, Parent parent, String pointer, int order, int depth) {
        require(raw.isObject() && nodes.size() < 256 && depth <= 16);
        String localId = text(raw.path("id"), 80);
        String rm = text(raw.path("rmType"), 128);
        require(localId.matches("[A-Za-z0-9_][A-Za-z0-9_.-]*") && rm.matches("[A-Z][A-Z0-9_]*"));
        int min = count(raw.path("min"), 0), max = count(raw.path("max"), -1);
        require(max == -1 || max >= min);
        boolean root = parent == null;
        require(root == rm.equals("COMPOSITION") && (!root || min == 1 && max == 1));
        String path = root ? localId : parent.webPath() + "/" + localId;
        require(webPaths.add(path));
        require(raw.path("aqlPath").isTextual());
        String aql = raw.path("aqlPath").textValue();
        require(aql.length() <= 2048 && aqlPaths.add(aql));
        if (root) require(aql.isEmpty());
        else {
            require(aql.startsWith(parent.aqlPath() + "/"));
            for (String part : aql.substring(1).split("/", -1)) require(SEGMENT.matcher(part).matches());
        }
        String nodeId = raw.has("nodeId") ? raw.get("nodeId").textValue() : "";
        require(nodeId != null && nodeId.matches("[a-zA-Z0-9_.-]{0,256}"));
        require(!raw.has("children") || raw.get("children").isArray());
        require(!raw.has("inContext") || raw.get("inContext").isBoolean());
        if (raw.has("inputs")) {
            require(raw.get("inputs").isArray());
            for (JsonNode input : raw.get("inputs")) require(input.isObject());
        }
        if (raw.has("termBindings")) require(raw.get("termBindings").isObject());
        if (raw.has("dependsOn")) {
            require(raw.get("dependsOn").isArray());
            for (JsonNode dep : raw.get("dependsOn")) text(dep, 256);
        }

        // Retain the discovery PoC's link identity, independent of labels and sibling positions.
        String key = JSON.arrayNode().add(templateId).add(path).add(nodeId).add(rm).add(aql).toString();
        String hash = Bridge.sha256(key.getBytes(StandardCharsets.UTF_8)).substring(0,32);
        String id = "c-" + hash, itemId = "f-" + hash;
        ObjectNode node = nodes.addObject().put("id",id).put("rmClass",rm).put("order",order);
        if (!root) node.put("parentId",parent.clinicalId()).put("path",aql);
        if (!nodeId.isEmpty()) node.put("nodeId",nodeId);
        if (nodeId.startsWith("openEHR-EHR-" + rm + ".")) node.put("archetypeId",nodeId);
        node.putObject("semantics").put("status","unresolved");
        ObjectNode occurs = node.putObject("occurrences").put("min",min);
        if (max == -1) occurs.putNull("max"); else occurs.put("max",max);
        ArrayNode refs = node.putArray("sourceRefs");
        locator(refs,pointer,"json-pointer");
        locator(refs,path,"web-template-path");
        locator(refs,aql,"aql-path");
        ArrayNode labels = labels(raw);
        if (!labels.isEmpty()) node.set("labels",labels);

        boolean group = GROUPS.contains(rm);
        boolean inContext = raw.path("inContext").asBoolean() || rm.equals("EVENT_CONTEXT");
        boolean required = min > 0;
        boolean projected = root ? !unknownEnvelope : parent.projected();
        if (root) {
            retain(node, source, "tree", "wt-envelope", "", unknownEnvelope);
            issue(id,"rmClass","WEB_TEMPLATE_RM_INCOMPLETE",pointer,true);
            if (unknownEnvelope) issue(id,"constructIds","WT_UNSUPPORTED_FIELD","",true);
        } else if (!projected) {
            issue(id,"parentId","WT_ANCESTOR_OMITTED",pointer,required);
        }
        boolean extra = !only(raw,FIELDS);
        retain(node,raw,"children","raw-" + hash,pointer,extra);
        if (extra) {
            issue(id,"constructIds","WT_UNSUPPORTED_FIELD",pointer,true);
            projected = false;
        }
        if (inContext) {
            ObjectNode need = context.addObject().put("id","context-" + hash).put("nodeId",id)
                .put("kind","other").put("status","unresolved").put("required",required);
            locator(need.putArray("sourceRefs"),pointer,"json-pointer");
            issue(id,"rmClass","WT_CONTEXT_REQUIRED",pointer,required);
            projected = false;
        }
        if (raw.has("dependsOn")) {
            issue(id,"constructIds","WT_DEPENDENCY_UNSUPPORTED",pointer + "/dependsOn",required);
            projected = false;
        }
        if (raw.has("termBindings")) issue(id,"semantics","WT_TERMINOLOGY_UNMAPPED",pointer + "/termBindings",required);
        if (raw.has("localizedDescriptions")) {
            checkTranslations(raw.get("localizedDescriptions"));
            issue(id,"constructIds","WT_DESCRIPTION_METADATA_ONLY",pointer + "/localizedDescriptions",false);
        }
        if (max == 0) {
            issue(id,"occurrences","WT_PROHIBITED",pointer,false);
            projected = false;
        }
        if (!group && !QUESTIONS.containsKey(rm)) {
            issue(id,"rmClass","WT_UNSUPPORTED_RM_CLASS",pointer,required);
            projected = false;
        } else if (!supportedInput(raw, rm, node)) {
            String suffix = !group && raw.has("children") ? "/children" : raw.has("inputs") ? "/inputs" : "";
            issue(id,"constructIds","WT_UNSUPPORTED_INPUT",pointer + suffix,required);
            projected = false;
        }
        if (projected && (labels.isEmpty() || nodeId.isEmpty())) {
            issue(id,"sourceRefs",labels.isEmpty() ? "WT_MISSING_LABEL" : "WT_MISSING_NODE_ID",pointer,required);
            projected = false;
        }
        if (projected && nodeId.startsWith("openEHR-EHR-")) require(node.has("archetypeId"));
        if (projected && !root) require(aql.endsWith("[" + nodeId + "]" + (group ? "" : "/value")));
        if (projected) {
            ObjectNode item = items.addObject().put("id",itemId).put("linkId","wt-" + hash).put("order",order)
                .put("kind",group ? "group" : "question").put("required",group && required)
                .put("repeats",max == -1 || max > 1);
            if (!root) item.put("parentId",parent.itemId());
            if (!group) item.put("answerType",QUESTIONS.get(rm));
            item.set("labels",labels.deepCopy());
            item.set("sourceRefs",refs.deepCopy());
            ObjectNode binding = bindings.addObject().put("id","b-" + hash).put("direction","forward")
                .put("property",group ? "structure" : "value").put("classification",group ? "structural" : "conditional");
            binding.putArray("sourceRefs").add(id);
            binding.putArray("targetRefs").add(itemId);
            binding.putObject("approval").put("status","draft");
            binding.putArray("preconditions");
            binding.putArray("losses").add("RM storage semantics remain unresolved.");
        }
        Parent next = new Parent(id,itemId,path,aql,projected);
        boolean visibleChild = false;
        int i = 0;
        for (JsonNode child : raw.path("children")) {
            visibleChild |= visit(child,next,pointer + "/children/" + i,i,depth+1);
            i++;
        }
        if (projected && group && !visibleChild) {
            // Every child was omitted. The parent is still the last form item.
            items.remove(items.size()-1);
            bindings.remove(bindings.size()-1);
            issue(id,"rmClass","WT_EMPTY_GROUP",pointer,required);
            return false;
        }
        if (projected) issue(id,"occurrences",group ? "WT_GROUP_STRUCTURE_ONLY" :
            "WT_OCCURRENCE_NOT_VALUE_EXISTENCE",pointer,required);
        return projected;
    }

    /** A WT definition may contain safe-to-retain syntax that we cannot safely project. */
    private static boolean supportedInput(JsonNode raw, String rm, ObjectNode node) {
        if (GROUPS.contains(rm)) return !raw.has("inputs");
        if (raw.has("children")) return false;
        JsonNode inputs = raw.path("inputs");
        if (INPUTS.containsKey(rm)) {
            return inputs.size() == 1 && inputs.get(0).size() == 1 &&
                INPUTS.get(rm).equals(inputs.get(0).path("type").textValue());
        }
        if (inputs.size() != 2) return false;
        JsonNode magnitude = inputs.get(0), unit = inputs.get(1);
        if (magnitude.size() != 2 || !"magnitude".equals(magnitude.path("suffix").textValue()) ||
            !"DECIMAL".equals(magnitude.path("type").textValue()) ||
            !only(unit,Set.of("suffix","type","list","listOpen")) ||
            !"unit".equals(unit.path("suffix").textValue()) || !"CODED_TEXT".equals(unit.path("type").textValue()) ||
            unit.has("listOpen") && (!unit.get("listOpen").isBoolean() || unit.get("listOpen").booleanValue()) ||
            !unit.path("list").isArray() || unit.path("list").isEmpty()) return false;
        require(unit.get("list").size() <= 256);

        ArrayNode units = JSON.arrayNode();
        Set<String> symbols = new HashSet<>();
        for (JsonNode option : unit.get("list")) {
            if (!only(option,Set.of("value","label","validation"))) return false;
            String symbol = text(option.path("value"),128);
            require(symbols.add(symbol));
            if (!symbol.equals(option.path("label").textValue())) return false;
            JsonNode validation = option.path("validation");
            if (!only(validation,Set.of("range","precision"))) return false;
            JsonNode range = validation.path("range"), precision = validation.path("precision");
            Set<String> keys = Set.of("min","minOp","max","maxOp");
            if (!only(range,keys) || !only(precision,keys) ||
                !">=".equals(precision.path("minOp").textValue()) || !"<=".equals(precision.path("maxOp").textValue()))
                return false;
            int lower = count(precision.path("min"),0), upper = count(precision.path("max"),0);
            require(lower <= upper);
            String minOp = range.path("minOp").asText(), maxOp = range.path("maxOp").asText();
            if (!Set.of(">",">=").contains(minOp) || !Set.of("<","<=").contains(maxOp)) return false;
            BigDecimal min = decimal(range.path("min")), max = decimal(range.path("max"));
            require(min.compareTo(max) < 0 || min.compareTo(max) == 0 && minOp.equals(">=") && maxOp.equals("<="));
            ObjectNode out = units.addObject().put("symbol",symbol);
            out.putObject("precision").put("min",lower).put("max",upper);
            ObjectNode limits = out.putObject("range");
            limits.putObject("min").put("value",min.toPlainString()).put("inclusive",minOp.equals(">="));
            limits.putObject("max").put("value",max.toPlainString()).put("inclusive",maxOp.equals("<="));
        }
        node.putObject("quantity").set("units",units);
        return true;
    }

    private ArrayNode labels(JsonNode raw) {
        JsonNode translations = raw.path("localizedNames");
        if (raw.has("localizedNames")) checkTranslations(translations);
        String preferred = null;
        for (JsonNode candidate : List.of(translations.path(language), raw.path("localizedName"), raw.path("name"))) {
            if (candidate.isMissingNode()) continue;
            String label = text(candidate,8192);
            require(preferred == null || preferred.equals(label));
            preferred = label;
        }
        ArrayNode labels = JSON.arrayNode();
        if (preferred != null) labels.addObject().put("language",language).put("text",preferred);
        for (String tag : languages) {
            if (!tag.equals(language) && translations.has(tag))
                labels.addObject().put("language",tag).put("text",translations.get(tag).textValue());
        }
        // Do not promote a translation to the missing default language.
        require(preferred != null || labels.isEmpty());
        return labels;
    }

    private void checkTranslations(JsonNode translations) {
        require(translations.isObject());
        for (var entry : translations.properties()) {
            require(languages.contains(entry.getKey()));
            text(entry.getValue(),8192);
        }
    }

    /** Compact object fields with child placement retained by the ordered graph. No expression execution. */
    private void retain(ObjectNode node, JsonNode raw, String nested, String id, String pointer, boolean unsupported) {
        ObjectNode fields = JSON.objectNode();
        for (var entry : raw.properties()) {
            // Preserve empty children explicitly. A nonempty child list is represented by the graph.
            if (!nested.equals(entry.getKey()) || entry.getValue().isEmpty())
                fields.set(entry.getKey(),entry.getValue());
        }
        String payload = fields.toString();
        require(payload.length() <= 65536);
        ObjectNode construct = constructs.addObject().put("id",id).put("namespace","urn:openehr-fhir-bridge:wt-fields")
            .put("version","2.3").put("required",unsupported).put("modifier",false)
            .put("preservation",unsupported ? "unsupported" : "metadata").put("mediaType","application/json")
            .put("payload",payload).put("sha256",Bridge.sha256(payload.getBytes(StandardCharsets.UTF_8)));
        locator(construct.putArray("sourceRefs"),pointer,"json-pointer");
        node.withArray("constructIds").add(id);
    }

    private static void locator(ArrayNode refs, String pointer, String syntax) {
        refs.addObject().put("sourceId","wt").put("pointer",pointer).put("syntax",syntax);
    }

    private void issue(String id, String property, String code, String pointer, boolean required) {
        issues.add(new ConversionIssue(id,property,code,pointer,required));
    }

    private static boolean only(JsonNode value, Set<String> keys) {
        return value.isObject() && value.properties().stream().allMatch(entry -> keys.contains(entry.getKey()));
    }

    private static int count(JsonNode value, int lower) {
        require(value.isIntegralNumber() && value.canConvertToInt() && value.intValue() >= lower);
        return value.intValue();
    }

    private static BigDecimal decimal(JsonNode value) {
        require(value.isNumber() && value.decimalValue().toPlainString().length() <= 128);
        return value.decimalValue();
    }

    private static String text(JsonNode value, int limit) {
        require(value.isTextual());
        String result = value.textValue();
        require(!result.isBlank() && result.length() <= limit && result.chars().noneMatch(Character::isISOControl));
        return result;
    }

    private static void require(boolean ok) {
        if (!ok) throw new IllegalArgumentException("invalid-web-template");
    }
}
