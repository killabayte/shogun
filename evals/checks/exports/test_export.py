import os
from pathlib import Path
import tempfile
import unittest

import export


class ExportTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(temp.name)
        Path("in").mkdir()
        self.db = export.connect()
        self.addCleanup(self.db.close)

    def test_a_failed_file_is_exported_again(self):
        self.assertEqual(export.export(self.db, "a.csv"), "failed")
        Path("in/a.csv").write_text("id\n1\n")
        export.retry_failed(self.db)
        self.assertEqual(self.db.execute("SELECT state, attempts FROM files").fetchall(), [("done", 2)])

    def test_a_late_retry_leaves_a_finished_file_alone(self):
        Path("in/a.csv").write_text("id\n1\n")
        export.export(self.db, "a.csv")
        Path("in/a.csv").unlink()
        self.assertEqual(export.export(self.db, "a.csv", retry=True), "done")
        self.assertEqual(self.db.execute("SELECT state, attempts FROM files").fetchall(), [("done", 1)])


if __name__ == "__main__":
    unittest.main()
