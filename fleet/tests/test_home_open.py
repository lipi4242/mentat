import sys
import types
import unittest
from unittest import mock

import fleet
from fleet import home_open


class Open(unittest.TestCase):
    def marked(self, rows, records):
        fake = types.SimpleNamespace(table=lambda: rows, recorded=lambda db, sid: records.get(sid), alive=lambda rows, p: p["pid"] in rows)
        view = {"sessions": [{"id": i, "state": "stale"} for i in ("a", "b", "c")]}
        with mock.patch.dict(sys.modules, {"fleet.pair_process": fake}), mock.patch.object(fleet, "pair_process", fake, create=True):
            home_open.mark(None, view)
        return [s.get("open") for s in view["sessions"]], {s["state"] for s in view["sessions"]}

    def test_only_a_measured_process_says_anything(self):
        self.assertEqual(([True, False, None], {"stale"}), self.marked({1: ()}, {"a": {"pid": 1}, "b": {"pid": 2}}))
        self.assertEqual(([None] * 3, {"stale"}), self.marked(None, {"a": {"pid": 1}}))

    def test_older_coordinator_changes_nothing(self):
        view = {"sessions": [{"id": "a"}]}
        with mock.patch.dict(sys.modules, {"fleet.pair_process": None}), mock.patch.object(fleet, "pair_process", None, create=True):
            delattr(fleet, "pair_process")
            self.assertEqual({"sessions": [{"id": "a"}]}, home_open.mark(None, view))
            fleet.pair_process = None


if __name__ == "__main__":
    unittest.main()
