package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.nio.file.Path;
import java.util.List;

import static java.nio.charset.StandardCharsets.UTF_8;

/** Engineering controls with synthetic scoped definitions and a separately authored OPT. */
public final class ScopedOptTests {
    private static int checks;

    private static void check(boolean ok) {
        if (!ok) throw new AssertionError("Scoped OPT check " + (checks + 1));
        checks++;
    }

    private static void refused(Runnable call) {
        try {
            call.run();
        } catch (IllegalArgumentException expected) {
            check(List.of("SCOPED_OPT_UNSUPPORTED", "AUTHORING_OPT_UNSUPPORTED").contains(expected.getMessage()));
            return;
        }
        throw new AssertionError("Expected scoped OPT refusal at " + (checks + 1));
    }

    private static ObjectNode example(String folder, String name) throws Exception {
        return (ObjectNode) JsonIO.parse(JsonIO.read(Path.of("examples", folder, name + ".json")));
    }

    private static ObjectNode at(JsonNode doc, String path) { return (ObjectNode) doc.requiredAt(path); }
    private static String digest(JsonNode model) { return Authoring.digest(Authoring.clinicalPart(model)); }
    private static String write(JsonNode model) { return ScopedOpt.write(model, digest(model)); }
    private static ObjectNode read(String xml) { return ScopedOpt.read(xml.getBytes(UTF_8)); }

    public static void main(String[] args) throws Exception {
        var paired = example("clinical-models", "paired-measurements");
        var episode = example("clinical-models", "episode-review");
        var family = example("clinical-models", "family-history");
        var old = example("authoring", "episode-review");
        refused(() -> write(old));
        refused(() -> AuthoringOpt.project(paired, digest(paired)));
        refused(() -> ScopedOpt.write(paired, digest(episode)));
        refused(() -> write(paired.deepCopy().put("status", "approved")));
        refused(() -> write(family)); // Optional CLUSTER.items has no faithful representation.
        var empty = paired.deepCopy();
        at(empty, "/clinical/0/collection/count").put("min", 0);
        check(Bridge.validate("authoring", empty).isEmpty());
        refused(() -> write(empty));
        generated(paired, episode);
        nested(family);
        limits(paired);
        independent();
        untrusted(write(paired));
        System.out.println(checks + " scoped OPT checks passed.");
    }

    private static void generated(ObjectNode paired, ObjectNode episode) {
        for (var source : List.of(paired, episode)) {
            var xml = write(source);
            check(xml.equals(write(Authoring.clinicalPart(source))));
            var edited = source.deepCopy();
            at(edited, "/presentation/1").put("label", "Changed prompt");
            check(xml.equals(write(edited)));
            check(!xml.contains("null_flavour") && !xml.contains("default_value") && !xml.contains("term_bindings")
                    && !xml.contains("unitsofmeasure.org") && !xml.contains("synthetic-absence"));
            var output = read(xml);
            String token = digest(source).substring(0, 16);
            check(output.get("title").equals(source.get("title")) && output.get("language").equals(source.get("language")));
            check(output.get("sourceSha256").asText().equals(digest(source)));
            check(output.get("templateId").asText().equals("bridge-draft-" + token + ".v0"));
            String path = "/content[openEHR-EHR-EVALUATION.bridge_draft_" + token + ".v0]/data[at0001]/items[at0002]";
            var rows = output.get("nodes");
            check(rows.size() == source.get("clinical").size());
            for (int i = 0; i < rows.size(); i++) {
                var row = rows.get(i);
                var node = source.get("clinical").get(i);
                for (String field : List.of("kind", "label", "occurs")) check(row.get(field).equals(node.get(field)));
                if (i == 0) {
                    check(row.get("key").asText().equals(path) && !row.has("parentKey") && !row.has("valueRequired"));
                    check(row.get("collection").equals(node.get("collection")));
                } else {
                    check(row.get("parentKey").asText().equals(path) && !row.has("collection"));
                    check(row.get("key").asText().equals(path + "/items[at000" + (i + 2) + "]/value"));
                    check(row.get("valueType").equals(node.get("valueType")));
                    check(row.get("valueRequired").booleanValue() == (source == episode && i != 3));
                }
            }
        }
        var many = paired.deepCopy();
        at(many, "/clinical/0/collection/count").put("min", 2).putNull("max");
        at(many, "/clinical/1/occurs").put("min", 2).put("max", 999);
        at(many, "/clinical/1").put("label", "A & <B> 🧪");
        var result = read(write(many));
        check(result.at("/nodes/0/collection").equals(many.at("/clinical/0/collection")));
        check(result.at("/nodes/1/occurs").equals(many.at("/clinical/1/occurs")));
        check(result.at("/nodes/1/label").equals(many.at("/clinical/1/label")));

        // Keep the identical embedded digest. Facts still come from the supplied XML.
        String xml = write(paired);
        var changed = read(xml.replace("DV_QUANTITY", "DV_TEXT").replace("Kroppsvekt", "Changed")
                .replace("<upper>4</upper>", "<upper>5</upper>")
                .replace("<lower>0</lower>", "<lower>1</lower>"));
        check(changed.get("sourceSha256").asText().equals(digest(paired)));
        check(changed.at("/nodes/1/valueType").asText().equals("text"));
        check(changed.at("/nodes/1/label").asText().equals("Changed"));
        check(changed.at("/nodes/0/occurs/max").intValue() == 5);
        check(changed.at("/nodes/1/valueRequired").booleanValue());
    }

