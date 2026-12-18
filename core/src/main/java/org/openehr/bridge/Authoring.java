package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.time.LocalDate;
import java.util.*;

import static java.nio.charset.StandardCharsets.UTF_8;

/** Generate two sibling review drafts from one independently authored model. No data or clinical authorization. */
public final class Authoring {
    public static final String POLICY = "paired-review/0.2.0";
    private Authoring() {}

    public static ObjectNode project(byte[] source, String mode, String date) {
        return project(source, mode, date, "authored");
    }

    public static ObjectNode project(byte[] source, String mode, String date, String layout) {
        if (!Set.of("authored", "clinical-order").contains(layout)) throw new IllegalArgumentException("INVALID_LAYOUT");
        if (!Set.of("strict", "extended").contains(mode) || !date.matches("[0-9]{4}-[0-9]{2}-[0-9]{2}")
                || LocalDate.parse(date).getYear() < 1) throw new IllegalArgumentException("INVALID_OPTIONS");
        var model = JsonIO.parse(source);
        var checks = Bridge.validate("authoring", model);
        boolean scoped = ClinicalRules.applies(model);
        String policy = scoped ? "paired-review/" + ClinicalRules.VERSION : POLICY;
        var result = JsonIO.MAPPER.createObjectNode().put("schemaVersion", scoped ? ClinicalRules.VERSION : "0.2.0");
        String hash = Bridge.sha256(source);
        String key = String.join("|", policy, hash, mode, date, layout);
        var report = result.putObject("report").put("id", "author-" + Bridge.sha256(key.getBytes(UTF_8)))
                .put("policy", policy).put("sourceSha256", hash).put("date", date).put("mode", mode).put("layout", layout)
                .put("status", "blocked").put("clinicalApproval", false).put("semanticEquivalence", "not-assessed")
                .put("fhirVersion", "4.0.1").put("openEhrFormat", "OPT XML v1");
        var issues = report.putArray("issues");
        if (!checks.isEmpty()) {
            for (var d : checks) issue(issues, true, "source", d.code(), d.path(), "Correct the authoring definition.");
            return result;
        }
        var clinical = clinicalPart(model);
        String clinicalHash = digest(clinical);
        report.put("modelId", model.get("id").textValue()).put("modelVersion", model.get("version").textValue())
                .put("clinicalSha256", clinicalHash);
        boolean generate = layout.equals("clinical-order");
        boolean empty = model.get("presentation").isEmpty();
        if (generate != empty) {
            issue(issues, true, "questionnaire", empty ? "NO_AUTHORED_VIEW" : "VIEW_ALREADY_AUTHORED", "/presentation",
                    "Select clinical-order only for a clinical definition with an empty view.");
        } else if (generate) {
            model = proposeView(model);
            issue(issues, mode.equals("strict"), "questionnaire", "PROPOSED_LAYOUT", "/presentation",
                    "This review layout uses clinical labels and sibling order. Wording and grouping need review.");
        }
        var coverage = report.putObject("coverage").put("clinicalNodes", model.get("clinical").size())
                .put("presentationItems", model.get("presentation").size()).put("bindings", model.get("bindings").size())
                .put("exportedBindings", 0).put("verifiedClinicalBindings", 0);
        if (scoped) {
            reviewScopes(model, issues);
            return result;
        }
        review(model, mode, issues);
        for (var warning : issues) if (warning.get("blocking").booleanValue()) return result;

        AuthoringOpt.Result opt;
        try {
            opt = AuthoringOpt.project(clinical, clinicalHash);
        } catch (IllegalArgumentException refusal) {
            issue(issues, true, "opt", "OPT_DRAFT_REFUSED", "/clinical",
                    "The storage draft failed its graph, encoding or size checks.");
            return result;
        }
        var q = AuthoringFhir.project(model);
        byte[] form = Conversions.compact(q);
        try {
            // Re-import without giving the reader the authored definition or any storage hints.
            var imported = FhirR4Importer.importQuestionnaire(form);
            if (imported.model().at("/form/items").size() != model.get("presentation").size())
                throw new IllegalArgumentException();
        } catch (IllegalArgumentException refused) {
            issue(issues, true, "questionnaire", "R4_READBACK_REFUSED", "/presentation",
                    "The generated questionnaire failed the R4 import check.");
            return result;
        }
        var manifest = result.putObject("manifest").put("templateId", opt.templateId())
                .put("questionnaireSha256", Bridge.sha256(form)).put("optSha256", Bridge.sha256(opt.xml().getBytes(UTF_8)));
        var paths = manifest.putObject("paths");
        opt.paths().forEach(paths::put);
        var links = manifest.putArray("bindings");
        for (var edge : model.get("bindings")) {
            String node = edge.get("clinicalId").textValue();
            String item = edge.get("presentationId").textValue();
            links.addObject().put("clinicalId", node).put("presentationId", item)
                    .put("linkId", item).put("path", opt.paths().get(node)).put("classification", "conditional")
                    .put("review", "unresolved");
        }
        result.set("questionnaire", q);
        result.put("opt", opt.xml());
        if (generate) {
            var proposal = result.putObject("proposedView");
            for (String field : List.of("presentation", "bindings", "rules")) proposal.set(field, model.get(field));
        }
        coverage.put("exportedBindings", links.size());
        report.put("status", "review");
        return result;
    }

