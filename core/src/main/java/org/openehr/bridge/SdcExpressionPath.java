package org.openehr.bridge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.BooleanNode;
import com.fasterxml.jackson.databind.node.IntNode;
import com.fasterxml.jackson.databind.node.MissingNode;
import java.util.*;
import java.util.regex.Pattern;

/** Closed FHIRPath grammar for typed singleton primitives. No general method or property dispatch. */
final class SdcExpressionPath {
    static final JsonNode EMPTY = MissingNode.getInstance();
    static final String ACTIVE = "%patient.active";
    private static final String TYPE_ERROR = "SDC_EXPRESSION_TYPE";
    private static final String SYNTAX = "SDC_EXPRESSION_SYNTAX";
    private static final String LIMIT = "SDC_EXPRESSION_LIMIT";
    private static final Pattern TOKEN = Pattern.compile(
        "[ \\t\\r\\n]+|%?[a-zA-Z][a-zA-Z0-9_]*|'[a-zA-Z][a-zA-Z0-9_-]{0,63}'|[0-9]+|!=|>=|<=|[-+*().=<>]");

    static void require(boolean valid, String code) {
        if (!valid) throw new IllegalArgumentException(code);
    }

    enum Kind {
        BOOLEAN("Boolean"), INTEGER("Integer");
        final String suffix;
        Kind(String suffix) { this.suffix = suffix; }

        JsonNode checked(JsonNode value) {
            if (this == BOOLEAN) {
                require(value.isBoolean(), TYPE_ERROR);
                return value;
            }
            require(value.isIntegralNumber(), TYPE_ERROR);
            require(value.canConvertToInt(), "SDC_INTEGER_RANGE");
            return integer(value.intValue());
        }
    }

    // Narrow to the portable FHIRPath integer range. Never wrap or turn overflow into absence.
    private static IntNode integer(long value) {
        require(value >= -2147483647L && value <= 2147483647L, "SDC_INTEGER_RANGE");
        return IntNode.valueOf((int) value);
    }

    record Expression(Term root, Set<String> dependencies) {
        Kind kind() { return root.kind(); }
        JsonNode evaluate(Map<String, JsonNode> values) { return root.evaluate(values); }
    }

    private sealed interface Term {
        Kind kind();
        JsonNode evaluate(Map<String, JsonNode> values);
    }

    private record Literal(Kind kind, JsonNode value) implements Term {
        public JsonNode evaluate(Map<String, JsonNode> values) { return value; }
    }

    private record Read(Kind kind, String key) implements Term {
        public JsonNode evaluate(Map<String, JsonNode> values) {
            require(values.containsKey(key), "SDC_EXPRESSION_REFERENCE");
            return values.get(key);
        }
    }

    private record Exists(Term operand) implements Term {
        public Kind kind() { return Kind.BOOLEAN; }
        public JsonNode evaluate(Map<String, JsonNode> values) {
            return BooleanNode.valueOf(!operand.evaluate(values).isMissingNode());
        }
    }

    private record Binary(Kind kind, String operation, Term left, Term right) implements Term {
        public JsonNode evaluate(Map<String, JsonNode> values) {
            var a = left.evaluate(values);
            var b = right.evaluate(values);
            if (a.isMissingNode() || b.isMissingNode()) return EMPTY;
            return switch (operation) {
                case "=" -> BooleanNode.valueOf(a.equals(b));
                case "!=" -> BooleanNode.valueOf(!a.equals(b));
                case ">" -> BooleanNode.valueOf(a.intValue() > b.intValue());
                case "<" -> BooleanNode.valueOf(a.intValue() < b.intValue());
                case ">=" -> BooleanNode.valueOf(a.intValue() >= b.intValue());
                case "<=" -> BooleanNode.valueOf(a.intValue() <= b.intValue());
                case "+" -> integer(a.longValue() + b.longValue());
                case "-" -> integer(a.longValue() - b.longValue());
                case "*" -> integer(a.longValue() * b.longValue());
                default -> throw new IllegalArgumentException(SYNTAX);
            };
        }
    }

