package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.util.*;

import static java.nio.charset.StandardCharsets.UTF_8;
import static org.openehr.bridge.Conversions.compact;
import static org.openehr.bridge.MappingWorkbench.*;

/** A single bounded snapshot. All association and admission decisions are rebuilt for every request. */
final class MappingWorkspace {
    static final List<String> CONTEXT = List.of("subject", "authored", "status", "composerName", "language",
            "territory", "categoryCode", "category", "settingCode", "setting", "startTime", "rmVersion",
            "subjectRole", "encoding");
    private static final String MISMATCH = "MODEL_REVISION_MISMATCH";
    private static final String UNAVAILABLE = "MAPPING_IMPLEMENTATION_UNAVAILABLE";
    private static final String INVALID = "INVALID_MAPPING_REFERENCE";
    private static final String DIRECTION = "DIRECTION_NOT_REGISTERED";

    private record Document(String mediaType, String hash, byte[] bytes) {}
    private record Endpoint(String alias, String id) {}
    private record Key(String template, String form, JsonNode rules) {}
    record Pair(String template, String form, JsonNode rules, byte[] mapping, byte[] questionnaire, byte[] companion) {
        String source(boolean forward) { return forward ? template : form; }
        String target(boolean forward) { return forward ? form : template; }
    }
    record Plan(JsonNode route, boolean forward, Set<Pair> pairs, String content, JsonNode lock) {
        Pair pair(String alias) {
            return pairs.stream().filter(p -> p.source(forward).equals(alias)).findFirst()
                    .orElseThrow(() -> new Refusal("ASSEMBLY_AMBIGUOUS"));
        }
    }

    final JsonNode revisionLock;
    private final boolean frozen;
    private final Map<String,Document> documents = new LinkedHashMap<>();
    private final Set<String> used = new HashSet<>(), retired = new HashSet<>();
    private final Map<String,MappingModels.Model> models = new LinkedHashMap<>();
    private final Map<String,JsonNode> routes = new LinkedHashMap<>();
    private final Map<Key,Pair> admitted = new HashMap<>();
    private final Map<String,JsonNode> ruleDocuments = new HashMap<>();
    private final Map<String,JsonNode> members = new HashMap<>();
    private final Map<String,String> ruleBlockers = new HashMap<>();

    MappingWorkspace(byte[] bytes) {
        var pkg = parse(bytes, "mapping-package", "INVALID_MAPPING_PACKAGE");
        frozen = "frozen".equals(get(pkg, "editingState"));
        for (var doc : pkg.get("documents")) {
            var raw = get(doc, "content").getBytes(UTF_8);
            var hash = Bridge.sha256(raw);
            require(hash.equals(get(doc, "sha256")), MISMATCH);
            require(documents.put(get(doc, "id"), new Document(get(doc, "mediaType"), hash, raw)) == null,
                    "DUPLICATE_ID");
        }
        revisionLock = pkg.get("revisionRef");
        var revision = parse(resolve(revisionLock), "mapping-revision", "INVALID_MAPPING_REVISION");
        checkVersion(revisionLock, get(revision, "version"));
        require(!revisionLock.get("sha256").equals(revision.at("/previousRevisionLock/sha256")), "INVALID_MAPPING_REVISION");
        int templates = 0;
        var identities = new HashMap<String,MappingModels.Model>();
        var dependencies = new HashSet<String>();
        for (var ref : revision.get("models")) {
            boolean opt = "opt".equals(get(ref, "format"));
            var raw = resolve(ref.get("documentRef"), opt ? "application/xml" : "application/json");
            checkVersion(ref.get("documentRef"), get(ref, "businessVersion"));
            var neutral = ref.has("neutralModelRef") ? resolve(ref.get("neutralModelRef")) : null;
            if (!opt && neutral != null) checkedMember(ref.get("neutralModelRef"), "model");
            for (var name : List.of("dependencyRefs", "profileLocks"))
                for (var dependency : ref.path(name)) {
                    var content = resolve(dependency);
                    if (dependencies.add(get(dependency, "id"))) MappingModels.dependency(content);
                }
            MappingModels.Model model;
            try { model = MappingModels.read(ref, raw, neutral); }
            catch (Refusal ex) { throw ex; }
            catch (RuntimeException ex) { throw new Refusal("MODEL_READER_UNAVAILABLE"); }
            if (model.template()) templates++;
            require(models.put(model.alias(), model) == null, "DUPLICATE_ID");
            if (!model.identity().isEmpty()) {
                var other = identities.put(get(ref, "kind") + "/" + model.identity(), model);
                require(other == null || Arrays.equals(other.bytes(), raw), MISMATCH);
            }
        }
        int forms = models.size() - templates;
        require(templates <= 8 && forms <= 8, "MODEL_COUNT");
        for (var model : models.values()) if (model.template() && model.neutral() != null
                && "opt".equals(get(model.ref(), "format"))) verifyProjection(model.neutral());
        var directions = strings(revision.get("requestedDirections"));
        int count = 0;
        for (var route : revision.get("routes")) {
            require(directions.contains(get(route, "direction")), DIRECTION);
            require(routes.put(get(route, "id"), route) == null, "DUPLICATE_ID");
            count += route.get("bindings").size();
            require(count <= 512, "BINDING_LIMIT");
        }
        if (frozen) {
            require(templates > 0 && forms > 0 && !routes.isEmpty(), "INCOMPLETE_REGISTRATION");
            for (var direction : directions)
                require(routes.values().stream().anyMatch(r -> direction.equals(get(r, "direction"))), DIRECTION);
        }
        var bindings = new HashSet<String>();
        for (var route : routes.values()) references(route, bindings);
        evidence(pkg.get("evidenceRefs"));
        // A draft may have dropped its last route. Only definition agreements may remain unattached.
        for (var id : documents.keySet()) if (!used.contains(id)) agreement(id);
    }

