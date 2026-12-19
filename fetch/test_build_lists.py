import json
from threading import Barrier
import unittest
from unittest.mock import patch
import urllib.error

import build_lists as lists


class ListTests(unittest.TestCase):
    def test_map_and_model_lists_build_together(self):
        import tempfile
        from pathlib import Path

        both = Barrier(2, timeout=2)

        def build():
            both.wait()
            return ["url"], 1, []

        with tempfile.TemporaryDirectory() as tmp, patch.object(lists, "OUT", Path(tmp)), \
                patch.object(lists, "maps", build), patch.object(lists, "models", build), \
                patch("builtins.print"):
            lists.main()
            summary = (Path(tmp) / "summary.txt").read_text()
            self.assertLess(summary.index("== maps"), summary.index("== models"))

    def test_map_indexes_overlap_and_keep_planet_first(self):
        both = Barrier(2, timeout=2)

        def get(url, timeout=60):
            both.wait()
            if "osmand" in url:
                self.assertEqual(timeout, 120)
                return b'<regions><region type="map" name="test" containerSize="3"/></regions>'
            return b'[{"key":"planet","md5sum":"YWJj","size":7}]'

        with patch.object(lists, "get", get):
            lines, size, _ = lists.maps()
        self.assertEqual(size, 10)
        self.assertIn("planet", lines[0])
        self.assertEqual(lines[-1], "  out=test")

    def test_parallel_trees_preserve_failure_order_and_checksum(self):
        both = Barrier(2, timeout=2)

        def get(url):
            both.wait()
            if "/missing/" in url:
                raise urllib.error.HTTPError(url, 404, "missing", {}, None)
            return json.dumps([{"type": "file", "path": "file.gguf",
                                "lfs": {"size": 7, "oid": "a" * 64}}])

        models = [("first", "example/missing", "gguf"), ("second", "example/model", "gguf")]
        with patch.object(lists, "MODELS", models), patch.object(lists, "get", get):
            lines, size, notes = lists.models()
        self.assertEqual(size, 7)
        self.assertEqual(lines[-1], "  checksum=sha-256=" + "a" * 64)
        self.assertEqual(notes[0], "FAILED first example/missing: HTTP 404")
        self.assertTrue(notes[1].startswith("second"))
