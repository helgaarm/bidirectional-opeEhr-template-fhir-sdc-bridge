package org.openehr.bridge;

import java.nio.file.Path;
import static java.nio.charset.StandardCharsets.UTF_8;

/** Fixed positional protocol from scripts/helsenorge.py. No stdout on a rejected export. */
public final class HelsenorgeCli {
    private HelsenorgeCli() {}

    private static byte[] read(String path) throws java.io.IOException {
        return path.isEmpty() ? null : JsonIO.read(Path.of(path));
    }

    public static void main(String[] args) {
        try {
            if (args.length != 11) throw new IllegalArgumentException();
            var request = new Helsenorge.Request(args[0], args[1], args[2], args[3], read(args[4]),
                    read(args[5]), args[6].isEmpty() ? null : args[6], read(args[7]), read(args[10]));
            var report = Helsenorge.run(request);
            byte[] saved = Conversions.compact(report);
            if (!args[9].isEmpty() && !java.util.Arrays.equals(saved, read(args[9]))) {
                System.err.println("HN_REPLAY");
                System.exit(3);
            }
            byte[] output = switch (args[8]) {
                case "report" -> saved;
                case "markdown" -> Helsenorge.explain(request, saved).getBytes(UTF_8);
                case "questionnaire" -> Helsenorge.export(request, saved);
                default -> throw new IllegalArgumentException();
            };
            System.out.writeBytes(output);
            if ("blocked".equals(report.path("status").asText())) System.exit(2);
        } catch (Exception | StackOverflowError error) {
            System.err.println(error instanceof IllegalArgumentException && "HN_EXPORT_REFUSED".equals(error.getMessage())
                    ? "HN_EXPORT_REFUSED" : "HN_REQUEST_REFUSED");
            System.exit(3);
        }
    }
}
