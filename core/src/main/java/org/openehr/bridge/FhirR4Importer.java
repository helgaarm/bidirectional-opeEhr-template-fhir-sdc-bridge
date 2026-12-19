package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.JsonNodeFactory;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.util.*;

import static java.nio.charset.StandardCharsets.UTF_8;

/**
 * Public R4 4.0.1 entry point and shared release-aware Questionnaire reader for VersionedFhir.
 * Parses each source directly under its selected wire contract. No URL resolution or expression evaluation.
 * The form is independent of any clinical model. Consumers must honour the excluded item IDs.
 */
public final class FhirR4Importer {
    public record Result(ObjectNode model, List<ConversionIssue> issues, Set<String> excluded) {}

    private static final JsonNodeFactory JSON = JsonNodeFactory.instance;
    private final FhirRelease release;
    private static final String BASE = "http://hl7.org/fhir/StructureDefinition/Questionnaire";
    private static final String HIDDEN = "http://hl7.org/fhir/StructureDefinition/questionnaire-hidden";
    private static final String TRANSLATION = "http://hl7.org/fhir/StructureDefinition/translation";
    private static final String SDC = "http://hl7.org/fhir/uv/sdc/StructureDefinition/sdc-questionnaire-";
    private static final Set<String> ROOT_FIELDS = Set.of("resourceType", "id", "meta", "implicitRules",
            "language", "text", "contained", "extension", "modifierExtension", "url", "identifier", "version",
            "name", "title", "derivedFrom", "status", "experimental", "subjectType", "date", "publisher",
            "contact", "description", "useContext", "jurisdiction", "purpose", "copyright", "approvalDate",
            "lastReviewDate", "effectivePeriod", "code", "item");
    private static final Set<String> ITEM_FIELDS = Set.of("id", "extension", "modifierExtension", "linkId",
            "definition", "code", "prefix", "text", "type", "enableWhen", "enableBehavior", "required",
            "repeats", "readOnly", "maxLength", "answerValueSet", "answerOption", "initial", "item");
    private static final Set<String> META_FIELDS = Set.of("id", "extension", "versionId", "lastUpdated",
            "source", "profile", "security", "tag");
    private static final Set<String> CODING_FIELDS = Set.of("id", "system", "version", "code", "display", "userSelected");
    private static final Set<String> PROJECTABLE = Set.of("group", "boolean", "text", "string", "integer", "quantity");
    private static final Set<String> OPERATORS = Set.of("exists", "=", "!=", ">", "<", ">=", "<=");
    private static final Set<String> OPTION_TYPES = Set.of("Integer", "Date", "Time", "String", "Coding", "Reference");

    private final ObjectNode model = JSON.objectNode();
    private final ArrayNode items = model.putObject("form").putArray("items");
    private final ArrayNode constructs = model.putArray("constructs");
    private final ArrayNode expressions = model.putArray("expressions");
    private final List<ConversionIssue> issues = new ArrayList<>();
    private final Set<String> excluded = new LinkedHashSet<>();
    private final Map<String,JsonNode> links = new LinkedHashMap<>();
    private final Map<String,List<String>> dependencies = new HashMap<>();
    private final String language;
    private final JsonNode source;

    public static Result importQuestionnaire(byte[] bytes) {
        return importQuestionnaire(bytes, FhirRelease.R4);
    }

    static Result importQuestionnaire(byte[] bytes, FhirRelease release) {
        require(bytes != null && bytes.length <= 256 * 1024);
        return new FhirR4Importer(bytes.clone(), release).read();
    }

