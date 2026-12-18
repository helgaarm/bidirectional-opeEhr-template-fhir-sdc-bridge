import com.fasterxml.jackson.annotation.JsonInclude;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.io.StringReader;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import org.apache.xmlbeans.XmlException;
import org.apache.xmlbeans.XmlOptions;
import org.ehrbase.openehr.sdk.webtemplate.filter.Filter;
import org.ehrbase.openehr.sdk.webtemplate.model.WebTemplate;
import org.ehrbase.openehr.sdk.webtemplate.parser.OPTParser;
import org.openehr.schemas.v1.TemplateDocument;
import org.xml.sax.SAXException;

/** Isolated SDK process. Input and output are private pipes to validate-reverse-opt.py. */
public final class ValidateOpt {
    private static final ObjectMapper JSON =
            new ObjectMapper().setSerializationInclusion(JsonInclude.Include.NON_NULL);

    private static ObjectNode inspect(String xml) throws java.io.IOException {
        var result = JSON.createObjectNode().put("runtime", System.getProperty("java.runtime.version"));
        if (xml.contains("<!DOCTYPE") || xml.indexOf(0) >= 0) return result.put("status", "blocked");
        var options = new XmlOptions().setLoadDTDGrammar(false).setLoadExternalDTD(false)
                .setEntityResolver((pub, sys) -> { throw new SAXException("Blocked"); });
        TemplateDocument doc;
        try {
            doc = TemplateDocument.Factory.parse(new StringReader(xml), options);
        } catch (XmlException e) {
            return result.put("status", "rejected");
        }
        if (!doc.validate()) return result.put("status", "invalid");
        result.put("status", "valid");
        var projected = OPTParser.parse(doc.getTemplate());
        // The SDK's Filter collapses ITEM_TREE and ELEMENT. Copy only the public WT,
        // without the FilteredWebTemplate object's private-to-processing lookup map.
        var wt = new WebTemplate(new Filter().filter(projected));
        ObjectNode output = JSON.valueToTree(wt);
        if (!"".equals(wt.getTree().getAqlPath())) throw new IllegalStateException();
        // Jackson omits the SDK's empty root path. The bridge requires it explicitly.
        ((ObjectNode) output.get("tree")).put("aqlPath", wt.getTree().getAqlPath());
        result.set("webTemplate", output);
        return result;
    }

    public static void main(String[] args) {
        try {
            byte[] bytes = System.in.readNBytes(1_048_577);
            if (bytes.length > 1_048_576) throw new IllegalArgumentException();
            String xml = StandardCharsets.UTF_8.newDecoder().decode(ByteBuffer.wrap(bytes)).toString();
            JSON.writeValue(System.out, inspect(xml));
        } catch (Exception e) {
            System.exit(1); // Never log parser diagnostics or clinical text.
        }
    }
}
