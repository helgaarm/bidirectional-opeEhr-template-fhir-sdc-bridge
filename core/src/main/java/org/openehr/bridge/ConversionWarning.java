package org.openehr.bridge;

import com.fasterxml.jackson.databind.node.ObjectNode;

/** Non-blocking conversion notice. The same contract is published in contracts/conversion-warning.json. */
public final class ConversionWarning {
    public static final String SYSTEM = "https://github.com/helgaarm/bidirectional-opeEhr-template-fhir-sdc-bridge#conversion-notices";
    public static final String VERSION = "1.0.0";
    public static final String CODE = "BRIDGE_CONVERSION_REVIEW";
    public static final String TEXT = "The openEHR–FHIR SDC Bridge is not intended for use as a medical device. Conversion may change or omit information. Check the result against the source before use.";

    private ConversionWarning() {}

    /** Fresh FHIR R4/R4B/R5 OperationOutcome. Carries no identifiers or source values. */
    public static ObjectNode outcome() {
        var outcome = JsonIO.MAPPER.createObjectNode().put("resourceType", "OperationOutcome");
        var details = outcome.putArray("issue").addObject().put("severity", "warning")
                .put("code", "informational").putObject("details");
        details.putArray("coding").addObject().put("system", SYSTEM).put("version", VERSION).put("code", CODE);
        details.put("text", TEXT);
        return outcome;
    }

    static void attach(ObjectNode report) {
        if (report.has("operationOutcome")) throw new IllegalStateException("duplicate-conversion-notice");
        report.set("operationOutcome", outcome());
    }
}
