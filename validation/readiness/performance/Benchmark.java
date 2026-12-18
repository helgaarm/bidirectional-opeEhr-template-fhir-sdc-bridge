import com.fasterxml.jackson.databind.node.ObjectNode;
import com.sun.management.ThreadMXBean;
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.function.Supplier;
import org.openehr.bridge.Bridge;
import org.openehr.bridge.ClinicalData;
import org.openehr.bridge.Conversions;
import org.openehr.bridge.JsonIO;
import org.openehr.bridge.ReverseConversions;
import static org.openehr.bridge.Conversions.compact;

/** In-process Java 21 operations. The only inputs are fixed synthetic repository examples. */
public final class Benchmark {
    private static final String DAY = "2026-12-18";

    private record Case(String name, byte[] input, Supplier<ObjectNode> operation, byte[] expected) {}

    private static void check(boolean valid) {
        if (!valid) throw new AssertionError("benchmark invariant failed");
    }

    private static byte[] fixture(String file) throws Exception {
        return JsonIO.read(Path.of("examples", file));
    }

    private static byte[] repeatPair(byte[] original, int pairs) {
        var response = (ObjectNode) JsonIO.parseDefinition(original);
        var pair = response.required("item");
        check(pair.size() == 2);
        var groups = response.putArray("item");
        for (int i = 0; i < pairs; i++) groups.add(pair.get(0)).add(pair.get(1));
        return compact(response);
    }

    private static List<Case> cases() throws Exception {
        var wt = fixture("conversion/measurements.json");
        var q = fixture("reverse/inputs/medication-intake.json");
        var inspection = Conversions.inspect(wt);
        check(inspection.required("clinicalNodes").asInt() == 7);
        var cases = new ArrayList<Case>();
        cases.add(new Case("inspect", wt, () -> Conversions.inspect(wt), compact(inspection)));
        cases.add(new Case("forward", wt, () -> Conversions.convert(wt, "extended", DAY),
                fixture("conversion/generated-measurements.json")));
        cases.add(new Case("reverse", q, () -> ReverseConversions.convert(q, "extended", DAY),
                fixture("reverse/generated-intake.json")));

        String folder = "data/measurements/";
        var mapping = fixture(folder + "mapping.json");
        var form = fixture(folder + "questionnaire.json");
        var model = fixture(folder + "model.json");
        var context = fixture(folder + "context.json");
        var response = fixture(folder + "response.json");
        Supplier<ClinicalData> setup = () -> new ClinicalData(mapping, form, model, context);
        var data = setup.get();
        // The Python CLI sorts keys and adds a wire report outside the Java core.
        var stored = (ObjectNode) JsonIO.parseDefinition(fixture(folder + "result.json"));
        stored.remove("wire");
        var base = data.convert("response", response, DAY);
        check(base.equals(stored));
        var golden = compact(base);
        cases.add(new Case("response-new-plan", response,
                () -> setup.get().convert("response", response, DAY), golden));
        for (int pairs : List.of(1, 8, 32)) {
            byte[] input = pairs == 1 ? response : repeatPair(response, pairs);
            var envelope = data.convert("response", input, DAY);
            check(envelope.required("trace").size() == 8 * pairs);
            check(envelope.requiredAt("/report/coverage/answers").asInt() == 6 * pairs);
            check(envelope.requiredAt("/report/coverage/groups").asInt() == 2 * pairs);
            check(envelope.requiredAt("/report/coverage/missingOptional").asInt() == pairs);
            check(envelope.requiredAt("/report/validation/answerReadback").asText().equals("matched"));
            check(!envelope.requiredAt("/report/clinicalApproval").asBoolean(true));
            var back = data.convert("composition", compact(envelope.required("resource")), DAY);
            check(Arrays.equals(compact(JsonIO.parseDefinition(input)), compact(back.required("resource"))));
            check(envelope.required("trace").equals(back.required("trace")));
            cases.add(new Case("response-" + pairs * 2, input, () -> data.convert("response", input, DAY),
                    pairs == 1 ? golden : compact(envelope)));
        }
        // One more pair would require 264 entries in a trace capped at 256.
        try {
            data.convert("response", repeatPair(response, 33), DAY);
            throw new AssertionError("trace limit not enforced");
        } catch (IllegalArgumentException expected) {
            check("INSTANCE_LIMIT".equals(expected.getMessage()));
        }
        return cases;
    }

    private static long collections(List<GarbageCollectorMXBean> beans) {
        return beans.stream().mapToLong(GarbageCollectorMXBean::getCollectionCount).sum();
    }

    public static void main(String[] args) throws Exception {
        check(args.length == 1 && List.of("smoke", "sample").contains(args[0]));
        boolean smoke = args[0].equals("smoke");
        int warmups = smoke ? 2 : 100;
        int samples = smoke ? 5 : 200;
        var cases = cases();
        var thread = (ThreadMXBean) ManagementFactory.getThreadMXBean();
        check(thread.isThreadAllocatedMemorySupported());
        if (!thread.isThreadAllocatedMemoryEnabled()) thread.setThreadAllocatedMemoryEnabled(true);
        var collectors = ManagementFactory.getGarbageCollectorMXBeans();
        var elapsed = new long[cases.size()][samples];
        var allocated = new long[cases.size()];
        long beforeCollections = 0;

        // Rotate the starting case each round. Exclude comparisons and counters from timing.
        for (int round = 0; round < warmups + samples; round++) {
            if (round == warmups) beforeCollections = collections(collectors);
            for (int offset = 0; offset < cases.size(); offset++) {
                int index = (offset + round) % cases.size();
                var c = cases.get(index);
                long startBytes = thread.getCurrentThreadAllocatedBytes();
                long start = System.nanoTime();
                byte[] output = compact(c.operation().get());
                long ns = System.nanoTime() - start;
                long bytes = thread.getCurrentThreadAllocatedBytes() - startBytes;
                if (!Arrays.equals(c.expected(), output))
                    throw new AssertionError("output drift in " + c.name());
                if (round >= warmups) {
                    elapsed[index][round - warmups] = ns;
                    allocated[index] += bytes;
                }
            }
        }
        long gcCount = collections(collectors) - beforeCollections;
        var report = JsonIO.MAPPER.createObjectNode();
        report.put("warmup", warmups).put("samples", samples).put("collections", gcCount);
        report.putObject("runtime").put("java", Runtime.version().toString())
                .put("vm", System.getProperty("java.vm.name"))
                .put("os", System.getProperty("os.name")).put("arch", System.getProperty("os.arch"))
                .put("availableProcessors", Runtime.getRuntime().availableProcessors())
                .put("maxHeapBytes", Runtime.getRuntime().maxMemory());
        var rows = report.putObject("cases");
        for (int i = 0; i < cases.size(); i++) {
            var c = cases.get(i);
            var row = rows.putObject(c.name());
            row.putObject("bytes").put("input", c.input().length).put("inputSha256", Bridge.sha256(c.input()))
                    .put("output", c.expected().length).put("outputSha256", Bridge.sha256(c.expected()));
            row.put("allocatedBytes", allocated[i]);
            row.set("elapsedNs", JsonIO.MAPPER.valueToTree(elapsed[i]));
        }
        System.out.println(report);
    }
}
