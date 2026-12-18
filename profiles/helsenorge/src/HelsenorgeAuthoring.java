package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;

/** Compare a supplied Helsenorge authoring baseline and a Structor export. No locale or identity repair. */
final class HelsenorgeAuthoring {
    private static final Set<String> DISPLAY_TAGS = Set.of("nb", "nn", "en", "nb-NO", "nn-NO", "en-GB");
    private static final Set<String> SEARCHSET = Set.of("resourceType", "type", "total", "entry");
    private record Variant(JsonNode form, String pointer) {}
    private final Helsenorge.Review check;

    private HelsenorgeAuthoring(Helsenorge.Review check) { this.check = check; }

    static void compare(byte[] source, byte[] reExport, Helsenorge.Review check) {
        var audit = new HelsenorgeAuthoring(check);
        var before = JsonIO.parseDefinition(source);
        var after = JsonIO.parseDefinition(reExport);
        var result = check.result.putObject("authoring");
        var expected = audit.read(before, "source", result.putArray("sourceVariants"));
        var actual = audit.read(after, "reExport", result.putArray("reExportVariants"));
        check.warn("source", "", "AUTHORING_ACCESS_REVIEW");
        check.warn("source", "", "AUTHORING_BILINGUAL_REVIEW");
        check.warn("source", "", "AUTHORING_MODULE_PROVENANCE_REVIEW");
        if (!before.path("resourceType").equals(after.path("resourceType")))
            check.error("reExport", "/resourceType", "AUTHORING_CONTAINER_CHANGED");
        else if (!before.path("total").equals(after.path("total")))
            check.error(after.has("total") ? "reExport" : "source", "/total", "AUTHORING_TOTAL_CHANGED");
        if (expected.keySet().equals(actual.keySet())
                && !List.copyOf(expected.keySet()).equals(List.copyOf(actual.keySet())))
            check.error("reExport", "/entry", "AUTHORING_VARIANT_ORDER_CHANGED");
        expected.forEach((tag, original) -> {
            Variant found = actual.get(tag);
            if (found == null) check.error("source", original.pointer + "/language", "AUTHORING_VARIANT_MISSING");
            else audit.changes(original.form, found.form, original.pointer, found.pointer, true);
        });
        actual.forEach((tag, found) -> {
            if (!expected.containsKey(tag)) check.error("reExport", found.pointer + "/language", "AUTHORING_VARIANT_ADDED");
        });
        result.put("status", check.blocked() ? "blocked" : "review");
    }