    private FhirR4Importer(byte[] bytes, FhirRelease release) {
        this.release = release;
        source = JsonIO.parseDefinition(bytes);
        require("Questionnaire".equals(source.path("resourceType").textValue()));
        // version is the business version. It does not select a FHIR release.
        require(!source.has("fhirVersion") && !source.has("_fhirVersion"));
        if (release != FhirRelease.R5)
            require(!source.has("versionAlgorithmString") && !source.has("versionAlgorithmCoding")
                    && !source.has("copyrightLabel") && !source.has("_copyrightLabel")
                    && !source.has("_versionAlgorithmString"));
        language = source.has("language") ? language(source.get("language")) : "und";

        String hash = Bridge.sha256(bytes);
        model.put("schemaVersion","0.1.0").put("id","q-" + hash).put("version","0.1.0");
        model.putArray("dependencies");
        model.putObject("clinical").putArray("nodes");
        model.putArray("bindings");
        model.putArray("context");
        var origin = model.putArray("sources").addObject().put("id","q")
                .put("format","FHIR-Questionnaire").put("version",release.version).put("sha256",hash);
        if (source.has("id")) {
            String id = text(source.get("id"), 64);
            require(id.matches("[A-Za-z0-9.-]+"));
            origin.put("artifactId",id);
        }
        if (source.has("url")) origin.put("canonical",uri(source.get("url")));
        if (source.has("version")) {
            String version = text(source.get("version"), 1024);
            if (canonicalVersion(version)) origin.put("artifactVersion",version);
        }
        var metadata = model.putObject("metadata").put("language",language).put("status","draft");
        if (source.has("title")) label(metadata, "title", text(source.get("title"), 8192), language);
        else label(metadata, "title", "Untitled Questionnaire", "und");
    }

    private Result read() {
        var root = new Scope(source, model, "");
        if (AbsenceBranch.reservedQuestionnaire(source))
            root.block("constructs","Q_ABSENCE_POLICY_REQUIRED","/item");
        if (release == FhirRelease.R5) r5Metadata(root);
        translations(root, "_title", (ArrayNode) model.at("/metadata/title"));
        var status = text(source.path("status"), 16);
        require(Set.of("draft", "active", "retired", "unknown").contains(status));
        if (status.equals("retired") || status.equals("unknown")) {
            root.inactive = true;
            root.block("status","Q_INACTIVE_STATUS","/status");
        }
        if (!source.has("title")) root.loss("title","Q_MISSING_TITLE","");
        if (!source.has("language")) root.loss("language","Q_MISSING_LANGUAGE","");
        if (source.has("version") && !model.at("/sources/0").has("artifactVersion"))
            root.loss("version","Q_VERSION_METADATA_ONLY","/version");
        root.loss("metadata","Q_METADATA_ONLY","");
        if (source.has("experimental")) require(source.get("experimental").isBoolean());
        for (String field : List.of("name","date","publisher","description","purpose","copyright",
                "approvalDate","lastReviewDate"))
            if (source.has(field)) text(source.get(field),65536);
        for (String field : List.of("text","effectivePeriod"))
            if (source.has(field)) require(source.get(field).isObject());
        // A caller-selected replay date is not evidence of the intended clinical period of use.
        if (source.has("effectivePeriod"))
            root.block("metadata","Q_EFFECTIVE_PERIOD_UNRESOLVED","/effectivePeriod");
        for (String field : List.of("subjectType","useContext","jurisdiction"))
            if (source.has(field)) root.loss("metadata","Q_APPLICABILITY_REVIEW","/" + field);
        if (source.has("code")) root.loss("metadata","Q_ROOT_CODES_UNRESOLVED","/code");
        if (source.has("implicitRules")) {
            uri(source.get("implicitRules"));
            root.block("constructs","Q_IMPLICIT_RULES","/implicitRules");
        }
        for (String field : List.of("identifier","contact","useContext","jurisdiction","code","contained"))
            for (var row : array(source,field)) require(row.isObject() && !row.isEmpty());
        for (var type : array(source,"subjectType")) text(type,128);
        for (var reference : array(source,"derivedFrom")) uri(reference);
        if (source.has("contained")) root.block("constructs","Q_CONTAINED_UNRESOLVED","/contained");
        if (source.has("meta")) {
            var meta = source.get("meta");
            require(meta.isObject() && !meta.isEmpty());
            if (meta.properties().stream().anyMatch(e -> !META_FIELDS.contains(e.getKey())))
                root.block("constructs","Q_UNSUPPORTED_FIELD","/meta");
            for (String field : List.of("id","versionId","lastUpdated","source"))
                if (meta.has(field)) text(meta.get(field),1024);
            for (var coding : array(meta,"security")) require(coding.isObject());
            for (var tag : array(meta,"tag")) {
                require(tag.isObject());
                if ("http://terminology.hl7.org/CodeSystem/v3-ObservationValue".equals(tag.path("system").textValue())
                        && Set.of("SUBSETTED","REDACTED").contains(tag.path("code").asText()))
                    root.block("constructs","Q_PARTIAL_RESOURCE","/meta/tag");
            }
            for (var value : array(meta,"profile")) {
                String profile = uri(value);
                if (profile.startsWith(BASE + "|")) require(profile.equals(BASE + "|" + release.version));
                else if (!profile.equals(BASE)) root.block("constructs","Q_PROFILE_UNRESOLVED","/meta/profile");
            }
            if (meta.has("security")) root.block("constructs","Q_SECURITY_LABELS","/meta/security");
        }
        root.retain();
        require(source.has("item"));
        visit(root,1);
        checkDependencies();
        require(model.toString().getBytes(UTF_8).length <= JsonIO.MAX_BYTES);
        if (!Bridge.validate("model", model).isEmpty()) throw new IllegalArgumentException("invalid-canonical-model");
        return new Result(model,List.copyOf(issues),Collections.unmodifiableSet(excluded));
    }

