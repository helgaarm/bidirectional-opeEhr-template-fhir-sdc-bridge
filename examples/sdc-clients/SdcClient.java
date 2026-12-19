import com.fasterxml.jackson.databind.node.BooleanNode;
import java.nio.file.Path;
import java.util.Set;
import org.openehr.bridge.Bridge;
import org.openehr.bridge.Conversions;
import org.openehr.bridge.ConversionWarning;
import org.openehr.bridge.JsonIO;
import org.openehr.bridge.SdcBridge;

/** Embedded Java 21 example for local synthetic SDC previews. */
public final class SdcClient {
    public static void main(String[] args) {
        try {
            if (args.length != 2 || !Set.of("populate", "observations").contains(args[0]))
                throw new IllegalArgumentException();
            String operation = args[0], date = "2026-12-18";
            byte[] input = JsonIO.read(Path.of(args[1]));
            var saved = Conversions.compact(SdcBridge.run(operation, input, date));
            var result = SdcBridge.verified(operation, input, date, saved);
            var report = result.required("report");
            var resource = result.required("resource");
            String target = operation.equals("populate") ? "QuestionnaireResponse" : "Bundle";
            String sourceSha256 = Bridge.sha256(input);
            String targetSha256 = Bridge.sha256(Conversions.compact(resource));
            if (!"review".equals(report.required("status").textValue())
                    || !"synthetic-only".equals(report.required("mode").textValue())
                    || !BooleanNode.FALSE.equals(report.required("clinicalApproval"))
                    || !BooleanNode.FALSE.equals(report.required("persisted"))
                    || !Set.of("3.0.0", "4.0.0").contains(report.required("sdcVersion").textValue())
                    || report.required("traceEntries").intValue() != result.required("trace").size()
                    || !operation.equals(report.required("operation").textValue())
                    || !target.equals(resource.required("resourceType").textValue())
                    || !sourceSha256.equals(report.required("sourceSha256").textValue())
                    || !targetSha256.equals(report.required("targetSha256").textValue()))
                throw new IllegalStateException();
            var summary = JsonIO.MAPPER.createObjectNode().put("status", "review").put("operation", operation)
                    .put("sdcVersion", report.required("sdcVersion").textValue()).put("target", target)
                    .put("traceEntries", result.required("trace").size())
                    .put("sourceSha256", sourceSha256).put("targetSha256", targetSha256);
            if (operation.equals("populate")) {
                String code = report.requiredAt("/operationOutcome/issue/0/details/coding/0/code").textValue();
                if (!ConversionWarning.CODE.equals(code)) throw new IllegalStateException();
                summary.put("conversionWarningCode", code);
            }
            System.out.println(JsonIO.MAPPER.writeValueAsString(summary));
        } catch (Exception ex) {
            System.err.println("SDC request refused.");
            System.exit(1);
        }
    }
}
