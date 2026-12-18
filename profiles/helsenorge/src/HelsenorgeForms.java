package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.net.URI;
import java.util.HashSet;
import java.util.Locale;
import java.util.Set;

/** Public NHN R4 form checks plus an explicitly smaller draft preparation subset. */
final class HelsenorgeForms {
    private static final String CORE = "http://hl7.org/fhir/StructureDefinition/";
    private static final String SDF = "http://ehelse.no/fhir/StructureDefinition/";
    private static final String SDC = "http://hl7.org/fhir/uv/sdc/StructureDefinition/";
    private static final Set<String> ROOT = Set.of("resourceType", "id", "url", "version", "name",
            "language", "status", "experimental", "title", "description", "purpose", "subjectType",
            "code", "item", "meta", "extension", "modifierExtension");
    private static final Set<String> ITEM = Set.of("linkId", "type", "text", "prefix", "code",
            "repeats", "required", "readOnly", "maxLength", "answerOption", "answerValueSet",
            "enableWhen", "enableBehavior", "item", "extension", "modifierExtension");
    private static final Set<String> CODING = Set.of("system", "code", "version", "display", "userSelected");
    private static final Set<String> FAMILIES = Set.of("nb", "nn", "en");
    private final Helsenorge.Review review;
    private final ObjectNode summary = JsonIO.MAPPER.createObjectNode();
    private final Set<String> links = new HashSet<>();
    private int count, conditions, codes, national, options;

    private HelsenorgeForms(Helsenorge.Review review) { this.review = review; }

    static boolean language(String tag) {
        return tag != null && tag.length() <= 48 && tag.matches("[A-Za-z]{2,8}(-[A-Za-z0-9]{1,8})*")
                && !tag.split("-")[0].equalsIgnoreCase("und") && DefinitionQuestionnaire.language(tag);
    }

    static boolean name(String name) { return name != null && name.matches("[A-Z][A-Za-z0-9_]{0,254}"); }
    static boolean canonical(String value) {
        if (value == null || value.length() > 1024 || value.contains("|")) return false;
        try {
            URI uri = URI.create(value);
            return uri.getHost() != null && !value.contains("@") && ("https".equals(uri.getScheme()) || "http".equals(uri.getScheme()))
                    && uri.getUserInfo() == null && uri.getQuery() == null && uri.getFragment() == null;
        } catch (IllegalArgumentException ex) { return false; }
    }
    static boolean version(String value) { return value != null && value.matches("[A-Za-z0-9][A-Za-z0-9_.+-]{0,95}"); }
    static boolean codingSystem(String system) {
        return canonical(system) || system != null && system.length() <= 256
                && system.matches("urn:oid:[0-2](\\.(0|[1-9][0-9]*))+");
    }

    // R4 code permits single internal spaces only. Trimming would change the identifier.
    static boolean code(JsonNode node) {
        if (!label(node)) return false;
        String code = node.textValue();
        return code.length() <= 4096 && !code.startsWith(" ") && !code.endsWith(" ") && !code.contains("  ")
                && code.codePoints().noneMatch(c -> c != ' ' && (Character.isSpaceChar(c) || Character.isWhitespace(c)));
    }
    static boolean subset(JsonNode node, Set<String> fields) {
        return node.isObject() && node.properties().stream().allMatch(p -> fields.contains(p.getKey()));
    }
    static boolean label(JsonNode node) {
        String value = node.textValue();
        return FhirR4Exporter.validText(value) && value.length() <= 8192
                && value.codePoints().noneMatch(c -> c >= 0x202a && c <= 0x202e || c >= 0x2066 && c <= 0x2069);
    }

    static void inspect(JsonNode q, byte[] bytes, Helsenorge.Review review) {
        var check = new HelsenorgeForms(review);
        review.result.set("formCheck", check.summary);
        check.read(q, bytes);
        check.summary.put("itemCount", check.count).put("conditionCount", check.conditions)
                .put("codingCount", check.codes).put("norwegianOidCount", check.national)
                .put("answerOptionCount", check.options).put("terminologyStatus", "not-validated")
                .put("status", review.blocked() ? "blocked" : "review");
    }

