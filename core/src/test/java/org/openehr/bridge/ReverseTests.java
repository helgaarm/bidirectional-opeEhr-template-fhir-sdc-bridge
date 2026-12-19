package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.nio.file.Path;
import java.util.*;

import static java.nio.charset.StandardCharsets.UTF_8;
import static org.openehr.bridge.Conversions.compact;

/** Exercise reverse policy and the public API across adapter boundaries. */
public final class ReverseTests {
    private static int checks;
    private static final String DATE = "2026-12-18";
    private static final Path FIXTURES = Path.of("examples/reverse");
    private static void check(boolean value, String what) {
        checks++;
        if (!value) throw new AssertionError(what);
    }
    private static void refused(Runnable operation, String reason) {
        try { operation.run(); }
        catch (IllegalArgumentException expected) { checks++; return; }
        throw new AssertionError(reason);
    }
    private static boolean issue(JsonNode result, String code) {
        for (var row : result.at("/report/losses")) if (row.path("code").asText().equals(code)) return true;
        return false;
    }
    private static ObjectNode convert(byte[] q, String mode) {
        return ReverseConversions.convert(q, mode, DATE);
    }
    private static void fixture(byte[] source, String name, String mode, int projected, int total) throws Exception {
        var result = convert(source, mode);
        byte[] bytes = compact(result);
        check(Arrays.equals(bytes, JsonIO.read(FIXTURES.resolve("generated-" + name + ".json"))), "golden bytes");
        check(ReverseConversions.verify(source, bytes), "verified");
        check(ConversionWarning.outcome().equals(result.at("/report/operationOutcome")), "warning on either disposition");
        check(!result.path("opt").toString().contains(ConversionWarning.CODE), "warning outside OPT");
        check(ReverseConversions.explain(source, bytes).contains(ConversionWarning.TEXT), "warning in explanation");
        check(!ReverseConversions.verify((new String(source, UTF_8) + " ").getBytes(UTF_8), bytes), "exact input");
        check(result.at("/report/status").asText().equals(projected == 0 ? "blocked" : "review"), "status");
        check(result.at("/report/coverage/semantic/status").asText().equals("not-assessed"), "semantics");
        check(result.at("/report/coverage/structural/projected").asInt() == projected, "coverage");
        check(result.at("/report/coverage/structural/total").asInt() == total, "denominator");
        check(result.at("/manifest/items").size() == total, "inventory");
        check(Bridge.validate("model", result.get("canonical")).isEmpty(), "model gates");
        var input = JsonIO.parseDefinition(source);
        var paths = new HashSet<String>();
        var ids = new HashSet<String>();
        for (var row : result.at("/manifest/items")) {
            var item = input.at(row.path("pointer").asText());
            check(item.path("linkId").equals(row.get("linkId")) && ids.add(row.get("formId").asText()), "source identity");
            if (row.has("path")) {
                check(paths.add(row.path("path").asText()), "unique path");
                check(row.path("disposition").asText().equals("projected"), "mapped");
            } else {
                check(!row.has("targetId") && row.path("disposition").asText().equals("metadata-only"), "no spurious target");
            }
        }
        check(paths.size() == projected, "path count");
        check(issue(result, "GENERIC_STORAGE_NEEDS_CLINICAL_REVIEW"), "manual decision");
        for (var loss : result.at("/report/losses")) {
            var document = loss.path("document").asText().equals("source") ? input : result.get("canonical");
            check(!document.at(loss.get("pointer").asText()).isMissingNode(), "loss pointer");
        }
        if (projected == 0) {
            check(!result.has("opt") && result.at("/canonical/clinical/nodes").isEmpty(), "strict withheld");
            check(result.at("/canonical/bindings").isEmpty(), "strict without guessed roles");
            refused(() -> ReverseConversions.exportOpt(source, bytes), "strict cannot export");
            check(!ReverseConversions.explain(source, bytes).contains("The draft requires"), "strict has no issued draft");
        } else {
            var xml = ReverseConversions.exportOpt(source, bytes);
            check(Bridge.sha256(xml.getBytes(UTF_8)).equals(result.at("/opt/sha256").textValue()), "raw XML digest");
            check(xml.contains(Bridge.sha256(source)) && !xml.contains("example.org") && !xml.contains("%resource"), "inert content");
            check(result.at("/canonical/bindings").size() == projected, "explicit edges");
            for (var node : result.at("/canonical/clinical/nodes"))
                check(node.at("/semantics/status").asText().equals("unresolved"), "no automatic clinical interpretation");
        }
        if (name.equals("complex")) {
            check(issue(result,"UNMAPPED_REQUIRED_ITEM") && issue(result,"ANCESTOR_EXCLUDED"), "omission reported");
            check(issue(result,"COUNT_DOMAIN_AND_INTENT") && issue(result,"QUANTITY_UNIT_AND_PRECISION_REVIEW"), "value domains");
            check(issue(result,"OPTIONAL_ITEM_REQUIRED_IF_CLUSTER_PRESENT"), "effective requirement for sole survivor");
            check(result.at("/canonical/expressions").size() == 2, "expressions retained");
            check(result.at("/manifest/items/2").has("path") && !result.at("/manifest/items/5").has("path"), "same label different scope");
            check(Arrays.equals(ReverseConversions.explain(source, bytes).getBytes(UTF_8),
                    JsonIO.read(FIXTURES.resolve("review.md"))), "human report");
        }
    }

