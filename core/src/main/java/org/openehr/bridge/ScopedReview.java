package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.util.*;

/** Account for every populated clinical property and keep native evidence separate from review assertions. */
final class ScopedReview {
    final ObjectNode report;
    private final ArrayNode issues;
    private final boolean sdc;

    ScopedReview(String operation, String format, String mode, String date, String layout, byte[] input,
                 String companionHash) {
        this(operation, format, mode, date, layout, input, companionHash, ScopedManifest.POLICY, "");
    }

    ScopedReview(String operation, String format, String mode, String date, String layout, byte[] input,
                 String companionHash, String policy, String evidence) {
        sdc = format.equals("sdc");
        var digest = Bridge.sha256(input);
        var key = String.join("|", policy, operation, format, mode, date, layout, digest, companionHash) + evidence;
        report = JsonIO.MAPPER.createObjectNode()
                .put("id", "scoped-" + Bridge.sha256(key.getBytes(java.nio.charset.StandardCharsets.UTF_8)))
                .put("policy", policy).put("operation", operation).put("format", format)
                .put("standard", sdc ? "FHIR R4 4.0.1 / SDC 4.0.0 review subset" : "openEHR OPT XML v1 review subset")
                .put("clinicalVersion", ClinicalRules.VERSION).put("mode", mode).put("layout", layout)
                .put("date", date).put("sourceSha256", digest).put("status", "blocked")
                .put("clinicalApproval", false).put("standaloneEquivalent", false)
                .put("semanticEquivalence", "not-assessed").put("behaviouralEquivalence", "not-assessed")
                .put("sourceReconstruction", false).put("externalValidation", "not-run-in-core");
        if (!companionHash.isEmpty()) report.put("manifestSha256", companionHash);
        issues = report.putArray("issues");
        // Only the cross-format summary gets the notice. A size refusal can finish the same report twice.
        if ("transfer".equals(operation)) ConversionWarning.attach(report);
    }

    void issue(String code, String path, String detail) {
        issues.addObject().put("code", code).put("path", path).put("detail", detail);
    }

