"""`mentat_contribute.py post`: every check again on the stored draft, then the owner's gh.

Order (each a stop, nothing sent): the feature is on; not a security fix (exit 5); the CODE is the
digest of this exact draft and the stored diff is the diff of the stored files (exit 3); the reply
is a plain yes (exit 3); nothing suspicious left (exit 2); under the daily limit (exit 6); then
--dry-run prints the plan and stops; no gh or no network (exit 4) leaves the draft for later.
--as-issue sends the same diff as a patch in an issue instead of a PR.
"""
import datetime
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.append(str(HERE))  # at the END: with `python3 -I` a planted module here cannot shadow the stdlib
import mentat_bugreport as bug  # noqa: E402
import mentat_bugreport_draft as shape  # noqa: E402
import mentat_bugreport_env as env  # noqa: E402
import mentat_contribute_gh as gh  # noqa: E402
import mentat_contribute_text as words  # noqa: E402


def _consistent(d):
    patch = "".join(words.diff(f["public"], f["base"], f["new"]) for f in d.get("files", []))
    return bool(d.get("files")) and patch == d.get("patch") and d.get("branch") == "mentat-fix-" + d["digest"][:12]


def issue_body(d):
    return "%s\n### The patch (against %s)\n\n%s\n" % (d["body"].replace(words.MARKER, "").rstrip() + "\n",
                                                        d["tag"], shape.fence(d["patch"], "diff"))


def post(a, enabled, limit):
    repo = pathlib.Path(a.repo).resolve()
    out = pathlib.Path(a.dir)
    d = json.loads((out / "draft.json").read_text(encoding="utf-8"))
    if not enabled(repo):
        print("OFF: upstream contributions are off. Nothing sent.")
        return 8
    if d.get("security"):
        print("REFUSED: a security fix is never public. Report it privately: %s" % bug.ADVISORY)
        return 5
    if d.get("repo") != gh.UPSTREAM or a.approve != d.get("digest") or words.digest(d) != d.get("digest") \
            or not _consistent(d):
        print("NOT APPROVED: the code does not match this exact draft. Show the owner the current draft and ask again.")
        return 3
    said = a.owner_said or ""
    if not bug.YES.match(said):
        print("NOT APPROVED: the owner's reply is not a clear yes (%r). Nothing sent." % said[:40])
        return 3
    left = words.leaks(d, env.private_names(repo, a.names_file or []))
    if left:
        print("STOP: suspicious content in %s. Nothing sent; draft it again." % "; ".join(left))
        return 2
    log = out.parent / "posted.log"
    if bug._posted_today(log) >= limit:
        print("LIMIT: %d contributions were sent today already. Nothing sent." % limit)
        return 6
    kind = "an issue with the patch" if a.as_issue else "a pull request"
    if a.dry_run:
        print("DRY RUN: would send %s to %s from a fork in the owner's account, branch %s, %d file(s): %s"
              % (kind, d["repo"], d["branch"], len(d["files"]), ", ".join(f["public"] for f in d["files"])))
        return 0
    why = gh.available()
    if why:
        print("NOT SENT: %s. The draft stays in %s (draft.md, fix.patch); run post again later, or the owner "
              "can open it by hand." % (why, out))
        return 4
    try:
        if a.as_issue:
            url = gh.open_issue(d, issue_body(d))
        else:
            login, noreply = gh.identity()
            url = gh.open_pr(d, login, noreply)
    except gh.GhError as exc:
        print("NOT SENT: %s. The draft stays in %s; nothing else was changed here." % (exc, out))
        return 4
    now = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    (out / "approval.json").write_bytes((json.dumps({"at": now, "owner_said": said, "url": url}) + "\n").encode("utf-8"))
    with log.open("a", encoding="utf-8", newline="\n") as fh:
        fh.write("%s %s\n" % (now, url))
    print("SENT: %s" % url)
    return 0
