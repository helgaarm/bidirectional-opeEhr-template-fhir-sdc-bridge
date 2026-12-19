package org.openehr.bridge;

import java.nio.file.Path;

/** Local experimental commands. All output is explicit stdout; no logging or remote IO. */
public final class Main {
    private static byte[] input(String path) throws java.io.IOException {
        return JsonIO.read(Path.of(path));
    }

    private static AbsenceTransfer.Inputs pair(String[] args, int first) throws java.io.IOException {
        return new AbsenceTransfer.Inputs(input(args[first]), input(args[first + 1]), args[first + 2],
                input(args[first + 3]), input(args[first + 4]), args[first + 5]);
    }

    private static int absence(String[] args) throws java.io.IOException {
        if (args.length == 12 && args[1].equals("extract-narrative-transfer")) {
            System.out.write(AbsenceTransfer.extractNarrative(pair(args, 2), input(args[8]), args[9], input(args[10]), args[11]));
            return 0;
        }
        if (args.length == 12 && args[1].equals("extract-record-transfer")) {
            System.out.write(AbsenceTransfer.extractRecord(pair(args, 2), input(args[8]), args[9], input(args[10]), args[11]));
            return 0;
        }
        if (args.length == 10 && args[1].equals("extract-record")) {
            System.out.write(AbsenceSamples.extractRecord(input(args[2]), input(args[3]), args[4], input(args[5]),
                    input(args[6]), args[7], input(args[8]), args[9]));
            return 0;
        }
        if (args.length == 10 && args[1].equals("extract-transfer")) {
            System.out.write(AbsenceTransfer.extract(pair(args, 2), input(args[8]), args[9]));
            return 0;
        }
        if (args.length == 8 && args[1].equals("extract-sample")) {
            System.out.write(AbsenceSamples.extract(input(args[2]), input(args[3]), args[4], input(args[5]),
                    input(args[6]), args[7]));
            return 0;
        }
        if (args.length == 5 && args[1].equals("extract")) {
            System.out.write(AbsenceMappings.extract(input(args[2]), input(args[3]), args[4]));
            return 0;
        }
        var result = switch (args.length) {
            case 6, 7 -> {
                if (!args[1].equals("project")) yield null;
                var layout = args.length == 7 ? args[6] : args[2].equals("opt") ? "clinical" : "authored";
                yield AbsenceMappings.project(input(args[5]), args[2], args[3], args[4], layout);
            }
            case 8 -> switch (args[1]) {
                case "import" -> AbsenceMappings.importModel(input(args[5]), input(args[6]), args[7], args[2], args[3], args[4]);
                case "encode" -> AbsenceSamples.encode(args[2], args[3], input(args[4]), input(args[5]), args[6], input(args[7]));
                default -> null;
            };
            case 9 -> args[1].equals("record-encode") ? AbsenceSamples.encodeRecord(args[2], input(args[3]), input(args[4]),
                    args[5], input(args[6]), input(args[7]), args[8]) : null;
            case 10 -> args[1].equals("decode") ? AbsenceSamples.decode(args[2], args[3], input(args[4]), input(args[5]),
                    args[6], input(args[7]), input(args[8]), args[9]) : null;
            case 11, 12 -> {
                if (args.length == 11 && args[1].equals("record-decode"))
                    yield AbsenceSamples.decodeRecord(args[2], input(args[3]), input(args[4]), args[5],
                            input(args[6]), input(args[7]), args[8], input(args[9]), args[10]);
                if (!args[1].equals("transfer")) yield null;
                String layout = args.length == 12 ? args[11] : args[2].equals("opt") ? "authored" : "clinical";
                yield AbsenceTransfer.transfer(pair(args, 5), args[2], args[3], args[4], layout);
            }
            case 13, 14 -> {
                String layout = args.length == 14 ? args[13] : args[2].equals("opt") ? "authored" : "clinical";
                if (args[1].equals("narrative-transfer"))
                    yield AbsenceTransfer.transferNarrative(pair(args, 5), args[2], args[3], args[4], layout, input(args[11]), args[12]);
                if (!args[1].equals("record-transfer")) yield null;
                yield AbsenceTransfer.transferRecord(pair(args, 5), args[2], args[3], args[4], layout, input(args[11]), args[12]);
            }
            default -> null;
        };
        if (result == null) throw new IllegalArgumentException("arguments");
        System.out.write(Conversions.compact(result));
        return "blocked".equals(result.at("/report/status").asText()) ? 3 : 0;
    }