    private void r5Metadata(Scope root) {
        if (source.has("_versionAlgorithmString")) require(source.get("_versionAlgorithmString").isObject());
        if (source.has("_copyrightLabel")) require(source.get("_copyrightLabel").isObject());
        require(!source.has("versionAlgorithmCoding") ||
                !source.has("versionAlgorithmString") && !source.has("_versionAlgorithmString"));
        if (source.has("versionAlgorithmString")) {
            text(source.get("versionAlgorithmString"), 8192);
            root.loss("version", "Q_VERSION_ALGORITHM_INERT", "/versionAlgorithmString");
        }
        if (source.has("versionAlgorithmCoding")) {
            var algorithm = source.get("versionAlgorithmCoding");
            require(algorithm.isObject() && !algorithm.isEmpty());
            if (algorithm.has("system")) uri(algorithm.get("system"));
            if (algorithm.has("code")) text(algorithm.get("code"), 256);
            if (algorithm.has("userSelected")) require(algorithm.get("userSelected").isBoolean());
            for (String field : List.of("id", "display", "version"))
                if (algorithm.has(field)) text(algorithm.get(field), 2048);
            if (algorithm.properties().stream().anyMatch(e -> !CODING_FIELDS.contains(e.getKey())))
                root.block("constructs", "Q_UNSUPPORTED_FIELD", "/versionAlgorithmCoding");
            root.loss("version", "Q_VERSION_ALGORITHM_INERT", "/versionAlgorithmCoding");
        }
        if (source.has("copyrightLabel")) {
            text(source.get("copyrightLabel"), 65536);
            root.loss("metadata", "Q_COPYRIGHT_LABEL_METADATA_ONLY", "/copyrightLabel");
        }
    }

