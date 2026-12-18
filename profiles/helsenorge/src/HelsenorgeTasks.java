package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.IllformedLocaleException;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import java.util.regex.Pattern;

/** Offline R4 form-request links only. No catalogue, identity, language selection or authorization. */
final class HelsenorgeTasks {
    private static final String HN = "http://helsenorge.no/fhir/";
    private static final String URI_SYSTEM = "urn:ietf:rfc:3986";
    private static final String UUID_PREFIX = "urn:uuid:";
    private static final Pattern GUID = Pattern.compile(
            "[a-fA-F0-9]{8}-[a-fA-F0-9]{4}-[a-fA-F0-9]{4}-[a-fA-F0-9]{4}-[a-fA-F0-9]{12}");
    private static final Set<String> DISPLAY_TAGS = Set.of(
            "nb", "nn", "en", "se", "nb-NO", "nn-NO", "en-GB", "en-US", "se-NO");
    private record Resource(JsonNode node, String pointer) {}
    private record Canonical(String url, String version) {}

    private final ObjectNode result = JsonIO.MAPPER.createObjectNode().put("route", "unknown");
    private final ArrayNode issues = result.putArray("issues");
    private final ArrayNode variants = result.putArray("variants");
    private boolean blocked;

    private HelsenorgeTasks() {}

    static ObjectNode inspect(JsonNode resource) {
        HelsenorgeTasks check = new HelsenorgeTasks();
        check.inspectRequest(resource);
        return check.result.put("status", check.blocked ? "blocked" : "review");
    }

    private void error(String code, String pointer) {
        blocked = true;
        issues.addObject().put("code", code).put("pointer", pointer).put("severity", "error");
    }

    private void warn(String code, String pointer) {
        issues.addObject().put("code", code).put("pointer", pointer).put("severity", "warning");
    }

    private static String text(JsonNode object, String key) {
        JsonNode field = object.path(key);
        return field.isTextual() ? field.textValue() : "";
    }

    private static boolean uuidUrn(String value) {
        return value.startsWith(UUID_PREFIX) && GUID.matcher(value.substring(UUID_PREFIX.length())).matches();
    }

    private static boolean languageTag(String tag) {
        if (tag.isEmpty() || tag.length() > 64) return false;
        try { return !new Locale.Builder().setLanguageTag(tag).build().getLanguage().isEmpty(); }
        catch (IllformedLocaleException ex) { return false; }
    }

    private void inspectRequest(JsonNode resource) {
        if (resource == null || !resource.isObject()) {
            error("TASK_RESOURCE", "");
            return;
        }
        // A modifier can change the meaning of the enclosing resource. Never interpret it here.
        if (resource.findValue("modifierExtension") != null) error("TASK_MODIFIER_UNSUPPORTED", "");
        if (resource.findValue("implicitRules") != null || resource.findValue("fhirVersion") != null)
            error("TASK_RULES_UNSUPPORTED", "");
        switch (text(resource, "resourceType")) {
            case "Task" -> inspectTask(new Resource(resource, ""), List.of());
            case "Bundle" -> inspectCollection(resource);
            default -> error("TASK_RESOURCE", "/resourceType");
        }
    }

    private void inspectCollection(JsonNode bundle) {
        if (!text(bundle, "type").equals("collection")) {
            error("TASK_COLLECTION_REQUIRED", "/type");
            return;
        }
        if (bundle.has("link")) error("TASK_BUNDLE_LINK_UNSUPPORTED", "/link");
        JsonNode entries = bundle.path("entry");
        if (!entries.isArray() || entries.isEmpty() || entries.size() > 33) {
            error("TASK_ENTRIES", "/entry");
            return;
        }
        Set<String> urls = new HashSet<>();
        List<Resource> tasks = new ArrayList<>();
        List<Resource> forms = new ArrayList<>();
        for (int i = 0; i < entries.size(); i++) {
            JsonNode entry = entries.get(i);
            String pointer = "/entry/" + i;
            for (String field : List.of("request", "response", "search")) {
                if (entry.has(field)) error("TASK_ENTRY_CONTROL", pointer + "/" + field);
            }
            Resource resource = new Resource(entry.path("resource"), pointer + "/resource");
            if (entry.has("fullUrl")) {
                String url = text(entry, "fullUrl");
                String id = text(resource.node(), "id");
                if (!uuidUrn(url) || (resource.node().has("id") && !url.equals(UUID_PREFIX + id)))
                    error("TASK_FULL_URL_CONFLICT", pointer + "/fullUrl");
                if (!urls.add(url.toLowerCase(Locale.ROOT))) error("TASK_DUPLICATE_URL", pointer + "/fullUrl");
            } else {
                warn("TASK_FULL_URL_ABSENT", pointer);
            }
            switch (text(resource.node(), "resourceType")) {
                case "Task" -> tasks.add(resource);
                case "Questionnaire" -> forms.add(resource);
                default -> error("TASK_UNSUPPORTED_ENTRY", resource.pointer());
            }
        }
        if (tasks.size() != 1) error("TASK_COUNT", "/entry");
        else inspectTask(tasks.getFirst(), forms);
    }

