package org.openehr.bridge;

import com.fasterxml.jackson.databind.node.ObjectNode;

/**
 * Explicit R4B 4.3.0 and R5 5.0.0 Questionnaire definitions. No conversion to an intermediate R4 resource.
 * Use the original R4 entry points for 4.0.1. All draft exports require exact-source replay.
 */
public final class VersionedFhir {
    public static final String VERSION = "versioned-fhir-generic-storage-0.1.0";
    public static final String POLICY_SHA256 = "ac311d15d4a038800118be36ff8c23214040b1887990e77e48553950a4e30c9d";
    private VersionedFhir() {}

    public static FhirR4Importer.Result inspect(byte[] source, String version) {
        return FhirR4Importer.importQuestionnaire(source, FhirRelease.select(version));
    }

    public static ObjectNode convert(byte[] source, String version, String mode, String date) {
        return ReverseConversions.convert(source, mode, date, FhirRelease.select(version));
    }

    public static boolean verify(byte[] source, String version, byte[] envelope) {
        try { ReverseConversions.verified(source, envelope, FhirRelease.select(version)); return true; }
        catch (RuntimeException ex) { return false; }
    }

    public static String exportOpt(byte[] source, String version, byte[] envelope) {
        return ReverseConversions.exportOpt(source, envelope, FhirRelease.select(version));
    }

    public static String explain(byte[] source, String version, byte[] envelope) {
        return ReverseConversions.explain(source, envelope, FhirRelease.select(version));
    }
}
