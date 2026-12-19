package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.nio.ByteBuffer;
import java.time.DateTimeException;
import java.time.OffsetDateTime;
import java.util.HexFormat;
import java.util.UUID;
import static java.nio.charset.StandardCharsets.UTF_8;

/** Closed SDC 4.0.0 definition extraction for one synthetic self-report. No resolver or persistence. */
public final class SdcStatements {
    private static final String FORM_SHA256 = "452dd1e89c44e3b658e3a9036eec40d6976797847748eae8a6c93beb397c3e80";
    private static final String BASE = "http://hl7.org/fhir/StructureDefinition/";
    private static final String EXTRACT = "http://hl7.org/fhir/uv/sdc/StructureDefinition/sdc-questionnaire-definitionExtract";
    private static final String SYNTHETIC_ID = "synthetic-[A-Za-z0-9-]{1,54}";
    private static final String VERSION = "sdc-statements/1.0.0";

    private SdcStatements() {}

    /** All required answers and context must agree before any transaction preview leaves the converter. */
    public static ObjectNode run(ObjectNode request) {
        exact(request, "sdcVersion", "questionnaire", "response", "context");
        require("4.0.0".equals(request.path("sdcVersion").textValue()), "STATEMENT_SDC_VERSION");
        var q = request.get("questionnaire");
        var qr = request.get("response");
        var context = request.get("context");
        // The digest also fixes the status options, item requirements, expressions and all extension parts.
        require(FORM_SHA256.equals(digest(q)), "STATEMENT_QUESTIONNAIRE");
        var authored = checkHeader(q, qr, context);
        String responseHash = digest(qr);
        var result = JsonIO.MAPPER.createObjectNode();
        var entries = result.putObject("resource").put("resourceType", "Bundle")
                .put("type", "transaction").putArray("entry");
        var trace = result.putArray("trace");
        count(qr.get("item"), q.get("item").size());
        for (int i = 0; i < q.get("item").size(); i++) {
            var group = q.get("item").get(i);
            var answers = qr.get("item").get(i);
            match(group, answers, "item");
            count(answers.get("item"), group.get("item").size());
            var extensions = group.get("extension");
            var scope = extensions.get(0);
            require(EXTRACT.equals(scope.path("url").textValue()), "STATEMENT_SCOPE");
            String canonical = scope.at("/extension/0/valueCanonical").textValue();
            String type = switch (canonical) {
                case BASE + "MedicationStatement" -> "MedicationStatement";
                case BASE + "Condition" -> "Condition";
                default -> throw new IllegalArgumentException("STATEMENT_SCOPE");
            };
            var entry = entries.addObject().put("fullUrl", fullUrl(responseHash, type));
            var resource = entry.putObject("resource").put("resourceType", type);
            String item = "/item/" + i;
            String target = "/entry/" + i + "/resource";
            for (int j = 1; j < extensions.size(); j++) {
                var binding = extensions.get(j);
                String field = extractContext(binding, resource, qr);
                String source = field.equals("subject") ? "subject" : "source";
                trace(trace, item + "/extension/" + j, "/" + source, target + "/" + field);
            }
            for (int j = 0; j < group.get("item").size(); j++) {
                var question = group.get("item").get(j);
                var row = answers.get("item").get(j);
                match(question, row, "answer");
                count(row.get("answer"), 1);
                var answer = row.get("answer").get(0);
                String path = item + "/item/" + j;
                String suffix = extractAnswer(question, answer, resource, authored);
                // The answer has exactly one reviewed value[x]. R4 medication status takes the code alone.
                String source = path + "/answer/0/" + answer.fieldNames().next();
                if (suffix.equals("/status")) source += "/code";
                trace(trace, path + "/definition", source, target + suffix);
            }
            entry.putObject("request").put("method", "POST").put("url", type);
        }
        result.putObject("metadata").put("mapping", VERSION).put("questionnaireSha256", FORM_SHA256)
                .put("responseSha256", responseHash).put("contextSha256", digest(context))
                .put("responseIdPointer", "/response/id").put("responseVersionPointer", "/response/meta/versionId")
                .put("authorPointer", "/response/author").put("authoredPointer", "/response/authored");
        result.putArray("warnings").add("PREVIEW_ONLY_DO_NOT_SUBMIT").add("PATIENT_REPORT_UNVERIFIED")
                .add("CONDITION_UNCONFIRMED").add("CONDITION_TEXT_ONLY").add("MEDICATION_REFERENCE_UNRESOLVED")
                .add("MEDICATION_STATUS_CODE_ONLY").add("AUTHOR_AND_AUTHORED_IN_SOURCE_ONLY");
        return result;
    }

