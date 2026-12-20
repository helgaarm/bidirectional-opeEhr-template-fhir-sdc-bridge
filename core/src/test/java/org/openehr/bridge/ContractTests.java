package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.concurrent.TimeUnit;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HexFormat;
import java.util.List;
import java.util.Set;
import java.util.function.Consumer;

import static java.nio.charset.StandardCharsets.UTF_8;

/** Run from the repository root. Checks are active without JVM assertion flags. */
public final class ContractTests {
    private static final String DATE = "2024-02-29";
    private static final String SENTINEL = "synthetic-sensitive-marker";
    private static final String UNIT = "/clinical/nodes/5/quantity/units/0";
    private static final List<String> failures = new ArrayList<>();
    private static int checks;

    public static void main(String[] args) throws Exception {
        byte[] registry = JsonIO.read(Path.of("examples/registry/draft.json"));
        byte[] bool = example("boolean");
        byte[] temp = example("temperature");
        byte[] form = example("questionnaire");
        valid("registry", parse(registry));

        inputBoundary();
        mappingTransport();
        localSafety(parse(bool));
        references(parse(temp), parse(form));
        constraints(parse(temp));
        selection(parse(registry));
        reports(bool, temp, form, registry);

        if (!failures.isEmpty()) throw new AssertionError("Failed checks: " + failures);
        System.out.println("Java contract checks passed: " + checks);
    }

    private static void check(boolean ok, String label) {
        checks++;
        if (!ok) failures.add(label);
    }

