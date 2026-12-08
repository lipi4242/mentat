#!/usr/bin/env python3
"""The readable Markdown view of a plan (plan.md). A view only: the source is plan.json.

render(plan) -> str, in the plan's language (meta.lang, hu by default). The numbering is the
page's: ACs 1, 1.1, 1.2 in tree order, steps <phase>.<step> in plan order.
"""
from mentat_terv_io import review

WORDS = {
    "hu": {"focus": "fókusz", "delegate": "delegálás", "plan": "Terv", "started": "indult",
           "where": "Hely a fában", "source": "Forrás", "workplace": "Munka helye", "acs": "Elfogadási kritériumok",
           "steps": "Terv", "log": "Döntések", "child": "al-terv", "none": "(nincs)", "review": "Review",
           "ac": {"none": "definíció nincs kész", "defined": "definíció kész", "review": "review-ra vár", "done": "elkészült"},
           "step": {"todo": "teendő", "doing": "folyamatban", "done": "kész"},
           "no-steps": "még nincs lépés", "in-progress": "nyitott lépések: %d",
           "may-start": "minden lépés kész: indulhat a review", "may-close": "minden kritérium elkészült: lezárható",
           "generated": "generált nézet (mentat_terv.py md); a forrás a plan.json, azt szerkeszd"},
    "en": {"focus": "focus", "delegate": "delegate", "plan": "Plan", "started": "started",
           "where": "Place in the tree", "source": "Source", "workplace": "Where the work happens",
           "acs": "Acceptance criteria", "steps": "Plan", "log": "Decisions", "child": "sub-plan",
           "none": "(none)", "review": "Review",
           "ac": {"none": "definition not ready", "defined": "definition ready", "review": "awaiting review", "done": "done"},
           "step": {"todo": "to do", "doing": "in progress", "done": "done"}, "no-steps": "no steps yet", "in-progress": "open steps: %d",
           "may-start": "every step is done: the review may start", "may-close": "every criterion is done: the plan may close",
           "generated": "generated view (mentat_terv.py md); the source is plan.json, edit that"},
}


def _order(col):
    return sorted(col.items(), key=lambda kv: (kv[1].get("order", 0), kv[0]))


def numbering(acs):
    nums = {}

    def walk(parent, prefix):
        kids = [(i, a) for i, a in _order(acs) if a.get("parent") == parent]
        for n, (i, _) in enumerate(kids, 1):
            nums[i] = "%s.%d" % (prefix, n) if prefix else str(n)
            walk(i, nums[i])
    walk(None, "")
    return nums


def _link(title, url):
    return "[%s](%s)" % (title, url) if url else title


def _one_line(text):
    return " ".join(str(text or "").split())


def render(plan):
    m, acs = plan.get("meta") or {}, plan.get("acs") or {}
    w = WORDS.get(m.get("lang"), WORDS["hu"])
    nums = numbering(acs)
    out = ["<!-- %s -->" % w["generated"], "", "# %s" % _one_line(m.get("title")), "",
           "%s · %s · %s %s" % (w["plan"], w.get(m.get("kind"), m.get("kind")), w["started"], m.get("started", "")), ""]
    crumbs = [_link(_one_line(p.get("title")), p.get("url")) for p in m.get("path") or []]
    out += ["- **%s:** %s" % (w["where"], " › ".join(crumbs + ["**%s**" % _one_line(m.get("title"))]))]
    if plan.get("url"):
        out[-1] += " (%s)" % plan["url"]
    for k in ("source", "workplace"):
        out.append("- **%s:** %s" % (w[k], _one_line(m.get(k)) or w["none"]))
    if m.get("summary"):
        out += ["", m["summary"].strip()]
    out += ["", "## " + w["acs"], ""]
    for i in sorted(nums, key=lambda x: [int(p) for p in nums[x].split(".")]):
        depth = nums[i].count(".")
        out.append("%s- %s %s — *%s*" % ("  " * depth, nums[i], _one_line(acs[i].get("text")), w["ac"].get(acs[i].get("status"), acs[i].get("status"))))
    if not nums:
        out.append(w["none"])
    out += ["", "## " + w["steps"]]
    steps = plan.get("steps") or {}
    for pn, (pid, ph) in enumerate(_order(plan.get("phases") or {}), 1):
        out += ["", "### F%d %s" % (pn, _one_line(ph.get("title"))), ""]
        mine = [(i, s) for i, s in _order(steps) if s.get("phase") == pid]
        for sn, (_, s) in enumerate(mine, 1):
            refs = sorted((nums[a] for a in s.get("acs") or [] if a in nums), key=lambda x: [int(p) for p in x.split(".")])
            line = "- %d.%d %s — *%s*" % (pn, sn, _one_line(s.get("text")), w["step"].get(s.get("status"), s.get("status")))
            if refs:
                line += " — AC " + ", ".join(refs)
            if s.get("child"):
                line += " — ↳ %s: %s" % (w["child"], _link(_one_line(s["child"].get("title")), s["child"].get("url")))
            out.append(line)
        if not mine:
            out.append(w["none"])
    r = review(plan)
    msg = w[r["state"]] % len(r["open_steps"]) if r["state"] == "in-progress" else w[r["state"]]
    out += ["", "## " + w["review"], "", msg, "", "## " + w["log"], ""]
    log = sorted((plan.get("log") or {}).values(), key=lambda d: str(d.get("at", "")), reverse=True)
    out += ["- %s — %s" % (d.get("at", ""), _one_line(d.get("text"))) for d in log] or [w["none"]]
    return "\n".join(out) + "\n"