    private void verifyProjection(byte[] envelope) {
        var hash = JsonIO.parse(envelope).at("/report/source/sha256").asText();
        for (var q : models.values()) {
            if (!q.template() && hash.equals(q.ref().at("/documentRef/sha256").asText())) {
                require(ReverseConversions.verify(q.bytes(), envelope), MISMATCH);
                return;
            }
        }
        throw new Refusal(MISMATCH);
    }

    private static void checkVersion(JsonNode lock, String version) {
        require(!lock.has("version") || version.equals(get(lock, "version")), MISMATCH);
    }

    private byte[] resolve(JsonNode lock) { return resolve(lock, "application/json"); }

    private byte[] resolve(JsonNode lock, String mediaType) {
        var id = get(lock, "id");
        var doc = documents.get(id);
        require(doc != null && doc.mediaType().equals(mediaType), INVALID);
        require(doc.hash().equals(get(lock, "sha256")), MISMATCH);
        used.add(id);
        return doc.bytes();
    }

    private static Set<String> strings(JsonNode values) {
        var ids = new LinkedHashSet<String>();
        for (var value : values) ids.add(value.textValue());
        return ids;
    }

    private JsonNode agreement(String id) {
        return ruleDocuments.computeIfAbsent(id, key -> {
            var doc = documents.get(key);
            require(doc.mediaType().equals("application/json") && doc.bytes().length <= DEFINITION, INVALID);
            var agreement = JsonIO.parse(doc.bytes());
            MappingModels.definitionOnly(agreement);
            // The only installed parameters are the definition-side ClinicalData agreements.
            // DataPlan still pins every original byte before the first execution.
            var fields = Set.of("schemaVersion", "id", "version", "status", "approval", "fhir", "questionnaire",
                    "questionnaireSha256", "optFormat", "templateId", "optSha256", "rmVersion", "subjectRole",
                    "missing", "repetitions", "items");
            require("test-only".equals(get(agreement, "status")) && "unapproved".equals(get(agreement, "approval"))
                    && agreement.path("items").isArray() && agreement.size() == fields.size()
                    && agreement.get("items").size() <= 512, "UNSUPPORTED_MAPPING_DOCUMENT");
            for (var field : fields) if (!field.equals("items"))
                require(agreement.path(field).isTextual(), "UNSUPPORTED_MAPPING_DOCUMENT");
            var itemKeys = Set.of("linkId", "nodeId", "path", "rmClass", "required", "type", "repeats", "unit", "system");
            for (var item : agreement.get("items")) {
                require(item.isObject() && item.has("nodeId") && item.has("linkId"), "UNSUPPORTED_MAPPING_DOCUMENT");
                for (var entry : item.properties()) require(itemKeys.contains(entry.getKey())
                        && (entry.getValue().isTextual() || entry.getValue().isBoolean()), "UNSUPPORTED_MAPPING_DOCUMENT");
            }
            return agreement;
        });
    }

