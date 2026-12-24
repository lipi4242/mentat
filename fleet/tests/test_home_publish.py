"""A kihelyezés: próbafuttatás alapból, a védelem előbb, a cím utoljára, és félbeszakadva is visszavonható."""
import contextlib
import io
import json
from pathlib import Path
import stat
import tempfile
import unittest
from unittest import mock

from fleet import home_cloudflare as hc, home_door, home_publish as hp


class Fake:
    """A Cloudflare API szerepében: jegyzi a sorrendet, és kérésre egy lépésnél elromlik."""

    def __init__(self, broken=None, lost=None, **have):
        self.calls, self.broken, self.lost, self.have, self.there = [], broken, lost, have, {}

    def __call__(self, method, path, body=None):
        kind = path.split("?")[0].rstrip("/").rsplit("/", 1)[-1]
        self.calls.append((method, path, body))
        if self.broken == (method, kind):
            raise hc.Stop("elromlott")
        if method == "DELETE" or method == "PUT":
            return None
        if method == "POST":
            self.there[kind] = [{"id": "idegen", "name": "Mentat Home"}, {**body, "id": kind + "-1"}]
            if kind == self.lost:
                raise hc.Stop("a válasz elveszett")
            return {"id": kind + "-1", "aud": "az-app"}
        if kind == "zones":
            return [{"id": "z", "account": {"id": "a"}}] if path.endswith("=pelda.hu") else []
        return self.have.get(kind, {"organizations": {"auth_domain": "ceg.cloudflareaccess.com"}, "identity_providers": [{"id": "i"}], "token": "ALAGUTKULCS"}.get(kind, []))

    def made(self):
        return [p.rsplit("/", 1)[-1] for m, p, _ in self.calls if m == "POST"]


