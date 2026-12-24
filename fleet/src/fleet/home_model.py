"""A Home közös adatmodellje: agent, repozitórium, munkacsomag, gép. Minden nézet ebből az egy válaszból épül.

Leírás: docs/design/2026-12-23-kozos-adatmodell.md. Teljes helyi út, folyamatszám és beszélgetés nem kerül bele.
"""
from __future__ import annotations
from pathlib import Path
import re
import time

from fleet import home_box, home_live, home_work
from fleet.home_boxes import Boxes
from fleet.home_packages import done, packages, state as backlog_state, tasks
from fleet.home_pairs import boards
from fleet.home_store import KEEP, Store

LOCAL = "helyi"
_NAME = re.compile(r"[a-z0-9][a-z0-9_-]{0,63}")  # ebből parancs is lesz, amit a gazda a termináljába másol


def provider(model: str | None, harness: str) -> str | None:
    """Ki szolgáltatja a modellt; amit nem ismerünk fel, az None, nem tipp."""
    m = (model or "").lower()
    if "/" in m:
        return m.split("/")[0]
    if not m:
        return None
    for start, name in (("claude", "anthropic"), ("opus", "anthropic"), ("sonnet", "anthropic"), ("haiku", "anthropic"), ("fable", "anthropic"),
                        ("gpt", "openai"), ("deepseek", "deepseek"), ("gemini", "google")):
        if m.startswith(start):
            return name
    return None


def text(v) -> str | None:
    return v if isinstance(v, str) else None


def bot(name) -> str | None:
    name = str(name or "").lstrip("@")
    return name if re.fullmatch(r"[A-Za-z0-9_]{3,64}", name) else None


def agent(ident, kind, name, machine, harness, repo, **more) -> dict:
    row = {"id": ident, "kind": kind, "name": name, "machine": machine, "harness": harness, "repo": repo, "role": None, "avatar": None, "folder": None,
           "model": None, "state": "unknown", "since": None, "seen": None, "doing": None, "telegram": None, "manager": False, "package": None, **more}
    return {**row, "provider": provider(row["model"], harness)}