    private static int scoped(String[] args) throws java.io.IOException {
        if (args.length == 4 && args[1].equals("verify")) {
            boolean valid = ScopedMappings.verify(input(args[2]), input(args[3]));
            System.out.println("{\"replayVerified\":" + valid + ",\"semanticEquivalence\":\"not-assessed\"}");
            return valid ? 0 : 2;
        }
        if (args.length == 5 && args[1].equals("extract")) {
            System.out.write(ScopedMappings.extract(input(args[2]), input(args[3]), args[4]));
            return 0;
        }
        if (args.length == 7 && args[1].equals("extract-transfer")) {
            System.out.write(ScopedMappings.extractTransfer(input(args[2]), input(args[3]), args[4], input(args[5]), args[6]));
            return 0;
        }
        if (args.length == 7 && args[1].equals("extract-narrative")) {
            System.out.write(ScopedMappings.extractNarrative(input(args[2]), input(args[3]), args[4], input(args[5]), args[6]));
            return 0;
        }
        if (args.length == 9 && args[1].equals("transfer") && !args[8].equals("clinical-order"))
            throw new IllegalArgumentException("arguments");
        var result = switch (args.length) {
            case 4 -> args[1].equals("check-sdc") ? SdcPublication.check(input(args[3]), args[2]) : null;
            case 5 -> args[1].equals("inspect") ? ScopedMappings.inspect(input(args[4]), args[2], args[3]) : null;
            case 6 -> switch (args[1]) {
                case "project" -> ScopedMappings.project(input(args[5]), args[2], args[3], args[4]);
                case "import" -> ScopedMappings.importModel(input(args[5]), null, null, args[2], args[3], args[4]);
                case "narrate" -> ScopedMappings.narrate(input(args[5]), null, null, args[2], args[3], args[4]);
                default -> null;
            };
            case 7 -> switch (args[1]) {
                case "project" -> ScopedMappings.project(input(args[5]), args[2], args[3], args[4], args[6]);
                case "compare-sdc" -> SdcPublication.compare(input(args[3]), args[4], input(args[5]), args[6], args[2]);
                default -> null;
            };
            case 8, 9 -> {
                if (args.length == 8 && args[1].equals("import"))
                    yield ScopedMappings.importModel(input(args[5]), input(args[6]), args[7], args[2], args[3], args[4]);
                if (args.length == 8 && args[1].equals("narrate"))
                    yield ScopedMappings.narrate(input(args[5]), input(args[6]), args[7], args[2], args[3], args[4]);
                if (!args[1].equals("transfer")) yield null;
                var layout = args.length == 9 ? args[8] : args[2].equals("opt") ? "authored" : "clinical";
                yield ScopedMappings.transfer(input(args[5]), input(args[6]), args[7], args[2], args[3], args[4], layout);
            }
            default -> null;
        };
        if (result == null) throw new IllegalArgumentException("arguments");
        System.out.write(Conversions.compact(result));
        return "blocked".equals(result.at("/report/status").asText()) ? 3 : 0;
    }

    public static void main(String[] args) {
        try {
            if (args.length == 2 && args[0].equals("family-interview")) {
                var request = input(args[1]);
                try {
                    System.out.write(Conversions.compact(FamilyInterview.review(request)));
                } catch (IllegalArgumentException refused) {
                    String code = switch (String.valueOf(refused.getMessage())) {
                        case "INTERVIEW_REQUEST", "INTERVIEW_FIXTURE" -> refused.getMessage();
                        default -> "INTERVIEW_REPLAY";
                    };
                    System.out.write(Conversions.compact(JsonIO.MAPPER.createObjectNode().put("error", code)));
                    System.exit(3);
                }
                return;
            }
            if (args.length > 0 && args[0].equals("absence")) System.exit(absence(args));
            if (args.length > 0 && args[0].equals("scoped")) System.exit(scoped(args));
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
