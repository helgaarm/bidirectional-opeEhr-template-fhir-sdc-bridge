import ca.uhn.fhir.context.FhirContext;
import ca.uhn.fhir.parser.StrictErrorHandler;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.google.common.collect.ImmutableMap;
import com.nedap.archie.json.JacksonUtil;
import io.opentelemetry.api.trace.TraceState;
import java.io.StringReader;
import java.lang.management.ManagementFactory;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.HexFormat;
import java.util.Objects;
import java.util.Set;
import org.apache.xmlbeans.XmlError;
import org.apache.xmlbeans.XmlException;
import org.apache.xmlbeans.XmlOptions;
import org.ehrbase.openehr.sdk.webtemplate.model.WebTemplateComparisonSymbol;
import org.ehrbase.openehr.sdk.webtemplate.model.WebTemplateNode;
import org.ehrbase.openehr.sdk.webtemplate.parser.OPTParser;
import org.hl7.fhir.r4.model.QuestionnaireResponse;
import org.openehr.schemas.v1.*;
import org.xml.sax.SAXException;

/** Local measurement only. Read the approved fixture list, never its expectations. */
public final class Probe {
    private static final ObjectMapper JSON = new ObjectMapper();
    private static final String EVENT = "/content/data/events";
    private static final String ELEMENT = EVENT + "/data/items";
    private static final Set<String> TARGETS = Set.of("/content", EVENT, ELEMENT,
            ELEMENT + "/value", ELEMENT + "/value/defining_code");