    private void fail(String path, String code) { review.error("questionnaire", path, code); }
    private void warn(String path, String code) { review.warn("questionnaire", path, code); }

    private void lists(JsonNode node, String path, String... names) {
        for (String name : names)
            if (node.has(name) && (!node.get(name).isArray() || node.get(name).isEmpty()))
                fail(path + "/" + name, "Q_ARRAY_REQUIRED");
    }

    private void read(JsonNode q, byte[] bytes) {
        if (!"Questionnaire".equals(q.path("resourceType").textValue())) {
            fail("/resourceType", "Q_EXPECTED");
            return;
        }
        if (!subset(q, ROOT)) fail("", "Q_RESOURCE_FIELDS_UNSUPPORTED");
        lists(q, "", "extension", "code", "item");
        for (String field : java.util.List.of("description", "purpose"))
            if (q.has(field) && !label(q.get(field))) fail("/" + field, "Q_TEXT_REQUIRED");
        if (!label(q.path("title"))) fail("/title", "SDF_TITLE_REQUIRED");
        if (!name(q.path("name").textValue())) fail("/name", "SDF_TECHNICAL_NAME_REQUIRED");
        if (!Set.of("draft", "active").contains(q.path("status").asText("")))
            fail("/status", "SDF_STATUS_UNRESOLVED");
        String lang = q.path("language").textValue();
        if (!language(lang)) fail("/language", "Q_LANGUAGE_REQUIRED");
        else if (!FAMILIES.contains(lang.split("-")[0].toLowerCase(Locale.ROOT)))
            warn("/language", "LANGUAGE_OUTSIDE_TESTED_SET");
        if (!canonical(q.path("url").textValue())) fail("/url", "Q_CANONICAL_REQUIRED");
        if (!version(q.path("version").textValue())) fail("/version", "Q_BUSINESS_VERSION_REQUIRED");
        if (q.has("subjectType") && (!q.path("subjectType").isArray() || q.path("subjectType").size() != 1
                || !"Patient".equals(q.at("/subjectType/0").textValue()))) fail("/subjectType", "SUBJECT_SCOPE_REVIEW");
        if (q.has("meta")) metadata(q.get("meta"));
        extensions(q, "", false);
        codings(q, "");
        if (!q.path("item").isArray() || q.path("item").isEmpty()) fail("/item", "Q_ITEMS_REQUIRED");
        items(q.path("item"), "/item", 1);
        // Delegate release, ID, dependency cycle, answer[x] and comparator checks to the R4 reader.
        try {
            FhirR4Importer.importQuestionnaire(bytes);
        } catch (IllegalArgumentException invalid) {
            fail("", "Q_R4_READER_REFUSED");
        }
        warn("", "SDF_DRAFT_PROFILE_UNVERIFIED");
    }

    private void metadata(JsonNode meta) {
        lists(meta, "/meta", "profile", "security");
        if (meta.has("security")) {
            fail("/meta/security", "ACCESS_POLICY_UNRESOLVED");
            int i = 0;
            for (var entry : meta.path("security")) {
                String pointer = "/meta/security/" + i++;
                switch (entry.path("system").asText("")) {
                    case "urn:oid:2.16.578.1.12.4.1.1.7618" -> warn(pointer, "VOLVEN_SERVICE_AREA_REVIEW");
                    case "urn:oid:2.16.578.1.12.4.1.1.9603" -> warn(pointer, "VOLVEN_ACCESS_RESTRICTION_REVIEW");
                    case "http://helsenorge.no/fhir/KanUtføresAv", "http://helsenorge.no/fhir/KanUtforesAv" ->
                            warn(pointer, "PERFORMER_SYSTEM_CONFLICT");
                    default -> warn(pointer, "SECURITY_CODING_UNRESOLVED");
                }
            }
        }
        if (!subset(meta, Set.of("security", "profile"))) fail("/meta", "Q_METADATA_REQUIRES_REVIEW");
        for (var profile : meta.path("profile")) {
            String url = profile.asText("");
            if (url.equals(SDF + "sdf-Questionnaire")) warn("/meta/profile", "SDF_PROFILE_SUPPLIED_UNVERIFIED");
            else if (!url.equals(CORE + "Questionnaire") && !url.equals(CORE + "Questionnaire|4.0.1"))
                fail("/meta/profile", "Q_PROFILE_UNSUPPORTED");
        }
    }