    private void visit(Scope parent, int depth) {
        int order = 0;
        for (JsonNode raw : array(parent.raw,"item")) {
            require(raw.isObject() && items.size() < 256 && depth <= 16);
            if (raw.has("id")) require(text(raw.get("id"),1024).matches("(?U)\\S+"));
            String link = linkId(raw.path("linkId"));
            require(links.putIfAbsent(link,raw) == null);
            var edges = new ArrayList<String>();
            dependencies.put(link,edges);
            String type = text(raw.path("type"), 32);
            require(release.itemType(type));
            if (release != FhirRelease.R5) require(!raw.has("disabledDisplay") && !raw.has("answerConstraint")
                    && !raw.has("_disabledDisplay") && !raw.has("_answerConstraint"));
            boolean group = type.equals("group"), display = type.equals("display");
            require(!group || raw.has("item"));
            if (display) require(!raw.has("item") && !raw.has("code") && !raw.has("required") &&
                    !raw.has("repeats") && !raw.has("readOnly"));

            String id = "f-" + Bridge.sha256(link.getBytes(UTF_8)).substring(0,32);
            var item = items.addObject().put("id",id).put("linkId",link).put("order",order)
                    .put("kind",group || display ? type : "question");
            var scope = new Scope(raw,item,parent.pointer + "/item/" + order++);
            locate(item,scope.pointer);
            if (!group && !display) item.put("answerType",type);
            if (parent.target != model) {
                item.put("parentId",parent.id);
                // A child cannot be enabled independently of its parent.
                edges.add(parent.raw.get("linkId").textValue());
            }
            if (parent.blocked) scope.block("parentId","Q_ANCESTOR_EXCLUDED","");
            if (raw.has("text")) label(item,"labels",text(raw.get("text"),8192),language);
            else {
                label(item,"labels","Unlabelled item","und");
                scope.block("labels","Q_MISSING_LABEL","");
            }
            translations(scope, "_text", (ArrayNode) item.get("labels"));
            if (raw.has("prefix")) {
                text(raw.get("prefix"),8192);
                scope.loss("constructIds","Q_PREFIX_METADATA_ONLY","/prefix");
            }
            if (raw.has("definition")) {
                item.put("definition",uri(raw.get("definition")));
                scope.block("definition","Q_DEFINITION_UNRESOLVED","/definition");
            }
            for (String field : List.of("required","repeats","readOnly")) {
                if (!raw.has(field)) continue;
                require(raw.get(field).isBoolean());
                item.put(field,raw.get(field).booleanValue());
            }
            if (item.path("readOnly").asBoolean()) scope.block("readOnly","Q_READ_ONLY","/readOnly");
            if (!PROJECTABLE.contains(type))
                scope.block("kind",display ? "Q_DISPLAY_ONLY" : "Q_UNSUPPORTED_TYPE","/type");
            if (!group && raw.has("item"))
                scope.block("kind","Q_ANSWER_CHILDREN","/item");
            if (raw.has("code")) codings(scope, false);
            answers(scope,type);
            scope.retain();
            if (scope.blocked) excluded.add(id);
            visit(scope,depth+1);
        }
    }

    /** Only simple translations of title/text become labels. No language fallback or markdown interpretation. */
    private void translations(Scope scope, String field, ArrayNode labels) {
        if (!scope.raw.has(field)) return;
        var primitive = scope.raw.get(field);
        require(primitive.isObject());
        var seen = new TreeSet<>(String.CASE_INSENSITIVE_ORDER);
        seen.add(labels.get(0).get("language").textValue());
        var translated = JSON.arrayNode();
        boolean supported = true;
        for (var ext : array(primitive, "extension")) {
            if (!TRANSLATION.equals(ext.path("url").textValue())) continue;
            if (ext.properties().stream().anyMatch(e -> !Set.of("id", "url", "extension").contains(e.getKey())))
                supported = false;
            String tag = null, value = null;
            boolean hasContent = false;
            for (var part : array(ext, "extension")) {
                if (part.properties().stream().anyMatch(e ->
                        !Set.of("id", "url", "valueCode", "valueString").contains(e.getKey()))) supported = false;
                switch (part.path("url").asText()) {
                    case "lang" -> {
                        require(tag == null);
                        tag = language(part.path("valueCode"));
                    }
                    case "content" -> {
                        require(!hasContent);
                        hasContent = true;
                        if (part.has("valueMarkdown")) {
                            text(part.get("valueMarkdown"), 65536);
                            supported = false;
                        }
                        else value = text(part.path("valueString"), 8192);
                    }
                    default -> supported = false;
                }
            }
            require(tag != null && hasContent);
            if (!seen.add(tag)) supported = false;
            translated.addObject().put("language", tag).put("text", value);
        }
        if (translated.isEmpty()) return;
        supported &= translated.size() + labels.size() <= 128;
        if (supported) labels.addAll(translated);
        scope.block(scope.target == model ? "title" : "labels",
                supported ? "Q_TRANSLATION_NOT_IN_OPT" : "Q_TRANSLATION_EVIDENCE_ONLY", "/" + field);
    }