    /** Copy explicit identities and occurrences. Never parse label text or infer workflow. */
    private static ObjectNode proposeView(JsonNode source) {
        ObjectNode proposed = source.deepCopy();
        for (var field : source.get("clinical")) {
            String id = field.get("id").textValue();
            var item = proposed.withArray("presentation").addObject().put("id", id)
                    .put("kind", field.get("kind").asText().equals("group") ? "group" : "question")
                    .put("label", field.get("label").textValue());
            if (field.has("parentId")) item.set("parentId", field.get("parentId"));
            proposed.withArray("bindings").addObject().put("clinicalId", id).put("presentationId", id);
        }
        if (!Bridge.validate("authoring", proposed).isEmpty()) throw new IllegalStateException("Invalid view proposal");
        return proposed;
    }

    // Keep the original byte lock separate. A display-only edit must not rename an archetype.
    static ObjectNode clinicalPart(JsonNode model) {
        var selected = JsonIO.MAPPER.createObjectNode();
        for (var name : List.of("schemaVersion", "id", "version", "language", "title", "status", "clinical", "context"))
            selected.set(name, model.get(name));
        // Equivalent interleavings of unrelated branches must not rename every storage path.
        Map<String,List<JsonNode>> children = new HashMap<>();
        for (var node : model.get("clinical"))
            children.computeIfAbsent(node.path("parentId").asText(""), ignored -> new ArrayList<>()).add(node);
        preorder(children, "", selected.putArray("clinical"));
        return (ObjectNode) sorted(selected);
    }

    // The UTF-8 byte generator may escape a surrogate pair. Hash literal Unicode scalars.
    static String digest(ObjectNode clinical) {
        return Bridge.sha256(clinical.toString().getBytes(UTF_8));
    }

    private static void preorder(Map<String,List<JsonNode>> children, String parent, ArrayNode nodes) {
        for (var node : children.getOrDefault(parent, List.of())) {
            nodes.add(node);
            preorder(children, node.get("id").textValue(), nodes);
        }
    }

    private static JsonNode sorted(JsonNode input) {
        if (input.isArray()) {
            var array = JsonIO.MAPPER.createArrayNode();
            input.forEach(child -> array.add(sorted(child)));
            return array;
        }
        if (!input.isObject()) return input;
        var object = JsonIO.MAPPER.createObjectNode();
        input.properties().stream().sorted(Map.Entry.comparingByKey())
                .forEach(e -> object.set(e.getKey(), sorted(e.getValue())));
        return object;
    }

