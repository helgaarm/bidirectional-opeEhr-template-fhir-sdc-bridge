import com.fasterxml.jackson.annotation.JsonInclude;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.nio.file.Path;
import org.openehr.bridge.contracts.Contracts.*;

/** Exercise the transport types only. Production input must first pass the separate checks. */
public final class RoundTrip {
    interface ExplicitUpperBound {
        @JsonInclude(JsonInclude.Include.ALWAYS)
        Integer max();
    }

    public static void main(String[] args) throws Exception {
        ObjectMapper mapper = new ObjectMapper();
        mapper.setDefaultPropertyInclusion(JsonInclude.Include.NON_NULL);
        // Required max:null means unbounded. Optional omitted properties stay absent.
        mapper.addMixIn(Bounds.class, ExplicitUpperBound.class);
        mapper.addMixIn(Cardinality.class, ExplicitUpperBound.class);
        mapper.addMixIn(AuthorOccurrences.class, ExplicitUpperBound.class);
        for (String arg : args) {
            Class<?> type = switch (Path.of(arg).getParent().getFileName().toString()) {
                case "canonical" -> ModelPackage.class;
                case "registry" -> MappingRegistry.class;
                case "reports" -> ConversionReport.class;
                case "authoring" -> AuthoringModel.class;
                case "clinical-models" -> ClinicalModel.class;
                case "clinical-samples" -> ClinicalSample.class;
                case "scoped-manifests" -> ScopedManifest.class;
                case "absence-manifests" -> AbsenceManifest.class;
                case "absence-contexts" -> AbsenceContext.class;
                case "absence-execution" -> AbsenceExecution.class;
                case "mapping-package" -> MappingWorkspacePackage.class;
                case "mapping-revision" -> MappingSetRevision.class;
                case "mapping-evidence" -> MappingEvidence.class;
                case "mapping-request" -> MappingRequest.class;
                case "mapping-plan" -> MappingPlan.class;
                case "mapping-result" -> MappingResult.class;
                case "mapping-target" -> MappingTargetPackage.class;
                default -> throw new IllegalArgumentException("Unknown fixture family");
            };
            JsonNode input = mapper.readTree(Path.of(arg).toFile());
            Object record = mapper.treeToValue(input, type);
            if (!input.equals(mapper.readTree(mapper.writeValueAsBytes(record)))) {
                throw new AssertionError("Java record changed the JSON tree for " + arg);
            }
        }
        System.out.println("Java records preserved " + args.length + " JSON trees.");
    }
}
