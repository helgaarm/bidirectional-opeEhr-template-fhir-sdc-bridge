package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;

import java.io.IOException;
import java.nio.file.Path;
import java.util.*;
import java.util.function.Consumer;
import java.util.function.Predicate;

import static org.openehr.bridge.Bridge.sha256;
import static org.openehr.bridge.Conversions.compact;

/** Synthetic review assertions exercise byte identity and rule consistency only. */
public final class SemanticBridgeTests {
    private static final String EX = "examples/semantic/";
    private static final String ENTRY = "/templates/0";
    private static final String BIND = ENTRY + "/bindings/0";
    private static final String FIRST = "/decisions/0";
    private static final String QUESTION = "/item/0/item/0";
    private static int checks;

    private record Inputs(byte[] form, byte[] catalog, byte[] map, List<byte[]> templates) {
        ObjectNode discover() { return SemanticBridge.discover(form, catalog, map, templates); }
        ObjectNode review(byte[] decisions, String pin) {
            return SemanticBridge.review(form, catalog, map, templates, decisions, pin);
        }
        ObjectNode checked(byte[] decisions) { return review(decisions, sha256(decisions)); }
        Inputs form(byte[] q) { return new Inputs(q, catalog, map, templates); }
        Inputs catalog(byte[] c) { return new Inputs(form, c, map, templates); }
        Inputs templates(List<byte[]> t) { return new Inputs(form, catalog, map, t); }
        Inputs map(byte[] m) { return new Inputs(form, catalog, m, templates); }
    }

    public static void main(String[] args) throws Exception {
        var base = new Inputs(read("mappings/openehr/reuse-demo-questionnaire.json"), read(EX + "catalog.json"),
                read(EX + "concept-map.json"), List.of(read("examples/poc/template.json")));
        demo(base);
        unaccountedContext(base);
        catalogLimits(base);
        dispositions(base);
        competing(base);
        dataParents(base);
        history();
        System.out.println("Java semantic workflow checks passed: " + checks);
    }

    private static void demo(Inputs input) throws Exception {
        var discovery = input.discover();
        check(discovery.path("status").asText().equals("proposed"), "two proposals");
        check(discovery.get("candidates").size() == 4 && !discovery.has("mapping"), "no automatic export");
        check(discovery.at("/coverage/questions").asInt() == 2
                && discovery.at("/coverage/withCodeAndStructureEvidence").asInt() == 2, "coverage");
        check(!discovery.get("clinicalApproval").asBoolean(true)
                && discovery.at("/coverage/clinicalEquivalence").asText().equals("not-assessed"), "scope");
        check(discovery.at("/catalog/sha256").asText().equals(sha256(input.catalog))
                && discovery.get("conceptMapSha256").asText().equals(sha256(input.map)), "evidence lock");
        var id = discovery.remove("discoveryId");
        check(id.asText().equals(sha256(compact(discovery))), "entire discovery covered");
        for (JsonNode pair : discovery.get("candidates")) {
            var row = (ObjectNode)pair;
            var key = row.remove("candidateId");
            check(key.asText().equals(sha256(compact(row))), "entire pair covered");
            check(pair.get("eligible").asBoolean() == pair.get("blockers").isEmpty(), "refusals");
        }
        byte[] decisions = read(EX + "fixture-review.json");
        var receipt = input.checked(decisions);
        check(receipt.get("status").asText().equals("verified") && !receipt.get("clinicalApproval").asBoolean(true),
                "test verification");
        check(receipt.at("/reuse/matches").size() == 2 && receipt.at("/reuse/candidates").isEmpty(),
                "whole template");
        var expected = read("mappings/openehr/semantic-equipment-test.json");
        check(Arrays.equals(expected, compact(receipt.get("mapping"))), "ordinary deterministic export");
        check(receipt.get("mappingSha256").asText().equals(sha256(expected)), "rule identity");
        check(receipt.get("reviewSha256").asText().equals(sha256(decisions)), "decision identity");
        check(Arrays.equals(compact(receipt), compact(input.checked(decisions))), "byte replay");
        for (var rule : receipt.at("/mapping/rules")) {
            check(rule.at("/approval/evidence").asText().contains(id.asText())
                    && rule.at("/approval/evidence").asText().contains(sha256(decisions)), "lineage");
            check(rule.at("/approval/scope").asText().equals("review-only"), "no clinical approval");
        }
        wrong("UNTRUSTED_REVIEW", () -> input.review(decisions, null));
        wrong("UNTRUSTED_REVIEW", () -> input.review(decisions, sha256(expected)));
        wrong("INVALID_REVIEW", () -> input.checked(compact(SemanticReview.draft(input.discover()))));
        for (var changed : List.of(input.map(null), input.map(compact(JsonIO.parse(input.map))),
                input.catalog(compact(JsonIO.parse(input.catalog))), input.form(compact(JsonIO.parse(input.form)))))
            wrong("STALE_REVIEW", () -> changed.checked(decisions));
        var noMap = input.map(null).discover();
        check(noMap.path("status").asText().equals("unresolved") && noMap.get("conceptMapSha256").isNull(),
                "no relationship");
        check(noMap.at("/coverage/passingIndexChecks").asInt() == 2
                && noMap.at("/coverage/withCodeAndStructureEvidence").asInt() == 0, "separate coverage");
    }

