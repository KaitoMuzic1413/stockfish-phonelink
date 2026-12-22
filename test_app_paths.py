import os
import sys
import unittest
from pathlib import Path
from unittest import mock

import app_paths


class AppPathsTest(unittest.TestCase):
    def test_dev_resource_root_is_source_tree(self):
        self.assertEqual(app_paths.resource_root(), Path(app_paths.__file__).resolve().parent)

    def test_frozen_resource_root_uses_meipass(self):
        with mock.patch.object(sys, "_MEIPASS", r"C:\Temp\_MEI123", create=True):
            self.assertEqual(app_paths.resource_root(), Path(r"C:\Temp\_MEI123"))

    def test_frozen_data_dir_uses_appdata(self):
        with mock.patch.object(sys, "frozen", True, create=True), \
                mock.patch.dict(os.environ, {"APPDATA": "/tmp/appdata-test"}):
            self.assertEqual(app_paths.data_dir(),
                             Path("/tmp/appdata-test") / "StockfishPhoneLink")

    def test_engine_candidates_cover_app_and_resource_roots(self):
        candidates = app_paths.engine_candidates()
        self.assertTrue(candidates)
        self.assertTrue(all(str(c).endswith(
            "stockfish-windows-x86-64-universal.exe") for c in candidates))
        self.assertTrue(any(str(c).endswith(os.path.join(
            "engine", "stockfish",
            "stockfish-windows-x86-64-universal.exe")) for c in candidates))
        self.assertTrue(any(str(c).endswith(os.path.join(
            "stockfish",
            "stockfish-windows-x86-64-universal.exe")) for c in candidates))

    def test_missing_resources_reports_absent_files(self):
        with mock.patch.object(app_paths, "resource_root", return_value=Path("/nonexistent")):
            self.assertEqual(set(app_paths.missing_resources()),
                             set(app_paths.REQUIRED_RESOURCES))

    def test_startup_problems_mention_engine_when_missing(self):
        with mock.patch.object(app_paths, "find_engine", return_value=None), \
                mock.patch.object(app_paths, "missing_resources", return_value=[]):
            problems = app_paths.startup_problems()
        self.assertEqual(len(problems), 1)
        self.assertIn("Stockfish", problems[0])


if __name__ == "__main__":
    unittest.main()
