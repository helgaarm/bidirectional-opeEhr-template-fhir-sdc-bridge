package org.openehr.bridge;

import com.fasterxml.jackson.core.*;
import com.fasterxml.jackson.databind.*;
import java.io.IOException;
import java.nio.file.*;
import java.nio.charset.*;
import java.nio.ByteBuffer;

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
    public static JsonNode parse(byte[] bytes) {
        if(bytes.length > MAX_BYTES)throw new IllegalArgumentException("input-limit");
        try {
            String text=StandardCharsets.UTF_8.newDecoder().onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT).decode(ByteBuffer.wrap(bytes)).toString();
            JsonNode result=MAPPER.readTree(text);
            if(result==null || result.isMissingNode())throw new IllegalArgumentException("empty-input");
            integerTokens(result);
            return result;
        } catch(Exception e) { throw new IllegalArgumentException("invalid-json"); }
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