class Publish(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.base = self.home / ".config/mentat"
        self.base.mkdir(parents=True)
        (self.base / "home.json").write_text('{"manager": "zeno"}')
        patch = mock.patch.dict("os.environ", {"CLOUDFLARE_API_TOKEN": "APIKULCS"})
        patch.start()
        self.addCleanup(patch.stop)

    def run_it(self, *argv, cf=None, look=None):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            try:
                code = hp.main(list(argv), self.home, lambda token: cf, look or (lambda url: (403, "")))
            except SystemExit as e:
                code = e.code
        self.assertNotIn("KULCS", out.getvalue())
        return code, out.getvalue()

    def cfg(self):
        return json.loads((self.base / "home.json").read_text())

    WANT = ("cloudflare", "--host", "Home.pelda.hu", "--email", "en@example.com")

    def test_dry_by_default(self):
        cf = Fake()
        self.assertEqual(0, self.run_it(*self.WANT, cf=cf)[0])
        self.assertEqual(([], {"manager": "zeno"}), (cf.calls, self.cfg()))

    def test_protection_first_address_last(self):
        cf = Fake()
        self.assertEqual(0, self.run_it(*self.WANT, "--do", cf=cf)[0])
        self.assertEqual(["policies", "apps", "cfd_tunnel", "dns_records"], cf.made())
        policy, app, tunnel, rules, dns = [b for m, _, b in cf.calls if m in ("POST", "PUT")]
        self.assertEqual(("allow", [{"email": {"email": "en@example.com"}}]), (policy["decision"], policy["include"]))
        first, last = rules["config"]["ingress"]
        self.assertEqual({"required": True, "teamName": "ceg", "audTag": ["az-app"]}, first["originRequest"]["access"])
        self.assertEqual("http_status:404", last["service"])
        self.assertEqual("zeno", self.cfg()["manager"])
        self.assertIsInstance(home_door.remote(self.cfg())[0], home_door.Signed)
        for name in ("home.json", "home-tunnel.token", "home-cloudflare.json"):
            self.assertEqual(0o600, stat.S_IMODE((self.base / name).stat().st_mode), name)
        self.assertEqual(1, self.run_it(*self.WANT, "--do", cf=Fake())[0])  # másodszorra nem ír rá

    def test_stops_before_touching_what_exists(self):
        for have in ({"dns_records": [{"id": "x"}]}, {"apps": [{"domain": "home.pelda.hu"}]}, {"organizations": None}, {"identity_providers": []}):
            cf = Fake(**have)
            self.assertEqual(1, self.run_it(*self.WANT, "--do", cf=cf)[0])
            self.assertEqual([], cf.made())
        self.assertEqual(1, self.run_it("cloudflare", "--host", "home.masik.hu", "--email", "en@example.com", "--do", cf=Fake())[0])
        self.assertEqual({"manager": "zeno"}, self.cfg())

    def test_half_done_can_be_undone(self):
        self.assertEqual(1, self.run_it(*self.WANT, "--do", cf=Fake(broken=("PUT", "configurations")))[0])
        self.assertNotIn("remote", self.cfg())
        cf = Fake()
        self.assertEqual(0, self.run_it("off", cf=cf)[0])
        self.assertEqual([], cf.calls)
        self.assertEqual(0, self.run_it("off", "--do", cf=cf)[0])
        self.assertEqual(["connections", "cfd_tunnel-1", "apps-1", "policies-1"], [p.rsplit("/", 1)[-1] for m, p, _ in cf.calls])
        self.assertFalse((self.base / "home-cloudflare.json").exists())

    def test_a_lost_answer_leaves_nothing_behind(self):
        for n, kind in enumerate(("policies", "apps", "cfd_tunnel", "dns_records")):
            cf = Fake(lost=kind)
            code, text = self.run_it(*self.WANT, "--do", cf=cf)
            self.assertEqual((1, True), (code, "off --do" in text), kind)
            after = Fake(**{k: v for k, v in cf.there.items()})
            self.assertEqual(0, self.run_it("off", "--do", cf=after)[0])
            gone = [p.rsplit("/", 1)[-1] for m, p, _ in after.calls if m == "DELETE" and not p.endswith("/connections")]
            self.assertEqual([k + "-1" for k in ("dns_records", "cfd_tunnel", "apps", "policies")][3 - n:], gone)
            self.assertFalse((self.base / "home-cloudflare.json").exists())

    def test_busy_tunnel_says_what_to_do_and_can_be_repeated(self):
        self.run_it(*self.WANT, "--do", cf=Fake())
        code, text = self.run_it("off", "--do", cf=Fake(broken=("DELETE", "cfd_tunnel-1")))
        self.assertEqual((1, True, True), (code, "állítsd le" in text, "home_service off" in text))
        cf = Fake()
        self.assertEqual(0, self.run_it("off", "--do", cf=cf)[0])
        self.assertEqual(["connections", "cfd_tunnel-1", "apps-1", "policies-1"], [p.rsplit("/", 1)[-1] for m, p, _ in cf.calls])

    def test_off_removes_the_address_before_the_protection(self):
        self.run_it(*self.WANT, "--do", cf=Fake())
        cf = Fake()
        self.run_it("off", "--do", cf=cf)
        self.assertEqual("dns_records-1", cf.calls[0][1].rsplit("/", 1)[-1])
        self.assertEqual({"manager": "zeno"}, self.cfg())
        self.assertFalse((self.base / "home-tunnel.token").exists())

    def test_tailscale(self):
        self.assertEqual(0, self.run_it("tailscale", "--host", "gep.halo.ts.net", "--email", "en@example.com", "--do")[0])
        self.assertIsInstance(home_door.remote(self.cfg())[0], home_door.Tailnet)
        self.assertEqual(1, self.run_it("tailscale", "--host", "nem cím", "--email", "en@example.com", "--do")[0])

    def test_check_finds_an_open_door(self):
        self.assertEqual(1, self.run_it("check")[0])
        self.run_it("tailscale", "--host", "gep.halo.ts.net", "--email", "en@example.com", "--do")
        self.assertIn("innen nem ellenőrizhető", self.run_it("check", look=lambda url: self.fail("nem bizonyítana semmit"))[1])
        self.run_it("off", "--do")
        self.run_it(*self.WANT, "--do", cf=Fake())
        login = (302, "https://ceg.cloudflareaccess.com/cdn-cgi/access/login/x")
        for answer, code in (((403, ""), 1), (login, 0), ((302, "https://evil.example/?x=ceg.cloudflareaccess.com/"), 1), ((200, ""), 1), ((302, "https://evil.example/"), 1), ((530, ""), 1)):
            self.assertEqual(code, self.run_it("check", look=lambda url, a=answer: a)[0], answer)

        def silent(url):
            raise OSError
        self.assertEqual(1, self.run_it("check", look=silent)[0])

    def test_unreadable_settings_are_not_overwritten(self):
        (self.base / "home.json").write_text("{félbe")
        self.assertEqual(1, self.run_it("tailscale", "--host", "gep.halo.ts.net", "--email", "en@example.com", "--do")[0])
        self.assertEqual("{félbe", (self.base / "home.json").read_text())


if __name__ == "__main__":
    unittest.main()
