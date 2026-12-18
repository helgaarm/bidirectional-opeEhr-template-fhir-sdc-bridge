import com.fasterxml.jackson.databind.node.JsonNodeFactory;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.nedap.archie.adl14.ADL14ConversionConfiguration;
import com.nedap.archie.adl14.ADL14Parser;
import com.nedap.archie.adlparser.ADLParseException;
import com.nedap.archie.aom.Archetype;
import com.nedap.archie.rminfo.ArchieRMInfoLookup;
import com.nedap.archie.rminfo.MetaModels;
import com.nedap.archie.rminfo.ReferenceModels;
import java.io.DataInputStream;
import java.io.OutputStream;
import java.io.PrintStream;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.HexFormat;
import java.util.List;
import java.util.TreeSet;
import java.util.regex.Pattern;

/** Structural check of a pinned archive only. No graph export, dependency lookup or term text output. */
public final class ArchieAudit {
    private static final Pattern MARKER = Pattern.compile(
            "(?s)^\\s*\\*.*\\([a-zA-Z]{2,3}(?:[-_][a-zA-Z]{2,4})?\\)\\s*$");

    private static String hash(byte[] bytes) throws Exception {
        return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(bytes));
    }

    private static void compareFields(Archetype source, ObjectNode row) throws Exception {
        if (!"1.4".equals(source.getAdlVersion())) throw new IllegalArgumentException();
        row.put("idHash", hash(source.getArchetypeId().getFullId().getBytes(StandardCharsets.UTF_8)));
        String original = source.getOriginalLanguage().getCodeString();
        if (!original.matches("[a-z]{2}")) throw new IllegalArgumentException();
        row.put("original", original);
        var tables = source.getTerminology().getTermDefinitions();
        for (var lang : List.of("nb", "nn", "no")) {
            var keys = new TreeSet<String>();
            int markers = 0;
            if (tables.containsKey(lang)) {
                for (var entry : tables.get(lang).entrySet()) {
                    // Archie merges ADL 1.4 constraint_definitions into the term dictionary.
                    var code = entry.getKey();
                    if (code.startsWith("ac")) continue;
                    if (!code.matches("at[0-9]+(?:\\.[0-9]+)*")) throw new IllegalArgumentException();
                    keys.add(code);
                    String text = entry.getValue().getText();
                    if (text != null && MARKER.matcher(text).matches()) markers++;
                }
            }
            row.put(lang, keys.size());
            if (!lang.equals("no")) row.put(lang + "Placeholders", markers);
            if (lang.equals("nb")) row.put("nbKeysSha256",
                    keys.isEmpty() ? "-" : hash(String.join("\n", keys).getBytes(StandardCharsets.UTF_8)));
        }
    }

    private static Archetype parse(String text, ObjectNode result, String view) throws Exception {
        var parser = new ADL14Parser(new MetaModels(new ReferenceModels(ArchieRMInfoLookup.getInstance()), null));
        parser.setLogEnabled(false);
        var settings = new ADL14ConversionConfiguration();
        settings.setAllowDuplicateFieldNames(false);
        settings.setRmRelease("1.1.0"); // Match the reader context. The source RM release is undeclared.
        Archetype source;
        try {
            source = parser.parse(text, settings);
        } catch (ADLParseException | RuntimeException error) {
            result.put(view, error.getClass().getSimpleName());
            return null;
        }
        if (!parser.getErrors().hasNoErrors() || parser.getTree().EOF() == null)
            throw new IllegalArgumentException();
        result.put(view, "parsed").put(view + "Warnings", parser.getErrors().getWarnings().size());
        return source;
    }

    private static boolean refused(byte[] data) {
        try {
            AdlReader.read("adl14", data);
            return false;
        } catch (Exception | StackOverflowError expected) {
            return true;
        }
    }

    private static ObjectNode check(byte[] bytes) throws Exception {
        var row = JsonNodeFactory.instance.objectNode().put("sha256", hash(bytes));
        String text = StandardCharsets.UTF_8.newDecoder().decode(ByteBuffer.wrap(bytes)).toString();
        if (!text.startsWith("\uFEFF")) throw new IllegalArgumentException();
        parse(text, row, "raw");
        row.put("rawRefused", refused(bytes));
        // A second diagnostic view only. Keep the original digest and exercise the unmodified reader twice.
        var source = parse(text.substring(1), row, "withoutBom");
        row.put("withoutBomRefused", refused(Arrays.copyOfRange(bytes, 3, bytes.length)));
        if (source != null) compareFields(source, row);
        return row;
    }

    public static void main(String[] args) throws Exception {
        var output = System.out;
        var discard = new PrintStream(OutputStream.nullOutputStream());
        System.setOut(discard);
        System.setErr(discard); // Parser diagnostics can contain source text.
        var input = new DataInputStream(System.in);
        for (int size; (size = input.readInt()) != 0;) {
            if (size < 1 || size > (1 << 20)) throw new IllegalArgumentException();
            byte[] bytes = new byte[size];
            input.readFully(bytes);
            output.println(check(bytes));
        }
        output.flush();
    }
}
