import java.io.ByteArrayInputStream;
import java.security.MessageDigest;
import java.util.HexFormat;
import org.fhir.ucum.UcumEssenceService;

/** Local, fixed UCUM controls. The validator JAR also contains an older edition at a different path. */
public final class UcumProbe {
    private static final String ESSENCE = "dfccea1b5dc284245ebae97edd1dc03c45864da4e87df55bc9851797b4fd0b61";

    public static void main(String[] args) throws Exception {
        if (args.length != 0) throw new IllegalArgumentException();
        try (var input = UcumProbe.class.getResourceAsStream("/ucum-essence.xml")) {
            var xml = input.readNBytes(100000);
            String digest = HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(xml));
            if (!ESSENCE.equals(digest)) throw new IllegalStateException();
            var service = new UcumEssenceService(new ByteArrayInputStream(xml));
            String version = service.ucumIdentification().getVersion();
            if (!"2.2".equals(version)) throw new IllegalStateException();
            System.out.println(version + " " + digest);
            for (String code : new String[]{"g", "kg", "Kg", "s", "mg"}) {
                if (service.validate(code) != null) {
                    System.out.println(code + " invalid");
                } else {
                    String property = service.validateInProperty(code, "mass") == null ? "mass" : "other";
                    System.out.println(code + " " + property + " " + service.getCanonicalUnits(code)
                            + " " + service.getCommonDisplay(code));
                }
            }
        }
    }
}
