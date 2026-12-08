"""The words of a fix PR, and the one check every word passes before anything leaves.

build(title, why, tested, names) -> {title, body, message}: each field redacted, the body in the
public repo's PR template shape, the commit message with no trailer, no host, no path. leaks(d,
names) -> [where: kinds] over the FINAL title, body, commit message, file paths AND the added
lines of the diff (the code is not rewritten: a suspicious added line is a stop, never a quiet
edit). digest(d) binds the owner's yes to the exact files, diff and text; render(d) is what the
owner reads, word for word.
"""
import difflib
import hashlib
import json
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.append(str(HERE))  # at the END: with `python3 -I` a planted module here cannot shadow the stdlib
import mentat_bugreport_draft as shape  # noqa: E402
import mentat_bugreport_redact as red  # noqa: E402

MARKER = "<!-- mentat-fix-pr v1 -->"
FOOTER = ("---\n_Fix drafted by a Mentat agent (`contribute-fix` skill) after it fixed the bug locally: "
          "only Mentat's own files, checked by its redaction pass, then read and approved by its owner "
          "before it was sent._\n" + MARKER)
# zero-width, bidi and other invisible format characters: text that reads one way and is another
INVISIBLE = re.compile("[\u00ad\u061c\u180e\u200b-\u200f\u202a-\u202e\u2060-\u2064\u2066-\u206f\ufeff]")
CORE = ("repo", "tag", "files", "patch", "title", "body", "message", "security")


HEADS = ("## What and why\n\n", "\n\n## How you tested it\n\n", "\n\n## Checklist\n\n"
         "- [x] No tokens, keys, e-mail addresses or personal paths in the change or the description.\n"
         "- [x] Only files Mentat ships are in the change.\n\n", FOOTER, "fix: ", "_not given_")


def _ours_out(text):
    """Our own fixed words are not checked: a person named Owner or Approved is not a stop on the footer
    (their name in the USER's words still is). Each piece is a constant of this file, never input."""
    for piece in HEADS:
        text = text.replace(piece, "\n")
    return text


def build(title, why, tested, names):
    t = shape.title_of(red.redact(title, names)[0])
    w = shape.no_mentions(red.redact(why.strip(), names)[0]) or "_not given_"
    h = shape.no_mentions(red.redact((tested or "").strip(), names)[0]) or "_not given_"
    body = HEADS[0] + w + HEADS[1] + h + HEADS[2] + FOOTER + "\n"
    return {"title": t, "body": body, "message": "%s%s\n\n%s\n" % (HEADS[4], t, w)}


def leaks(d, names):
    where = []
    for label, text in (("title", d["title"]), ("body", d["body"]), ("commit message", d["message"])):
        left = red.residue(_ours_out(text), names) + (["invisible character"] if INVISIBLE.search(text) else [])
        if left:
            where.append("%s: %s" % (label, ", ".join(left)))
    for f in d["files"]:
        added = f["public"] + "\n" + added_lines(f["base"], f["new"])
        left = red.residue(added, names) + (["invisible character"] if INVISIBLE.search(added) else [])
        if left:
            where.append("the diff of %s: %s" % (f["public"], ", ".join(left)))
    return where


def digest(d):
    core = {k: d.get(k) for k in CORE}
    core["files"] = [{k: f[k] for k in ("public", "base", "new")} for f in d.get("files", [])]
    return hashlib.sha256(json.dumps(core, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def render(d):
    return ("TARGET: a pull request to %s (base %s), from a fork in YOUR GitHub account, branch %s\n"
            "AUTHOR: your GitHub login and its <id>+<login>@users.noreply.github.com address, UTC date "
            "(nothing from this machine's git)\n\nTITLE: %s\n\nBODY:\n%s\nCOMMIT MESSAGE:\n%s\nDIFF (%d file%s):\n%s"
            % (d["repo"], d["tag"], d["branch"], d["title"], d["body"], d["message"], len(d["files"]),
               "" if len(d["files"]) == 1 else "s", d["patch"]))


def diff(public, a, b):
    return "".join(difflib.unified_diff(a.splitlines(True), b.splitlines(True), "a/" + public, "b/" + public))


def added_lines(a, b):
    """Every added line, including one whose own text starts with "++ " (skip only the 2 header lines)."""
    lines = list(difflib.unified_diff(a.splitlines(True), b.splitlines(True), "a", "b"))[2:]
    return "".join(l[1:] for l in lines if l.startswith("+"))