    // A second display cannot turn the same code into a different choice. Compare within one list only.
    private static boolean duplicateCoding(JsonNode rows, boolean options) {
        record Identity(String system, String version, String code) {}
        var seen = new HashSet<Identity>();
        for (var row : rows) {
            var coding = options ? row.path("valueCoding") : row;
            String system = coding.path("system").textValue(), code = coding.path("code").textValue();
            if (system != null && code != null && !seen.add(new Identity(system, coding.path("version").textValue(), code)))
                return true;
        }
        return false;
    }

    /** Keep answer codes separate from item concepts. Never promote just a subset of the list. */
    private void codings(Scope scope, boolean options) {
        String field = options ? "answerOption" : "code";
        String property = options ? "options" : "concepts";
        var rows = array(scope.raw, field);
        boolean duplicate = duplicateCoding(rows, options);
        if (duplicate) scope.block(property, "Q_DUPLICATE_CODING", "/" + field);
        // R4 answer options remain source evidence only, even when no collision was found.
        if (options && release == FhirRelease.R4) return;
        var terms = JSON.arrayNode();
        boolean complete = true;
        for (var row : rows) {
            var coding = options ? row.path("valueCoding") : row;
            if (coding.isMissingNode()) {
                complete = false;
                continue;
            }
            require(coding.isObject() && !coding.isEmpty());
            if (coding.has("userSelected")) require(coding.get("userSelected").isBoolean());
            String system = coding.has("system") ? uri(coding.get("system")) : null;
            String code = coding.has("code") ? text(coding.get("code"),256) : null;
            if (code != null) require(code.matches("(?U)\\S+( \\S+)*"));
            String version = coding.has("version") ? text(coding.get("version"),1024) : null;
            String display = coding.has("display") ? text(coding.get("display"),2048) : null;
            if (system == null || code == null || version != null && !canonicalVersion(version) ||
                    coding.properties().stream().anyMatch(e -> !CODING_FIELDS.contains(e.getKey()))) {
                complete = false;
                continue;
            }
            var term = terms.addObject().put("scope","system").put("system",system).put("code",code)
                    .put("language",language).put("purpose",options ? "answer" : "concept").put("status","unresolved");
            if (version != null) term.put("version",version);
            if (display != null) term.put("display",display);
        }
        if (!complete) scope.block(property,"Q_CODING_INCOMPLETE","/" + field);
        else if (!duplicate) scope.target.set(property,terms);
    }

