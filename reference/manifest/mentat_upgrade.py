#!/usr/bin/env python3
"""Upgrade a Mentat brain in place to the release next to this tool (UPGRADE.md, step 3).

    python3 -I .mentat/bin/mentat_upgrade.py inventory [--repo .]
    python3 -I .mentat/bin/mentat_upgrade.py plan --lang hu|en [--agent NAME]
    python3 -I .mentat/bin/mentat_upgrade.py apply --yes --lang hu|en [--agent NAME]
        [--adopt-onkep ROLE]... [--engine-src DIR] [--prove-question Q --prove-expect WORD...]

The downloaded files are checked against release.json before anything here runs. `plan` writes
nothing but .mentat/state/upgrade-plan.json; `apply` runs only that plan (an inventory that changed
since is a stop), only with --yes (the USER's yes), on a clean git tree, after a backup branch.
A fleet agent on a server gets its brain here, in its own folder; its running (unit, bridge) is
`fleet box-upgrade`'s, before this.
Last line: `MENTAT-UPGRADE OK` or `MENTAT-UPGRADE HIBA: <the one thing>`.
"""
import argparse
import importlib.util
import json
import pathlib
import sys
for _s in (sys.stdin, sys.stdout, sys.stderr):  # Windows: a pipe is the ANSI code page, not UTF-8
    getattr(_s, "reconfigure", lambda **k: None)(encoding="utf-8", errors="replace")

HERE = pathlib.Path(__file__).resolve().parent
# Nothing downloaded runs before it is checked. The folder is not yet on sys.path: mentat_verify
# (stdlib only) is loaded by its path, so a planted json.py cannot answer its imports. Only a
# clean folder then goes FIRST (ahead of site-packages; stdlib clashes: test_syspath_idiom).
_spec = importlib.util.spec_from_file_location("mentat_verify", HERE / "mentat_verify.py")
mentat_verify = sys.modules["mentat_verify"] = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mentat_verify)
_BAD = mentat_verify.verify(HERE)
if _BAD:
    print("MENTAT-UPGRADE HIBA: " + _BAD)
    sys.exit(1)
sys.path.insert(0, str(HERE))
import mentat_upgrade_blocks as blocks  # noqa: E402
import mentat_upgrade_inv as inv_mod  # noqa: E402
import mentat_upgrade_onkep as onkep  # noqa: E402
import mentat_upgrade_steps as steps  # noqa: E402

GO_ON = (" — the new files are in the folder, not committed; nothing has to be undone. Once the cause is gone: commit "
         "the USER's own changes, then these files, and run plan and apply again: they finish the rest")
BASE = "https://raw.githubusercontent.com/lipi4242/" + "mentat/v%s/"  # the tag of release.json
def release_version():
    for cand in (HERE / "release.json", HERE.parent.parent / "release.json"):  # installed, dev tree
        if cand.is_file():
            return json.loads(cand.read_text(encoding="utf-8"))["version"]
    raise SystemExit("MENTAT-UPGRADE HIBA: no release.json next to this tool")


def show_plan(root, inv, version, a):
    lines = ["KIND %s · from %s · to %s · language %s" % (inv["kind"], inv["installed"].get("brain") or
             (inv["engine"] or {}).get("version") or ("pre-0.5" if inv["kind"] == "pre-0.5" else "?"), version, a.lang)]
    lines += ["WARN " + w for w in inv["warnings"]]
    lines += ["SERVER a fleet agent: `fleet box-upgrade --to v%s` first (its running), then this plan (its brain); "
              "after it, a restart loads the new rules" % version] if inv["server"] else []
    lines += ["PLAN %-9s %s" % s for s in steps.plan(inv, version, BASE % version, a.lang)]
    for role, action, _, d in onkep.plan(root, inv["brain_root"], a.lang):
        if action == "offer":
            lines += ["OFFER onkep %s (adopt only on the USER's yes: --adopt-onkep %s):" % (role, role), d]
    return lines + blocks.ahead(root)


