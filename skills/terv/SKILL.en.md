---
name: terv
description: Delegate or focus, and for a focus task keep a live plan page (plan artifact) — acceptance criteria as a tree, phases and steps, a review, a decision log, chainable sub-plans. Use before you start a larger task, when the USER asks for a plan, when a step of a plan needs a sub-plan, and at the start of every work block while you have an open focus.
---

# Skill — `terv` (plan)

**Invoke** before you start a larger task, when the USER asks for a plan, when a step needs
a sub-plan, and at the start of every work block while you have an open focus.

The helper: `python3 .mentat/bin/mentat_terv.py` (below: `terv …`). It never touches the
network: you publish and write the page yourself, with the Artifact and ArtifactData tools.

## Step 0 — Delegate or focus?

There are two kinds of task. **Delegate**: a one-off task; it needs no plan, but its ACs are
written down. **Focus**: large and important enough to have its own plan. It can have
sub-focuses and delegations, and its ACs grow along the way. Three questions decide:

1. **How well do I know this?** Well-known ground can be delegated.
2. **Do I want to learn it, or to be able to defend my decisions?** If yes, focus.
3. **Can I plan it up front?** If it can be written down in one go, delegate. If the next step
   only shows itself along the way, focus.

If any answer says focus, it is a focus. If you cannot tell, ask the USER once, with the
three questions.

## Step 1 — Delegating: where the ACs live

No plan, but the ACs do not stay in your head. Wherever you write them, the measurable
"Done when …" form applies, as step 2 of the `backlog` skill describes; do not invent another.

- Handed to someone else, and there is an Admin: a backlog item with `--ac` (`backlog` skill).
- Part of a focus: a step of the parent plan, whose `acs` field points at the plan's ACs.
- Otherwise: in the task's description or the todo's note, with the requester's own words.

## Step 2 — Focus: starting the plan

**One focus at a time.** First look at the plans in `agy/plans/*/plan.json`
(`terv review <plan.json>`): one that is not `may-close` is closed or set aside on the
USER's word, and that goes into its decision log. A sub-focus (sub-plan) is not a new one.

1. The file mirror: `terv new --title "Title" --kind focus --lang en --out agy/plans/<slug>/plan.json`
   (the first plan creates the `agy/plans/` folder).
   Fill in the header (`summary`, `source`: who asked and where, `workplace`: where the work
   happens), the first ACs (status `none` until the definition is ready), the phases and the
   steps, then `terv check`.
2. The page: `terv page <plan.json> --out agy/plans/<slug>/page.html` writes this plan's copy
   of the template (with the plan's title, no data). Publish that with the Artifact tool
   (`file_path`: that file, `capabilities: {"db": {}, "user": {}}`). Every plan needs its own
   `page.html`: the Artifact tool updates whatever was published from the same path.
3. Filling it: `terv batch <plan.json>` prints the ArtifactData `batch` writes (in batches of at
   most 50); send each. New documents need no `if_version`.
4. Put the link in the `url` field of `plan.json`, `terv md <plan.json> --out …/plan.md`, commit.
   Give the link to the USER.

## Step 3 — While you work

- **Read the page back at the start of every work block**: the USER may have edited it
  (reordered, a new AC, a status). ArtifactData `list` on every collection (`meta`, `acs`,
  `phases`, `steps`, `log`) into one `out_dir`, then
  `terv import <out_dir> --url <link> --out <plan.json> --md <plan.md>`. `git diff` shows
  what they changed: take it as given, never write the old version back.
- **Update as things happen**: a step `doing` or `done`, a new AC, an AC
  status, a new decision in `log` (`at`: the date). For a small change, ArtifactData `update`
  on that document with `if_version` (the version of your last read). For many, edit
  `plan.json` and run `terv batch <plan.json> --against <the plan.json last imported>
  --versions <v.json>`, where `v.json` holds `"collection/id": version` from the read. On a
  conflict (the version moved), read again and redo it. Never overwrite without a pin.
- AC statuses: `none` (definition not ready) → `defined` (definition ready) → `review` →
  `done`; from review it can go forward or back. Step statuses: `todo` → `doing` → `done`. The
  page shows them in the USER's language. The Hungarian values written before 0.8 (`nincs`,
  `kesz`, `elkeszult`, `folyamatban`) are read as the English ones by the tool and the page;
  write only the English. Do not delete an AC a step points at: rewrite its text.

## Step 4 — Attaching a sub-plan

When a step is itself a focus: `terv new --title "Sub-title" --kind focus --parent <parent
plan.json> --parent-url <parent link> --out agy/plans/<sub-slug>/plan.json`. The child's `path`
is the parent's plus the parent itself (`terv child` prints the same). Publish and fill it as in
step 2, then set the parent step's `child` field to `{"title": …, "url": …}`. Only an https
link goes in; the schema and the page both refuse anything else.

## Step 5 — Review

`terv review <plan.json>`: `in-progress` while a step is open; `may-start` when every step is
`done`; `may-close` when every AC is `done` too. You lead the review, as the plan's owner:

1. Start only at `may-start`. A step with a sub-plan is `done` only when the sub-plan is
   `may-close`.
2. Walk every AC with its evidence (a test, a file, a PR, a link). What is met becomes
   `done`. What is not goes back to `defined` with a new step that does it; write that
   decision, with its reason, into `log`.
3. The plan closes at `may-close`. Tell the USER what was done and what was left out on purpose.

## What works where

- **Desktop, signed in to claude.ai (Artifact tools present):** the page is the live copy,
  `plan.json` its git mirror; both work, and the USER edits on the page.
- **A server or a headless run (no Artifact tools):** `plan.json` is the plan. Every step works
  the same (`new`, `check`, `md`, `review`, `child`) except publishing and reading back; the USER
  reads `plan.md`. When a desktop session publishes it later, `terv batch` fills it in one go.
- The page loads its data only when signed in. If the USER sees it empty, say so; do not
  publish a new one.

## Never

- Never run two focuses at once.
- Never write to an existing document of the page's database without `if_version`.
- No secret or password in a plan: the page can be shared and `plan.json` is committed.
- Never rewrite someone else's focus; its owner keeps their own plan.
