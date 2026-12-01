
import unittest

from lexer import tokenize
from parser import Parser, ParserError
from semantic import SemanticAnalyzer
from tac import TACGenerator


class CompilerTests(unittest.TestCase):

    def compile_source(self, source):
        tokens, errors = tokenize(source)
        self.assertEqual(errors, [])

        ast = Parser(tokens).parse()

        analyzer = SemanticAnalyzer()
        semantic_errors = analyzer.analyze(ast)

        return ast, semantic_errors

    def compile_full(self, source):
        ast, errors = self.compile_source(source)
        generator = TACGenerator()

        return ast, errors, generator.generate(ast)

    def test_valid_program(self):
        source = """
        SHURU
        int age = 20;
        likho(age);
        KHATAM
        """
        ast, errors = self.compile_source(source)
        self.assertEqual(errors, [])

    def test_undeclared_variable(self):
        source = """
        SHURU
        age = 20;
        KHATAM
        """
        ast, errors = self.compile_source(source)
        self.assertTrue(any("not declared" in e for e in errors))

    def test_duplicate_declaration(self):
        source = """
        SHURU
        int age = 20;
        int age = 25;
        KHATAM
        """
        ast, errors = self.compile_source(source)
        self.assertTrue(any("already declared" in e for e in errors))

    def test_type_mismatch(self):
        source = """
        SHURU
        int age = "Adeel";
        KHATAM
        """
        ast, errors = self.compile_source(source)
        self.assertTrue(any("Cannot assign" in e for e in errors))

    def test_missing_semicolon(self):
        source = """
        SHURU
        int age = 20
        KHATAM
        """
        tokens, errors = tokenize(source)

        with self.assertRaises(ParserError):
            Parser(tokens).parse()

    def test_invalid_character(self):
        source = """
        SHURU
        int age = 20 @ 5;
        KHATAM
        """
        tokens, errors = tokenize(source)
        self.assertTrue(len(errors) > 0)

    def test_multiple_syntax_errors(self):
        source = """
        SHURU
        int age = ;
        int marks = ;
        int total = 85;
        KHATAM
        """

        tokens, errors = tokenize(source)
        parser = Parser(tokens)

        with self.assertRaises(ParserError) as context:
            parser.parse()

        message = str(context.exception)

        self.assertIn("Line 3", message)
        self.assertIn("Line 4", message)
        self.assertEqual(len(parser.errors), 2)

    def test_tac_generation(self):
        source = """
        SHURU
        int result = 10 + 5 * 2;
        KHATAM
        """
        ast, errors, instructions = self.compile_full(source)

        self.assertEqual(errors, [])
        self.assertIn("$t1 = 5 * 2", instructions)
        self.assertIn("$t2 = 10 + $t1", instructions)

    def test_loop_generation(self):
        source = """
        SHURU
        int count = 1;
        jabtak (count <= 5) {
            likho(count);
            count = count + 1;
        }
        KHATAM
        """
        ast, errors, instructions = self.compile_full(source)

        self.assertEqual(errors, [])
        self.assertTrue(any("goto $L1" in i for i in instructions))

    def test_logical_expression(self):
        source = """
        SHURU
        bool active = sach;
        bool verified = jhoot;
        agar (active && !verified) {
            likho("Granted");
        }
        KHATAM
        """
        ast, errors, instructions = self.compile_full(source)

        self.assertEqual(errors, [])
        self.assertTrue(any("&&" in i for i in instructions))

    def test_nested_control_flow(self):
        source = """
        SHURU
        int count = 1;
        jabtak (count <= 5) {
            agar (count >= 3) {
                likho("Large");
            } warna {
                likho("Small");
            }
            count = count + 1;
        }
        KHATAM
        """
        ast, errors, instructions = self.compile_full(source)

        self.assertEqual(errors, [])
        self.assertTrue(any("ifFalse" in i for i in instructions))
        self.assertTrue(any("goto" in i for i in instructions))


