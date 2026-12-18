package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.util.*;

/** Draft answer storage. The EVALUATION container is an explicit modelling assumption. */
final class GenericStorage {
    record Target(String id, String rmClass, String nodeId, String path, String classification) {}
    record Proposal(ObjectNode model, Map<String, Target> targets, List<ConversionIssue> issues) {}
    private record Branch(JsonNode form, JsonNode rule, List<Branch> children) {
        boolean required() { return form.path("required").asBoolean(); }
        boolean repeats() { return form.path("repeats").asBoolean(); }
    }

    private final ObjectNode model;
    private final ArrayNode nodes;
    private final Set<String> excluded;
    private final Map<String, JsonNode> rules = new HashMap<>();
    private final Map<String, List<JsonNode>> children = new HashMap<>();
    private final List<ConversionIssue> issues = new ArrayList<>();
    private final Map<String, Target> targets = new LinkedHashMap<>();
    private final String language;
    private final String hash;
    private int nextCode = 2;

    static Proposal project(FhirR4Importer.Result imported, JsonNode policy) {
        return new GenericStorage(imported, policy).build();
    }

    private GenericStorage(FhirR4Importer.Result imported, JsonNode policy) {
        model = imported.model().deepCopy();
        nodes = (ArrayNode) model.at("/clinical/nodes");
        excluded = imported.excluded();
        hash = model.at("/sources/0/sha256").asText();
        language = model.at("/metadata/language").asText();
        for (var rule : policy.path("rules")) rules.put(rule.path("type").asText(), rule);
        for (var item : model.at("/form/items")) {
            children.computeIfAbsent(item.path("parentId").asText(""), key -> new ArrayList<>()).add(item);
        }
        children.values().forEach(list -> list.sort(Comparator.comparingInt(i -> i.path("order").asInt())));
    }

    private Proposal build() {
        var branches = select("", false);
        String lang = language.toLowerCase(Locale.ROOT);
        if (!Set.of("en", "nb", "nn").contains(lang)) {
            issues.add(new ConversionIssue(model.path("id").asText(), "language", "DRAFT_LANGUAGE_UNSUPPORTED",
                    "/metadata/language", true, "canonical"));
        } else if (!language.equals(model.at("/metadata/title/0/language").asText())) {
            issues.add(new ConversionIssue(model.path("id").asText(), "title", "DRAFT_NEEDS_SOURCE_TITLE",
                    "/metadata/title", true, "canonical"));
        } else if (!branches.isEmpty()) {
            ((ObjectNode) model.path("metadata")).put("status", "draft");
            String evaluationId = OptDraftExporter.archetypeId("EVALUATION", hash);
            String evalPath = "/content[" + evaluationId + "]";
            var root = JsonIO.MAPPER.createArrayNode();
            root.addObject().put("sourceId", model.at("/sources/0/id").asText()).put("pointer", "").put("syntax", "json-pointer");
            node("composition", "COMPOSITION", null, null, null, "at0000", model.at("/metadata/title"),
                    root, 0, true, false, true)
                    .put("archetypeId", OptDraftExporter.archetypeId("COMPOSITION", hash));
            var evaluation = node("evaluation", "EVALUATION", "composition", "content", evalPath,
                    "at0000", label(switch (lang) {
                        case "nb" -> "Svar på spørreskjema";
                        case "nn" -> "Svar på spørjeskjema";
                        default -> "Questionnaire responses";
                    }), root, 0, true, false, true);
            evaluation.put("archetypeId", evaluationId);
            evaluation.putObject("cardinality").put("min", 1).put("max", 1).put("ordered", true).put("unique", false);
            String dataPath = evalPath + "/data[at0001]";
            node("answers", "ITEM_TREE", "evaluation", "data", dataPath, "at0001",
                    label(lang.equals("en") ? "Answers" : "Svar"), root, 0, true, false, true);
            for (String kind : List.of("subject", "respondent", "composer", "event-time", "missingness", "provenance")) {
                var requirement = model.withArray("context").addObject().put("id", "needs-" + kind).put("kind", kind)
                        .put("required", true).put("status", "unresolved");
                requirement.set("sourceRefs", root.deepCopy());
            }
            append(branches, "answers", dataPath, false);
        }
        if (!Bridge.validate("model", model).isEmpty()) throw new IllegalStateException("draft-graph");
        return new Proposal(model, Map.copyOf(targets), List.copyOf(issues));
    }

    // Prune from the leaves up. An excluded control can never expose its descendants.
    private List<Branch> select(String parent, boolean omitted) {
        var visible = new ArrayList<Branch>();
        for (var form : children.getOrDefault(parent, List.of())) {
            String id = form.path("id").asText();
            boolean group = form.path("kind").asText().equals("group");
            var rule = rules.get(group ? "group" : form.path("answerType").asText());
            boolean blocked = omitted || excluded.contains(id) || rule == null ||
                    form.has("expressionIds") || form.has("options") || form.has("initial") ||
                    form.path("readOnly").asBoolean() || form.path("hidden").asBoolean() ||
                    (!group && children.containsKey(id));
            var nested = select(id, blocked);
            if (blocked || group && nested.isEmpty()) {
                loss(form, "structure", omitted ? "ANCESTOR_EXCLUDED" : blocked ? "NO_SAFE_STORAGE_RULE" : "EMPTY_CLUSTER");
            } else {
                visible.add(new Branch(form, rule, nested));
            }
        }
        return visible;
    }

