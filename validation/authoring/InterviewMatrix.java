import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import org.openehr.bridge.Conversions;
import org.openehr.bridge.FamilyInterview;

/** Private test pipe. Exercise the actual library once for every complete choice vector. */
public final class InterviewMatrix {
    public static void main(String[] args) throws Exception {
        var input = new BufferedReader(new InputStreamReader(System.in, StandardCharsets.UTF_8));
        for (int i = 0; i < 984; ++i) {
            String line = input.readLine();
            if (line == null || line.length() > FamilyInterview.MAX_BYTES) throw new AssertionError();
            System.out.write(Conversions.compact(FamilyInterview.review(line.getBytes(StandardCharsets.UTF_8))));
            System.out.write('\n');
        }
        if (input.read() != -1) throw new AssertionError();
    }
}