    private static void tampering(byte[] source) {
        var good = convert(source, "extended");
        for (String pointer : List.of("/opt/xml", "/opt/templateId", "/report/source/sha256",
                "/report/mappingPolicy/sha256", "/report/canonicalSha256", "/report/date",
                "/manifest/items/0/path", "/canonical/bindings/0/classification", "/report/validation/status",
                "/report/coverage/semantic/status", "/report/status", "/canonical/metadata/status",
                "/canonical/clinical/nodes/1/archetypeId")) {
            var changed = good.deepCopy();
            int i = pointer.lastIndexOf('/');
            ((ObjectNode)changed.at(pointer.substring(0,i))).put(pointer.substring(i+1), "forged");
            check(!ReverseConversions.verify(source, compact(changed)), "changed field");
        }
        // Even internally consistent hashes must not authorize altered artefacts.
        var altered = good.deepCopy();
        String forged = altered.at("/opt/xml").asText().replace("DV_BOOLEAN", "DV_TEXT");
        ((ObjectNode)altered.get("opt")).put("xml", forged).put("sha256", Bridge.sha256(forged.getBytes(UTF_8)));
        refused(() -> ReverseConversions.exportOpt(source, compact(altered)), "forged XML");
        refused(() -> ReverseConversions.explain(source, compact(altered)), "forged explanation");
        var noLosses = good.deepCopy();
        var changedWarning = good.deepCopy();
        ((ObjectNode) changedWarning.at("/report/operationOutcome/issue/0/details")).put("text", "Replacement");
        check(!ReverseConversions.verify(source, compact(changedWarning)), "altered conversion warning");
        ((com.fasterxml.jackson.databind.node.ArrayNode)noLosses.at("/report/losses")).remove(0);
        check(!ReverseConversions.verify(source,compact(noLosses)), "dropped loss");
        var old = System.getProperty("bridge.reversePolicy");
        try {
            System.setProperty("bridge.reversePolicy", "mappings/openehr/web-template-r4.json");
            refused(() -> convert(source,"extended"), "unlocked policy");
        } finally {
            if (old == null) System.clearProperty("bridge.reversePolicy"); else System.setProperty("bridge.reversePolicy",old);
        }
    }

