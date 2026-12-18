import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.nedap.archie.rm.composition.Composition;
import java.io.StringReader;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.time.OffsetDateTime;
import java.util.List;
import org.apache.xmlbeans.XmlOptions;
import org.ehrbase.openehr.sdk.serialisation.RMDataFormat;
import org.ehrbase.openehr.sdk.serialisation.flatencoding.std.marshal.FlatJsonMarshaller;
import org.ehrbase.openehr.sdk.serialisation.flatencoding.std.umarshal.FlatJsonUnmarshaller;
import org.ehrbase.openehr.sdk.validation.LocatableValidator;
import org.ehrbase.openehr.sdk.webtemplate.model.WebTemplate;
import org.ehrbase.openehr.sdk.webtemplate.parser.OPTParser;
import org.openehr.schemas.v1.TemplateDocument;
import org.xml.sax.SAXException;

/** Private pipe for adapter.py. The caller checks the XML digest and the JSON profile first. */
public final class FlatCodec {
    private static final ObjectMapper JSON = new ObjectMapper();
    private static final List<String> CONTEXT =
            List.of("start_time", "setting|code", "setting|value", "setting|terminology");

    private static WebTemplate project(String xml) throws Exception {
        if (xml.contains("<!DOCTYPE") || xml.indexOf(0) >= 0) throw new IllegalArgumentException();
        var options = new XmlOptions().setLoadDTDGrammar(false).setLoadExternalDTD(false)
                .setEntityResolver((pub, sys) -> { throw new SAXException("Blocked"); });
        var doc = TemplateDocument.Factory.parse(new StringReader(xml), options);
        if (!doc.validate()) throw new IllegalArgumentException();
        return OPTParser.parse(doc.getTemplate());
    }

    // In these two drafts the SDK writer elides EVENT_CONTEXT. Use the published
    // ITS-REST 1.1.0 §5.1 paths on the wire, with no overlapping aliases.
    private static ObjectNode encode(Composition value, WebTemplate wt) throws Exception {
        var flat = (ObjectNode) JSON.readTree(new FlatJsonMarshaller().toFlatJson(value, wt));
        String prefix = wt.getTree().getId() + "/";
        for (var key : CONTEXT) {
            var field = flat.remove(prefix + key);
            if (field == null || flat.has(prefix + "context/" + key)) throw new IllegalArgumentException();
            flat.set(prefix + "context/" + key, field);
        }
        return flat;
    }

    private static Composition decode(ObjectNode flat, WebTemplate wt) {
        // The SDK reader requires ctx defaults here. Supply them only from
        // explicit fields. adapter.py compares every field on re-encoding.
        ObjectNode input = flat.deepCopy();
        String prefix = wt.getTree().getId() + "/context/";
        for (var key : CONTEXT) {
            if (!input.path(prefix + key).isTextual()) throw new IllegalArgumentException();
        }
        OffsetDateTime.parse(input.get(prefix + "start_time").textValue());
        input.set("ctx/time", input.remove(prefix + "start_time"));
        input.set("ctx/setting", input.remove(prefix + "setting|code"));
        input.remove(prefix + "setting|value");
        input.remove(prefix + "setting|terminology");
        var result = new FlatJsonUnmarshaller().unmarshal(input.toString(), wt);
        var validator = new LocatableValidator(null, true, true, null);
        if (!validator.getRmObjectValidator().validate(result).isEmpty()
                || !validator.validate(result, wt).isEmpty()) throw new IllegalArgumentException();
        return result;
    }

    public static void main(String[] args) {
        try {
            byte[] bytes = System.in.readNBytes(1_048_577);
            if (bytes.length > 1_048_576) throw new IllegalArgumentException();
            var request = JSON.readTree(StandardCharsets.UTF_8.newDecoder().decode(ByteBuffer.wrap(bytes)).toString());
            var wt = project(request.get("opt").textValue());
            var canonical = RMDataFormat.canonicalJSON();
            var flat = request.has("canonical")
                    ? encode(canonical.unmarshal(request.get("canonical").textValue(), Composition.class), wt)
                    : (ObjectNode) request.get("flat");
            var restored = decode(flat, wt);
            var output = JSON.createObjectNode();
            output.set("flat", flat);
            output.set("replay", encode(restored, wt));
            output.put("composition", canonical.marshal(restored));
            JSON.writeValue(System.out, output);
        } catch (Exception e) {
            System.exit(1); // Never emit exception text, clinical data or parser diagnostics.
        }
    }
}
