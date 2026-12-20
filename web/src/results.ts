// Clean workbench builds exclude JSON fixtures. The Node tests compare this
// value against contracts/conversion-warning.json from the repository.
export const conversionWarning = {
  resourceType: "OperationOutcome",
  issue: [{
    severity: "warning",
    code: "informational",
    details: {
      coding: [{
        system: "https://github.com/helgaarm/bidirectional-opeEhr-template-fhir-sdc-bridge#conversion-notices",
        version: "1.0.0",
        code: "BRIDGE_CONVERSION_REVIEW",
      }],
      text: "The openEHR–FHIR SDC Bridge is not intended for use as a medical device. Conversion may change or omit information. Check the result against the source before use.",
    },
  }],
} as const

// Display only. The verified OperationOutcome stays in English, including in downloads.
const messages = {
  en: conversionWarning.issue[0].details.text,
  nb: "openEHR–FHIR SDC Bridge er ikke beregnet for bruk som medisinsk utstyr. Ved konvertering kan informasjon bli endret eller gå tapt. Kontroller resultatet mot kilden før bruk.",
  nn: "openEHR–FHIR SDC Bridge er ikkje meint for bruk som medisinsk utstyr. Ved konvertering kan informasjon bli endra eller gå tapt. Kontroller resultatet mot kjelda før bruk.",
}

export function conversionWarningDisplay(language?: unknown) {
  const tag = typeof language === "string" ? language.toLowerCase() : ""
  const lang = tag === "nb" || tag === "nb-no" ? "nb" : tag === "nn" || tag === "nn-no" ? "nn" : "en"
  return { lang, text: messages[lang] }
}

// Compare parsed JSON without imposing an order on object members.
export function same(left: unknown, right: unknown): boolean {
  if (left === right) return true
  if (!left || !right || typeof left !== "object" || typeof right !== "object") return false
  return Array.isArray(left) === Array.isArray(right)
    && Object.keys(left).length === Object.keys(right).length
    && Object.entries(right).every(([key, value]) => Object.hasOwn(left, key) && same(Reflect.get(left, key), value))
}

export function requireConversionWarning(outcome: unknown) {
  if (!same(outcome, conversionWarning)) throw new Error("INVALID_REPLY")
}
