package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.JsonNodeFactory;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.net.URI;
import java.time.DateTimeException;
import java.time.LocalDate;
import java.util.*;
import java.util.regex.Pattern;

/** Review references between two independently supplied definitions. Never creates or edits a template. */
public final class ArchetypeReuse {
    private static final JsonNodeFactory JSON = JsonNodeFactory.instance;
    private static final String VERSION = "0.1.0";
    private static final String INTENT = "review-existing-template";
    static final Map<String,String> TYPES = Map.of("boolean","DV_BOOLEAN", "text","DV_TEXT",
            "string","DV_TEXT", "integer","DV_COUNT", "quantity","DV_QUANTITY");
    static final Set<String> ROOT_FIELDS = Set.of("resourceType","id","url","version","language",
            "name","title","status","experimental","item");
    static final String ARCHETYPE = "[a-z][a-z0-9_]*\\.v[1-9][0-9]*";
    private static final String LOCAL = "at[0-9]{4}";

    private final ObjectNode result = JSON.objectNode().put("schemaVersion",VERSION)
            .put("engineVersion","archetype-reuse-" + VERSION).put("intent",INTENT);
    private final ObjectNode manifest = result.putObject("manifest");
    private final ArrayNode losses = result.putArray("losses");
    private final ArrayNode unresolved = result.putArray("unresolved");
    private final Map<String,JsonNode> forms = new LinkedHashMap<>(), clinical = new LinkedHashMap<>();
    private final Map<String,JsonNode> byLink = new HashMap<>(), projectedValues = new HashMap<>();
    private final Set<String> ruleIds = new HashSet<>(), questions = new HashSet<>(), values = new HashSet<>();
    private final Map<String,String> groups = new HashMap<>(), parents = new HashMap<>();
    private final Map<String,String> dataParents = new HashMap<>();
    private final FhirR4Importer.Result source;
    private final WebTemplateImporter.Result target;
    private final String sourceHash;

    /** The caller must supply a separately trusted mapping digest. The mapping cannot authorize itself. */
    public static ObjectNode plan(byte[] sourceQuestionnaire, byte[] targetWebTemplate, byte[] mapping,
                                  String trustedSha256) {
        // Read the same private bytes for parsing and hashing, including the caller's mapping.
        byte[] questionnaire = snapshot(sourceQuestionnaire);
        byte[] rules = snapshot(mapping);
        var planner = new ArchetypeReuse(FhirR4Importer.importQuestionnaire(questionnaire),
                WebTemplateImporter.importTemplate(snapshot(targetWebTemplate)));
        return planner.check(JsonIO.parseDefinition(questionnaire), JsonIO.parse(rules),
                Bridge.sha256(rules), trustedSha256);
    }

    private static byte[] snapshot(byte[] bytes) {
        if (bytes == null || bytes.length > 256 * 1024) throw new IllegalArgumentException("reuse-input-limit");
        return bytes.clone();
    }

    private ArchetypeReuse(FhirR4Importer.Result source, WebTemplateImporter.Result target) {
        this.source = source;
        this.target = target;
        sourceHash = source.model().at("/sources/0/sha256").textValue();
        for (var item : source.model().at("/form/items")) {
            forms.put(id(item), item);
            byLink.put(item.get("linkId").textValue(), item);
        }
        for (var node : target.model().at("/clinical/nodes")) clinical.put(id(node), node);
        // M2 withholds unsupported ancestors, dependencies, prohibited nodes and technical context.
        for (var binding : target.model().path("bindings")) {
            if (!"value".equals(binding.path("property").textValue())) continue;
            var node = clinical.get(binding.at("/sourceRefs/0").textValue());
            projectedValues.put(node.get("path").textValue(), node);
        }
        importedLosses("questionnaire", source.issues());
        importedLosses("webTemplate", target.issues());
        result.putObject("coverage").putObject("semantic").put("status","not-assessed");
        result.put("behaviour","not-assessed").put("presentation","not-assessed")
                .put("reconstruction","not-assessed").put("clinicalApproval","not-assessed");
        result.putObject("validation").put("status","not-run");
        result.putArray("conformanceClaims");
    }

