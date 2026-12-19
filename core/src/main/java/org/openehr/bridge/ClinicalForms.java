package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.nio.file.Path;
import java.util.*;

import static java.nio.charset.StandardCharsets.UTF_8;

/**
 * Project a validated canonical constraint graph into a separately ordered draft form.
 * This API consumes trusted reader results, never reparses XML or ADL and performs no clinical approval.
 */
public final class ClinicalForms {
    public static final String POLICY_SHA256 = "b10e9b72be7c57291c0befc4d8f96c089bdfec5ff5239c92c3f0feed70eeb4d8";
    public record Result(ObjectNode canonical, ObjectNode questionnaire, List<ConversionIssue> losses) {}
    record Count(int min, Integer max) {
        boolean repeats() { return max == null || max > 1; }
        boolean finiteRepeat() { return max != null && max > 1; }
        // Published extension pack 5.2.0 requires required=true on both occurrence extensions.
        boolean emitMaximum() { return min > 0 && finiteRepeat(); }
    }
    private final ObjectNode model;
    private final JsonNode policy;
    private final String language;
    private final Set<String> excluded;
    private final Map<String,List<JsonNode>> children = new LinkedHashMap<>();
    private final Map<String,Integer> indexes = new HashMap<>();
    private final List<ConversionIssue> issues = new ArrayList<>();
    private final Map<String,Count> counts = new LinkedHashMap<>();
    private final Map<String,Integer> order = new HashMap<>();
    private final Set<String> links = new HashSet<>();
    private final Set<String> unsafe = new HashSet<>();
    private final String scope;
    private final boolean optReview;
    private final Map<String, JsonNode> presentation = new HashMap<>();

    private static String id(JsonNode n) { return n.required("id").asText(); }
    private static String rm(JsonNode n) { return n.path("rmClass").asText(); }
    private static boolean contains(JsonNode values, String name) {
        for (var value : values) if (value.asText().equals(name)) return true;
        return false;
    }

    static JsonNode policy() {
        try {
            byte[] bytes = JsonIO.read(Path.of(System.getProperty("bridge.definitionPolicy",
                    "mappings/openehr/definition-forms.json")));
            if (Bridge.sha256(bytes).equals(POLICY_SHA256)) return JsonIO.parse(bytes);
        } catch (Exception ignored) { /* Never print caller paths. */ }
        throw new IllegalArgumentException("policy-lock");
    }

    private ClinicalForms(ObjectNode source, Set<String> excluded, String language, boolean optReview) {
        this.optReview = optReview;
        model = source.deepCopy();
        policy = policy();
        if (!Bridge.validate("model", model).isEmpty() || !model.at("/form/items").isEmpty()
                || !model.path("bindings").isEmpty() || model.at("/clinical/nodes").size() > 1024)
            throw new IllegalArgumentException("clinical-input");
        this.language = language.isEmpty() ? model.at("/metadata/language").asText() : language;
        if (!this.language.equals("und") && !DefinitionQuestionnaire.language(this.language))
            throw new IllegalArgumentException("language");
        this.excluded = new HashSet<>(excluded);
        var doc = model.at("/sources/0");
        scope = optReview ? "opt-review|" + doc.required("sha256").asText()
                : doc.path("format").asText() + "|" + doc.path("artifactId").asText(doc.path("sha256").asText());
        for (var context : model.path("context")) {
            if (context.has("nodeId")) this.excluded.add(context.path("nodeId").asText());
        }
        for (var construct : model.path("constructs")) {
            if (construct.path("modifier").asBoolean() || construct.path("required").asBoolean()
                    || construct.path("preservation").asText().equals("unsupported"))
                unsafe.add(id(construct));
        }
        int i = 0;
        for (var node : model.at("/clinical/nodes")) {
            indexes.put(id(node), i++);
            children.computeIfAbsent(node.path("parentId").asText(""), k -> new ArrayList<>()).add(node);
        }
        if (!indexes.keySet().containsAll(this.excluded)) throw new IllegalArgumentException("excluded");
        children.values().forEach(list -> list.sort(Comparator.comparingInt(n -> n.path("order").asInt())));
        if (optReview) {
            if (!doc.path("format").asText().equals("openEHR-OPT") || !doc.path("version").asText().equals("XML-v1")
                    || !this.language.equalsIgnoreCase(model.at("/metadata/language").asText()))
                throw new IllegalArgumentException("review-source");
            for (var n : model.at("/clinical/nodes")) {
                if (n.path("attribute").asText().equals("name")) retainName(n);
            }
        }
    }

