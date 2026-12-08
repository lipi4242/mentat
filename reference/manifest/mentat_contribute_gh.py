"""The GitHub side of a fix PR, through the owner's own `gh` login, and only after the approval check.

No local git is used: no commit, branch, reflog, config (user.email), hostname, GPG signature or
`format-patch` header of this machine is ever made or sent. The commit is built with the GitHub
API on the owner's fork, from exactly the approved file contents, with an author we set:
`<id>+<login>@users.noreply.github.com` (the identity GitHub already shows on the PR), a UTC
date, and a branch named after the approval code. Before the first upload, every file's base
text must be byte-for-byte the upstream blob at the release tag (git blob sha), so the unchanged
lines, the context and the removed lines are public already: only the reviewed added lines are new.
Every call names github.com (GH_HOST is ignored) and goes through _gh, so a test replaces `gh`.
"""
import base64
import datetime
import json
import hashlib
import os
import shutil
import subprocess
import tempfile
import time

UPSTREAM = "lipi4242/mentat"
BASE_BRANCH = "main"


class GhError(Exception):
    pass


ENV_DROP = ("GH_HOST", "GH_REPO", "GH_ENTERPRISE_TOKEN", "GITHUB_ENTERPRISE_TOKEN", "GH_DEBUG", "DEBUG")


def _gh(args, payload=None, timeout=60):
    env = {k: v for k, v in os.environ.items() if k not in ENV_DROP}
    if payload is None:
        cmd = ["gh", *args]
        fh = None
    else:
        fh = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8")
        json.dump(payload, fh)
        fh.close()
        cmd = ["gh", *args, "--input", fh.name]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout, env=env)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise GhError(str(exc)[:200])
    finally:
        if fh:
            os.unlink(fh.name)
    if r.returncode != 0:
        raise GhError(((r.stderr or r.stdout).strip().splitlines() or ["gh failed"])[0][:200])
    return r.stdout


def _api(path, payload=None, method=None, retries=1):
    args = ["api", "--hostname", "github.com", path] + (["-X", method or "POST"] if payload is not None or method else [])
    for attempt in range(retries):
        try:
            out = _gh(args, payload)
            return json.loads(out) if out.strip() else {}
        except GhError:
            if attempt == retries - 1:
                raise
            time.sleep(min(2 * (attempt + 1), 8))  # a new fork answers 404 for a few seconds


def available():
    if not shutil.which("gh"):
        return "the gh command is not installed"
    try:
        _gh(["auth", "status", "--hostname", "github.com"], timeout=15)
    except GhError:
        return "gh is not logged in (gh auth login), or GitHub cannot be reached"
    return None


def identity():
    me = _api("user")
    login, uid = me.get("login"), me.get("id")
    if not login or not isinstance(uid, int):
        raise GhError("gh did not return the account")
    return login, "%d+%s@users.noreply.github.com" % (uid, login)


def base(tag):
    ref = _api("repos/%s/git/ref/tags/%s" % (UPSTREAM, tag))["object"]
    if ref.get("type") == "tag":  # an annotated tag points at a tag object first
        ref = _api("repos/%s/git/tags/%s" % (UPSTREAM, ref["sha"]))["object"]
    commit = _api("repos/%s/git/commits/%s" % (UPSTREAM, ref["sha"]))
    return ref["sha"], commit["tree"]["sha"]


def blob_sha(text):
    data = text.encode("utf-8")
    return hashlib.sha1(b"blob %d\0" % len(data) + data, usedforsecurity=False).hexdigest()  # git blob id, not a security hash


def public_base(d):
    """(commit, tree, {path: mode}) of the tag upstream, after proving every base text IS its blob."""
    commit, tree = base(d["tag"])
    t = _api("repos/%s/git/trees/%s?recursive=1" % (UPSTREAM, tree))
    blobs = {e["path"]: e for e in t.get("tree", []) if e.get("type") == "blob"}
    bad = [f["public"] for f in d["files"] if blobs.get(f["public"], {}).get("sha") != blob_sha(f["base"])]
    if bad or t.get("truncated"):
        raise GhError("the original of %s is not the public %s file: nothing sent" % (", ".join(bad) or "a file", d["tag"]))
    return commit, tree, {p: e["mode"] for p, e in blobs.items()}


def fork(login):
    f = _api("repos/%s/forks" % UPSTREAM, {"default_branch_only": True})
    if (f.get("owner") or {}).get("login") != login or (f.get("source") or {}).get("full_name") != UPSTREAM:
        raise GhError("the fork GitHub returned is not %s's fork of %s" % (login, UPSTREAM))
    return f["full_name"]


def open_issue(d, body):
    commit, tree, known = public_base(d)
    issue = _api("repos/%s/issues" % UPSTREAM, {"title": "Fix: " + d["title"], "body": body})
    return issue.get("html_url") or "?"


def open_pr(d, login, noreply):
    """d is the approved draft: files [{public, base, new}], message, title, body, branch, tag."""
    commit, tree, known = public_base(d)
    repo = fork(login)
    entries = []
    for f in d["files"]:
        blob = _api("repos/%s/git/blobs" % repo, {"content": base64.b64encode(f["new"].encode()).decode(),
                                                   "encoding": "base64"}, retries=8)
        entries.append({"path": f["public"], "mode": known[f["public"]], "type": "blob", "sha": blob["sha"]})
    new_tree = _api("repos/%s/git/trees" % repo, {"base_tree": tree, "tree": entries})["sha"]
    when = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    who = {"name": login, "email": noreply, "date": when}
    new_commit = _api("repos/%s/git/commits" % repo, {"message": d["message"], "tree": new_tree,
                                                      "parents": [commit], "author": who, "committer": who})["sha"]
    _api("repos/%s/git/refs" % repo, {"ref": "refs/heads/" + d["branch"], "sha": new_commit})
    pr = _api("repos/%s/pulls" % UPSTREAM, {"title": d["title"], "body": d["body"], "base": BASE_BRANCH,
                                            "head": "%s:%s" % (repo.split("/")[0], d["branch"]),
                                            "maintainer_can_modify": False, "draft": False})
    return pr.get("html_url") or pr.get("url") or "?"