    private Map<String, Variant> read(JsonNode root, String document, ArrayNode manifest) {
        var variants = new LinkedHashMap<String, Variant>();
        boolean bundle = "Bundle".equals(root.path("resourceType").textValue());
        var entries = root.path("entry");
        if (bundle) {
            if (!"searchset".equals(root.path("type").textValue()) || !HelsenorgeForms.subset(root, SEARCHSET))
                check.error(document, "", "AUTHORING_SEARCHSET_REQUIRED");
            if (!entries.isArray() || entries.isEmpty() || entries.size() > 16) {
                check.error(document, "/entry", "AUTHORING_ENTRIES");
                return variants;
            }
            if (root.has("total") && (!root.get("total").isInt() || root.get("total").intValue() != entries.size()))
                check.error(document, "/total", "AUTHORING_TOTAL_INVALID");
        }
        var ids = new HashSet<String>();
        var urls = new HashSet<String>();
        var languages = new HashSet<String>();
        JsonNode version = null, shape = null;
        for (int i = 0; i < (bundle ? entries.size() : 1); i++) {
            String p = bundle ? "/entry/" + i + "/resource" : "";
            if (bundle && !HelsenorgeForms.subset(entries.get(i), Set.of("resource")))
                check.error(document, "/entry/" + i, "AUTHORING_ENTRY_UNSUPPORTED");
            JsonNode q = bundle ? entries.get(i).path("resource") : root;
            if (!"Questionnaire".equals(q.path("resourceType").textValue())) {
                check.error(document, p, "AUTHORING_QUESTIONNAIRE_REQUIRED");
                continue;
            }
            byte[] compact = Conversions.compact(q);
            var row = manifest.addObject().put("pointer", p).put("compactSha256", Bridge.sha256(compact));
            var review = new Helsenorge.Review();
            HelsenorgeForms.inspect(q, compact, review);
            for (var issue : review.result.path("issues"))
                check.add(document, p + issue.path("pointer").textValue(), issue.path("code").textValue(),
                        "error".equals(issue.path("severity").textValue()));
            checklist(q.path("item"), document, p);
            String id = q.path("id").textValue();
            if (id == null) check.error(document, p + "/id", "AUTHORING_ID_REQUIRED");
            else if (!ids.add(id.toLowerCase(Locale.ROOT))) check.error(document, p + "/id", "AUTHORING_DUPLICATE_ID");
            if (!urls.add(q.path("url").textValue()))
                check.error(document, p + "/url", "AUTHORING_DUPLICATE_CANONICAL");
            if (version == null) version = q.path("version");
            else if (!version.equals(q.path("version"))) check.error(document, p + "/version", "AUTHORING_MIXED_VERSIONS");
            if (bundle) {
                var candidate = structure(q);
                if (shape == null) shape = candidate;
                else if (!same(shape, candidate)) check.error(document, p, "AUTHORING_VARIANT_STRUCTURE");
            }
            String tag = q.path("language").textValue();
            if (!HelsenorgeForms.language(tag)) continue; // Already reported by the form check.
            if (DISPLAY_TAGS.contains(tag)) row.put("language", tag);
            if (!languages.add(tag.toLowerCase(Locale.ROOT)))
                check.error(document, p + "/language", "AUTHORING_DUPLICATE_LANGUAGE");
            else variants.put(tag, new Variant(q, p));
        }
        if (!languages.contains("nn") && !languages.contains("nn-no"))
            check.warn(document, "", "AUTHORING_NYNORSK_MISSING");
        return variants;
    }

    private void checklist(JsonNode items, String document, String parent) {
        if (!items.isArray()) return;
        for (int i = 0; i < items.size(); i++) {
            var item = items.get(i);
            String p = parent + "/item/" + i;
            if (Set.of("text", "string", "open-choice").contains(item.path("type").asText(""))
                    && (!item.path("maxLength").isInt() || item.path("maxLength").intValue() <= 0))
                check.warn(document, p, "AUTHORING_TEXT_LIMIT_REVIEW");
            if (item.path("repeats").asBoolean()) check.warn(document, p, "AUTHORING_REPEAT_LIMIT_REVIEW");
            // The pinned editor keys translations by code within an item, omitting system and version.
            var options = item.path("answerOption");
            var codes = new HashMap<String, JsonNode>();
            for (int j = 0; options.isArray() && j < options.size(); j++) {
                var coding = options.get(j).path("valueCoding");
                String code = coding.path("code").textValue();
                if (code == null) continue;
                var other = codes.putIfAbsent(code, coding);
                if (other != null && (!other.path("system").equals(coding.path("system"))
                        || !other.path("version").equals(coding.path("version"))))
                    check.error(document, p + "/answerOption/" + j + "/valueCoding/code", "AUTHORING_CODE_COLLISION");
            }
            checklist(item.path("item"), document, p);
        }
    }

    // Cross-language consistency only. Per-language round trips below compare every label and identity.
    private static JsonNode structure(JsonNode form) {
        ObjectNode copy = form.deepCopy();
        copy.remove(List.of("id", "url", "language", "name", "version"));
        maskLabels(copy);
        return copy;
    }

    private static void maskLabels(JsonNode node) {
        if (!(node instanceof ObjectNode owner)) return;
        for (var key : List.of("title", "description", "purpose", "text", "prefix", "display"))
            if (owner.has(key)) owner.put(key, "");
        for (var code : owner.path("code")) maskLabels(code);
        for (var child : owner.path("item")) maskLabels(child);
        for (var option : owner.path("answerOption")) maskLabels(option.path("valueCoding"));
        for (var extension : owner.path("extension")) maskLabels(extension.path("valueCoding"));
    }

