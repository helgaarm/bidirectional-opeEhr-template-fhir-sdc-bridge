import { TriangleAlert } from "lucide-react"
import { conversionWarning, conversionWarningDisplay } from "./results"

export function ConversionNotice({ language }: { language?: string }) {
  const { coding } = conversionWarning.issue[0].details
  const { text, lang } = conversionWarningDisplay(language)
  return <div className="conversion-notice" role="note" aria-label="Conversion warning" data-code={coding[0].code}>
    <TriangleAlert size={16} aria-hidden />
    <span lang={lang}>{text}</span>
  </div>
}
