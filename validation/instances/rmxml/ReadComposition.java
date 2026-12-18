import java.nio.charset.StandardCharsets;
import org.ehrbase.openehr.sdk.serialisation.RMDataFormat;
import org.ehrbase.openehr.sdk.validation.LocatableValidator;

/** Reads only the schema-checked, restricted XML reserialised by the adapter. */
public final class ReadComposition {
    public static void main(String[] args) {
        try {
            byte[] bytes = System.in.readNBytes(262145);
            if (bytes.length > 262144) throw new IllegalArgumentException();
            String xml = new String(bytes, StandardCharsets.UTF_8);
            if (xml.contains("<!") || xml.contains("<?") || xml.indexOf(0) >= 0) throw new IllegalArgumentException();
            var composition = RMDataFormat.canonicalXML().unmarshal(xml);
            var validator = new LocatableValidator(null, true, true, null);
            if (!validator.getRmObjectValidator().validate(composition).isEmpty()) throw new IllegalArgumentException();
            System.out.write(RMDataFormat.canonicalJSON().marshal(composition).getBytes(StandardCharsets.UTF_8));
        } catch (Exception e) {
            System.exit(1);
        }
    }
}