class LexerTests(unittest.TestCase):

    def test_type_keywords_have_distinct_tokens(self):
        tokens, errors = tokenize("int float string bool")

        self.assertEqual(errors, [])
        self.assertEqual(
            [token["type"] for token in tokens[:-1]],
            ["TYPE_INT", "TYPE_FLOAT", "TYPE_STRING", "TYPE_BOOL"]
        )

    def test_malformed_number_is_one_lexical_error(self):
        tokens, errors = tokenize("SHURU\nint value = 12abc;\nKHATAM")

        self.assertEqual(len(errors), 1)
        self.assertIn("12abc", errors[0]["message"])
        self.assertIn(
            {"type": "INVALID", "value": "12abc", "line": 2},
            tokens
        )

    def test_unterminated_string_reports_clear_error(self):
        source = 'SHURU\nlikho("oops);\nint value = 5;\nKHATAM'

        tokens, errors = tokenize(source)

        self.assertEqual(len(errors), 1)
        self.assertEqual(errors[0]["message"], "Unterminated string literal")
        self.assertEqual(errors[0]["line"], 2)

    def test_lexer_continues_after_unterminated_string(self):
        source = 'SHURU\nlikho("oops);\nint value = 5;\nKHATAM'

        tokens, errors = tokenize(source)

        values = [token["value"] for token in tokens]
        self.assertIn("value", values)
        self.assertIn("KHATAM", values)

    def test_invalid_character_line_is_reported(self):
        tokens, errors = tokenize("SHURU\nint x = 1 @ 2;\nKHATAM")

        self.assertEqual(len(errors), 1)
        self.assertEqual(errors[0]["line"], 2)
        self.assertIn("@", errors[0]["message"])


class ParserTests(unittest.TestCase):

    def parse(self, source):
        tokens, errors = tokenize(source)
        self.assertEqual(errors, [])
        return Parser(tokens).parse()

    def test_parser_recovers_at_next_statement(self):
        source = """
        SHURU
        int first = 1
        int second = 2;
        int third = ;
        KHATAM
        """
        tokens, errors = tokenize(source)
        parser = Parser(tokens)

        with self.assertRaises(ParserError) as context:
            parser.parse()

        message = str(context.exception)

        self.assertEqual(len(parser.errors), 2)
        self.assertIn("expected SEMICOLON", message)
        self.assertIn("expected an expression", message)

    def test_recovering_parser_inserts_missing_semicolon_and_keeps_next_statement(self):
        tokens, errors = tokenize("SHURU\nint a = 1\nint b = 2;\nKHATAM")
        ast, syntax_errors = Parser(tokens).parse_recovering()

        self.assertEqual(len(ast["statements"]), 2)
        self.assertEqual(len(syntax_errors), 1)
        self.assertIn("inserted missing SEMICOLON", syntax_errors[0])

    def test_recovery_does_not_restart_mid_declaration_at_identifier(self):
        source = "SHURU\nint = age 20;\nint valid = 1;\nKHATAM"
        tokens, errors = tokenize(source)
        parser = Parser(tokens)

        with self.assertRaises(ParserError):
            parser.parse()

        self.assertEqual(len(parser.errors), 1)
        self.assertIn("expected IDENTIFIER", parser.errors[0])

    def test_missing_end_is_reported(self):
        source = "SHURU\nint value = 1;\n"

        with self.assertRaises(ParserError) as context:
            self.parse(source)

        self.assertIn("expected END", str(context.exception))

    def test_missing_start_is_reported(self):
        source = "int value = 1;\nKHATAM"

        with self.assertRaises(ParserError) as context:
            self.parse(source)

        self.assertIn("expected START", str(context.exception))

    def test_ast_nodes_include_line_numbers(self):
        ast = self.parse("SHURU\nint value = 1 + 2;\nKHATAM")

        declaration = ast["statements"][0]
        expression = declaration["value"]

        self.assertEqual(declaration["line"], 2)
        self.assertEqual(expression["line"], 2)
        self.assertEqual(expression["left"]["line"], 2)
        self.assertEqual(expression["right"]["line"], 2)


