import java.nio.file.Path;
import java.nio.charset.StandardCharsets;
import org.openehr.bridge.Bridge;
import org.openehr.bridge.ConversionWarning;
import org.openehr.bridge.Conversions;
import org.openehr.bridge.JsonIO;
import org.openehr.bridge.ReverseConversions;
import org.openehr.bridge.VersionedFhir;

/** Embedded conversion. Keep the full result private, including omitted source fields. */
public final class JavaBridge {
    public static void main(String[] args) {
        try {
            boolean versioned = args.length == 4 && args[0].equals("reverse-fhir");
            boolean reverse = versioned || (args.length == 3 && args[0].equals("reverse"));
            if (!reverse && args.length != 1) throw new IllegalArgumentException();
            byte[] source = JsonIO.read(Path.of(args[reverse ? args.length - 2 : 0]));
            String mode = reverse ? args[args.length - 1] : "extended";
            String date = "2026-12-18";
            var result = versioned ? VersionedFhir.convert(source, args[1], mode, date)
                : reverse ? ReverseConversions.convert(source, mode, date)
                : Conversions.convert(source, mode, date);
            var report = result.required("report");
            String warningCode = report.requiredAt("/operationOutcome/issue/0/details/coding/0/code").textValue();
            if (!"extended".equals(mode) || !"review".equals(report.required("status").textValue())
                    || !ConversionWarning.CODE.equals(warningCode)) {
                throw new IllegalStateException();
            }

            var counts = report.at("/coverage/structural");
            // The reverse digest covers the UTF-8 XML string, without JSON quoting or a newline.
            String target = reverse
                ? Bridge.sha256(result.at("/opt/xml").textValue().getBytes(StandardCharsets.UTF_8))
                : Bridge.sha256(Conversions.compact(result.required("questionnaire")));
            if (reverse && (!"draft".equals(result.at("/opt/status").textValue()) ||
                    !target.equals(result.at("/opt/sha256").textValue()))) throw new IllegalStateException();
            var summary = JsonIO.MAPPER.createObjectNode()
                .put("status", report.required("status").textValue())
                .put("projected", counts.required("projected").intValue())
                .put("total", counts.required("total").intValue())
                .put("sourceSha256", Bridge.sha256(source))
                .put("targetSha256", target)
                .put("conversionWarningCode", warningCode);
            if (versioned) {
                String release = args[1];
                if (!release.equals(report.at("/source/version").textValue()) ||
                        !VersionedFhir.verify(source, release, Conversions.compact(result))) {
                    throw new IllegalStateException();
                }
                summary.put("fhirVersion", release);
            }
            System.out.println(JsonIO.MAPPER.writeValueAsString(summary));
        } catch (Exception failure) {
            System.err.println("No draft available for review.");
            System.exit(1);
        }
    }
}
