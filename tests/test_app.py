import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest


APP_PATH = Path(__file__).resolve().parent.parent / "app.py"


class AppTests(unittest.TestCase):
    def setUp(self):
        self.app = AppTest.from_file(str(APP_PATH), default_timeout=15).run()

    def compile(self, source):
        self.app.text_area(key="src").set_value(source).run()
        self.app.button[0].click().run()
        self.assertEqual(len(self.app.exception), 0)

    def test_valid_program_shows_all_stages_and_tac(self):
        self.compile("SHURU\nint x = 2 + 3 * 4;\nKHATAM")

        self.assertIn("Compiled successfully", [x.value for x in self.app.success][0])
        status = " ".join(x.value for x in self.app.markdown)
        self.assertIn("Lexer: ✓", status)
        self.assertIn("Parser: ✓", status)
        self.assertIn("Semantic: ✓", status)
        self.assertIn("TAC: ✓", status)
        self.assertIn("$t1 = 3 * 4", self.app.code[-1].value)
        self.assertIn("$t2 = 2 + $t1", self.app.code[-1].value)

    def test_default_integrated_case_study_compiles(self):
        self.app.button[0].click().run()

        self.assertEqual(len(self.app.exception), 0)
        self.assertIn("Compiled successfully", [x.value for x in self.app.success][0])
        tac = self.app.code[-1].value
        self.assertIn("ifFalse", tac)
        self.assertIn("goto $L", tac)
        self.assertIn('print "Pass"', tac)
        self.assertIn('print "Check"', tac)

    def test_lexical_error_does_not_create_parser_cascade(self):
        self.compile("SHURU\nint x = 12abc;\nKHATAM")

        self.assertIn("lexical error", " ".join(x.value for x in self.app.markdown))
        self.assertIn("Parser: ✓", " ".join(x.value for x in self.app.markdown))
        self.assertNotIn("syntax error", " ".join(x.value for x in self.app.markdown))
        self.assertIn("TAC not generated", [x.value for x in self.app.error][0])

    def test_syntax_error_is_reported_and_no_tac_is_generated(self):
        self.compile("SHURU\nint x = ;\nKHATAM")

        self.assertIn("syntax error", " ".join(x.value for x in self.app.markdown))
        self.assertIn("TAC not generated", [x.value for x in self.app.error][0])

    def test_semantic_error_is_reported_and_no_tac_is_generated(self):
        self.compile('SHURU\nint x = "wrong";\nKHATAM')

        self.assertIn("semantic error", " ".join(x.value for x in self.app.markdown))
        self.assertIn("TAC not generated", [x.value for x in self.app.error][0])

    def test_empty_program_input_gets_clear_warning(self):
        self.compile("   ")

        self.assertIn("Enter a UrduCode program", [x.value for x in self.app.warning][0])
        self.assertEqual(len(self.app.exception), 0)


if __name__ == "__main__":
    unittest.main()
