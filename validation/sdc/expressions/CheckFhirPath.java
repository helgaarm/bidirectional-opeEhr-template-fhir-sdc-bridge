import com.google.gson.Gson;
import com.google.gson.JsonObject;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.hl7.fhir.exceptions.PathEngineException;
import org.hl7.fhir.r4.context.SimpleWorkerContext;
import org.hl7.fhir.r4.fhirpath.FHIRLexer.FHIRLexerException;
import org.hl7.fhir.r4.fhirpath.FHIRPathEngine;
import org.hl7.fhir.r4.formats.JsonParser;
import org.hl7.fhir.r4.model.Base;
import org.hl7.fhir.r4.model.Constants;
import org.hl7.fhir.r4.model.Expression;
import org.hl7.fhir.r4.model.Extension;
import org.hl7.fhir.r4.model.IntegerType;
import org.hl7.fhir.r4.model.Patient;
import org.hl7.fhir.r4.model.Questionnaire;
import org.hl7.fhir.r4.model.QuestionnaireResponse;
import org.hl7.fhir.utilities.http.ManagedWebAccess;

/** Offline test oracle for check.py. Engine input is always program text from this class. */
public final class CheckFhirPath {
    private static final String SDC = "http://hl7.org/fhir/uv/sdc/StructureDefinition/sdc-questionnaire-";
    private static final String VARIABLE = "http://hl7.org/fhir/StructureDefinition/variable";
    private static final String INITIAL = "%patient.active";
    private static final String PACKETS = "%resource.item.where(linkId = 'packets').answer.value";
    private static final String SPARES = "%resource.item.where(linkId = 'spares').answer.value";
    private static final String TOTAL = "%resource.item.where(linkId = 'total').answer.value";
    private static final String CALC = "%requested + " + SPARES;
    private static final String ENABLE = TOTAL + " > 1";

    private final FHIRPathEngine engine;
    private final Map<String, String> checks = new LinkedHashMap<>();

    private CheckFhirPath() throws Exception {
        ManagedWebAccess.setAccessPolicy(ManagedWebAccess.WebAccessPolicy.PROHIBITED);
        require("4.0.1".equals(Constants.VERSION));
        engine = new FHIRPathEngine(new SimpleWorkerContext());
    }

    private static void require(boolean ok) {
        if (!ok) throw new IllegalStateException();
    }

    private static void source(Extension extension, String expected) {
        var value = (Expression) extension.getValue();
        require("text/fhirpath".equals(value.getLanguage()) && expected.equals(value.getExpression())
                && !value.hasReference());
    }

    private static void verifySources(Questionnaire form) {
        var variable = form.getExtensionByUrl(VARIABLE);
        source(variable, PACKETS);
        require("requested".equals(((Expression) variable.getValue()).getName()));
        var items = form.getItem();
        require("active".equals(items.get(0).getLinkId()) && "total".equals(items.get(3).getLinkId())
                && "combined".equals(items.get(4).getLinkId()));
        source(items.get(0).getExtensionByUrl(SDC + "initialExpression"), INITIAL);
        source(items.get(3).getExtensionByUrl(SDC + "calculatedExpression"), CALC);
        source(items.get(4).getExtensionByUrl(SDC + "enableWhenExpression"), ENABLE);
    }

    private final class Run {
        private final QuestionnaireResponse response;
        private final Map<String, List<Base>> variables = new LinkedHashMap<>();

        Run(QuestionnaireResponse response, Patient patient) {
            this.response = response;
            variables.put("patient", List.of(patient));
        }

        List<Base> check(String id, String path, String expected) {
            return check(id, path, expected, response);
        }

        List<Base> check(String id, String path, String expected, Base focus) {
            List<Base> result = List.of();
            String actual;
            try {
                var expression = engine.parse(path);
                result = engine.evaluate(null, response, response, focus, expression, variables);
                actual = result.isEmpty() ? "empty" : String.join(", ", result.stream()
                        .map(v -> v.fhirType() + ":" + v.primitiveValue()).toList());
            } catch (FHIRLexerException ex) {
                actual = "FHIRLexerException";
            } catch (PathEngineException ex) {
                actual = "PathEngineException";
            }
            require(expected.equals(actual) && checks.putIfAbsent(id, actual) == null);
            return result;
        }

        void bind(String id, String expected) {
            variables.put("requested", check(id, PACKETS, expected));
        }
    }

