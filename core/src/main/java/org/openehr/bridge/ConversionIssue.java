package org.openehr.bridge;

/** A non-executing, value-free diagnostic. Pointers identify the explicitly named document. */
public record ConversionIssue(String sourceId, String property, String code, String pointer,
                              boolean required, String document) {
    public ConversionIssue(String sourceId, String property, String code, String pointer, boolean required) {
        this(sourceId, property, code, pointer, required, "source");
    }
}