class SemanticTests(unittest.TestCase):

    def analyze(self, source):
        tokens, errors = tokenize(source)
        self.assertEqual(errors, [])

        ast = Parser(tokens).parse()
        analyzer = SemanticAnalyzer()

        return ast, analyzer.analyze(ast), analyzer.symbol_table

    def test_int_division_returns_int(self):
        source = """
        SHURU
        int left = 7;
        int right = 2;
        int quotient = left / right;
        KHATAM
        """
        ast, errors, symbols = self.analyze(source)

        self.assertEqual(errors, [])
        self.assertEqual(symbols["quotient"], "int")

    def test_poisoned_identifier_suppresses_recovery_cascade(self):
        tokens, errors = tokenize("SHURU\nint x = 12abc;\nlikho(x);\nKHATAM")
        ast, syntax_errors = Parser(tokens).parse_recovering()
        analyzer = SemanticAnalyzer()
        semantic_errors = analyzer.analyze(ast)

        self.assertEqual(len(errors), 1)
        self.assertEqual(syntax_errors, [])
        self.assertEqual(semantic_errors, [])

    def test_error_type_suppresses_assignment_cascade(self):
        ast, errors, symbols = self.analyze('SHURU\nint n = -"bad";\nKHATAM')

        self.assertEqual(len(errors), 1)
        self.assertIn("Unary minus requires a numeric value", errors[0])

    def test_unterminated_string_recovery_preserves_following_line(self):
        tokens, lex_errors = tokenize('SHURU\nstring s = "oops;\nint x = 1;\nKHATAM')
        ast, syntax_errors = Parser(tokens).parse_recovering()

        self.assertEqual(len(lex_errors), 1)
        self.assertEqual(syntax_errors, [])
        self.assertEqual([statement.get("name") for statement in ast["statements"]], ["x"])

    def test_float_operand_makes_division_float(self):
        source = """
        SHURU
        int left = 7;
        float quotient = left / 2.0;
        KHATAM
        """
        ast, errors, symbols = self.analyze(source)

        self.assertEqual(errors, [])
        self.assertEqual(symbols["quotient"], "float")

    def test_int_division_can_be_assigned_to_float(self):
        source = """
        SHURU
        int left = 7;
        int right = 2;
        float quotient = left / right;
        KHATAM
        """
        ast, errors, symbols = self.analyze(source)

        self.assertEqual(errors, [])
        self.assertEqual(symbols["quotient"], "float")

    def test_modulo_returns_int(self):
        source = """
        SHURU
        int left = 7;
        int right = 2;
        int remainder = left % right;
        KHATAM
        """
        ast, errors, symbols = self.analyze(source)

        self.assertEqual(errors, [])
        self.assertEqual(symbols["remainder"], "int")

    def test_modulo_rejects_float_operands(self):
        source = """
        SHURU
        int left = 7;
        float remainder = left % 2.0;
        KHATAM
        """
        ast, errors, symbols = self.analyze(source)

        self.assertTrue(any("'%' requires integer operands" in e for e in errors))

    def test_semantic_errors_include_line_numbers(self):
        source = "SHURU\nint missing = unknown + 1;\nKHATAM"
        ast, errors, symbols = self.analyze(source)

        self.assertTrue(any(e.startswith("Line 2:") for e in errors))

    def test_duplicate_declaration_still_checks_initializer(self):
        source = """
        SHURU
        int value = 1;
        int value = "text";
        KHATAM
        """
        ast, errors, symbols = self.analyze(source)

        self.assertTrue(any("already declared" in e for e in errors))
        self.assertTrue(any("Cannot assign string to int" in e for e in errors))
        self.assertEqual(symbols["value"], "int")

    def test_if_condition_error_includes_line(self):
        source = "SHURU\nagar (5) {\n    likho(\"x\");\n}\nKHATAM"
        ast, errors, symbols = self.analyze(source)

        self.assertTrue(any("Line 2: IF condition must be bool" in e for e in errors))

    def test_while_condition_error_includes_line(self):
        source = "SHURU\njabtak (3) {\n    likho(\"x\");\n}\nKHATAM"
        ast, errors, symbols = self.analyze(source)

        self.assertTrue(any("Line 2: WHILE condition must be bool" in e for e in errors))

    def test_unary_error_includes_line(self):
        source = "SHURU\nint value = -\"text\";\nKHATAM"
        ast, errors, symbols = self.analyze(source)

        self.assertTrue(
            any("Line 2: Unary minus requires a numeric value" in e for e in errors)
        )

    def test_comparison_error_includes_line(self):
        source = "SHURU\nbool same = 1 == \"one\";\nKHATAM"
        ast, errors, symbols = self.analyze(source)

        self.assertTrue(any(e.startswith("Line 2: Cannot compare") for e in errors))

    def test_logical_operator_requires_bools(self):
        source = "SHURU\nbool value = 1 && 2;\nKHATAM"
        ast, errors, symbols = self.analyze(source)

        self.assertTrue(any("requires bool values" in e for e in errors))