    private Run fixture(String file, String release) throws Exception {
        var request = new Gson().fromJson(Files.readString(Path.of(file)), JsonObject.class);
        require(release.equals(request.get("sdcVersion").getAsString()));
        var parser = new JsonParser();
        verifySources((Questionnaire) parser.parse(request.get("questionnaire").toString()));
        var patient = (Patient) parser.parse(request.getAsJsonObject("launch").get("patient").toString());
        var input = (QuestionnaireResponse) parser.parse(request.get("response").toString());
        var output = (QuestionnaireResponse) parser.parse(Files.readAllBytes(Path.of("resource.json")));
        var run = new Run(input, patient);
        var initial = run.check(release + "/initialExpression", INITIAL, "boolean:false");
        run.bind(release + "/variable", "integer:2");
        var total = run.check(release + "/calculatedExpression", CALC, "integer:2");
        // Read the checked-in result separately, after the dependencies have been applied.
        var after = new Run(output, patient);
        var active = after.check(release + "/returned-active",
                "%resource.item.where(linkId = 'active').answer.value", "boolean:false");
        var returned = after.check(release + "/returned-total", TOTAL, "integer:2");
        require(initial.getFirst().equalsDeep(active.getFirst()) && total.getFirst().equalsDeep(returned.getFirst()));
        after.check(release + "/enableWhenExpression", ENABLE, "boolean:true");
        return run;
    }

    private void controls(Run run) {
        run.check("zero", SPARES, "integer:0");
        run.check("zero-present", SPARES + ".exists()", "boolean:true");
        run.check("false-present", INITIAL + ".exists()", "boolean:true");
        run.check("false-equals", INITIAL + " = false", "boolean:true");
        run.check("false-unequal", INITIAL + " != true", "boolean:true");
        run.check("missing-enable", ENABLE, "empty");
        run.check("missing-present", TOTAL + ".exists()", "boolean:false");
        run.check("missing-equals", TOTAL + " = 0", "empty");
        run.check("precedence", "%requested + 1 * 3", "integer:5");
        run.check("parentheses", "(%requested + 1) * 3", "integer:9");
        run.check("subtract-less", "1 - %requested < 0", "boolean:true");
        run.check("at-least", "%requested >= 2", "boolean:true");
        run.check("at-most", "%requested <= 2", "boolean:true");

        var response = run.response.copy();
        response.addItem().setLinkId("total").addAnswer().setValue(new IntegerType(1));
        var group = response.addItem().setLinkId("group");
        group.addItem().setLinkId("packets").addAnswer().setValue(new IntegerType(9));
        var patient = new Patient();
        var other = new Run(response, patient);
        other.check("threshold", ENABLE, "boolean:false");
        other.check("absent-active", INITIAL, "empty");
        patient.setActive(true);
        other.check("active-in-new-scope", INITIAL, "boolean:true");
        other.check("unbound-in-new-scope", CALC, "PathEngineException");
        other.check("root-from-group-focus", PACKETS, "integer:2", group);
        other.bind("ignore-nested", "integer:2");

        var packets = response.getItemFirstRep();
        var spares = response.getItem().get(1);
        spares.getAnswerFirstRep().setValue(new IntegerType(3));
        other.check("increased-spares", CALC, "integer:5");
        spares.getAnswer().clear();
        other.check("missing-right-operand", CALC, "empty");
        spares.addAnswer().setValue(new IntegerType(0));
        packets.getAnswerFirstRep().setValue(new IntegerType(0));
        other.bind("bound-zero", "integer:0");
        other.check("zero-total", CALC, "integer:0");
        packets.getAnswer().clear();
        other.bind("unanswered", "empty");
        other.check("empty-binding", CALC, "empty");
        packets.addAnswer().setValue(new IntegerType(2));
        packets.addAnswer().setValue(new IntegerType(3));
        other.bind("multiple-answers", "integer:2, integer:3");
        other.check("non-singleton-add", CALC, "PathEngineException");

        run.check("malformed", "%requested +", "FHIRLexerException");
        run.check("upper-bound-probe", "2147483647 + 1", "empty");
        run.check("lower-bound-probe", "0 - 2147483647 - 1", "integer:-2147483648");
    }

    public static void main(String[] args) throws Exception {
        var test = new CheckFhirPath();
        test.fixture("request-stu3.json", "3.0.0");
        test.controls(test.fixture("request.json", "4.0.0"));
        System.out.println(new Gson().toJson(test.checks));
    }
}