    private static void reviewScopes(JsonNode model, ArrayNode issues) {
        int i = 0;
        for (var node : model.get("clinical")) {
            String path = "/clinical/" + i++;
            if (node.has("scope")) {
                issue(issues, true, "both", "UNSUPPORTED_EVENT_SCOPE", path + "/scope",
                        "The paired writers cannot bind subject, event identity and required context per occurrence.");
                issue(issues, true, "both", "UNSUPPORTED_EFFECTIVE_TIME", path + "/scope/effective",
                        "The event time shape, precision, zone and any interval boundaries require a reviewed mapping.");
                if (node.get("scope").has("withinParent"))
                    issue(issues, true, "both", "UNSUPPORTED_TIME_CONTAINMENT", path + "/scope/withinParent",
                            "Neither draft writer checks time containment against the enclosing event occurrence.");
                if (node.get("scope").has("recorded"))
                    issue(issues, true, "both", "UNSUPPORTED_RECORDED_TIME", path + "/scope/recorded",
                            "Recording time requires a distinct mapping. It cannot supply the event time.");
            }
            if (node.has("collection"))
                issue(issues, true, "both", "UNSUPPORTED_COLLECTION", path + "/collection",
                        "Neither draft writer enforces this collection's existence and aggregate child count.");
            if (node.has("absence") && ClinicalRules.nullable(node))
                issue(issues, true, "both", "UNSUPPORTED_ABSENCE", path + "/absence",
                        "The paired writers cannot distinguish every allowed absent state from an omitted field.");
            if (node.has("units"))
                issue(issues, true, "both", "UNSUPPORTED_UNIT_CONSTRAINTS", path + "/units",
                        "The paired writers cannot enforce the versioned unit, decimal range and lexical scale together.");
            if (node.has("countRange"))
                issue(issues, true, "both", "UNSUPPORTED_COUNT_RANGE", path + "/countRange",
                        "The paired writers cannot enforce both inclusive count limits.");
            var max = node.at("/occurs/max");
            if (node.at("/occurs/min").asInt() > 1 || !max.isNull() && max.asInt() > 1)
                issue(issues, true, "both", "FINITE_MULTIPLICITY", path + "/occurs",
                        "The paired writers cannot enforce the finite occurrence bounds.");
        }
    }