    // Only the isolated OPT reader can designate these two excluded nodes as a fixed name.
    // Keep the archetype dictionary on the clinical owner. Never consume an answer as a label.
    private void retainName(JsonNode name) {
        String owner = name.required("parentId").asText();
        if (excluded.contains(owner)) return;
        if (!rm(name).equals("DV_TEXT") || !excluded.contains(id(name)) || nested(name).size() != 1)
            throw new IllegalArgumentException("review-name");
        var child = nested(name).getFirst();
        var literal = child.at("/values/0");
        if (!rm(child).equals("STRING") || !excluded.contains(id(child)) || !nested(child).isEmpty()
                || !child.path("attribute").asText().equals("value") || child.path("values").size() != 1
                || !literal.path("purpose").asText().equals("fixed") || !literal.path("type").asText().equals("STRING"))
            throw new IllegalArgumentException("review-literal");
        var labels = model.arrayNode();
        labels.addObject().put("language", language).put("text", literal.required("lexical").asText())
                .set("sourceRefs", literal.required("sourceRefs").deepCopy());
        if (presentation.put(owner, labels) != null) throw new IllegalArgumentException("duplicate-name");
        children.get(owner).remove(name);
    }

    private JsonNode labels(JsonNode n) { return presentation.getOrDefault(id(n), n.path("labels")); }

    /** Run after the source reader and its dependency checks. The orchestration layer enforces strict mode. */
    public static Result project(ObjectNode model, Set<String> excluded, boolean blocked, String version, String language) {
        var projection = new ClinicalForms(model, excluded, language, false);
        if (!contains(projection.policy.path("targets"), version)) throw new IllegalArgumentException("target");
        return projection.build(blocked, version);
    }

    /** Explicit review of a trusted OPT XML v1 reader result, scoped to the exact bytes and R4. */
    public static Result reviewOpt(ObjectNode model, Set<String> excluded, boolean blocked, String language) {
        return new ClinicalForms(model, excluded, language, true).build(blocked, "4.0.1");
    }

    private void issue(JsonNode node, String property, String code, boolean required) {
        String pointer = node == model ? "" : "/clinical/nodes/" + indexes.get(id(node));
        issues.add(new ConversionIssue(id(node), property, code, pointer, required, "canonical"));
    }