    private void inspectTask(Resource task, List<Resource> forms) {
        JsonNode node = task.node();
        String p = task.pointer();
        result.put("taskPointer", p);
        if (!text(node, "status").equals("ready")) error("TASK_STATUS", p + "/status");
        if (!Set.of("proposal", "plan").contains(text(node, "intent"))) error("TASK_INTENT", p + "/intent");
        warn("TASK_ACCESS_REVIEW", p);
        JsonNode identifiers = node.path("identifier");
        if (!identifiers.isArray() || identifiers.size() != 1
                || !URI_SYSTEM.equals(text(identifiers.path(0), "system"))
                || !uuidUrn(text(identifiers.path(0), "value"))) {
            warn("TASK_BUSINESS_IDENTIFIER_REVIEW", p + "/identifier");
        }
        if (node.has("input")) warn("TASK_INPUT_REVIEW", p + "/input");
        if (node.has("output")) error("TASK_OUTPUT_UNSUPPORTED", p + "/output");
        if (node.has("contained")) {
            JsonNode contained = node.path("contained");
            if (!contained.isArray() || contained.isEmpty()) error("TASK_CONTAINED_UNSUPPORTED", p + "/contained");
            else for (JsonNode child : contained) {
                if (!text(child, "resourceType").equals("Organization")) {
                    error("TASK_CONTAINED_UNSUPPORTED", p + "/contained");
                    break;
                }
            }
        }
        if (node.has("instantiatesCanonical") || node.has("_instantiatesCanonical"))
            error("TASK_CANONICAL_UNSUPPORTED", p + "/instantiatesCanonical");
        JsonNode focus = node.path("focus");
        String f = p + "/focus";
        if (!text(focus, "type").equals("Questionnaire")) {
            error("TASK_FOCUS_TYPE", f + "/type");
            return;
        }
        if (focus.has("reference") || focus.has("_reference"))
            error("TASK_LITERAL_REFERENCE_UNSUPPORTED", f + "/reference");
        if (node.has("instantiatesUri") || node.has("_instantiatesUri")) {
            result.put("route", "external");
            error("TASK_EXTERNAL_UNSUPPORTED", p + "/instantiatesUri");
            if (focus.has("identifier") || !forms.isEmpty()) error("TASK_MIXED_ROUTE", f);
            return;
        }
        JsonNode identifier = focus.path("identifier");
        String value = text(identifier, "value");
        if (value.isBlank() || !value.equals(value.strip()) || value.chars().anyMatch(Character::isISOControl))
            error("TASK_FOCUS_VALUE", f + "/identifier/value");
        String system = text(identifier, "system");
        switch (system) {
            case HN + "blankett-nummer", HN + "skjema-id" -> {
                result.put("route", system.substring(HN.length()));
                if (!p.isEmpty()) error("TASK_MIXED_ROUTE", f);
                warn("TASK_CATALOGUE_UNRESOLVED", f + "/identifier");
            }
            case URI_SYSTEM -> {
                result.put("route", "attached");
                if (!uuidUrn(value)) error("TASK_FOCUS_UUID", f + "/identifier/value");
                else if (forms.isEmpty()) error("TASK_ATTACHMENT_REQUIRED", f);
                else inspectVariants(forms, value, f);
            }
            default -> error("TASK_FOCUS_SYSTEM", f + "/identifier/system");
        }
    }

    private void inspectVariants(List<Resource> forms, String focus, String pointer) {
        Set<String> ids = new HashSet<>();
        Set<String> languages = new HashSet<>();
        Set<Canonical> canonicals = new HashSet<>();
        Resource match = null;
        for (Resource form : forms) {
            String p = form.pointer();
            JsonNode node = form.node();
            String id = text(node, "id");
            if (!GUID.matcher(id).matches()) error("TASK_FORM_UUID", p + "/id");
            else if (!ids.add(id.toLowerCase(Locale.ROOT))) error("TASK_DUPLICATE_ID", p + "/id");
            // NHN Task revision 124 links to Questionnaire.id, never the business identifier or canonical.
            boolean same = focus.equals(UUID_PREFIX + id);
            if (same) match = form;
            ObjectNode variant = variants.addObject().put("pointer", p).put("focusMatch", same);
            String tag = text(node, "language");
            if (languageTag(tag)) {
                if (!languages.add(tag.toLowerCase(Locale.ROOT))) error("TASK_DUPLICATE_LANGUAGE", p + "/language");
                if (DISPLAY_TAGS.contains(tag)) variant.put("language", tag);
                else warn("TASK_LANGUAGE_REVIEW", p + "/language");
            } else error("TASK_FORM_LANGUAGE", p + "/language");
            String url = text(node, "url");
            String version = text(node, "version");
            if (!url.isBlank() && !canonicals.add(new Canonical(url, version)))
                error("TASK_DUPLICATE_CANONICAL", p + "/url");
            if (url.isBlank() || version.isBlank()) warn("TASK_FORM_VERSION_REVIEW", p);
        }
        if (match == null) error("TASK_NO_MATCH", pointer + "/identifier/value");
        if (forms.size() > 1) warn("TASK_VARIANTS_UNVERIFIED", "/entry");
        if (blocked) return;
        result.put("focusPointer", match.pointer());
        if (forms.size() > 1) {
            JsonNode anchor = itemStructure(match.node());
            for (Resource form : forms) {
                if (form != match && !anchor.equals(itemStructure(form.node())))
                    warn("TASK_VARIANT_DIFFERENCE", form.pointer());
            }
        }
    }

    // Compare ordered item trees apart from item labels. Never use similarity to establish identity.
    private static JsonNode itemStructure(JsonNode questionnaire) {
        JsonNode items = questionnaire.path("item").deepCopy();
        stripLabels(items);
        return items;
    }

    private static void stripLabels(JsonNode items) {
        if (!items.isArray()) return;
        for (JsonNode item : items) {
            if (item instanceof ObjectNode question) {
                question.remove("text");
                stripLabels(question.path("item"));
            }
        }
    }
}