    private ObjectNode check(JsonNode raw, JsonNode mapping, String sha256, String trustedSha256) {
        var provenance = manifest.putObject("mapping").put("sha256",sha256)
                .put("digestVerified",sha256.equals(trustedSha256));
        var q = origin(source.model());
        var wt = origin(target.model());
        manifest.set("source",q);
        manifest.set("target",wt);
        var checked = JSON.arrayNode();
        boolean approved = true;
        String pointer = "";
        try {
            require(sha256.equals(trustedSha256), "UNTRUSTED_MAPPING");
            require(fields(mapping,"schemaVersion","id","version","intent","source","target","rules")
                    && VERSION.equals(mapping.path("schemaVersion").textValue())
                    && INTENT.equals(mapping.path("intent").textValue())
                    && identifier(mapping.path("id"))
                    && mapping.path("version").asText().matches("[0-9]{1,9}\\.[0-9]{1,9}\\.[0-9]{1,9}"),
                    "INVALID_MAPPING");
            provenance.put("id",mapping.get("id").textValue()).put("version",mapping.get("version").textValue());
            var context = unaccountedContext(source, raw);
            importedLosses("questionnaire", context);
            require(context.isEmpty() && raw.properties().stream().allMatch(e -> ROOT_FIELDS.contains(e.getKey()))
                    && source.excluded().isEmpty(), "UNSUPPORTED_SOURCE_CONTEXT");
            var origin = source.model().at("/sources/0");
            require(absolute(origin.path("canonical")) && origin.has("artifactVersion"), "UNSCOPED_SOURCE");
            q.put("fhirVersion",origin.get("version").textValue()).put("url",origin.get("canonical").textValue())
                    .put("version",origin.get("artifactVersion").textValue());
            require(q.equals(mapping.path("source")), "SOURCE_LOCK_MISMATCH");
            var root = target.model().at("/clinical/nodes/0");
            require(root.path("archetypeId").asText().matches("openEHR-EHR-COMPOSITION\\." + ARCHETYPE),
                    "UNSCOPED_TARGET");
            wt.put("webTemplateVersion",target.model().at("/sources/0/version").textValue())
                    .put("templateId",target.model().at("/sources/0/artifactId").textValue())
                    .put("compositionArchetypeId",root.get("archetypeId").textValue());
            require(wt.equals(mapping.path("target")), "TARGET_LOCK_MISMATCH");

            var rules = mapping.path("rules");
            require(rules.isArray() && !rules.isEmpty() && rules.size() <= 256, "INVALID_RULES");
            for (int i = 0; i < rules.size(); i++) {
                pointer = "/rules/" + i;
                var rule = rules.get(i);
                checked.add(reference(rule));
                if (!reviewed(rule.get("approval"))) {
                    approved = false;
                    loss("mapping",pointer + "/approval","REVIEW_REQUIRED");
                }
            }
            pointer = "/rules";
            require(questions.size() + groups.size() == forms.size(), "INCOMPLETE_SOURCE_SCOPE");
        } catch (Blocked refusal) {
            loss("mapping",pointer,refusal.code);
            approved = false;
            checked.removeAll(); // No partial plan on a conflicting, unsupported or stale rule.
        }
        result.put("status",approved ? "review" : "blocked");
        result.set("matches",approved ? checked : JSON.arrayNode());
        result.set("candidates",approved ? JSON.arrayNode() : checked);
        inventory(approved);
        if (Conversions.compact(result).length > JsonIO.MAX_BYTES) throw new IllegalArgumentException("plan-limit");
        return result;
    }

