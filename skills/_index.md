# Skills

Runnable procedures your colleague can invoke by name. Unlike reference
documents (which it *reads*), a skill is something it **runs**, start to finish,
in a defined order.

| Skill | Invoke when | Composed of |
|---|---|---|
| [`develop`](develop/SKILL.en.md) · [HU](develop/SKILL.hu.md) | The USER asks for something **large in scope and not fully specified** | calls `subagent` as a subskill |
| [`subagent`](subagent/SKILL.en.md) · [HU](subagent/SKILL.hu.md) | You need a persona — to create one, call one, or log a session with one | standalone |
| [`status-mentat`](status-mentat/SKILL.en.md) · [HU](status-mentat/SKILL.hu.md) | Someone asks what is installed, or building blocks that should work together do not | `reference/mentat-json.md` |
| [`bekotes`](../reference/bekotes/BEKOTES.en.md) · [HU](../reference/bekotes/BEKOTES.hu.md) | The USER asks this agent to take over a business (repos, old agent memories; a Linear export is an optional source) | `status`, the role guard, `reference/mentat-json.md` |
| [`backlog`](backlog/SKILL.en.md) · [HU](backlog/SKILL.hu.md) | You hand work to someone or take it, decide whether finished work is accepted, track a long process as a case, or the plan has `todo_labda` | the Admin's todo + backlog, `backlog/ac-form.en.md` |
| [`terv`](terv/SKILL.en.md) · [HU](terv/SKILL.hu.md) | Before a larger task (delegate or focus?), when the USER asks for a plan, or while a focus is open | `.mentat/bin/mentat_terv.py` (plan.json mirror, check, batch, review), `terv.html` (the plan page), `backlog` (the AC form) |
| [`model-mentat`](model-mentat/SKILL.en.md) · [HU](model-mentat/SKILL.hu.md) | The USER wants this agent on another model (a Claude model, or a measured open model via OpenRouter), or wants to sign in to a provider | `reference/manifest/mentat_model.py` |
| [`bug-report`](bug-report/SKILL.en.md) · [HU](bug-report/SKILL.hu.md) | Mentat itself fails in a way the docs do not explain, or the USER says "report this bug" | `.mentat/bin/mentat_bugreport.py` (redaction, duplicate search, the USER's yes before posting) |
| [`contribute-fix`](contribute-fix/SKILL.en.md) · [HU](contribute-fix/SKILL.hu.md) | You fixed a bug in a file Mentat ships here, and upstream contributions are on (`mentat.json` `agent.upstream_contributions`) | `bug-report`, `.mentat/bin/mentat_contribute.py` (only Mentat's files, redaction of text and diff, the USER's yes before sending) |

## Installing

The installer puts every skill above (except `bekotes`, which is a reference procedure) in the
USER's language under `.claude/skills/<name>/SKILL.md`, from the release it installed: no download
when a skill is used, and Claude Code finds it by its description. An update replaces a skill you
did not change; one you edited is kept, and the update says where the new version is
(`python3 .mentat/bin/mentat_skills.py --lang <hu|en>` runs it on its own). Without the installer,
copy the matching file there, or **fetch and follow the skill document directly**: it is written to
be executable by reading.

## Why these are skills and not just documents

A reference document tells you how something works. A skill tells you **what to
do next, in order, and what not to skip**. The development process has steps
that are easy to skip under time pressure — asking before starting, filling the
evidence form, proving a test can fail. Writing them as a skill makes the order
part of the instruction rather than a matter of memory.
