import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.BooleanNode;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.Set;
import org.openehr.bridge.JsonIO;
import org.openehr.bridge.SemanticBridge;

/** Embedded discovery over local synthetic definitions. No candidate selection. */
public final class SemanticClient {
    private static String digest(JsonNode node, String key) {
        String value = node.required(key).textValue();
        if (value == null || !value.matches("[0-9a-f]{64}")) throw new IllegalStateException();
        return value;
    }

    public static void main(String[] args) {
        try {
            if (args.length < 4 || args.length > 11) throw new IllegalArgumentException();
            var templates = new ArrayList<byte[]>();
            for (int i = 3; i < args.length; i++) templates.add(JsonIO.read(Path.of(args[i])));
            var result = SemanticBridge.discover(JsonIO.read(Path.of(args[0])), JsonIO.read(Path.of(args[1])),
                    args[2].equals("-") ? null : JsonIO.read(Path.of(args[2])), templates);
            String status = result.required("status").textValue();
            String discoveryId = digest(result, "discoveryId");
            var candidates = result.required("candidates");
            if (!"0.1.0".equals(result.required("schemaVersion").textValue())
                    || !"review-only".equals(result.required("scope").textValue())
                    || !Set.of("proposed", "unresolved", "ambiguous").contains(status)
                    || !BooleanNode.FALSE.equals(result.required("clinicalApproval"))
                    || !candidates.isArray())
                throw new IllegalStateException();

            var ids = new HashSet<String>();
            var questions = new HashSet<String>();
            int eligible = 0;
            for (var candidate : candidates) {
                String question = digest(candidate, "questionId");
                var flag = candidate.required("eligible");
                if (!ids.add(digest(candidate, "candidateId")) || !flag.isBoolean())
                    throw new IllegalStateException();
                if (flag.booleanValue()) {
                    eligible++;
                    questions.add(question);
                }
            }
            var summary = JsonIO.MAPPER.createObjectNode().put("status", status).put("discoveryId", discoveryId)
                    .put("candidates", candidates.size()).put("eligible", eligible)
                    .put("eligibleQuestions", questions.size()).put("clinicalApproval", false);
            System.out.println(JsonIO.MAPPER.writeValueAsString(summary));
        } catch (Exception ex) {
            System.err.println("Semantic discovery refused.");
            System.exit(1);
        }
    }
}