    private ObjectNode reference(JsonNode rule) {
        require(fields(rule,"id","source","target","approval") && identifier(rule.path("id")), "INVALID_RULE");
        String name = rule.get("id").textValue();
        var item = byLink.get(rule.at("/source/linkId").textValue());
        var node = projectedValues.get(rule.at("/target/path").textValue());
        require(item != null && "question".equals(item.path("kind").textValue()), "UNKNOWN_QUESTION");
        require(node != null, "TARGET_UNAVAILABLE");
        require(ruleIds.add(name) && questions.add(id(item)) && values.add(id(node)), "RULE_CONFLICT");
        String type = item.get("answerType").textValue();
        require(node.get("rmClass").textValue().equals(TYPES.get(type)), "DATATYPE_MISMATCH");

        var concept = item.at("/concepts/0");
        require(item.path("concepts").size() == 1 && absolute(concept.path("system"))
                && concept.has("version") && concept.has("code"), "AMBIGUOUS_OR_INCOMPLETE_CODE");
        var from = formScope(item).put("questionnaireSha256",sourceHash).put("type",type);
        from.putObject("code").put("system",concept.get("system").textValue())
                .put("version",concept.get("version").textValue()).put("code",concept.get("code").textValue());
        var to = clinicalScope(node).put("path",node.get("path").textValue());
        var formGroups = ancestors(item, forms);
        var clinicalGroups = ancestors(node, clinical);
        require(!clinicalGroups.isEmpty() && "COMPOSITION".equals(clinicalGroups.getFirst().path("rmClass").textValue()),
                "CONTEXT_MISMATCH");
        clinicalGroups.removeFirst(); // The composition is locked once in the mapping header.
        require(formGroups.size() == clinicalGroups.size(), "CONTEXT_MISMATCH");
        verifyPath(node,clinicalGroups);
        checkDataParents(node,clinicalGroups);
        to.put("archetypeId",clinicalGroups.getFirst().get("archetypeId").textValue());
        var sourceGroups = from.putArray("groups");
        var targetGroups = to.putArray("groups");
        occurrences(item,node);
        for (int i = 0; i < formGroups.size(); i++) {
            var group = formGroups.get(i);
            var parent = clinicalGroups.get(i);
            require("group".equals(group.path("kind").textValue()) && !group.has("concepts"),
                    "UNSUPPORTED_GROUP");
            // Sibling rules must agree on the same parent pair in both directions.
            require(id(parent).equals(groups.computeIfAbsent(id(group), key -> id(parent)))
                    && id(group).equals(parents.computeIfAbsent(id(parent), key -> id(group))), "GROUP_CONFLICT");
            occurrences(group,parent);
            sourceGroups.add(formScope(group));
            targetGroups.add(clinicalScope(parent));
        }
        require(from.equals(rule.get("source")), "SOURCE_SELECTOR_MISMATCH");
        require(to.equals(rule.get("target")), "TARGET_SELECTOR_MISMATCH");
        var ref = JSON.objectNode().put("ruleId",name).put("classification","conditional");
        ref.set("source",from.put("formId",id(item)).put("pointer",pointer(item)));
        ref.set("target",to.put("clinicalId",id(node)).put("pointer",pointer(node)));
        return ref;
    }

    // The Web Template can omit the single-valued data container from its visible tree.
    // Sibling answers under one entry or event cannot name different containers in their paths.
    private void checkDataParents(JsonNode node, List<JsonNode> ancestors) {
        for (int i = 0; i < ancestors.size(); i++) {
            String parent = ancestors.get(i).get("path").textValue();
            var next = i + 1 < ancestors.size() ? ancestors.get(i + 1) : node;
            String child = next.get("path").textValue();
            String container = child.substring(0, child.indexOf('/', parent.length() + 1));
            require(container.equals(dataParents.computeIfAbsent(parent, k -> container)), "DATA_PARENT_CONFLICT");
        }
    }

