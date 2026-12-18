import java.math.BigDecimal;
import java.text.DecimalFormat;
import java.text.NumberFormat;
import java.text.ParsePosition;
import java.util.Locale;

class Probe {
    public static void main(String[] args) {
        System.out.println("Java " + Runtime.version().feature());
        System.out.print("BigDecimal");
        for (String token : args) {
            try {
                System.out.print(" " + new BigDecimal(token).toPlainString());
            } catch (NumberFormatException e) {
                System.out.print(" -");
            }
        }
        System.out.println();
        for (String tag : new String[]{"nb-NO", "en-US"}) {
            var format = (DecimalFormat) NumberFormat.getNumberInstance(Locale.forLanguageTag(tag));
            format.setParseBigDecimal(true);
            for (boolean groups : new boolean[]{true, false}) {
                format.setGroupingUsed(groups);
                System.out.print(tag + (groups ? " on" : " off"));
                for (String token : args) {
                    var pos = new ParsePosition(0);
                    Number value = format.parse(token, pos);
                    boolean full = value != null && pos.getIndex() == token.length();
                    System.out.print(" " + (full ? value : "-@" + pos.getIndex()));
                }
                System.out.println();
            }
        }
    }
}