    private static OffsetDateTime checkHeader(JsonNode q, JsonNode qr, JsonNode context) {
        exact(context, "subject", "source", "author", "authored", "responseId", "responseVersion");
        exact(qr, "resourceType", "id", "meta", "questionnaire", "status", "subject", "authored",
                "author", "source", "item");
        exact(qr.get("meta"), "versionId");
        require("QuestionnaireResponse".equals(qr.path("resourceType").textValue())
                && "completed".equals(qr.path("status").textValue())
                && (q.get("url").textValue() + "|" + q.get("version").textValue())
                        .equals(qr.path("questionnaire").textValue()), "STATEMENT_RESPONSE");
        require(matches(qr.get("id"), SYNTHETIC_ID) && qr.get("id").equals(context.get("responseId"))
                && matches(qr.at("/meta/versionId"), "[1-9][0-9]{0,15}")
                && qr.at("/meta/versionId").equals(context.get("responseVersion"))
                && qr.get("authored").equals(context.get("authored")), "STATEMENT_CONTEXT");
        for (String field : new String[]{"subject", "source", "author"}) {
            String type = field.equals("author") ? "Practitioner" : "Patient";
            require(reference(qr.get(field), type).equals(context.get(field)), "STATEMENT_CONTEXT");
        }
        require(qr.get("source").equals(qr.get("subject")), "STATEMENT_SELF_REPORT");
        return time(qr.get("authored"));
    }

    /** Only the two literal FHIRPath selectors in the locked form can supply references. */
    private static String extractContext(JsonNode binding, ObjectNode resource, JsonNode qr) {
        var expression = binding.at("/extension/1/valueExpression");
        require((EXTRACT + "Value").equals(binding.path("url").textValue())
                && "text/fhirpath".equals(expression.path("language").textValue()), "STATEMENT_EXPRESSION");
        String type = resource.get("resourceType").textValue();
        String field = switch (expression.get("expression").textValue()) {
            case "%resource.subject" -> "subject";
            case "%resource.source" -> type.equals("MedicationStatement") ? "informationSource" : "asserter";
            default -> throw new IllegalArgumentException("STATEMENT_EXPRESSION");
        };
        require((BASE + type + "#" + type + "." + field).equals(binding.at("/extension/0/valueUri").textValue()),
                "STATEMENT_DEFINITION");
        resource.set(field, qr.get(field.equals("subject") ? "subject" : "source").deepCopy());
        return field;
    }

    /** Dispatch by the scoped R4 element ID. Return the concrete output path, including choice or array index. */
    private static String extractAnswer(JsonNode q, JsonNode answer, ObjectNode resource, OffsetDateTime authored) {
        String type = resource.get("resourceType").textValue();
        String definition = q.get("definition").textValue();
        require(definition.startsWith(BASE + type + "#" + type + "."), "STATEMENT_DEFINITION");
        return switch (definition.substring(definition.indexOf('#') + 1)) {
            case "MedicationStatement.medication[x]" -> {
                exact(answer, "valueReference");
                reference(answer.get("valueReference"), "Medication");
                resource.set("medicationReference", answer.get("valueReference").deepCopy());
                yield "/medicationReference";
            }
            case "MedicationStatement.status" -> {
                resource.set("status", coding(q, answer).get("code"));
                yield "/status";
            }
            case "MedicationStatement.effective[x]", "Condition.onset[x]" -> {
                exact(answer, "valueDateTime");
                var value = answer.get("valueDateTime");
                require(!time(value).isAfter(authored), "STATEMENT_FUTURE_EVENT");
                String field = type.equals("Condition") ? "onsetDateTime" : "effectiveDateTime";
                resource.set(field, value);
                yield "/" + field;
            }
            case "Condition.code.text" -> {
                exact(answer, "valueString");
                String text = answer.path("valueString").textValue();
                require(FhirR4Exporter.validText(text) && text.length() <= 256
                        && text.codePoints().noneMatch(Character::isISOControl), "STATEMENT_TEXT");
                resource.putObject("code").put("text", text);
                yield "/code/text";
            }
            case "Condition.verificationStatus.coding", "Condition.clinicalStatus.coding" -> {
                String field = definition.endsWith(".verificationStatus.coding") ? "verificationStatus" : "clinicalStatus";
                resource.putObject(field).putArray("coding").add(coding(q, answer));
                yield "/" + field + "/coding/0";
            }
            default -> throw new IllegalArgumentException("STATEMENT_DEFINITION");
        };
    }

