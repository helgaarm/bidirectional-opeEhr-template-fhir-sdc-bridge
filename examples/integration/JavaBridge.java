import java.nio.file.Path;
import org.openehr.bridge.Bridge;
import org.openehr.bridge.Conversions;
import org.openehr.bridge.JsonIO;

/** Embedded conversion. Keep the full result private, including omitted source fields. */
public final class JavaBridge {
    public static void main(String[] args) {
        try {
            if (args.length != 1) throw new IllegalArgumentException();
            byte[] source = JsonIO.read(Path.of(args[0]));
            var result = Conversions.convert(source, "extended", "2026-12-18");
            var report = result.required("report");
            if (!"review".equals(report.required("status").textValue())) {
                throw new IllegalStateException();
            }

            var counts = report.at("/coverage/structural");
            // Recompute both digests. The CLI consumers use the report values.
            var summary = JsonIO.MAPPER.createObjectNode()
                .put("status", report.required("status").textValue())
                .put("projected", counts.required("projected").intValue())
                .put("total", counts.required("total").intValue())
                .put("sourceSha256", Bridge.sha256(source))
                .put("targetSha256", Bridge.sha256(Conversions.compact(result.required("questionnaire"))));
            System.out.println(JsonIO.MAPPER.writeValueAsString(summary));
        } catch (Exception failure) {
            System.err.println("No draft available for review.");
            System.exit(1);
        }
    }
}