    private void evidence(JsonNode refs) {
        var index = new HashMap<String, JsonNode>();
        for (var ref : refs) {
            var record = parse(resolve(ref), "mapping-evidence", "INVALID_MAPPING_EVIDENCE");
            require(index.put(get(ref, "id"), record) == null, "DUPLICATE_ID");
            var route = routes.get(get(record, "routeId"));
            require(revisionLock.equals(record.get("subjectLock")) && route != null
                    && route.get("direction").equals(record.get("direction")), "STALE_MAPPING_EVIDENCE");
            // These records are unverified. No accompanying checksum is a human trust decision.
            if ("review".equals(get(record, "kind"))) {
                var decisions = JsonIO.parse(resolve(record.get("decisionDocumentRef")));
                shape("semantic-review", decisions, "INVALID_MAPPING_EVIDENCE");
                var receipt = JsonIO.parse(resolve(record.get("receiptRef")));
                MappingModels.definitionOnly(receipt);
                var fields = Set.of("schemaVersion", "engineVersion", "discoveryId", "reviewSha256", "scope",
                        "clinicalApproval", "clinicalEquivalence", "status", "record", "blockers",
                        "reuse", "mappingSha256", "mapping");
                for (var field : receipt.properties())
                    require(fields.contains(field.getKey()), "INVALID_MAPPING_EVIDENCE");
                require(decisions.equals(receipt.get("record")) && "review-only".equals(get(receipt, "scope"))
                        && receipt.path("clinicalApproval").isBoolean() && !receipt.path("clinicalApproval").asBoolean()
                        && record.at("/decisionDocumentRef/sha256").equals(receipt.get("reviewSha256")),
                        "INVALID_MAPPING_EVIDENCE");
            }
        }
        for (var evidence : index.values()) if ("retirement".equals(get(evidence, "kind"))) {
            var ref = evidence.get("evidenceRef");
            resolve(ref);
            var previous = index.get(get(ref, "id"));
            require(previous != null && !"retirement".equals(get(previous, "kind"))
                    && evidence.get("routeId").equals(previous.get("routeId")), "INVALID_MAPPING_EVIDENCE");
            retired.add(get(evidence, "routeId"));
        }
    }

    private void references(JsonNode route, Set<String> bindingIds) {
        boolean forward = "forward".equals(get(route, "direction"));
        var sources = strings(route.get("sourceAliases"));
        var targets = strings(route.get("targetAliases"));
        require(!frozen || !sources.isEmpty() && !targets.isEmpty(), "INCOMPLETE_REGISTRATION");
        for (var alias : sources) require(models.containsKey(alias) && models.get(alias).template() == forward, INVALID);
        for (var alias : targets) require(models.containsKey(alias) && models.get(alias).template() != forward, INVALID);
        if (route.has("pairedRouteId")) {
            var pair = routes.get(get(route, "pairedRouteId"));
            require(pair != null && !route.get("direction").equals(pair.get("direction"))
                    && route.get("id").equals(pair.get("pairedRouteId"))
                    && sources.equals(strings(pair.get("targetAliases")))
                    && targets.equals(strings(pair.get("sourceAliases"))), "ROUNDTRIP_SCOPE_MISMATCH");
        }
        var scope = route.get("scope");
        endpoints(scope.get("sourceEndpointRefs"), sources);
        endpoints(scope.get("targetEndpointRefs"), targets);
        var all = new HashSet<>(sources);
        all.addAll(targets);
        endpoints(scope.get("excludedEndpointRefs"), all);
        var keys = new HashSet<String>();
        for (var context : route.get("contextRequirements")) {
            require(keys.add(get(context, "key")), "DUPLICATE_ID");
            if (context.has("sourceEndpointRef")) endpoint(context.get("sourceEndpointRef"), sources);
        }
        for (var binding : route.get("bindings")) {
            require(bindingIds.add(get(binding, "id")), "DUPLICATE_ID");
            endpoints(binding.get("sourceEndpoints"), sources);
            endpoints(binding.get("targetEndpoints"), targets);
            if (binding.has("parametersRef")) {
                var ref = binding.get("parametersRef");
                resolve(ref);
                var rule = agreement(get(ref, "id"));
                checkVersion(ref, get(rule, "version"));
            }
            if (binding.has("existingBindingRef")) member(binding.get("existingBindingRef"), "model", "bindings", route, binding);
            if (binding.has("registryRuleRef")) member(binding.get("registryRuleRef"), "registry", "rules", route, binding);
        }
    }

