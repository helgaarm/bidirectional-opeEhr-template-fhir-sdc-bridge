package org.openehr.bridge;

import java.nio.file.Path;

/** Local experimental commands. All output is explicit stdout; no logging or remote IO. */
public final class Main {
    public static void main(String[] args) {
        try {
            if ((args.length == 4 || args.length == 5) && args[0].equals("author")) {
                var draft = Authoring.project(JsonIO.read(Path.of(args[1])), args[2], args[3],
                        args.length == 5 ? args[4] : "authored");
                System.out.write(Conversions.compact(draft));
                if (draft.at("/report/status").asText().equals("blocked")) System.exit(3);
            } else if (args.length == 2 && args[0].equals("inspect-clinical")) {
                var result = ClinicalSamples.inspect(JsonIO.read(Path.of(args[1])));
                System.out.write(Conversions.compact(result));
                if (!result.get("valid").booleanValue()) System.exit(2);
            } else if (args.length == 3 && args[0].equals("check-clinical")) {
                var result = ClinicalSamples.check(JsonIO.read(Path.of(args[1])), JsonIO.read(Path.of(args[2])));
                System.out.write(Conversions.compact(result));
                if (!result.get("valid").booleanValue()) System.exit(2);
            } else if (args.length == 3 && args[0].equals("author-diff")) {
                System.out.write(Conversions.compact(AuthoringDiff.compare(
                        JsonIO.read(Path.of(args[1])), JsonIO.read(Path.of(args[2])))));
            } else if (args.length == 3 && args[0].equals("verify-authoring")) {
                boolean valid = Authoring.verify(JsonIO.read(Path.of(args[1])), JsonIO.read(Path.of(args[2])));
                System.out.println("{\"replayVerified\":" + valid + ",\"clinicalEquivalence\":\"not-assessed\"}");
                if (!valid) System.exit(2);
            } else if (args.length == 4 && args[0].equals("export-authoring")) {
                System.out.write(Authoring.export(JsonIO.read(Path.of(args[1])), JsonIO.read(Path.of(args[2])), args[3]));
            } else if (args.length == 3 && args[0].equals("explain-authoring")) {
                System.out.write(Authoring.explain(JsonIO.read(Path.of(args[1])), JsonIO.read(Path.of(args[2])))
                        .getBytes(java.nio.charset.StandardCharsets.UTF_8));
            } else if (args.length > 0 && args[0].startsWith("semantic-")) {
                try {
                    var output = SemanticCommands.run(args);
                    System.out.write(output.bytes());
                    if (output.blocked()) System.exit(3);
                } catch (Exception error) {
                    String code = error.getMessage();
                    if (!(error instanceof IllegalArgumentException) || code == null || !code.matches("[A-Z0-9_]{3,70}"))
                        code = "SEMANTIC_INVALID_INPUT";
                    System.out.print("{\"status\":\"blocked\",\"code\":\"" + code + "\"}");
                    System.exit(3);
                }
            } else if (args.length > 0 && (args[0].equals("sdc") || args[0].startsWith("sdc-"))) {
                try {
                    System.out.write(SdcBridge.command(args));
                } catch (Exception error) {
                    String code = error.getMessage();
                    if (!(error instanceof IllegalArgumentException) || code == null || !code.matches("[A-Z0-9_]{3,70}"))
                        code = "SDC_INVALID_REQUEST";
                    System.out.print("{\"status\":\"blocked\",\"code\":\"" + code + "\"}");
                    System.exit(3);
                }
            } else if ((args.length == 8 && args[0].equals("clinical-data"))
                    || (args.length == 6 && args[0].equals("data-header") && args[1].equals("composition"))) {
                try {
                    var engine = new ClinicalData(JsonIO.read(Path.of(args[2])), JsonIO.read(Path.of(args[3])),
                            JsonIO.read(Path.of(args[4])), JsonIO.read(Path.of(args[5])));
                    var result = args.length == 6 ? engine.header() :
                            engine.convert(args[1], JsonIO.read(Path.of(args[7])), args[6]);
                    System.out.write(Conversions.compact(result));
                } catch (Exception error) {
                    String code = error.getMessage();
                    if (!(error instanceof IllegalArgumentException) || code == null || !code.matches("[A-Z_]{3,60}"))
                        code = "INVALID_LOCAL_REQUEST";
                    System.out.print("{\"status\":\"blocked\",\"code\":\"" + code + "\"}");
                    System.exit(3);
                }
            } else if (args.length == 3 && args[0].equals("inspect-fhir")) {
                var imported = VersionedFhir.inspect(JsonIO.read(Path.of(args[2])), args[1]);
                System.out.write(Conversions.compact(JsonIO.MAPPER.valueToTree(imported)));
            } else if (args.length == 5 && args[0].equals("reverse-fhir")) {
                var result = VersionedFhir.convert(JsonIO.read(Path.of(args[2])), args[1], args[3], args[4]);
                System.out.write(Conversions.compact(result));
                if (result.at("/report/status").asText().equals("blocked")) System.exit(3);
            } else if (args.length == 4 && (args[0].equals("verify-reverse-fhir")
                    || args[0].equals("export-opt-fhir") || args[0].equals("explain-reverse-fhir"))) {
                byte[] source = JsonIO.read(Path.of(args[2])), result = JsonIO.read(Path.of(args[3]));
                if (args[0].equals("verify-reverse-fhir")) {
                    boolean valid = VersionedFhir.verify(source, args[1], result);
                    System.out.println("{\"replayVerified\":" + valid + ",\"clinicalEquivalence\":\"not-assessed\"}");
                    if (!valid) System.exit(2);
                } else {
                    String output = args[0].equals("export-opt-fhir")
                            ? VersionedFhir.exportOpt(source, args[1], result)
                            : VersionedFhir.explain(source, args[1], result);
                    System.out.write(output.getBytes(java.nio.charset.StandardCharsets.UTF_8));
                }
            } else if(args.length==5 && args[0].equals("reuse")) {
                var result = ArchetypeReuse.plan(JsonIO.read(Path.of(args[1])), JsonIO.read(Path.of(args[2])),
                        JsonIO.read(Path.of(args[3])), args[4]);
                System.out.write(Conversions.compact(result));
                if (result.path("status").asText().equals("blocked")) System.exit(3);
            } else if(args.length==2 && args[0].equals("inspect-r4")) {
                var imported = FhirR4Importer.importQuestionnaire(JsonIO.read(Path.of(args[1])));
                System.out.write(Conversions.compact(JsonIO.MAPPER.valueToTree(imported)));
            } else if(args.length==4 && args[0].equals("reverse")) {
                var result = ReverseConversions.convert(JsonIO.read(Path.of(args[1])), args[2], args[3]);
                System.out.write(Conversions.compact(result));
                if (result.at("/report/status").asText().equals("blocked")) System.exit(3);
            } else if(args.length==3 && args[0].equals("verify-reverse")) {
                boolean valid = ReverseConversions.verify(JsonIO.read(Path.of(args[1])), JsonIO.read(Path.of(args[2])));
                System.out.println("{\"replayVerified\":" + valid + ",\"clinicalEquivalence\":\"not-assessed\"}");
                if (!valid) System.exit(2);
            } else if(args.length==3 && args[0].equals("export-opt")) {
                System.out.write(ReverseConversions.exportOpt(JsonIO.read(Path.of(args[1])),
                        JsonIO.read(Path.of(args[2]))).getBytes(java.nio.charset.StandardCharsets.UTF_8));
            } else if(args.length==3 && args[0].equals("explain-reverse")) {
                System.out.print(ReverseConversions.explain(JsonIO.read(Path.of(args[1])), JsonIO.read(Path.of(args[2]))));
            } else if(args.length==2 && args[0].equals("inspect")) {
                System.out.println(JsonIO.MAPPER.writeValueAsString(Conversions.inspect(JsonIO.read(Path.of(args[1])))));
            } else if(args.length==4 && args[0].equals("convert")) {
                var result=Conversions.convert(JsonIO.read(Path.of(args[1])), args[2], args[3]);
                System.out.print(JsonIO.MAPPER.writeValueAsString(result));
                if(result.path("report").path("status").asText().equals("blocked"))System.exit(3);
            } else if(args.length==3 && args[0].equals("explain")) {
                System.out.print(Conversions.explain(JsonIO.read(Path.of(args[1])), JsonIO.read(Path.of(args[2]))));
            } else if(args.length==3 && args[0].equals("validate-conversion")) {
                boolean verified=Conversions.verify(JsonIO.read(Path.of(args[1])), JsonIO.read(Path.of(args[2])));
                System.out.println("{\"replayVerified\":"+verified+",\"clinicalEquivalence\":\"not-assessed\"}");
                if(!verified)System.exit(2);
            } else if(args.length==3 && args[0].equals("validate")) {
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