    private static String hash(byte[] bytes) throws Exception {
        return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(bytes));
    }

    private static ObjectNode parse(byte[] bytes) { return (ObjectNode) JsonIO.parse(bytes); }
    private static byte[] bytes(ObjectNode node) { return node.toString().getBytes(UTF_8); }
    private static ObjectNode obj(JsonNode n, String path) { return (ObjectNode) n.requiredAt(path); }
    private static ArrayNode array(JsonNode n, String path) { return (ArrayNode) n.requiredAt(path); }

    private static void valid(String kind, JsonNode value) {
        var issues = Bridge.validate(kind, value);
        check(issues.isEmpty(), kind + " valid fixture " + issues.stream().map(Bridge.Diagnostic::code).toList());
    }

    private static void invalid(String kind, ObjectNode original, String code, Consumer<ObjectNode> mutation) {
        var input = original.deepCopy();
        mutation.accept(input);
        var issues = Bridge.validate(kind, input);
        check(issues.stream().anyMatch(d -> d.code().equals(code) && !d.path().endsWith(":unavailable")),
                kind + " expected " + code + " at test line " +
                StackWalker.getInstance().walk(s -> s.skip(1).findFirst().orElseThrow().getLineNumber()));
        check(!issues.toString().contains(SENTINEL), "diagnostics exposed input");
    }

    private static void refuses(String code, Runnable operation) {
        try {
            operation.run();
            check(false, "missing refusal " + code);
        } catch (IllegalArgumentException ex) {
            check(code.equals(ex.getMessage()) && ex.getCause() == null, "sanitized refusal " + code);
        }
    }

    private static byte[] example(String name) throws Exception {
        Path dir = Path.of("examples/canonical");
        byte[] bytes = JsonIO.read(dir.resolve(name + ".json"));
        var model = parse(bytes);
        valid("model", model);
        // The schema can check hash syntax. The test independently resolves the bundled evidence.
        byte[] evidence = JsonIO.read(dir.resolve("evidence/" + name + ".json"));
        check(hash(evidence).equals(model.at("/sources/0/sha256").textValue()), name + " evidence digest");
        var source = parse(evidence);
        for (JsonNode pointer : model.findValues("pointer"))
            check(!source.at(pointer.textValue()).isMissingNode(), name + " source pointer");
        return bytes;
    }

    private static void mappingTransport() throws Exception {
        var packet = parse(JsonIO.read(Path.of("examples/workbench-mapping/measurements-package.json")));
        valid("mapping-package", packet);
        invalid("mapping-package", packet, "SCHEMA", p -> p.put("answer", SENTINEL));
        invalid("mapping-package", packet, "PAYLOAD_HASH_MISMATCH", p ->
                obj(p, "/documents/0").put("content", p.at("/documents/0/content").asText() + "\n"));
        invalid("mapping-package", packet, "DOCUMENT_LOCK_MISMATCH", p ->
                obj(p, "/revisionRef").put("sha256", "0".repeat(64)));
        invalid("mapping-package", packet, "DUPLICATE_ID", p -> array(p, "/documents").add(p.at("/documents/0")));
        var revisionDocument = array(packet, "/documents").valueStream()
                .filter(doc -> doc.get("id").equals(packet.at("/revisionRef/id"))).findFirst().orElseThrow();
        var revision = parse(revisionDocument.get("content").textValue().getBytes(UTF_8));
        valid("mapping-revision", revision);
        invalid("mapping-revision", revision, "SCHEMA", r -> obj(r, "/routes/0").put("direction", "both"));
        invalid("mapping-revision", revision, "SCHEMA", r -> obj(r, "/routes/0").put("testEvidenceRefs", SENTINEL));

        // Identical output bytes can belong to distinct event groups, identified by outputId.
        var target = JsonIO.MAPPER.createObjectNode().put("schemaVersion", "1.0.0").put("kind", "workbench-mapping-target");
        var outputs = target.putArray("outputs");
        String content = Files.readString(Path.of("examples/data/measurements/response.json"), UTF_8);
        for (String id : List.of("first", "second"))
            outputs.addObject().put("outputId", id).put("alias", "q").put("format", "response")
                    .put("content", content).put("sha256", hash(content.getBytes(UTF_8)));
        valid("mapping-target", target);
        invalid("mapping-target", target, "DUPLICATE_ID", t -> obj(t, "/outputs/1").put("outputId", "first"));
        invalid("mapping-target", target, "PAYLOAD_HASH_MISMATCH", t -> obj(t, "/outputs/0").put("content", SENTINEL));
    }

    private static void inputBoundary() {
        for (String text : List.of(" ", "{", "[] true", "5.0", "{\"n\":[1e3]}", "{\"a\":1,\"a\":2}",
                "{\"x\":{\"a\":1,\"\\u0061\":2}}", "{\"" + SENTINEL + "\":bad}",
                "[".repeat(49) + "]".repeat(49), "\"" + "x".repeat(65537) + "\"", "9".repeat(129)))
            refuses("invalid-json", () -> JsonIO.parse(text.getBytes(UTF_8)));
        refuses("invalid-json", () -> JsonIO.parse(new byte[]{'"', (byte) 0xff, '"'}));
        refuses("input-limit", () -> JsonIO.parse(new byte[JsonIO.MAX_BYTES + 1]));
        check(JsonIO.parse(("{}".concat(" ".repeat(JsonIO.MAX_BYTES - 2))).getBytes(UTF_8)).isObject(),
                "size limit inclusive");
        check(JsonIO.parse(("[".repeat(48) + "]".repeat(48)).getBytes(UTF_8)).isArray(),
                "depth limit inclusive");
        check(!SchemaChecks.validate("../../" + SENTINEL, JsonIO.MAPPER.createObjectNode())
                .toString().contains(SENTINEL), "schema path redaction");
    }

    private static void localSafety(ObjectNode model) throws Exception {
        Path dir = Files.createTempDirectory("bridge-test-");
        Path schema = dir.resolve("canonical-model.schema.json");
        Path marker = dir.resolve(SENTINEL + ".json");
        String previous = System.getProperty("bridge.schemas");
        try {
            Files.writeString(marker, "{}");
            System.setProperty("bridge.schemas", dir.toString());
            var unavailable = List.of("schema:model:unavailable");
            check(SchemaChecks.validate("model", model).equals(unavailable), "missing local schema blocked");
            // A local URI to a harmless empty schema must not bypass the restricted loader.
            var copy = parse(JsonIO.read(Path.of("schemas/canonical-model.schema.json")));
            copy.put("$ref", marker.toUri().toString());
            Files.write(schema, bytes(copy));
            check(SchemaChecks.validate("model", model).equals(unavailable), "external schema reference blocked");

            for (String text : List.of("{\"" + SENTINEL + "\":bad}", "{\"" + SENTINEL + "\":true}")) {
                Files.writeString(marker, text);
                Process cli = new ProcessBuilder(Path.of(System.getProperty("java.home"),"bin","java").toString(),
                        "-cp",System.getProperty("java.class.path"),Main.class.getName(),
                        "validate","model",marker.toString()).redirectErrorStream(true).start();
                if (!cli.waitFor(15, TimeUnit.SECONDS)) {
                    cli.destroyForcibly();
                    throw new AssertionError("CLI timeout");
                }
                String log = new String(cli.getInputStream().readAllBytes(), UTF_8);
                check(cli.exitValue() == 2 && !log.isBlank() && !log.contains(SENTINEL)
                        && !log.contains(dir.toString()), "CLI redaction and refusal");
            }
        } finally {
            if (previous == null) System.clearProperty("bridge.schemas");
            else System.setProperty("bridge.schemas", previous);
            Files.deleteIfExists(schema);
            Files.deleteIfExists(marker);
            Files.deleteIfExists(dir);
        }
    }

    private static void references(ObjectNode temp, ObjectNode form) {
        invalid("model", temp, "SCHEMA", n -> n.put(SENTINEL, SENTINEL));
        invalid("model", temp, "SCHEMA", n -> n.put("schemaVersion", "2.0.0"));
        invalid("model", temp, "SCHEMA", n -> obj(n,"/sources/0").put("sha256", "x".repeat(64)));
        invalid("model", temp, "UNKNOWN_SOURCE", n ->
                obj(n,"/context/0/sourceRefs/0").put("sourceId", "absent"));
        invalid("model", temp, "PAYLOAD_HASH_MISMATCH", n -> obj(n,"/constructs/0").put("payload", SENTINEL));
        invalid("model", temp, "DUPLICATE_ID", n -> obj(n,"/clinical/nodes/1").put("id", "measurement"));
        invalid("model", temp, "AMBIGUOUS_ID", n -> obj(n,"/form/items/1").put("id", "measurement"));
        invalid("model", temp, "CYCLE", n -> obj(n,"/clinical/nodes/0").put("parentId", "event"));
        invalid("model", temp, "CYCLE", n -> obj(n,"/clinical/nodes/1").put("specializesId", "history"));
        invalid("model", temp, "CYCLE", n -> obj(n,"/form/items/0").put("parentId", "temperature"));
        invalid("model", temp, "DANGLING_REFERENCE", n -> obj(n,"/clinical/nodes/2").put("parentId", "missing"));
        invalid("model", temp, "DANGLING_REFERENCE", n -> obj(n,"/clinical/nodes/2").putArray("slotIds").add("missing"));
        invalid("model", temp, "DANGLING_REFERENCE", n -> obj(n,"/context/0").put("nodeId", "missing"));
        invalid("model", temp, "DANGLING_REFERENCE", n -> obj(n,"/bindings/0").put("direction", "reverse"));
        invalid("model", temp, "DANGLING_REFERENCE", n -> array(n,"/constructs").removeAll());
        invalid("model", form, "DANGLING_REFERENCE", n -> array(n,"/expressions").removeAll());
        invalid("model", form, "SCHEMA", n -> obj(n,"/expressions/0").put("executable", true));
        invalid("model", form, "DUPLICATE_LINK_ID", n -> obj(n,"/form/items/1").put("linkId","current"));
        invalid("model", form, "DUPLICATE_ORDER", n -> obj(n,"/form/items/1").put("order",0));
        invalid("model", form, "DUPLICATE_ORDER", n -> obj(n,"/form/items/1").put("order",0.0));
        invalid("model", form, "INVALID_UNICODE", n -> obj(n,"/metadata/title/0").put("text", "\ud800"));
        invalid("model", form, "EMPTY_MODEL", n -> array(n,"/form/items").removeAll());
        invalid("model", form, "DISPLAY_PARENT", n -> {
            obj(n,"/form/items/0").put("kind","display").remove("answerType");
            obj(n,"/form/items/1").put("parentId","current");
        });

        var chain = form.deepCopy();
        var first = obj(chain,"/expressions/0");
        array(chain,"/expressions").add(first.deepCopy().put("id","dependency"));
        first.putArray("dependsOn").add("dependency");
        valid("model", chain);
        invalid("model", chain, "EXPRESSION_CYCLE", n ->
                obj(n,"/expressions/1").putArray("dependsOn").add("show-prior"));
    }

    private static void constraints(ObjectNode temp) {
        invalid("model", temp, "INVERTED_BOUNDS", n -> obj(n,"/clinical/nodes/2/occurrences").put("max",1));
        invalid("model", temp, "INVERTED_BOUNDS", n -> obj(n,"/clinical/nodes/2/occurrences").put("min",5.0));
        invalid("model", temp, "INVERTED_BOUNDS", n -> obj(n,UNIT + "/precision").put("max",1));
        invalid("model", temp, "SCHEMA", n -> obj(n,"/clinical/nodes/2/occurrences").put("max",-1));
        invalid("model", temp, "DUPLICATE_SYMBOL", n -> obj(n,UNIT).put("symbol","[degF]"));
        invalid("model", temp, "DUPLICATE_LANGUAGE", n -> obj(n,"/form/items/0/labels/1").put("language","en"));
        invalid("model", temp, "INVALID_DATE", n -> obj(n,"/metadata").put("created","2023-02-29"));
        invalid("model", temp, "INVALID_DATE", n -> obj(n,"/metadata").put("created","0000-01-01"));
        invalid("model", temp, "SCHEMA", n -> obj(n,UNIT + "/range/min").put("value",10.0));
        invalid("model", temp, "SCHEMA", n -> obj(n,UNIT + "/range/min").put("value","1e1"));
        invalid("model", temp, "EMPTY_RANGE", n -> obj(n,UNIT + "/range/min").put("value","45.0"));

        var exact = temp.deepCopy();
        obj(exact,"/metadata").put("created",DATE);
        String prefix = "9".repeat(100) + ".";
        obj(exact,UNIT + "/range/min").put("value",prefix + "00");
        obj(exact,UNIT + "/range/max").put("value",prefix + "01");
        valid("model", exact);
        check(parse(bytes(exact)).at(UNIT + "/range/min/value").textValue().equals(prefix + "00"),
                "preserve decimal scale");
        invalid("model", exact, "EMPTY_RANGE", n -> obj(n,UNIT + "/range/min").put("value",prefix + "02"));
        obj(exact,UNIT + "/range/max").put("value",prefix + "0").put("inclusive",true);
        valid("model", exact);
    }

    // In-memory selector experiment only. The checked-in registry stays draft.
    private static void testApproval(ObjectNode approval) {
        approval.put("status","approved").put("reviewer","Fictional reviewer for unit tests")
                .put("reviewedAt",DATE).put("rationale","Synthetic selection exercise only")
                .putArray("evidence").add("urn:example:test-only");
    }

    private static void selection(ObjectNode draft) {
        var exact = new Bridge.Selector("forward","DV_BOOLEAN","boolean","value");
        check(Bridge.selectRule(draft, exact, Set.of()).status().equals("no-approved-rule"), "draft ignored");
        invalid("registry", draft, "SCHEMA", n -> obj(n,"/rules/0/approval").put("status","approved"));
        invalid("registry", draft, "DUPLICATE_ID", n -> array(n,"/rules").add(n.at("/rules/0").deepCopy()));

        var active = draft.deepCopy();
        var approved = obj(active,"/rules/0").deepCopy().put("id","test-only");
        testApproval(obj(approved,"/approval"));
        approved.putArray("preconditions").add("test-z").add("test-a");
        var rules = array(active,"/rules");
        rules.add(approved);
        valid("registry", active);
        invalid("registry", active, "INVALID_DATE", n -> obj(n,"/rules/1/approval").put("reviewedAt","2025-04-31"));
        var all = Set.of("test-a", "test-z");
        check(Bridge.selectRule(active, exact, Set.of()).equals(
                new Bridge.Selection("preconditions-unverified","test-only", List.of("test-a","test-z"))),
                "missing preconditions sorted");
        check(Bridge.selectRule(active, exact, Set.of("test-a", "test-Z")).unmetPreconditions()
                .equals(List.of("test-z")), "precondition equality");
        for (var near : List.of(new Bridge.Selector("reverse","DV_BOOLEAN","boolean","value"),
                new Bridge.Selector("forward","dv_boolean","boolean","value"),
                new Bridge.Selector("forward","DV_BOOLEAN","string","value"),
                new Bridge.Selector("forward","DV_BOOLEAN","boolean","unit"))) {
            check(Bridge.selectRule(active, near, all).status().equals("no-approved-rule"), "selector exact match");
        }

        for (int order = 0; order < 2; order++) {
            check(Bridge.selectRule(active, exact, all).equals(
                    new Bridge.Selection("selected", "test-only", List.of())), "selection independent of order");
            rules.add(rules.remove(0));
        }
        for (String classification : List.of("metadata","approximate","human","external","unsupported")) {
            var restricted = active.deepCopy();
            obj(restricted,"/rules/1").put("classification",classification);
            String expected = classification.equals("metadata") ? "preservation-only" : "review-required";
            check(Bridge.selectRule(restricted, exact, all).status().equals(expected),
                    "non-authorizing rule " + classification);
        }
        var conflict = approved.deepCopy().put("id","test-conflict");
        conflict.putArray("preconditions").add("other-condition");
        rules.add(conflict);
        for (int order = 0; order < 2; order++) {
            check(Bridge.validate("registry",active).stream().anyMatch(d -> d.code().equals("RULE_CONFLICT")),
                    "ambiguous writers");
            check(Bridge.selectRule(active, exact, all).status().equals("invalid-registry"),
                    "conflict independent of preconditions or order");
            rules.insert(0, rules.remove(2));
        }
    }

    private static void reports(byte[] bool, byte[] temp, byte[] form, byte[] registry) throws Exception {
        var strict = Bridge.assess(bool, registry, "forward", "strict", DATE);
        valid("report", strict);
        check(Arrays.equals(bytes(strict), bytes(Bridge.assess(bool,registry,"forward","strict",DATE))),
                "repeatable assessment bytes");
        check(strict.path("modelSha256").asText().equals(hash(bool)), "raw model digest");
        check(strict.path("registrySha256").asText().equals(hash(registry)), "raw registry digest");
        check(strict.path("targetStandardVersion").asText().equals("4.0.1"), "forward version");
        check(strict.at("/ledger/0/sourceId").asText().equals("checked"), "clinical source for forward");
        check(strict.path("status").asText().equals("blocked"), "required unmapped properties block strict");

        byte[] changed = Arrays.copyOf(bool, bool.length + 1);
        changed[changed.length-1] = ' ';
        var other = Bridge.assess(changed,registry,"forward","strict",DATE);
        check(other.path("modelSha256").asText().equals(hash(changed)) &&
                !other.path("conversionId").equals(strict.path("conversionId")), "model byte sensitivity");
        byte[] padded = Arrays.copyOf(registry, registry.length + 1);
        padded[padded.length-1] = '\n';
        refuses("registry-lock-mismatch", () -> Bridge.assess(bool,padded,"forward","strict",DATE));
        var badBinding = parse(bool);
        obj(badBinding,"/bindings/0").put("ruleId","absent");
        refuses("binding-rule-mismatch", () -> Bridge.assess(bytes(badBinding),registry,"forward","strict",DATE));
        var sourceType = parse(bool);
        obj(sourceType,"/clinical/nodes/0").put("rmClass","DV_TEXT");
        refuses("binding-source-type", () -> Bridge.assess(bytes(sourceType),registry,"forward","strict",DATE));
        var targetType = parse(bool);
        obj(targetType,"/form/items/0").put("answerType","string");
        refuses("binding-target-type", () -> Bridge.assess(bytes(targetType),registry,"forward","strict",DATE));
        var fakeApproval = parse(bool);
        testApproval(obj(fakeApproval,"/bindings/0/approval"));
        refuses("unapproved-rule", () -> Bridge.assess(bytes(fakeApproval),registry,"forward","strict",DATE));
        invalid("model", fakeApproval, "APPROVED_BINDING_WITHOUT_RULE", n -> obj(n,"/bindings/0").remove("ruleId"));
        refuses("unsupported-option", () -> Bridge.assess(bool,registry,"guess","strict",DATE));
        refuses("invalid-date", () -> Bridge.assess(bool,registry,"forward","strict","2025-02-29"));

        // Fail before generating a report longer than the ledger schema allows.
        var large = parse(bool);
        var prototype = obj(large,"/clinical/nodes/0");
        var nodes = array(large,"/clinical/nodes");
        for (int i = 1; i <= 4096 / prototype.size(); i++)
            nodes.add(prototype.deepCopy().put("id","test-node-" + i));
        refuses("assessment-capacity", () -> Bridge.assess(bytes(large),registry,"forward","strict",DATE));

        refuses("source-direction-empty", () -> Bridge.assess(form,registry,"forward","strict",DATE));
        var reverse = Bridge.assess(form,registry,"reverse","strict",DATE);
        check(reverse.path("targetStandardVersion").asText().equals("1.1.0"), "reverse version");
        check(reverse.at("/ledger/0/sourceId").asText().equals("current"), "form source for reverse");
        check(reverse.path("status").asText().equals("blocked"), "required expression blocks strict mode");
        check(!reverse.toString().contains("%resource"), "inert expression redaction");

        // Isolate the modifier from other required items and keep the payload unchanged.
        var optional = parse(temp);
        array(optional,"/context").removeAll();
        obj(optional,"/form/items/1").put("required",false);
        var construct = obj(optional,"/constructs/0").put("required",false);
        check(Bridge.assess(bytes(optional),registry,"reverse","strict",DATE).path("status").asText().equals("review"),
                "optional non-modifier alone does not block");
        construct.put("modifier",true);
        check(hash(construct.path("payload").textValue().getBytes(UTF_8)).equals(construct.path("sha256").asText()),
                "modifier payload digest intact");
        var modified = Bridge.assess(bytes(optional),registry,"reverse","strict",DATE);
        check(modified.path("status").asText().equals("blocked"), "untranslated modifier blocks strict mode");
        check(modified.path("ledger").findParents("sourceId").stream().anyMatch(row ->
                row.path("sourceId").equals(construct.path("id")) && row.path("required").asBoolean()),
                "optional modifier is required in the ledger");

        for (String mode : List.of("strict","extended","semantic","reconstruction")) {
            var report = Bridge.assess(temp,registry,"forward",mode,DATE);
            valid("report",report);
            int total = report.path("ledger").size();
            check(total > 0 && total == report.path("losses").size(), "all unmapped properties accounted for");
            check(report.path("status").asText().equals(mode.equals("strict") ? "blocked" : "review"),
                    "assessment cannot approve conversion");
            check(report.at("/validation/0/status").asText().equals("not-run"), "no target validation");
            for (String name : List.of("structural","semantic")) {
                var coverage = report.at("/coverage/" + name);
                check(coverage.path("total").asInt() == total && coverage.path("covered").asInt(-1) == 0,
                        "coverage independent of mode");
            }
            check(report.at("/coverage/semantic/status").asText().equals("not-assessed"), "no clinical claim");
            check(report.path("losses").findValuesAsText("code").contains("PRESERVED_ONLY"),
                    "preservation disclosed");
            check(!report.toString().contains("preserveTrailingZeroes"), "no construct payload in report");
        }
        invalid("report", strict, "COVERAGE_DENOMINATOR", n -> obj(n,"/coverage/structural").put("total",0));
        invalid("report", strict, "COVERAGE_COUNT", n -> obj(n,"/coverage/structural").put("covered",1));
        invalid("report", strict, "DUPLICATE_LEDGER_ENTRY", n -> array(n,"/ledger").add(n.at("/ledger/0").deepCopy()));
        invalid("report", strict, "SCHEMA", n -> n.put("status","accepted"));
        invalid("report", Bridge.assess(bool,registry,"forward","extended",DATE),
                "TARGET_VALIDATION_UNAVAILABLE", n -> n.put("status","accepted"));
        invalid("report", strict, "STRICT_LOSS_NOT_BLOCKED", n -> n.put("status","review"));
        invalid("report", strict, "UNREPORTED_LOSS", n -> {
            n.put("status","review");
            array(n,"/losses").removeAll();
        });
        invalid("report", strict, "MANDATORY_LOSS_NOT_ERROR", n -> {
            for (var loss : array(n,"/losses")) ((ObjectNode) loss).put("severity","warning");
        });
        invalid("report", strict, "UNKNOWN_LOSS_SOURCE", n ->
                obj(n,"/losses/0").put("sourceId","missing-source"));
        invalid("report", strict, "TARGET_VALIDATION_UNAVAILABLE", n -> {
            obj(n,"/ledger/0").put("structural",true).putArray("targetIds").add("equipment-check");
            obj(n,"/coverage/structural").put("covered",1);
        });
        invalid("report", strict, "VALIDATION_SCOPE_UNAVAILABLE", n ->
                obj(n,"/validation/0").put("status","passed").putArray("evidence").add("unverified"));
        invalid("report", strict, "CLINICAL_VERIFICATION_UNAVAILABLE", n -> {
            var row = obj(n,"/ledger/0");
            row.put("semantic",true).put("classification","exact").put("ruleId","test-only");
            row.putArray("targetIds").add("equipment-check");
            row.putArray("evidence").add("test assertion");
            obj(n,"/coverage/semantic").put("covered",1).put("status","assessed")
                    .putArray("evidence").add("test assertion");
        });
        invalid("report", strict, "CLINICAL_VERIFICATION_UNAVAILABLE", n ->
                obj(n,"/coverage/semantic").put("status","assessed").putArray("evidence").add("unverified"));
        invalid("report", strict, "DIMENSION_NOT_IMPLEMENTED", n -> n.put("reconstruction","verified"));
    }
}