    private JsonNode checkedMember(JsonNode ref, String kind) {
        var bytes = resolve(ref);
        var doc = members.computeIfAbsent(kind + "/" + get(ref, "id"), unused -> {
            var parsed = JsonIO.parse(bytes);
            require(Bridge.validate(kind, parsed).isEmpty(), INVALID);
            return parsed;
        });
        checkVersion(ref, get(doc, "version"));
        return doc;
    }

    private void member(JsonNode ref, String kind, String collection, JsonNode route, JsonNode binding) {
        var doc = checkedMember(ref.get("documentRef"), kind);
        for (var entry : doc.get(collection)) if (entry.get("id").equals(ref.get("id"))) {
            require(route.get("direction").equals(entry.get("direction"))
                    && binding.get("property").equals(entry.get("property")), INVALID);
            if (collection.equals("bindings")) {
                for (var side : List.of("source", "target")) {
                    var endpoints = binding.get(side + "Endpoints");
                    var ids = entry.get(side + "Refs");
                    require(ids.size() == endpoints.size(), INVALID);
                    for (int i = 0; i < ids.size(); i++) {
                        var endpoint = endpoints.get(i);
                        var model = models.get(get(endpoint, "modelAlias"));
                        require(ref.get("documentRef").equals(model.ref().get("neutralModelRef")), INVALID);
                        if (model.template()) require(ids.get(i).equals(endpoint.get("nodeId")), INVALID);
                        else {
                            boolean linked = false;
                            for (var item : doc.at("/form/items"))
                                if (ids.get(i).equals(item.get("id")) && item.get("linkId").equals(endpoint.get("nodeId")))
                                    linked = true;
                            require(linked, INVALID);
                        }
                    }
                }
            } else {
                // Never treat a precondition's text as proof or promote a selected registry rule
                // to an executable adapter. Report only the existing registry's decision.
                var selector = new Bridge.Selector(get(route, "direction"), get(entry, "sourceType"),
                        get(entry, "targetType"), get(binding, "property"));
                var selection = Bridge.selectRule(doc, selector, Set.of());
                if (!get(entry, "id").equals(selection.ruleId()) || !"selected".equals(selection.status()))
                    ruleBlockers.put(get(binding, "id"), "preconditions-unverified".equals(selection.status())
                            ? "RULE_PRECONDITIONS_UNVERIFIED" : "RULE_NOT_SELECTED");
            }
            return;
        }
        throw new Refusal(INVALID);
    }

    private Set<Endpoint> endpoints(JsonNode entries, Set<String> aliases) {
        var keys = new HashSet<Endpoint>();
        for (var item : entries) require(keys.add(endpoint(item, aliases)), "DUPLICATE_ENDPOINT");
        return keys;
    }

    private Endpoint endpoint(JsonNode endpoint, Set<String> aliases) {
        var alias = get(endpoint, "modelAlias");
        require(aliases.contains(alias), INVALID);
        var id = get(endpoint, "nodeId");
        var node = models.get(alias).nodes().get(id);
        require(node != null && node.get("graphKind").equals(endpoint.get("graphKind")), INVALID);
        for (var key : List.of("linkId", "sourceLocator", "scopeId"))
            require(!endpoint.has(key) || endpoint.get(key).equals(node.get(key)), "ENDPOINT_MISMATCH");
        return new Endpoint(alias, id);
    }

    void inspect(ObjectNode result) {
        var views = result.putArray("models");
        var capabilities = result.putArray("routes");
        for (var model : models.values()) views.add(model.summary());
        for (var route : routes.values()) capabilities.addObject().put("routeId", get(route, "id"))
                .put("direction", get(route, "direction")).set("assessment", assess(route, new LinkedHashSet<>()));
    }

    private static boolean supported(JsonNode ref) {
        return ClinicalData.VERSION.equals(get(ref, "id") + "-" + get(ref, "version"))
                && "clinical-data".equals(get(ref, "id")) && "synthetic-only".equals(get(ref, "policy"));
    }

