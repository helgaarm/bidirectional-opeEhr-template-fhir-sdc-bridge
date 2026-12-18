package org.openehr.bridge;

import java.nio.file.Path;

/** Local experimental M1 commands, no remote IO or clinical conversion. */
public final class Main {
    public static void main(String[] args) {
        try {
            if(args.length==3 && args[0].equals("validate")) {
                var findings=Bridge.validate(args[1],JsonIO.parse(JsonIO.read(Path.of(args[2]))));
                System.out.println(JsonIO.MAPPER.writeValueAsString(findings));
                if(!findings.isEmpty())System.exit(2);
            } else if(args.length==6 && args[0].equals("assess")) {
                var result=Bridge.assess(JsonIO.read(Path.of(args[1])),JsonIO.read(Path.of(args[2])),args[3],args[4],args[5]);
                System.out.println(JsonIO.MAPPER.writerWithDefaultPrettyPrinter().writeValueAsString(result));
                if(result.path("status").asText().equals("blocked"))System.exit(3);
            } else throw new IllegalArgumentException("arguments");
        } catch(Exception e) {
            // Exception messages from parsers/libraries can include patient values or paths.
            System.err.println("Request refused: invalid input, options, or local schema configuration");
            System.exit(2);
        }
    }
}
