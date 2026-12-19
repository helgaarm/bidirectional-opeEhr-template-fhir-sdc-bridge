import java.io.ByteArrayInputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import javax.xml.XMLConstants;
import javax.xml.transform.stream.StreamSource;
import javax.xml.validation.SchemaFactory;
import org.xml.sax.SAXException;

/** Test-only JDK cross-check of the two repository fixtures against the verified XSD on stdin. */
public final class SchemaProbe {
    public static void main(String[] args) throws Exception {
        var factory = SchemaFactory.newDefaultInstance();
        factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
        var schema = factory.newSchema(new StreamSource(System.in));
        for (String file : new String[]{"inspection.oet", "constraints.oet"}) {
            String text = Files.readString(Path.of(file));
            schema.newValidator().validate(source(text));
            try {
                schema.newValidator().validate(source(text.replace("min=\"1\"", "min=\"invalid\"")));
                throw new AssertionError("Expected the invalid minimum to fail");
            } catch (SAXException expected) {
                // Both fixtures contain at least one minimum.
            }
        }
    }

    private static StreamSource source(String text) {
        return new StreamSource(new ByteArrayInputStream(text.getBytes(StandardCharsets.UTF_8)));
    }
}
