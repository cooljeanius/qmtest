import ast
import os
import subprocess
import sys
import unittest

import qm.common


class HtmlToTextTests(unittest.TestCase):

    def test_wraps_text_and_decodes_entities(self):
        text = qm.common.html_to_text("alpha <b>beta</b> &amp; gamma",
                                      width=10)
        self.assertEqual(text.strip(), "alpha beta\n& gamma")

    def test_line_breaks_and_paragraphs(self):
        text = qm.common.html_to_text("<p>first<br>second</p><p>third</p>")
        self.assertEqual(text.strip(), "first\nsecond\n\nthird")

    def test_preformatted_whitespace(self):
        text = qm.common.html_to_text("<pre> a  b\n c</pre>")
        self.assertEqual(text.strip("\n"), " a  b\n c")

    def test_inline_tags_do_not_add_spaces(self):
        self.assertEqual(qm.common.html_to_text("one<b>two</b>three"),
                         "onetwothree")

    def test_long_words_and_unicode(self):
        self.assertEqual(qm.common.html_to_text("abcdefghij short", width=5),
                         "abcdefghij\nshort")
        self.assertEqual(
            qm.common.html_to_text("caf\u00e9 &amp; tea", width=5),
            "caf\u00e9\n& tea")

    @unittest.skipIf(sys.version_info[0] < 3,
                     "qm.fields still uses Python 3-only urllib imports")
    def test_real_field_with_unrelated_web_module_stubbed(self):
        code = """
import sys
import types
web = types.ModuleType("qm.web")
web.DtmlPage = type("DtmlPage", (object,), {})
sys.modules["qm.web"] = web
from qm.fields import Field
class ExampleField(Field):
    def __init__(self):
        pass
    def FormatValueAsHtml(self, server, value, style):
        return "alpha <b>beta</b> &amp; gamma"
assert ExampleField().FormatValueAsText("value", 10).strip() == (
    "alpha beta\\n& gamma")
"""
        subprocess.check_call([sys.executable, "-c", code])

    def test_field_passes_html_and_width_to_formatter(self):
        # Isolate the method because qm.fields still imports legacy web code.
        path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "qm",
                            "fields.py")
        with open(path) as source:
            tree = ast.parse(source.read(), filename=path)
        field = next(
            node for node in tree.body
            if isinstance(node, ast.ClassDef) and node.name == "Field")
        method = next(node for node in field.body
                      if isinstance(node, ast.FunctionDef)
                      and node.name == "FormatValueAsText")
        namespace = {"common": qm.common}
        eval(compile(ast.Module(body=[method], type_ignores=[]), path, "exec"),
             namespace)

        class FieldStub:

            def FormatValueAsHtml(self, server, value, style):
                self.args = (server, value, style)
                return "alpha <b>beta</b> &amp; gamma"

        field = FieldStub()
        result = namespace["FormatValueAsText"](field, "value", columns=10)
        self.assertEqual(field.args, (None, "value", "brief"))
        self.assertEqual(result.strip(), "alpha beta\n& gamma")


if __name__ == "__main__":
    unittest.main()
