package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.JsonNodeFactory;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.net.URI;
import java.util.*;

/** Offline, directional question-concept evidence. Neither a terminology service nor an approval. */
public final class SemanticTerminology {
    private static final JsonNodeFactory JSON = JsonNodeFactory.instance;
    private static final Set<String> RELATIONS = Set.of("equal","equivalent","relatedto","wider","subsumes",
            "narrower","specializes","inexact","unmatched","disjoint");

    private record Coding(String system, String version, String code) {
        ObjectNode json() {
            return JSON.objectNode().put("system",system).put("version",version).put("code",code);
        }
    }

    // Gather every assertion for the scope before comparing a requested target code.
    private record Scope(Coding source, String targetSystem, String targetVersion) {
        boolean sameSystemsAndSourceCode(Coding from, Coding to) {
            return source.system.equals(from.system) && source.code.equals(from.code) && targetSystem.equals(to.system);
        }
    }
    private record Claim(String pointer, String code, String equivalence, boolean dependsOn, boolean product) {
        boolean negative() {
            return "disjoint".equals(equivalence) || "unmatched".equals(equivalence);
        }
        void describe(ObjectNode out) {
            if (code != null) out.put("mappedCode",code);
            if (equivalence != null) out.put("equivalence",equivalence);
            if (dependsOn) out.put("dependsOn",true);
            if (product) out.put("product",true);
        }
    }

    private final Map<Scope,List<Claim>> claims = new HashMap<>();
    private final ObjectNode provenance;

    private SemanticTerminology(ObjectNode provenance) {
        this.provenance = provenance;
    }

    /** Null means no map. Malformed or unsupported resources fail as a whole. */
    public static SemanticTerminology parse(byte[] map) {
        if (map == null) return new SemanticTerminology(null);
        if (map.length > 256 * 1024) throw new IllegalArgumentException("concept-map-limit");
        byte[] snapshot = map.clone();
        var raw = JsonIO.parse(snapshot);
        fields(raw,"resourceType","url","version","name","status","experimental","group");
        require("ConceptMap".equals(raw.path("resourceType").textValue()));
        String status = text(raw,"status",16);
        require(status.equals("draft") || status.equals("active"));
        if (raw.has("name")) text(raw,"name",255);
        if (raw.has("experimental")) require(raw.get("experimental").isBoolean());
        var provenance = JSON.objectNode().put("fhirVersion","4.0.1").put("url",uri(raw,"url"))
                .put("version",version(raw,"version")).put("status",status).put("sha256",Bridge.sha256(snapshot));
        if (raw.has("experimental")) provenance.put("experimental",raw.get("experimental").booleanValue());
        var result = new SemanticTerminology(provenance);
        var groups = array(raw,"group",32);
        int count = 0;
        for (int i = 0; i < groups.size(); i++) {
            var group = groups.get(i);
            fields(group,"source","sourceVersion","target","targetVersion","element");
            String source = uri(group,"source"), sourceVersion = version(group,"sourceVersion");
            String target = uri(group,"target"), targetVersion = version(group,"targetVersion");
            var elements = array(group,"element",256);
            count += elements.size();
            require(count <= 256);
            for (int j = 0; j < elements.size(); j++) {
                var element = elements.get(j);
                fields(element,"code","display","target");
                var key = new Scope(new Coding(source,sourceVersion,code(element)),target,targetVersion);
                result.index(key,element,"/group/" + i + "/element/" + j);
            }
        }
        return result;
    }

    private void index(Scope key, JsonNode element, String pointer) {
        var rows = claims.computeIfAbsent(key,k -> new ArrayList<>());
        if (!element.has("target")) {
            // Keep incomplete elements so a second row cannot silently replace them.
            rows.add(new Claim(pointer,null,null,false,false));
        } else {
            var targets = array(element,"target",16);
            for (int i = 0; i < targets.size(); i++) {
                var target = targets.get(i);
                fields(target,"code","display","equivalence","comment","dependsOn","product");
                String relation = text(target,"equivalence",16);
                require(RELATIONS.contains(relation));
                if (target.has("comment") || relation.equals("narrower") || relation.equals("inexact"))
                    text(target,"comment",2048); // R4 cmd-1
                boolean unmatched = relation.equals("unmatched");
                if (unmatched) require(!target.has("code"));
                rows.add(new Claim(pointer + "/target/" + i,unmatched ? null : code(target),relation,
                        conditions(target,"dependsOn"),conditions(target,"product")));
            }
        }
        require(rows.size() <= 16);
    }

    private static boolean conditions(JsonNode target, String key) {
        if (!target.has(key)) return false;
        for (var condition : array(target,key,16)) {
            fields(condition,"property","system","value","display");
            uri(condition,"property");
            if (condition.has("system")) uri(condition,"system");
            text(condition,"value",1024);
        }
        return true;
    }