    private static Binary binary(String op, Term left, Term right) {
        require(left.kind() == right.kind(), TYPE_ERROR);
        if (!op.equals("=") && !op.equals("!=")) require(left.kind() == Kind.INTEGER, TYPE_ERROR);
        Kind result = switch (op) {
            case "+", "-", "*" -> Kind.INTEGER;
            default -> Kind.BOOLEAN;
        };
        return new Binary(result, op, left, right);
    }

    /** Core enableWhen is built directly from fields. No question or answer becomes program text. */
    static Expression enable(String key, Kind kind, String op, JsonNode answer) {
        require(Set.of("exists", "=", ">", "<", ">=", "<=").contains(op), "SDC_ENABLE_OPERATOR");
        Term source = new Read(kind, key);
        if (op.equals("exists")) {
            source = new Exists(source);
            op = "=";
        }
        var rhs = new Literal(source.kind(), source.kind().checked(answer));
        return new Expression(binary(op, source, rhs), Set.of(key));
    }

    private final List<String> tokens = new ArrayList<>();
    private final Map<String, Kind> symbols;
    private final Set<String> references = new LinkedHashSet<>();
    private int pos;

    private SdcExpressionPath(String source, Map<String, Kind> symbols) {
        this.symbols = symbols;
        require(source.length() <= 512, LIMIT);
        var matcher = TOKEN.matcher(source);
        for (int start = 0; start < source.length(); start = matcher.end()) {
            require(matcher.region(start, source.length()).lookingAt(), SYNTAX);
            if (!matcher.group().isBlank()) tokens.add(matcher.group());
            require(tokens.size() <= 128, LIMIT);
        }
    }

    static Expression parse(String source, Map<String, Kind> symbols) {
        var parser = new SdcExpressionPath(source, symbols);
        Term root = parser.expression(0, 0);
        require(parser.pos == parser.tokens.size(), SYNTAX);
        return new Expression(root, Collections.unmodifiableSet(parser.references));
    }

    private String peek() { return pos < tokens.size() ? tokens.get(pos) : ""; }
    private String next() {
        require(pos < tokens.size(), SYNTAX);
        return tokens.get(pos++);
    }
    private boolean take(String token) {
        if (!token.equals(peek())) return false;
        pos++;
        return true;
    }
    private void expect(String token) { require(take(token), SYNTAX); }

    private static int precedence(String token) {
        return switch (token) {
            case "=", "!=" -> 0;
            case ">", ">=", "<", "<=" -> 1;
            case "+", "-" -> 2;
            case "*" -> 3;
            default -> -1;
        };
    }

    private Term expression(int minimum, int nesting) {
        require(nesting <= 16, LIMIT);
        Term left = atom(nesting);
        if (take(".")) {
            expect("exists");
            expect("(");
            expect(")");
            left = new Exists(left);
        }
        while (precedence(peek()) >= minimum) {
            String op = next();
            left = binary(op, left, expression(precedence(op) + 1, nesting));
        }
        return left;
    }

    private Term atom(int nesting) {
        if (take("(")) {
            Term value = expression(0, nesting + 1);
            expect(")");
            return value;
        }
        String token = next();
        if (token.equals("true") || token.equals("false"))
            return new Literal(Kind.BOOLEAN, BooleanNode.valueOf(token.equals("true")));
        if (Character.isDigit(token.charAt(0))) {
            require(token.length() <= 10, "SDC_INTEGER_RANGE");
            require(token.equals("0") || !token.startsWith("0"), SYNTAX);
            return new Literal(Kind.INTEGER, integer(Long.parseLong(token)));
        }
        require(token.startsWith("%"), SYNTAX);
        String key = token;
        if (token.equals("%patient")) {
            expect(".");
            expect("active");
            key = ACTIVE;
        } else if (token.equals("%resource")) {
            expect("."); expect("item"); expect("."); expect("where"); expect("(");
            expect("linkId"); expect("=");
            String literal = next();
            require(literal.startsWith("'"), SYNTAX);
            key = literal.substring(1, literal.length() - 1);
            expect(")"); expect("."); expect("answer"); expect("."); expect("value");
        }
        require(symbols.containsKey(key), "SDC_EXPRESSION_REFERENCE");
        references.add(key);
        return new Read(symbols.get(key), key);
    }
}