    ObjectNode blocked(String code, String path) {
        String outcome = report.get("id").asText() + "|" + code + "|" + path;
        report.put("id", "scoped-" + Bridge.sha256(outcome.getBytes(java.nio.charset.StandardCharsets.UTF_8)));
        issue(code, path, switch (code) {
            case "SDC_SOURCE_LOCK" -> "The original file does not match its independent pin.";
            case "SDC_CANDIDATE_LOCK" -> "The supplied revision does not match its independent pin.";
            case "SDC_QUESTIONNAIRE_REQUIRED" -> "Supply a standalone R4 Questionnaire for review.";
            case "SDC_HEADER_UNSUPPORTED" -> "This R4 check excludes primitive metadata on url or version, root modifier extensions, inline release markers and R5 headers.";
            case "SDC_VERSION_INVALID" -> "A supplied version must be a nonblank string.";
            case "SDC_EXTENSIONS_INVALID" -> "Use a nonempty list of extensions with explicit URL strings.";
            case "SDC_ALGORITHM_DUPLICATE" -> "SDC permits at most one root version algorithm.";
            case "SDC_CONTENT_CHANGED" -> "Only missing publication declarations may be added. Preserve the version and all other content.";
            case "ABSENCE_POLICY_REQUIRED" -> "These structural alternatives need the full absence manifest.";
            case "RESERVED_MARKER" -> "A clinical name or ID conflicts with a technical marker. Review the original declaration.";
            case "OPTIONAL_COLLECTION_REQUIRED", "MULTIPLE_OPTIONAL_COLLECTIONS", "SINGLE_INHERITED_CHILD",
                 "SINGLE_BOOLEAN_ONLY", "OTHER_NULLABLE_FIELD", "EMPTY_REQUIRED_COLLECTION" ->
                    "This review requires one optional collection with a single inherited Boolean child and no other nullable fields.";
            case "AUTHORED_VIEW_UNSUPPORTED" -> "This mapping cannot preserve an authored view. The original definition is unchanged.";
            case "ALTERNATIVE_COUNT" -> "Each group occurrence requires exactly one native alternative, including absent details.";
            case "MARKER_MUST_BE_TRUE" -> "Technical markers require true. Only a clinical answer may supply false.";
            case "NARRATIVE_REQUIRED" -> "This policy requires a complete additional response narrative.";
            case "NARRATIVE_SCOPE" -> "Only the reviewed English patient interview and its ordered relative entries are supported.";
            case "NARRATIVE_MISMATCH" -> "The supplied text differs from the narrative derived from verified answers and context.";
            case "EXECUTION_LOCK" -> "Supply the exact separately pinned record execution context.";
            case "EXECUTION_SCHEMA", "EXECUTION_TIME" -> "Review the synthetic RM header, composer, language, setting and complete event start with offset.";
            case "EXECUTION_BINDING" -> "The execution context must name this definition, language and complete sample.";
            case "RECORD_SUBJECT" -> "One explicitly identified patient owns the historical evaluation. Keep each relative distinct from that patient.";
            case "RECORD_RESPONDENT" -> "This full-record interview requires the index patient as respondent for every history, including each relative's.";
            case "ABSENCE_COMPOSITION_HEADER" -> "The entire record header and EVALUATION must agree with the OPT and execution context.";
            case "ABSENCE_COMPOSITION_BOOLEAN" -> "Each selected ELEMENT requires a DV_BOOLEAN with one true or false JSON value. No coercion is permitted.";
            case "ABSENCE_COMPOSITION_ITEM", "ABSENCE_COMPOSITION_ITEMS", "ABSENCE_COMPOSITION_NODE", "ABSENCE_COMPOSITION_ORDER" ->
                    "Check the OPT node IDs, names, RM types, parentage, mandatory contents and order in the ITEM_TREE.";
            case "ABSENCE_COMPOSITION_LIMIT" -> "The record exceeds the bounded JSON size, depth or item budget.";
            case "ABSENCE_COMPOSITION_JSON" -> "Supply canonical JSON within the parser limits, without duplicate keys or trailing content.";
            case "CONTEXT_LOCK", "SAMPLE_LOCK", "DATA_LOCK", "BINDING_LOCK" ->
                    "Recheck the pinned context, occurrence order and exact revisions of the native files and manifest.";
            case "SAMPLE_ORDER" -> "Supply occurrences in depth-first model order. No identity or order is inferred.";
            case "FHIR_EMPTY_GROUP" -> "A required R4 group needs a child. The collection can be absent or empty.";
            case "STRICT_REQUIRES_NATIVE" -> "This model requires event scope and absence declarations outside the native format.";
            case "OPT_COLLECTION" -> "A CLUSTER needs a present nonempty items collection. No stronger requirement was substituted.";
            case "FHIR_BINDINGS" -> "Supply one explicit binding per group and field. Only display items can be unbound.";
            case "FHIR_NARRATIVE_EXISTS" -> "This draft already contains text. The bridge cannot replace it.";
            case "FHIR_NARRATIVE_SCOPE" -> "Only the independent English activity interview draft is supported.";
            case "FHIR_NARRATIVE" -> "The supplied text must match the narrative regenerated from the draft.";
            case "FHIR_OPTIONAL_MAX_OCCURS" -> "An optional repeat with a finite upper limit cannot use this extension policy.";
            case "FHIR_OPTIONAL_COLLECTION" -> "A required answer could force an optional collection to exist.";
            case "FHIR_UNIT" -> "Use a distinct UCUM code for each option and exactly the same case-sensitive symbol for display in this exchange.";
            case "LAYOUT" -> "Supply an authored view or explicitly select clinical-order for a definition without one.";
            case "MANIFEST_LOCK", "NATIVE_HASH_MISMATCH" -> "The supplied bytes differ from the pinned revision. Review the original pair.";
            case "MAPPING_REQUIRED" -> "Native properties alone cannot establish clinical ownership, time or absence rules.";
            case "IMPORT_BLOCKED" -> "Source declarations failed import. Read the incoming report before mapping.";
            case "PROJECTION_BLOCKED" -> "The destination cannot safely represent this definition. Read the outgoing report.";
            case "REVIEW_SIZE_LIMIT" -> "This review cannot be replayed within the document or string limits.";
            case "MANIFEST_CONFLICT", "CLINICAL_LOCK", "NATIVE_REPLAY", "NATIVE_CONTENT_CONFLICT" ->
                    "The joined declarations, native content and mapping evidence must agree exactly.";
            default -> "Outside the checked subset or invalid evidence. Review the source and the versioned mapping.";
        });
        return finish("blocked");
    }