class TACTests(unittest.TestCase):

    def generate(self, source):
        tokens, errors = tokenize(source)
        self.assertEqual(errors, [])

        ast = Parser(tokens).parse()
        analyzer = SemanticAnalyzer()
        self.assertEqual(analyzer.analyze(ast), [])

        return TACGenerator().generate(ast)

    def test_temps_do_not_collide_with_user_variables(self):
        source = """
        SHURU
        int t1 = 5;
        int t2 = 2;
        int total = t1 + t2;
        KHATAM
        """
        instructions = self.generate(source)

        self.assertEqual(
            instructions,
            ["t1 = 5", "t2 = 2", "$t1 = t1 + t2", "total = $t1"]
        )

    def test_int_to_float_widening_emits_explicit_tac_cast(self):
        source = "SHURU\nint i = 3;\nfloat f = i + 1.5;\nKHATAM"
        instructions = self.generate(source)

        self.assertEqual(
            instructions,
            ["i = 3", "$t1 = (float) i", "$t2 = $t1 + 1.5", "f = $t2"]
        )

    def test_int_initializer_for_float_emits_explicit_tac_cast(self):
        source = "SHURU\nint i = 3;\nfloat f = i;\nKHATAM"
        instructions = self.generate(source)

        self.assertEqual(instructions, ["i = 3", "$t1 = (float) i", "f = $t1"])

    def test_labels_do_not_collide_with_user_variables(self):
        source = """
        SHURU
        int L1 = 1;
        jabtak (L1 < 3) {
            L1 = L1 + 1;
        }
        KHATAM
        """
        instructions = self.generate(source)

        self.assertIn("$L1:", instructions)
        self.assertIn("ifFalse $t1 goto $L2", instructions)
        self.assertNotIn("L1:", instructions)

    def test_declaration_without_initializer_emits_nothing(self):
        instructions = self.generate("SHURU\nint unused;\nKHATAM")

        self.assertEqual(instructions, [])

    def test_generator_resets_between_runs(self):
        generator = TACGenerator()
        tokens, errors = tokenize("SHURU\nint value = 1 + 2;\nKHATAM")
        ast = Parser(tokens).parse()

        first = generator.generate(ast)
        second = generator.generate(ast)

        self.assertEqual(first, second)
        self.assertEqual(first, ["$t1 = 1 + 2", "value = $t1"])

    def test_else_branch_uses_distinct_labels(self):
        source = """
        SHURU
        bool ready = sach;
        agar (ready) {
            likho("yes");
        } warna {
            likho("no");
        }
        KHATAM
        """
        instructions = self.generate(source)

        self.assertIn("ifFalse ready goto $L1", instructions)
        self.assertIn("goto $L2", instructions)
        self.assertIn("$L1:", instructions)
        self.assertIn("$L2:", instructions)


if __name__ == "__main__":
    unittest.main()
