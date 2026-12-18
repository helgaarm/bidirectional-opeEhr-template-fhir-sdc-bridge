import java.nio.file.Path;
import java.nio.charset.StandardCharsets;
import org.openehr.bridge.Bridge;
import org.openehr.bridge.Conversions;
import org.openehr.bridge.JsonIO;
import org.openehr.bridge.ReverseConversions;

/** Embedded conversion. Keep the full result private, including omitted source fields. */
public final class JavaBridge {
    public static void main(String[] args) {
        try {
            boolean reverse = args.length == 3 && args[0].equals("reverse");
            if (!reverse && args.length != 1) throw new IllegalArgumentException();
            byte[] source = JsonIO.read(Path.of(args[reverse ? 1 : 0]));
            String mode = reverse ? args[2] : "extended";
            var result = reverse
                ? ReverseConversions.convert(source, mode, "2026-12-18")
                : Conversions.convert(source, mode, "2026-12-18");
            var report = result.required("report");
            if (!"extended".equals(mode) || !"review".equals(report.required("status").textValue())) {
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
                .put("targetSha256", target);
            System.out.println(JsonIO.MAPPER.writeValueAsString(summary));
        } catch (Exception failure) {
            System.err.println("No draft available for review.");
            System.exit(1);
        }
    }
}
