package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.*;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.time.LocalDate;
import java.util.*;

/** Canonical contract checks and mapping selection. Does not convert clinical models. */
public final class Bridge {
    private Bridge() {}
    public record Diagnostic(String code, String path) {}
    public record Selector(String direction, String sourceType, String targetType, String property) {}
    public record Selection(String status, String ruleId, List<String> unmetPreconditions) {}
    private static final JsonNodeFactory F = JsonNodeFactory.instance;

    public static List<Diagnostic> validate(String kind, JsonNode input) {
        List<Diagnostic> errors = new ArrayList<>();
        for (String error : SchemaChecks.validate(kind, input)) errors.add(new Diagnostic("SCHEMA", error));
        if (!errors.isEmpty()) return List.copyOf(errors);
        inspect(input, "", errors, "authoring".equals(kind) && ClinicalRules.applies(input));
        switch (kind) {
            case "model" -> modelChecks(input, errors);
            case "authoring" -> AuthoringGraph.check(input, errors);
            case "clinical-sample" -> errors.add(new Diagnostic("CLINICAL_DEFINITION_REQUIRED", ""));
            case "scoped-manifest", "absence-manifest", "absence-context", "absence-execution" ->
                    errors.add(new Diagnostic("NATIVE_ARTIFACT_REQUIRED", ""));
            case "mapping-package" -> {
                var docs = indexed(input.path("documents"), "/documents", errors);
                mappingDigests(input.path("documents"), "/documents", errors);
                mappingReference(input.path("revisionRef"), docs, "/revisionRef", errors);
                int i = 0;
                for (var lock : input.path("evidenceRefs"))
                    mappingReference(lock, docs, "/evidenceRefs/" + i++, errors);
            }
            case "mapping-target" -> mappingDigests(input.path("outputs"), "/outputs", errors);
            case "mapping-result" -> {
                if (input.has("plan")) add(errors,
                        !sha256(s(input, "plan").getBytes(StandardCharsets.UTF_8)).equals(s(input.path("planLock"), "sha256")),
                        "PLAN_HASH_MISMATCH", "/planLock");
            }
            // Standalone transport checks never admit a route. MappingWorkbench resolves
            // the whole graph and reproduces each plan with its package before execution.
            case "mapping-revision", "mapping-evidence", "mapping-plan", "mapping-request" -> {}
            case "registry" -> registryChecks(input, errors);
            case "report" -> reportChecks(input, errors);
            default -> throw new IllegalArgumentException("unknown-kind");
        }
        return List.copyOf(errors);
    }

    private static void mappingDigests(JsonNode documents, String path, List<Diagnostic> errors) {
        Set<String> outputs = new HashSet<>();
        int i = 0;
        for (JsonNode doc : documents) {
            String location = path + "/" + i++;
            if (doc.has("outputId")) add(errors, !outputs.add(s(doc, "outputId")), "DUPLICATE_ID", location);
            add(errors, !sha256(s(doc, "content").getBytes(StandardCharsets.UTF_8)).equals(s(doc, "sha256")),
                    "PAYLOAD_HASH_MISMATCH", location + "/sha256");
        }
    }

    private static void mappingReference(JsonNode lock, Map<String, JsonNode> docs, String path, List<Diagnostic> errors) {
        var doc = docs.get(s(lock, "id"));
        add(errors, doc == null || !s(doc, "sha256").equals(s(lock, "sha256")), "DOCUMENT_LOCK_MISMATCH", path);
    }

