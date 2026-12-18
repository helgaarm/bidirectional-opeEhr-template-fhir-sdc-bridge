package org.openehr.bridge;

import java.util.Set;

/** Published Questionnaire wire contracts. Selection is a caller assertion, never inferred from a business version. */
enum FhirRelease {
    R4("4.0.1"), R4B("4.3.0"), R5("5.0.0");

    private static final Set<String> COMMON_TYPES = Set.of("group", "display", "boolean", "decimal", "integer",
            "date", "dateTime", "time", "string", "text", "url", "attachment", "reference", "quantity");
    private static final Set<String> R5_ROOT = Set.of("versionAlgorithmString", "versionAlgorithmCoding", "copyrightLabel");
    private static final Set<String> R5_ITEM = Set.of("answerConstraint", "disabledDisplay");
    final String version;

    FhirRelease(String version) { this.version = version; }

    static FhirRelease select(String version) {
        if (R4B.version.equals(version)) return R4B;
        if (R5.version.equals(version)) return R5;
        throw new IllegalArgumentException("unsupported-fhir-release");
    }

    boolean coded(String type) {
        return this == R5 ? type.equals("coding") : type.equals("choice") || type.equals("open-choice");
    }

    boolean itemType(String type) {
        return COMMON_TYPES.contains(type) || coded(type);
    }

    boolean r5Field(boolean root, String field) {
        return this == R5 && (root ? R5_ROOT : R5_ITEM).contains(field);
    }

    String schema() { return this == R4 ? "reverse" : "versioned-reverse"; }
}