    void nativeFacts(JsonNode facts, String hash) {
        report.put("nativeSha256", hash);
        var metadata = report.putObject("nativeMetadata");
        facts.properties().forEach(e -> {
            if (!e.getKey().equals("nodes")) metadata.set(e.getKey(), e.getValue());
        });
        issue("KEEP_NATIVE_EVIDENCE", "", sdc
                ? "Retain the exact draft for resource identity, explicit flags, version policy and any narrative. No SDC operation is implied."
                : "Retain the OPT for the template, archetype IDs, term dictionary, author and wrapper assumptions. EVALUATION is provisional.");
    }

    void identity(JsonNode model) {
        report.put("modelId", model.get("id").textValue()).put("modelVersion", model.get("version").textValue())
                .put("clinicalSha256", ScopedManifest.clinicalHash(model))
                .put("definitionSha256", ScopedManifest.definitionHash(model));
    }

    void account(JsonNode model, JsonNode manifest) {
        account(model, manifest, null);
    }

    void account(JsonNode model, JsonNode manifest, JsonNode branch) {
        String origin = manifest.get("origin").asText();
        report.put("origin", origin).put("layout", manifest.get("layout").asText())
                .put("comparison", origin.equals("projection") ? "manifest-assisted" : "independently-supplied-declarations");
        issue("REVIEW_ONLY", "", "Retain the native file and pinned companion together. No clinical write, runtime or approval.");
        issue("CONTEXT", "/context", "Subject, participants, timing, provenance and event identity require external evidence per occurrence.");
        var ledger = report.putArray("properties");
        boolean proposed = manifest.get("layout").asText().equals("clinical-order");
        if (proposed) issue("PROPOSED_VIEW", "/presentation", "Only a proposed clinical-order view was generated. No authored view was added.");
        if (sdc) issue("ENABLED_ANSWERS", "/clinical",
                "R4 counts apply to enabled groups and answers. They do not enforce the clinical collection or event model.");
        else issue("FORM_SEPARATE", "/presentation", "Presentation, bindings and behaviour require the companion.");
        for (var entry : model.properties()) {
            String name = entry.getKey();
            String carrier = switch (name) {
                case "clinical" -> null;
                case "schemaVersion", "status" -> "contract";
                case "language", "title" -> "native";
                case "id", "context" -> "companion";
                case "version" -> sdc ? "native" : "companion";
                case "presentation", "bindings", "rules" -> sdc ? "combined" : "companion";
                default -> throw new IllegalArgumentException("UNACCOUNTED_PROPERTY");
            };
            if (carrier != null) property(ledger, "/" + name, carrier);
        }
        var bindings = report.putArray("nativeBindings");
        int i = 0;
        for (var node : model.get("clinical")) {
            boolean owner = branch != null && node.get("id").equals(branch.get("groupId"));
            boolean alternative = branch != null && node.get("id").equals(branch.get("fieldId"));
            var link = manifest.get("links").get(i);
            String path = "/clinical/" + i++;
            bindings.addObject().put("path", path).put("id", node.get("id").asText()).put("key", link.get("key").asText());
            for (var field : node.properties()) {
                String name = field.getKey();
                String carrier = switch (name) {
                    case "kind", "valueType" -> "native";
                    case "parentId" -> "combined";
                    case "label" -> sdc && !proposed ? "companion" : "native";
                    case "id", "definition", "subject", "timing", "scopeId", "scope", "terms" -> "companion";
                    case "collection" -> owner ? "combined" : sdc ? "companion" : "native";
                    case "absence" -> sdc && !alternative ? "companion" : "combined";
                    case "occurs" -> alternative || sdc && link.has("presentMin") ? "combined" : "native";
                    case "countRange" -> sdc ? "native" : "companion";
                    case "units" -> sdc ? "combined" : "companion";
                    default -> throw new IllegalArgumentException("UNACCOUNTED_PROPERTY");
                };
                property(ledger, path + "/" + name, carrier);
            }
            if (node.has("scope"))
                issue("EVENT_SCOPE", path + "/scope", "The subject role, effective time, any recording time and interval containment stay external.");
            if (node.has("terms"))
                issue("UNVERIFIED_TERMS", path + "/terms", "The companion preserves unverified terminology assertions. No target coding was inferred.");
            if (owner) issue("COLLECTION_ALTERNATIVES", path + "/collection", sdc
                    ? "Exactly one answer per group is a companion rule. Omission is never evidence of absence."
                    : "One ELEMENT per CLUSTER represents the selected state. Marker truth requires a separate check.");
            if (alternative)
                issue("EXPLICIT_STATE", path + "/absence", "A clinical Boolean preserves false. A marker requires true and its exact pinned state or reason. No terminology or null flavour was inferred.");
            else if (node.has("absence") && ClinicalRules.nullable(node))
                issue("ABSENCE", path + "/absence", sdc
                        ? "An optional answer cannot encode required field presence or the permitted absence states. Check presentMin and absence."
                        : "Independent value existence is optional. A missing value does not supply a valid null flavour or justify an empty ELEMENT.");
            if (node.has("units"))
                issue("UNIT_LIMITS", path + "/units", sdc
                        ? "Coded unit options are native. Per-unit bounds and lexical precision require the companion. A Quantity answer lacks a unit version."
                        : "The OPT constrains the value type only. Enforce unit identities, bounds and precision outside the template.");
            if (!sdc && node.has("countRange"))
                issue("COUNT_LIMITS", path + "/countRange", "DV_COUNT alone does not enforce these magnitude bounds.");
        }
        var counts = report.putObject("coverage").put("clinicalNodes", bindings.size())
                .put("structurallyBound", bindings.size()).put("verifiedClinicalBindings", 0);
        for (var row : ledger) {
            String key = row.get("carrier").asText();
            counts.put(key, counts.path(key).asInt() + 1);
        }
    }