def apply(root, inv, version, a):
    base, lang = BASE % version, a.lang
    old = inv["installed"].get("brain") or ("pre-0.5" if inv["kind"] == "pre-0.5" else "old")
    name = steps.backup(root, old, version)
    if not name:
        return [], "the backup branch could not be made: nothing changed"
    done = ["BACKUP branch %s (the state before the upgrade; to undo the upgrade commit: git revert --no-edit "
            "<its sha>)" % name]
    text, changed, _ = blocks.refreshed((root / "AGENTS.md").read_text(encoding="utf-8"), lang, base, root)
    (root / "AGENTS.md").write_bytes(text.encode("utf-8"))
    done.append("AGENTS.md blocks refreshed: %s" % (", ".join(changed) or "none"))
    if not inv["brain_entry"]:
        problem = steps.manifest(root, inv, version, lang, a.agent)
        if problem:
            return done, problem
    import mentat_scaffold as sc
    done += sc.scaffold(root, lang, base)
    import mentat_manifest as mm
    mm.update("brain", "installed", version, root)
    problem = steps.role_files(root, done) or (inv["engine"] and steps.engine(root, version, a.engine_src))
    if problem:
        return done, problem + GO_ON
    if inv["engine"]:
        done.append("engine re-vendored at v%s, selftest green" % version)
    done += ["onkep %s: %s" % d for d in onkep.apply(root, inv["brain_root"], lang, version, a.adopt_onkep)]
    import mentat_self_image
    if mentat_self_image.write(root, lang):  # after the self-image blocks: it names the active roles
        done.append("AGENTS.md self-image rewritten")
    staged, problem = steps.commit(root, old, version, inv["brain_root"], lang)
    if problem:
        return done, problem
    done.append("committed %d file(s): %s" % (len(staged), inv_mod.git(root, "log", "--oneline", "-1").stdout.strip()))
    checked = blocks.check(root, lang, a)
    gone = blocks.GONE.match(checked[0][16:])
    return done + checked, "committed, but the skeleton is not whole: " + checked[0][16:] if gone else None


def main(argv=None):
    p = argparse.ArgumentParser(prog="mentat_upgrade.py")
    p.add_argument("command", choices=["inventory", "plan", "apply"])
    p.add_argument("--repo", default=".")
    p.add_argument("--lang", choices=["hu", "en"])
    p.add_argument("--agent", help="pre-0.5 only: the agent's name (ask the USER)")
    p.add_argument("--brain-root", metavar="DIR", help="pre-0.5 only: the notes folder, if the plan names a wrong one")
    p.add_argument("--yes", action="store_true", help="apply: the USER said yes to the plan")
    p.add_argument("--adopt-onkep", action="append", default=[], metavar="ROLE")
    p.add_argument("--engine-src", help="a local clone or mirror of the Mentat repo instead of GitHub")
    p.add_argument("--prove-question")
    p.add_argument("--prove-expect", action="append", default=[])
    a = p.parse_args(argv)
    root, version = pathlib.Path(a.repo).resolve(), release_version()
    inv = inv_mod.inventory(root, a.brain_root)
    a.agent = a.agent or inv["agent"]
    if a.command == "inventory":
        print(json.dumps(inv, indent=2, ensure_ascii=False))
        return 0
    a.lang = a.lang or inv["lang"]
    problem = inv_mod.blockers(inv, version, a.lang, a.agent, HERE)
    saved = root / ".mentat" / "state" / "upgrade-plan.json"
    if not problem and a.command == "plan":
        print("\n".join(show_plan(root, inv, version, a)))
        saved.parent.mkdir(parents=True, exist_ok=True)
        saved.write_bytes(json.dumps({"to": version, "fingerprint": inv_mod.fingerprint(inv)}).encode("utf-8"))
        print("MENTAT-UPGRADE OK: plan ready — show it to the USER; apply only after their yes")
        return 0
    if not problem and not a.yes:
        problem = "apply needs --yes: the USER's yes to the plan you showed"
    if not problem:
        try:
            ok = json.loads(saved.read_text(encoding="utf-8")) == {"to": version, "fingerprint": inv_mod.fingerprint(inv)}
        except (OSError, ValueError):
            ok = False
        problem = None if ok else "no current plan: run plan, show it to the USER, then apply"
    lines = []
    if not problem:
        lines, problem = apply(root, inv, version, a)
    print("\n".join(lines + ["MENTAT-UPGRADE HIBA: " + problem if problem else "MENTAT-UPGRADE OK"]))
    return 1 if problem else 0


if __name__ == "__main__":
    sys.exit(main())