class Model:
    def __init__(self, home: Path | None = None, processes=home_live.processes, now=time.time, opened=home_live.opened, boxes=None, store=None, box=home_box):
        self.home, self.processes, self.now, self.opened, self.box = Path(home or Path.home()), processes, now, opened, box
        self.boxes = boxes or Boxes(self.home / ".config/mentat/home.json")
        self.store, self.known, self.own = store or Store(self.home / ".local/state/mentat/home.json"), {}, (0.0, None)

    def _repo(self, repos: dict, where: dict, machine: str, runs: bool) -> str:
        """Egy repó egyszer szerepel, akárhány gépen és munkapéldányban él."""
        ident = where["slug"] or where.get("id") or f"{machine}:{where['name']}"
        row = repos.setdefault(ident, {"id": ident, "name": where["name"], "slug": where["slug"], "kind": "plain" if where["git"] else "folder"})
        if runs or (where["brain"] and row["kind"] != "agent"):
            row["kind"] = "agent" if runs else "mentat"
        return ident

    def _where(self, cwd: str) -> dict:
        """Hol fut; öt percig emlékszünk rá, a git nélküli válaszra egyig: lehet, hogy csak most nem sikerült."""
        at, where = self.known.get(cwd, (0.0, None))
        if not where or self.now() - at > (300 if where["git"] else 60):
            where = self.box.repo(cwd)
            self.known[cwd] = self.now(), where
        return where

    def _always(self, repos: dict, cfg: dict, boxes: dict) -> list[dict]:
        people, best = cfg.get("people") if isinstance(cfg.get("people"), dict) else {}, {}
        for target, box in boxes.items():
            data = box["data"] or {}
            live = {s["called"]: s for s in data.get("sessions", []) if isinstance(s, dict) and text(s.get("called")) and isinstance(s.get("repo"), dict)}
            for r in data.get("roster") or []:
                if not isinstance(r, dict) or not _NAME.fullmatch(str(r.get("agent"))):
                    continue
                name, here = r["agent"], r.get("here") is True
                if name in best and not here:
                    continue
                who, s = people.get(name) if isinstance(people.get(name), dict) else {}, live.get(text(r.get("rc_name"))) if here else None
                state = "off" if r.get("status") != "active" else "unknown" if not here or box["silent"] else \
                    home_live.state(s.get("status")) if s else "down" if r.get("process") == "down" else "unknown"
                since = home_live._ms(s.get("since")) if s else None
                best[name] = agent(name, "always", str(who.get("name") or name), target if here else None, "claude",
                                   self._repo(repos, s["repo"], target, True) if s else None, role=text(who.get("role")), model=text((s or {}).get("model")) or text(r.get("model")),
                                   avatar=text(((data.get("people") or {}).get(name) or {}).get("avatar")), state=state, since=since, seen=since,
                                   doing=text((s or {}).get("title")), telegram=bot(r.get("telegram_bot")), manager=name == cfg.get("manager"))
        return list(best.values())

    def _machines(self, cfg: dict, boxes: dict) -> list[dict]:
        if self.now() - self.own[0] > 60:
            self.own = self.now(), self.box.machine()
        named = cfg.get("machines") if isinstance(cfg.get("machines"), dict) else {}

        def doctor(target):
            box = next((b for b in cfg.get("boxes", []) if isinstance(b, dict) and b.get("ssh") == target), {})
            run = "~/src/mentat/fleet/bin/fleet doctor "
            return ("ssh " + target + " \"sudo -u " + box["as"] + " -H sh -c '" + run, "'\"") if box.get("as") else ("ssh " + target + " '" + run, "'")

        def row(ident, facts, state, seen, access, listed=True):
            n = named.get(ident) if isinstance(named.get(ident), dict) else {}
            return {"id": ident, "name": n.get("name") or (facts or {}).get("host") or ident.split("@")[-1], "place": n.get("place"),
                    "purpose": n.get("purpose"), "access": access, "doctor": access and doctor(ident), "state": state, "seen": seen, "facts": facts, "listed": listed}
        return [row(LOCAL, self.own[1], "up", self.now(), None)] + [
            row(t, (b["data"] or {}).get("machine"), "loading" if b["silent"] is None else "silent" if b["silent"] else "up", b["at"], "ssh " + t, (b["data"] or {}).get("roster", 0) is not None) for t, b in boxes.items()]

    def view(self) -> dict:
        now, box, repos, roots = self.now(), self.boxes.view(), {}, {}
        cfg, servers, alive = box.cfg, box.boxes, self.processes()
        listing = self.opened()
        found = home_live.local(self.home, lambda: alive, lambda: listing)
        rows, said, own = [], {}, home_work.declared(self.home, alive)
        for s in found or []:
            where = self._where(s.cwd)
            ident, folder = self._repo(repos, where, LOCAL, False), Path(s.cwd).name
            roots[ident] = where.get("common") or where["root"] + "/.git"
            rows.append(agent(s.id, "local", None, LOCAL, s.harness, ident, folder=folder if folder != where["name"] else None,
                              model=s.model, state=s.state, since=s.since, seen=s.since or s.started, doing=s.title))
            if s.pid in own:
                said[s.id] = own[s.pid]
        always = self._always(repos, cfg, servers)
        who = {p["id"]: name for b in servers.values() for name, p in ((b["data"] or {}).get("people") or {}).items() if p}
        shared, unreadable = boards(roots, found or [], now)
        items = box.items and box.items["data"]
        work = shared + packages(items, who, said)
        gone = [] if found is None else [a for a in self.store.remember(rows + always, now, ("codex",) if listing is None else ()) if a["kind"] == "local"]
        agents = always + rows + gone
        for a in gone:
            if a["repo"]:
                repos.setdefault(a["repo"], {"id": a["repo"], "name": re.split("[/:]", a["repo"])[-1], "slug": None, "kind": "plain"})
        for p in work:
            for g in p.pop("guests"):
                agents.append(agent(g["id"], "local", None, LOCAL, g["harness"], p["repo"], state=g["state"], since=g["seen"], seen=g["seen"]))
        known = {a["id"]: a for a in agents}
        for p in work:
            p["agents"] = [a for a in p["agents"] if a in known]
            p["lead"] = p["lead"] if p["lead"] in p["agents"] else None
            mine = [known[a] for a in p["agents"]]
            p["repo"] = p["repo"] or next((a["repo"] for a in mine if a["kind"] == "local" and a["id"] in said), None)
            for a in mine:
                a["package"] = a["package"] or p["id"]
            if p["repo"] and p["repo"] not in repos:
                repos[p["repo"]] = {"id": p["repo"], "name": p["repo"].split("/")[-1], "slug": p["repo"], "kind": "plain"}
        for a in agents:  # aki rég nem jelentkezett, eltűnik; aki rád vár vagy hibázott, az nem
            a["old"] = a["state"] not in ("needs_you", "stopped", "down") and (a["seen"] is None and a["state"] == "off" or a["seen"] is not None and now - a["seen"] > KEEP[a["kind"]])
        return {"schema": 1, "now": now, "readable": found is not None, "agents": agents, "repos": list(repos.values()), "packages": work,
                "machines": self._machines(cfg, servers), "done": done(items, who), "tasks": tasks(box.items, now), "unreadable_boards": unreadable, "ignored_boxes": getattr(box, "ignored", 0),
                "backlog": backlog_state(box)}
