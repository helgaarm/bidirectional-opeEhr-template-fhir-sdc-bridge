package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.time.OffsetDateTime;
import java.time.format.DateTimeParseException;
import java.util.HashSet;
import java.util.Map;
import java.util.UUID;

import static java.nio.charset.StandardCharsets.UTF_8;

/** Two pinned R4 synthetic measurement agreements. Creates a review preview entirely in memory. */
public final class SdcObservations {
    private static final String EXTRACT =
            "http://hl7.org/fhir/uv/sdc/StructureDefinition/sdc-questionnaire-observationExtract";
    private static final Map<String, String> MAPPINGS = Map.of(
            "3.0.0", "c27543100915d3099464a7e4fd04e4e800ed89c245f867bd9e356fb6f756639b",
            "4.0.0", "325bfe396ab397c49a90a71a7126be60b8c792ba42aef064e0195c0f8e7b66b2");

    private final JsonNode mapping, group, response, context;
    private final ArrayNode entries = JsonIO.MAPPER.createArrayNode();
    private final ArrayNode trace = JsonIO.MAPPER.createArrayNode();
    private int excluded;

    /** Requires a bounded request parsed with decimal scale intact. No references are resolved. */
    public static ObjectNode run(ObjectNode request) {
        exact(request, "sdcVersion", "mapping", "questionnaire", "response", "context");
        return new SdcObservations(request).preview();
    }

    private SdcObservations(ObjectNode request) {
        var release = request.get("sdcVersion").textValue();
        require(release != null && MAPPINGS.containsKey(release), "OBS_RELEASE");
        mapping = request.get("mapping");
        require(MAPPINGS.get(release).equals(SdcBridge.fingerprint(mapping)), "OBS_MAPPING");
        var questionnaire = request.get("questionnaire");
        require(SdcBridge.fingerprint(questionnaire).equals(mapping.get("questionnaireSha256").textValue()), "OBS_QUESTIONNAIRE");
        group = questionnaire.at("/item/0");
        response = request.get("response");
        context = request.get("context");
        checkDefinitions(release);
        checkOrigin(release);
    }

    // The digest pins all form fields, including text, order and the absence of other extensions.
    // Check the supported instruction and coding against the mapping before copying any values.
    private void checkDefinitions(String release) {
        for (int i = 0; i < mapping.get("items").size(); i++) {
            var rule = mapping.get("items").get(i);
            var item = group.get("item").get(i);
            require(item.get("linkId").equals(rule.get("linkId")), "OBS_MAPPING");
            if ("exclude".equals(rule.get("target").textValue())) {
                require(!item.has("code") && !item.has("extension"), "OBS_EXCLUSION");
                continue;
            }
            var ext = item.at("/extension/0");
            boolean independent = release.equals("3.0.0")
                    ? ext.path("valueBoolean").isBoolean() && ext.get("valueBoolean").booleanValue()
                    : "independent".equals(ext.path("valueCode").textValue());
            require(EXTRACT.equals(ext.path("url").textValue()) && independent
                    && item.at("/code/0").equals(rule.get("coding")), "OBS_INSTRUCTION");
        }
    }

    private void checkOrigin(String release) {
        exact(response, "resourceType", "id", "meta", "questionnaire", "status", "subject", "authored", "author", "item");
        exact(response.get("meta"), "versionId");
        exact(response.get("subject"), "reference");
        exact(response.get("author"), "reference");
        exact(context, "origin", "response", "subject", "performer", "observationStatus", "issued", "readings");
        String id = "synthetic-readings-stu" + release.charAt(0);
        require("QuestionnaireResponse".equals(response.get("resourceType").textValue())
                && id.equals(response.get("id").textValue())
                && "1".equals(response.at("/meta/versionId").textValue())
                && ("QuestionnaireResponse/" + id + "/_history/1").equals(context.get("response").textValue())
                && mapping.get("questionnaire").equals(response.get("questionnaire")), "OBS_RESPONSE");
        require("completed".equals(response.get("status").textValue())
                && "new-readings".equals(context.get("origin").textValue())
                && "final".equals(context.get("observationStatus").textValue())
                && context.get("issued").equals(response.get("authored")), "OBS_CONTEXT");
        require("Patient/synthetic-1".equals(context.get("subject").textValue())
                && context.get("subject").equals(response.at("/subject/reference"))
                && "Practitioner/synthetic-recorder".equals(context.get("performer").textValue())
                && context.get("performer").equals(response.at("/author/reference")), "OBS_REFERENCE");
    }