    private static void nested(ObjectNode family) {
        var source = family.deepCopy();
        at(source, "/clinical/2/collection").put("required", true);
        var result = read(write(source));
        check(result.at("/nodes/1/label").equals(result.at("/nodes/3/label")));
        check(!result.at("/nodes/1/key").equals(result.at("/nodes/3/key")));
        check(result.at("/nodes/1/parentKey").equals(result.at("/nodes/0/key")));
        check(result.at("/nodes/3/parentKey").equals(result.at("/nodes/2/key")));
        check(result.at("/nodes/1/valueRequired").booleanValue() && !result.at("/nodes/3/valueRequired").booleanValue());
    }

    private static void limits(ObjectNode paired) {
        var source = paired.deepCopy();
        source.putArray("presentation");
        source.putArray("bindings");
        var clinical = source.withArray("clinical");
        var measurement = (ObjectNode) clinical.remove(1);
        String parent = "reading";
        for (int i = 1; i < 15; i++) {
            var group = at(paired, "/clinical/0").deepCopy().put("id", "g" + i).put("parentId", parent);
            group.remove("scope");
            group.putObject("occurs").put("min", 1).put("max", 1);
            clinical.add(group);
            parent = "g" + i;
        }
        clinical.add(measurement.put("parentId", parent));
        var result = read(write(source));
        check(result.get("nodes").size() == 16 && result.at("/nodes/15/key").asText().endsWith("at0017]/value"));
        check(result.at("/nodes/15/parentKey").equals(result.at("/nodes/14/key")));

        // The model may be valid yet too large for the bounded XML review reader.
        at(source, "/clinical/14/collection/count").putNull("max");
        for (int i = 0; i < 48; i++)
            clinical.add(measurement.deepCopy().put("id", "m" + i).put("label", "€".repeat(200)));
        check(Bridge.validate("authoring", source).isEmpty());
        refused(() -> write(source));
    }

    private static void independent() throws Exception {
        String xml = new String(JsonIO.read(Path.of("examples/scoped-inputs/independent.opt")), UTF_8);
        var result = read(xml);
        check(!result.has("sourceSha256") && "Independent example".equals(result.get("generator").textValue()));
        check(result.get("templateId").asText().equals("activity-review.v0"));
        check(result.get("compositionId").asText().equals("openEHR-EHR-COMPOSITION.activity_review.v0"));
        check(result.get("evaluationId").asText().equals("openEHR-EHR-EVALUATION.activity.v0"));
        check(result.get("nodes").size() == 1 && result.at("/nodes/0/valueType").asText().equals("boolean"));
        check(result.at("/nodes/0/key").asText().equals(
                "/content[openEHR-EHR-EVALUATION.activity.v0]/data[at0001]/items[at0042]/value"));
        check(result.at("/nodes/0/label").asText().equals("Walked outdoors"));
        reject(xml, "Independent example", "openEHR bridge");
        reject(xml, "activity-review.v0", "activity-review.v1");
        reject(xml, "EVALUATION.activity", "EVALUATION.bridge_draft_0000");
        reject(xml, "at0042", "at0001");
    }

