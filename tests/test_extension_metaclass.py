# SPDX-License-Identifier: GPL-3.0-or-later
import sys
import unittest


class ExtensionMetaclassTests(unittest.TestCase):
    @unittest.skipIf(sys.version_info[0] < 3,
                     "qm.fields still has Python 3-only imports")
    def test_fields_inherit_and_receive_defaults(self):
        from qm.extension import Extension
        from qm.fields import IntegerField

        # This verifies class field registration through the metaclass.
        class Parent(Extension):
            arguments = [IntegerField(name="parent", default_value=3)]

        class Child(Parent):
            child = IntegerField(name="child", default_value=4)

        self.assertEqual(Child.parent, 3)
        self.assertEqual(Child.child, 4)
        self.assertEqual(
            list(Child._argument_dictionary),
            ["parent", "child"])
        self.assertIs(Extension.Type, type(Child))


if __name__ == "__main__":
    unittest.main()