    private ObjectNode preview() {
        var groups = response.get("item");
        var times = context.get("readings");
        require(groups.isArray() && !groups.isEmpty() && groups.size() <= 16
                && times.isArray() && groups.size() == times.size(), "OBS_READINGS");
        var issued = time(context.get("issued"));
        var ids = new HashSet<String>();
        for (int i = 0; i < groups.size(); i++) {
            var row = groups.get(i);
            var timing = times.get(i);
            exact(row, "id", "linkId", "text", "item");
            exact(timing, "readingId", "effectiveDateTime");
            String id = row.get("id").textValue();
            require(id != null && id.matches("reading-[1-9][0-9]{0,3}") && ids.add(id)
                    && id.equals(timing.get("readingId").textValue()), "OBS_READING_ID");
            require(!time(timing.get("effectiveDateTime")).isAfter(issued), "OBS_EFFECTIVE_AFTER_ISSUE");
            require(group.get("linkId").equals(row.get("linkId")) && group.get("text").equals(row.get("text"))
                    && row.get("item").isArray(), "OBS_GROUP");
            reading(i, row, timing);
        }
        var result = JsonIO.MAPPER.createObjectNode();
        result.putObject("resource").put("resourceType", "Bundle").put("type", "transaction").set("entry", entries);
        result.set("trace", trace);
        var warnings = result.putArray("warnings").add("PREVIEW_ONLY_DO_NOT_SUBMIT")
                .add("SYNTHETIC_CODING_ONLY").add("REFERENCES_NOT_VERIFIED").add("CLINICAL_TIMES_FROM_CONTEXT");
        if (excluded > 0) warnings.add("REMARKS_EXCLUDED_FROM_OBSERVATIONS");
        var metadata = result.putObject("metadata").put("mappingId", mapping.get("id").textValue())
                .put("mappingVersion", mapping.get("version").textValue())
                .put("mappingSha256", MAPPINGS.get(mapping.get("sdcVersion").textValue()))
                .put("questionnaireSha256", mapping.get("questionnaireSha256").textValue())
                .put("responseSha256", SdcBridge.fingerprint(response)).put("contextSha256", SdcBridge.fingerprint(context))
                .put("observations", entries.size()).put("excludedAnswers", excluded);
        metadata.putObject("provenance").put("subjectPointer", "/response/subject/reference")
                .put("performerPointer", "/context/performer").put("issuedPointer", "/context/issued")
                .put("derivedFromPointer", "/context/response").put("statusPointer", "/context/observationStatus");
        return result;
    }

    // Advance the response cursor only for present items. Optional omissions never shift the
    // definition index or borrow an answer or effective time from another reading.
    private void reading(int index, JsonNode row, JsonNode timing) {
        String parent = "/response/item/" + index;
        var children = row.get("item");
        int next = 0;
        for (int i = 0; i < group.get("item").size(); i++) {
            var definition = group.get("item").get(i);
            var rule = mapping.get("items").get(i);
            String linkId = definition.get("linkId").textValue();
            if (!linkId.equals(children.path(next).path("linkId").textValue())) {
                require(!definition.path("required").asBoolean(), "OBS_REQUIRED_OR_ORDER");
                trace(i, parent, "omitted-optional");
                continue;
            }
            String item = parent + "/item/" + next;
            var child = children.get(next++);
            exact(child, "linkId", "text", "answer");
            require(definition.get("text").equals(child.get("text")), "OBS_TEXT");
            var answers = child.get("answer");
            require(answers.isArray() && !answers.isEmpty() && answers.size() <= 8
                    && (definition.path("repeats").asBoolean() || answers.size() == 1), "OBS_CARDINALITY");
            String target = rule.get("target").textValue();
            for (int j = 0; j < answers.size(); j++) {
                var answer = answers.get(j);
                String source = item + "/answer/" + j + "/";
                if ("exclude".equals(target)) {
                    exact(answer, "valueString");
                    String text = answer.get("valueString").textValue();
                    require(text != null && text.length() <= 4096 && text.indexOf('\r') < 0
                            && FhirR4Exporter.validText(text), "OBS_NOTE");
                    trace(i, source + "valueString", "excluded-by-mapping");
                    excluded++;
                } else {
                    exact(answer, target);
                    var value = answer.get(target);
                    checkValue(target, value, rule);
                    trace(i, source + target, "preview-create")
                            .put("codePointer", "/questionnaire/item/0/item/" + i + "/code/0")
                            .put("effectivePointer", "/context/readings/" + index + "/effectiveDateTime")
                            .put("targetPointer", "/entry/" + entries.size() + "/resource/" + target);
                    addObservation(row.get("id").textValue(), timing, definition, target, value);
                }
            }
        }
        require(next == children.size(), "OBS_UNKNOWN_DUPLICATE_OR_ORDER");
    }