    private ObjectNode assess(JsonNode route, Set<Pair> pairs) {
        var errors = new LinkedHashSet<String>();
        var sources = strings(route.get("sourceAliases"));
        var targets = strings(route.get("targetAliases"));
        if (!frozen) errors.add("DRAFT_REGISTRATION");
        if (retired.contains(get(route, "id"))) errors.add("MAPPING_RETIRED");
        if (!supported(route.path("implementationRef"))) errors.add(UNAVAILABLE);
        var context = new HashSet<String>();
        for (var c : route.get("contextRequirements")) {
            context.add(get(c, "key"));
            if (!"execution-context".equals(get(c, "sourceKind")) || !c.get("key").equals(c.get("parameter"))
                    || !"event".equals(get(c, "scopeId")) || !"string".equals(get(c, "type"))
                    || !c.get("required").asBoolean()) errors.add("CONTEXT_CONTRACT_MISMATCH");
        }
        if (!context.equals(Set.copyOf(CONTEXT))) errors.add("CONTEXT_REQUIRED");
        var assembly = route.get("assembly");
        boolean batch = sources.size() > 1 && sources.size() == targets.size();
        if (Set.of("split", "merge").contains(get(assembly, "mode"))) errors.add(UNAVAILABLE);
        if (!(batch ? "many-to-many" : "one-to-one").equals(get(assembly, "mode"))
                || !batch && (sources.size() != 1 || targets.size() != 1)
                || !strings(assembly.get("groupKeys")).equals(Set.of("subject", "eventId", "startTime"))
                || !"input-order".equals(get(assembly, "orderPolicy"))
                || !"reject".equals(get(assembly, "conflictPolicy")) || !"reject".equals(get(assembly, "missingPolicy"))
                || !"one-per-input".equals(get(assembly, "outputCardinality"))) errors.add("ASSEMBLY_AMBIGUOUS");
        var scope = route.get("scope");
        var inputScope = endpoints(scope.get("sourceEndpointRefs"), sources);
        var outputScope = endpoints(scope.get("targetEndpointRefs"), targets);
        var written = new HashSet<Endpoint>();
        var selectedSources = new HashSet<Endpoint>();
        var involved = new LinkedHashSet<Key>();
        int selected = 0, proposed = 0, excluded = 0;
        boolean forward = "forward".equals(get(route, "direction"));
        for (var binding : route.get("bindings")) {
            var ruleError = ruleBlockers.get(get(binding, "id"));
            if (ruleError != null) errors.add(ruleError);
            switch (get(binding, "disposition")) {
                case "excluded" -> { excluded++; continue; }
                case "proposed" -> { proposed++; continue; }
                default -> selected++;
            }
            for (var key : endpoints(binding.get("targetEndpoints"), targets))
                if (!written.add(key)) errors.add("TARGET_WRITER_CONFLICT");
            selectedSources.addAll(endpoints(binding.get("sourceEndpoints"), sources));
            if (binding.get("sourceEndpoints").size() != 1 || binding.get("targetEndpoints").size() != 1
                    || !binding.has("parametersRef") || !"value".equals(get(binding, "property"))
                    || binding.has("existingBindingRef") || binding.has("registryRuleRef")
                    || binding.has("implementationRef") && !supported(binding.get("implementationRef"))) {
                errors.add(UNAVAILABLE);
                continue;
            }
            var tp = binding.at(forward ? "/sourceEndpoints/0" : "/targetEndpoints/0");
            var q = binding.at(forward ? "/targetEndpoints/0" : "/sourceEndpoints/0");
            var key = new Key(get(tp, "modelAlias"), get(q, "modelAlias"), binding.get("parametersRef"));
            involved.add(key);
            var rule = agreement(get(key.rules(), "id"));
            boolean matches = false;
            for (var item : rule.get("items")) if (tp.get("nodeId").equals(item.get("nodeId"))
                    && tp.path("sourceLocator").equals(item.get("path"))
                    && q.get("nodeId").equals(item.get("linkId")) && q.path("linkId").equals(item.get("linkId")))
                matches = true;
            if (!matches) errors.add("RULE_BINDING_MISMATCH");
        }
        int total = targets.stream().mapToInt(alias -> models.get(alias).nodes().size()).sum();
        int uncovered = total - written.size();
        if (uncovered != 0 || total == 0 || proposed + excluded > 0 || !scope.get("excludedEndpointRefs").isEmpty()
                || !inputScope.equals(selectedSources) || !outputScope.equals(written)
                || involved.size() != sources.size() || involved.size() != targets.size()) errors.add("INCOMPLETE_COVERAGE");
        if (errors.isEmpty()) {
            var templates = new HashSet<String>();
            var forms = new HashSet<String>();
            for (var key : involved) {
                if (!templates.add(key.template()) || !forms.add(key.form())) errors.add("ASSEMBLY_AMBIGUOUS");
                try { pairs.add(admitted.computeIfAbsent(key, this::admit)); }
                catch (RuntimeException ex) { errors.add(MISMATCH); }
            }
        }
        var assessment = object().put("executionStatus", errors.isEmpty() ? "ready"
                : errors.contains(UNAVAILABLE) ? "unavailable" : "blocked");
        errors.forEach(assessment.putArray("blockers")::add);
        var required = assessment.putArray("requiredContextKeys");
        if (supported(route.path("implementationRef"))) CONTEXT.forEach(required::add);
        else for (var key : route.get("contextRequirements")) if (key.get("required").asBoolean()) required.add(get(key, "key"));
        assessment.putObject("coverage").put("selected", selected).put("proposed", proposed)
                .put("excluded", excluded).put("uncovered", uncovered);
        return assessment;
    }