    /** The selector omits prefixes and coding displays. Never infer that extra wording is immaterial. */
    static List<ConversionIssue> unaccountedContext(FhirR4Importer.Result source, JsonNode raw) {
        var issues = new ArrayList<ConversionIssue>();
        for (var item : source.model().at("/form/items")) {
            String path = pointer(item);
            var original = raw.at(path);
            if (original.has("prefix"))
                issues.add(new ConversionIssue(id(item), "prefix", "UNACCOUNTED_ITEM_PREFIX", path + "/prefix", true));
            var codes = original.path("code");
            for (int i = 0; i < codes.size(); i++) {
                var coding = codes.get(i);
                if (coding.has("display") && !coding.get("display").equals(original.get("text")))
                    issues.add(new ConversionIssue(id(item), "concepts", "UNACCOUNTED_CODING_DISPLAY",
                            path + "/code/" + i + "/display", true));
            }
        }
        return issues;
    }

    /** Discovery uses the same per-path grammar as the final whole-template check. */
    static String scopeProblem(JsonNode node, List<JsonNode> parents) {
        try { verifyPath(node,parents); return null; }
        catch (Blocked refusal) { return refusal.code; }
    }

    /** Recognize only direct EVALUATION data and OBSERVATION event data in the supplied tree. */
    private static void verifyPath(JsonNode node, List<JsonNode> ancestors) {
        require(ancestors.size() == 1 || ancestors.size() == 2, "CONTEXT_MISMATCH");
        var entry = ancestors.getFirst();
        String rm = ancestors.size() == 1 ? "EVALUATION" : "OBSERVATION";
        String archetype = entry.path("archetypeId").asText();
        String path = "/content[" + archetype + "]";
        require(archetype.matches("openEHR-EHR-" + rm + "\\." + ARCHETYPE)
                && path.equals(entry.path("path").textValue()), "INVALID_ARCHETYPE_SCOPE");
        if (ancestors.size() == 2) {
            var event = ancestors.getLast();
            require("EVENT".equals(event.path("rmClass").textValue())
                    && event.path("nodeId").asText().matches(LOCAL)
                    && event.path("path").asText().matches(Pattern.quote(path) + "/data\\[" + LOCAL
                        + "\\]/events\\[" + event.get("nodeId").textValue() + "\\]"), "INVALID_EVENT_SCOPE");
            path = event.get("path").textValue();
        }
        require(node.path("nodeId").asText().matches(LOCAL)
                && node.get("path").textValue().matches(Pattern.quote(path) + "/data\\[" + LOCAL
                    + "\\]/items\\[" + node.get("nodeId").textValue() + "\\]/value"), "INVALID_VALUE_SCOPE");
    }

    /** Conservative shape gate only. WT element occurrence says nothing about ELEMENT.value existence. */
    private static void occurrences(JsonNode item, JsonNode node) {
        var bounds = node.get("occurrences");
        require(bounds.get("min").intValue() == (item.path("required").asBoolean() ? 1 : 0)
                && (item.path("repeats").asBoolean() ? bounds.get("max").isNull()
                    : bounds.get("max").isInt() && bounds.get("max").intValue() == 1), "OCCURRENCE_MISMATCH");
    }

    private static boolean reviewed(JsonNode approval) {
        if (fields(approval,"status") && "proposed".equals(approval.get("status").textValue())) return false;
        require(fields(approval,"status","scope","reviewer","reviewedAt","rationale","evidence")
                && "approved".equals(approval.get("status").textValue())
                && "review-only".equals(approval.get("scope").textValue())
                && identifier(approval.get("reviewer"))
                && text(approval.get("rationale")) && text(approval.get("evidence"))
                && approval.get("reviewedAt").asText().matches("[0-9]{4}-[0-9]{2}-[0-9]{2}"), "INVALID_REVIEW");
        try {
            require(LocalDate.parse(approval.get("reviewedAt").textValue()).getYear() > 0, "INVALID_REVIEW");
        } catch (DateTimeException ex) { throw new Blocked("INVALID_REVIEW"); }
        return true;
    }

