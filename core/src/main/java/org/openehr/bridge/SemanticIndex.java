package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.JsonNodeFactory;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.net.URI;
import java.text.Normalizer;
import java.util.*;
import java.util.regex.Pattern;

import static org.openehr.bridge.ArchetypeReuse.*;

/** Discovery evidence for one pair of independent definitions. No term resolution or review decisions. */
public final class SemanticIndex {
    private static final JsonNodeFactory JSON = JsonNodeFactory.instance;
    private static final Set<String> ROW_BLOCKERS = Set.of("UNSCOPED_SOURCE","UNSUPPORTED_SOURCE_CONTEXT",
            "UNSUPPORTED_GROUP","UNSCOPED_TARGET");
    private static final Pattern WORD = Pattern.compile("[\\p{L}\\p{N}][\\p{L}\\p{M}\\p{N}]*");

    private final ObjectNode index = JSON.objectNode();
    private final ArrayNode losses = JSON.arrayNode();

    private SemanticIndex() {}

    /** Definition and canonical hashes use the same byte snapshots as the Milestone 3 planner. */
    public static ObjectNode build(byte[] questionnaire, byte[] webTemplate) {
        byte[] q = snapshot(questionnaire), wt = snapshot(webTemplate);
        var run = new SemanticIndex();
        run.questions(FhirR4Importer.importQuestionnaire(q), JsonIO.parseDefinition(q));
        run.elements(WebTemplateImporter.importTemplate(wt), JsonIO.parseWebTemplate(wt));
        for (String code : List.of("CLINICAL_INTENT_UNVERIFIED","TERMINOLOGY_UNVERIFIED",
                "SUBJECT_AND_EVENT_CONTEXT_UNRESOLVED","VALUE_EXISTENCE_AND_MISSINGNESS_UNRESOLVED"))
            run.loss("webTemplate","",code);
        run.index.set("losses",run.losses);
        if (Conversions.compact(run.index).length > JsonIO.MAX_BYTES)
            throw new IllegalArgumentException("semantic-index-limit");
        return run.index;
    }

    private static byte[] snapshot(byte[] bytes) {
        if (bytes == null || bytes.length > 256 * 1024) throw new IllegalArgumentException("semantic-input-limit");
        return bytes.clone();
    }

    private void questions(FhirR4Importer.Result form, JsonNode raw) {
        imported("questionnaire",form.issues());
        var origin = form.model().at("/sources/0");
        var lock = lock(form.model()).put("fhirVersion",origin.get("version").textValue());
        if (origin.has("canonical")) {
            safeIdentifier(origin, "canonical");
            lock.set("url",origin.get("canonical"));
        }
        if (origin.has("artifactVersion")) lock.set("version",origin.get("artifactVersion"));
        index.set("source",lock);
        var questions = index.putArray("questions");
        var blocked = JSON.arrayNode();
        if (!absolute(lock.path("url")) || !lock.has("version"))
            blocked.add("UNSCOPED_SOURCE");
        var context = unaccountedContext(form, raw);
        imported("questionnaire", context);
        if (!context.isEmpty() || !form.excluded().isEmpty()
                || raw.properties().stream().anyMatch(e -> !ROOT_FIELDS.contains(e.getKey())))
            blocked.add("UNSUPPORTED_SOURCE_CONTEXT");
        for (var code : blocked) loss("questionnaire","",code.textValue());

        var items = form.model().at("/form/items");
        var byId = byId(items);
        boolean codedGroups = false;
        for (var item : items) {
            if ("group".equals(item.path("kind").textValue()) && item.has("concepts")) {
                loss("questionnaire",pointer(item),"UNSUPPORTED_GROUP");
                codedGroups = true;
            }
        }
        if (codedGroups) blocked.add("UNSUPPORTED_GROUP");
        for (var item : items) {
            if (!"question".equals(item.path("kind").textValue())) continue;
            var selector = formScope(item).put("questionnaireSha256",lock.get("sha256").textValue())
                    .put("type",item.get("answerType").textValue());
            var concept = item.at("/concepts/0");
            if (item.path("concepts").size() == 1 && completeCode(concept)) {
                safeIdentifier(concept, "system");
                var code = selector.putObject("code");
                for (String key : List.of("system","version","code")) code.set(key,concept.get(key));
            } else loss("questionnaire",pointer(item),"AMBIGUOUS_OR_INCOMPLETE_CODE");
            var groups = selector.putArray("groups");
            for (var parent : ancestors(item,byId)) groups.add(formScope(parent));
            // A missing caption gets a placeholder in the canonical graph. Never score that placeholder.
            var labels = raw.at(pointer(item)).has("text") ? item.get("labels") : JSON.arrayNode();
            var row = row(questions,item,labels,blocked);
            row.set("source",selector);
        }
    }

