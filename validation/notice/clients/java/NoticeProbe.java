import org.openehr.bridge.JsonIO;

/** Exercise the Java examples' warning check without printing untrusted input. */
public final class NoticeProbe {
    private static final int MAX_BYTES = 8192;

    public static void main(String[] args) {
        try {
            if (args.length != 0) throw new IllegalArgumentException();
            byte[] raw = System.in.readNBytes(MAX_BYTES + 1);
            if (raw.length > MAX_BYTES) throw new IllegalArgumentException();
            var input = JsonIO.parse(raw);
            if (!input.isObject() || input.size() != 1) throw new IllegalArgumentException();
            System.out.print(BridgeNotice.requireCode(input.get("operationOutcome")) + "\n");
        } catch (Exception failure) {
            System.exit(1);
        }
    }
}
