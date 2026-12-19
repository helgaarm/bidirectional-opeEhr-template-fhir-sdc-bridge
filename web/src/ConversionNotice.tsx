import { TriangleAlert } from "lucide-react"
import { conversionWarning } from "./results"

export function ConversionNotice() {
  const { text, coding } = conversionWarning.issue[0].details
  return <div className="conversion-notice" role="note" aria-label="Conversion warning" data-code={coding[0].code}>
    <TriangleAlert size={16} aria-hidden />
    <span>{text}</span>
  </div>
}
