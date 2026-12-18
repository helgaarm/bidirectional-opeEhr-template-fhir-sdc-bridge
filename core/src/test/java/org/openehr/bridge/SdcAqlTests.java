package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.math.BigDecimal;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.List;
import java.util.function.Consumer;

import static org.openehr.bridge.Conversions.compact;

/** Offline capture checks, including mixed-EHR rows, precision, scope and replay boundaries. */
public final class SdcAqlTests {
    private static int checks;
    private static final String ROWS = "/resultSet/rows";
    private static final String FIRST = ROWS + "/0/1";

    private static void check(boolean ok) {
        if (!ok) throw new AssertionError("AQL check " + checks);
        checks++;
    }

    private static ObjectNode read(String path) throws Exception {
        return (ObjectNode) JsonIO.parseDefinition(JsonIO.read(Path.of(path)));
    }

    private static ObjectNode object(JsonNode n, String pointer) {
        return (ObjectNode) n.at(pointer);
    }

    private static ArrayNode array(JsonNode n, String pointer) {
        return (ArrayNode) n.at(pointer);
    }

    private static void reject(ObjectNode fixture, String code, Consumer<ObjectNode> edit) {
        var copy = fixture.deepCopy();
        edit.accept(copy);
        try {
            SdcAql.run(copy);
            throw new AssertionError("Expected AQL refusal " + checks);
        } catch (IllegalArgumentException e) {
            check(code.equals(e.getMessage()) && e.getCause() == null);
        }
    }

    private static void checkModel(ObjectNode request, String name) throws Exception {
        String data = "examples/data/" + name + "/";
        var mapping = read(data + "mapping.json");
        var composition = read(data + "composition.json");
        check(request.path("query").equals(SdcAql.query(name)));
        check(mapping.get("templateId").equals(request.at("/query/query_parameters/template_id")));
        var before = compact(request);
        var result = SdcAql.run(request);
        check(Arrays.equals(before, compact(request)));
        check(Arrays.equals(compact(result), compact(SdcAql.run(request))));
        var pointer = result.at("/trace/0/sourcePointer").textValue();
        var target = result.at("/trace/0/targetPointer").textValue();
        check(Arrays.equals(compact(composition), compact(request.at(pointer))));
        check(Arrays.equals(compact(composition), compact(result.get("resource").at(target))));
        check(result.at("/trace/0/sourceId").equals(request.at("/snapshotIds/0")));
        check(result.at("/provenance/querySha256").textValue().equals(
                "83e02657d3e26a2a286af34821f3dbf3d2c706e3f523d68436f259a00746c3d0"));
        check(result.at("/provenance/templateId").equals(mapping.get("templateId")));
        check(result.at("/provenance/rowCount").intValue() == 1);
        for (var code : result.get("warnings")) check(code.textValue().matches("[A-Z0-9_]{3,70}"));
        object(result.get("resource"), target).remove("content");
        check(Arrays.equals(before, compact(request)));
    }

    private static void fingerprintControls(ObjectNode fixture, ObjectNode original) {
        var reordered = fixture.deepCopy();
        var c = object(reordered, FIRST);
        c.set("_type", c.remove("_type"));
        var changedOrder = SdcAql.run(reordered);
        check(original.get("provenance").equals(changedOrder.get("provenance")));
        check(original.get("trace").equals(changedOrder.get("trace")));

        // Numeric equality cannot establish lexical precision. Verify digest changes for scale alone.
        var quantity = object(c, "/content/0/data/items/0/items/0/value");
        check(new BigDecimal("171.20").equals(quantity.path("magnitude").decimalValue()));
        quantity.put("magnitude", new BigDecimal("171.2"));
        var changedScale = SdcAql.run(reordered);
        check(!original.at("/provenance/resultSetSha256").equals(changedScale.at("/provenance/resultSetSha256")));
        check(!original.at("/trace/0/compositionSha256").equals(changedScale.at("/trace/0/compositionSha256")));
        check(original.at("/provenance/parametersSha256").equals(changedScale.at("/provenance/parametersSha256")));
    }

    private static void queryControls(ObjectNode fixture) {
        reject(fixture, "AQL_REQUEST", r -> r.put("sdcVersion", "3.0.0"));
        reject(fixture, "AQL_REQUEST", r -> r.put("queryVersion", "latest"));
        reject(fixture, "AQL_REQUEST", r -> r.put("url", "https://example.invalid/query/aql"));
        reject(fixture, "AQL_CASE", r -> r.put("case", "other"));
        reject(fixture, "AQL_CASE", r -> r.putNull("case"));
        reject(fixture, "AQL_SUBJECT", r -> r.put("subject", "Patient/synthetic-2"));
        reject(fixture, "AQL_QUERY_OR_PARAMETERS", r -> r.put("case", "medicines"));
        reject(fixture, "AQL_QUERY_OR_PARAMETERS", r -> object(r, "/query").put("offset", 0));
        reject(fixture, "AQL_QUERY_OR_PARAMETERS", r -> {
            String wider = r.at("/query/q").textValue().replace(" AND ", " OR ");
            object(r, "/query").put("q", wider);
            object(r, "/resultSet").put("q", wider);
        });
        String params = "/query/query_parameters";
        reject(fixture, "AQL_QUERY_OR_PARAMETERS", r -> object(r, params).put("template_id", "' OR 1=1"));
        reject(fixture, "AQL_QUERY_OR_PARAMETERS", r -> object(r, params).put("$ehr_id", "other"));
        reject(fixture, "AQL_QUERY_OR_PARAMETERS", r -> {
            object(r, params).put("ehr_id", "other");
            array(r, ROWS + "/0").set(0, r.at(params + "/ehr_id"));
        });
        reject(fixture, "AQL_RESULT_SET", r -> object(r, "/resultSet").remove("q"));
        reject(fixture, "AQL_RESULT_SET", r -> object(r, "/resultSet").put("q", "SELECT c FROM COMPOSITION c"));
        reject(fixture, "AQL_RESULT_SET", r -> object(r, "/resultSet").putObject("meta").put("_href", "file:///x"));
    }

