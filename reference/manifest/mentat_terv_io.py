#!/usr/bin/env python3
"""Moving a plan between its two copies, and the two rules computed from it. Stdlib only.

The artifact's database is the live copy where the Artifact tools exist; plan.json in the repo
is the file mirror (and the only copy on a server without them). This module:
- from_dir(dir): the plan from an ArtifactData read with out_dir (<dir>/<collection>/<id>.json);
- batch(plan, base=None, versions=None): the ArtifactData batch writes (chunks of at most 50)
  that make the database equal to plan; with base (the plan as last read) only what differs;
- child_path(parent, parent_url): the `path` of a sub-plan under a step of parent;
- review(plan): whether the review may start (every step done) and whether the plan may close.
- normalize(plan): status values written before 0.8 (Hungarian) read as the English ones;
  load() and from_dir() do it, so every write after a read is English.
"""
import json
import pathlib

from mentat_terv_schema import AC_STATUS, COLLECTIONS, FORMAT, LEGACY, https_or_none

BATCH_MAX = 50  # ArtifactData: at most 50 writes in one batch


def empty(title, kind, started, lang="hu", path=None, url=None):
    return {"format": FORMAT, "url": url,
            "meta": {"title": title, "kind": kind, "started": started, "lang": lang, "path": path or []},
            "acs": {}, "phases": {}, "steps": {}, "log": {}}


def normalize(plan):
    """The plan with every pre-0.8 status value replaced by its English one (in place; returned)."""
    for col, old_new in LEGACY.items():
        for doc in (plan.get(col) or {}).values() if isinstance(plan.get(col), dict) else ():
            if isinstance(doc, dict) and doc.get("status") in old_new:
                doc["status"] = old_new[doc["status"]]
    return plan


def load(path):
    """plan.json, with pre-0.8 status values read as the English ones."""
    return normalize(json.loads(pathlib.Path(path).read_text(encoding="utf-8")))


def write(path, text):
    """UTF-8 with LF on every OS (text mode would write CRLF on Windows): bytes. Makes the folder."""
    pathlib.Path(path).parent.mkdir(parents=True, exist_ok=True)
    pathlib.Path(path).write_bytes(text.encode("utf-8"))


def save(plan, path):
    """Stable, diff-friendly JSON: sorted keys, one trailing newline; written whole, then renamed."""
    p = pathlib.Path(path)
    tmp = p.with_name(p.name + ".tmp")
    write(tmp, json.dumps(plan, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    tmp.replace(p)


def _read(f):
    doc = json.loads(f.read_text(encoding="utf-8"))
    if not isinstance(doc, dict):
        raise ValueError("%s: not a JSON object" % f)
    return doc


def from_dir(root, url=None):
    """The plan from <root>/meta/plan.json and <root>/<collection>/*.json (an out_dir read)."""
    root = pathlib.Path(root)
    meta = root / "meta" / "plan.json"
    if not meta.is_file():
        raise ValueError("%s is missing: read the meta collection into the same out_dir" % meta)
    plan = {"format": FORMAT, "url": url, "meta": _read(meta)}
    for c in COLLECTIONS:
        d = root / c
        plan[c] = {f.stem: _read(f) for f in sorted(d.glob("*.json"))} if d.is_dir() else {}
    return normalize(plan)


def _docs(plan):
    out = {("meta", "plan"): plan.get("meta") or {}}
    for c in COLLECTIONS:
        out.update({(c, i): d for i, d in (plan.get(c) or {}).items()})
    return out


def batch(plan, base=None, versions=None):
    """[[write, ...], ...]: set for every new or changed document, delete for one gone since base.

    versions maps "collection/id" to the version last read; a write to a document that exists
    (it is in base) carries it as if_version, and a missing version is an error, never an
    unpinned overwrite of someone's edit."""
    new, old, versions = _docs(plan), _docs(base) if base else {}, versions or {}
    writes = []
    for key in sorted(set(new) | set(old)):
        if key in new and old.get(key) == new[key]:
            continue
        w = {"op": "set" if key in new else "delete", "collection": key[0], "doc_id": key[1]}
        if key in new:
            w["data"] = new[key]
        if key in old:
            v = versions.get("%s/%s" % key)
            if v is None:
                raise ValueError("%s/%s exists: its version is needed (read it, then pass --versions)" % key)
            w["if_version"] = v
        writes.append(w)
    return [writes[i:i + BATCH_MAX] for i in range(0, len(writes), BATCH_MAX)]


def child_path(parent, parent_url):
    """A sub-plan's place in the tree: the parent's path plus the parent itself."""
    if not parent_url or not https_or_none(parent_url):
        raise ValueError("the parent plan's link must be https (got %r)" % (parent_url,))
    meta = parent.get("meta") or {}
    return [dict(p) for p in meta.get("path") or []] + [{"title": meta.get("title"), "url": parent_url}]


def review(plan):
    """{state, ...}: no-steps | in-progress (a step is open) | may-start (every step done, an AC
    is not done) | may-close (every step done and every AC done)."""
    steps, acs = plan.get("steps") or {}, plan.get("acs") or {}
    counts = {s: sum(1 for a in acs.values() if a.get("status") == s) for s in AC_STATUS}
    open_steps = sorted(i for i, s in steps.items() if s.get("status") != "done")
    open_acs = sorted(i for i, a in acs.items() if a.get("status") != "done")
    if not steps:
        state = "no-steps"
    elif open_steps:
        state = "in-progress"
    elif open_acs:
        state = "may-start"
    else:
        state = "may-close"
    undefined = sorted(i for i, a in acs.items() if a.get("status") == "none")
    return {"state": state, "open_steps": open_steps, "open_acs": open_acs,
            "undefined_acs": undefined, "ac_counts": counts}