    // Jackson's ordinary DecimalNode equality ignores scale. FHIR decimal precision can be meaningful.
    private static boolean same(JsonNode a, JsonNode b) {
        return a.equals((x, y) -> {
            boolean equal = x.isFloatingPointNumber() && y.isFloatingPointNumber()
                    ? x.decimalValue().equals(y.decimalValue()) : x.equals(y);
            return equal ? 0 : 1;
        }, b);
    }

    private void changes(JsonNode a, JsonNode b, String source, String reExport, boolean root) {
        if (!a.isObject() || !b.isObject()) {
            check.error("reExport", reExport, "AUTHORING_STRUCTURE_CHANGED");
            return;
        }
        var fields = new TreeSet<String>();
        a.properties().forEach(e -> fields.add(e.getKey()));
        b.properties().forEach(e -> fields.add(e.getKey()));
        for (String field : fields) {
            JsonNode left = a.path(field), right = b.path(field);
            if (same(left, right)) continue;
            boolean loss = right.isMissingNode() || left.isArray() && right.isArray() && left.size() > right.size();
            String document = loss ? "source" : "reExport";
            String pointer = loss ? source : reExport;
            if (Set.of("item", "answerOption", "code").contains(field) && left.isArray() && right.isArray()) {
                for (int i = 0; i < Math.min(left.size(), right.size()); i++) {
                    if (same(left.get(i), right.get(i))) continue;
                    String path = "/" + field + "/" + i;
                    changes(left.get(i), right.get(i), source + path, reExport + path, false);
                }
                if (left.size() == right.size()) continue;
            }
            if (field.equals("valueCoding") && left.isObject() && right.isObject()) {
                changes(left, right, source + "/valueCoding", reExport + "/valueCoding", false);
                continue;
            }
            if (field.equals("meta") && !same(left.path("security"), right.path("security"))) {
                if (right.has("security")) check.error("reExport", reExport + "/meta/security", "AUTHORING_SECURITY_CHANGED");
                else check.error("source", source + "/meta/security", "AUTHORING_SECURITY_CHANGED");
            }
            // Never copy unknown keys, text, links, URLs, expressions or other supplied values into diagnostics.
            String code = switch (field) {
                case "id" -> "AUTHORING_ID_CHANGED";
                case "url" -> "AUTHORING_URL_CHANGED";
                case "name" -> "AUTHORING_NAME_CHANGED";
                case "version" -> root ? "AUTHORING_VERSION_CHANGED" : "AUTHORING_CODING_CHANGED";
                case "status" -> "AUTHORING_STATUS_CHANGED";
                case "experimental" -> "AUTHORING_EXPERIMENTAL_CHANGED";
                case "meta", "subjectType" -> "AUTHORING_METADATA_CHANGED";
                case "item", "linkId", "type" -> "AUTHORING_STRUCTURE_CHANGED";
                case "required", "repeats", "readOnly", "maxLength", "enableWhen", "enableBehavior" ->
                        "AUTHORING_CONSTRAINT_CHANGED";
                case "answerOption", "answerValueSet" -> "AUTHORING_OPTIONS_CHANGED";
                case "system", "code", "userSelected", "valueCoding" -> "AUTHORING_CODING_CHANGED";
                case "display" -> "AUTHORING_DISPLAY_CHANGED";
                case "initialSelected" -> "AUTHORING_INITIAL_SELECTED_CHANGED";
                case "initial" -> "AUTHORING_INITIAL_CHANGED";
                case "text", "title", "prefix", "description", "purpose" -> "AUTHORING_TEXT_CHANGED";
                case "extension", "modifierExtension" -> "AUTHORING_EXTENSION_CHANGED";
                default -> null;
            };
            if (code == null) check.error(document, pointer, "AUTHORING_OTHER_CHANGED");
            else check.error(document, pointer + "/" + field, code);
        }
    }
}
