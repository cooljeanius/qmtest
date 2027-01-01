import ast
import os
import re
import subprocess
import sys
import time
import unittest


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load_patterns():
    # Execute structured_text.py directly to avoid importing qm.common.
    path = os.path.join(ROOT, "qm", "structured_text.py")
    structured = {"__name__": "structured_text_test", "__file__": path}
    with open(path) as source:
        eval(compile(source.read(), path, "exec"), structured)
    processor = structured["StructuredTextProcessor"]
    sequence = processor._StructuredTextProcessor__sequence_regex

    # Extract only tagre so its regex can be tested without loading the
    # legacy DocumentTemplate package and its Python-version-specific imports.
    path = os.path.join(ROOT, "qm", "external", "DocumentTemplate",
                        "DT_String.py")
    with open(path) as source:
        tree = ast.parse(source.read(), filename=path)
    string_class = next(node for node in tree.body
                        if isinstance(node, ast.ClassDef) and node.name == "String")
    tagre = next(node for node in string_class.body
                 if isinstance(node, ast.FunctionDef) and node.name == "tagre")
    module = ast.Module(body=[tagre], type_ignores=[])
    namespace = {"re": re}
    eval(compile(module, path, "exec"), namespace)
    return structured, sequence, namespace["tagre"](None)


class RegexTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.structured, cls.sequence, cls.tag = load_patterns()

    def test_structured_text_rendering(self):
        self.assertEqual(self.structured["to_text"]("1.2. item"),
                         "2. item \n\n")
        self.assertEqual(self.structured["to_html"]("Hello **world**"),
                         "<p>Hello <strong>world</strong> </p>\n")
        self.assertEqual(self.structured["to_html"](u"caf\u00e9"),
                         u"<p>caf&eacute; </p>\n")
        self.assertEqual(self.structured["to_html"]("one\ttwo"),
                         "<p>one    two </p>\n")
        self.assertEqual(self.structured["get_first"]("first\nsecond"),
                         "first")
        self.assertEqual(self.structured["get_rest"]("first\nsecond"),
                         "second")

    def test_sequence_labels(self):
        # The final label component is captured for the ordered-list item.
        for text, expected in [
            ("123 item", ("123 ", "123")),
            ("1.2. item", ("1.2. ", "2.")),
            ("1a. item", ("1a. ", "a.")),
            ("a.12b. item", ("a.12b. ", "b.")),
            ("abc item", None),
            ("12.item", None),
        ]:
            match = self.sequence.match(text)
            self.assertEqual((match.group(0), match.group(1))
                             if match else None, expected, text)

    def test_template_tags(self):
        for text, expected in [
            ('%(name)s', ('%(name)s', 'name', None, 's')),
            ('%(name)12.2d', ('%(name)12.2d', 'name', None, '12.2d')),
            ('%(name).2f', ('%(name).2f', 'name', None, '.2f')),
            ('%(if expr="a)b" other=1)[', (
                '%(if expr="a)b" other=1)[', 'if',
                'expr="a)b" other=1', '[')),
            ('%(if  "abc")[', (
                '%(if  "abc")[', 'if', ' "abc"', '[')),
            ('%(name )!', ('%(name )!', 'name', '', '!')),
            ('%(if "abc")[', None),
            ('%(if x="abc)[', None),
        ]:
            match = self.tag.search(text)
            self.assertEqual(match.group(0, "name", "args", "fmt")
                             if match else None, expected, text)

    def test_template_parser_integration(self):
        import qm.structured_text
        from qm.common import html_to_text, load_module, wrap_lines
        from qm.external.DocumentTemplate import HTML, String
        from qm.external.DocumentTemplate.DT_Util import (
            Eval, TemplateDict, expr_globals)

        self.assertEqual(String("hello %(name)s")(name="world"),
                         "hello world")
        self.assertEqual(HTML("hello <dtml-var name>")(name="world"),
                         "hello world")
        self.assertEqual(HTML("<dtml-if name>yes</dtml-if>")(name="world"),
                         "yes")
        loop_values = {"values": ["a", "b"]}
        self.assertEqual(
            HTML("<dtml-in values><dtml-var sequence-item></dtml-in>")(
                **loop_values), "ab")
        self.assertEqual(
            String("%(in values)[%(sequence-item)s%(in)]")(**loop_values),
            "ab")
        self.assertEqual(html_to_text("<p>hello</p>").strip(), "hello")
        self.assertEqual(wrap_lines("abcdefghij", columns=5),
                         "abcd\\\nefgh\\\nij")
        self.assertEqual(load_module(
            "qm.external.DocumentTemplate.DT_Raise").__name__,
            "qm.external.DocumentTemplate.DT_Raise")
        self.assertEqual(
            String('%(if expr="1 < 2")[yes%(if)]')(), "yes")

        namespace = TemplateDict()
        namespace.validate = None
        namespace._push({"name": "world", "values": ["x", "y"]})
        self.assertTrue(Eval('name.upper() == "WORLD"',
                             expr_globals).eval(namespace))
        self.assertEqual(Eval("values[0]", expr_globals).eval(namespace), "x")
        self.assertEqual(Eval("values[:1]", expr_globals).eval(namespace),
                         ["x"])
        self.assertEqual(Eval("6 * 7", expr_globals).eval(namespace), 42)
        with self.assertRaises(TypeError):
            Eval('"x" * 1001', expr_globals).eval(namespace)
        with self.assertRaises(TypeError):
            Eval("name.__class__", expr_globals).eval(namespace)

    def test_long_malformed_inputs_finish(self):
        # Run pathological cases in a child process so a regex hang is bounded.
        process = subprocess.Popen([sys.executable, __file__,
                                    "--long-input-probe"])
        deadline = time.time() + 8
        while process.poll() is None and time.time() < deadline:
            time.sleep(0.05)
        if process.poll() is None:
            process.kill()
            process.wait()
            self.fail("regex matching did not finish within 8 seconds")
        self.assertEqual(process.returncode, 0)


if __name__ == "__main__":
    if sys.argv[1:] == ["--long-input-probe"]:
        structured, sequence, tag = load_patterns()
        assert sequence.match("0" * 10000 + "!") is None
        assert tag.search("%(x " + "!" * 10000 + ")") is None
        assert tag.search("%(x" + " " * 10000 + "!") is None
        assert tag.search("%(x)" + "0" * 10000 + "!") is None
    else:
        unittest.main()