    private static void add(List<Diagnostic> errors, boolean invalid, String code, String path) {
        if (invalid) errors.add(new Diagnostic(code, path));
    }
    private static String s(JsonNode n, String field) { return n.path(field).asText(); }
    private static String pointer(String key) { return key.replace("~", "~0").replace("/", "~1"); }
    private static Set<String> strings(JsonNode array) {
        Set<String> result = new LinkedHashSet<>();
        array.forEach(x -> result.add(x.asText()));
        return result;
    }
    private static Map<String, JsonNode> indexed(JsonNode array, String path, List<Diagnostic> errors) {
        Map<String,JsonNode> result = new LinkedHashMap<>(); int i = 0;
        for (JsonNode n : array) {
            add(errors, result.put(s(n,"id"), n) != null, "DUPLICATE_ID", path + "/" + i + "/id"); i++;
        }
        return result;
    }
    private static void inspect(JsonNode n, String path, List<Diagnostic> errors, boolean codedUnits) {
        if(n.isTextual())add(errors,!StandardCharsets.UTF_8.newEncoder().canEncode(n.textValue()),"INVALID_UNICODE",path);
        if (n.isObject()) {
            if (n.has("min") && n.has("max") && n.get("min").isNumber() && n.get("max").isNumber())
                add(errors, n.get("min").decimalValue().compareTo(n.get("max").decimalValue())>0, "INVERTED_BOUNDS", path);
            if (n.has("min") && n.has("max") && n.get("min").isObject() && n.get("max").isObject() && n.get("min").has("value")) {
                int cmp = new BigDecimal(s(n.get("min"), "value")).compareTo(new BigDecimal(s(n.get("max"), "value")));
                add(errors, cmp > 0 || cmp == 0 && (!n.get("min").path("inclusive").asBoolean() || !n.get("max").path("inclusive").asBoolean()), "EMPTY_RANGE", path);
            }
            if (n.has("reviewedAt")) checkDate(s(n,"reviewedAt"), path + "/reviewedAt", errors);
            if (n.has("date")) checkDate(s(n,"date"), path + "/date", errors);
            if (n.has("created")) checkDate(s(n,"created"), path + "/created", errors);
            for (String field : List.of("units", "labels", "help", "instructions", "title", "description")) {
                if (codedUnits && field.equals("units")) continue; // ClinicalMeasure checks the versioned identity.
                if (n.path(field).isArray()) {
                    Set<String> seen = new HashSet<>(); int i = 0;
                    String key = field.equals("units") ? "symbol" : "language";
                    for (JsonNode item : n.get(field)) {
                        if (item.has(key)) add(errors, !seen.add(s(item,key)), "DUPLICATE_" + key.toUpperCase(Locale.ROOT), path + "/" + field + "/" + i); i++;
                    }
                }
            }
            n.properties().forEach(e -> inspect(e.getValue(),path + "/" + pointer(e.getKey()),errors,codedUnits));
        } else if (n.isArray()) {
            for (int i = 0; i < n.size(); i++) inspect(n.get(i),path + "/" + i,errors,codedUnits);
        }
    }
    private static void checkDate(String value, String path, List<Diagnostic> errors) {
        try { if (LocalDate.parse(value).getYear() < 1) throw new IllegalArgumentException(); }
        catch (Exception e) { errors.add(new Diagnostic("INVALID_DATE", path)); }
    }
    private static void references(JsonNode array, Map<String,JsonNode> targets, String path, List<Diagnostic> errors) {
        int i = 0; for (JsonNode n : array) { add(errors,!targets.containsKey(n.asText()),"DANGLING_REFERENCE",path + "/" + i); i++; }
    }
    private static void graph(Map<String,JsonNode> nodes, String edge, String path, List<Diagnostic> errors) {
        for (String id : nodes.keySet()) {
            Set<String> seen = new HashSet<>(); String current = id;
            while (nodes.containsKey(current) && nodes.get(current).has(edge)) {
                if (!seen.add(current)) { errors.add(new Diagnostic("CYCLE",path)); break; }
                current = s(nodes.get(current),edge);
                if (!nodes.containsKey(current)) { errors.add(new Diagnostic("DANGLING_REFERENCE",path)); break; }
            }
        }
    }
    private static void expressionCycles(Map<String,JsonNode> nodes,List<Diagnostic> errors) {
        Map<String,Integer> pending=new HashMap<>();Map<String,List<String>> dependents=new HashMap<>();
        for(var entry:nodes.entrySet()) {
            int count=0;
            for(JsonNode dep:entry.getValue().path("dependsOn")) if(nodes.containsKey(dep.asText())) {
                count++;dependents.computeIfAbsent(dep.asText(),k->new ArrayList<>()).add(entry.getKey());
            }
            pending.put(entry.getKey(),count);
        }
        Deque<String> ready=new ArrayDeque<>();pending.forEach((id,n)->{if(n==0)ready.add(id);});int visited=0;
        while(!ready.isEmpty()) {String id=ready.remove();visited++;for(String next:dependents.getOrDefault(id,List.of()))if(pending.compute(next,(k,n)->n-1)==0)ready.add(next);}
        add(errors,visited!=nodes.size(),"EXPRESSION_CYCLE","/expressions");
    }
    private static void sourceReferences(JsonNode node, Set<String> sources, String path, List<Diagnostic> errors) {
        if (node.isObject()) {
            if (node.has("sourceId") && node.has("pointer")) add(errors,!sources.contains(s(node,"sourceId")),"UNKNOWN_SOURCE",path + "/sourceId");
            node.properties().forEach(e -> sourceReferences(e.getValue(),sources,path + "/" + pointer(e.getKey()),errors));
        } else if (node.isArray()) for (int i=0;i<node.size();i++) sourceReferences(node.get(i),sources,path + "/" + i,errors);
    }
    private static void modelChecks(JsonNode m, List<Diagnostic> errors) {
        Map<String,JsonNode> sources = indexed(m.path("sources"),"/sources",errors);
        indexed(m.path("dependencies"),"/dependencies",errors);
        var clinical = indexed(m.path("clinical").path("nodes"),"/clinical/nodes",errors);
        var form = indexed(m.path("form").path("items"),"/form/items",errors);
        var expressions = indexed(m.path("expressions"),"/expressions",errors);
        var constructs = indexed(m.path("constructs"),"/constructs",errors);
        var bindings = indexed(m.path("bindings"),"/bindings",errors);
        var context = indexed(m.path("context"),"/context",errors);
        Set<String> global = new HashSet<>();
        for (var map : List.of(clinical,form,expressions,constructs,bindings,context))
            for (String id : map.keySet()) add(errors,!global.add(id),"AMBIGUOUS_ID","");
        add(errors,clinical.isEmpty() && form.isEmpty(),"EMPTY_MODEL","");
        graph(clinical,"parentId","/clinical/nodes",errors); graph(clinical,"specializesId","/clinical/nodes",errors);
        graph(form,"parentId","/form/items",errors);
        Set<String> links = new HashSet<>(), orders = new HashSet<>();
        int index=0;
        for (JsonNode item : form.values()) {
            String path="/form/items/" + index++;
            add(errors,!links.add(s(item,"linkId")),"DUPLICATE_LINK_ID",path);
            add(errors,!orders.add(s(item,"parentId") + "\u0000" + item.path("order").asInt()),"DUPLICATE_ORDER",path);
            JsonNode parent=form.get(s(item,"parentId"));
            add(errors,parent != null && s(parent,"kind").equals("display"),"DISPLAY_PARENT",path);
        }
        for (var map : List.of(clinical,form,context,expressions,bindings)) {
            for (JsonNode item : map.values()) {
                references(item.path("constructIds"),constructs,"/constructIds",errors);
                references(item.path("expressionIds"),expressions,"/expressionIds",errors);
            }
        }
        for (JsonNode node : clinical.values()) references(node.path("slotIds"),clinical,"/clinical/slotIds",errors);
        for (JsonNode n : context.values()) if(n.has("nodeId")) add(errors,!clinical.containsKey(s(n,"nodeId")),"DANGLING_REFERENCE","/context/nodeId");
        for (JsonNode b : bindings.values()) {
            boolean forward=s(b,"direction").equals("forward");
            references(b.path("sourceRefs"),forward?clinical:form,"/bindings/sourceRefs",errors);
            references(b.path("targetRefs"),forward?form:clinical,"/bindings/targetRefs",errors);
            add(errors,s(b.path("approval"),"status").equals("approved") && !b.has("ruleId"),"APPROVED_BINDING_WITHOUT_RULE","/bindings");
        }
        for (JsonNode expression : expressions.values()) references(expression.path("dependsOn"),expressions,"/expressions/dependsOn",errors);
        expressionCycles(expressions,errors);
        for(JsonNode construct:constructs.values()) add(errors,!sha256(s(construct,"payload").getBytes(StandardCharsets.UTF_8)).equals(s(construct,"sha256")),"PAYLOAD_HASH_MISMATCH","/constructs");
        sourceReferences(m,sources.keySet(),"",errors);
    }
    private static boolean supports(JsonNode node,String type) {
        return node!=null && (s(node,"rmClass").equals(type) || s(node,"answerType").equals(type) || s(node,"kind").equals(type) || strings(node.path("typeAlternatives")).contains(type));
    }
    private static String selector(JsonNode r) { return String.join("\u0000",s(r,"direction"),s(r,"sourceType"),s(r,"targetType"),s(r,"property")); }
    private static void registryChecks(JsonNode registry, List<Diagnostic> errors) {
        indexed(registry.path("rules"),"/rules",errors);
        Set<String> active=new HashSet<>(); int i=0;
        for(JsonNode r:registry.path("rules")) {
            if(s(r.path("approval"),"status").equals("approved")) add(errors,!active.add(selector(r)),"RULE_CONFLICT","/rules/"+i);
            i++;
        }
    }
    public static Selection selectRule(JsonNode registry, Selector request, Set<String> verifiedPreconditions) {
        if(!validate("registry",registry).isEmpty()) return new Selection("invalid-registry",null,List.of());
        String wanted=String.join("\u0000",request.direction(),request.sourceType(),request.targetType(),request.property());
        for(JsonNode r:registry.path("rules")) {
            if(selector(r).equals(wanted) && s(r.path("approval"),"status").equals("approved")) {
                List<String> missing=new ArrayList<>(strings(r.path("preconditions"))); missing.removeAll(verifiedPreconditions); Collections.sort(missing);
                if(!missing.isEmpty())return new Selection("preconditions-unverified",s(r,"id"),List.copyOf(missing));
                String classification=s(r,"classification");
                String status=Set.of("exact","conditional","structural").contains(classification)?"selected":classification.equals("metadata")?"preservation-only":"review-required";
                return new Selection(status,s(r,"id"),List.of());
            }
        }
        return new Selection("no-approved-rule",null,List.of());
    }
    private static void reportChecks(JsonNode report,List<Diagnostic> errors) {
        int structural=0,semantic=0; Set<String> keys=new HashSet<>();
        for(JsonNode row:report.path("ledger")) {
            add(errors,!keys.add(s(row,"sourceId")+"\u0000"+s(row,"property")),"DUPLICATE_LEDGER_ENTRY","/ledger");
            if(row.path("structural").asBoolean()) structural++;
            if(row.path("semantic").asBoolean()) semantic++;
        }
        Set<String> lossKeys=new HashSet<>(),errorKeys=new HashSet<>();
        for(JsonNode loss:report.path("losses")) {
            String key=s(loss,"sourceId")+"\u0000"+s(loss,"property");
            add(errors,!keys.contains(key),"UNKNOWN_LOSS_SOURCE","/losses");lossKeys.add(key);
            if(s(loss,"severity").equals("error"))errorKeys.add(key);
        }
        for(JsonNode row:report.path("ledger")) {
            String key=s(row,"sourceId")+"\u0000"+s(row,"property");
            add(errors,!row.path("structural").asBoolean() && !lossKeys.contains(key),"UNREPORTED_LOSS","/ledger");
            add(errors,s(report,"mode").equals("strict") && row.path("required").asBoolean() && !row.path("structural").asBoolean() && !errorKeys.contains(key),"MANDATORY_LOSS_NOT_ERROR","/ledger");
        }
        var coverage=report.path("coverage");
        add(errors,coverage.path("structural").path("total").asInt()!=report.path("ledger").size() || coverage.path("semantic").path("total").asInt()!=report.path("ledger").size(),"COVERAGE_DENOMINATOR","/coverage");
        add(errors,coverage.path("structural").path("covered").asInt()!=structural || coverage.path("semantic").path("covered").asInt()!=semantic,"COVERAGE_COUNT","/coverage");
        add(errors,structural>0,"TARGET_VALIDATION_UNAVAILABLE","/coverage/structural");
        boolean errorLoss=false;for(JsonNode loss:report.path("losses"))errorLoss|=s(loss,"severity").equals("error");
        add(errors,s(report,"mode").equals("strict") && errorLoss && !s(report,"status").equals("blocked"),"STRICT_LOSS_NOT_BLOCKED","/status");
        for(JsonNode validation:report.path("validation"))add(errors,s(validation,"status").equals("passed") && !s(validation,"scope").equals("canonical-shape"),"VALIDATION_SCOPE_UNAVAILABLE","/validation");
        // M1 has no trusted clinical evidence verifier or conversion target validation.
        add(errors,semantic>0 || s(coverage.path("semantic"),"status").equals("assessed"),"CLINICAL_VERIFICATION_UNAVAILABLE","/coverage/semantic");
        add(errors,s(report,"status").equals("accepted"),"TARGET_VALIDATION_UNAVAILABLE","/status");
        for(String dimension:List.of("behaviour","presentation","reconstruction"))
            add(errors,report.has(dimension) && !s(report,dimension).equals("not-assessed"),"DIMENSION_NOT_IMPLEMENTED","/"+dimension);
    }
    /** Deterministic M1 planning assessment, not a conversion or clinical approval. */
    public static ObjectNode assess(byte[] modelBytes,byte[] registryBytes,String direction,String mode,String date) {
        JsonNode model=JsonIO.parse(modelBytes),registry=JsonIO.parse(registryBytes);
        String modelHash=sha256(modelBytes),registryHash=sha256(registryBytes);
        if(!validate("model",model).isEmpty() || !validate("registry",registry).isEmpty()) throw new IllegalArgumentException("invalid-contract");
        if(!Set.of("forward","reverse").contains(direction) || !Set.of("strict","extended","semantic","reconstruction").contains(mode)) throw new IllegalArgumentException("unsupported-option");
        List<Diagnostic> dates=new ArrayList<>();checkDate(date,"/date",dates);if(!dates.isEmpty())throw new IllegalArgumentException("invalid-date");
        if(model.has("registry") && (!s(model.path("registry"),"id").equals(s(registry,"id")) || !s(model.path("registry"),"version").equals(s(registry,"version")) || model.path("registry").has("sha256") && !s(model.path("registry"),"sha256").equals(registryHash))) throw new IllegalArgumentException("registry-lock-mismatch");
        Map<String,JsonNode> clinicalMap=new HashMap<>(),formMap=new HashMap<>();
        for(JsonNode n:model.path("clinical").path("nodes"))clinicalMap.put(s(n,"id"),n);
        for(JsonNode n:model.path("form").path("items"))formMap.put(s(n,"id"),n);
        Map<String,JsonNode> ruleMap=new HashMap<>();for(JsonNode rule:registry.path("rules"))ruleMap.put(s(rule,"id"),rule);
        for(JsonNode binding:model.path("bindings")) if(binding.has("ruleId")) {
            JsonNode rule=ruleMap.get(s(binding,"ruleId"));
            if(rule==null || !s(rule,"direction").equals(s(binding,"direction")) || !s(rule,"property").equals(s(binding,"property")) || !s(rule,"classification").equals(s(binding,"classification")))throw new IllegalArgumentException("binding-rule-mismatch");
            boolean forward=s(binding,"direction").equals("forward");
            for(JsonNode id:binding.path("sourceRefs"))if(!supports((forward?clinicalMap:formMap).get(id.asText()),s(rule,"sourceType")))throw new IllegalArgumentException("binding-source-type");
            for(JsonNode id:binding.path("targetRefs"))if(!supports((forward?formMap:clinicalMap).get(id.asText()),s(rule,"targetType")))throw new IllegalArgumentException("binding-target-type");
            if(s(binding.path("approval"),"status").equals("approved") && !s(rule.path("approval"),"status").equals("approved"))throw new IllegalArgumentException("unapproved-rule");
        }
        JsonNode sourceNodes=direction.equals("forward")?model.path("clinical").path("nodes"):model.path("form").path("items");
        if(sourceNodes.isEmpty())throw new IllegalArgumentException("source-direction-empty");
        long capacity=model.path("expressions").size()+model.path("constructs").size()+model.path("context").size();
        for(JsonNode node:sourceNodes)capacity+=node.size();
        if(capacity>4096)throw new IllegalArgumentException("assessment-capacity");
        ObjectNode r=F.objectNode();r.put("schemaVersion","0.1.0");r.put("engineVersion","0.1.0");
        r.put("conversionId","assessment-"+sha256((modelHash+registryHash+direction+mode+date).getBytes(StandardCharsets.UTF_8)).substring(0,24));
        r.put("date",date);r.put("modelId",s(model,"id"));r.put("modelVersion",s(model,"version"));r.put("modelSha256",modelHash);
        r.put("registryId",s(registry,"id"));r.put("registryVersion",s(registry,"version"));r.put("registrySha256",registryHash);
        r.put("targetStandardVersion",registry.path(direction.equals("forward")?"targetStandardVersion":"sourceStandardVersion").asText("unspecified"));r.put("direction",direction);r.put("mode",mode);
        ArrayNode ledger=r.putArray("ledger"),losses=r.putArray("losses");
        JsonNode nodes=direction.equals("forward")?model.path("clinical").path("nodes"):model.path("form").path("items");
        for(JsonNode node:nodes) {
            List<String> properties=new ArrayList<>();node.properties().forEach(e -> properties.add(e.getKey()));Collections.sort(properties);
            for(String property:properties) {
                boolean required=node.path("occurrences").path("min").asInt()>0 || node.path("existence").path("min").asInt()>0 || node.path("cardinality").path("min").asInt()>0 || node.path("required").asBoolean();
                var row=ledger.addObject();row.put("sourceId",s(node,"id"));row.put("property",property);row.put("classification","unsupported");row.putArray("targetIds");row.put("required",required);row.put("structural",false);row.put("semantic",false);
                var loss=losses.addObject();loss.put("sourceId",s(node,"id"));loss.put("property",property);loss.put("code","NOT_CONVERTED");loss.put("severity",required&&mode.equals("strict")?"error":"warning");
            }
        }
        for(String name:List.of("expressions","constructs","context")) for(JsonNode node:model.path(name)) {
            boolean required=node.path("required").asBoolean() || node.path("modifier").asBoolean();var row=ledger.addObject();row.put("sourceId",s(node,"id"));row.put("property",name);row.put("classification",name.equals("constructs")?"metadata":"unsupported");row.putArray("targetIds");row.put("required",required);row.put("structural",false);row.put("semantic",false);
            var loss=losses.addObject();loss.put("sourceId",s(node,"id"));loss.put("property",name);loss.put("code",name.equals("constructs")?"PRESERVED_ONLY":"NOT_IMPLEMENTED");loss.put("severity",required&&mode.equals("strict")?"error":"warning");
        }
        ObjectNode coverage=r.putObject("coverage");coverage.putObject("structural").put("total",ledger.size()).put("covered",0);coverage.putObject("semantic").put("status","not-assessed").put("total",ledger.size()).put("covered",0);
        boolean blocking=false;for(JsonNode loss:losses)blocking|=s(loss,"severity").equals("error");r.put("status",blocking?"blocked":"review");
        var check=r.putArray("validation").addObject();check.put("scope","target");check.put("tool","bridge-milestone1");check.put("version","0.1.0");check.put("status","not-run");check.putArray("evidence");check.put("reason","No target conversion is implemented in Milestone 1");
        for(String dimension:List.of("behaviour","presentation","reconstruction"))r.put(dimension,"not-assessed");
        if(!validate("report",r).isEmpty())throw new IllegalStateException("invalid-assessment");return r;
    }
    public static String sha256(byte[] bytes) {
        try{return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(bytes));}catch(Exception e){throw new IllegalStateException("sha256-unavailable");}
    }
}