    private static JsonNode coding(JsonNode q, JsonNode answer) {
        for (var option : q.get("answerOption")) {
            if (answer.equals(option)) return answer.get("valueCoding").deepCopy();
        }
        throw new IllegalArgumentException("STATEMENT_CODING");
    }

    private static void match(JsonNode q, JsonNode row, String child) {
        exact(row, "linkId", "text", child);
        require(q.get("linkId").equals(row.get("linkId")) && q.get("text").equals(row.get("text")), "STATEMENT_ITEM");
    }

    private static JsonNode reference(JsonNode node, String type) {
        exact(node, "reference");
        require(matches(node.get("reference"), type + "/" + SYNTHETIC_ID), "STATEMENT_REFERENCE");
        return node.get("reference");
    }

    private static OffsetDateTime time(JsonNode value) {
        require(matches(value, "[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(\\.[0-9]{1,9})?(Z|[+-][0-9]{2}:[0-9]{2})")
                && !value.textValue().endsWith("-00:00"), "STATEMENT_TIME");
        try {
            var parsed = OffsetDateTime.parse(value.textValue());
            require(parsed.getYear() > 0 && Math.abs(parsed.getOffset().getTotalSeconds()) <= 14 * 3600, "STATEMENT_TIME");
            return parsed;
        } catch (DateTimeException e) {
            throw new IllegalArgumentException("STATEMENT_TIME");
        }
    }

    private static boolean matches(JsonNode value, String pattern) {
        return value.isTextual() && value.textValue().matches(pattern);
    }

    private static void count(JsonNode items, int expected) {
        require(items.isArray() && items.size() == expected, "STATEMENT_COUNT");
    }

    private static void exact(JsonNode node, String... keys) {
        require(node != null && node.isObject() && node.size() == keys.length, "STATEMENT_SHAPE");
        for (String key : keys) require(node.hasNonNull(key), "STATEMENT_SHAPE");
    }

    private static void require(boolean valid, String code) {
        if (!valid) throw new IllegalArgumentException(code);
    }

    private static void trace(ArrayNode trace, String definition, String source, String target) {
        trace.addObject().put("definitionPointer", "/questionnaire" + definition)
                .put("sourcePointer", "/response" + source).put("targetPointer", target);
    }

    private static String digest(JsonNode node) {
        try { return SdcBridge.fingerprint(node); }
        catch (RuntimeException e) { throw new IllegalArgumentException("STATEMENT_SHAPE"); }
    }

    /** RFC 9562 version 8, first 128 bits of SHA-256 with UUID version and variant bits set. */
    private static String fullUrl(String responseHash, String type) {
        String name = VERSION + "/" + responseHash + "/" + type;
        var bytes = HexFormat.of().parseHex(Bridge.sha256(name.getBytes(UTF_8)), 0, 32);
        bytes[6] = (byte) ((bytes[6] & 0x0f) | 0x80);
        bytes[8] = (byte) ((bytes[8] & 0x3f) | 0x80);
        var bits = ByteBuffer.wrap(bytes);
        return "urn:uuid:" + new UUID(bits.getLong(), bits.getLong());
    }
}
