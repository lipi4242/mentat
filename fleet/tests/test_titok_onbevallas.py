"""`fleet secrets approve --owner-msg`: a tulajdonos igenjét hordozó üzenet azonosítója (CISO #112, 7.).

Az `--owner-text` naplózott önbevallás, nem hitelesítés; az üzenet-azonosító nélküli jóváhagyást a
`fleet secrets audit` „önbevallás”-ként jelenti. A híd által aláírt jóváhagyás v2.

Contained*: a cél szülőmappájának symlinkre cserélése után minden titok- és nyugtaírás (jóváhagyás,
lefoglalás, nyugta, só, leltár és visszaállítása, a titok-kapu settings.json-ja,
Claude-token) hibával megáll, és nem ír ki a mappából.
"""
import _hermetic  # noqa: F401  (első import: HOME → tmp, lásd tests/_hermetic.py)
import json
import os
import shutil
import unittest
from pathlib import Path
from unittest import mock

from fleet import titok_hely as H, titok_iras as W, titok_jovahagy as J
from test_titok_mozgat import Base

ITEM = "copy:SZ_TOKEN:szervezo:vilma:a fogadó küldi a levelet"
FAILS = (OSError, W.ReceiptFailed)  # a symlinken át írás hibája; más kivétel (pl. TypeError) nem számít


class OwnerMsg(Base):
    def test_approve_eltarolja_az_uzenet_azonositot(self):
        rc, out = self.run_cli("secrets", "approve", "--item", ITEM, "--owner-text", "igen", "--owner-msg", "4711",
                               "--id", "uzenettel")
        self.assertEqual(rc, 0, out)
        doc = json.loads((J.H.approvals_dir(self.home) / "uzenettel.json").read_text())
        self.assertEqual(doc["owner_msg"], "4711")

    def test_audit_onbevallasnak_jelzi_az_uzenet_nelkulit(self):
        self.run_cli("secrets", "approve", "--item", ITEM, "--owner-text", "igen", "--id", "csak-szoveg")
        self.run_cli("secrets", "approve", "--item", ITEM, "--owner-text", "igen", "--owner-msg", "9", "--id", "uzenet")
        rc, out = self.run_cli("secrets", "audit")
        line = next(ln for ln in out.splitlines() if ln.startswith("önbevallás"))
        self.assertIn("csak-szoveg", line)
        self.assertNotIn("uzenet", line.replace("csak-szoveg", ""))
        self.assertEqual(J.self_declared(self.home), ["csak-szoveg"])



def snap(root: Path) -> dict:
    return {q.relative_to(root).as_posix(): q.read_bytes() if q.is_file() else None for q in root.rglob("*")}


class ContainedMixin:
    def swap(self, d: Path) -> None:
        """`d` → symlink egy `kint/` másolatra: az olvasás ugyanazt látja, az írás nem változtathat rajta."""
        out = self.home / "kint"
        if d.is_dir():
            shutil.copytree(d, out)
            d.rename(d.with_name(d.name + ".eredeti"))
        else:
            out.mkdir()
            d.parent.mkdir(parents=True, exist_ok=True)
        d.symlink_to(out, target_is_directory=True)

    def contained(self, label: str, fn, *args) -> None:
        with self.subTest(label):
            before = snap(self.home / "kint")
            with self.assertRaises(FAILS):
                fn(*args)
            self.assertEqual(snap(self.home / "kint"), before, "az írás kiment a mappából a symlinken át")


class Contained(ContainedMixin, Base):
    def test_approval_create_claim_consume(self):
        aid = self.approve(ITEM)
        args = (aid, "copy", "SZ_TOKEN", "szervezo", "vilma", self.home)
        self.swap(H.approvals_dir(self.home))
        self.contained("create", self.approve, ITEM)
        self.contained("claim", J.claim, *args)
        self.contained("consume", J.consume, *args)

    def test_receipt_and_salt(self):
        self.swap(H.base(self.home))
        self.contained("receipt", W.record, self.home, {"op": "put", "name": "N", "dest_path": "x", "hmac": "h"})
        self.contained("salt", H.receipt_salt, self.home)


class ContainedOthers(ContainedMixin, Base):
    """A leltár, a leltár-visszaállítás, a titok-kapu settings.json-ja (és mentése, visszagörgetése)
    és a Claude-token: a szülőmappa symlinkre cserélése után az írás nem megy ki a mappából."""
    def test_inventory_and_its_restore(self):
        from fleet import titok_cli as C, titok_leltar as L
        inv = L.scan(["vilma"], home=self.home)
        self.swap(H.base(self.home))
        self.contained("inventory", L.save, inv, self.home)
        with mock.patch.dict(os.environ, {"HOME": str(self.home)}), \
                mock.patch("fleet.essentials.local_agents", return_value=[]), \
                mock.patch("fleet.essentials.probe", return_value={}), \
                mock.patch("fleet.essentials.blocking", return_value=True), \
                mock.patch("fleet.essentials.format_probe", return_value=""):
            self.contained("inventory restore", C._leltar_breaks, b"{}", H.inventory_path(self.home), False)

    def test_gate_settings_register_and_rollback(self):
        from fleet import titok_kanari as K, titok_telepit as T
        root = self.home / ".claude-szervezo"
        (root / "settings.json").write_text("{}")
        (root / "settings.json.bak-titok-s0").write_text('{"regi": 1}')
        self.swap(root)
        self.contained("register", T._register, root, self.home, "s1")
        self.contained("rollback", K._rollback, root, "s0", self.home)

    def test_claude_token(self):
        from fleet import claude_auth
        self.swap(self.home / ".config/vilma")
        self.contained("token", claude_auth.store_token, {"agent": "vilma", "env_file": "vilma.env"}, "tok-HAMIS",
                       self.home, "")


if __name__ == "__main__":
    unittest.main()