    private static void reject(String xml, String before, String after) {
        var changed = xml.replace(before, after);
        check(!changed.equals(xml));
        refused(() -> read(changed));
    }

    private static void untrusted(String xml) {
        refused(() -> ScopedOpt.read(new byte[65_537]));
        refused(() -> ScopedOpt.read(new byte[] {(byte) 0xc3, (byte) 0xc3}));
        refused(() -> read(xml + "<!--extra-->"));
        refused(() -> read(xml + "<?extra data?>"));
        refused(() -> read(xml + xml));
        reject(xml, "version=\"1.0\"", "version=\"1.1\"");
        reject(xml, "encoding=\"UTF-8\"", "encoding=\"ISO-8859-1\"");
        reject(xml, "<template ", "<!DOCTYPE template><template ");
        reject(xml, "<template ", "<!DOCTYPE template [<!ENTITY bad SYSTEM \"urn:synthetic\">]><template ");
        reject(xml, "schemas.openehr.org", "schemas.invalid");
        reject(xml, "XMLSchema-instance", "XMLSchema-forged");
        reject(xml, "<concept>", "<concept xml:lang=\"en\">");
        reject(xml, "<concept>", "<concept><?hint value?>");
        reject(xml, "<concept>", "<concept><!-- text -->");
        reject(xml, "Kroppsvekt", "<![CDATA[Kroppsvekt]]>");
        reject(xml, "Kroppsvekt", "&#8203;");
        reject(xml, "Kroppsvekt", "a".repeat(201));
        reject(xml, "<definition>", "<definition>" + "<a>".repeat(100) + "</a>".repeat(100));
        reject(xml, "<definition>", "<definition>extra");
        reject(xml, "<definition>", "<definition><ignored/>");
        reject(xml, "unmanaged", "approved");
        reject(xml, "openEHR bridge", "Unknown generator");
        reject(xml, "source_sha256", "unused_digest");
        reject(xml, "bridge-draft-", "wrong-id-");
        reject(xml, "ISO_639-1", "unknown");
        reject(xml, "Vurdering", "Unreviewed");
        reject(xml, "<items id=\"description\">Kroppsvekt", "<items id=\"description\">Different");
        reject(xml, "code=\"at0003\"", "code=\"at0002\"");
        reject(xml, "<node_id>at0003", "<node_id>at0002");
        reject(xml, "<node_id>at0003", "<node_id>at0008");
        reject(xml, "C_ARCHETYPE_ROOT", "C_ARCHETYPE_SLOT");
        reject(xml, "DV_QUANTITY", "DV_CODED_TEXT");
        reject(xml, "</definition>", "<term_bindings/></definition>");
        reject(xml, "</children>", "<default_value/></children>");
        reject(xml, "C_SINGLE_ATTRIBUTE", "C_MULTIPLE_ATTRIBUTE");
        reject(xml, "<is_ordered>true", "<is_ordered>false");
        reject(xml, "<is_unique>false", "<is_unique>true");
        reject(xml, "<lower_included>true", "<lower_included>false");
        reject(xml, "<upper_included>true", "<upper_included>false");
        reject(xml, "<lower>2", "<lower>-1");
        reject(xml, "<lower>2", "<lower>5");
        reject(xml, "<upper>4", "<upper>1000");
        reject(xml, "<upper>4", "<upper>04");
        reject(xml, "<lower>0", "<lower>2");
        // Affect CLUSTER.items only. Its child is mandatory and has capacity one.
        String end = "</upper></interval></cardinality>";
        String count = "<lower>1</lower><upper>1" + end;
        check(xml.contains(count));
        refused(() -> read(xml.replaceFirst(count, "<lower>0</lower><upper>1" + end)));
        refused(() -> read(xml.replaceFirst(count, "<lower>2</lower><upper>3" + end)));
        check(read(xml.replaceFirst(count, "<lower>1</lower><upper>3" + end))
                .at("/nodes/0/collection/count/max").intValue() == 3);
        String single = "<lower>1</lower><upper>1</upper></existence>";
        String optional = "<lower>0</lower><upper>1</upper></existence>";
        int start = xml.indexOf("<rm_type_name>CLUSTER</rm_type_name>");
        refused(() -> read(xml.substring(0, start) + xml.substring(start).replaceFirst(single, optional)));
        refused(() -> read(xml.replaceFirst(single, optional)));
    }
}
