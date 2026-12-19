import java.nio.file.Path;
import org.openehr.bridge.Bridge;
import org.openehr.bridge.ClinicalData;
import org.openehr.bridge.ConversionWarning;
import org.openehr.bridge.Conversions;
import org.openehr.bridge.JsonIO;

/** Embedded Java 21 example. Keep the response, trace and warnings private. */
public final class DataClient {
    private static byte[] read(String file) throws Exception {
        return JsonIO.read(Path.of(file));
    }

    public static void main(String[] args) {
        try {
            if (args.length != 6) throw new IllegalArgumentException();
            var engine = new ClinicalData(read(args[1]), read(args[2]), read(args[3]), read(args[4]));
            byte[] source = read(args[5]);
            String from = args[0], date = "2026-12-18";
            var result = engine.convert(from, source, date);
            var report = result.required("report");
            String warningCode = report.requiredAt("/operationOutcome/issue/0/details/coding/0/code").textValue();
            String inputHash = Bridge.sha256(source);
            String outputHash = Bridge.sha256(Conversions.compact(result.required("resource")));
            if (!"review".equals(report.path("status").textValue())
                    || !ConversionWarning.CODE.equals(warningCode)
                    || !"synthetic-only".equals(report.path("mode").textValue())
                    || !report.path("clinicalApproval").isBoolean() || report.get("clinicalApproval").booleanValue()
                    || !"matched".equals(report.at("/validation/answerReadback").textValue())
                    || !from.equals(report.at("/source/format").textValue())
                    || !inputHash.equals(report.at("/source/sha256").textValue())
                    || !outputHash.equals(report.at("/target/sha256").textValue())
                    || !engine.verify(from, source, date, Conversions.compact(result))) {
                throw new IllegalStateException();
            }
            var counts = report.required("coverage");
            var summary = JsonIO.MAPPER.createObjectNode().put("status", "review").put("from", from)
                    .put("answers", counts.required("answers").intValue())
                    .put("groups", counts.required("groups").intValue())
                    .put("missingOptional", counts.required("missingOptional").intValue())
                    .put("sourceSha256", inputHash).put("targetSha256", outputHash)
                    .put("conversionWarningCode", warningCode);
            System.out.println(JsonIO.MAPPER.writeValueAsString(summary));
        } catch (Exception failure) {
            System.err.println("Data conversion refused.");
            System.exit(1);
        }
    }
}