    private Result build(boolean blocked, String version) {
        if (optReview) issue(model, "identity", "OPT_REVIEW_LINKS_UNSUITABLE_FOR_DATA", true);
        issue(model, "semantics", "CLINICAL_INTENT_CONTEXT_AND_NULLS_UNVERIFIED", true);
        issue(model, "metadata", "SOURCE_IDENTITY_AND_VERSION_IN_MANIFEST", false);
        if (!model.path("dependencies").isEmpty()) issue(model, "dependencies", "DEPENDENCIES_NOT_EMBEDDED", true);
        if (!model.path("constructs").isEmpty()) issue(model, "constructs", "SOURCE_CONSTRUCTS_RETAINED", !unsafe.isEmpty());
        if (!model.path("expressions").isEmpty()) {
            blocked = true;
            issue(model, "expressions", "UNEXECUTED_MODEL_EXPRESSIONS", true);
        }
        Set<String> unscoped = new HashSet<>(unsafe);
        for (var n : model.at("/clinical/nodes"))
            for (var ref : n.path("constructIds")) unscoped.remove(ref.asText());
        if (!unscoped.isEmpty()) {
            blocked = true;
            issue(model, "constructs", "UNSCOPED_CRITICAL_CONSTRUCT", true);
        }
        if (DefinitionQuestionnaire.label(model.at("/metadata/title"), language) == null) {
            blocked = true;
            issue(model, "language", "TITLE_TRANSLATION_MISSING", true);
        }
        if (!blocked) {
            var roots = children.getOrDefault("", List.of());
            if (roots.size() != 1) issue(model, "structure", "UNRESOLVED_ROOTS", true);
            else {
                var plans = visit(roots.getFirst(), true, 0);
                for (Plan plan : plans) bind(plan, "", 1);
            }
        }
        if (!Bridge.validate("model", model).isEmpty()) throw new IllegalArgumentException("form-invalid");
        ObjectNode q = null;
        if (counts.isEmpty()) issue(model, "structure", "NO_PROJECTED_FORM", true);
        else q = DefinitionQuestionnaire.write(model, language, version, counts, policy.path("extensionBase").asText());
        return new Result(model, q, List.copyOf(issues));
    }

    private boolean omitted(JsonNode node) {
        if (excluded.contains(id(node))) return true;
        if (node.at("/semantics/status").asText().equals("rejected")) return true;
        for (var key : List.of("occurrences", "existence", "cardinality"))
            if (node.path(key).path("max").asInt(-1) == 0) return true;
        for (var key : List.of("choiceGroup", "typeAlternatives", "expressionIds", "slotIds", "specializesId",
                "pattern", "values", "range", "precision")) if (node.has(key)) return true;
        for (var ref : node.path("constructIds")) if (unsafe.contains(ref.asText())) return true;
        return false;
    }

    private List<JsonNode> nested(JsonNode n) { return children.getOrDefault(id(n), List.of()); }
    private static boolean mandatory(JsonNode n) {
        return n.at("/occurrences/min").asInt() > 0
                && (!n.has("parentId") || n.at("/existence/min").asInt() == 1);
    }
    private static Integer maximum(JsonNode n) {
        var upper = n.required("occurrences").required("max");
        if (upper.isNull()) return null;
        return upper.intValue();
    }

    private record Plan(JsonNode owner, JsonNode value, String type, Count count,
                        List<JsonNode> options, List<Plan> children) {}

    private List<Plan> reject(JsonNode n, String code) {
        issue(n, "structure", code, true);
        return List.of();
    }