    private void items(JsonNode rows, String path, int depth) {
        if (depth > 16 || !rows.isArray()) { fail(path, "Q_ITEM_STRUCTURE"); return; }
        int i = 0;
        for (var row : rows) {
            if (++count > 256) throw new IllegalArgumentException("HN_LIMIT");
            String p = path + "/" + i++;
            if (!subset(row, ITEM)) fail(p, "Q_ITEM_FIELDS_UNSUPPORTED");
            lists(row, p, "item", "extension", "code", "enableWhen", "answerOption");
            if (row.has("prefix") && !label(row.get("prefix"))) fail(p + "/prefix", "Q_TEXT_REQUIRED");
            if (!label(row.path("text"))) fail(p + "/text", "Q_TEXT_REQUIRED");
            if (!row.path("linkId").isTextual() || !links.add(row.path("linkId").asText()))
                fail(p + "/linkId", "SDF_LINK_ID");
            switch (row.path("type").asText("")) {
                case "url", "reference" -> fail(p + "/type", "SDF_EXCLUDED_TYPE");
                case "attachment" -> fail(p + "/type", "ATTACHMENT_REVIEW");
                case "boolean" -> {
                    warn(p, row.path("required").asBoolean() ? "REQUIRED_BOOLEAN_ABSENCE_REVIEW"
                            : "OPTIONAL_BOOLEAN_ABSENCE_REVIEW");
                }
                case "choice", "open-choice" -> {
                    if (!row.has("answerOption") && !row.has("answerValueSet")) fail(p, "CHOICE_SOURCE_MISSING");
                }
                case "group", "display", "integer", "date", "dateTime", "time", "string", "text", "decimal",
                        "quantity" -> { }
                default -> fail(p + "/type", "Q_ITEM_TYPE");
            }
            if (row.has("enableWhen")) {
                conditions += row.path("enableWhen").size();
                warn(p + "/enableWhen", "Q_CONDITIONS_REQUIRE_RESPONSE");
                int j = 0;
                for (var rule : row.path("enableWhen")) {
                    String at = p + "/enableWhen/" + j++;
                    if (rule.size() != 3 || rule.has("answerReference") || rule.has("answerQuantity"))
                        fail(at, "Q_CONDITION_UNSUPPORTED");
                    if (rule.has("answerCoding")) coding(rule.path("answerCoding"), at + "/answerCoding");
                }
            }
            if (row.has("answerValueSet")) fail(p + "/answerValueSet", "VALUE_SET_UNRESOLVED");
            if (row.has("answerOption")) {
                var seen = new HashSet<JsonNode>();
                int optionIndex = 0;
                for (var option : row.path("answerOption")) {
                    String at = p + "/answerOption/" + optionIndex++;
                    options++;
                    if (!subset(option, Set.of("valueCoding")) || !option.has("valueCoding")) {
                        fail(at, "ANSWER_OPTION_UNSUPPORTED");
                        continue;
                    }
                    var value = option.path("valueCoding");
                    coding(value, at + "/valueCoding");
                    var key = JsonIO.MAPPER.createArrayNode().add(value.path("system"))
                            .add(value.path("version")).add(value.path("code"));
                    if (!seen.add(key)) fail(at, "ANSWER_OPTION_DUPLICATE");
                }
            }
            codings(row, p);
            extensions(row, p, true);
            if (row.has("item")) items(row.path("item"), p + "/item", depth + 1);
        }
    }