    private static void property(ArrayNode ledger, String path, String carrier) {
        ledger.addObject().put("path", path).put("carrier", carrier);
    }

    ObjectNode finish(String status) {
        report.put("status", status);
        StringBuilder text = new StringBuilder("# Clinical mapping review\n\n")
                .append(report.get("standard").asText()).append(" · ").append(status)
                .append("\n\nClinical and behavioural equivalence remain unassessed. Clinical use is blocked.\n\n");
        if (report.has("operationOutcome")) text.append("**Warning.** ").append(ConversionWarning.TEXT).append("\n\n");
        // Only controlled identifiers, hashes and counters go into Markdown. No model prompts or free text.
        for (var name : List.of("id", "operation", "mode", "policy", "date", "layout", "modelId", "modelVersion",
                "clinicalVersion", "sourceSha256", "definitionSha256", "nativeSha256", "manifestSha256",
                "targetFormat", "targetNativeSha256", "targetManifestSha256", "definitionNativeSha256",
                "contextSha256", "sampleSha256", "sourceDataSha256", "targetDataSha256", "targetContextSha256",
                "executionSha256", "recordValidation")) {
            if (report.has(name)) text.append("- ").append(name).append(" `")
                    .append(report.get(name).asText()).append("`\n");
        }
        if (report.has("coverage")) {
            var counts = report.get("coverage");
            text.append("\nStructurally linked ").append(counts.get("structurallyBound"))
                    .append(" of ").append(counts.get("clinicalNodes")).append(" clinical nodes. ")
                    .append("Verified clinical bindings ").append(counts.get("verifiedClinicalBindings")).append(".\n\n")
                    .append("| Property source | Count |\n|---|---:|\n");
            for (var source : List.of("native", "combined", "companion", "contract"))
                text.append("| ").append(source).append(" | ").append(counts.path(source).asInt()).append(" |\n");
        }
        text.append("\n## Review findings\n\n");
        for (var issue : issues) {
            text.append("- ").append(issue.get("code").asText()).append(" ")
                    .append(issue.get("path").asText()).append(" — ").append(issue.get("detail").asText()).append('\n');
        }
        for (var leg : List.of("incoming", "outgoing")) {
            if (!report.has(leg)) continue;
            var detail = report.get(leg);
            text.append("\n## ").append(leg).append(" · ").append(detail.get("status").asText()).append("\n\n");
            for (var issue : detail.get("issues"))
                text.append("- ").append(issue.get("code").asText()).append(" ")
                        .append(issue.get("path").asText()).append(" — ").append(issue.get("detail").asText()).append('\n');
        }
        var result = JsonIO.MAPPER.createObjectNode().put("schemaVersion", "1.0.0");
        result.set("report", report);
        report.put("markdown", text.toString());
        return result;
    }
}