    private List<Plan> visit(JsonNode n, boolean ancestorsRequired, int depth) {
        if (depth >= 32) throw new IllegalArgumentException("depth");
        boolean rootWrapper = depth == 0 && !n.has("occurrences") && contains(policy.path("groups"), rm(n));
        if (omitted(n) || (!n.has("occurrences") && !rootWrapper)) return reject(n, "UNSUPPORTED_OR_EXCLUDED_BRANCH");
        if (rootWrapper) issue(n,"occurrences","FORM_ROOT_WRAPPER_ASSUMED",true);
        if (n.has("cardinality")) issue(n,"cardinality","COLLECTION_ORDER_COUNTS_AND_UNIQUENESS_IN_GRAPH",false);
        if (n.at("/semantics/terms").size() > 0) issue(n,"terminology","SOURCE_TERMS_UNVERIFIED",true);
        boolean required = ancestorsRequired && mandatory(n);
        Integer max = rootWrapper ? Integer.valueOf(1) : maximum(n);
        if (contains(policy.path("wrappers"), rm(n))) {
            if (max == null || max != 1) return reject(n,"REPEATED_STORAGE_WRAPPER");
            issue(n,"structure","STORAGE_WRAPPER_IN_GRAPH",false);
            var descendants = new ArrayList<Plan>();
            for (var child : nested(n)) descendants.addAll(visit(child, required, depth + 1));
            return descendants;
        }
        if (DefinitionQuestionnaire.label(labels(n), language) == null)
            return reject(n, "MISSING_LABEL_IN_SELECTED_LANGUAGE");
        if (n.path("labels").size() > 1) issue(n,"labels","TRANSLATION_EXTENSION_REQUIRED",false);
        if (n.has("cardinality")) {
            var bound = n.at("/cardinality/max");
            if (bound.isInt() && (max == null || bound.intValue() < max)) {
                max = bound.intValue();
                issue(n, "cardinality", "OCCURRENCES_CAPPED_BY_PARENT_COLLECTION", true);
            }
        }
        int min = rootWrapper ? 1 : required ? n.at("/occurrences/min").asInt() : 0;
        if (max != null && max < min) return reject(n, "INCONSISTENT_COLLECTION_LIMIT");
        if (contains(policy.path("groups"), rm(n)) || optReview && rm(n).equals("ACTION")) {
            var descendants = new ArrayList<Plan>();
            for (var child : nested(n)) descendants.addAll(visit(child, true, depth + 1));
            if (descendants.isEmpty()) return reject(n, "GROUP_HAS_NO_SAFE_ITEMS");
            issue(n, "structure", "GROUP_ROLE_REQUIRES_REVIEW", false);
            return List.of(new Plan(n, null, "group", new Count(min, max), List.of(), descendants));
        }
        if (!rm(n).equals("ELEMENT")) return reject(n, "UNSUPPORTED_RM_ROLE");
        if (nested(n).size() != 1) return reject(n, "ELEMENT_REQUIRES_SINGLE_VALUE_BRANCH");
        var value = nested(n).getFirst();
        String type = policy.path("answers").path(rm(value)).asText("");
        if (omitted(value) || !value.path("attribute").asText().equals("value") || type.isEmpty()
                || !value.has("occurrences") || !Objects.equals(maximum(value), 1))
            return reject(value, "UNSAFE_VALUE_BRANCH");
        if (!mandatory(value) || value.has("nullFlavours") || n.has("nullFlavours")
                || (n.has("nullPolicy") && !n.path("nullPolicy").asText().equals("prohibited"))) {
            if (min > 0) issue(n, "existence", "REQUIRED_OWNER_OPTIONAL_VALUE", true);
            min = 0;
        }
        if (value.at("/semantics/terms").size() > 0) issue(value, "terminology", "VALUE_TERMS_UNVERIFIED", true);
        List<JsonNode> options = List.of();
        if (type.equals("choice")) {
            options = options(value);
            if (options.isEmpty()) return reject(value, "NO_CLOSED_LOCAL_CODES");
            issue(value, "terminology", "LOCAL_ANSWER_SCOPE_IN_MANIFEST", true);
        } else if (!nested(value).isEmpty()) return reject(value, "COMPLEX_VALUE_CHILDREN");
        if (type.equals("quantity")) {
            if (policy.required("quantityRequiresExplicitUnits").asBoolean()
                    && value.at("/quantity/units").isEmpty()) {
                issue(value, "quantity", "QUANTITY_WITHOUT_EXPLICIT_UNITS", true);
                return List.of();
            }
            issue(value, "quantity", "UNITS_RANGE_AND_PRECISION_NOT_ENFORCED", true);
        }
        if (type.equals("integer")) issue(value, "range", "COUNT_DOMAIN_NARROWER", true);
        issue(n, "existence", "VALUE_PRESENCE_IS_NOT_NULL_POLICY", true);
        return List.of(new Plan(n, value, type, new Count(min, max), options, List.of()));
    }