    /** Keep constraints as source evidence. A constraint cannot become an unconstrained answer. */
    private void answers(Scope scope, String type) {
        var raw = scope.raw;
        var initial = array(raw,"initial");
        var options = array(raw,"answerOption");
        boolean repeats = raw.path("repeats").asBoolean();
        if (raw.has("_disabledDisplay")) require(raw.get("_disabledDisplay").isObject());
        if (raw.has("_answerConstraint")) require(raw.get("_answerConstraint").isObject());
        if (raw.has("disabledDisplay")) {
            require(Set.of("hidden", "protected").contains(text(raw.get("disabledDisplay"), 16)));
            scope.block("constructIds", "Q_DISABLED_DISPLAY_UNSUPPORTED", "/disabledDisplay");
        }
        if (raw.has("answerConstraint")) {
            require(!type.equals("group") && !type.equals("display"));
            String code = switch (text(raw.get("answerConstraint"), 32)) {
                case "optionsOnly" -> "Q_OPTIONS_ONLY";
                case "optionsOrType" -> "Q_OPTIONS_OR_TYPE";
                case "optionsOrString" -> "Q_OPTIONS_OR_STRING";
                default -> throw new IllegalArgumentException("invalid-answer-constraint");
            };
            scope.block("options", code, "/answerConstraint");
            if (!raw.has("answerOption") && !raw.has("answerValueSet"))
                scope.block("options", "Q_ANSWER_SOURCE_UNRESOLVED", "/answerConstraint");
        }
        if (raw.has("maxLength")) {
            var max = raw.get("maxLength");
            require(Set.of("boolean","decimal","integer","string","text","url","open-choice").contains(type)
                    && max.isIntegralNumber() && max.canConvertToInt() && max.intValue() > 0);
            scope.block("constructIds","Q_MAX_LENGTH","/maxLength");
        }
        if (raw.has("answerValueSet") || raw.has("answerOption")) {
            require(release.coded(type) || Set.of("integer","date","time","string","decimal","dateTime",
                    "quantity").contains(type));
            if (raw.has("answerValueSet")) {
                require(!raw.has("answerOption"));
                uri(raw.get("answerValueSet"));
                scope.block("options","Q_VALUE_SET_UNRESOLVED","/answerValueSet");
            } else {
                require(!raw.has("initial"));
                int selected = 0;
                for (var option : options) {
                    String suffix = valueType(option,"value");
                    require(OPTION_TYPES.contains(suffix) && compatible(type,suffix));
                    if (option.has("initialSelected")) {
                        require(option.get("initialSelected").isBoolean());
                        if (option.get("initialSelected").booleanValue()) selected++;
                    }
                }
                require(repeats || selected <= 1);
                if (release.coded(type)) codings(scope, true);
                scope.block("options","Q_ANSWER_OPTIONS","/answerOption");
            }
        }
        if (raw.has("initial")) {
            require(repeats || initial.size() == 1);
            for (var row : initial) {
                require(answerCompatible(raw, valueType(row, "value")));
                if (release == FhirRelease.R5) require(!row.path("valueQuantity").has("comparator"));
            }
            scope.block("initial","Q_INITIAL_VALUE","/initial");
        }
    }

    private static String valueType(JsonNode row, String prefix) {
        require(row.isObject());
        String suffix = null;
        for (var field : row.properties()) {
            if (!field.getKey().startsWith(prefix)) continue;
            require(suffix == null);
            suffix = field.getKey().substring(prefix.length());
            var v = field.getValue();
            switch (suffix) {
                case "Boolean" -> require(v.isBoolean());
                case "Integer" -> require(v.isIntegralNumber() && v.canConvertToInt());
                case "Decimal" -> require(v.isNumber());
                case "Date", "Time", "DateTime", "String", "Uri" -> text(v,8192);
                case "Coding", "Quantity", "Reference", "Attachment" -> require(v.isObject() && !v.isEmpty());
                default -> throw new IllegalArgumentException("invalid-answer");
            }
        }
        require(suffix != null);
        return suffix;
    }

    private static boolean compatible(String type, String suffix) {
        return switch (type) {
            case "choice" -> suffix.equals("Coding");
            case "open-choice" -> suffix.equals("Coding") || suffix.equals("String");
            case "text" -> suffix.equals("String");
            case "url" -> suffix.equals("Uri");
            case "group", "display" -> false;
            default -> suffix.equals(Character.toUpperCase(type.charAt(0)) + type.substring(1));
        };
    }

    // optionsOrString permits another response datatype. The listed options still match the item type.
    private static boolean answerCompatible(JsonNode item, String suffix) {
        return compatible(item.get("type").textValue(), suffix)
                || suffix.equals("String") && item.path("answerConstraint").asText().equals("optionsOrString");
    }

