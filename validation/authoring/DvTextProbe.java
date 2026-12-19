import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.nedap.archie.rm.composition.Composition;
import java.io.StringReader;
import java.security.MessageDigest;
import java.util.HexFormat;
import java.util.NoSuchElementException;
import org.apache.xmlbeans.XmlOptions;
import org.ehrbase.openehr.sdk.serialisation.RMDataFormat;
import org.ehrbase.openehr.sdk.validation.LocatableValidator;
import org.ehrbase.openehr.sdk.webtemplate.model.WebTemplate;
import org.ehrbase.openehr.sdk.webtemplate.model.WebTemplateNode;
import org.ehrbase.openehr.sdk.webtemplate.parser.OPTParser;
import org.openehr.schemas.v1.TemplateDocument;
import org.xml.sax.SAXException;

/** Private pipe for a single locked synthetic matrix. Never return record text, messages or stack traces. */
public final class DvTextProbe {
    private static final ObjectMapper JSON = new ObjectMapper();
    private static final String REQUEST_SHA256 = "a6a75a1f113e11f6b0cf2c470eba6f818db0b1e4e7ead94c445522e400156682";
    private static final String VALIDATION = "org.ehrbase.openehr.sdk.validation.webtemplate.";

    private static WebTemplate project(String xml, ObjectNode result) throws Exception {
        var options = new XmlOptions().setLoadDTDGrammar(false).setLoadExternalDTD(false)
                .setEntityResolver((pub, sys) -> { throw new SAXException("Blocked"); });
        var doc = TemplateDocument.Factory.parse(new StringReader(xml), options);
        if (!doc.validate()) throw new IllegalArgumentException();
        var template = OPTParser.parse(doc.getTemplate());
        result.put("xmlbeans", "valid").put("webTemplate", template.getVersion());
        inputs(template.getTree(), result.putObject("values"));
        return template;
    }

    private static void inputs(WebTemplateNode node, ObjectNode values) {
        for (String code : new String[]{"at0003", "at0007"}) {
            if (node.getAqlPath().endsWith("/items[" + code + "]/value")) {
                if (values.has(code)) throw new IllegalArgumentException();
                var inputs = values.putObject(code).put("rmType", node.getRmType()).putArray("inputs");
                node.getInputs().forEach(input -> inputs.add(input.getType()));
            }
        }
        node.getChildren().forEach(child -> inputs(child, values));
    }

    // As in instances/openehr/checks.py, only these metadata type tags disappear on SDK readback.
    private static void normalize(JsonNode record) {
        var details = (ObjectNode) record.required("archetype_details");
        details.remove("_type");
        ((ObjectNode) details.required("archetype_id")).remove("_type");
        if (details.has("template_id")) ((ObjectNode) details.get("template_id")).remove("_type");
    }

    private static String readback(Composition record, JsonNode expected) throws Exception {
        var actual = JSON.readTree(RMDataFormat.canonicalJSON().marshal(record));
        return expected.equals(actual) ? "matched" : "different";
    }

    private static boolean frame(StackTraceElement frame, String owner, String method) {
        return frame.getClassName().equals(owner) && frame.getMethodName().equals(method);
    }

    private static void walk(Composition record, WebTemplate template, LocatableValidator validator, ObjectNode result) {
        try {
            int count = validator.validate(record, template).size();
            result.put("status", "completed").put("violations", count);
        } catch (NoSuchElementException e) {
            var frames = e.getStackTrace();
            if (e.getClass() != NoSuchElementException.class || frames.length < 3
                    || !frame(frames[0], "java.util.Optional", "orElseThrow")
                    || !frame(frames[1], VALIDATION + "WebTemplateValidationUtils", "getInputWithType")
                    || !frame(frames[2], VALIDATION + "DvTextValidator", "validate")) throw e;
            result.put("status", "exception").putNull("violations")
                    .put("class", "java.util.NoSuchElementException")
                    .put("location", "WebTemplateValidationUtils.getInputWithType")
                    .put("caller", "DvTextValidator.validate");
        }
    }

    private static void inspect(JsonNode input, WebTemplate template, ObjectNode result) {
        String phase = "jsonParse";
        try {
            var json = input.required("json").textValue();
            var record = RMDataFormat.canonicalJSON().unmarshal(json, Composition.class);
            result.put("jsonParse", "completed");
            phase = "jsonReadback";
            var expected = JSON.readTree(json);
            normalize(expected);
            expected.required("content").forEach(DvTextProbe::normalize);
            result.put("jsonReadback", readback(record, expected));
            phase = "archie";
            var validator = new LocatableValidator(null, true, true, null);
            int errors = validator.getRmObjectValidator().validate(record).size();
            result.put("rmViolations", errors);
            phase = "webTemplate";
            var outcome = result.putObject("webTemplate");
            if (errors == 0) walk(record, template, validator, outcome);
            else outcome.put("status", "skipped-rm").putNull("violations");

            // The Python driver withholds the one XSD-invalid negative control.
            if (input.required("xml").isNull()) {
                result.put("xmlReadback", "skipped-xsd").putNull("xmlRmViolations");
            } else {
                phase = "xmlParse";
                var xml = (Composition) RMDataFormat.canonicalXML().unmarshal(input.get("xml").textValue());
                phase = "xmlReadback";
                result.put("xmlReadback", readback(xml, expected));
                phase = "xmlArchie";
                result.put("xmlRmViolations", new LocatableValidator(null, true, true, null)
                        .getRmObjectValidator().validate(xml).size());
            }
        } catch (Exception e) {
            result.put("unexpectedExceptionAt", phase); // Keep other cases independent. The driver fails closed.
        }
    }

    public static void main(String[] args) {
        try {
            var bytes = System.in.readNBytes(262145);
            var hash = HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(bytes));
            if (args.length != 0 || bytes.length > 262144 || !REQUEST_SHA256.equals(hash)) System.exit(1);
            var request = JSON.readTree(bytes);
            var result = JSON.createObjectNode();
            var original = project(request.required("original").textValue(), result.putObject("original"));
            var compatible = project(request.required("compatible").textValue(), result.putObject("compatible"));
            var rows = result.putObject("samples");
            for (var entry : request.required("samples").properties()) {
                var template = entry.getKey().equals("compatible-text") ? compatible : original;
                inspect(entry.getValue(), template, rows.putObject(entry.getKey()));
            }
            JSON.writeValue(System.out, result);
        } catch (Exception e) {
            System.exit(1);
        }
    }
}
