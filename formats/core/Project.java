import com.fasterxml.jackson.databind.node.ObjectNode;
import java.util.HashSet;
import org.openehr.bridge.*;

/** Internal process boundary. The coordinator supplies the trusted adapter result on stdin. */
public final class Project {
    public static void main(String[] args) {
        try {
            var data = System.in.readNBytes(JsonIO.MAX_BYTES + 1);
            var request = JsonIO.parse(data);
            var model = (ObjectNode)request.required("canonical");
            if (args.length == 0) {
                if (!Bridge.validate("model", model).isEmpty()) throw new IllegalArgumentException();
                System.out.print("{}");
                return;
            }
            var excluded = new HashSet<String>();
            for (var id : request.required("excluded"))
                if (!id.isTextual() || !excluded.add(id.asText())) throw new IllegalArgumentException();
            boolean review = args.length == 3 && args[2].equals("opt-review") && args[0].equals("4.0.1");
            if ((!review && args.length != 2) || !request.required("blocked").isBoolean()) throw new IllegalArgumentException();
            boolean blocked = request.path("blocked").asBoolean();
            var result = review ? ClinicalForms.reviewOpt(model, excluded, blocked, args[1])
                    : ClinicalForms.project(model, excluded, blocked, args[0], args[1]);
            var bytes = Conversions.compact(JsonIO.MAPPER.valueToTree(result));
            if (bytes.length > JsonIO.MAX_BYTES) throw new IllegalArgumentException();
            System.out.write(bytes);
        } catch (Exception e) {
            System.exit(2);
        }
    }
}