    private void elements(WebTemplateImporter.Result template, JsonNode raw) {
        imported("webTemplate",template.issues());
        var model = template.model();
        var origin = model.at("/sources/0");
        var nodes = model.at("/clinical/nodes");
        var root = nodes.get(0);
        var lock = lock(model).put("webTemplateVersion",origin.get("version").textValue())
                .put("templateId",origin.get("artifactId").textValue());
        if (root.has("archetypeId")) lock.set("compositionArchetypeId",root.get("archetypeId"));
        index.set("target",lock);
        var elements = index.putArray("elements");
        var blocked = JSON.arrayNode();
        if (!lock.path("compositionArchetypeId").asText().matches("openEHR-EHR-COMPOSITION\\." + ARCHETYPE)) {
            blocked.add("UNSCOPED_TARGET");
            loss("webTemplate",pointer(root),"UNSCOPED_TARGET");
        }

        // Walk only value bindings. A clinical node alone may be prohibited or behind an omitted ancestor.
        var byId = byId(nodes);
        for (var node : nodes) {
            if (node.has("quantity")) loss("webTemplate",pointer(node),"QUANTITY_DOMAIN_UNVERIFIED");
            if ("DV_COUNT".equals(node.path("rmClass").textValue()))
                loss("webTemplate",pointer(node),"COUNT_DOMAIN_NARROWER");
        }
        for (var binding : model.path("bindings")) {
            if (!"value".equals(binding.path("property").textValue())) continue;
            var node = byId.get(binding.at("/sourceRefs/0").textValue());
            var parents = ancestors(node,byId);
            parents.removeFirst(); // WT importer guarantees a single COMPOSITION root.
            String problem = scopeProblem(node,parents);
            if (problem != null) {
                loss("webTemplate",pointer(node),problem);
                continue;
            }
            var selector = clinicalScope(node).put("path",node.get("path").textValue())
                    .put("archetypeId",parents.getFirst().get("archetypeId").textValue());
            var groups = selector.putArray("groups");
            for (var parent : parents) groups.add(clinicalScope(parent));
            var row = row(elements,node,node.get("labels"),blocked);
            row.set("target",selector);
            if (node.has("quantity")) row.set("quantity",node.get("quantity"));
            var descriptions = raw.at(pointer(node)).get("localizedDescriptions");
            if (descriptions != null) row.set("localizedDescriptions",descriptions);
        }
    }

    /** Use freshly built rows only. Sibling conflicts and completeness require whole-plan replay in M3. */
    public static ArrayNode blockers(JsonNode question, JsonNode element) {
        var source = question.path("source");
        var target = element.path("target");
        var reasons = JSON.arrayNode();
        if (!question.path("blockers").isArray() || !element.path("blockers").isArray()
                || !source.path("groups").isArray() || !target.path("groups").isArray())
            throw new IllegalArgumentException("invalid-semantic-row");
        for (var row : List.of(question,element)) {
            for (var reason : row.get("blockers")) {
                if (!ROW_BLOCKERS.contains(reason.asText())) throw new IllegalArgumentException("invalid-semantic-row");
                reasons.add(reason);
            }
        }
        if (!completeCode(source.path("code"))) reasons.add("AMBIGUOUS_OR_INCOMPLETE_CODE");
        if (!target.path("rmClass").asText().equals(TYPES.get(source.path("type").asText())))
            reasons.add("DATATYPE_MISMATCH");
        var form = source.get("groups");
        var clinical = target.get("groups");
        boolean counts = occurrences(source,target);
        if (clinical.isEmpty() || clinical.size() > 2 || form.size() != clinical.size()) reasons.add("CONTEXT_MISMATCH");
        else for (int i = 0; i < form.size(); i++) counts &= occurrences(form.get(i),clinical.get(i));
        if (!counts) reasons.add("OCCURRENCE_MISMATCH");
        return reasons;
    }