    private ObjectNode trace(int i, String source, String disposition) {
        return trace.addObject().put("sourcePointer", source).put("disposition", disposition)
                .put("questionnairePointer", "/questionnaire/item/0/item/" + i)
                .put("mappingPointer", "/mapping/items/" + i);
    }

    private static void checkValue(String target, JsonNode value, JsonNode rule) {
        switch (target) {
            case "valueInteger" -> require(value.isIntegralNumber() && value.canConvertToInt()
                    && value.intValue() >= 0, "OBS_COUNT");
            case "valueQuantity" -> {
                exact(value, "value", "unit", "system", "code");
                require(rule.get("system").equals(value.get("system"))
                        && rule.get("unit").equals(value.get("unit"))
                        && rule.get("unit").equals(value.get("code")), "OBS_UNIT");
                var number = value.get("value");
                require(number.isIntegralNumber() || number.isBigDecimal(), "OBS_MAGNITUDE");
                var decimal = number.decimalValue();
                require(decimal.signum() > 0 && decimal.precision() <= 12
                        && decimal.scale() >= 0 && decimal.scale() <= 4, "OBS_MAGNITUDE");
            }
            default -> throw new IllegalArgumentException("OBS_TARGET");
        }
    }

    private void addObservation(String readingId, JsonNode timing, JsonNode item, String target, JsonNode value) {
        String source = context.get("response").textValue();
        // Deterministic intra-Bundle name only. Never a server resource id or an update key.
        String name = String.join("|", source, readingId, item.get("linkId").textValue());
        var entry = entries.addObject().put("fullUrl", "urn:uuid:" + UUID.nameUUIDFromBytes(name.getBytes(UTF_8)));
        var obs = entry.putObject("resource").put("resourceType", "Observation")
                .put("status", context.get("observationStatus").textValue());
        obs.putObject("code").set("coding", item.get("code").deepCopy());
        obs.set("subject", response.get("subject").deepCopy());
        obs.put("effectiveDateTime", timing.get("effectiveDateTime").textValue())
                .put("issued", context.get("issued").textValue());
        obs.putArray("performer").addObject().put("reference", context.get("performer").textValue());
        obs.set(target, value.deepCopy());
        obs.putArray("derivedFrom").addObject().put("reference", source);
        entry.putObject("request").put("method", "POST").put("url", "Observation");
    }

    private static OffsetDateTime time(JsonNode value) {
        String text = value.textValue();
        require(text != null && text.matches("[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(Z|[+-][0-9]{2}:[0-9]{2})")
                && !text.endsWith("-00:00"), "OBS_TIME");
        try {
            var time = OffsetDateTime.parse(text);
            require(time.getYear() > 0 && Math.abs(time.getOffset().getTotalSeconds()) <= 14 * 3600, "OBS_TIME");
            return time;
        } catch (DateTimeParseException e) {
            throw new IllegalArgumentException("OBS_TIME");
        }
    }

    private static void exact(JsonNode node, String... fields) {
        require(node != null && node.isObject() && node.size() == fields.length, "OBS_SHAPE");
        for (String field : fields) require(node.hasNonNull(field), "OBS_SHAPE");
    }

    private static void require(boolean valid, String code) {
        if (!valid) throw new IllegalArgumentException(code);
    }
}
