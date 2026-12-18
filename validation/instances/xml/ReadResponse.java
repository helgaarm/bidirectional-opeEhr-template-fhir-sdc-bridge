import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import org.hl7.fhir.exceptions.FHIRFormatError;
import org.hl7.fhir.r4.formats.JsonParser;
import org.hl7.fhir.r4.formats.XmlParser;
import org.hl7.fhir.r4.model.QuestionnaireResponse;

/** Independent readback of fixed, preflighted synthetic fixtures only. */
public final class ReadResponse {
    public static void main(String[] args) throws Exception {
        var xml = new XmlParser().setAllowUnknownContent(false);
        var json = new JsonParser();
        for (String name : new String[]{"medicines", "measurements"}) {
            var data = Files.readAllBytes(Path.of(name + ".xml"));
            if (!(xml.parse(data) instanceof QuestionnaireResponse response))
                throw new IllegalStateException();
            Files.write(Path.of(name + ".json"), json.composeBytes(response), StandardOpenOption.CREATE_NEW);
        }

        // Ensure the independent parser actually rejects unknown content.
        try {
            xml.parse("""
                    <QuestionnaireResponse xmlns="http://hl7.org/fhir">
                      <status value="completed"/>
                      <unknownElement value="control"/>
                    </QuestionnaireResponse>
                    """);
            throw new IllegalStateException();
        } catch (FHIRFormatError expected) {
            // Expected refusal.
        }
    }
}