    private static void rowControls(ObjectNode fixture, JsonNode medicine) {
        String columns = "/resultSet/columns";
        reject(fixture, "AQL_COLUMNS", r -> object(r, columns + "/0").put("path", "/uid/value"));
        reject(fixture, "AQL_COLUMNS", r -> object(r, columns + "/1").put("name", "ehr_id"));
        reject(fixture, "AQL_COLUMNS", r -> array(r, columns).add(array(r, columns).remove(0)));
        reject(fixture, "AQL_COLUMNS", r -> array(r, columns).addObject());
        reject(fixture, "AQL_ROWS", r -> object(r, "/resultSet").putObject("rows"));
        reject(fixture, "AQL_ROWS", r -> r.putArray("snapshotIds"));
        for (String invalid : List.of("snapshot-0", "snapshot-01", "snapshot-100", "https://example.invalid"))
            reject(fixture, "AQL_SNAPSHOT_ID", r -> r.putArray("snapshotIds").add(invalid));
        reject(fixture, "AQL_ROW_SHAPE", r -> array(r, ROWS + "/0").remove(0));
        reject(fixture, "AQL_ROW_SHAPE", r -> array(r, ROWS + "/0").addObject());
        reject(fixture, "AQL_ROW_EHR", r -> array(r, ROWS + "/0").set(0, r.path("subject")));
        reject(fixture, "AQL_COMPOSITION_IDENTITY", r -> array(r, ROWS + "/0").setNull(1));
        reject(fixture, "AQL_COMPOSITION_IDENTITY", r -> object(r, FIRST).put("_type", "ENTRY"));
        reject(fixture, "AQL_COMPOSITION_IDENTITY", r -> object(r, FIRST + "/archetype_details").remove("template_id"));
        reject(fixture, "AQL_COMPOSITION_IDENTITY", r -> object(r, FIRST + "/archetype_details").put("rm_version", "1.0.4"));
        reject(fixture, "AQL_COMPOSITION_IDENTITY", r -> {
            var forged = medicine.deepCopy();
            object(forged, "/archetype_details").set("template_id", r.at(FIRST + "/archetype_details/template_id"));
            array(r, ROWS + "/0").set(1, forged);
        });
        reject(fixture, "AQL_ENTRY_IDENTITY", r -> object(r, FIRST).putArray("content"));
        reject(fixture, "AQL_ENTRY_IDENTITY", r -> array(r, FIRST + "/content").add(medicine.at("/content/0")));
        reject(fixture, "AQL_ENTRY_IDENTITY", r -> object(r, FIRST + "/content/0/subject").put("external_ref", "other"));
        reject(fixture, "AQL_SIZE_LIMIT", r -> object(r, FIRST).put("extra", "x".repeat(256 * 1024)));

        var many = fixture.deepCopy();
        for (int i = 2; i <= 8; i++) {
            array(many, ROWS).add(many.at(ROWS + "/0").deepCopy());
            array(many, "/snapshotIds").add("snapshot-" + (10 - i));
        }
        var accepted = SdcAql.run(many);
        check(accepted.at("/resource/sources").size() == 8 && accepted.path("trace").size() == 8);
        check(accepted.at("/resource/sources/7/id").textValue().equals("snapshot-2"));
        reject(many, "AQL_ROW_EHR", r -> array(r, ROWS + "/7").set(0, r.path("subject")));
        reject(many, "AQL_SNAPSHOT_ID", r -> array(r, "/snapshotIds").set(7, r.at("/snapshotIds/0")));
        reject(many, "AQL_ROWS", r -> {
            array(r, ROWS).add(r.at(ROWS + "/0"));
            array(r, "/snapshotIds").add("snapshot-9");
        });

        var empty = fixture.deepCopy();
        empty.putArray("snapshotIds");
        object(empty, "/resultSet").putArray("rows");
        var none = SdcAql.run(empty);
        check(none.at("/resource/sources").isEmpty() && none.path("trace").isEmpty());
        check(none.at("/provenance/rowCount").intValue() == 0);
    }

    public static void main(String[] args) throws Exception {
        var fixture = read("examples/sdc/aql/request.json");
        checkModel(fixture, "measurements");
        var output = SdcAql.run(fixture);
        check(Arrays.equals(compact(output.path("resource")), compact(read("examples/sdc/aql/resource.json"))));
        var medicine = read("examples/data/medicines/composition.json");
        var second = fixture.deepCopy().put("case", "medicines");
        second.set("query", SdcAql.query("medicines"));
        array(second, ROWS + "/0").set(1, medicine);
        checkModel(second, "medicines");
        var other = SdcAql.run(second);
        check(!output.at("/provenance/parametersSha256").equals(other.at("/provenance/parametersSha256")));
        check(!output.at("/provenance/resultSetSha256").equals(other.at("/provenance/resultSetSha256")));
        fingerprintControls(fixture, output);
        queryControls(fixture);
        rowControls(fixture, medicine);
        System.out.println("SDC AQL checks passed: " + checks);
    }
}
