import java.nio.charset.StandardCharsets;
import org.ehrbase.openehr.sdk.aql.dto.AqlQuery;
import org.ehrbase.openehr.sdk.aql.dto.condition.ComparisonOperatorCondition;
import org.ehrbase.openehr.sdk.aql.dto.condition.ComparisonOperatorSymbol;
import org.ehrbase.openehr.sdk.aql.dto.condition.LogicalOperatorCondition;
import org.ehrbase.openehr.sdk.aql.dto.containment.ContainmentClassExpression;
import org.ehrbase.openehr.sdk.aql.dto.operand.IdentifiedPath;
import org.ehrbase.openehr.sdk.aql.dto.operand.QueryParameter;
import org.ehrbase.openehr.sdk.aql.parser.AqlParseException;

/** Independent SDK syntax and parse-tree checks. Receives only the locked SELECT, never a result set. */
public final class ValidateAql {
    private static void check(boolean ok) {
        if (!ok) throw new AssertionError();
    }

    private static void predicate(LogicalOperatorCondition where, int i, String path, String parameter) {
        var comparison = (ComparisonOperatorCondition) where.getValues().get(i);
        check(comparison.getSymbol() == ComparisonOperatorSymbol.EQ);
        check(path.equals(((IdentifiedPath) comparison.getStatement()).render()));
        check(parameter.equals(((QueryParameter) comparison.getValue()).getName()));
    }

    public static void main(String[] args) throws Exception {
        var query = new String(System.in.readAllBytes(), StandardCharsets.UTF_8);
        var ast = AqlQuery.parse(query);
        check(ast.equals(AqlQuery.parse(ast.render())));
        var ehr = (ContainmentClassExpression) ast.getFrom();
        var composition = (ContainmentClassExpression) ehr.getContains();
        check("EHR".equals(ehr.getType()) && "COMPOSITION".equals(composition.getType()));
        var columns = ast.getSelect().getStatement();
        check(columns.size() == 2 && !ast.getSelect().isDistinct());
        check("ehr_id".equals(columns.get(0).getAlias()) && "composition".equals(columns.get(1).getAlias()));
        check("e/ehr_id/value".equals(((IdentifiedPath) columns.get(0).getColumnExpression()).render()));
        check("c".equals(((IdentifiedPath) columns.get(1).getColumnExpression()).render()));
        var where = (LogicalOperatorCondition) ast.getWhere();
        check(where.getValues().size() == 2 && "AND".equals(where.getSymbol().name()));
        predicate(where, 0, "e/ehr_id/value", "ehr_id");
        predicate(where, 1, "c/archetype_details/template_id/value", "template_id");
        // A broader but valid query parses. The bridge must still reject it.
        check(!ast.equals(AqlQuery.parse(query.replace(" AND ", " OR "))));
        try {
            AqlQuery.parse(query + " AND");
            throw new AssertionError();
        } catch (AqlParseException expected) {
            // Incomplete predicate.
        }
    }
}