    private void inventory(boolean approved) {
        var items = manifest.putArray("items");
        for (var item : forms.values()) {
            String key = id(item);
            boolean group = "group".equals(item.get("kind").textValue());
            String disposition = group ? "group-context" : "review-reference";
            items.addObject().put("formId",key).put("pointer",pointer(item))
                    .put("disposition",approved ? disposition : "unresolved");
            if (!approved) unresolved.addObject().put("formId",key).put("code","NO_REVIEWED_REFERENCE");
        }
        for (var node : clinical.values()) {
            String key = id(node);
            if (!approved || !values.contains(key) && !parents.containsKey(key)) {
                unresolved.addObject().put("clinicalId",key).put("pointer",pointer(node))
                        .put("code","UNBOUND_TARGET").set("occurrences",node.get("occurrences"));
            }
            if (node.has("quantity")) loss("webTemplate",pointer(node),"QUANTITY_DOMAIN_UNVERIFIED");
        }
        for (String code : List.of("CLINICAL_INTENT_UNVERIFIED","TERMINOLOGY_UNVERIFIED",
                "SUBJECT_AND_EVENT_CONTEXT_UNRESOLVED","VALUE_EXISTENCE_AND_MISSINGNESS_UNRESOLVED"))
            loss("webTemplate","",code);
    }

    private void importedLosses(String document, List<ConversionIssue> issues) {
        for (var issue : issues) loss(document,issue.pointer(),issue.code())
                .put("sourceId",issue.sourceId()).put("property",issue.property()).put("required",issue.required());
    }

    private ObjectNode loss(String document, String pointer, String code) {
        return losses.addObject().put("document",document).put("pointer",pointer).put("code",code);
    }

    private static ObjectNode origin(JsonNode model) {
        return JSON.objectNode().put("sha256",model.at("/sources/0/sha256").textValue())
                .put("modelSha256",Bridge.sha256(Conversions.compact(model)));
    }

    static ObjectNode formScope(JsonNode item) {
        return JSON.objectNode().put("linkId",item.get("linkId").textValue())
                .put("required",item.path("required").asBoolean()).put("repeats",item.path("repeats").asBoolean());
    }

    static ObjectNode clinicalScope(JsonNode node) {
        return JSON.objectNode().put("nodeId",node.get("nodeId").textValue())
                .put("rmClass",node.get("rmClass").textValue()).set("occurrences",node.get("occurrences"));
    }

    static List<JsonNode> ancestors(JsonNode node, Map<String,JsonNode> index) {
        var path = new ArrayList<JsonNode>();
        while (node.has("parentId")) {
            node = index.get(node.get("parentId").textValue());
            path.addFirst(node);
        }
        return path;
    }

    private static String id(JsonNode node) { return node.get("id").textValue(); }
    private static String pointer(JsonNode node) { return node.at("/sourceRefs/0/pointer").textValue(); }

    private static boolean fields(JsonNode object, String... names) {
        return object.isObject() && object.size() == names.length && Arrays.stream(names).allMatch(object::has);
    }

    private static boolean text(JsonNode value) {
        if (!value.isTextual() || value.textValue().length() > 1024) return false;
        String raw = value.textValue();
        return raw.codePoints().noneMatch(Character::isISOControl)
                && raw.codePoints().anyMatch(c -> !Character.isWhitespace(c) && !Character.isSpaceChar(c)
                        && Character.getType(c) != Character.FORMAT);
    }

    private static boolean identifier(JsonNode value) {
        return text(value) && value.textValue().matches("[A-Za-z0-9][A-Za-z0-9_.-]{0,95}");
    }

    private static boolean absolute(JsonNode value) {
        try {
            if (!text(value)) return false;
            URI uri = URI.create(value.textValue());
            return uri.isAbsolute() && (uri.getRawAuthority() == null || !uri.getRawAuthority().contains("@"));
        }
        catch (IllegalArgumentException ex) { return false; }
    }

    private static final class Blocked extends RuntimeException {
        final String code;
        Blocked(String code) { this.code = code; }
    }

    private static void require(boolean condition, String code) {
        if (!condition) throw new Blocked(code);
    }
}