    private void codings(JsonNode owner, String path) {
        int i = 0;
        for (var code : owner.path("code")) coding(code, path + "/code/" + i++);
    }

    private void coding(JsonNode node, String path) {
        codes++;
        if (!subset(node, CODING) || !label(node.path("system")) || !code(node.path("code"))
                || (node.has("version") && !label(node.path("version")))
                || (node.has("display") && !label(node.path("display")))
                || (node.has("userSelected") && !node.get("userSelected").isBoolean())) {
            fail(path, "CODING_INCOMPLETE");
            return;
        }
        String system = node.get("system").textValue();
        if (system.startsWith("urn:oid:2.16.578.")) {
            national++;
            warn(path, "NORWEGIAN_OID_UNVERIFIED");
        }
        if (!node.has("version")) warn(path, "TERMINOLOGY_VERSION_UNSPECIFIED");
        if (!codingSystem(system)) fail(path, "CODING_SYSTEM_UNSUPPORTED");
    }

    private void extensions(JsonNode node, String path, boolean item) {
        if (node.has("modifierExtension")) fail(path + "/modifierExtension", "MODIFIER_UNSUPPORTED");
        int i = 0;
        for (var ext : node.path("extension")) {
            String p = path + "/extension/" + i++;
            String url = ext.path("url").asText("");
            switch (url) {
                case SDF + "sdf-questionnaire-endpoint",
                     "https://helsenorge.no/fhir/StructureDefinition/external-prefill-source" ->
                        fail(p, "ENDPOINT_BLOCKED");
                case SDF + "sdf-authenticationrequirement", SDF + "sdf-canbeperformedby",
                     SDF + "sdf-accessibilitytoresponse", SDF + "sdf-discretion" ->
                        fail(p, "ACCESS_POLICY_UNRESOLVED");
                case SDF + "sdf-fhirpath", SDF + "sdf-calculatedExpression" -> fail(p, "SDF_EXPRESSION_UNSUPPORTED");
                case SDF + "repeatstext", SDF + "validationtext",
                     "http://helsenorge.no/fhir/StructureDefinition/sdf-sublabel" -> fail(p, "LOCALIZED_EXTENSION_REVIEW");
                case CORE + "questionnaire-itemControl" -> {
                    var concept = ext.path("valueCodeableConcept");
                    if (!item || !subset(concept, Set.of("coding")) || !concept.path("coding").isArray()
                            || concept.path("coding").isEmpty() || ext.size() != 2)
                        fail(p, "ITEM_CONTROL_R4_SHAPE");
                    else {
                        int n = 0;
                        for (var value : concept.get("coding")) coding(value, p + "/valueCodeableConcept/coding/" + n++);
                        warn(p, "ITEM_CONTROL_WIRE_CONFLICT");
                    }
                }
                case CORE + "questionnaire-unit", CORE + "questionnaire-unitOption" -> {
                    var unit = ext.path("valueCoding");
                    String type = node.path("type").asText("");
                    boolean fits = url.endsWith("unitOption") ? type.equals("quantity")
                            : type.equals("integer") || type.equals("decimal");
                    if (!item || !fits || ext.size() != 2 || !"http://unitsofmeasure.org".equals(unit.path("system").asText()))
                        fail(p, "UNIT_EXTENSION_SHAPE");
                    else {
                        coding(unit, p + "/valueCoding");
                        warn(p, "UCUM_NOT_VALIDATED");
                    }
                }
                case CORE + "questionnaire-hidden", CORE + "regex", CORE + "ordinalValue",
                     CORE + "maxDecimalPlaces", CORE + "minLength", CORE + "minValue", CORE + "maxValue",
                     CORE + "entryFormat" -> fail(p, "BEHAVIOUR_REVIEW_REQUIRED");
                default -> fail(p, url.startsWith(SDC) ? "SDC_BEHAVIOUR_UNSUPPORTED" : "EXTENSION_UNSUPPORTED");
            }
        }
    }
}
