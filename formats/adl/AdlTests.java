import com.fasterxml.jackson.databind.JsonNode;
import java.nio.file.*;
import java.security.MessageDigest;
import java.util.*;
import static java.nio.charset.StandardCharsets.UTF_8;

/** Run from the repository root on synthetic data only. No external repository or network. */
public final class AdlTests {
    private static int checks;
    private static final Map<String, JsonNode> samples = new TreeMap<>();

    private static void check(boolean ok) {
        if (!ok) throw new AssertionError("ADL assertion " + (checks + 1));
        checks++;
    }

    private static JsonNode read(String kind, String text) throws Exception {
        return AdlReader.read(kind, text.getBytes(UTF_8));
    }

    private static void refuse(String kind, byte[] bytes) {
        try {
            AdlReader.read(kind, bytes);
            throw new AssertionError("Unrefused input at " + (checks + 1));
        } catch (Exception expected) {
            checks++;
        }
    }

    private static JsonNode inspect(String kind, String path, int size) throws Exception {
        byte[] bytes = Files.readAllBytes(Path.of(path));
        var result = AdlReader.read(kind, bytes);
        samples.put(path, result);
        var model = result.get("canonical");
        var source = model.at("/sources/0");
        check(source.path("sha256").asText().equals(HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256").digest(bytes))));
        check(source.path("version").asText().equals(kind.equals("adl14") ? "1.4" : "2.0.6"));
        check(source.path("format").asText().equals(kind.equals("opt2") ? "openEHR-OPT" : "openEHR-ADL"));
        check(!result.path("blocked").asBoolean() && result.required("excluded").isEmpty());
        check(model.required("bindings").isEmpty() && model.at("/form/items").isEmpty());
        var nodes = model.at("/clinical/nodes");
        check(nodes.size() == size && !nodes.get(0).has("occurrences"));
        check(nodes.at("/0/path").asText().equals("/"));
        for (var n : nodes) {
            check(n.path("archetypeId").equals(source.path("artifactId")));
            check(n.path("path").equals(n.at("/sourceRefs/0/pointer")));
            check(n.at("/semantics/status").asText().equals("unresolved"));
            if (n.has("labels")) {
                check(n.at("/semantics/terms/0/code").equals(n.path("nodeId")));
                check(n.at("/semantics/terms/0/archetypeId").equals(n.path("archetypeId")));
            }
        }
        return nodes;
    }

    private static void mutations(String kind, String text) throws Exception {
        boolean old = kind.equals("adl14");
        String key = old ? "at0002" : "id3";
        String booleanNode = old ? "DV_BOOLEAN occurrences matches {1} matches {*}" :
                "DV_BOOLEAN[id4] occurrences matches {1}";
        var cases = List.of(
                text.substring(text.indexOf("language")),
                text.replace("adl_version=", "adl_version=9"),
                text.replace("DV_BOOLEAN", "ITEM_TREE"),
                text.replace("1.." + (old ? 2 : 3) + ";", "8..10;"),
                text.replace("; ordered", ""),
                text.replace("[" + key + "]", old ? "[at0003]" : "[id5]"),
                text.replace("[\"" + key + "\"]", "[\"missing\"]"),
                text.replace("ISO_639-1::en", "ISO_639-1::fi"),
                text.replace("term_definitions =", "extra = <\"unknown\"> term_definitions ="),
                text.replace("\nlanguage", "\nspecialize\n    openEHR-EHR-EVALUATION.parent.v0.0.1\nlanguage"),
                text + "\ntrailing");
        for (var invalid : cases) {
            check(!invalid.equals(text));
            refuse(kind, invalid.getBytes(UTF_8));
        }
        var changed = read(kind, text.replace("DV_BOOLEAN", "DV_TEXT"));
        check(changed.at("/canonical/clinical/nodes/3/rmClass").asText().equals("DV_TEXT"));
        var constraint = booleanNode.replace(" matches {*}", "") + " matches { value matches {True} }";
        for (String unsupported : List.of(text.replace("DV_BOOLEAN", "DV_DATE"),
                text.replace(booleanNode, constraint),
                text.replace(booleanNode, booleanNode.replace(" occurrences matches {1}", "")))) {
            var result = read(kind, unsupported);
            check(result.path("excluded").toString().equals("[\"c3\",\"c4\"]"));
            check(result.at("/losses/0/required").asBoolean());
        }
    }

    public static void main(String[] args) throws Exception {
        var err = System.err;
        try {
            System.setErr(new java.io.PrintStream(java.io.OutputStream.nullOutputStream()));
            run(args);
        } finally {
            System.setErr(err);
        }
    }

    private static void run(String[] args) throws Exception {
        String path = "formats/adl/inspection.";
        var old = inspect("adl14", path + "adl", 6);
        var current = inspect("adl2", path + "adls", 6);
        inspect("opt2", path + "opt", 6);
        var intake = inspect("adl2", "validation/archetype/intake.adls", 12);
        var complex = inspect("adl2", "validation/archetype/complex.adls", 10);
        check(intake.at("/5/occurrences/max").isNull() && complex.at("/2/existence/min").asInt(-1) == 0);
        check(old.at("/3/path").asText().equals("/data[at0001]/items[at0002]/value"));
        check(!old.get(3).has("nodeId") && old.at("/2/occurrences/min").asInt(-1) == 0);
        check(old.at("/2/existence/min").asInt() == 1 && old.at("/2/cardinality/max").asInt() == 2);
        check(current.at("/4/occurrences/max").asInt() == 2 && current.at("/4/cardinality/max").asInt() == 3);
        check(current.at("/2/labels/1/text").asText().equals("Forseglingen er intakt"));
        check(current.at("/2/labels/2/text").asText().equals("Forseglinga er intakt"));
        var adl = Files.readString(Path.of(path + "adl"));
        var adls = Files.readString(Path.of(path + "adls"));
        var opt = Files.readString(Path.of(path + "opt"));
        mutations("adl14", adl);
        mutations("adl2", adls);
        refuse("adl14", new byte[]{(byte)0xff});
        refuse("adl2", new byte[(1 << 20) + 1]);
        refuse("adl2", adl.getBytes(UTF_8));
        refuse("adl14", adls.getBytes(UTF_8));
        refuse("adl2", opt.getBytes(UTF_8));
        refuse("opt2", adls.getBytes(UTF_8));
        refuse("adl2", adls.replace("rm_release=1.1.0", "rm_release=1.0.4").getBytes(UTF_8));
        refuse("adl2", adls.replaceFirst("ISO_639-1::nb", "ISO_639-1::nn").getBytes(UTF_8));
        refuse("opt2", opt.substring(0, opt.indexOf("component_terminologies")).getBytes(UTF_8));
        refuse("opt2", opt.replace("= <>", "= <\"unknown\">").getBytes(UTF_8));
        var start = adls.substring(0, adls.indexOf("ELEMENT[id5]"));
        var rest = adls.substring(adls.indexOf("\n                }", start.length()));
        var slot = read("adl2", start + "allow_archetype CLUSTER[id5] occurrences matches {0..2}" + rest);
        check(slot.path("blocked").asBoolean() && slot.path("excluded").size() == 5);
        check(slot.at("/losses/0/code").asText().equals("ADL_UNRESOLVED_SLOT"));
        refuse("adl2", (start + "use_node ELEMENT[id5] occurrences matches {0..2} /data[id2]/items[id3]"
                + rest).getBytes(UTF_8));
        if (args.length == 1 && args[0].equals("--samples")) {
            System.out.write(new com.fasterxml.jackson.databind.ObjectMapper().writeValueAsBytes(samples));
        } else {
            System.out.println("ADL reader checks passed: " + checks);
        }
    }
}