    /** Missing or unsupported Coding inputs cannot provide identity or select a map row. */
    public ObjectNode evidence(JsonNode source, JsonNode target) {
        var out = JSON.objectNode().put("direction","source-to-target").put("trust","untrusted");
        Coding from = coding(source), to = coding(target);
        if (from != null) out.set("source",from.json());
        if (to != null) out.set("target",to.json());
        if (from == null || to == null) return result(out,"unresolved","INCOMPLETE_CODING");
        var rows = claims.get(new Scope(from,to.system,to.version));
        if (rows == null) {
            if (from.equals(to)) return result(out,"identity","EXACT_CODING");
            // Compare without versions for diagnostics only. Never select an out-of-scope claim.
            if ((from.system.equals(to.system) && from.code.equals(to.code))
                    || claims.keySet().stream().anyMatch(key -> key.sameSystemsAndSourceCode(from,to)))
                return result(out,"unresolved","VERSION_MISMATCH");
            return result(out,"unresolved",provenance == null ? "NO_MAP" : "NO_SCOPED_ROW");
        }
        var origin = provenance.deepCopy();
        out.set("provenance",origin);
        if (rows.size() > 1) {
            var alternatives = out.putArray("alternatives");
            for (var row : rows) row.describe(alternatives.addObject().put("pointer",row.pointer));
            for (var negative : rows) if (negative.negative()) {
                for (var other : rows) {
                    if (other.code != null && !other.negative()
                            && (negative.code == null || negative.code.equals(other.code)))
                        return result(out,"conflict","CONTRADICTORY_ROWS");
                }
            }
            return result(out,"ambiguous","MULTIPLE_ROWS");
        }
        var row = rows.getFirst();
        origin.put("pointer",row.pointer);
        row.describe(out);
        if (row.equivalence == null) return result(out,"unresolved","INCOMPLETE_ELEMENT");
        if (row.dependsOn || row.product) return result(out,"unresolved","CONTEXT_REQUIRED");
        if (row.code != null && !to.code.equals(row.code))
            return result(out,from.equals(to) ? "conflict" : "unresolved","OTHER_TARGET");
        if (row.negative()) return result(out,"conflict","NEGATIVE_ASSERTION");
        if (row.equivalence.equals("equal") || row.equivalence.equals("equivalent"))
            return result(out,"equivalent","DIRECT_EQUIVALENCE");
        return result(out,"related","WEAKER_RELATION");
    }

    private static ObjectNode result(ObjectNode out, String kind, String reason) {
        return out.put("kind",kind).put("reason",reason);
    }

    static boolean validCoding(JsonNode node) {
        return coding(node) != null;
    }

    private static Coding coding(JsonNode node) {
        if (node == null || !node.isObject()) return null;
        try {
            fields(node,"system","version","code","display");
            return new Coding(uri(node,"system"),version(node,"version"),code(node));
        } catch (IllegalArgumentException ex) {
            return null;
        }
    }

    private static void fields(JsonNode node, String... allowed) {
        var keys = Set.of(allowed);
        require(node.isObject() && node.size() <= keys.size()
                && node.properties().stream().allMatch(field -> keys.contains(field.getKey())));
        if (node.has("display")) text(node,"display",2048);
    }

    private static JsonNode array(JsonNode node, String key, int limit) {
        var values = node.path(key);
        require(values.isArray() && !values.isEmpty() && values.size() <= limit);
        return values;
    }

    private static String text(JsonNode node, String key, int limit) {
        var value = node.path(key);
        require(value.isTextual());
        String raw = value.textValue();
        require(raw.length() <= limit && raw.codePoints().anyMatch(c -> !Character.isWhitespace(c)
                && !Character.isSpaceChar(c)) && raw.codePoints().noneMatch(c -> Character.isISOControl(c)
                || Character.getType(c) == Character.FORMAT || Character.getType(c) == Character.SURROGATE
                || c == 0x2028 || c == 0x2029 || c == 0xfffe || c == 0xffff));
        return raw;
    }

    private static String version(JsonNode node, String key) {
        String value = text(node,key,96);
        require(value.matches("[A-Za-z0-9][A-Za-z0-9_.+-]*"));
        return value;
    }

    private static String code(JsonNode node) {
        String value = text(node,"code",256);
        require(value.matches("(?U)\\S+( \\S+)*"));
        return value;
    }

    // Parse identifiers only. No URL, DNS, canonical or terminology resolution.
    static String uri(JsonNode node, String key) {
        String value = text(node,key,1024);
        URI uri;
        try { uri = URI.create(value); }
        catch (IllegalArgumentException ex) { throw new IllegalArgumentException("invalid-concept-map"); }
        boolean web = "https".equals(uri.getScheme()) || "http".equals(uri.getScheme());
        boolean urn = "urn".equals(uri.getScheme()) && uri.getRawSchemeSpecificPart().matches("[A-Za-z0-9-]+:.+");
        require((web && uri.getHost() != null || urn) && uri.getRawUserInfo() == null
                && uri.getRawFragment() == null && !value.contains("?"));
        return value;
    }

    private static void require(boolean valid) {
        if (!valid) throw new IllegalArgumentException("invalid-concept-map");
    }
}