    private static void unaccountedContext(Inputs input) {
        for (var path : List.of("/item/0/prefix", QUESTION + "/prefix", QUESTION + "/code/0/display")) {
            boolean prefix = path.endsWith("prefix");
            var changed = edit(input.form, f -> object(f, path.substring(0, path.lastIndexOf('/')))
                    .put(prefix ? "prefix" : "display", prefix ? "Before cleaning" : "After cleaning"));
            var d = input.form(changed).discover();
            check(d.path("status").asText().equals("unresolved") && d.path("candidates").size() == 4,
                    "retain the complete comparison");
            check(d.at("/coverage/withCompatibleStructure").asInt() == 2
                    && d.at("/coverage/passingIndexChecks").asInt() == 0, "context gate separate from shape");
            check(d.get("candidates").valueStream().anyMatch(c -> c.get("lexicalScore").intValue() == 100
                    && c.at("/terminology/kind").asText().equals("equivalent")
                    && c.at("/blockers/0").asText().equals("UNSUPPORTED_SOURCE_CONTEXT")), "retain score and assertion");
            check(d.get("losses").valueStream().anyMatch(l -> l.path("pointer").asText().equals(path)
                    && l.path("document").asText().equals("questionnaire") && l.path("required").asBoolean()
                    && l.path("code").asText().equals(prefix ? "UNACCOUNTED_ITEM_PREFIX" : "UNACCOUNTED_CODING_DISPLAY")),
                    "identify the source without copying extra text");
            check(SemanticReview.draft(d).get("decisions").isEmpty() && SemanticAdvice.prepare(d).candidates().isEmpty(),
                    "no proposal or optional ranking");
        }
        var matching = edit(input.form, f ->
                object(f, QUESTION + "/code/0").set("display", f.at(QUESTION + "/text")));
        check(input.form(matching).discover().get("status").asText().equals("proposed"),
                "a verbatim display adds no extra wording");
    }

    private static void catalogLimits(Inputs input) {
        var raw = input.catalog;
        wrong("INVALID_CATALOG", () -> input.catalog(edit(raw, r -> r.put("approved", true))).discover());
        wrong("INVALID_REVIEW_DATE", () -> input.catalog(edit(raw, r -> r.put("effectiveFrom","2026-02-29"))).discover());
        wrong("DUPLICATE_CATALOG_PATH", () -> input.catalog(edit(raw, r ->
                array(r, ENTRY + "/bindings").add(r.at(BIND).deepCopy()))).discover());
        wrong("UNKNOWN_CATALOG_PATH", () -> input.catalog(edit(raw, r ->
                object(r, BIND).put("path","/content[other]"))).discover());
        wrong("TEMPLATE_ID_MISMATCH", () -> input.catalog(edit(raw, r ->
                object(r, ENTRY).put("templateId","new"))).discover());
        wrong("TEMPLATE_LOCK_MISMATCH", () -> input.templates(List.of(compact(JsonIO.parse(input.templates.getFirst())))).discover());
        wrong("TEMPLATE_COUNT", () -> input.templates(List.of()).discover());
        wrong("INVALID_CATALOG_CONCEPT", () -> input.catalog(edit(raw, r ->
                object(r, BIND + "/concept").put("version","two versions"))).discover());
        wrong("INVALID_REVIEW_TEXT", () -> input.catalog(edit(raw, r -> object(r, BIND).put("evidence","\u202e"))).discover());
        wrong("SEMANTIC_INPUT_LIMIT", () -> input.form(new byte[262145]).discover());
        wrong("SEMANTIC_INPUT_LIMIT", () -> input.catalog(new byte[JsonIO.MAX_BYTES + 1]).discover());
        for (String url : List.of("https://name@example.org/form", "https://example.org/form?key=value",
                                  "https://example.org/form#other", "file:///example")) {
            wrong("UNSAFE_IDENTIFIER", () -> input.form(edit(input.form, f -> f.put("url", url))).discover());
            wrong("UNSAFE_IDENTIFIER", () -> input.form(edit(input.form, f ->
                    object(f, QUESTION + "/code/0").put("system",url))).discover());
        }
        var c = input.catalog(edit(raw, r -> object(r, BIND).remove("concept"))).discover();
        check(c.get("status").asText().equals("unresolved")
                && c.at("/coverage/withCodeAndStructureEvidence").asInt() == 1, "missing binding visible");
    }

