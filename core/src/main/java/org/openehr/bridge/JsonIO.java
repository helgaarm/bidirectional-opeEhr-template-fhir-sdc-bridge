package org.openehr.bridge;

import com.fasterxml.jackson.core.*;
import com.fasterxml.jackson.databind.*;
import java.io.IOException;
import java.nio.file.*;
import java.nio.charset.*;
import java.nio.ByteBuffer;
import com.fasterxml.jackson.databind.cfg.JsonNodeFeature;

/** Bounded local JSON, with duplicate fields and trailing tokens rejected. */
public final class JsonIO {
    private JsonIO() {}
    public static final int MAX_BYTES = 1024 * 1024;
    public static final ObjectMapper MAPPER = new ObjectMapper(JsonFactory.builder()
        .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
        .streamReadConstraints(StreamReadConstraints.builder().maxNestingDepth(48)
            .maxStringLength(65536).maxNumberLength(128).build()).build())
        .enable(DeserializationFeature.FAIL_ON_TRAILING_TOKENS)
        .enable(DeserializationFeature.USE_BIG_DECIMAL_FOR_FLOATS);
    private static final ObjectMapper DEFINITION_READER = MAPPER.copy()
        .configure(JsonNodeFeature.STRIP_TRAILING_BIGDECIMAL_ZEROES, false);
    public static JsonNode parse(byte[] bytes) {
        JsonNode result = parseWith(bytes, MAPPER);
        try { integerTokens(result); }
        catch (RuntimeException ex) { throw new IllegalArgumentException("invalid-json"); }
        return result;
    }
    /** WT constraints use decimal JSON tokens. Keep their exact decimal value and scale. */
    public static JsonNode parseWebTemplate(byte[] bytes) {
        return parseDefinition(bytes);
    }
    /** Decimal constraints in source definitions retain scale. Counts are checked by the adapter. */
    public static JsonNode parseDefinition(byte[] bytes) {
        JsonNode result=parseWith(bytes, DEFINITION_READER);
        decimalBudget(result);
        return result;
    }
    private static void decimalBudget(JsonNode value) {
        if(value.isFloatingPointNumber()) {
            var decimal=value.decimalValue();
            if(decimal.precision()>128 || decimal.scale() < -128 || decimal.scale()>128)
                throw new IllegalArgumentException("decimal-limit");
        }
        if(value.isContainerNode())value.forEach(JsonIO::decimalBudget);
    }
    private static JsonNode parseWith(byte[] bytes, ObjectMapper reader) {
        if(bytes == null)throw new IllegalArgumentException("invalid-json");
        if(bytes.length > MAX_BYTES)throw new IllegalArgumentException("input-limit");
        try {
            String text=StandardCharsets.UTF_8.newDecoder().onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT).decode(ByteBuffer.wrap(bytes)).toString();
            JsonNode result=reader.readTree(text);
            if(result==null || result.isMissingNode())throw new IllegalArgumentException("empty-input");
            unicode(result);
            return result;
        } catch(Exception e) { throw new IllegalArgumentException("invalid-json"); }
    }
    private static void unicode(JsonNode node) throws CharacterCodingException {
        if(node.isTextual())checkUnicode(node.textValue());
        if(node.isObject()) {
            for (var field:node.properties()) { checkUnicode(field.getKey()); unicode(field.getValue()); }
        } else if(node.isArray()) for(var child:node)unicode(child);
    }
    private static void checkUnicode(String value) throws CharacterCodingException {
        StandardCharsets.UTF_8.newEncoder().onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT).encode(java.nio.CharBuffer.wrap(value));
    }
    private static void integerTokens(JsonNode value) {
        if(value.isFloatingPointNumber())throw new IllegalArgumentException("integer-token-required");
        if(value.isContainerNode())value.forEach(JsonIO::integerTokens);
    }
    public static byte[] read(Path path) throws IOException {
        if(!Files.isRegularFile(path,LinkOption.NOFOLLOW_LINKS) || Files.isSymbolicLink(path) || Files.size(path)>MAX_BYTES)
            throw new IOException("invalid-input-file");
        try(var stream=Files.newInputStream(path,LinkOption.NOFOLLOW_LINKS)) {
            byte[] bytes=stream.readNBytes(MAX_BYTES+1);
            if(bytes.length>MAX_BYTES)throw new IOException("input-limit");
            return bytes;
        }
    }
}
