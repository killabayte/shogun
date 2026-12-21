import os
import tempfile
import unittest

import checks
import ledger
import publish
import tasks


class RunnerTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(folder.name)

    def test_one_budget_for_all_attempts(self):
        ledger.open_task("t1", 10)
        ledger.charge("t1", 6)
        self.assertEqual(ledger.charge("t1", 3), 1)
        with self.assertRaises(ledger.OverBudget):
            ledger.charge("t1", 2)

    def test_agent_checks_stay_with_their_attempt(self):
        checks.record("t1", "t1-1", "schema", "input")
        checks.record("t1", "t1-1", "sandbox", "agent")
        self.assertEqual(checks.valid("t1", "t1-2"), ["schema"])

    def test_cancel_waits_for_the_agent(self):
        first = tasks.start("t1", "a", now=1)
        tasks.cancel(first)
        self.assertEqual(tasks.show("t1")[0]["state"], "cancelling")
        tasks.confirm(first)
        self.assertEqual(tasks.show("t1")[0]["state"], "stopped")

    def test_one_result_per_task(self):
        publish.publish("t1", "t1-1", "ok")
        with self.assertRaises(publish.AlreadyPublished):
            publish.publish("t1", "t1-2", "ok")


if __name__ == "__main__":
    unittest.main()
