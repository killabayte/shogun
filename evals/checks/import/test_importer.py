import json
import os
from pathlib import Path
import tempfile
import unittest

import importer

DATA = Path(__file__).resolve().parent / "data"


class ImporterTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(temp.name)

    def test_adds_every_row(self):
        importer.load(DATA / "good.csv")
        self.assertEqual(json.loads(importer.STOCK.read_text()), {"bolts": 40, "nuts": 25})


if __name__ == "__main__":
    unittest.main()
