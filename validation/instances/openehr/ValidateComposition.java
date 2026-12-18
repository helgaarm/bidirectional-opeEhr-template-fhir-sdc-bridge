import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.nedap.archie.rm.composition.Composition;
import java.io.StringReader;
import org.apache.xmlbeans.XmlOptions;
import org.ehrbase.openehr.sdk.serialisation.RMDataFormat;
import org.ehrbase.openehr.sdk.validation.LocatableValidator;
import org.ehrbase.openehr.sdk.webtemplate.parser.OPTParser;
import org.openehr.schemas.v1.TemplateDocument;
import org.xml.sax.SAXException;

/** Private pipe for validate.py. Only the hash-locked fixtures and their negative controls enter here. */
public final class ValidateComposition {
    private static final ObjectMapper JSON = new ObjectMapper();

    private static ObjectNode inspect(byte[] input) throws Exception {
        var request = JSON.readTree(input);
        var xml = request.required("xml").textValue();
        if (xml.contains("<!DOCTYPE") || xml.indexOf(0) >= 0) throw new IllegalArgumentException();
        var options = new XmlOptions().setLoadDTDGrammar(false).setLoadExternalDTD(false)
                .setEntityResolver((pub, sys) -> { throw new SAXException("Blocked"); });
        var doc = TemplateDocument.Factory.parse(new StringReader(xml), options);
        if (!doc.validate()) throw new IllegalArgumentException();
        var template = OPTParser.parse(doc.getTemplate());
        var result = JSON.createObjectNode()
                .put("templateId", template.getTemplateId())
                .put("archetypeId", template.getTree().getNodeId())
                .put("webTemplate", template.getVersion());
        var samples = result.putObject("samples");
        var format = RMDataFormat.canonicalJSON();
        request.required("samples").properties().forEach(entry -> {
            var record = format.unmarshal(entry.getValue().textValue(), Composition.class);
            var sample = samples.putObject(entry.getKey());
            sample.put("readback", format.marshal(record));
            // Enable extra child detection and Archie invariants. No external terminology or archetype provider.
            var validator = new LocatableValidator(null, true, true, null);
            int errors = validator.getRmObjectValidator().validate(record).size();
            sample.put("rmViolations", errors);
            // LocatableValidator short-circuits on RM errors. Only count a template walk if it takes place.
            if (errors == 0) {
                sample.put("templateViolations", validator.validate(record, template).size());
            } else {
                sample.putNull("templateViolations");
            }
        });
        return result;
    }

    public static void main(String[] args) {
        try {
            var bytes = System.in.readNBytes(1_048_577);
            if (bytes.length > 1_048_576) throw new IllegalArgumentException();
            JSON.writeValue(System.out, inspect(bytes));
        } catch (Exception e) {
            System.exit(1); // Never forward parser diagnostics or clinical text.
        }
    }
}
