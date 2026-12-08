#!/usr/bin/env python3
"""The plan (terv) data model and its validator. Stdlib only, imports nothing local.

A plan is the data of one plan artifact (skills/terv): the same collections the page keeps in
its database, in one JSON file (plan.json):

    {"format": "mentat-terv/1", "url": "https://claude.ai/..." | null,
     "meta":   {title, kind: focus|delegate, started: YYYY-MM-DD, path: [{title, url|null}],
                summary?, source?, workplace?, lang?: hu|en},
     "acs":    {id: {parent: id|null, order, text, status: none|defined|review|done}},
     "phases": {id: {order, title}},
     "steps":  {id: {phase, order, text, status: todo|doing|done, acs: [id], child: {title, url}|null}},
     "log":    {id: {at, text}}}

problems(plan) -> [str]: empty when the plan is valid. Every link is https or null; an AC's
parent exists and the AC tree has no cycle; a step's phase and every AC it names exist.
LEGACY: the Hungarian status values written before 0.8; mentat_terv_io reads them as the English
ones, and the validator accepts only the English, so nothing writes the old values again.
"""
import re
import urllib.parse

FORMAT = "mentat-terv/1"
COLLECTIONS = ("acs", "phases", "steps", "log")
KINDS = ("focus", "delegate")
AC_STATUS = ("none", "defined", "review", "done")
STEP_STATUS = ("todo", "doing", "done")
LEGACY = {"acs": {"nincs": "none", "kesz": "defined", "elkeszult": "done"}, "steps": {"folyamatban": "doing"}}
LANGS = ("hu", "en")
DOC_ID = re.compile(r"^(?!\.\.?$)[A-Za-z0-9_\-.~:@+]{1,200}$")  # the artifact database's doc id
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}")


def https_or_none(url):
    """True for None or an https:// link with a host; javascript:, http:, data: and the rest are not."""
    if url is None:
        return True
    if not isinstance(url, str):
        return False
    try:
        u = urllib.parse.urlsplit(url)
    except ValueError:
        return False
    return u.scheme == "https" and bool(u.hostname) and not any(c.isspace() for c in url)


def _text(v):
    return isinstance(v, str) and v.strip() != ""


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _link_list(path, where):
    if not isinstance(path, list):
        return ["%s: a list of {title, url} expected" % where]
    out = []
    for i, p in enumerate(path):
        if not isinstance(p, dict) or not _text(p.get("title")):
            out.append("%s[%d]: title missing" % (where, i))
        elif not https_or_none(p.get("url")):
            out.append("%s[%d]: url is not https (%r)" % (where, i, p.get("url")))
    return out


def _meta(m):
    if not isinstance(m, dict):
        return ["meta: an object expected"]
    out = [] if _text(m.get("title")) else ["meta.title missing"]
    if m.get("kind") not in KINDS:
        out.append("meta.kind must be one of %s, not %r" % ("/".join(KINDS), m.get("kind")))
    if not (isinstance(m.get("started"), str) and DATE.match(m["started"])):
        out.append("meta.started: YYYY-MM-DD expected, not %r" % m.get("started"))
    if m.get("lang") not in (None,) + LANGS:
        out.append("meta.lang must be hu or en, not %r" % m.get("lang"))
    for k in ("summary", "source", "workplace"):
        if m.get(k) is not None and not isinstance(m[k], str):
            out.append("meta.%s: text expected" % k)
    return out + _link_list(m.get("path", []), "meta.path")


def _acs(acs):
    out = []
    for i, a in acs.items():
        if a.get("parent") is not None and a["parent"] not in acs:
            out.append("acs/%s: parent %r does not exist" % (i, a["parent"]))
        if a.get("status") not in AC_STATUS:
            out.append("acs/%s: status must be one of %s, not %r" % (i, "/".join(AC_STATUS), a.get("status")))
        if not _num(a.get("order")):
            out.append("acs/%s: order must be a number" % i)
        if not isinstance(a.get("text"), str):
            out.append("acs/%s: text missing" % i)
    for i in acs:  # walk up from every AC: meeting itself again is a cycle
        seen, cur = {i}, acs[i].get("parent")
        while cur in acs:
            if cur in seen:
                out.append("acs/%s: the parent chain is a cycle" % i)
                break
            seen.add(cur)
            cur = acs[cur].get("parent")
    return out


def _steps(steps, phases, acs):
    out = []
    for i, s in steps.items():
        if s.get("phase") not in phases:
            out.append("steps/%s: phase %r does not exist" % (i, s.get("phase")))
        if s.get("status") not in STEP_STATUS:
            out.append("steps/%s: status must be one of %s, not %r" % (i, "/".join(STEP_STATUS), s.get("status")))
        if not _num(s.get("order")):
            out.append("steps/%s: order must be a number" % i)
        if not isinstance(s.get("text"), str):
            out.append("steps/%s: text missing" % i)
        refs = s.get("acs", [])
        if not isinstance(refs, list):
            out.append("steps/%s: acs must be a list" % i)
            refs = []
        out += ["steps/%s: AC %r does not exist" % (i, r) for r in refs if r not in acs]
        child = s.get("child")
        if child is not None:
            out += _link_list([child], "steps/%s.child" % i)
    return out


def problems(plan):
    """[] for a valid plan, otherwise one line per problem."""
    if not isinstance(plan, dict):
        return ["the plan is not a JSON object"]
    out = [] if plan.get("format") == FORMAT else ["format must be %r" % FORMAT]
    if not https_or_none(plan.get("url")):
        out.append("url is not https (%r)" % plan.get("url"))
    out += _meta(plan.get("meta"))
    cols = {}
    for c in COLLECTIONS:
        col = plan.get(c, {})
        if not isinstance(col, dict) or not all(isinstance(d, dict) for d in col.values()):
            out.append("%s: an object of {id: document} expected" % c)
            col = {}
        out += ["%s/%s: not a valid document id" % (c, i) for i in col if not DOC_ID.match(i)]
        cols[c] = col
    out += _acs(cols["acs"])
    out += ["phases/%s: order must be a number" % i for i, p in cols["phases"].items() if not _num(p.get("order"))]
    out += _steps(cols["steps"], cols["phases"], cols["acs"])
    out += ["log/%s: text missing" % i for i, d in cols["log"].items() if not isinstance(d.get("text"), str)]
    return out
