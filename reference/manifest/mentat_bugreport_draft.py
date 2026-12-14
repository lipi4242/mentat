"""The shape of an agent-drafted bug report: the public repo's bug form, as Markdown.

build(fields, env_text) -> (title, body) of a new issue; build_comment(fields, env_text) -> body of
a "+1 with new info" comment. Every field comes in ALREADY redacted. digest(draft) binds the
owner's yes to the exact text: any change to repo, kind, issue number, title, body or the security
flag is a new digest, and post refuses the old one. It cannot prove who said yes (see the skill).
unsent(repo, draft, why, stamp) keeps an approved report gh could not post in the agent's own repo.
"""
import hashlib
import json
import re

MARKER = "<!-- mentat-bug-report v1 -->"
PARTS = {"brain": "Brain (install, skills, reference tools)", "engine": "Engine (engine/)",
         "fleet": "Fleet (server runtime, Telegram bridge, plugin)", "admin": "Admin (web app and API)",
         "unsure": "Not sure"}
FOOTER = ("---\n_Drafted by a Mentat agent (`bug-report` skill): secrets and personal data removed by "
          "its redaction pass, then read and approved by its owner before posting._\n" + MARKER)


def fence(text, lang=""):
    """A code fence longer than any backtick run inside, so the text cannot close it early."""
    longest = max([len(m) for m in re.findall(r"`+", text)] + [2])
    f = "`" * (longest + 1)
    return "%s%s\n%s\n%s" % (f, lang, text.strip("\n"), f)


def no_mentions(text):
    """@name pings a person on GitHub: in prose it becomes `@name` (code spans do not ping)."""
    return re.sub(r"(?<![\w`])@([A-Za-z0-9][\w-]*)", r"`@\1`", text)


def title_of(summary):
    first = no_mentions(summary.strip().splitlines()[0] if summary.strip() else "bug")
    return first if len(first) <= 80 else first[:77].rstrip() + "..."


def _sections(f, env_text):
    out = [("What happened", no_mentions(f["summary"]) or "_not given_"),
           ("What you expected", no_mentions(f.get("expected") or "") or "_not given_")]
    if f.get("steps"):
        out.append(("Steps to reproduce", fence(f["steps"], "shell")))
    if f.get("error"):
        out.append(("Error output", fence(f["error"], "text")))
    return out, [("Environment", fence(env_text, "text"))]


def build(f, env_text):
    head, tail = _sections(f, env_text)
    meta = [("Mentat version", f["version"]), ("Which part", PARTS[f["part"]]), ("How it runs", f["install"])]
    body = "\n\n".join("### %s\n\n%s" % s for s in head + meta + tail)
    body += ("\n\n### Before you post\n\n- [x] I removed tokens, keys, passwords, e-mail addresses and "
             "personal paths.\n- [x] I searched the existing issues and this is not a duplicate.\n\n" + FOOTER)
    return title_of(f["summary"]), body + "\n"


def build_comment(f, env_text):
    head, tail = _sections(f, env_text)
    body = "Also seen here, on Mentat %s (%s, %s).\n\n" % (f["version"], PARTS[f["part"]], f["install"])
    body += "\n\n".join("#### %s\n\n%s" % s for s in head + tail)
    return body + "\n\n" + FOOTER.replace(MARKER, "").rstrip() + "\n"


def digest(d):
    core = {k: d.get(k) for k in ("repo", "kind", "number", "title", "body", "security")}
    return hashlib.sha256(json.dumps(core, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def unsent(repo, d, why, stamp):
    """gh could not post: keep the approved, redacted text in the agent's repo (brain/bug-reports/,
    it reaches the owner with the next push) and give the USER the text to paste. Returns the message."""
    if d.get("kind") == "comment":
        link, how = "https://github.com/%s/issues/%s" % (d["repo"], d["number"]), "add it as a comment"
    else:
        link = "https://github.com/%s/issues/new?template=bug_report.yml" % d["repo"]
        how = "copy the title, and each section below into the form field with the same heading"
    path = repo / "brain" / "bug-reports" / ("%s.md" % stamp)
    path.parent.mkdir(parents=True, exist_ok=True)
    title = d["title"] or "comment on #%s" % d["number"]
    text = ("# %s\n\n" % d["title"] if d["title"] else "") + d["body"]
    path.write_bytes(("---\ntitle: %s\ntags: [bug-report, unsent]\nstatus: unsent\n---\nNOT SENT to %s (%s). "
                      "Send it by hand at %s: %s.\n\n%s" % (json.dumps("Unsent bug report: " + title, ensure_ascii=False),
                                                             d["repo"], why, link, how, text)).encode("utf-8"))
    return ("NOT SENT: %s. Nothing reached GitHub.\nSAVED in this repo: %s (commit it; the owner sees it after the "
            "next push).\nTELL THE USER: the bug report was NOT sent. To send it yourself, open %s and %s, then "
            "submit. Or, once `gh auth login` works, I post it again.\n----- READY TO PASTE -----\n%s\n"
            "----- END -----" % (why, path, link, how, text.strip()))