    /** Resolve references after indexing, including forward references. Never evaluate conditions. */
    private void checkDependencies() {
        for (var entry : links.entrySet()) {
            var raw = entry.getValue();
            var rules = array(raw,"enableWhen");
            if (raw.has("enableBehavior"))
                require(raw.has("enableWhen") && Set.of("all","any").contains(text(raw.get("enableBehavior"),3)));
            require(rules.size() <= 1 || raw.has("enableBehavior"));
            for (var rule : rules) {
                String ref = linkId(rule.path("question"));
                require(links.containsKey(ref));
                String type = links.get(ref).get("type").textValue();
                require(!type.equals("group") && !type.equals("display"));
                String op = text(rule.path("operator"),6);
                String answer = valueType(rule,"answer");
                require(OPERATORS.contains(op) && !answer.equals("Attachment") && !answer.equals("Uri"));
                require(op.equals("exists") ? answer.equals("Boolean") : answerCompatible(links.get(ref),answer));
                dependencies.get(entry.getKey()).add(ref);
            }
        }
        var done = new HashSet<String>();
        for (String link : links.keySet()) acyclic(link,new HashSet<>(),done);
    }

    private void acyclic(String link, Set<String> active, Set<String> done) {
        if (done.contains(link)) return;
        require(active.add(link));
        for (String dep : dependencies.get(link)) acyclic(dep,active,done);
        active.remove(link);
        done.add(link);
    }

    /** Keep untrusted fields at their original scope without duplicating nested item trees. */
    private final class Scope {
        final JsonNode raw;
        final ObjectNode target;
        final String id, pointer;
        boolean blocked, inactive, modifier, extension, primitive;

        Scope(JsonNode raw, ObjectNode target, String pointer) {
            this.raw = raw;
            this.target = target;
            this.id = target.get("id").textValue();
            this.pointer = pointer;
        }

        void loss(String property, String code, String suffix) {
            issues.add(new ConversionIssue(id,property,code,pointer + suffix,false));
        }

        void block(String property, String code, String suffix) {
            blocked = true;
            issues.add(new ConversionIssue(id,property,code,pointer + suffix,true));
        }

        void retain() {
            boolean root = target == model;
            var keys = root ? ROOT_FIELDS : ITEM_FIELDS;
            var fields = JSON.objectNode();
            boolean unknown = false;
            for (var e : raw.properties()) {
                if (e.getKey().equals("item")) continue;
                if (!keys.contains(e.getKey()) && !e.getKey().startsWith("_")
                        && !release.r5Field(root, e.getKey())) unknown = true;
                fields.set(e.getKey(),e.getValue());
            }
            String payload = fields.toString();
            require(payload.length() <= 65536);
            String property = root ? "constructs" : "constructIds";
            if (unknown) block(property,"Q_UNSUPPORTED_FIELD","");
            scan(fields,pointer);
            if (modifier) block(property,"Q_MODIFIER_EXTENSION","");
            if (extension) block(property,"Q_EXTENSION_UNRESOLVED","");
            if (primitive) block(property,"Q_PRIMITIVE_METADATA","");
            if (raw.has("enableWhen")) block(property,"Q_CONDITIONAL","/enableWhen");
            if (!root) {
                for (var ext : raw.path("extension")) {
                    if (!HIDDEN.equals(ext.path("url").textValue())) continue;
                    require(!target.has("hidden") && ext.path("valueBoolean").isBoolean());
                    target.put("hidden",ext.get("valueBoolean").booleanValue());
                    if (target.path("hidden").asBoolean()) block("hidden","Q_HIDDEN","/extension");
                }
            }
            String key = root ? "q-envelope" : "raw-" + id;
            var construct = constructs.addObject().put("id",key)
                    .put("namespace","urn:openehr-fhir-bridge:questionnaire-fields").put("version",release.version)
                    .put("required",blocked).put("modifier",modifier || inactive || raw.has("enableWhen") || raw.has("implicitRules"))
                    .put("preservation",blocked ? "unsupported" : "metadata").put("mediaType","application/json")
                    .put("payload",payload).put("sha256",Bridge.sha256(payload.getBytes(UTF_8)));
            locate(construct,pointer);
            if (!root) target.putArray("constructIds").add(key);
        }

