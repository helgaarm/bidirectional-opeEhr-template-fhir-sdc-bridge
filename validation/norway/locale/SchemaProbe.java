import java.io.File;
import java.io.StringReader;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.HashMap;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.transform.stream.StreamSource;
import javax.xml.validation.SchemaFactory;
import org.w3c.dom.ls.DOMImplementationLS;
import org.xml.sax.SAXParseException;

/** Only called by schema_probe.py with fixed synthetic documents in a private schema directory. */
public final class SchemaProbe {
    public static void main(String[] args) throws Exception {
        var factory = SchemaFactory.newDefaultInstance();
        factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
        var oet = factory.newSchema(new File("CompositionTemplate-1.0.1.xsd"));
        // Resolve the four pinned OPT includes from memory without enabling file or network URLs.
        var includes = new HashMap<String, String>();
        for (String name : new String[]{"OpenehrProfile.xsd", "Archetype.xsd", "Resource.xsd", "BaseTypes.xsd"}) {
            includes.put(name, Files.readString(Path.of(name)));
        }
        var builder = DocumentBuilderFactory.newDefaultInstance().newDocumentBuilder();
        var dom = (DOMImplementationLS) builder.getDOMImplementation();
        factory.setResourceResolver((type, ns, publicId, systemId, base) -> {
            if (!includes.containsKey(systemId)) throw new IllegalArgumentException();
            var source = dom.createLSInput();
            source.setStringData(includes.get(systemId));
            return source;
        });
        var opt = factory.newSchema(new File("Template.xsd"));
        for (int i = 0; i < args.length; i += 2) {
            var schema = switch (args[i]) {
                case "oet" -> oet;
                case "opt" -> opt;
                default -> throw new IllegalArgumentException();
            };
            var validator = schema.newValidator();
            validator.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
            try {
                validator.validate(new StreamSource(new StringReader(args[i + 1])));
                System.out.println("valid");
            } catch (SAXParseException error) {
                if (!error.getMessage().contains("double")) throw error;
                System.out.println("invalid-double");
            }
        }
    }
}
