package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.cfg.JsonNodeFeature;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.util.HashSet;
import java.util.Map;

import static java.nio.charset.StandardCharsets.UTF_8;

/**
 * Matches a synthetic RESULT_SET capture to one fixed single-EHR read.
 * No query evaluation or network access. ClinicalData must check each candidate before use.
 */
public final class SdcAql {
    public static final String VERSION = "1.0.0";
    private static final String QUERY = "SELECT e/ehr_id/value AS ehr_id, c AS composition "
            + "FROM EHR e CONTAINS COMPOSITION c "
            + "WHERE e/ehr_id/value = $ehr_id AND c/archetype_details/template_id/value = $template_id";
    private static final String SUBJECT = "Patient/synthetic-1";
    private static final String EHR = "11111111-1111-4111-8111-111111111111";
    private record Model(String template, String composition, String entry) {}
    private static final Map<String, Model> MODELS = Map.of(
            "measurements", new Model("bridge-draft-8bfaf4238cd722a5.v0",
                    "openEHR-EHR-COMPOSITION.bridge_draft_8bfaf4238cd722a5.v0",
                    "openEHR-EHR-EVALUATION.bridge_draft_8bfaf4238cd722a5.v0"),
            "medicines", new Model("bridge-draft-6ce605cf090dac92.v0",
                    "openEHR-EHR-COMPOSITION.bridge_draft_6ce605cf090dac92.v0",
                    "openEHR-EHR-EVALUATION.bridge_draft_6ce605cf090dac92.v0"));

    private SdcAql() {}

    private static Model model(String caseName) {
        var selected = caseName == null ? null : MODELS.get(caseName);
        if (selected == null) throw new IllegalArgumentException("AQL_CASE");
        return selected;
    }

    /** Build the local ad-hoc Query API body. Both parameter values come from the fixture agreement. */
    public static ObjectNode query(String caseName) {
        return query(model(caseName));
    }

    private static ObjectNode query(Model model) {
        var body = JsonIO.MAPPER.createObjectNode().put("q", QUERY);
        body.putObject("query_parameters").put("ehr_id", EHR).put("template_id", model.template());
        return body;
    }

    /** Supply a bounded JSON tree read with decimal scale preserved. Row order confers no priority. */
    public static ObjectNode run(ObjectNode request) {
        if (request == null || request.size() != 7 || !"4.0.0".equals(request.path("sdcVersion").textValue())
                || !VERSION.equals(request.path("queryVersion").textValue()))
            throw new IllegalArgumentException("AQL_REQUEST");
        if (!SUBJECT.equals(request.path("subject").textValue()))
            throw new IllegalArgumentException("AQL_SUBJECT");
        var model = model(request.path("case").textValue());
        var expected = query(model);
        if (!expected.equals(request.path("query"))) throw new IllegalArgumentException("AQL_QUERY_OR_PARAMETERS");

        var result = request.path("resultSet");
        if (!result.isObject() || result.size() != 3 || !QUERY.equals(result.path("q").textValue()))
            throw new IllegalArgumentException("AQL_RESULT_SET");
        var columns = JsonIO.MAPPER.createArrayNode();
        columns.addObject().put("name", "ehr_id").put("path", "/ehr_id/value");
        columns.addObject().put("name", "composition");
        if (!columns.equals(result.path("columns"))) throw new IllegalArgumentException("AQL_COLUMNS");
        var rows = result.path("rows");
        var ids = request.path("snapshotIds");
        if (!rows.isArray() || rows.size() > 8 || !ids.isArray() || ids.size() != rows.size())
            throw new IllegalArgumentException("AQL_ROWS");

        var parameters = expected.path("query_parameters");
        var out = JsonIO.MAPPER.createObjectNode();
        var sources = out.putObject("resource").putArray("sources");
        var trace = out.putArray("trace");
        var seen = new HashSet<String>();
        for (int i = 0; i < rows.size(); i++) {
            String id = ids.path(i).textValue();
            if (id == null || !id.matches("snapshot-[1-9][0-9]?") || !seen.add(id))
                throw new IllegalArgumentException("AQL_SNAPSHOT_ID");
            var row = rows.path(i);
            if (!row.isArray() || row.size() != 2) throw new IllegalArgumentException("AQL_ROW_SHAPE");
            if (!EHR.equals(row.path(0).textValue())) throw new IllegalArgumentException("AQL_ROW_EHR");
            var composition = row.path(1);
            checkIdentity(composition, model);
            String digest = hash(composition, 256 * 1024);
            sources.addObject().put("id", id).set("composition", composition.deepCopy());
            trace.addObject().put("sourceId", id).put("sourcePointer", "/resultSet/rows/" + i + "/1")
                    .put("targetPointer", "/sources/" + i + "/composition").put("compositionSha256", digest);
        }

        out.putObject("provenance").put("queryId", "synthetic-compositions").put("queryVersion", VERSION)
                .put("aqlVersion", "1.1.0").put("restVersion", "1.1.0").put("templateId", model.template())
                .put("querySha256", Bridge.sha256(QUERY.getBytes(UTF_8)))
                .put("parametersSha256", hash(parameters, 1024))
                .put("resultSetSha256", hash(result, JsonIO.MAX_BYTES)).put("rowCount", rows.size());
        out.putArray("warnings").add("AQL_OFFLINE_CAPTURE").add("NO_PATIENT_IDENTITY_VERIFICATION")
                .add("AQL_CANDIDATES_REQUIRE_VALIDATION");
        return out;
    }

    private static boolean matches(JsonNode node, String type, String archetype) {
        var details = node.path("archetype_details");
        return type.equals(node.path("_type").textValue()) && archetype.equals(node.path("archetype_node_id").textValue())
                && archetype.equals(details.at("/archetype_id/value").textValue())
                && "1.1.0".equals(details.path("rm_version").textValue());
    }

    private static void checkIdentity(JsonNode c, Model model) {
        var templateId = JsonIO.MAPPER.createObjectNode().put("_type", "TEMPLATE_ID").put("value", model.template());
        if (!matches(c, "COMPOSITION", model.composition()) || !templateId.equals(c.at("/archetype_details/template_id")))
            throw new IllegalArgumentException("AQL_COMPOSITION_IDENTITY");
        var entries = c.path("content");
        var self = JsonIO.MAPPER.createObjectNode().put("_type", "PARTY_SELF");
        if (!entries.isArray() || entries.size() != 1 || !matches(entries.path(0), "EVALUATION", model.entry())
                || !self.equals(entries.path(0).path("subject")))
            throw new IllegalArgumentException("AQL_ENTRY_IDENTITY");
    }

    private static String hash(JsonNode node, int limit) {
        byte[] bytes;
        try {
            bytes = JsonIO.MAPPER.writer().with(JsonNodeFeature.WRITE_PROPERTIES_SORTED).writeValueAsBytes(node);
        } catch (Exception ex) {
            throw new IllegalArgumentException("AQL_INVALID_JSON");
        }
        if (bytes.length > limit) throw new IllegalArgumentException("AQL_SIZE_LIMIT");
        return Bridge.sha256(bytes);
    }
}