    private static void dispositions(Inputs input) throws Exception {
        byte[] base = read(EX + "fixture-review.json");
        for (String field : List.of("reviewer","reviewedAt","scope","version","discoveryId","id"))
            wrong("INVALID_REVIEW", () -> input.checked(edit(base, r -> r.remove(field))));
        for (String field : List.of("evidence","status","rationale","candidateId"))
            wrong("INVALID_REVIEW", () -> input.checked(edit(base, r -> object(r, FIRST).remove(field))));
        wrong("INVALID_REVIEW", () -> input.checked(edit(base, r -> r.put("scope","clinical"))));
        wrong("INVALID_REVIEW_DATE", () -> input.checked(edit(base, r -> r.put("reviewedAt","2026-11-31"))));
        wrong("INACTIVE_CATALOG", () -> input.checked(edit(base, r -> r.put("reviewedAt","2026-12-17"))));
        wrong("INVALID_REVIEW", () -> input.checked(edit(base, r -> object(r, FIRST).put("evidence","  "))));
        wrong("INVALID_REVIEW_TEXT", () -> input.checked(edit(base, r -> object(r, FIRST).put("evidence"," padded"))));
        wrong("DUPLICATE_DECISION", () -> input.checked(edit(base, r ->
                array(r,"/decisions").add(r.at(FIRST).deepCopy()))));
        wrong("INCOMPLETE_REVIEW", () -> input.checked(edit(base, r -> array(r, "/decisions").remove(0))));
        var blockedId = input.discover().at("/candidates/1/candidateId");
        wrong("INELIGIBLE_OR_UNKNOWN_CANDIDATE", () -> input.checked(edit(base, r ->
                array(r,"/decisions").add(((ObjectNode)r.at(FIRST).deepCopy()).set("candidateId", blockedId)))));
        var rejected = input.checked(edit(base, r -> object(r,FIRST).put("status","rejected")));
        withheld(rejected, "UNRESOLVED_FORM");
        check(rejected.at("/record/decisions/0/status").asText().equals("rejected"), "rejection retained");
    }

    private static void competing(Inputs input) {
        byte[] other = edit(input.templates.getFirst(), root -> root.put("templateId", "another.en.v1"));
        byte[] both = edit(input.catalog, root -> {
            ObjectNode extra = root.at(ENTRY).deepCopy();
            extra.put("templateId","another.en.v1").put("sha256",sha256(other));
            array(root,"/templates").add(extra);
        });
        var library = input.catalog(both).templates(List.of(other,input.templates.getFirst()));
        var d = library.discover();
        check(d.get("status").asText().equals("ambiguous") && d.get("candidates").size() == 8, "ambiguous library");
        check(Arrays.equals(compact(d), compact(library.templates(library.templates.reversed()).discover())),
                "file order never resolves ambiguity");
        wrong("DUPLICATE_TEMPLATE", () -> library.templates(List.of(other,other)).discover());
        wrong("DUPLICATE_TEMPLATE_ID", () -> library.catalog(edit(both, r ->
                object(r, "/templates/1").set("templateId", r.at(ENTRY + "/templateId")))).discover());
        withheld(library.checked(select(d, c -> true)), "COMPETING_APPROVALS");
        withheld(library.checked(select(d, c -> c.at("/target/nodeId").asText().equals("at0002")
                == c.get("templateSha256").asText().equals(sha256(other)))), "MIXED_TEMPLATES");
        var one = library.checked(select(d, c -> c.get("templateSha256").asText().equals(sha256(other))));
        check(one.get("status").asText().equals("verified") && one.get("record").get("decisions").size() == 4
                && one.at("/mapping/target/sha256").asText().equals(sha256(other)), "human discrimination");
    }