    private List<JsonNode> options(JsonNode value) {
        if (nested(value).size() != 1) return List.of();
        var codes = nested(value).getFirst();
        if (!rm(codes).equals("CODE_PHRASE") || !codes.path("attribute").asText().equals("defining_code")
                || omitted(codes) || !mandatory(codes) || !nested(codes).isEmpty()) return List.of();
        List<JsonNode> list = new ArrayList<>();
        Set<String> seen = new HashSet<>();
        Set<String> all = new HashSet<>();
        Set<String> scopes = new HashSet<>();
        for (var term : codes.at("/semantics/terms")) {
            if (!term.path("purpose").asText().equals("answer") || !term.path("scope").asText().equals("local")
                    || term.path("status").asText().equals("rejected") || !term.has("archetypeId")
                    || !term.path("code").asText().matches("at[0-9]+(?:\\.[0-9]+)*")
                    || !FhirR4Exporter.validText(term.path("display").asText()))
                return List.of();
            scopes.add(term.path("archetypeId").asText());
            all.add(term.path("code").asText());
            if (term.path("language").asText().equalsIgnoreCase(language)) {
                if (!seen.add(term.path("code").asText())) return List.of();
                list.add(term);
            } else issue(codes, "display", "ADDITIONAL_ANSWER_TRANSLATION_IN_GRAPH", false);
        }
        return scopes.size() == 1 && seen.equals(all) ? list : List.of();
    }

    private void bind(Plan plan, String parent, int depth) {
        if (depth > 16 || counts.size() >= 256) throw new IllegalArgumentException("form-limit");
        JsonNode n = plan.owner();
        String path = optReview ? n.required("sourceRefs").required(0).required("pointer").asText()
                : n.required("path").asText();
        String link = "oe-" + Bridge.sha256((scope + "|" + path).getBytes(UTF_8)).substring(0, 32);
        if (!links.add(link)) throw new IllegalArgumentException("duplicate-path");
        String formId = "f-" + link;
        var item = ((ObjectNode) model.path("form")).withArray("items").addObject();
        item.put("id", formId).put("linkId", link).put("order", order.merge(parent, 1, Integer::sum) - 1);
        if (!parent.isEmpty()) item.put("parentId", parent);
        boolean group = plan.value() == null;
        item.put("kind", group ? "group" : "question");
        if (!group) item.put("answerType", plan.type());
        item.set("labels", labels(n).deepCopy());
        item.set("sourceRefs", n.path("sourceRefs").deepCopy());
        item.put("required", plan.count().min > 0).put("repeats", plan.count().repeats());
        if (!plan.options().isEmpty()) for (var term : plan.options()) item.withArray("options").add(term.deepCopy());
        counts.put(formId, plan.count());
        var binding = model.withArray("bindings").addObject().put("id", "b-" + link)
                .put("direction", "forward").put("property", group ? "structure" : "value")
                .put("classification", group ? "structural" : "conditional").put("reversibility", "conditional");
        binding.putArray("sourceRefs").add(id(n));
        if (!group) binding.withArray("sourceRefs").add(id(plan.value()));
        if (!plan.options().isEmpty()) binding.withArray("sourceRefs").add(id(nested(plan.value()).getFirst()));
        binding.putArray("targetRefs").add(formId);
        binding.putObject("approval").put("status", "draft");
        binding.putArray("preconditions").add("Verify entry role, presence, answer domain and context.");
        binding.putArray("losses").add("The clinical constraint graph remains necessary for interpretation.");
        if (optReview) binding.withArray("losses").add("Source-specific review only. No clinical data mapping.");
        var base = policy.path("extensionBase").asText();
        if (plan.count().min > 1) binding.withArray("requiredExtensions").add(base + "questionnaire-minOccurs");
        if (plan.count().emitMaximum())
            binding.withArray("requiredExtensions").add(base + "questionnaire-maxOccurs");
        else if (plan.count().finiteRepeat())
            issue(n, "occurrences", "OPTIONAL_FINITE_MAXIMUM_METADATA_ONLY", true);
        if (plan.count().repeats()) issue(n, "occurrences", "REPETITION_CONTEXT_REVIEW", true);
        if (plan.count().min == 0 && n.at("/occurrences/min").asInt() > 1)
            issue(n, "occurrences", "CONDITIONAL_MINIMUM_NOT_ENFORCED", true);
        for (var child : plan.children()) bind(child, formId, depth + 1);
    }
}