    private static void boundaries(byte[] source) {
        var q = (ObjectNode)JsonIO.parseDefinition(source);
        refused(() -> convert(source,"semantic"), "unsupported mode");
        refused(() -> ReverseConversions.convert(source,"extended","2026-02-29"), "leap day");
        var unknown = q.deepCopy();
        unknown.remove("language");
        check(!convert(compact(unknown),"extended").has("opt"), "missing language");
        var untitled = q.deepCopy();
        untitled.remove("title");
        var needsTitle = convert(compact(untitled),"extended");
        check(!needsTitle.has("opt") && needsTitle.at("/canonical/clinical/nodes").isEmpty()
                && issue(needsTitle,"DRAFT_NEEDS_SOURCE_TITLE"), "placeholder cannot become clinical title");
        var limited = q.deepCopy();
        limited.putObject("effectivePeriod").put("start", "2100-01-01");
        var dated = convert(compact(limited),"extended");
        check(!dated.has("opt") && issue(dated,"Q_EFFECTIVE_PERIOD_UNRESOLVED"), "date has no clinical authority");
        var subject = q.deepCopy();
        subject.putArray("subjectType").add("Group");
        check(issue(convert(compact(subject), "extended"), "Q_APPLICABILITY_REVIEW"), "do not assume patient");
        for (String language : List.of("en","nb","nn")) {
            var localized = q.deepCopy().put("language",language).put("title","Æ, ø, å & <synthetic>");
            var draft = convert(compact(localized), "extended");
            check(draft.at("/opt/xml").asText().contains("Æ, ø, å &amp; &lt;synthetic&gt;"), "XML text escaped");
            check(draft.at("/opt/xml").asText().contains("<code_string>" + language + "</code_string>"), "language retained");
        }
        var unsupported = q.deepCopy();
        unsupported.putArray("item").addObject().put("linkId","answer").put("type","date").put("text","When?").put("required",true);
        var blocked = convert(compact(unsupported),"extended");
        check(issue(blocked,"NO_PROJECTABLE_ANSWERS") && !blocked.has("opt"), "empty draft");
        var disabled = q.deepCopy();
        ((ObjectNode)disabled.at("/item/0")).putArray("modifierExtension").addObject()
                .put("url","https://example.org/unrecognized").put("valueBoolean",true);
        var partial = convert(compact(disabled),"extended");
        check(partial.at("/report/coverage/structural/projected").asInt()==1, "excluded parent");
        check(partial.at("/manifest/items/5").has("path"), "independent sibling");
        var mandatory = q.deepCopy();
        var nested = (ObjectNode)mandatory.at("/item/0/item/1");
        nested.put("required",true);
        var repeated = convert(compact(mandatory),"extended");
        check(repeated.at("/canonical/clinical/nodes/6/occurrences/min").asInt()==1
                && repeated.at("/canonical/clinical/nodes/6/occurrences/max").isNull(), "mandatory repeated group");
        // Genuine M2 output is accepted without the original Web Template or forward manifest.
        var m2 = Conversions.convert(read("examples/poc/template.json"), "extended", DATE);
        var reversed = convert(compact(m2.path("questionnaire")), "extended");
        check(reversed.at("/report/coverage/structural/projected").asInt() == 4, "bridge-generated form");
        check(!reversed.at("/opt/xml").asText().contains("bridge_demo.v1"), "no original source restoration");
    }

    private static byte[] read(String path) {
        try { return JsonIO.read(Path.of(path)); }
        catch (Exception ex) { throw new AssertionError("missing fixture"); }
    }

    public static void main(String[] args) throws Exception {
        var intake = JsonIO.read(FIXTURES.resolve("inputs/medication-intake.json"));
        var complex = JsonIO.read(FIXTURES.resolve("inputs/intake-constraints.json"));
        fixture(intake, "intake", "extended", 6, 6);
        fixture(complex, "complex", "extended", 5, 12);
        fixture(complex, "strict", "strict", 0, 12);
        tampering(intake);
        boundaries(intake);
        System.out.println("Java reverse integration checks passed: " + checks);
    }
}
