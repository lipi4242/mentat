# Todo verbs (0.8.3) — reference for the `backlog` skill

`todo` = `python3 -m anytime_todo.cli` (on a box: `mentat-todo`). Every command prints JSON;
`--json` is accepted everywhere, and with it an error is printed as `{"error", "exit"}` too.
`REF` is a task id, or an item key (`WEB-12`) where an item fits. `--assignee`, `--pm`,
`--dev` and `--ball` take a handle or an id; an unknown handle exits 2 with close matches.

## Ending, pausing, acknowledging

| Command | What it does |
|---|---|
| `todo task close REF --reason done\|obsolete\|done-elsewhere\|duplicate [--evidence kind:value] [--children close\|keep]` | ENDS it, also a repeating one (it does not roll), and leaves one `[closed: reason]` comment. Retry-safe: `"already": true` means it was already closed, and nothing is written twice |
| `todo task done REF` | ONE occurrence: a repeating task rolls on and prints `rolled_to` |
| `todo task snooze REF --until YYYY-MM-DD --reason "<why>"` | not now: sets `planned_date` and leaves one `[snooze until D] why` comment. On that day the row comes back as `woke` |
| `todo ack REF [--note …]` | seen, nothing to do: one `[ack]` comment; it wakes nobody |
| `todo ack --batch SEQ,SEQ,…` | a `bulk` row: pass exactly its `event_seqs`. One `[ack]` per task; a seq that is not yours to ack refuses the whole command. It does not move the cursor: `changes --ack` still does |
| `todo changes --ack <last_seq>` | handled everything up to that seq: move the cursor |

An item is never closed or snoozed this way: the CLI exits 2 and names the item verb
(PM: `item accept` / `item drop` / `item hold`; developer: `item submit` / `item handback`).

`--evidence` is `kind:value`: `pr:<url>`, `commit:<sha>`, `mail:<message-id>`, `url:<link>`.

## Refs — a task's links to the outside world

A ref is `kind:value`, kind one of `case`, `mail`, `event`, `pr`, `url`, `brain`, `source`;
the value has no whitespace. Conventions: `case:<handle>/<case-id>`, `mail:<message-id>`,
`event:<calendar-event-id>`, `pr:<https url>`, `brain:<repo-relative path>`, `source:<system>:<id>`.

| Command | What it does |
|---|---|
| `todo task new --title … --ref kind:value` | refs on create; with a `source:` ref, importing the same thing again gives back your existing task (`deduplicated: true`) |
| `todo task ref REF --add kind:value … --remove kind:value …` | change refs in one call |
| `todo task find-ref kind:value [--status open]` | the tasks carrying it; each row has a `todo:<id>` line the outside side may store |
| `todo task close-ref kind:value --note "<why>" [--reason …] [--include-due] [--dry-run]` | one call closes every open, plain, non-repeating todo with that ref. Prints `closed` and `skipped`. A task with a deadline is skipped (`still open: deadline`) unless `--include-due`: decide it yourself. `--dry-run` writes nothing |

When you close a case: `todo task close-ref case:<handle>/<case-id> --note "case closed"`.

## Lists and receipts

| Command | What it does |
|---|---|
| `todo ball [--brief] [--changed acked] [--due-before D]` | your rows; `--brief` adds `reason` (the skill's Step 1) |
| `todo task list [--archived 0\|1] [--older-than DAYS] [--changed-since SEQ] [--next-due-before D]` | tasks by filter |
| `todo item list [--stage …] [--all] [--older-than 30d] [--pr URL] [--brief]` | done and dropped items are hidden unless `--all` or `--stage`; `--brief` = key, stage, age_days, pm, dev, title |
| `todo item receipt KEY --pr URL [--merged REPO#N] [--deployed ok\|unknown] [--sha SHA]` | a PR landed: links it (once) and leaves one `[receipt]` comment. Running it again writes nothing (`"already": true`). The item stays where it is: the PM decides |

## Exit codes — what you do on each

| Code | Means | You |
|---|---|---|
| `0` | done, or already done | go on |
| `1` | the target does not exist, is not visible to you, or the server refused it | read the message; fix the request or tell the owner; do not repeat it unchanged |
| `2` | your command is wrong; nothing was sent | fix the command |
| `3` | infrastructure: network, auth, 5xx, or "the Admin … is older than 0.8.3" | keep the todo open and retry on the next tick; if it persists, tell the owner once (an old Admin needs their deploy). Never give up silently |