    private void append(List<Branch> siblings, String parent, String parentPath, boolean cluster) {
        boolean exists = cluster || siblings.stream().anyMatch(Branch::required);
        for (var branch : siblings) {
            var form = branch.form();
            String formId = form.path("id").asText();
            String id = "n-" + formId;
            String code = String.format(Locale.ROOT, "at%04d", nextCode++);
            String path = parentPath + "/items[" + code + "]";
            String rm = branch.rule().path("rmClass").asText();
            boolean group = rm.equals("CLUSTER");
            var refs = form.path("sourceRefs");
            var storage = node(id, group ? rm : "ELEMENT", parent, "items", path, code, form.get("labels"),
                    refs, form.path("order").asInt(), branch.required(), branch.repeats(), exists);
            storage.putObject("cardinality").put("min", 1).putNull("max").put("ordered", true).put("unique", false);
            if (!group) {
                path += "/value";
                node("v-" + formId, rm, id, "value", path, null, null, refs, 0, true, false, true);
                id = "v-" + formId;
            }
            var classification = branch.rule().path("classification").asText();
            targets.put(formId, new Target(id, rm, code, path, classification));
            var binding = model.withArray("bindings").addObject().put("id", "bind-" + formId)
                    .put("direction", "reverse").put("property", group ? "structure" : "value")
                    .put("classification", classification).put("reversibility", "conditional");
            binding.putArray("sourceRefs").add(formId);
            binding.putArray("targetRefs").add(id);
            binding.putObject("approval").put("status", "draft");
            binding.putArray("preconditions").add("Clinical review of the proposed storage role and missingness policy.");
            binding.putArray("losses").add(branch.rule().path("loss").asText());
            loss(form, "semantics", "CLINICAL_CONCEPT_UNRESOLVED");
            loss(form, "occurrences", group ? "CLUSTER_MUST_CONTAIN_ITEMS" : "ANSWER_PRESENCE_ASSUMPTION");
            if (group && branch.children().stream().noneMatch(Branch::required)) {
                loss(form, "occurrences", "AT_LEAST_ONE_OPTIONAL_ITEM_NEEDED_IN_CLUSTER");
                if (branch.children().size() == 1) {
                    var child = branch.children().getFirst().form();
                    issues.add(new ConversionIssue(child.path("id").asText(), "required",
                            "OPTIONAL_ITEM_REQUIRED_IF_CLUSTER_PRESENT", child.at("/sourceRefs/0/pointer").asText(), true));
                }
            }
            if (form.has("concepts")) loss(form, "concepts", "CODES_NOT_BOUND_IN_OPT");
            if (form.has("definition")) loss(form, "definition", "DEFINITION_METADATA_ONLY");
            if (branch.repeats()) loss(form, "repeats", "REPETITION_IDENTITY_REVIEW");
            switch (branch.rule().path("type").asText()) {
                case "integer" -> loss(form, "answerType", "COUNT_DOMAIN_AND_INTENT");
                case "quantity" -> loss(form, "answerType", "QUANTITY_UNIT_AND_PRECISION_REVIEW");
                case "string", "text" -> loss(form, "answerType", "TEXT_PRESENTATION_AND_DOMAIN");
            }
            if (group) append(branch.children(), id, path, true);
        }
    }

    private ObjectNode node(String id, String rm, String parent, String attribute, String path, String code,
                            JsonNode labels, JsonNode refs, int order, boolean required, boolean repeats, boolean exists) {
        var node = nodes.addObject().put("id", id).put("rmClass", rm).put("order", order);
        node.set("sourceRefs", refs.deepCopy());
        node.putObject("semantics").put("status", "unresolved");
        if (parent != null) {
            node.put("parentId", parent).put("attribute", attribute).put("path", path);
            node.putObject("existence").put("min", exists ? 1 : 0).put("max", 1);
        }
        if (labels != null) node.set("labels", labels.deepCopy());
        if (code != null) node.put("nodeId", code);
        var bounds = node.putObject("occurrences").put("min", required ? 1 : 0);
        if (repeats) bounds.putNull("max"); else bounds.put("max", 1);
        return node;
    }

    private ArrayNode label(String text) {
        var labels = JsonIO.MAPPER.createArrayNode();
        labels.addObject().put("language", language).put("text", text);
        return labels;
    }

    private void loss(JsonNode item, String property, String code) {
        issues.add(new ConversionIssue(item.path("id").asText(), property, code,
                item.at("/sourceRefs/0/pointer").asText(), item.path("required").asBoolean()));
    }
}
