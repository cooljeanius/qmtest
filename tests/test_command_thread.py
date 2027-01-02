# SPDX-License-Identifier: GPL-3.0-or-later
import unittest

from qm.test.command_thread import CommandThread


class Descriptor:

    def GetId(self):
        return "example"


class RecordingThread(CommandThread):

    def __init__(self, target):
        CommandThread.__init__(self, target)
        self.events = []

    def _Trace(self, message):
        pass

    def _RunTest(self, descriptor, context):
        self.events.append(("run", descriptor, context))

    def _Stop(self):
        self.events.append(("stop", ))


class CommandThreadTests(unittest.TestCase):

    def test_stop_without_pending_commands(self):
        thread = RecordingThread(None)
        # A daemon thread and bounded join keep a broken stop from hanging tests.
        thread.daemon = True
        thread.start()
        thread.Stop()
        thread.join(2)
        self.assertFalse(thread.is_alive())
        self.assertEqual(thread.events, [("stop", )])

    def test_dispatches_queued_tests_before_stopping(self):
        target = object()
        thread = RecordingThread(target)
        thread.daemon = True
        descriptor = Descriptor()
        context = object()
        self.assertIs(thread.GetTarget(), target)
        thread.RunTest(descriptor, context)
        thread.Stop()
        thread.start()
        thread.join(2)
        self.assertFalse(thread.is_alive())
        self.assertEqual(thread.events, [("run", descriptor, context),
                                         ("stop", )])


if __name__ == "__main__":
    unittest.main()