    private static void review(JsonNode model, String mode, ArrayNode issues) {
        issue(issues, mode.equals("strict"), "opt", "STORAGE_ROLE_ASSUMED", "/clinical",
                "The generic EVALUATION container is provisional. Strict mode cannot assign this clinical role.");
        issue(issues, false, "both", "CLINICAL_CONTEXT_UNRESOLVED", "/context",
                "Subject, timing and context requirements stay in the authored definition. No values are supplied.");
        issue(issues, false, "both", "DEFINITIONS_RETAINED_IN_SOURCE", "/clinical",
                "Clinical definitions and identity require the versioned source and manifest. OPT descriptions repeat labels.");
        issue(issues, false, "opt", "FORM_LAYOUT_SEPARATE", "/presentation",
                "Presentation order, prompts and display text are not clinical storage instructions.");
        issue(issues, false, "questionnaire", "CLINICAL_HIERARCHY_SEPARATE", "/clinical",
                "View groups cannot establish the clinical hierarchy or authorize data mapping.");
        issue(issues, false, "opt", "PRESENT_FIELD_REQUIRES_VALUE", "/clinical",
                "A stored field must have a value. Absence supplies neither a null flavour nor a default.");
        int i = 0;
        for (var row : model.get("rules"))
            issue(issues, false, "opt", "FORM_ONLY_CONDITION", "/rules/" + i++,
                    "The form carries the Boolean condition. The template does not enforce visibility.");
        var requiredParents = new HashSet<String>();
        for (var n : model.get("clinical")) if (n.at("/occurs/min").asInt() > 0)
            requiredParents.add(n.path("parentId").asText(""));
        i = 0;
        for (var n : model.get("clinical")) {
            String path = "/clinical/" + i++;
            var max = n.at("/occurs/max");
            if (n.at("/occurs/min").asInt() > 1 || !max.isNull() && max.asInt() != 1)
                issue(issues, true, "both", "FINITE_MULTIPLICITY", path + "/occurs",
                        "The paired writers support a minimum of zero or one and a maximum of one or unbounded.");
            if (max.isNull()) issue(issues, false, "both", "REPETITION_IDENTITY", path + "/occurs",
                    "Repetition is declared. Individual occurrences need separate identity and context.");
            if (n.path("kind").asText().equals("group") && !requiredParents.contains(n.get("id").textValue()))
                issue(issues, true, "opt", "EMPTY_GROUP_POSSIBLE", path,
                        "A present CLUSTER would require at least one child. The authored group allows none.");
            if (n.has("terms")) issue(issues, false, "both", "TERMS_UNVERIFIED", path + "/terms",
                    "No terminology assertion is promoted to a target code.");
            switch (n.path("valueType").asText()) {
                case "quantity" -> issue(issues, true, "both", "UNSUPPORTED_UNIT_CONSTRAINTS", path + "/units",
                        "The paired writers cannot enforce independent unit domains and precision.");
                case "count" -> issue(issues, false, "both", "COUNT_DOMAIN", path + "/valueType",
                        "A 32-bit signed integer and DV_COUNT have different domains. No numeric data mapping is implied.");
                case "text" -> issue(issues, false, "both", "TEXT_DOMAIN", path + "/valueType",
                        "Review formatting, language and missing text before mapping values.");
            }
        }
    }

    private static void issue(ArrayNode issues, boolean blocking, String target, String code, String path, String detail) {
        issues.addObject().put("code", code).put("path", path).put("target", target)
                .put("blocking", blocking).put("detail", detail);
    }

    /** A replay compares the full emitted bytes, including both targets, notices and binding paths. */
    private static ObjectNode replay(byte[] source, byte[] result) {
        var report = JsonIO.parse(result).path("report");
        var expected = project(source, report.path("mode").asText(), report.path("date").asText(),
                report.path("layout").asText());
        if (!Arrays.equals(result, Conversions.compact(expected))) throw new IllegalArgumentException("CHANGED_RESULT");
        return expected;
    }

    public static boolean verify(byte[] source, byte[] result) {
        try {
            replay(source, result);
            return true;
        } catch (RuntimeException ex) {
            return false;
        }
    }

    public static byte[] export(byte[] source, byte[] result, String target) {
        var checked = replay(source, result);
        if (!checked.path("report").path("status").asText().equals("review"))
            throw new IllegalArgumentException("BLOCKED");
        return switch (target) {
            case "questionnaire" -> Conversions.compact(checked.get("questionnaire"));
            case "opt" -> checked.get("opt").textValue().getBytes(UTF_8);
            default -> throw new IllegalArgumentException("INVALID_TARGET");
        };
    }

    public static String explain(byte[] source, byte[] result) {
        var report = replay(source, result).get("report");
        var text = new StringBuilder("# Paired authoring review\n\n")
                .append(report.path("status").asText().equals("review") ? "Two review drafts." : "Both drafts withheld.")
                .append(" No clinical approval or demonstrated semantic equivalence.\n\n");
        for (var row : report.get("issues")) text.append("- ").append(row.get("blocking").asBoolean() ? "Block " : "Review ")
                .append(row.get("target").textValue()).append(" at \u0060").append(row.get("path").textValue())
                .append("\u0060 (").append(row.get("code").textValue()).append("). ")
                .append(row.get("detail").textValue()).append('\n');
        return text.toString();
    }
}