    private static boolean occurrences(JsonNode item, JsonNode node) {
        var bounds = node.path("occurrences");
        var max = bounds.path("max");
        return item.path("required").isBoolean() && item.path("repeats").isBoolean()
                && bounds.path("min").isInt() && bounds.get("min").intValue() == (item.get("required").booleanValue() ? 1 : 0)
                && (item.path("repeats").asBoolean() ? max.isNull() : max.isInt() && max.intValue() == 1);
    }

    /** Integer token Dice similarity for discovery only. Target aliases never alter structural checks. */
    public static int lexicalScore(JsonNode question, JsonNode element, JsonNode synonyms) {
        var phrases = new ArrayList<Set<String>>();
        for (var label : question.path("labels")) phrases.add(tokens(label.get("text").textValue()));
        int best = 0;
        for (var label : element.path("labels"))
            best = Math.max(best,score(phrases,label.get("text").textValue(),100));
        for (var description : element.path("localizedDescriptions"))
            best = Math.max(best,score(phrases,description.textValue(),75));
        if (synonyms != null && !synonyms.isMissingNode() && !synonyms.isNull()) {
            if (!synonyms.isArray() || synonyms.size() > 16)
                throw new IllegalArgumentException("invalid-semantic-aliases");
            for (var alias : synonyms) {
                String text = alias.textValue();
                if (text == null || text.length() > 512 || text.codePointCount(0,text.length()) > 256 || text.isBlank())
                    throw new IllegalArgumentException("invalid-semantic-aliases");
                best = Math.max(best,score(phrases,text,100));
            }
        }
        return best;
    }

    private static int score(List<Set<String>> phrases, String text, int scale) {
        var target = tokens(text);
        if (target.isEmpty()) return 0;
        int best = 0;
        for (var source : phrases) {
            int common = 0;
            for (var word : source) if (target.contains(word)) common++;
            best = Math.max(best,2 * scale * common / (source.size() + target.size()));
        }
        return best;
    }

    private static Set<String> tokens(String text) {
        var words = new HashSet<String>();
        var lower = new StringBuilder(text.length());
        Normalizer.normalize(text,Normalizer.Form.NFC).codePoints().map(Character::toLowerCase)
                .forEach(lower::appendCodePoint);
        var matcher = WORD.matcher(lower);
        while (matcher.find()) words.add(matcher.group());
        return words;
    }

    private static ObjectNode row(ArrayNode rows, JsonNode node, JsonNode labels, ArrayNode blockers) {
        var row = rows.addObject().put("pointer",pointer(node)).put("label",labels.at("/0/text").asText());
        row.set("labels",labels);
        row.set("blockers",blockers.deepCopy());
        return row;
    }

    private static ObjectNode lock(JsonNode model) {
        return JSON.objectNode().put("sha256",model.at("/sources/0/sha256").textValue())
                .put("modelSha256",Bridge.sha256(Conversions.compact(model)));
    }

    private static Map<String,JsonNode> byId(JsonNode nodes) {
        var map = new HashMap<String,JsonNode>();
        for (var node : nodes) map.put(node.get("id").textValue(),node);
        return map;
    }

    private static String pointer(JsonNode node) { return node.at("/sourceRefs/0/pointer").textValue(); }

    // Suppress credentials or query secrets before copying any identifiers into discovery.
    private static void safeIdentifier(JsonNode parent, String field) {
        try {
            URI uri = URI.create(parent.get(field).textValue());
            if (uri.isAbsolute()) SemanticTerminology.uri(parent, field);
            else if (uri.getRawAuthority() != null || uri.getRawQuery() != null || uri.getRawFragment() != null)
                throw new IllegalArgumentException();
        } catch (IllegalArgumentException ex) { throw new IllegalArgumentException("UNSAFE_IDENTIFIER"); }
    }

    private static boolean absolute(JsonNode node) {
        try { return node.isTextual() && URI.create(node.textValue()).isAbsolute(); }
        catch (IllegalArgumentException ex) { return false; }
    }

    private static boolean completeCode(JsonNode concept) {
        return absolute(concept.path("system")) && concept.path("version").isTextual()
                && !concept.get("version").textValue().isBlank() && concept.path("code").isTextual()
                && !concept.get("code").textValue().isBlank();
    }

    private void imported(String document, List<ConversionIssue> issues) {
        for (var issue : issues) loss(document,issue.pointer(),issue.code())
                .put("sourceId",issue.sourceId()).put("property",issue.property()).put("required",issue.required());
    }

    private ObjectNode loss(String document, String pointer, String code) {
        return losses.addObject().put("document",document).put("pointer",pointer).put("code",code);
    }
}
