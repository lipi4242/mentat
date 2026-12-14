#!/usr/bin/env python3
"""mentat_terv.py — the plan (terv) of a focus task: its file mirror and the checks around it.

    python3 .mentat/bin/mentat_terv.py new --title T --kind focus|delegate [--started D] [--lang hu|en]
                                       [--parent P.json --parent-url URL] --out plan.json
    python3 .mentat/bin/mentat_terv.py check plan.json            # exit 1 with one line per problem
    python3 .mentat/bin/mentat_terv.py import DIR [--url URL] --out plan.json [--md plan.md]
    python3 .mentat/bin/mentat_terv.py batch plan.json [--against base.json] [--versions v.json]
    python3 .mentat/bin/mentat_terv.py md plan.json [--out plan.md]
    python3 .mentat/bin/mentat_terv.py review plan.json           # no-steps|in-progress|may-start|may-close
    python3 .mentat/bin/mentat_terv.py child plan.json --url URL  # a sub-plan's path
    python3 .mentat/bin/mentat_terv.py page plan.json --out page.html  # this plan's copy of the page

import: DIR is an ArtifactData read with out_dir (meta, acs, phases, steps, log into one DIR).
batch: the writes for ArtifactData batch, a JSON list of batches of at most 50; with --against
only what differs, every existing document pinned with its version from --versions
({"acs/a1": 3, ...}). page: the template (terv.html) titled with the plan's title; publish THAT
file, one per plan (the Artifact tool updates the artifact published from the same path). Nothing here talks to the network: the agent does, with its own tools.
The procedure is skills/terv; the page is terv.html next to this file.
"""
import argparse
import datetime
import html
import json
import pathlib
import sys
for _s in (sys.stdin, sys.stdout, sys.stderr):  # Windows: a pipe is the ANSI code page, not UTF-8
    getattr(_s, "reconfigure", lambda **k: None)(encoding="utf-8", errors="replace")

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))  # FIRST, ahead of site-packages; stdlib clashes: test_syspath_idiom
import mentat_terv_io as tio  # noqa: E402
from mentat_terv_md import render  # noqa: E402
from mentat_terv_schema import KINDS, LANGS, problems  # noqa: E402

TEMPLATE = HERE / "terv.html"


def _valid_or_exit(plan, what):
    bad = problems(plan)
    if bad:
        print("%s: %d problem(s)\n" % (what, len(bad)) + "\n".join("  " + b for b in bad), file=sys.stderr)
        raise SystemExit(1)
    return plan


def cmd_new(a):
    path = []
    if a.parent:
        path = tio.child_path(_valid_or_exit(tio.load(a.parent), a.parent), a.parent_url)
    started = a.started or datetime.date.today().isoformat()
    plan = _valid_or_exit(tio.empty(a.title, a.kind, started, a.lang, path), "new plan")
    tio.save(plan, a.out)
    print(a.out)


def cmd_import(a):
    plan = _valid_or_exit(tio.from_dir(a.dir, a.url), a.dir)
    tio.save(plan, a.out)
    if a.md:
        tio.write(a.md, render(plan))
    print(a.out)


def cmd_batch(a):
    plan = _valid_or_exit(tio.load(a.plan), a.plan)
    base = tio.load(a.against) if a.against else None
    versions = json.loads(pathlib.Path(a.versions).read_text(encoding="utf-8")) if a.versions else None
    print(json.dumps(tio.batch(plan, base, versions), ensure_ascii=False, indent=1))


def cmd_md(a):
    text = render(_valid_or_exit(tio.load(a.plan), a.plan))
    if a.out:
        tio.write(a.out, text)
    else:
        sys.stdout.write(text)


def cmd_page(a):
    plan = _valid_or_exit(tio.load(a.plan), a.plan)
    title = html.escape(" ".join(plan["meta"]["title"].split()))
    page = TEMPLATE.read_text(encoding="utf-8").replace("<title>Terv</title>", "<title>%s</title>" % title, 1)
    tio.write(a.out, page)
    print(a.out)


def cmd_review(a):
    r = tio.review(_valid_or_exit(tio.load(a.plan), a.plan))
    print(r["state"])
    print(json.dumps(r, ensure_ascii=False))


def cmd_child(a):
    print(json.dumps(tio.child_path(_valid_or_exit(tio.load(a.plan), a.plan), a.url), ensure_ascii=False))


def main(argv=None):
    ap = argparse.ArgumentParser(prog="mentat_terv.py", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("new")
    p.add_argument("--title", required=True)
    p.add_argument("--kind", choices=KINDS, default="focus")
    p.add_argument("--started")
    p.add_argument("--lang", choices=LANGS, default="hu")
    p.add_argument("--parent")
    p.add_argument("--parent-url")
    p.add_argument("--out", required=True)
    p = sub.add_parser("check")
    p.add_argument("plan")
    p = sub.add_parser("import")
    p.add_argument("dir")
    p.add_argument("--url")
    p.add_argument("--out", required=True)
    p.add_argument("--md")
    p = sub.add_parser("batch")
    p.add_argument("plan")
    p.add_argument("--against")
    p.add_argument("--versions")
    p = sub.add_parser("md")
    p.add_argument("plan")
    p.add_argument("--out")
    p = sub.add_parser("page")
    p.add_argument("plan")
    p.add_argument("--out", required=True)
    for name in ("review", "child"):
        p = sub.add_parser(name)
        p.add_argument("plan")
    p.add_argument("--url", required=True)
    a = ap.parse_args(argv)
    if a.cmd == "new" and bool(a.parent) != bool(a.parent_url):
        ap.error("--parent and --parent-url go together")
    try:
        if a.cmd == "check":
            _valid_or_exit(tio.load(a.plan), a.plan)
            print("OK %s" % a.plan)
        else:
            globals()["cmd_" + a.cmd](a)
    except (OSError, ValueError) as e:  # a missing or broken file, a bad link: one line, no traceback
        raise SystemExit("mentat_terv %s: %s" % (a.cmd, e))
    return 0


if __name__ == "__main__":
    sys.exit(main())