    private static String sha(byte[] data) throws Exception {
        return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(data));
    }

    private static ObjectNode node(ArrayNode nodes, String path, String rmType, String nodeId) {
        var out = nodes.addObject().put("path", path).put("rmType", rmType);
        if (nodeId != null && !nodeId.isBlank()) out.put("nodeId", nodeId);
        return out;
    }

    private static void interval(ObjectNode out, IntervalOfInteger interval) {
        if (interval.isSetLower()) out.put("min", interval.getLower());
        if (interval.getUpperUnbounded()) out.put("max", -1);
        else if (interval.isSetUpper()) out.put("max", interval.getUpper());
    }

    private static void units(ArrayNode units, CDVQUANTITY quantity) {
        for (var option : quantity.getListArray()) {
            var u = units.addObject().put("unit", option.getUnits());
            if (option.isSetMagnitude()) {
                var range = option.getMagnitude();
                if (range.isSetLower()) u.put("min", range.getLower());
                if (range.isSetUpper()) u.put("max", range.getUpper());
                if (range.isSetLowerIncluded()) u.put("minInclusive", range.getLowerIncluded());
                if (range.isSetUpperIncluded()) u.put("maxInclusive", range.getUpperIncluded());
            }
            var p = option.getPrecision();
            if (p != null && p.isSetLower() && p.isSetUpper() && p.getLower() == p.getUpper()
                    && p.getLowerIncluded() && p.getUpperIncluded()) u.put("precision", p.getLower());
        }
    }

    private static void collect(CCOMPLEXOBJECT parent, String prefix, ArrayNode nodes) {
        for (var attr : parent.getAttributesArray()) {
            String path = prefix + "/" + attr.getRmAttributeName();
            for (var child : attr.getChildrenArray()) {
                if (TARGETS.contains(path)) {
                    var out = node(nodes, path, child.getRmTypeName(), child.getNodeId());
                    interval(out, child.getOccurrences());
                    interval(out.putObject("existence"), attr.getExistence());
                    if (attr instanceof CMULTIPLEATTRIBUTE multiple)
                        interval(out.putObject("cardinality"), multiple.getCardinality().getInterval());
                    if (child instanceof CDVQUANTITY q) units(out.putArray("units"), q);
                    if (child instanceof CCODEPHRASE code) out.putPOJO("codes", code.getCodeListArray());
                }
                if (child instanceof CCOMPLEXOBJECT nested) collect(nested, path, nodes);
            }
        }
    }

    // Fixture paths are unambiguous single branches. Keep the original AQL path as evidence.
    private static void project(WebTemplateNode wt, ArrayNode nodes) {
        String path = wt.getAqlPath().replaceAll("\\[[^\\]]*\\]", "");
        if (TARGETS.contains(path)) {
            var out = node(nodes, path, wt.getRmType(), wt.getNodeId());
            out.put("aqlPath", wt.getAqlPath()).put("min", wt.getMin()).put("max", wt.getMax());
            for (var input : wt.getInputs()) {
                if ("code".equals(input.getSuffix()) && !input.getList().isEmpty()) {
                    var codes = out.putArray("codes");
                    for (var option : input.getList()) codes.add(option.getValue());
                }
                if (!"unit".equals(input.getSuffix())) continue;
                var values = out.putArray("units");
                for (var option : input.getList()) {
                    var u = values.addObject().put("unit", option.getValue());
                    var check = option.getValidation();
                    if (check == null) continue;
                    var range = check.getRange();
                    if (range != null) {
                        u.putPOJO("min", range.getMin()).putPOJO("max", range.getMax());
                        if (range.getMinOp() != null)
                            u.put("minInclusive", range.getMinOp() == WebTemplateComparisonSymbol.GT_EQ);
                        if (range.getMaxOp() != null)
                            u.put("maxInclusive", range.getMaxOp() == WebTemplateComparisonSymbol.LT_EQ);
                    }
                    var p = check.getPrecision();
                    if (p != null && Objects.equals(p.getMin(), p.getMax())
                            && p.getMinOp() == WebTemplateComparisonSymbol.GT_EQ
                            && p.getMaxOp() == WebTemplateComparisonSymbol.LT_EQ)
                        u.putPOJO("precision", p.getMin());
                }
            }
        }
        for (var child : wt.getChildren()) project(child, nodes);
    }

    private static void inspect(ObjectNode result, String xml) throws Exception {
        var guard = result.putObject("guard");
        var nativeResult = result.putObject("native").put("status", "not-run");
        var diagnostics = nativeResult.putArray("diagnostics");
        var source = result.putObject("observed");
        var nodes = source.putArray("nodes");
        var limitations = result.putArray("limitations");
        var projection = result.putObject("webTemplate").put("status", "not-run");
        result.put("xmlBeansValidation", "not-run");
        // Match the grammar's literal DOCTYPE token before any parser or resolver runs.
        if (xml.contains("<!DOCTYPE") || xml.indexOf(0) >= 0) {
            guard.put("status", "rejected").put("reason", "DTD_OR_NUL");
            return;
        }
        guard.put("status", "accepted");
        var options = new XmlOptions().setLoadDTDGrammar(false).setLoadExternalDTD(false)
                .setEntityResolver((publicId, systemId) -> { throw new SAXException("External entity blocked"); });
        TemplateDocument doc;
        try {
            doc = TemplateDocument.Factory.parse(new StringReader(xml), options);
            nativeResult.put("status", "accepted");
        } catch (XmlException e) {
            nativeResult.put("status", "rejected");
            diagnostics.add("XmlException");
            return;
        } catch (RuntimeException e) {
            nativeResult.put("status", "error");
            diagnostics.add(e.getClass().getSimpleName());
            return;
        }
        var errors = new ArrayList<XmlError>();
        boolean valid = doc.validate(new XmlOptions().setErrorListener(errors));
        result.put("xmlBeansValidation", valid ? "valid" : "invalid");
        if (!valid) {
            limitations.add("Deserialization succeeded but schema validation blocked projection");
            errors.stream().map(XmlError::getErrorCode).filter(Objects::nonNull).distinct().forEach(diagnostics::add);
            return;
        }
        var opt = doc.getTemplate();
        source.put("templateId", opt.getTemplateId().getValue());
        source.put("rootRmType", opt.getDefinition().getRmTypeName());
        collect(opt.getDefinition(), "", nodes);
        try {
            var wt = OPTParser.parse(opt);
            projection.put("status", "accepted").put("version", wt.getVersion());
            project(wt.getTree(), projection.putArray("nodes"));
        } catch (RuntimeException e) {
            projection.put("status", "error").put("diagnostic", e.getClass().getSimpleName());
            limitations.add("Web Template projection unavailable");
        }
    }

    private static void fhir(ObjectNode output) {
        String sample = """
            {"resourceType":"QuestionnaireResponse","status":"completed","item":[
              {"linkId":"a","answer":[{"valueDecimal":12.30}]},
              {"linkId":"b","answer":[{"valueBoolean":false}]}]}
            """;
        var parser = FhirContext.forR4().newJsonParser().setParserErrorHandler(new StrictErrorHandler());
        var value = parser.parseResource(QuestionnaireResponse.class, sample);
        var encoded = parser.encodeResourceToString(value);
        output.put("decimalToken12_30", encoded.contains("\"valueDecimal\":12.30}"));
        output.put("booleanFalse", encoded.contains("\"valueBoolean\":false}"));
    }

    // OPT alone misses Archie's naming strategy and time module. Only serialize
    // a local constant here. No untrusted input, tracer, exporter or endpoint.
    private static void readerCompatibility(ObjectNode output) throws Exception {
        var date = JacksonUtil.getObjectMapper().writeValueAsString(LocalDate.of(2000, 1, 1));
        output.put("archieIsoDate", "\"2000-01-01\"".equals(date));
        var state = TraceState.builder().put("reader", "offline").build();
        output.put("traceStateEqualsGuavaMap", ImmutableMap.of("reader", "offline").equals(state.asMap()));
    }

    public static void main(String[] args) throws Exception {
        var manifest = Files.readAllBytes(Path.of(args[0]));
        var records = JSON.readTree(manifest);
        if (records.path("schemaVersion").asInt() != 1 || records.path("cases").isEmpty())
            throw new IllegalArgumentException("Unsupported fixture manifest");
        var report = JSON.createObjectNode().put("runner", "java").put("version", "2.37.0")
                .put("sourceRevision", "655fb6e8c0c264515b5d52405f32f5cae63fb718")
                .put("runtime", System.getProperty("java.runtime.version"))
                .put("fixtureManifestSha256", sha(manifest))
                .put("runtimeLockSha256", sha(Files.readAllBytes(Path.of(args[2]))));
        var results = report.putArray("cases");
        for (var record : records.path("cases")) {
            String id = record.path("id").asText();
            if (!id.matches("[0-9]{2}-[a-z-]+") || !(id + ".opt").equals(record.path("file").asText()))
                throw new IllegalArgumentException("Unexpected fixture path");
            byte[] data;
            try (var in = Files.newInputStream(Path.of(args[1], id + ".opt"))) {
                data = in.readNBytes(1_048_577);
            }
            if (data.length > 1_048_576 || !sha(data).equals(record.path("sha256").asText()))
                throw new IllegalArgumentException("Input size or digest mismatch: " + id);
            var result = results.addObject().put("id", id).put("inputSha256", sha(data));
            long start = System.nanoTime();
            var xml = StandardCharsets.UTF_8.newDecoder().decode(ByteBuffer.wrap(data)).toString();
            inspect(result, xml.startsWith("\uFEFF") ? xml.substring(1) : xml);
            result.put("elapsedMs", (System.nanoTime() - start) / 1_000_000.0);
        }
        fhir(report.putObject("hapiR4Serialization"));
        report.put("heapUsedAtEndBytes", ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed());
        var status = Path.of("/proc/self/status");
        if (Files.isReadable(status)) {
            for (String line : Files.readAllLines(status)) {
                if (line.startsWith("VmHWM:")) report.put("processMaxRssKiB", Long.parseLong(line.split("\\s+")[1]));
            }
        }
        readerCompatibility(report.putObject("readerCompatibility"));
        JSON.writerWithDefaultPrettyPrinter().writeValue(System.out, report);
    }
}
