package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.time.LocalDate;
import java.util.*;

import static org.openehr.bridge.SemanticBridge.require;

/** File identities and binding assertions. Paths are inert keys, never queries or file names. */
final class SemanticCatalog {
    record Template(byte[] bytes, String digest, String templateId, Map<String, JsonNode> bindings) {}
    final ObjectNode header;
    final List<Template> templates = new ArrayList<>();

    SemanticCatalog(byte[] raw, List<byte[]> supplied) {
        byte[] catalog = snapshot(raw, JsonIO.MAX_BYTES);
        JsonNode config = checked("semantic-catalog", catalog);
        date(config.get("effectiveFrom"));
        header = ((ObjectNode) config).deepCopy();
        header.remove("templates");
        header.put("sha256", Bridge.sha256(catalog));
        require(supplied != null && config.get("templates").size() == supplied.size(), "TEMPLATE_COUNT");
        Map<String,byte[]> files = new HashMap<>();
        for (byte[] file : supplied) {
            byte[] bytes = snapshot(file, 256 * 1024);
            require(files.put(Bridge.sha256(bytes), bytes) == null, "DUPLICATE_TEMPLATE");
        }
        var ids = new HashSet<String>();
        for (var entry : config.get("templates")) {
            String digest = entry.get("sha256").textValue();
            byte[] bytes = files.remove(digest);
            require(bytes != null, "TEMPLATE_LOCK_MISMATCH");
            String id = entry.get("templateId").textValue();
            require(ids.add(id), "DUPLICATE_TEMPLATE_ID");
            Map<String, JsonNode> bindings = new LinkedHashMap<>();
            for (var binding : entry.get("bindings")) {
                String path = binding.get("path").textValue();
                require(bindings.put(path, binding) == null, "DUPLICATE_CATALOG_PATH");
                if (binding.has("concept"))
                    require(SemanticTerminology.validCoding(binding.get("concept")), "INVALID_CATALOG_CONCEPT");
            }
            templates.add(new Template(bytes, digest, id, bindings));
        }
    }

    static byte[] snapshot(byte[] bytes, int max) {
        require(bytes != null && bytes.length > 0 && bytes.length <= max, "SEMANTIC_INPUT_LIMIT");
        return bytes.clone();
    }

    static JsonNode checked(String kind, byte[] bytes) {
        var document = JsonIO.parse(bytes);
        require(SchemaChecks.validate(kind, document).isEmpty(),
                kind.equals("semantic-catalog") ? "INVALID_CATALOG" : "INVALID_REVIEW");
        plain(document);
        return document;
    }

    private static void plain(JsonNode node) {
        if (node.isTextual()) {
            String s = node.textValue();
            require(s.equals(s.strip()) && s.codePoints().noneMatch(c -> Character.isISOControl(c)
                    || Character.getType(c) == Character.FORMAT || c == 0x2028 || c == 0x2029)
                    && s.codePoints().anyMatch(c -> !Character.isSpaceChar(c)), "INVALID_REVIEW_TEXT");
        } else if (node.isContainerNode()) node.forEach(SemanticCatalog::plain);
    }

    static LocalDate date(JsonNode node) {
        try {
            var date = LocalDate.parse(node.textValue());
            if (date.getYear() > 0) return date;
        } catch (java.time.DateTimeException ignored) { /* fixed error below */ }
        throw new IllegalArgumentException("INVALID_REVIEW_DATE");
    }
}
