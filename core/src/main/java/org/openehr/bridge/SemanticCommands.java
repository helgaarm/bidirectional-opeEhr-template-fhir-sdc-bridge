package org.openehr.bridge;

import com.fasterxml.jackson.databind.node.ObjectNode;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;

import static org.openehr.bridge.SemanticBridge.*;

/** Local CLI. No path is ever inferred from a model, catalog, review or suggestion. */
final class SemanticCommands {
    private SemanticCommands() {}

    record Output(byte[] bytes, boolean blocked) {}

    static Output run(String[] args) throws IOException {
        String action = args[0];
        int start = switch (action) {
            case "semantic-verify" -> 4;
            case "semantic-review", "semantic-export" -> 3;
            case "semantic-assess" -> 2;
            case "semantic-discover", "semantic-explain", "semantic-draft", "semantic-request",
                    "semantic-simulate", "semantic-sample" -> 1;
            default -> throw new IllegalArgumentException("UNKNOWN_SEMANTIC_COMMAND");
        };
        require(args.length >= start + 4 && args.length <= start + 11, "SEMANTIC_ARGUMENTS");
        byte[] form = read(args[start]), catalog = read(args[start + 1]);
        byte[] map = "-".equals(args[start + 2]) ? null : read(args[start + 2]);
        var templates = new ArrayList<byte[]>();
        for (int i = start + 3; i < args.length; i++) templates.add(read(args[i]));
        if (start >= 3) {
            var receipt = SemanticBridge.review(form, catalog, map, templates, read(args[start - 2]), args[start - 1]);
            boolean ok = "verified".equals(receipt.path("status").textValue());
            if (action.equals("semantic-review")) return new Output(bounded(receipt), !ok);
            require(ok, "REVIEW_BLOCKED");
            byte[] mapping = bounded(receipt.get("mapping"));
            if (action.equals("semantic-export")) return new Output(mapping, false);
            require(Arrays.equals(mapping, read(args[1])), "RULE_REPLAY_MISMATCH");
            return new Output(bounded(JSON.objectNode().put("replayVerified", true).put("clinicalApproval", false)
                    .put("mappingSha256", receipt.get("mappingSha256").textValue())), false);
        }

        var discovery = SemanticBridge.discover(form, catalog, map, templates);
        byte[] output = switch (action) {
            case "semantic-discover" -> bounded(discovery);
            case "semantic-explain" -> explain(discovery);
            case "semantic-draft" -> bounded(SemanticReview.draft(discovery));
            case "semantic-request" -> bounded(SemanticAdvice.request(discovery));
            case "semantic-assess" -> bounded(SemanticAdvice.assess(discovery, read(args[1])));
            case "semantic-sample" -> SemanticAdvice.synthetic(SemanticAdvice.prepare(discovery));
            case "semantic-simulate" -> bounded(SemanticAdvice.consult(discovery, SemanticAdvice::synthetic));
            default -> throw new IllegalArgumentException("UNKNOWN_SEMANTIC_COMMAND");
        };
        return new Output(output, false);
    }

    // The text view uses generated pointers, hashes, constrained archetype paths and fixed reason codes.
    // Do not interpolate arbitrary captions, codes, review comments or other untrusted Markdown.
    private static byte[] explain(ObjectNode discovery) {
        var text = new StringBuilder("# Semantic mapping review\n\n");
        text.append("Discovery `").append(discovery.get("discoveryId").textValue()).append("` is **")
                .append(discovery.get("status").textValue()).append("**.\n\n");
        var counts = discovery.get("coverage");
        text.append("| Review measure | Count |\n|---|---|\n")
                .append("| Indexed questions | ").append(counts.get("questions")).append(" |\n")
                .append("| With matching type and repeat scopes | ").append(counts.get("withCompatibleStructure")).append(" |\n")
                .append("| Passing index checks | ").append(counts.get("passingIndexChecks")).append(" |\n")
                .append("| With compatible code evidence | ").append(counts.get("withCodeAndStructureEvidence")).append(" |\n\n")
                .append("Clinical equivalence remains unassessed. A lexical score measures word overlap only.\n");
        for (var q : discovery.get("questions")) {
            text.append("\n## Question `").append(q.get("pointer").textValue()).append("`\n\n")
                    .append("Status **").append(q.get("status").textValue()).append("** with ")
                    .append(q.get("eligibleCount")).append(q.get("eligibleCount").intValue() == 1
                            ? " eligible candidate.\n" : " eligible candidates.\n");
            for (var c : discovery.get("candidates")) {
                if (!c.get("questionId").equals(q.get("questionId"))) continue;
                text.append("\n- **").append(c.get("eligible").booleanValue() ? "Review" : "Withheld")
                        .append("** `").append(c.get("candidateId").textValue()).append("`\n")
                        .append("  - Template `").append(c.get("templateSha256").textValue()).append("`\n")
                        .append("  - Path `").append(c.at("/target/path").textValue()).append("`\n")
                        .append("  - Code evidence `").append(c.at("/terminology/reason").textValue())
                        .append("`, lexical score ").append(c.get("lexicalScore")).append("/100\n");
                for (var blocker : c.get("blockers"))
                    text.append("  - Blocked by `").append(blocker.textValue()).append("`\n");
            }
        }
        text.append("\n## Remaining checks\n\n")
                .append("Review all eligible alternatives and check the complete template. Inspect the JSON evidence before signing off.\n\n");
        String previous = "";
        for (var loss : discovery.get("losses")) {
            String document = loss.has("templateSha256")
                    ? "Template `" + loss.get("templateSha256").textValue() + "`" : "Questionnaire";
            if (!document.equals(previous)) text.append("### ").append(document).append("\n\n");
            previous = document;
            String pointer = loss.get("pointer").textValue();
            text.append("- `").append(loss.get("code").textValue()).append("`");
            if (pointer.matches("[/A-Za-z0-9_.~-]+")) text.append(" at `").append(pointer).append("`");
            else if (!pointer.isEmpty()) text.append(" at the location in the JSON report");
            text.append("\n");
        }
        byte[] bytes = text.toString().getBytes(StandardCharsets.UTF_8);
        require(bytes.length <= JsonIO.MAX_BYTES, "SEMANTIC_RESULT_LIMIT");
        return bytes;
    }

    private static byte[] read(String file) throws IOException {
        return JsonIO.read(Path.of(file));
    }
}
