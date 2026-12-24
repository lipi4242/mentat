"""The usual loss: the budget runs out, the task is paused, and the window is closed."""
import json

from pair_vanished import HEAD, LATER, Vanished


class PausedAndGone(Vanished):
    def pause(self):
        self.own("quota", "p", "T", "r", "1", "1")

    def pools(self, **names):
        path = self.root / ".git/mentat-pair-v1/policy.json"
        path.write_text(json.dumps({"g": {getattr(self, who): {
            "pool": name, "paths": ["src"], "roles": ["implement"]} for who, name in names.items()}}))
        path.chmod(0o600)

    def test_the_owner_can_give_a_paused_task_to_someone_else(self):
        self.pause()
        self.end()
        self.assertFalse(self.move()["paused"])
        taken = self.call(self.b, "take", "t", "T", "r", "2", "1")
        self.assertEqual((self.b, False, HEAD), (taken["owner"], taken["paused"], taken["head"]))
        self.call(self.b, "checkpoint", "s", "T", "r", "3", "0", "b" * 40, "next")
        self.assertRaises(ValueError, self.own, "resume", "late", "T", "r", "1", "1", "budget-checked")

    def test_a_living_owner_keeps_the_paused_task(self):
        self.pause()
        self.refused("still runs")
        self.assertTrue(self.call(self.c, "recover", "T")["paused"])

    def test_not_to_a_session_on_the_same_budget(self):
        self.pools(a="shared", b="shared", c="other")
        self.pause()
        self.end()
        with self.assertRaisesRegex(ValueError, "same budget"):
            self.move()
        self.assertTrue(self.call(self.c, "recover", "T")["paused"])

    def test_not_to_a_session_whose_budget_is_gone_too(self):
        self.pools(a="first", b="second", c="third")
        self.pause()
        self.db.execute("INSERT INTO exhausted_pool VALUES('g','second',?)", (LATER,))
        self.db.commit()
        self.end()
        with self.assertRaisesRegex(ValueError, "budget"):
            self.move()
