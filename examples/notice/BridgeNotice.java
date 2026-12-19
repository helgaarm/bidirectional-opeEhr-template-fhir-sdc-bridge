import com.fasterxml.jackson.databind.JsonNode;
import org.openehr.bridge.ConversionWarning;

/** Recognize the complete bridge warning before exposing its fixed code. */
public final class BridgeNotice {
    private BridgeNotice() {}

    public static String requireCode(JsonNode outcome) {
        if (!ConversionWarning.outcome().equals(outcome)) throw new IllegalArgumentException();
        return ConversionWarning.CODE;
    }
}
