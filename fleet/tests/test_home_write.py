"""A sorrend és a tételnyitás kérése: rögzített mezők, saját oldalról, kitalált azonosítóval semmi."""
from email.message import Message
import json
from pathlib import Path
import tempfile
import types
import unittest

from fleet import home_write as hw
from fleet.home_store import Store


class Write(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        rows = [{"id": i, "key": "K-" + i, "title": i, "due_date": None, "updated_at": None, "project_id": "p", "stage": "draft", "priority": 1, "position": i} for i in "abc"]
        self.asked = []
        more = {"checks": [{"id": "1", "text": "Kész", "ok": 1, "verdict": "met"}], "links": ["https://example.com/1", "file:///x"]}
        boxes = types.SimpleNamespace(items={"data": {"items": rows, "projects": {"p": "Bolt"}}}, item=lambda i: self.asked.append(i) or more)
        self.model = types.SimpleNamespace(store=Store(Path(tmp.name) / "h.json"), boxes=boxes)
        self.actions = {hw.ORDER_PATH: hw.order(self.model), hw.ITEM_PATH: hw.item(self.model)}

    def post(self, path, req, origin="http://127.0.0.1:1"):
        body, h = json.dumps(req).encode(), Message()
        for k, v in {"Host": "127.0.0.1:1", "Origin": origin, "Content-Type": "application/json", "Content-Length": str(len(body))}.items():
            h[k] = v
        return hw.post(self.actions, h, "http://127.0.0.1:1", lambda n: body[:n], path)

    def test_order(self):
        self.assertEqual((200, {"ok": True}), self.post(hw.ORDER_PATH, {"item": "c", "before": "a"}))
        self.assertEqual(["c", "a", "b"], self.model.store.data["order"])
        self.assertEqual(200, self.post(hw.ORDER_PATH, {"item": "c", "after": "b"})[0])
        self.assertEqual(["a", "b", "c"], self.model.store.data["order"])
        self.assertEqual(409, self.post(hw.ORDER_PATH, {"item": "nincs", "before": "a"})[0])
        for bad in ({}, [], "x", None, {"item": "c"}, {"item": "c", "before": 5}, {"item": "c", "before": "a", "after": "b"}):
            self.assertEqual(400, self.post(hw.ORDER_PATH, bad)[0], bad)
        self.assertEqual(403, self.post(hw.ORDER_PATH, {"item": "c", "before": "a"}, "http://evil.example")[0])
        self.assertEqual(["a", "b", "c"], self.model.store.data["order"])

    def test_item(self):
        code, out = self.post(hw.ITEM_PATH, {"item": "a"})
        self.assertEqual((200, "Bolt", "accepted", ["https://example.com/1"]), (code, out["project"], out["checks"][0]["state"], out["links"]))
        self.assertEqual(409, self.post(hw.ITEM_PATH, {"item": "nincs"})[0])
        self.assertEqual(["a"], self.asked)

    def test_unreadable_backlog_changes_nothing(self):
        self.model.boxes.items = None
        self.assertEqual((409, 409), (self.post(hw.ORDER_PATH, {"item": "a", "before": "b"})[0], self.post(hw.ITEM_PATH, {"item": "a"})[0]))


if __name__ == "__main__":
    unittest.main()