    private Pair admit(Key key) {
        var tp = models.get(key.template());
        var q = models.get(key.form());
        for (var model : List.of(tp, q)) {
            require("exact-match".equals(model.state()) && model.ref().path("dependencyRefs").isEmpty()
                    && model.ref().path("profileLocks").isEmpty(), MISMATCH);
        }
        var rules = resolve(key.rules());
        var plan = DataPlan.load(rules, q.bytes(), tp.neutral());
        require(plan.optSha256().equals(Bridge.sha256(tp.bytes()))
                && plan.templateId().equals(get(tp.ref(), "identity"))
                && "1.1.0".equals(get(tp.ref(), "rmVersion")) && "opt".equals(get(tp.ref(), "format"))
                && !tp.ref().has("canonical") && !tp.ref().has("businessVersion")
                && "4.0.1".equals(get(q.ref(), "formatVersion")) && !q.ref().has("rmVersion")
                && !q.ref().has("neutralModelRef")
                && plan.questionnaire().equals(get(q.ref(), "canonical") + "|" + get(q.ref(), "businessVersion")), MISMATCH);
        // Only these admitted rules constrain units. The native OPT alone cannot establish their domain.
        for (var item : agreement(get(key.rules(), "id")).get("items")) if (item.has("unit")) {
            ((ObjectNode) tp.nodes().get(get(item, "nodeId"))).set("unit", item.get("unit"));
            ((ObjectNode) q.nodes().get(get(item, "linkId"))).set("unit", item.get("unit"));
        }
        return new Pair(tp.alias(), q.alias(), key.rules(), rules, q.bytes(), tp.neutral());
    }

    Plan plan(JsonNode request, String id, String direction) {
        var route = routes.get(id);
        require(route != null && direction.equals(get(route, "direction")), DIRECTION);
        var pairs = new LinkedHashSet<Pair>();
        var assessment = assess(route, pairs);
        var blockers = strings(assessment.get("blockers"));
        if (!blockers.isEmpty()) throw new Refusal(List.copyOf(blockers));
        boolean forward = "forward".equals(direction);
        var plan = object().put("schemaVersion", VERSION).put("routeId", id).put("direction", direction)
                .put("date", get(request, "date")).put("mode", get(request, "mode"))
                .put("contextContractRef", ClinicalData.VERSION + "/instance-context")
                .put("lossPolicy", "omit-optional; ordered-within-parent; preserve timestamps in separate context");
        plan.set("mappingRevisionLock", revisionLock);
        plan.set("implementationRef", route.get("implementationRef"));
        var modelsLocked = plan.putArray("modelLocks");
        var rules = plan.putArray("ruleLocks");
        var inputs = plan.putArray("inputConstraints");
        var outputs = plan.putArray("outputContracts");
        for (var pair : pairs) {
            modelsLocked.add(models.get(pair.template()).ref().get("documentRef"));
            modelsLocked.add(models.get(pair.form()).ref().get("documentRef"));
            rules.add(pair.rules());
            String composition = "COMPOSITION JSON RM 1.1.0 OPT XML-v1";
            String response = "QuestionnaireResponse JSON 4.0.1 completed";
            inputs.add(pair.source(forward) + " " + (forward ? composition : response));
            outputs.add(pair.target(forward) + " " + (forward ? response : composition));
        }
        plan.set("assessment", assessment);
        var planId = "plan-" + Bridge.sha256(compact(plan)).substring(0, 32);
        plan.put("id", planId);
        shape("mapping-plan", plan, "MAPPING_PLAN_INVALID");
        return new Plan(route, forward, pairs, string(plan), lock(planId, compact(plan)));
    }
}
