package org.openehr.bridge;

import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.StreamReadConstraints;
import com.fasterxml.jackson.core.StreamReadFeature;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.networknt.schema.SchemaRegistry;
import com.networknt.schema.SchemaRegistryConfig;
import com.networknt.schema.dialect.Dialects;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.util.List;
import java.util.Map;

/** Checks document shape only. The schema directory is trusted deployment configuration. */
public final class SchemaChecks {
    private static final int MAX_SCHEMA_BYTES = 256 * 1024;
    private static final Map<String, String> SCHEMAS = Map.ofEntries(
            Map.entry("model", "canonical-model"), Map.entry("registry", "mapping-registry"),
            Map.entry("report", "conversion-report"), Map.entry("conversion", "conversion-result"),
            Map.entry("reverse", "reverse-result"), Map.entry("versioned-reverse", "versioned-reverse-result"),
            Map.entry("semantic-catalog", "semantic-catalog"), Map.entry("semantic-review", "semantic-review"),
            Map.entry("semantic-discovery", "semantic-discovery"), Map.entry("authoring", "authoring-model"),
            Map.entry("clinical-sample", "clinical-sample"), Map.entry("scoped-manifest", "scoped-manifest"),
            Map.entry("absence-manifest", "absence-manifest"), Map.entry("absence-context", "absence-context"),
            Map.entry("absence-execution", "absence-execution"),
            Map.entry("mapping-package", "workbench-mapping-package"),
            Map.entry("mapping-revision", "workbench-mapping-revision"),
            Map.entry("mapping-evidence", "workbench-mapping-evidence"),
            Map.entry("mapping-plan", "workbench-mapping-plan"),
            Map.entry("mapping-request", "workbench-mapping-request"),
            Map.entry("mapping-result", "workbench-mapping-result"),
            Map.entry("mapping-target", "workbench-mapping-target"));
    private static final ObjectMapper READER = new ObjectMapper(JsonFactory.builder()
            .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
            .streamReadConstraints(StreamReadConstraints.builder().maxNestingDepth(64).build())
            .build()).enable(DeserializationFeature.FAIL_ON_TRAILING_TOKENS);

    private SchemaChecks() {}

    /** Validate a bounded, already parsed JSON tree. An empty list means only that its shape passed. */
    public static List<String> validate(String kind, JsonNode input) {
        String name = kind == null ? null : SCHEMAS.get(kind);
        if (name == null) return List.of("schema:unknown-kind");
        if (input == null) return List.of("schema:" + kind + ":missing-input");
        if ("authoring".equals(kind) && ClinicalRules.applies(input)) name = "clinical-model";
        try {
            JsonNode document = readSchema(name);
            var registry = SchemaRegistry.withDialect(Dialects.getDraft202012(), builder -> builder
                    .schemaLoader(loader -> loader.block(uri -> true))
                    .schemaRegistryConfig(SchemaRegistryConfig.builder().failFast(true).build()));
            var schema = registry.getSchema(document);
            schema.initializeValidators();
            var errors = schema.validate(input);
            if (errors.isEmpty()) return List.of();

            // Never expose messages, instance values, user-chosen property names or file paths.
            var error = errors.getFirst();
            return List.of("schema:" + kind + ":" + error.getKeyword() + ":" + error.getEvaluationPath());
        } catch (IOException | RuntimeException ex) {
            return List.of("schema:" + kind + ":unavailable");
        }
    }

    private static JsonNode readSchema(String name) throws IOException {
        var dir = Path.of(System.getProperty("bridge.schemas", "schemas"));
        var file = dir.resolve(name + ".schema.json");
        if (!Files.isRegularFile(file, LinkOption.NOFOLLOW_LINKS)) throw new IOException();
        try (var in = Files.newInputStream(file, LinkOption.NOFOLLOW_LINKS)) {
            byte[] bytes = in.readNBytes(MAX_SCHEMA_BYTES + 1);
            if (bytes.length > MAX_SCHEMA_BYTES) throw new IOException();
            var document = READER.readTree(bytes);
            String version = switch (name) {
                case "authoring-model" -> "0.2.0";
                case "clinical-model", "clinical-sample" -> ClinicalRules.VERSION;
                case "scoped-manifest", "absence-manifest", "absence-context", "absence-execution" -> "1.0.0";
                default -> name.startsWith("workbench-mapping-") ? "1.0.0" : "0.1.0";
            };
            String id = "urn:openehr-fhir-bridge:" + name + ":" + version;
            if (!id.equals(document.path("$id").textValue())
                    || !Dialects.getDraft202012().getId().equals(document.path("$schema").textValue())
                    || !"object".equals(document.path("type").textValue())
                    || !document.path("required").isArray() || document.path("required").isEmpty()) {
                throw new IOException();
            }
            return document;
        }
    }
}
