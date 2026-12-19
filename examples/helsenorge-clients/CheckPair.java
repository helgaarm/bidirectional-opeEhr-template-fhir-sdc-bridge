import org.openehr.bridge.Conversions;
import org.openehr.bridge.Helsenorge;
import org.openehr.bridge.JsonIO;
import java.nio.file.Path;

/** Local synthetic R4 pair. Run from the trusted repository root. */
public final class CheckPair {
    public static void main(String[] args) {
        try {
            if (args.length != 2) throw new IllegalArgumentException();
            var request = new Helsenorge.Request("response", "4.0.1", "extended", "2026-12-18",
                    JsonIO.read(Path.of(args[0])), null, null, JsonIO.read(Path.of(args[1])));
            var report = Helsenorge.run(request);
            if (!"review".equals(report.path("status").textValue())) throw new IllegalArgumentException();
            System.out.writeBytes(Conversions.compact(report));
        } catch (Exception invalid) {
            System.err.println("Pair refused.");
            System.exit(1);
        }
    }
}