    private static void dataParents(Inputs input) {
        // Both leaves fit on their own, but a single EVALUATION.data cannot have two ITEM_TREE identities.
        var path = JsonIO.parse(input.catalog).at(ENTRY + "/bindings/1/path").asText().replace("at0001","at9999");
        byte[] wt = edit(input.templates.getFirst(), t ->
                object(t,"/tree/children/0/children/1").put("aqlPath", path));
        var modified = input.templates(List.of(wt)).catalog(edit(input.catalog, cat -> {
            object(cat,ENTRY).put("sha256",sha256(wt));
            object(cat, ENTRY + "/bindings/1").put("path",path);
        }));
        var result = modified.checked(select(modified.discover(), c -> true));
        withheld(result,"REUSE_SCOPE_CONFLICT");
        check(result.at("/reuse/losses").valueStream().anyMatch(l -> l.path("code").asText().equals("DATA_PARENT_CONFLICT")),
                "one container per parent");
        // Two individually suitable questions may never share one writer.
        byte[] duplicate = edit(input.form, r -> {
            ObjectNode copy = r.at(QUESTION).deepCopy();
            array(r, "/item/0/item").set(1, copy.put("linkId","also-inspected"));
        });
        var collision = input.form(duplicate);
        withheld(collision.checked(select(collision.discover(), c -> true)), "REUSE_SCOPE_CONFLICT");
    }

    private static void history() throws Exception {
        String home = EX + "history/";
        var input = new Inputs(read(home + "questionnaire.json"), read(home + "catalog.json"), null,
                List.of(read(home + "family.json"), read(home + "personal.json")));
        var d = input.discover();
        var personal = d.at("/candidates/0");
        var family = d.at("/candidates/1");
        for (var c : d.path("candidates"))
            check(c.get("lexicalScore").asInt() == 100 && c.get("indexChecksPassed").asBoolean(), "same label and type");
        check(personal.get("eligible").asBoolean() && personal.at("/target/archetypeId").asText().contains("personal")
                && personal.at("/terminology/kind").asText().equals("identity"), "only personal code matches");
        check(!family.get("eligible").asBoolean() && family.at("/target/archetypeId").asText().contains("family"),
                "family context withheld");
        check(SemanticAdvice.prepare(d).candidates().size() == 1, "only eligible features");
        var noCode = input.form(edit(input.form, r -> object(r,QUESTION).remove("code"))).discover();
        check(noCode.at("/coverage/withCompatibleStructure").asInt() == 1
                && noCode.at("/coverage/withCodeAndStructureEvidence").asInt() == 0, "shape without code evidence");
        check(noCode.get("status").asText().equals("unresolved") && SemanticAdvice.prepare(noCode).candidates().isEmpty(),
                "no label-derived clinical meaning");
    }

    private static byte[] select(JsonNode discovery, Predicate<JsonNode> approved) {
        var draft = SemanticReview.draft(discovery).put("id","test").put("version","1.0.0")
                .put("reviewer","fixture").put("reviewedAt","2026-12-18");
        for (var decision : draft.get("decisions")) {
            var pair = discovery.get("candidates").valueStream()
                    .filter(c -> c.get("candidateId").equals(decision.get("candidateId"))).findFirst().orElseThrow();
            ((ObjectNode)decision).put("status", approved.test(pair) ? "approved" : "rejected")
                    .put("rationale","Test only").put("evidence","Synthetic test example");
        }
        return compact(draft);
    }

    private static byte[] read(String file) throws IOException { return JsonIO.read(Path.of(file)); }
    private static ArrayNode array(JsonNode n, String path) { return (ArrayNode)n.at(path); }
    private static ObjectNode object(JsonNode n, String path) { return (ObjectNode)n.at(path); }
    private static byte[] edit(byte[] input, Consumer<ObjectNode> change) {
        ObjectNode doc = (ObjectNode)JsonIO.parse(input);
        change.accept(doc);
        return compact(doc);
    }
    private static void withheld(ObjectNode result, String reason) {
        check(result.path("status").asText().equals("blocked") && !result.has("mapping")
                && !result.has("mappingSha256") && result.at("/blockers/0").asText().equals(reason), reason);
    }
    private static void wrong(String code, Runnable call) {
        try { call.run(); }
        catch (IllegalArgumentException e) { check(code.equals(e.getMessage()), "expected " + code + ", got " + e.getMessage()); return; }
        throw new AssertionError("expected refusal " + code);
    }
    private static void check(boolean ok, String name) {
        if (!ok) throw new AssertionError(name);
        checks++;
    }
}