        // Scan even inside primitive metadata, coding, option and initial values.
        // Diagnostic pointers never contain arbitrary input member names.
        void scan(JsonNode node, String path) {
            require(path.length() <= 2048 && (!node.isContainerNode() || !node.isEmpty()));
            if (node.isArray()) {
                for (int i = 0; i < node.size(); i++) scan(node.get(i),path + "/" + i);
            } else if (node.isObject()) {
                for (var field : node.properties()) {
                    require(!field.getValue().isNull());
                    String name = field.getKey();
                    String next = path + "/" + name.replace("~","~0").replace("/","~1");
                    if (name.equals("modifierExtension") || name.equals("extension")) {
                        if (name.equals("modifierExtension")) modifier = true;
                        else extension = true;
                        for (var ext : array(node,name)) {
                            uri(ext.path("url"));
                            long count = ext.properties().stream().filter(e -> e.getKey().startsWith("value")).count();
                            require(ext.has("extension") ? count == 0 : count == 1);
                        }
                    } else if (name.startsWith("_")) primitive = true;
                    else if (name.equals("valueExpression")) expression(node,field.getValue(),next);
                    if (field.getValue().isContainerNode()) scan(field.getValue(),next);
                }
            }
        }

        void expression(JsonNode ext, JsonNode value, String path) {
            block("expressions","Q_EXPRESSION_INERT","");
            String lang = text(value.path("language"),256);
            if (value.has("reference")) uri(value.get("reference"));
            if (!value.has("expression")) return; // A reference is never resolved as inline text.
            require(expressions.size() < 256);
            String exprId = "expr-" + expressions.size();
            String purpose = switch (ext.path("url").asText()) {
                case SDC + "calculatedExpression" -> "calculation";
                case SDC + "enableWhenExpression" -> "enablement";
                case SDC + "initialExpression" -> "initial";
                case SDC + "candidateExpression" -> "candidate";
                case SDC + "answerExpression" -> "constraint";
                default -> "other";
            };
            var expr = expressions.addObject().put("id",exprId).put("purpose",purpose)
                    .put("language",lang).put("version","unknown").put("required",true).put("executable",false)
                    .put("context",target == model ? "Questionnaire" : "Questionnaire.item")
                    .put("text",text(value.get("expression"),16384));
            locate(expr,path);
            if (target != model) target.withArray("expressionIds").add(exprId);
        }
    }

    private static void locate(ObjectNode row, String pointer) {
        row.putArray("sourceRefs").addObject().put("sourceId","q").put("syntax","json-pointer").put("pointer",pointer);
    }

    private static void label(ObjectNode node, String field, String value, String lang) {
        node.putArray(field).addObject().put("language",lang).put("text",value);
    }

    private static JsonNode array(JsonNode node, String field) {
        JsonNode value = node.path(field);
        require(value.isMissingNode() || value.isArray() && !value.isEmpty() && value.size() <= 256);
        return value;
    }

    private static boolean canonicalVersion(String version) {
        return version.matches("[A-Za-z0-9][A-Za-z0-9_.+-]{0,95}");
    }

    private static String language(JsonNode node) {
        String tag = text(node, 48);
        require(tag.matches("[A-Za-z]{2,8}(-[a-zA-Z0-9]{1,8})*"));
        try { new Locale.Builder().setLanguageTag(tag); }
        catch (IllformedLocaleException ex) { throw new IllegalArgumentException("invalid-language"); }
        return tag;
    }

    private static String linkId(JsonNode value) {
        String link = text(value,255);
        require(link.matches("(?U)\\S+( \\S+)*"));
        return link;
    }

    private static String uri(JsonNode value) {
        String uri = text(value,1024);
        require(uri.codePoints().noneMatch(c -> Character.isWhitespace(c) || Character.isSpaceChar(c)));
        return uri;
    }

    private static String text(JsonNode value, int limit) {
        require(value.isTextual());
        String text = value.textValue();
        require(!text.isBlank() && text.length() <= limit && text.codePoints().noneMatch(c ->
                Character.isISOControl(c) && c != '\r' && c != '\n' && c != '\t' || c == 0xfffe || c == 0xffff));
        return text;
    }

    private static void require(boolean ok) {
        if (!ok) throw new IllegalArgumentException("invalid-questionnaire");
    }
}
