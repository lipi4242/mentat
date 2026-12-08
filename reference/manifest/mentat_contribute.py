#!/usr/bin/env python3
"""Upstream contribution: a fix the agent already made locally to Mentat's OWN files, offered back
to the public Mentat repo as a pull request, only if the owner turned it on and says yes.

    python3 -I .mentat/bin/mentat_contribute.py setting [on|off] [--repo .]
    python3 -I .mentat/bin/mentat_contribute.py draft --title TEXT --why TEXT [--tested TEXT]
        [--file F ...] [--base DIR | --checkout DIR] [--offline] [--names-file F ...] [--repo .]
    python3 -I .mentat/bin/mentat_contribute.py post DIR --approve CODE --owner-said "<reply>" [--dry-run] [--as-issue]

setting: mentat.json agent.upstream_contributions (absent = off; exit 8 while off). draft reads
only the files Mentat ships here (mentat_contribute_scope), refuses any other (exit 7), diffs them
against the release, redacts the text and stops on anything suspicious left in the text OR the
added lines (exit 2) or on a security problem (exit 5), and writes .mentat/contrib/<stamp>/ with
an approval CODE: the digest of the exact files, diff and text. Nothing leaves before post; post
needs that CODE and a plain yes (exit 3), the owner's gh (exit 4: the draft stays), 2 a day (exit 6).
"""
import argparse
import datetime
import json
import pathlib
import sys
for _s in (sys.stdin, sys.stdout, sys.stderr):  # Windows: a pipe is the ANSI code page, not UTF-8
    getattr(_s, "reconfigure", lambda **k: None)(encoding="utf-8", errors="replace")

HERE = pathlib.Path(__file__).resolve().parent
sys.path.append(str(HERE))  # at the END: with `python3 -I` a planted module here cannot shadow the stdlib
import mentat_bugreport as bug  # noqa: E402
import mentat_bugreport_env as env  # noqa: E402
import mentat_contribute_base as origin  # noqa: E402
import mentat_contribute_gh as gh  # noqa: E402
import mentat_contribute_scope as scope  # noqa: E402
import mentat_contribute_text as words  # noqa: E402

KEY = "upstream_contributions"
DAILY_LIMIT = 2
MAX_LINES = 400  # a fix is small; a bigger change is an issue for the maintainers, not a PR from here


def enabled(repo):
    return ((scope._json(repo / "mentat.json").get("agent") or {}).get(KEY)) is True


def cmd_setting(a):
    repo = pathlib.Path(a.repo).resolve()
    if a.value:
        import mentat_manifest as mm  # brain-owned agent section, written under the lock (mentat-json.md rule 2)
        mm.update("brain", "agent", {KEY: a.value == "on"}, repo)
    print("upstream contributions: %s" % ("on" if enabled(repo) else "off"))
    return 0


def cmd_draft(a):
    repo = pathlib.Path(a.repo).resolve()
    if not enabled(repo):
        print("OFF: upstream contributions are off (mentat.json agent.%s). Offer a bug report instead." % KEY)
        return 8
    version = scope._json((pathlib.Path(a.checkout) if a.checkout else HERE) / "release.json").get("version")
    if not version:
        print("STOP: no release version here, so there is no release to diff against.")
        return 7
    tag = "v" + version
    try:
        if a.checkout:
            entries = scope.checkout(a.checkout, tag)
        else:
            base = origin.release_tree(a.base, repo, tag, version, a.offline)
            if base is None:
                print("OFFLINE: the original %s files are needed for the diff and could not be fetched. Nothing "
                      "left this machine; run draft again online, or pass --base <a Mentat %s tree>." % (tag, tag))
                return 4
            entries = dict(scope.brain_tools(repo, HERE, base), **scope.engine(repo, base))
        changes = scope.changed(entries, a.file)
    except (scope.ScopeError, OSError, UnicodeDecodeError) as exc:
        print("STOP: %s. Nothing written." % exc)
        return 7
    if not changes:
        print("STOP: no Mentat file differs from %s here: nothing to contribute." % tag)
        return 7
    names = env.private_names(repo, a.names_file or [])
    d = dict(words.build(a.title, a.why, a.tested, names), repo=gh.UPSTREAM, tag=tag, local=[c[0] for c in changes],
             files=[{"public": p, "base": b, "new": n} for _, p, b, n in changes])
    d["patch"] = "".join(words.diff(f["public"], f["base"], f["new"]) for f in d["files"])
    if sum(1 for l in d["patch"].splitlines() if l[:1] in "+-") > MAX_LINES:
        print("STOP: the change is over %d lines: report it as an issue (bug-report) instead." % MAX_LINES)
        return 7
    left = words.leaks(d, names)
    if left:
        print("STOP: suspicious content is left in %s. Nothing written; tell the owner, and fix it in the "
              "file or the text (never by turning the check off)." % "; ".join(left))
        return 2
    d["security"] = a.security or (not a.not_security and bool(bug.SECURITY.search(a.title + " " + a.why)))
    d["digest"] = words.digest(d)
    d["branch"] = "mentat-fix-" + d["digest"][:12]
    out = repo / ".mentat/contrib" / datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out.mkdir(parents=True, exist_ok=True, mode=0o700)
    (out.parent / ".gitignore").write_bytes(b"*\n")
    for name, text in (("draft.json", json.dumps(d, indent=2, ensure_ascii=False) + "\n"),
                       ("draft.md", words.render(d)), ("fix.patch", d["patch"])):
        (out / name).write_bytes(text.encode("utf-8"))
        (out / name).chmod(0o600)  # the originals and the fix: for the owner's eyes only
    print("DRAFT %s\n\n%s" % (out, words.render(d)))
    if d["security"]:
        print("SECURITY: this fixes a security problem. Do NOT open a public PR. Tell the owner to report it "
              "privately: %s" % bug.ADVISORY)
        return 5
    print("\nASK the owner on your normal channel, showing everything above word for word: open this pull "
          "request from your GitHub account? Only on a clear yes run:\n  post %s --approve %s --owner-said "
          "\"<their reply>\"" % (out, d["digest"]))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    se = sub.add_parser("setting")
    se.add_argument("value", nargs="?", choices=("on", "off"))
    dr = sub.add_parser("draft")
    dr.add_argument("--title", required=True)
    dr.add_argument("--why", required=True)
    dr.add_argument("--tested")
    dr.add_argument("--file", action="append", help="only these fixed files (each must be one Mentat ships)")
    src = dr.add_mutually_exclusive_group()
    src.add_argument("--base", help="a Mentat release tree of the installed version (else MENTAT_SRC, ~/src/mentat, a clone)")
    src.add_argument("--checkout", help="a server checkout (a clone of the public repo): its tracked files")
    dr.add_argument("--offline", action="store_true", help="never fetch the original files")
    dr.add_argument("--security", action="store_true")
    dr.add_argument("--not-security", action="store_true")
    po = sub.add_parser("post")
    po.add_argument("dir")
    po.add_argument("--approve", required=True)
    po.add_argument("--owner-said", required=True)
    po.add_argument("--dry-run", action="store_true")
    po.add_argument("--as-issue", action="store_true", help="send the patch in an issue instead of a PR")
    for p in (se, dr, po):
        p.add_argument("--repo", default=".")
    for p in (dr, po):
        p.add_argument("--names-file", action="append")
    a = ap.parse_args(argv)
    if a.cmd == "post":
        import mentat_contribute_post as post
        return post.post(a, enabled, DAILY_LIMIT)
    return cmd_setting(a) if a.cmd == "setting" else cmd_draft(a)


if __name__ == "__main__":
    sys.exit(main())
