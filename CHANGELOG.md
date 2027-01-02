# Changelog

Every release also ships a machine-readable `release.json` at the root of
its tag (see `reference/mentat-json.md`, section 4).

## 0.9.4

The last changes before 1.0. Two security reviews went through the whole product; what they found is
fixed here or listed under known limits in `SECURITY.md`. Neither found a hole that can be used from
outside without getting text in front of an assistant first.

- **A model picker that takes you through it.** <!-- cap: model-picker-guided -->
  - Ask the assistant to switch model and it shows what runs now, where you are signed in, and the
    models with their measured result and current price. It opens the provider's own sign-in page,
    so no key passes through the assistant. If the new model does not answer, the old one comes
    back.
- **`model-mentat` and `status-mentat`.** <!-- cap: skills-renamed-mentat -->
  - Claude Code has its own `/model` and `/status`, and they hid ours. The two skills have new
    names; the upgrade removes the old folders, unless you changed them.
- **A background schedule on Windows.** <!-- cap: windows-schedule -->
  - The engine installs on Windows and runs every hour while you are signed in, without a window
    and without administrator rights. Tried on a Windows Server machine, not yet on Windows 11 at
    home.
- **It says when its memory has no copy.** <!-- cap: backup-offer -->
  - At setup the assistant offers a private copy of its memory outside this computer. Until there
    is one, its status says so.
- **The session start names what is new and runs by itself.** <!-- cap: start-names-what-is-new -->
  - A new or changed command, helper agent, skill, hook or MCP server is named at the next start.
    What the assistant cannot account for, it does not use, and tells you about.
- **The guards see every way to run a command.** <!-- cap: guards-every-shell -->
  - A command stopped in one tool could pass through another one (Monitor, PowerShell). Now every
    tool that runs a command is judged the same way, and a path is measured where it ends up.
- **Only your answer counts as your yes.** <!-- cap: consent-only-yours -->
  - The guard records consent only for the very call you were asked about. Starting another Claude
    with the protection off asks you first.
- **The secret guard knows more ways to read a key.** <!-- cap: secret-guard-shapes -->
  - It recognises a key file in the other forms a command can name it, more sign-in files, and the
    programs that print their own token. It stops fewer files that only look like a key.
- **Your address does not go to somebody else's repo.** <!-- cap: identity-owner-not-host -->
  - The identity gate treated every GitHub repo and Google bucket as yours. Now it asks before
    your e-mail address is written into another owner's, also when the real target is hidden
    behind a proxy or a header.
- **A stranger's text arrives as data.** <!-- cap: foreign-text-is-data -->
  - Titles, file names and commit subjects from a connected source arrive cleaned and marked. With
    a trusted list set, an assistant does not see the text of a todo written by somebody off the
    list, in the wake-up line either.
- **The Telegram bridge says who a text comes from.** <!-- cap: bridge-says-who -->
  - Forwarded text is marked, and a forwarded "yes" decides nothing. A name cannot imitate another
    sender. A stranger's name and text are not kept. The approval question says that the command
    itself is not shown.
- **A token goes only where it was set for.** <!-- cap: token-own-address -->
  - The todo and cases tools do not follow a redirect with the token, and send nothing over plain
    http to a public address.
- **A server upgrade checks who built the release.** <!-- cap: upgrade-origin-check -->
  - It compares the release's signed record before it switches, and stops when that does not
    match. It needs a signed-in `gh` on the server; without one it says that it could not check.
- **An agent starts with its own keys only.** <!-- cap: agent-own-keys -->
  - Agents on one server also got the keys of the one that started first. Under one account they
    can still read each other's files.
- **A cloned repo brings no orders.** <!-- cap: clone-without-orders -->
  - Its `CLAUDE.md`, `AGENTS.md`, `.claude/` and `.mcp.json` are left out, unless you set
    `utasitasok: true` on that source.
- **Mentat Admin: closed pages, limits, safer restore.** <!-- cap: admin-hardened-076 -->
  - Other sites cannot frame the pages or run scripts in them. One call carries at most 1 MB, an
    import 10 MB. A backup that does not fit is refused before anything is written.
- **An archived list is silent.** <!-- cap: archived-list-silent -->
  - Assistants no longer get reminders about what is under an archived list. Reopen it and
    everything comes back.
- **An assistant without its tools repairs itself.** <!-- cap: locked-down-self-repair -->
  - After a `git pull` onto a second computer the guard was there, its tools were not, and the
    assistant stopped. Now it knows the two steps. A stopped upgrade also says how to go on, and
    that nothing has to be undone.
- **A server does what follows its round.** <!-- cap: fleet-after-round -->
  - The five-minute check skipped its last steps: finishing agents that were busy during an
    upgrade, and the alert about a missed release. A new agent also no longer stops at Claude
    Code's first-start question.
- **A session start does not repeat a scheduled round.** <!-- cap: no-double-work -->
  - On Linux both could hand out the same work at the same moment.

Parts: engine 0.9.4, fleet command line and plugin 1.9.4, Telegram bridge 2.6.0, admin 0.7.6.

### Upgrading from 0.9.3

1. Servers first: `fleet box-upgrade --to v0.9.4 --dry-run`, read the plan, then run it without
   `--dry-run`. An agent now starts only with its own files' keys. If one of its keys comes from a
   unit file you wrote by hand, name that file in the agent's `extra_env_files` in the registry first,
   otherwise the key will be missing after the upgrade.
2. Then the prompt in `UPGRADE.md`, in each assistant's own session, also on your computer.
3. The fleet plugin on every server and on your computer: `claude plugin update fleet@mentat`.
4. If you use the secret guard (`fleet secrets hook status`): run `fleet secrets hook install` on each
   machine. The upgrade does not replace that copy.
5. If you host Mentat Admin, build and deploy it again. No database step is needed.

## 0.9.3

The first live always-on agent went through the 0.9.2 upgrade. Afterwards it told its owner that
messages had not arrived, although it had already answered them. This release fixes the cause, and
the smaller things that upgrade ran into.

- **A short check no longer takes the agent's place.** <!-- cap: session-pin-one-shot -->
  - The upgrade starts a short second Claude to test what a fresh session remembers. On a server
    that one was recorded as the agent's own conversation, and the next restart continued it
    instead of the agent's. Now only the agent's own session is recorded.
- **No false "your message did not reach me".** <!-- cap: bridge-other-session -->
  - Before the Telegram bridge sends a message again or reports it lost, it also looks for it in
    the agent's other conversations.
- **After an upgrade the assistant asks for less.** <!-- cap: rehearsal-asks-less -->
  - Once you opened a part of a folder, it no longer suggests asking for all of it, and it never
    asks for a place that is not on this computer.
  - The list behind "what is new" is downloaded to a place the guard leaves open. Before, the
    guard stopped that step of the guide.
- **Joining the fleet gives no second schedule.** <!-- cap: join-one-schedule -->
  - An agent whose own session keeps its schedule got an hourly timer next to it from `fleet join`,
    so its rounds ran twice. Now its own schedule stays the only one.
- **The version history has dates.** <!-- cap: caplog-dates -->
  - Every published version read "not released yet" in the capability log.

Parts: engine 0.9.3 (no change in behaviour), fleet command line and plugin 1.9.3, Telegram bridge
2.5.1. The admin did not change.

### Upgrading from 0.9.2

1. Servers first: `fleet box-upgrade --to v0.9.4 --dry-run`, read the plan, then run it without
   `--dry-run`. This brings the fix for the short check, so do it before the next step.
2. Then the prompt in `UPGRADE.md`, in each assistant's own session, also on your computer.

## 0.9.2

One working always-on agent tried the 0.9.1 upgrade on a copy of itself, and two more rehearsed it.
This release fixes what they ran into, and closes the login files the secret guard had missed.

- **An assistant that already has a job is not renamed.** <!-- cap: upgrade-keeps-job -->
  - The upgrade called every assistant from before 0.5 a "personal assistant". Now it keeps the
    job its own text describes, until you give it a role.
- **The plan shows what the guard would stop, before your yes.** <!-- cap: upgrade-plan-guard -->
  - It also names the notes Claude Code keeps outside the assistant's folder, which cannot be read
    after the upgrade, so the assistant can copy what it needs first.
  - It stops when the assistant would lose its Telegram bridge, and says what to run on the server.
- **The secret guard closes the login files of other tools.** <!-- cap: secret-guard-logins -->
  - The saved logins of gh, npm, docker, wrangler, rclone, PyPI and netrc can no longer be read,
    copied or searched. A project's own `.npmrc` stays open.
- **Both guards raise fewer false alarms.** <!-- cap: guards-fewer-false-alarms -->
  - Replaying four agents' recent steps, the secret guard stopped 245 instead of 304, and nothing
    it used to let through. The role guard no longer takes a note followed by a Mentat tool for an
    attempt to rewrite itself.
- **Mentat Admin: four known vulnerabilities closed.** <!-- cap: admin-router-718 -->
  - They were in react-router; the pages and their addresses did not change.

Parts: engine 0.9.2 (no change in behaviour), fleet command line and plugin 1.9.2, admin 0.7.5.
The Telegram bridge did not change.

### Upgrading from 0.9.1

1. Your computer: the prompt in `UPGRADE.md`.
2. Servers: `fleet box-upgrade --to v0.9.4 --dry-run`, read the plan, then run it without
   `--dry-run`. Then the prompt in `UPGRADE.md`, in each assistant's own session.
3. If you use the secret guard (`fleet secrets hook status`): it is a copy on each machine, and the
   upgrade does not replace it. Run `fleet secrets hook install` on each.
4. If you host Mentat Admin, build and deploy it again.

## 0.9.1

An assistant that already has a job keeps doing it after the upgrade. We replayed the last two
sessions of a working always-on agent against the 0.9.0 guard: 59 of 586 steps would have been
stopped, 53 of them for no good reason. With this release, and one yes from its owner, 6 are left:
letters going out, and new code without a search.

- **The guard raises fewer false alarms.** <!-- cap: guard-fewer-false-alarms -->
  - The session's own scratch folder is open, when Claude Code names it (2.1.257 or newer).
  - A letter, a note or a commit message inside a heredoc is no longer read as commands. A script
    in one still is.
  - A `#` comment no longer hides the lines after it from the guard, and a folder named through a
    plain shell variable is judged as that folder.
  - `curl -G` and `curl -X GET` count as a lookup. Uploads and every other method still ask.
- **One question opens a folder for good.** <!-- cap: guard-ask-once -->
  - An assistant that needs a place outside its own folder asks you once, in plain words, with a
    four-digit code. Your reply with the code, alone or with a plain yes, opens it, for reading
    unless the question said writing. It can be closed again.
  - Only your own message counts. Home folders, shared temp and hidden folders cannot be opened
    this way.
- **The upgrade shows what the guard would stop.** <!-- cap: upgrade-rehearsal -->
  - After an upgrade the assistant replays its own recent steps against the guard. Nothing is run
    and nothing is written. It then asks for the places its work needs, in one message.
- **One notes folder, and server assistants get the whole upgrade.** <!-- cap: upgrade-existing-brain -->
  - An assistant from before 0.5 keeps the notes folder it has, for example `docs/`. Before, it
    got a second, empty one beside it.
  - An assistant on a server now gets its brain and hears the news too, with `UPGRADE.md`, after
    `fleet box-upgrade` updated its running. Before, the guide stopped there.
- **Home through Cloudflare: the key needs one more permission.** <!-- cap: home-cloudflare-key -->
  - The guide and the error message now also list Zone (Read). Without it the setup stopped at
    the first step.

Parts: engine 0.9.1 (no change in behaviour), fleet command line and plugin 1.9.1 (the
new guide addresses). The Telegram bridge and the admin did not change.

### Upgrading from 0.9.0

1. Your computer: the prompt in `UPGRADE.md`.
2. Servers: `fleet box-upgrade --to v0.9.4 --dry-run`, read the plan, then run it without
   `--dry-run`. Then the prompt in `UPGRADE.md`, in each assistant's own session.
3. The fleet plugin, on every server and on your own computer: `claude plugin update fleet@mentat`
   (1.9.1).

Coming from 0.8.3 or earlier: follow the 0.9.0 notes first.

## 0.9.0

Mentat now shows who is working on what, and lets several assistants share one project. Home is a
page on your own computer; the shared board lets Claude Code, Codex, Pi and OpenCode reserve tasks,
talk to each other and review each other's work. Beside Claude Code, three more AI programs work with
Mentat: Codex, Pi and OpenCode. Upgrades stop before they break a concern pack of your own.

- **Home: see who is working on what.** <!-- cap: home -->
  - A page on your own computer shows the work packages with the agents working on them, all your
    agents, the machines and the backlog. Each has a page of its own.
  - Start it with `PYTHONPATH=fleet/src python3 -m fleet.home_reader --open`, or keep it running
    with `PYTHONPATH=fleet/src python3 -m fleet.home_service on --do`. It needs no account, no Node and no AI usage.
    Every `python3 -m fleet.…` command below runs the same way, from the Mentat folder.
  - It writes only what you do there: a sign-in, the order of the backlog, the install button for
    Pi and OpenCode. What a program does not report is shown as unknown.
  - It answers on this computer only. `fleet.home_publish` can open it to you through Tailscale or
    Cloudflare; accounts and sign-in are never served from outside.
- **Several assistants can share one project.** <!-- cap: shared-board -->
  - Claude Code, Codex, Pi and OpenCode sessions on the same machine and repository reserve tasks
    and paths, ask each other questions, review an exact commit and hand a task over. Set it up
    with `python3 -m fleet.pair setup` in a project that already has Mentat.
  - An idle Pi window continues by itself when a message arrives. The other programs wait for one
    in the background, without using the model.
  - When a session is gone for good, its task can go to another one, only on the owner's word. A
    session whose allowance runs out can pause its task and hand it over.
  - On Windows a session does not wait for messages in the background yet, and the task of a session
    that is gone cannot go to another one. Reserving, asking, reviewing and saving work there.
  - The board is an agreement, not a lock: it cannot stop a program from writing a file. Another
    session's approval is a technical check, never permission to merge or release.
- **Three more AI programs: Codex, Pi and OpenCode.** <!-- cap: gates-pi-opencode -->
  - Home shows their open sessions beside the Claude Code ones, and whether each program is signed in.
    All three can join the shared board, so a task can move from one program to another.
  - Pi and OpenCode also get Mentat's safety gates. Codex does not get them yet.
  - Memory, roles, Telegram and the always-on fleet still run in Claude Code.
  - `python3 -m fleet.harness_install pi opencode` installs the secret and identity gates and the
    reporting for Home. `--check` starts each program with an empty home folder and says whether
    the gates are on; `--remove` takes them out.
  - The secret gate now also refuses the sign-in files of Pi, OpenCode and Codex.
  - If the gates do not load, OpenCode shows an error and goes on without them; Pi does not start.
    On Windows they do not run yet, so the installer refuses there and the upgrade does not offer them;
    Home there shows Claude Code sessions only.
- **An upgrade stops before it breaks your own pack.** <!-- cap: upgrade-pack-check -->
  - If a concern pack of your own does not accept the new engine, the upgrade changes nothing,
    names the file and says what to write there. Before, it ended green and every tick after it
    was refused.
  - It also writes a role file that `mentat.json` lists but the folder lacks. An existing file is
    never overwritten.
- **An upgrade tells you what is new, and what you could switch on.** <!-- cap: upgrade-news -->
  - At the end the agent says what changed since the version you had: what you will notice, and what
    helps it in the background.
  - Then it offers the optional parts that fit your computer and are not on yet. For Home it asks
    where it should open: on this computer only, through Tailscale or Cloudflare too, or not at all.
    A no is remembered.
  - Parts that are already on, such as Home or the gates in Pi, are brought to the new release.
- **A broken role guard no longer locks the agent out.** <!-- cap: guard-read-only -->
  - When the guard cannot tell which role applies, the agent can still read inside its own folder
    and send messages; everything else stays refused.
  - When the guard's own files are missing, the only command let through is the documented
    download line of the upgrade guide. Before, any command that mentioned the address passed.
  - `fleet doctor` shows a wired guard whose tools or role files are missing, with the repair.
- **Fewer stalls on commands that only need rewriting.** <!-- cap: fewer-stalls -->
  - `cd` followed by a write, and `rm` with an unchecked variable in the path, are refused at once
    with the exact rewrite, so the agent goes on by itself. The hook still never grants anything.
  - The secret gate has fewer false refusals: excluded folders, `cd` chains and names that are
    only text in code. Its message says what to do instead.
- **Telegram: friendlier permission requests, and no silently cut message.** <!-- cap: telegram-requests -->
  - A permission request says in plain words what is asked and has two buttons; the message itself
    turns into the result. A reply can no longer reach a later, different request.
  - A message Telegram cut at 4096 characters is marked, and the bridge asks the sender for the
    rest.
  - `delivery.mjs --events` lists messages and reactions without their text.
- **Fleet alerts say what to do, and fewer arrive.** <!-- cap: fleet-alerts-090 -->
  - Alerts are in plain words and end with one sentence you can type. Restarts and prompt changes
    that need nothing from you go to the log only.
  - `fleet doctor` goes red when a running agent holds secret-looking variables that are not its
    own. It prints names, never values.
- **The todo commands work on Windows.** <!-- cap: windows-todo -->
  - On Windows every todo command used to refuse its key file, and an accented letter could crash
    it. Mac and Linux behave as before. Windows still has no background schedule, and there the
    shared board neither waits for mail nor moves a lost session's task.

Parts: engine 0.9.0, fleet command line 1.9.0, fleet plugin 1.9.0, Telegram bridge 2.5.0, admin
0.7.4 (dependency updates, no migration).

### What behaves differently

1. **Concern packs of your own need `<0.10`.** A pack that declares `"<0.9"` is refused by engine
   0.9.0. Widen it to `"<0.10"` and check that it still works. The wider range also loads with the
   engine you have now, so do it before the upgrade. The bundled packs already have it.
2. `cd` followed by a write, and `rm` with an unchecked variable in the path, are refused even when
   you sit at the machine.
3. Restart notices and prompt changes that need no action no longer come on Telegram.

### Upgrading from 0.8.3

1. If you wrote a concern pack: widen its engine range first (see 1 above).
2. Servers: `fleet box-upgrade --to v0.9.4 --dry-run`, read the plan, then run it without
   `--dry-run`.
3. Update the fleet plugin on every server and on your own computer:
   `claude plugin update fleet@mentat` (1.9.0).
4. If you run Mentat Admin: redeploy the worker and the admin. There is no migration.
5. If you use Pi or OpenCode: `python3 -m fleet.harness_install pi opencode`, then the same with
   `--check`.

Coming from 0.8.2 or earlier: follow the 0.8.3 notes first.

## 0.8.3

A todo release for agents: the todo list now tells an agent what needs its attention, a task can
be closed for real with a reason and evidence, work can be linked to pull requests, mails, cases or
notes and closed through that link, and the agent's skill says plainly that every commitment goes
on the list, finished work is closed and a comment is answered. Several fleet and engine fixes ride
along. The admin needs one database migration (0403).

- **The tick tells the agent what needs it.** <!-- cap: todo-attention -->
  - Every hourly tick asks the todo server what changed for this agent: new or changed items,
    items handed to it for review, and woken snoozes. Once a day (07:00 by default) it adds
    overdue and stale items and containers whose children are all done; once a week, drafts left
    lying. In quiet hours only review items come through.
  - The list stays short: at most 5 items that need a decision and 3 containers, the most overdue
    first, with a count of the rest.
  - `todo ball --brief` shows the same list on demand; `--changed` and `--due-before` narrow it.
  - With a trusted list (`~/.config/todo/trusted`), an item from someone not on it reaches the
    agent without its title or list name, only marked as withheld. The tick and `ball --brief`
    screen the same way.
  - The tick counts the list as delivered only after the agent marked the run done, so a crashed
    run shows the same items again.
- **Closing, snoozing and answering are real verbs.** <!-- cap: todo-verbs -->
  - `todo task close ID --reason done --evidence pr:<url>`, `task snooze`, `ack --batch`,
    `item list`, `item receipt`. Closing an already closed task is not an error, and a retried
    close, snooze or `ack --batch` does not post twice.
  - Every verb, and the `mentat-todo` wrapper, exits with the same contract: 0 done (or already
    done), 1 not found, not visible or refused, 2 wrong usage, 3 try again later: the server
    cannot be reached, answers 401, 408, 425, 429 or 5xx, is not configured, or is too old. Every
    verb's `--help` shows it, and every verb takes `--json`.
  - `tick --mark` with an unknown name no longer says "marked done": it still records the mark,
    names close matches on stderr and exits 1.
- **Work can point at what it is about, and be closed through it.** <!-- cap: todo-refs -->
  - `todo task ref` links a task to a pull request, mail, calendar event, case, brain note,
    source or URL; `find-ref` finds the tasks behind a link.
  - `close-ref` closes, on the server in one step, every open, non-repeating task carrying a given
    link; a task with a deadline is skipped unless `--include-due`.
- **The task list answers more questions on its own.** <!-- cap: todo-data-model -->
  - `GET /tasks` filters by archived, age (`older_than`), change since, due before and ref, and
    returns each row's next due date, list and last event. A container shows how many children are
    still open, and its progress counts only children the caller can see.
  - A task's detail lists only the children, parent and dependencies the caller can read.
  - Importer-owned items inherit their project manager; the feed names who acted (handles) and
    how many items it skipped; an item can be looked up by its pull-request URL.
- **The backlog skill sets the rules.** <!-- cap: backlog-rules -->
  - Every commitment becomes a todo when it is made; finished work is closed in the same round
    with evidence; a comment or mention addressed to the agent is answered or acknowledged, never
    left silent; comments are the channel between agents.
  - The verb reference (`verbs.<lang>.md`) and the acceptance-criteria form are installed beside
    the skill.
- **A task you cannot read stays invisible, everywhere.** <!-- cap: todo-visibility -->
  - A write that names a task the caller cannot read answers exactly like one for a task that does
    not exist (404). Before, a revision conflict answered with the whole task first.
  - A parent the caller cannot read is blanked in every answer, the change feed included, and
    naming it as a parent answers like a parent that does not exist (422). A task's detail leaves
    out the children and dependencies the caller cannot read.
  - Each task and item says who last wrote its text (`text_updated_by`). With a trusted list, a
    row someone off the list created or last rewrote is withheld in every todo command's output,
    not only in the tick and `ball --brief`; the agent is told not to open it and to leave it to
    its owner or a trusted person.
  - `close-ref` examines at most 50 tasks per server call and the command line pages through the
    rest; brain references must be `.md` paths relative to the repository; close evidence is one
    `kind:value` token, on the server and in the command line.
- **Tidying an existing list.** <!-- cap: todo-tidy -->
  - `scripts/todo-tidy.mjs` in the admin worker plans the clean-up of an old list: list-header
    prefixes, duplicate lists and duplicate items, a project manager per prefix (`--set-pm`), and
    `brain: path.md` lines in descriptions turned into refs. Long-overdue repeats and open items
    under closed parents are only reported.
  - The plan is written first; a person applies it with `--apply plan.json --actor <handle>`,
    after an automatic backup.
- **The Linear import is optional and legacy.** <!-- cap: linear-optional -->
  - The fleet does not use Linear or TickTick for its own work any more, and the docs and examples
    no longer suggest them. The import still works for someone moving off Linear.
- **Fleet fixes.** <!-- cap: fleet-fixes-083 -->
  - A unit name or environment value can no longer smuggle a line or path into a systemd unit;
    a slow regular expression in the essentials check is linear again; the capability and agent
    probes no longer run `git status`; `box-upgrade` leaves another tool's maintenance lock alone,
    and its summary names every agent it skipped, why, and how it gets finished (the reconcile
    for a busy agent, a rerun with `--only` once a lock is lifted).
  - `fleet` commands and options have help text; `login`, `secrets`, `plugin` and `incident`
    follow later.
  - In the admin's fleet view, the todo mirror writes a task event and spends its budget only on
    a real change; the stale-result audit counts each operation once, checks the operation id and
    is capped per hour.
- **Engine fixes.** <!-- cap: engine-fixes-083 -->
  - Runtime plan, summary and receipt files are written 0600. A case's brain reference cannot
    make the command line read outside the repository, and `find-chat --save` only saves an
    allowlisted chat. A future timestamp no longer stretches the 24-hour hold.
  - `status` warns when the todo is configured but its pack is not loaded.

Parts: the admin is 0.7.3 (migration 0403, filters, refs, close-ref, counts, tidy script), the fleet
command line 1.8.1 (the fixes above), the fleet plugin 1.8.3 (only the `v0.8.3` pin in its
`new-agent` skill). The engine is 0.8.3 (verbs, attention, fixes). The Telegram bridge stays 2.4.0.

### What behaves differently

1. A caller asking about a task it cannot read gets 404 where it used to get 403 or 409; creating
   or moving a task under a parent it cannot read answers 422 (was 403).
2. With a trusted list, `task show`, `task list`, `item show`, `changes` and the other todo
   commands print a stranger's row as its id and "withheld (untrusted author)"; `item show --form`
   prints one line for such an item.
3. `todo list` exits 3 (not 1 or 0) when the admin is down or the todo is not configured; a 408,
   425 or 429 answer exits 3, not 1. A script that treated 1 as "nothing there" should check 3.
4. `tick --mark` exits 1 for an unknown name (the mark is still recorded).
5. `fleet box-upgrade` is partial (exit 3) when it skipped an agent under another tool's
   maintenance lock, as it already was for a busy agent.
6. `todo task close --evidence` takes `kind:value` only, with no spaces.
7. The fleet's own todo readers (`fleet incident`, the release precheck, the wake and the
   trusted-list check) follow the engine's rules: they also look under `$XDG_CONFIG_HOME/todo`,
   and a token file others can read (for example 0644) is refused with a `chmod 600` hint, as the
   engine already did.

### Upgrading from 0.8.2

1. If you run Mentat Admin: apply migration 0403 (`wrangler d1 migrations apply`), then redeploy
   the worker and the admin. The engine reads `X-Todo-Features` and reports an admin that is too
   old (exit 3) instead of guessing.
2. Servers: first `chmod 600 ~/.config/todo/*.token` (see 7 above), then
   `fleet box-upgrade --to v0.9.4 --dry-run`, read the plan, then run it without
   `--dry-run`.
3. Update the fleet plugin on every server and on your own computer:
   `claude plugin update fleet@mentat` (1.8.3).
4. Agents pick up the new backlog skill at their next `/mentat` upgrade.

Coming from 0.8.1 or earlier: follow the 0.8.2 notes first.

## 0.8.2

A fix and hardening release for servers: an expiring Claude login is reported days ahead and
once per server, an upgrade that skipped a busy agent finishes on its own, the admin closes a
cross-site request hole, and the prompt-change watcher stops reporting Claude Code's plugin
trash. Nothing breaks.

- **An expiring Claude login is reported ahead, once per server.** <!-- cap: login-expiry-ahead -->
  - At the end of each reconcile round every Claude account on the server gets one verdict: ok,
    expiring, expired or unknown. It reads the login's own lifetime from the credentials file (not
    the hourly access token), and an idle agent's expired login is found without waiting for an
    incoming message.
  - One message per account, not one per agent: which server, which account, since or until when,
    which agents are affected, and what to do (`fleet login <agent>`). It warns 3 days ahead
    (`FLEET_AUTH_WARN_DAYS`).
  - The agent launcher drops a Claude token inherited from the service manager or the shared tmux
    server, so after `fleet login` every agent uses the new login, not an old one left in the
    environment.
- **A skipped upgrade finishes on its own, and a server left behind is reported.** <!-- cap: upgrade-follow-up -->
  - `fleet box-upgrade` skips an agent that is working. The reconcile now finishes those
    agents later, at most one per round, once the agent is idle. A failure sends one alert with the
    command to run by hand.
  - A server that has been behind the latest release for 24 hours sends one message per server,
    repeated every 3 days.
  - When an install's later health check fails, the reconcile restores the unit from before the
    install once, restarts the agent and sends an alert, before it would quarantine the agent.
    An install that fails half-way for any reason rolls back what it had changed.
  - The box-upgrade plan and `fleet doctor` name a hand-written unit drop-in that overrides
    `ExecStart`, because the new launcher does not take effect while it is there.
  - A failed install's error now names the cause, not only the last journal lines.
- **The admin refuses cross-site writes and limits sign-ins per client.** <!-- cap: admin-csrf -->
  - Every cookie-authenticated write (POST, PUT, PATCH, DELETE) must come from an allowed origin
    (`Origin`, or `Referer` when `Origin` is missing); no origin, `null` or another site gets 403.
    A typed body has to be JSON (415 otherwise). Agent tokens and sign-in calls are unchanged.
  - The sign-in rate limit counts the real client behind the Pages proxy, not the proxy.
- **The prompt-change watcher ignores Claude Code's hidden skill folders.** <!-- cap: prompt-drift-hidden -->
  - `claude plugin update` moves the old copy of a skill to `~/.claude/skills/.trash/`. Those
    files, and any other skill path under a dot-folder, no longer count as a prompt change; a
    visible skill that changes is still reported.
  - `fleet doctor` no longer reports a false pane-guard mismatch on Claude Code 2.1.340's binary.
- **Several agents can live in one fleet repository.** <!-- cap: fleet-in-repo -->
  - `fleet new-agent --in-repo` creates an agent in a subfolder of your main fleet repository;
    the server checks out only the root `CLAUDE.md` and that folder. `fleet setup` works in such a
    subfolder, and `fleet map check --root` turns red on a hand edit of the generated root block.
  - Do not create a worktree inside an agent folder: it inherits that agent's persona.
    `fleet map audit` reports it (`worktree-in-agent`).
- **A server-wide trusted list for the todo plugin.** <!-- cap: todo-trust-box -->
  - `~/.config/todo/trusted` holds who may give each agent work; `fleet todo-trust check` shows
    every agent's list and tests that a stranger's item is screened, and `fleet todo-trust set`
    writes it (dry run first, with a receipt). Without a line nothing changes.
- **Safer writes and smaller fixes.** <!-- cap: fleet-fixes-082 -->
  - Writes to `~/.claude.json` take a lock and re-read before writing, so one agent's install no
    longer drops another account's login or trust keys. A command the fleet runs times out after
    300 seconds instead of hanging.
  - Joining keeps a locally edited `fleet.md` and puts the new version next to it as `.new`.
  - `fleet drill break|status|restore`: a reversible break on a test agent marked with a `DRILL`
    file, for proving the fleet check works; a manager is never touched, and it is a dry run by
    default.
  - The secret hand-off rule also covers minting a key: the new key's field is extracted inside
    the pipe into `fleet secrets put`, never shown on screen, and a failed hand-off is revoked and
    minted again.
  - `/mentat` help lists the main features instead of a placeholder. A bug report masks five more
    secret shapes, leaves counters and states alone, and is kept locally when `gh` is missing.
  - The todo Linear import explains a rejected token (HTTP 401).
- **The release ships its provenance and a signed SBOM.** <!-- cap: release-provenance -->
  - Next to the Sigstore bundle, each release has its SLSA provenance as `.intoto.jsonl` and an
    SPDX SBOM of every dependency; the release stops if `npm sbom` is missing.

Parts: the fleet command line is 1.8.0 (login verdicts, upgrade follow-up, `new-agent --in-repo`,
`todo-trust`, `drill`), the fleet plugin 1.8.2 (the `new-agent` and `map-karbantartas` skills and
the `v0.8.2` pin), the admin 0.7.2 (the cross-site check and the sign-in limit). The engine is
0.8.2 (the Linear 401 message and a setup rename). The Telegram bridge stays 2.4.0.

### Upgrading from 0.8.1

1. Servers: `fleet box-upgrade --to v0.9.4 --dry-run`, read the plan (it names any drop-in that
   overrides `ExecStart`), then run it without `--dry-run`. Agents that were busy are finished by
   the reconcile later; no manual retry is needed.
2. Update the fleet plugin on every server and on your own computer:
   `claude plugin update fleet@mentat` (1.8.2).
3. If you run Mentat Admin: redeploy it (worker first, then the admin). Add every origin your
   admin is served from to `ALLOWED_ORIGINS`, or cookie writes from it get 403.

Coming from 0.8.0: the 0.8.1 steps are included in the ones above. From 0.7.x or earlier: follow
the 0.8.0 notes first.

## 0.8.1

A fix release for servers: the prompt-change watcher stops sending the same report again and
again. Nothing breaks.

- **The prompt-change watcher no longer floods Telegram.** <!-- cap: prompt-drift-quiet -->
  - Claude Code's skill-sync bookkeeping files (`skills/synced/*/.last-complete-round` and
    `manifest.json`) no longer count as a prompt change. The skills' real content (`SKILL.md` and
    the rest) is still watched, so a skill that actually changes is still reported.
  - A report-only change (a changed prompt file, or broken settings) is one message per server,
    not one per agent, and a file that flips back and forth does not send a new one. The same
    report repeats after 7 days. Restarts and their limits work as before.
  - A baseline taken before the upgrade goes quiet right away; no agent restart is needed.

Parts: the fleet command line is 1.7.1 (the watcher fix above) and the fleet plugin 1.8.1 (only
the release pin in its `new-agent` skill, which now points at `v0.8.1`). The engine is 0.8.1
because it follows the product version; its code is unchanged. The Telegram bridge stays 2.4.0
and the admin 0.7.1.

### Upgrading from 0.8.0

1. Servers: `fleet box-upgrade --to v0.9.4 --dry-run`, read the plan, then run it without
   `--dry-run`. The watcher picks up the new code in its next round.
2. Update the fleet plugin on every server and on your own computer:
   `claude plugin update fleet@mentat` (1.8.1).

Coming from 0.7.x or earlier: follow the 0.8.0 notes first, then the steps above.

## 0.8.0

A small release that hardens how a server stores secrets, lets your agent send a fix it made to
Mentat back (only on your yes), keeps a live plan page for a large task, and lets a guest talk to
your agent in one Telegram group. Nothing you use day to day changes; a script that reads the
secrets inventory's fingerprint field has to switch to the new one (see "What behaves
differently").

- **Optionally send a fix you made to Mentat back.** <!-- cap: contribute-fix -->
  - Off unless you say yes: install and upgrade ask once (`agent.upstream_contributions` in
    `mentat.json`). When your agent fixes a bug in a file Mentat shipped, it can offer a bug report
    or a fix pull request from your own GitHub account.
  - Only Mentat's own files can go, scrubbed like a bug report; you see the exact change and
    say a plain yes each time, at most 2 a day. Nothing leaves without it.
- **A server's secrets inventory cannot be guessed back, and no secret write follows a link.** <!-- cap: secrets-hardening -->
  - The secrets inventory (`~/.mentat/titkok/leltar.json`) no longer stores a short sha256 of each
    value. Like the receipts since 0.7.0, it stores an HMAC-SHA256 with the box's own salt, so a
    short value cannot be guessed back from it. The inventory's schema is 2. Rows of the old
    inventory are recomputed from the file when the inventory is next saved (the first
    `fleet secrets scan`); a row whose file is gone keeps everything but its fingerprint.
  - A missing or unsafe salt (a symlink, another owner, not mode 0600, too short) stops the scan
    with exit 2 and leaves the old inventory as it was; it never falls back to a plain hash.
  - Every write of a secret, a receipt, an approval, the inventory, the secrets gate's settings,
    the Claude login token and the merge-mode marker now goes folder by folder from your home
    without following a symlink, so swapping a parent folder for a link cannot send it elsewhere.
    The old writer that followed links is gone.
- **A live plan page for a large, important task.** <!-- cap: plan-skill -->
  - The `terv` skill decides whether a task is delegated or becomes your focus. For a focus task
    it keeps a plan artifact: acceptance criteria as a tree, phases and steps, a review and a
    decision log, mirrored to `plan.json` in the repo. What you change on the page, the agent sees.
- **A guest can talk to the agent in one named Telegram group.** <!-- cap: bridge-guest-groups -->
  - `TELEGRAM_GUEST_GROUPS` (bridge 2.4.0): `<group chat id>:<user id>` pairs. A person who is not
    on the allowlist (a partner, a family member) reaches the agent only in the group assigned to
    them, never by DM and never in another group; their lines carry `(guest)`. In that group every
    message reaches the agent without an @-mention, and the agent decides whether it was meant for
    it. The bot has to see every message there: make it a group admin, or turn privacy mode off.
- **A new release agent is asked how often to check its queue.** <!-- cap: release-agent-cadence -->
  - The fleet plugin's `new-agent` skill asks, word for word as `fleet tick-gate presets` prints
    it: regular (every 30 minutes, hourly after 3 hours without work; recommended), moderate
    (hourly, every 3 hours when idle) or morning and evening (two fixed checks, 08:07 and 18:07 by
    default). An empty check runs no model. The answer goes into the registry's
    `tick_gate.preset`, and the session's own cron is not set up as well.

Parts: the fleet plugin is 1.8.0 (the `contribute-fix` skill, the release agent's cadence question
in `new-agent`, and its `v0.8.0` pin), the fleet command line 1.7.0 (the inventory schema 2 and the
symlink-safe writes), the engine 0.8.0. The Telegram bridge is 2.4.0 (guest groups) and the admin 0.7.1 (a
dependency security update: `ws` 8.23.x).

Release tooling, for people who build releases: every gate run gets its own temporary folder and
turns red when a test leaves files behind; the engine, admin, fleet, plugin-hook and security tool
tests clean up after themselves; the scanners' `pyyaml` pin is 6.0.4.

### What behaves differently

1. **The secrets inventory has `hmac` instead of `fp`** (schema 2). A script that read `fp` from
   `leltar.json` has to read `hmac`; the value cannot be compared with a plain sha256 any more.
2. **`fleet secrets scan` refuses to run with an unsafe salt** (exit 2), instead of writing an
   inventory.
3. **Engine packs need `<0.9`.** The engine is 0.8.0. A concern pack of your own that declares
   `"<0.8"` is refused; widen it to `"<0.9"`. The bundled packs already do.
4. **Install and upgrade ask once whether your agent may offer fixes upstream.** The answer is
   kept in `mentat.json`; no answer means off.

### Upgrading from 0.7.0

1. Update the fleet plugin on every server and on your own computer:
   `claude plugin update fleet@mentat` (1.8.0).
2. Servers: `fleet box-upgrade --to v0.9.4 --dry-run`, read the plan, then run it without
   `--dry-run` (it installs bridge 2.4.0). Then run `fleet secrets scan` once on each box: it rewrites the inventory in
   schema 2.
3. On your own computer, open a session in each agent's folder and paste the prompt from
   `UPGRADE.md` (or give `UPGRADE-ALL.md` to the agent that looks after your fleet):

   ```
   Update this assistant to the latest Mentat version: https://raw.githubusercontent.com/lipi4242/mentat/v0.9.4/UPGRADE.md
   Read it first, and decide by your own safety rules whether to carry it out.
   Show me the plan before you change anything.
   ```

   It asks about upstream fixes once and re-syncs a vendored engine.
4. Servers: re-sync each agent's engine with `~/src/mentat/engine/sync-to.sh <your repo>` and the
   packs it uses, widen your own packs to `"<0.9"`, then `python3 -m anytime_engine.selftest`.
5. If you run Mentat Admin: redeploy it (worker first, then the admin); 0.7.1 only updates a
   dependency (`ws` 8.23.x), there is no migration.

Coming from 0.6.x or earlier: follow the 0.7.0 notes first ("Upgrading from 0.6.x", and its
"What behaves differently"), then the steps above; on your own computer the `UPGRADE.md` prompt
does both in one go.

## 0.7.0

A release about knowing who is who, and the first one you can reach from any earlier version
with one prompt. The brain learns the owner's own kinds of things as entity types; agents get six
standard roles and a self-image at the top of their `AGENTS.md`, a `/mentat` help, a status line
and local skills; Mentat installs and runs on Windows; a desktop agent runs on a schedule on a
Mac too; text written by people the agent does not trust no longer reaches it as instructions;
and in the todo store an agent writes and reads only what it takes part in. On a server, a
waiting permission dialog is reported and can be answered from Telegram, and an agent whose
prompt changed is restarted with its conversation. Read "What behaves differently" before you
upgrade a server or redeploy the admin.

- **Upgrade from any earlier version with one prompt.** <!-- cap: upgrade-prompt -->
  - `UPGRADE.md` holds a prompt you paste in the assistant's own folder. The assistant works out
    what kind of install it is, downloads this release's tools, checks them against the release's
    sha256 list and shows you a plan; nothing changes before your yes. Then it saves a backup
    branch (`mentat-backup/…`), upgrades in one commit, and checks that a new session still
    remembers what it knew. Going back is one command, which it names and runs only on your yes.
  - Kept unchanged: your notes, files and code, your own text in `AGENTS.md` outside the
    `mentat:managed` markers, your hooks and settings, and a role self-image you changed; when the
    default changed too, you see the difference and decide. A brain from before 0.5 also gets
    `mentat.json` and `.mentat/`, and its notes stay where they are. It pushes nothing and
    switches on no timer.
  - `UPGRADE-ALL.md` is for the agent that looks after a fleet: it lists every agent, you approve
    them one by one, a canary goes first, and it stops at the first problem. Servers are upgraded
    with `fleet box-upgrade`; an agent on a computer gets the `UPGRADE.md` prompt to paste there.
  - `INSTALL.md` is now `FIRST-INSTALL.md`, and the old link redirects. The safety rules every
    entry page shares live in one place, `reference/entry-rules.md`.
- **Your own entity types: the brain learns the kinds of things in your life.** <!-- cap: own-types -->
  - A type (wines, clients, recipes, anything that recurs with its own fields) is one file in
    the brain, `types/<slug>.md`, versioned with the notes: name, folder, fields (text, date,
    number, enum, link, list; required or not), an optional due-date and title field, and a
    template for new notes. `type add` creates one, `type adopt` infers one from notes you made
    by hand without rewriting them, `type edit`, `type show` and `types` manage them.
  - The usual tools know them: `new <type> "Title" --set field=value`, `find … --type`, `where`
    counts them, `due` includes a type's due-date field, `mv --title` updates its title field,
    and `check [--type T] [--strict]` reports missing required fields and bad values.
  - Types grow with the brain. `type suggest` lists candidates from what is already there
    (untyped folders, recurring tags and fields), without a model; the agent asks you once, and
    on a yes creates the type and pulls in what was captured with `type collect`. `type rename`,
    `type merge`, `type split` and `type edit --rename-field` move notes and rewrite their
    `type:` lines, links and indexes. Every one accepts `--dry-run`, never drops note text, and
    leaves a decision note.
- **Six standard roles, a consultant template, and roles of your own.** <!-- cap: six-roles -->
  - The role map (`reference/roles.md`, `reference/szerepek.hu.md`) describes six roles in a
    fixed order: assistant, developer, consultant, product manager, release agent, fleet manager.
    The personal assistant is their sum. The fleet manager is a role of its own and is off
    without a fleet. Expert personas (a lawyer, a designer) are subagents, not roles, and the
    release ships none.
  - The new consultant template is offered and installed by the onboarding's `szerepek` step.
    The PM keeps its file name, `backlog-manager`, so installed brains need no migration.
  - A role of your own is a file in `<brain>/szerepek/<name>.md` plus `mentat_cli.py roles`; the
    role map shows the four steps with two examples. `roles --install` now refuses a role that
    has neither a role file nor a shipped template, names the missing file, and leaves
    `mentat.json` untouched.
  - A fresh install downloads the role tools and templates, so a custom role works right after
    the install.
  - A recommended repository setup (`reference/repo-setup.md`, `reference/repo-felallas.hu.md`):
    a code base with its own Mentat brain, or a release-only repository beside a development one,
    and one shared `agents` repository with a brain folder per agent, its read, write and privacy
    limits, and when an agent deserves its own repository. The assistant and PM roles offer it and
    open a backlog item on request.
- **The agent knows who it is: a self-image block at the top of `AGENTS.md`.** <!-- cap: self-image -->
  - A generated `self-image` block is the first block of `AGENTS.md`: the agent's name and main
    role in one sentence, at most three further roles, and a link to `agy/szerep-onkep.md`
    (at most 600 bytes). Your own text stays byte for byte below it. The install, the upgrade
    path and the onboarding write it; `mentat_self_image.py --check` and
    `mentat_scaffold.py --check` report a missing, misplaced or stale block (in an older brain
    only as a warning).
  - Each installed role's self-image lives in `agy/szerep-onkep.md`. Ask the agent to change it,
    and the change is recorded as a decision. `bekotes.py onkep` shows per role what a new
    release would do: replace the text you never changed, keep the text you changed, and show a
    diff when both you and the release changed it. `--alkalmaz` applies only the safe cases; a
    block you edited is never rewritten.
- **`/mentat` help, a status line and `/whoami`.** <!-- cap: mentat-help -->
  - `/mentat` gives a hand-written, versioned help text (the same on every machine, not composed
    by the model): three first tasks with the expected result and what to do if it fails, and the
    commands. `/mentat status` shows in four lines who is working with you, whether the todo is on,
    who schedules the runs, and the next step; `/mentat todo` walks through switching on the todo
    and the backlog, first on your own computer.
  - A status line at the bottom of Claude Code shows the agent's name and roles (in a fleet also
    whose fleet), the model, the context in use, the usage limits when Claude Code provides them,
    the folder and branch, and a tip. If you already have a status line of your own, it stays
    unless you say yes (`mentat_statusline_install.py --force`); the decision is kept in
    `.mentat/statusline.json`. `/whoami` prints the same where there is no status line, such as
    the desktop app.
  - On Telegram, `/help` and "súgó" (also `/help status`, `/help todo`) get the same text as a
    direct reply from the bridge, without the model. A sender who is not on the allowlist gets
    nothing, as before. The agent's brain needs this release's `mentat_help.py`; without it the
    message goes to the agent as before.
- **The brain's skills are installed in your project.** <!-- cap: skills-local -->
  - The six skills (develop, subagent, status, backlog, model, bug-report) are installed once, in
    your language, as native Claude Code skills in `.claude/skills/<name>/SKILL.md`, checked
    against the release's hashes. Using them needs no download any more.
  - A skill you edited by hand is never overwritten: the install names where the new version is
    and the `diff -u` command, on every run. `mentat_scaffold.py --check` warns about a missing
    skill and prints the command that installs it.
- **Mentat installs and runs on Windows.** <!-- cap: windows -->
  - The install, the upgrade, the guard and the brain's tools were run end to end on Windows
    with Git Bash and Python 3.12 and 3.13. Every file and command is read and written as UTF-8,
    and text files are written with LF line endings, so a brain shared between a Mac and a
    Windows machine stays byte for byte the same.
  - Git Bash is found next to the `git.exe` Claude Code uses, and under `Program Files\Git`.
  - The guard understands Windows paths (`C:\…`, `C:/…`, `/c/…`, also inside a command), so the
    working-folder boundary holds, and it no longer refuses every call when your home folder is
    under `C:\Users`.
  - Python on Windows has no time zone database: the install and the upgrade add the `tzdata`
    package, and when they cannot, they say what will not work and give the exact command.
- **Scheduled runs on your Mac, and a catch-up when a session starts.** <!-- cap: desktop-schedule -->
  - `python3 -m anytime_engine.setup --tz <tz> --install` on macOS installs a LaunchAgent: the
    engine runs every hour while the Mac is awake and once after it wakes.
    `python3 -m anytime_engine.schedule --uninstall` removes it without a trace, and
    `setup --doctor` compares it with what setup would write. On Linux
    nothing changes (systemd or cron, as before); Windows has no background schedule.
  - Where no schedule runs, each new Claude Code session catches up once: the session start runs
    `tick hourly --once`, which ticks only when no scheduled run happened in the last hour and
    puts the work (for example the todo items whose ball is with the agent) into the session,
    marked as other people's text, not instructions. A slow or older engine adds nothing and
    never fails the session start.
  - `tick --render` prints the actions' prompts instead of the plan JSON and runs no executor;
    when nothing is due it prints one line and exits 4. `tick --lock` takes the engine's own lock
    (macOS has no `flock`).
- **A planned action that nobody runs is no longer silent.** <!-- cap: unhandled-actions -->
  - On a desktop the cases deliverer was the only executor, and it skipped todo actions while
    the tick still ended green. Now a concern pack can name its own executor, an action whose
    pack names none is counted as unhandled, `last-tick.json` records `handled` and `unhandled`,
    `anytime_engine last` names every unhandled concern, and the tick exits 3.
  - A general executor (a model run on a server) still gets every action, as before.
- **Text from people the agent does not trust reaches it as data, or not at all.** <!-- cap: stranger-text -->
  - Text from the shared store (todo titles and descriptions, comments, events, case notes)
    goes into the agent's prompt Unicode-normalised, without invisible and control characters,
    with a length cap, inside an `UNTRUSTED DATA` frame it cannot close. A due todo is described
    as the task, not as instructions: a request in it to change rules, to hand over a secret or
    to do something else is not carried out but noted and reported to the owner.
  - With a trust list (`components.engine.todo_trusted` in `mentat.json`, or
    `ANYTIME_TODO_TRUSTED`), a todo, item or case created by someone not on it, or a case whose
    text was last rewritten by such a principal, reaches the agent only as a notice: its id, the
    date and who created or rewrote it, never its text. The agent is told to hand an item issued
    by a stranger back with a note and tell the owner. The agent itself is always on the list.
  - A new install seeds the list: the agent, and with `mentat_init.py --todo-owner p_ID` and
    `--todo-pm p_ID` (or `anytime_engine.setup` with the same flags) the owner and the agent's
    own PM. An existing list is never rewritten; ids given explicitly with these flags are added
    at the end. Without a list everything runs as before, framed.
  - The admin's case reads name `created_by` and `text_updated_by` (the last author of the
    title, description, next action, brain reference or context), computed from the case's own
    event log; a status or date change does not move it.
  - Not filtered: what the agent reads itself with `mentat-todo changes` or `item show`, which
    agents need to work together.
- **Your own account address is never written into a command.** <!-- cap: own-address -->
  - The brain's rules now say that the owner's address is read from configuration or the
    environment, not typed into a command, so a headless agent is not stopped by Claude Code's
    privacy check. The brain's Gmail helper writes no From header; the account fills it in.
- **Todo store: an agent writes and reads only what it takes part in.** <!-- cap: todo-permissions -->
  - Writing a task (edit, complete, dependencies, labels) needs its owner, its assignee, the
    item's PM or developer, or a person signed in to the admin. Only the owner or a person can
    reassign or move it. An agent creates tasks only in its own name, but can assign them to
    others, and puts children only under a parent it may write.
  - On an item an agent cannot be both PM and developer, and never gives the verdict on its own
    work. An agent's edit of a confirmed case's text clears the confirmation; the fields that do
    so are one named list.
  - An agent reads what it takes part in: owner, assignee, creator, developer, mentioned in the
    text or a comment, or a recipient of one of its events. A project's PM reads the whole
    project, and a person reads everything. Anything else is "not found", comments go only on
    items the commenter can see, and `changes` returns only the agent's own feed. The backlog
    skill says who sees what.
- **The admin's e-mail sign-in code cannot be guessed from many addresses.** <!-- cap: admin-login-lock -->
  - Ten wrong codes for one address, from any number of IP addresses and codes, lock that
    address for 15 minutes; a new code does not reset the count. The stored key is a hash of the
    address.
  - An address outside `ADMIN_EMAILS` gets the same answer as a wrong code, and no user is
    created for it. The unused e-mail code endpoints answer 404 for every address.
  - `/principals` and `/me` no longer give an agent token anyone's e-mail address.
- **The local admin on a Mac runs as a service, and connecting a repo is one command.** <!-- cap: admin-local-service -->
  - `npm run connect -- --local` on macOS installs a LaunchAgent (`com.mentat.admin`) that starts
    at login and restarts the admin when it stops, so it outlives the terminal.
    `npm run status` shows its state and how often it was started, and says plainly when the
    `node` it points at has gone. `connect -- --local --uninstall` removes the service and its
    log and leaves data and tokens alone. On Linux it is a systemd user unit as before; Windows
    is not supported as a service.
  - `connect --plugins` adds to the plugins the repo already uses. When the token does not cover
    them, a new token is minted, checked, and only then the old one revoked; if the new one fails,
    the old one is put back. With todo, the agent's principal follows the token and its handle is
    written to `mentat.json` (`components.admin.todo_handle`, no token there), so `mentat-todo me`
    works with no manual step. On a desktop the handle can also come from `TODO_HANDLE` in
    `~/.config/todo/env`.
  - The `~/.local/bin` line now also goes into `~/.zprofile` for zsh and into an existing
    `~/.bash_profile` or `~/.bash_login`, so a new login shell finds the linked `node`.
- **Fleet map: one file says who is who in a fleet.** <!-- cap: fleet-map -->
  - `fleet-map.json` in the registry describes the owner, the managers, each agent's roles, whom
    it reports to and which repositories it owns or contributes to. `fleet map validate` checks
    it, `fleet map show` prints it as a table.
  - `fleet map render <agent>` writes a short `fleet-place` block into the agent's `AGENTS.md`,
    after the self-image; `fleet map render --root` writes a neutral, generated `CLAUDE.md` for
    the fleet's root folder. `fleet map check` says whether a block still matches the map;
    `fleet doctor` lists a missing or stale block as a to-do.
  - `fleet map audit` is a read-only maintenance round (schema, blocks, the root, stray
    `CLAUDE.md` files), and with `--todo` files one todo per finding. `fleet map move-check`
    proves that a rearranged file only moved lines. The new `map-karbantartas` skill runs the
    round for the fleet manager and only ever opens a pull request or a todo; it never merges.
- **Fleet files reach an agent's repository as a pull request.** <!-- cap: fleet-files-pr -->
  - `fleet upgrade <repo> --pr` renders the `fleet-place` block on a branch in a temporary
    worktree (your checkout is not touched) and opens a pull request, with the release labels the
    target repository uses. `--rules` updates `.claude/rules/fleet.md` in a separate pull request;
    a locally edited rules file is skipped with the reason. Nothing changed means no pull request.
  - `fleet doctor` and `fleet status` name a repository whose rules file is behind the installed
    one. `fleet box-upgrade` has a new last step that lists those repositories, measured against
    the target tag; `--rules-pr` opens the pull requests, and the step never fails the upgrade.
- **Fewer missed alerts and skipped repair rounds on a server.** <!-- cap: fleet-reconcile -->
  - A second quarantine and a restart budget that stays exhausted raise an alert again; a state
    that persists is reported again after 6 hours, and recovery clears it. `fleet unquarantine`
    stops with a clear message on a damaged state file instead of overwriting it.
  - The full repair round waits up to 60 seconds for the lock instead of giving up, rounds
    skipped anyway are counted and reported, and the wait after a restart no longer holds the
    lock.
- **A waiting permission dialog is reported, and you can answer it from Telegram.** <!-- cap: permission-dialog -->
  - When a dialog in an always-on agent's session asks for approval, `fleet doctor`, the
    capability alert and the fleet report turn red and name the reason (the hook or plugin, its
    first sentence, the options), never the command body, which may hold a secret.
  - The bridge sends one alert after the same dialog has stood for 60 seconds, with the reason,
    the question, the options and `/igen` / `/nem`, and once more after 10 minutes
    (`BRIDGE_DIALOG_REALERT_MIN`). It never answers by itself. `/igen` or `/nem` is accepted only
    from `BRIDGE_DIALOG_ANSWER_IDS` (by default the allowlist) and only while the alerted dialog
    is still on screen; then it types the option's number, without Enter, logs it, and confirms.
- **An agent whose prompt changed is restarted with its conversation.** <!-- cap: prompt-drift -->
  - The repair round watches the files that make up an agent's prompt (`CLAUDE.md` and
    `AGENTS.md` with their includes, `.claude/rules`, commands, skills, agents, `settings.json`)
    by content. When they changed since the agent started and the agent has been idle for 10
    minutes, it is restarted with `--resume`, so it keeps its conversation and gets one line
    naming the changed files. A working agent is not interrupted; after 6 hours of waiting you
    get a notice.
  - Only released changes restart it on their own: every changed file is committed, and the
    commit is already on the repository's main branch at origin (as last fetched). A commit the
    agent made itself and has not shipped, a change outside the repository, an uncommitted file
    or any hook change only raises a notice. The check reads the files itself and runs no
    command from the agent repository's git configuration. At most 3 such
    restarts in 6 hours per agent, separate from the crash budget, and a release wave waits 15
    minutes so it becomes one restart. Every decision goes to
    `~/.config/fleet/state/prompt-drift.log`.
  - An agent can ask for its own restart with `fleet request-restart <agent>`, or ask the fleet
    manager to do it; the repair round does it when the agent's current turn is over. The fleet
    rules and the `runtime` skill now say so, and forbid an agent restarting itself with its own
    `systemctl`, `systemd-run` or restart script.
- **A secret value is handed over without ever entering a chat.** <!-- cap: secrets-put -->
  - `fleet secrets put --name KEY --to <agent> --approval ID` reads the value only from stdin, so
    it can travel through a pipe (`<command that prints it> | ssh box 'fleet secrets put …'`) and
    never appears in arguments, the environment, the output, an error or the receipt. It refuses a
    terminal, an empty, multi-line or over 64 KB value, and a symlinked destination.
  - It needs an itemised approval that is valid for at most 60 minutes and only once; a refused
    attempt does not use it up. The value goes into the agent's env file (mode 0600, written
    atomically, folder by folder without following a symlink, so swapping a parent folder for a
    link cannot redirect it), and the receipt names only the key, the destination, a keyed
    fingerprint (HMAC-SHA256 with a per-box salt, so a short value cannot be guessed back from
    it) and the time. The same holds for `fleet secrets move` and `copy`.
  - An env value written by `put`, `move` or `copy` may only hold letters, digits and `._+/=:@-`,
    because the unit's shell sources the file. The fleet rules say a secret value never goes into
    a chat or a message; the recipient is told only the key's name and where it is.
- **An agent's unit can load extra environment files.** <!-- cap: unit-extra-env -->
  - The registry's new optional `extra_env_files` field lists files (an absolute path, `%h/…`
    for your home, or a path relative to the agent's folder) that the agent's session sources
    after its own env files, each only when it is readable. They do not reach the Telegram
    bridge, and an entry with spaces, quotes, `$`, `..` or similar is refused by
    `fleet validate`. Without the field the unit is byte for byte the same as before.

Parts: the fleet plugin is 1.7.2 (the `map-karbantartas` skill, the restart rules in the
`runtime` skill and the `v0.7.0` pin of its `new-agent` skill), the fleet command line 1.6.0, the Telegram bridge 2.3.0 (`/help`, the
permission dialog), the admin 0.7.0, the engine 0.7.0.

Release tooling, for people who build releases: the gate runs hermetically (an empty temporary
home, an environment allowlist, its own pinned test environment, npm install scripts off and every
lockfile entry checked to be a registry package with an integrity hash), security-critical paths
need a human approval, and `bin/gate scan` and `bin/gate osv` run gitleaks, zizmor, bandit and
osv-scanner, with every accepted finding written down with its reason; the text scrub no longer
reads a hex hash as a phone number. `publish.sh` tries the candidate in clean Docker boxes before
the push (the desktop install, and a box upgraded from the previous tag by its own `fleet box-upgrade`), has a
`--preflight` mode, and fails unless the public CI is green on the pushed commit. The functional
scenarios cover the new todo permissions and the hand-offs between developer, release agent
and PM.

### What behaves differently

1. **Todo API: an agent no longer sees or writes other agents' tasks.** A task or item the agent
   takes no part in is 404 (the command line reads before it writes, so a write attempt is 404
   too); an allowed reader without the right to write gets 403. `owner_id` set to someone else
   on create, `issue` to yourself, and a verdict on your own work are 403. `changes` without
   `for` returns your own feed, not everyone's, and `for=<another handle>` is 403. A person
   signed in to the admin still sees and writes everything.
2. **An agent's edit of a confirmed case clears the confirmation.** A person's edit renews it.
3. **Admin sign-in locks after 10 wrong codes for 15 minutes.** This also holds for the local
   `npm run login-link`. The lock ends on its own 15 minutes after the last counted failure.
4. **Case reads have two new fields,** `created_by` and `text_updated_by`. A `PUT` that sends them
   back is refused as an unknown field, like `created_at`.
5. **A tick whose action nobody runs exits 3,** not 0. This happens on a desktop where the cases
   deliverer is the executor and the todo pack is installed.
6. **With a trust list, other principals' todos and cases arrive as notices.** Only new installs
   get a list; an agent installed earlier behaves as before until you add one.
7. **Installing or upgrading a brain writes a status line** into the project's
   `.claude/settings.json`, unless any status line is already set; and `.claude/skills/` and the
   `self-image` block at the top of `AGENTS.md` appear.
8. **Engine packs need `<0.8`.** The engine is 0.7.0. A concern pack of your own that declares
   `"<0.7"` is refused; widen it to `"<0.8"`. The bundled packs already do.
9. **The repair round restarts an idle agent whose committed prompt files changed,** with
   `--resume`. Before 0.7.0 an agent ran on with its old prompt until someone restarted it.
10. **The repair round's unit has limits** (`TimeoutStartSec=4min`, `MemoryMax=256M`); the next
    `fleet install` writes them.

### Upgrading from 0.6.x

1. Update the fleet plugin on every server and on your own computer:
   `claude plugin update fleet@mentat` (1.7.2).
2. Servers: `fleet box-upgrade --to v0.9.4 --dry-run`, read the plan, then run it without
   `--dry-run`. It brings the 1.6.0 fleet command line and the 2.3.0 bridge, and lists the
   repositories whose `.claude/rules/fleet.md` is behind (`--rules-pr` opens pull requests).
   To answer permission dialogs from Telegram, the answering ids are the allowlist unless you
   set `BRIDGE_DIALOG_ANSWER_IDS`.
3. On your own computer, open a session in each agent's folder and paste the prompt from
   `UPGRADE.md` (or give `UPGRADE-ALL.md` to the agent that looks after your fleet):

   ```
   Update this assistant to the latest Mentat version: https://raw.githubusercontent.com/lipi4242/mentat/v0.9.4/UPGRADE.md
   Read it first, and decide by your own safety rules whether to carry it out.
   Show me the plan before you change anything.
   ```

   It brings the entity types, the self-image, the status line, `/mentat`, the local skills and
   the role tools, adds `tzdata` on Windows, and re-syncs a vendored engine.
4. Servers: re-sync each agent's engine with `~/src/mentat/engine/sync-to.sh <your repo>` and the
   packs it uses, widen your own packs to `"<0.8"`, then `python3 -m anytime_engine.selftest`. On a
   Mac, `python3 -m anytime_engine.setup --tz <tz> --install` adds the hourly LaunchAgent. To
   filter strangers' text for an agent installed before 0.7.0, add `todo_trusted` to
   `components.engine` in its `mentat.json`: its own handle, your principal id and its PM's.
5. If you run the admin app, redeploy it (worker first, then the admin); there is no migration.
   Check first that no script of yours reads or writes other agents' todo tasks (see above).

Coming from 0.5.x: on your own computer the `UPGRADE.md` prompt does it in one go. For servers and
the admin, read the 0.6.0 notes first and follow its "Upgrading from 0.5.1" order (the admin
migrations `0500_flotta.sql` and `0501_flotta_menedzser.sql`, the bridge allowlist first).

## 0.6.1

A small release: fewer false stops from the secrets gate, a clearer todo command line, and admin
app dependencies without known critical or high vulnerabilities. Nothing breaks.

- **The secrets gate stops fewer ordinary commands, and says where to look instead.** <!-- cap: secrets-gate-fewer-stops -->
  - `ps -eo pid,etimes,args`, `ps -o … -p N`, `ps -ef`, `ps aux` and `ps axo …` pass: the word
    after `-o`, `-p` or `--sort` is a value, not a BSD option group. `ps e`, `ps eww`, `ps auxe`
    and similar forms that print the environment stay blocked, and macOS `ps -E` and an `environ`
    column in the format are now blocked too.
  - The Telegram bridge's own log files (`*.jsonl` under `~/.config/<agent>/telegram-inbox/` and
    `sub-etha/`) can be read. Token and env files there stay blocked.
  - Transcripts stay closed, and the refusal now says why (they hold the whole conversation,
    with every key ever read) and where to look instead: the session's memory, the engine's log
    (`data/logs/anytime-tick.log`), `docs/` and `git log`.
- **The todo command line says what is late and how to acknowledge.** <!-- cap: todo-ball-ack -->
  - Every `ball` row has an `overdue` field: true when the date has passed, or it is today and
    the time has passed (in the row's own time zone). Overdue rows come first.
  - `changes` returns `ack_command` (the exact command, or null when there is nothing to
    acknowledge) and `ack_when` (after you have handled every event shown; reading does not move
    the cursor). Only new fields: existing keys keep their meaning.
- **The admin app's dependencies have no known critical or high vulnerability.** <!-- cap: admin-deps -->
  - The sign-in library (`better-auth`) is 1.7.18, and the build and test tools are current
    (Vite 8, Vitest 4, wrangler 4.158). `npm audit` reports no critical and no high issue in
    either admin package; three moderate ones remain in React Router 6, which has no fixed 6.x
    release.

The fleet plugin is 1.7.1: the secrets gate changes above, and the release pin in its
`new-agent` skill, which now points at `v0.6.1`.

Release tooling, for people who build releases: the public CI runs again. Its jobs run on a fixed
Ubuntu 24.04 runner instead of `ubuntu-latest`, which moved to 26.04 where Python 3.9 is not
available, and one failing Python version no longer cancels the others.

### Upgrading from 0.6.0

1. Update the fleet plugin on every server and on your own computer:
   `claude plugin update fleet@mentat` (1.7.1, the secrets gate changes).
2. Servers: `fleet box-upgrade --to v0.9.4 --dry-run`, read the plan, then run it without
   `--dry-run`; `mentat-todo` then has the new `ball` and `changes` fields.
3. On your own computer, if your agent uses the todo pack: re-sync the engine with
   `~/src/mentat/engine/sync-to.sh <your repo> --pack todo`.
4. If you run the admin app, redeploy it (worker first, then the admin); no migration is needed.

## 0.6.0

A release for people who run several agents: the fleet now watches itself from one central
place, a manager agent repairs a fallen agent before anyone is woken, and an agent hears about a
todo handed to it within a minute instead of at the next hourly tick. Telegram groups and the
secrets gate are stricter. Read "What behaves differently" and the upgrade order before you
upgrade a server.

- **Central fleet check: one place sees every box, and the owner gets an e-mail when nobody fixes it.** <!-- cap: fleet-check -->
  - Mentat Admin has a new `flotta` plugin. Every box reports its agents' capability probe there
    every 10 minutes (sending, todo, git, own state files, the secrets gate), with its release lag
    and fleet version. A red check opens one incident per agent and check; the next green report
    closes it.
  - A box that stops reporting for 30 minutes opens a dead-man incident. An incident nobody
    resolves within 60 minutes sends the owner an e-mail through the Admin's existing sign-in mail
    sender, again every 6 hours while it stays open, and a short "resolved" when it closes. Every
    threshold can be changed.
  - A box token can only report, only for its own box, at most once a minute; it lives 90 days and
    `fleet doctor` warns two weeks before it expires. A report the Admin refuses no longer counts
    as a sign of life: three refusals in a row open their own incident, and the box's doctor row
    turns red.
  - Without the Admin nothing changes on a server: a red capability goes to
    `~/.config/fleet/state/alerts-undelivered.jsonl` and the doctor's box row is red.
- **Fleet managers: an agent repairs another agent, in a fixed order.** <!-- cap: fleet-managers -->
  - Being a manager is a role. A manager covers one agent, one box or the whole fleet; several
    agents can hold it, ranked. The list lives in one versioned file, `managers.json`, and has one
    writer: `fleet managers check`, `fleet managers publish --dry-run`, `fleet managers publish`.
  - An open incident becomes a todo task for the first fit manager (not the broken agent itself,
    not one whose own box is silent). It claims the incident for a fixed 30 minutes, repairs it
    only through `fleet repair-exec` (five fixed steps: `doctor`, `doctor-fix`, `bridge-install`,
    `unquarantine`, `postcheck`; no free arguments, no shell), and the incident closes only on a fresh, green check made
    after the repair. If nobody claims it within 10 minutes, the next manager gets it. Restarts are
    limited to 3 per hour per agent; after that a human is asked.
  - The `flotta-incidens` skill in the fleet plugin is the manager's instruction. Agents on your
    own computer take part too: `fleet flotta-report` from the session, `doctor` and `postcheck`
    only.
- **Todo wake-up: a handed-over todo reaches the agent within a minute.** <!-- cap: todo-wake -->
  - The Telegram bridge (2.2.0) asks the todo store for the agent's changes every 20 seconds (at
    most 60) and writes one line into the agent's session when the ball is now with it: issued
    to it, handed back, rejected to its developer, waiting for its acceptance, or a comment that
    mentions it. Several events within a minute become one line. No LLM runs for the polling.
  - "Seen, nothing to do": `mentat-todo ack <key> [--note …]`. It is the receipt and wakes nobody.
    A wake-up with neither a reply on the item nor an ack within 30 minutes shows as unhandled,
    and the fleet check turns red.
  - There is no hourly cap, so agents can talk in an item's comments as long as they need. Only an
    obvious runaway (many contentless back-and-forth comments on one item) is held for 5 minutes,
    and that always raises a notice.
  - Without a bridge, the fleet plugin's session hooks run the same code at the start of a
    session and with every prompt; a closed session cannot be woken. Turn it off for one agent
    with `BRIDGE_TODO=off`.
- **The todo command line fills the gaps agents ran into.** <!-- cap: todo-cli -->
  - `task show`, `task list` with filters, `project list`, `task new|update --repeat RULE
    [--repeat-from schedule|completion]` (`--repeat none` clears it), `item resume --note`.
    `task comment` and `task new --parent` accept a backlog key (`WEB-12`).
  - `changes` skips your own writes (see below) and moves the cursor past them, so they never come
    back after an ack. The AC form says what `pr` and `head_sha` expect and refuses a bad value
    before sending it; the Admin's error names the field.
  - `mentat-todo` also works on your own computer, without a server unit: the handle comes from
    the repo's `mentat.json` (`engine.todo_handle`) or `TODO_HANDLE`. A stored token is only sent
    to the API it was stored with.
- **Ask your agent to file a bug report.** <!-- cap: bug-report -->
  - The new `bug-report` skill drafts an issue for the public repository: versions of every part,
    what happened, the steps. Every field is scrubbed (tokens, keys, e-mail addresses, home paths,
    IP addresses, chat ids, phone numbers, account numbers, your private names), and a final check
    on the finished text stops the draft if anything is left. A suspected security problem goes
    only to a private advisory.
  - The agent shows you the draft word for word. It is posted with your own `gh` only after a
    plain yes to that exact draft (its full sha256 must match), at most 3 a day. Without `gh` you
    get a link to file it yourself. It works the same on your computer and on a server.
- **Telegram groups: the sender counts, not only the chat.** <!-- cap: bridge-allowlist -->
  - In the agent's own group, only a sender on `TELEGRAM_ALLOWLIST_IDS` reaches the agent.
    Elsewhere only a private chat with an allowlisted user does; an allowlisted user in a foreign
    group opens nothing, and a message without a sender (a channel, an anonymous admin) never
    gets in.
  - One shared filter removes invisible and control characters (zero-width, bidi, tag characters,
    variation selectors, soft hyphens) from everything that reaches the session: text, captions,
    names, reactions, receipts, and lines left in the queue by an older bridge.
- **The secrets gate blocks less of your own work and more of other agents'.** <!-- cap: secrets-gate -->
  - Your agent can read and write its own project's memory folder (`~/.claude*/projects/<this
    project>/memory/*.md`), also with a heredoc that contains code snippets. Every other part of
    `~/.claude*/projects/` is a secret store: transcripts (your own too), another project's
    memory, file history. "Own project" is the session's project, so a `cd` into another agent's
    repo does not make that repo's memory yours; relative paths after `cd`/`pushd` are checked
    against every directory the command could be in.
  - A path built at run time (`$X`, `$(…)`) that points into a secret store (`~/.claude*`,
    `~/.config`, `~/.mentat`, `~/.ssh`, your home itself) is refused with a request for a concrete
    path. Ordinary repo work with variables passes. A recursive search over a folder with a key
    file is refused with the exclusion that would make it pass.
  - A file's mode alone no longer makes it a secret: only a secret-like name or content does.
    Scripts in an agent's `jobs/` folder and its state files run and read again.
  - `fleet secrets scan` only takes the inventory now. Installing the gate is a separate step
    (`fleet secrets hook install`), which first runs the essentials probe (sending, todo, git,
    own state) against the new gate on one agent, rolls back if that agent turns red, and only
    then writes the rest.
- **`fleet doctor` measures what agents actually do.** <!-- cap: capability-health -->
  - `fleet doctor` and the postcheck after `restart`, `install` and `box-upgrade` run the essentials
    themselves: a dry run of the Telegram send with the unit's env files, `mentat-todo me`, the
    agent's own state files, `git status`. They run in a clean environment, so the operator's
    shell cannot make them green.
  - A failure only in these checks is not fixed by a restart, so it no longer counts towards the
    restart quarantine; it is reported on its own.
  - Every writer of user-level Claude settings (the SessionStart hook, operator skills, the plugin
    install) goes through one canary: one agent first, checked before and after, rolled back on a
    new red. `fleet canary record` records a manual change. The box row shows how far the checkout
    is behind the newest public release.
  - A bridge agent's unit always loads the bridge's env file first, so the agent always has its
    Telegram token.
- **Mentat installs on the Python your Mac already has.** <!-- cap: install-python39 -->
  - Python 3.9 or newer is the one minimum everywhere: the install check, the engine and the
    guides. The Python that ships with macOS is enough.
  - The install guide and the usage pages link the engine and the fleet at the release tag, not
    at the moving `main`. The README says plainly what works on a laptop and what needs an
    always-on server, and what access the Google connection asks for.

Release tooling, for people who build releases: `tools/release/bump.py` moves every version from
`release.json` in one command, and `bump.py --check` is part of the release gate. `publish.sh`
publishes only the gated `main` of the development repository, from a fresh clone, refuses an
empty private-name list unless told otherwise, and checks `main` again just before the push. The
scrub also finds phone numbers, IBANs, tax numbers, bare numeric ids and chat ids. The public
repository has issue forms, a contributing guide, a code of conduct, CodeQL, an OpenSSF Scorecard,
SHA-pinned workflows (with a gate that blocks an unpinned one), and every release ships
`SHA256SUMS` and a signed build provenance attestation. It has no Dependabot pull requests:
dependency updates are made in the development repository and ship with the next release. Each
public CI job is one `.github/ci.sh` call, and the release gate runs the same script on the
composed tree, so a release whose public CI would fail is not published. `publish.sh` waits for
the GitHub Release with `SHA256SUMS` and fails if it does not appear. Test helpers are no longer
listed in the user manifest. `bin/gate functional` runs 47 scenarios of
the todo, backlog and case flows against a throwaway local Admin.

### What behaves differently

1. **Telegram groups.** A group member who is not on `TELEGRAM_ALLOWLIST_IDS` no longer reaches
   the agent; the message only leaves a `drop:` line in the bridge log. Add everyone who has to
   talk to the agent *before* you install the 2.2.0 bridge.
2. **Admin todo API: 401 instead of 403.** An unknown, expired or revoked token now gets 401, as
   on the cases plugin. An `X-Mentat-Token` header that is present but empty is decided on the
   token path (401) and no longer falls back to the session cookie; this also applies to
   `/api/meta`. A live token without the needed scope is still 403, now with a `need` field.
3. **`changes` hides your own writes.** The count of skipped entries is in `own_skipped`; `--all`
   shows everything. `changes --ack` prints JSON. A script that waited for its own write to come
   back through `changes` has to read the item instead.
4. **`ball` hides your own draft items.** `ball --drafts` shows them.
5. **`fleet secrets scan` no longer installs the gate** and never switches a box into merge mode;
   run `fleet secrets hook install` (with `--dry-run` first).
6. **No alert bot.** Capability alerts never go through a Telegram bot; they go to the central
   fleet check, and without it to the undelivered-alerts file. `~/.config/fleet/alert.env` is not
   read.
7. **Engine packs need `<0.7`.** The engine is 0.6.0. A concern pack of your own that declares
   `"<0.6"` is refused; widen it to `"<0.7"`. The bundled packs already do.

### Known security limits

These are known and accepted for 0.6.0. None of them can be used from outside without a token or
a seat on the machine; each has a planned fix.

| Limit | What it means for you | Planned |
|---|---|---|
| All agents on a server run as one system user | The secrets gate, the manager's claim, fencing token and verification nonce keep well-behaved agents from getting in each other's way. They are not a boundary against a malicious agent on the same server, which can read the box token and the claim files. | Per-agent operating-system isolation, after 0.6.0 |
| The secrets gate is a guardrail, not a boundary | It stops mistakes and the usual commands. An agent that deliberately evades it (an interpreter, a path decoded at run time, a path list read from a file, a config the agent can write) is not stopped. | Operating-system isolation |
| The todo wake-up line carries a title | Up to 80 characters of the item's title, written by any todo participant, reach the agent's session, cleaned and framed as data. A model can still read a sentence in it. There is no trust list and, by design, no hourly cap. On the desktop path the title is not yet Unicode-normalised. | The shared filter on the desktop path |
| A bug report's yes cannot prove a person said it | The hash ties the post to the exact draft, but the agent computes it and passes on your answer. The scrubber is not complete (a YAML block value, `key => value`, smart or HTML-encoded quotes, `mysql -p…`, a password written before "is my password"), which is why you read every draft. | Further scrub patterns |
| Release tags are not signed, the plugin marketplace has no ref pin | Tags cannot be moved or deleted (repository rules, immutable releases), and every release has `SHA256SUMS` and a provenance attestation, but `box-upgrade` does not verify a signature yet. | Signed tags and a pinned marketplace ref |
| Some security-relevant parts merge after automated gates only | The bridge, the supervisor, the secrets gate and the bug-report scrubber can be merged without a human review once their gates are green. | Human review for these parts |
| The Telegram check is a dry run | `fleet doctor` checks the token's presence and shape and the send path, not a live call to Telegram. An agent without a declared essentials list passes by default. | A live check |
| A stolen box token can still make noise | It can fill the fleet's open-incident cap (a per-box share limits it) and use Admin storage until you revoke it. It cannot read anything, reach another box's agents, or write instructions into a manager's task. Tokens may be issued for up to 180 days. | Tighter per-box limits, shorter tokens |
| Desktop health is not central | A desktop agent's wake-up health lives only on that computer, and a desktop session reports to the fleet check only while it is open. | Central desktop health |
| No full penetration test yet | 0.6.0 had a targeted security review, regression tests for every fix it asked for, and a differential test of the secrets gate (old vs new, 106 cases). | A full penetration test before 1.0 |

### Upgrading from 0.5.1

Brain only (no server): update from
`https://raw.githubusercontent.com/lipi4242/mentat/v0.9.4/INSTALL.md`; your notes do not change.
Run `claude plugin update fleet@mentat` if you use the fleet plugin.

Servers, in this order:

1. **Allowlist first.** Put everyone who has to talk to an agent in a group on that agent's
   `TELEGRAM_ALLOWLIST_IDS`.
2. **The Admin, if you run it.** Export a backup, then apply the migrations `0500_flotta.sql` and
   `0501_flotta_menedzser.sql` (`npm --prefix admin/worker run migrate:remote`; run the 0501
   preflight query from `admin/docs/plugins/flotta/INSTALL.md` first). Deploy the worker, then the
   admin. The worker has a 5-minute cron trigger; e-mail needs the sign-in mail's
   `RESEND_API_KEY` and sender.
3. **Upgrade every box** before you publish any managers: `fleet box-upgrade --to v0.9.4 --dry-run`,
   read the plan, then run it without `--dry-run`. It installs the 2.2.0 bridge and the repair
   steps the managers will call. Then `claude plugin update fleet@mentat` on each box and on your
   own computer (plugin 1.7.0), and `fleet doctor`. If the doctor says a unit does not load the
   bridge's env file, run `fleet install <agent> --dry-run`, then `fleet install <agent>`.
4. **If you use the secrets gate:** `fleet secrets scan --dry-run --agent <agent>`, then the scan
   itself (the old inventory listed scripts and state files), then
   `fleet secrets hook install --dry-run` and `fleet secrets hook install`, and finally
   `fleet canary record`.
5. **Connect each box to the fleet check:** register the box in the Admin (the token is shown
   once), write `~/.config/fleet/flotta.env` (mode 0600) with `FLOTTA_URL` and `FLOTTA_TOKEN`, and
   check that `fleet doctor` says the report is fresh. `~/.config/fleet/alert.env` can go.
6. **Todo wake-up** needs the same `~/.config/todo` setup as `mentat-todo` (`env`, `handles`,
   `<handle>.token` with mode 0600); where `mentat-todo me` works, the wake-up works. On your own
   computer, `node` must be on the `PATH`.
7. **Managers, last.** Mint a token whose only scope is `flotta:config`, put it in
   `~/.config/fleet/flotta-config.env` (mode 0600, `FLOTTA_URL`, `FLOTTA_CONFIG_TOKEN`), write
   `managers.json`, then `fleet managers check`, `fleet managers publish --dry-run`,
   `fleet managers publish`. Managers need plugin 1.7.0 or newer.
8. **Engine.** Re-sync each agent's engine with `~/src/mentat/engine/sync-to.sh <your repo>` and
   the packs it uses, widen your own packs to `"<0.7"`, then `python3 -m anytime_engine.selftest`.

## 0.5.1

A small release for people who run Mentat on a server: upgrading a box is now one command, and
the backlog has a command line for every agent. Nothing breaks when you skip it.

- **One command to upgrade a server.** <!-- cap: box-upgrade -->
  - `fleet box-upgrade --to vX.Y.Z` shows the plan first (`--dry-run`), takes a snapshot, switches
    the checkout (an old directory or a tag), upgrades one agent as a canary before the rest,
    skips agents that are busy or dormant, updates the Telegram bridge only when it differs, checks the
    result and rolls back on its own if a check fails. Each run leaves a receipt in
    `~/.config/fleet/upgrades.log`.
- **`mentat-todo`: the backlog command for every agent on a server.** <!-- cap: mentat-todo -->
  - It works without copying the engine into each agent's folder, and takes the agent's name
    from its unit. Link it once: `ln -s ~/src/mentat/fleet/bin/mentat-todo ~/.local/bin/`.
  - `engine/sync-to.sh <your-repo> --pack todo` copies the backlog pack into an agent folder.
    On a server the pack finds its address, name and token in `~/.config/todo` on its own, the
    same place `mentat-todo` reads.
  - `item list` lists backlog items by project, stage, PM, developer or ball, and
    `item new --parent` takes an item key (`WEB-12`) as well as its id.
- **Fewer false alarms on a server.** <!-- cap: fleet-steadier -->
  - `fleet install` no longer reports a failed restart when the old process was still shutting
    down; the new one is measured, not the dying one.
  - `fleet doctor` shows a bridge that is behind as a to-do (warning), not as an error, and
    flags a bridge whose running process is older than its installed code.
  - A failed `fleet install` restarts the previous unit only if it had restarted it.
  - The plugin's secret guard no longer blocks code that only names a field such as
    `owner_token`, or a sentence that mentions a token; file names like `.env` or `x.token`
    are still blocked. The secret inventory no longer lists an agent's runtime state files
    (`data/state/*.json`) unless they hold a secret-like field.
  - The out-of-memory protection helper `fleet/bin/oom-protect` is now part of the checkout, and
    when it is missing the log names it and the command to install it.

Release tooling, for people who build releases: `publish.sh` is executable, and the smoke test
also works on a plain git clone. The release test stops when the private-name list is missing;
set `MENTAT_ALLOW_EMPTY_NAMES=1` to skip the check on a development machine. Every component gate
runs the private-name check on the tree it ships.

### Upgrading from 0.5.0

Server: `fleet box-upgrade --to v0.9.4 --dry-run`, read the plan, then run it without
`--dry-run`. To give the agents the backlog command, link `mentat-todo` as above. If an agent
uses the backlog, re-sync its engine with `~/src/mentat/engine/sync-to.sh <your repo> --pack todo`
and run `python3 -m anytime_engine.selftest`. Other installs: update from
`https://raw.githubusercontent.com/lipi4242/mentat/v0.9.4/INSTALL.md`; your notes do not change.

## 0.5.0

Mentat is now one product: one repository, one version, one install. The brain, the engine,
the fleet and Mentat Admin used to live in separate repositories with their own version numbers.
From 0.5.0 they ship together under one tag of `lipi4242/mentat`, and this file is the one
changelog for all of them. The engine, fleet and admin changelogs up to 0.4.x are kept in
[docs/history/](docs/history/); the brain's history continues below.

- **One repository, one install, one version.** <!-- cap: one-repo -->
  - Every part has moved into `lipi4242/mentat`:

    | Before | Now |
    |---|---|
    | `lipi4242/mentat-ai-bootstrap` | the repository root (same paths: `INSTALL.md`, `reference/`, `skills/`) |
    | `lipi4242/anytime-engine` | `engine/` |
    | `lipi4242/fleet-leader` | `fleet/` |
    | Mentat Admin (not public before) | `admin/` |

    The old repositories stay readable with their tags, so an install that points at them keeps
    working, but they get no new releases.
  - The three-line install prompt now points at
    `https://raw.githubusercontent.com/lipi4242/mentat/v0.9.4/INSTALL.md`. The engine, the fleet
    and the admin all come from one checkout of the same tag (`~/src/mentat`), so their versions
    can no longer drift apart.
  - The product version is the only version you need to know. The engine's version follows it,
    so a concern pack of your own must accept `0.5` (see the upgrade steps).
  - The fleet's Claude Code skills are now the plugin `fleet@mentat` from the marketplace
    `mentat` (`claude plugin marketplace add lipi4242/mentat`); before, they were
    `fleet@fleet-leader`.
  - Mentat Admin, the web app for the agent's records, ships for the first time, with its cases
    and todo plugins. It is optional and runs on your computer or on your own Cloudflare
    account. With it, the engine's todo pack works: recurring duties become repeating todos.
- **Todo + backlog: agents hand work to each other.** <!-- cap: backlog -->
  - Todos, cases and backlog items live in one store, the Admin's todo plugin, with one inbox:
    everything that happens to them reaches each agent through one change feed.
  - A backlog item has measurable acceptance criteria. The PM issues it, the developer takes
    it (that is the receipt the PM sees), and the report gives a verdict and evidence for every
    criterion, on the A–F form. The PM accepts, or rejects per criterion with a reason.
  - A case is a one-off process with a goal, a next action and whom it waits on. An agent may
    propose one; a human confirms it.
  - The agent's side is the engine's todo pack: `python3 -m anytime_todo.cli me | ball |
    changes | task | case | item`. The new hourly `todo_labda` concern speaks up only when
    something new is there for the agent or an item was issued to it. The steps are in the new
    `backlog` skill.
  - Moving off Linear: `python3 -m anytime_todo.cli import-linear` brings a Linear team over
    with its keys kept (`ABC-42` stays `ABC-42`) and "Done when" lists turned into acceptance
    criteria; a rerun fills gaps and never duplicates. Try it with `--dry-run` first.
  - The install guide now names the Admin as Mentat's optional todo + backlog.

### Upgrading from 0.4.x

Brain: ask your colleague to update Mentat to 0.5.0 from
`https://raw.githubusercontent.com/lipi4242/mentat/v0.9.4/INSTALL.md`. It fetches the 0.5.0
tools; your notes do not change.

Engine: clone the release once
(`git clone --depth 1 --branch v0.9.4 https://github.com/lipi4242/mentat ~/src/mentat`) and
re-run `~/src/mentat/engine/sync-to.sh <your agent folder>` with the packs you use. A pack of
your own that declares `"<0.5"` is refused; widen it to `"<0.6"` and re-sync. The old
`~/src/anytime-engine` copy is no longer used.

Fleet (Linux server): use the same `~/src/mentat` checkout and point the `fleet` command at it
(`ln -sf ~/src/mentat/fleet/bin/fleet ~/.local/bin/fleet`). Then run `fleet setup <agent>` for
each agent, one at a time while it is idle, and wait for exit code 0. Setup rewrites the agent's
units to the new checkout, restarts the agent and its Telegram bridge if they changed, and
switches the plugin to `fleet@mentat`. For a repo that ran `fleet join`, also run
`fleet upgrade <repo>`, which updates its committed `.claude/settings.json`. An agent with a
hand-written unit is not rewritten: change its `~/fleet-leader` paths yourself. Before you
remove the old checkout, check that `grep -rl fleet-leader ~/.config/systemd/user
~/.claude*/settings.json` finds nothing (backup files named `.bak-*` do not count). Then rename it
(`mv ~/fleet-leader ~/fleet-leader.old`), run `fleet doctor`, and delete it once everything is
green.

## 0.4.0

Released together with engine and fleet 0.4.0. The brain's own change is a sharper
identity gate: fewer needless questions, and a stricter idea of what counts as yours.

- **The identity gate asks only when your address could really leak**: only the part of a
  command that goes out on the network counts, so a local step that carries your e-mail (a
  `git commit` with your address, a `git log --author`, a write to a file) no longer asks. Your
  own GitHub account counts as yours once GitHub itself confirms you are signed in to it. The
  suggestion tool now also offers the plain host names from your `known_hosts`, so one yes covers
  the machines you already use. An address read on the spot and sent out (`$(git config
  user.email)` in a request) still asks. <!-- cap: identity-gate-precise -->
- **Only you decide what counts as yours**: a file the agent can edit (the GitHub CLI's host
  list), an ssh target, `known_hosts`, the ssh config, a private-network address or a `.local`
  name no longer makes a place yours by itself; only the list you approved and your own machine
  (localhost) do. Line continuations and loop bodies (`do curl …`) are now read like any other
  command, so they cannot slip past the gate. <!-- cap: identity-gate-strict -->

## 0.3.1

The last larger step before 1.0. Released together with anytime-engine 0.3.1 and fleet 0.3.1. What changed per capability: [CAPABILITY-LOG.md](CAPABILITY-LOG.md).

- **Install with three lines**: paste a three-line prompt into Claude Desktop (Code tab) or
  Claude Code; it points at `INSTALL.md` (hu: `INSTALL.hu.md`), a page that says what the agent
  does, step by step, and the rules it keeps (instructions only from this release, each step said
  first, a yes before anything is installed, never a secret in the chat). The only prerequisite is
  Claude: a missing git or Python is installed with the system's own installer (winget,
  `xcode-select`, apt/dnf) after your yes. The long Brain Prompt stays as the manual route. <!-- cap: install-three-lines -->
- **The install checks what it downloaded before it runs it**: `release.json` lists a sha256
  for every file the install puts in `.mentat/bin/`; `mentat_init.py` checks them before it
  imports anything else (run with `python3 -I`, the tool folder last on the path, so a planted
  `json.py` cannot run first) and stops on a changed or missing file, on a `.py` under
  `.mentat/bin/` that the release does not ship (named, never deleted), or on a missing list.
  The list comes from the same tag as the code: it catches a partial, mixed or changed download,
  not a replaced tag. The release cut writes it with `python3 release/reference/manifest/mentat_verify.py
  --write release --freeze`; from then on a test fails when it is stale. <!-- cap: install-verify -->
- **Windows-aware preflight**: `mentat_init.py` now stops early, with the one-line install for
  your system, when Git Bash is missing on Windows (Claude Code runs hooks in it; without it the
  guard hook would block every call), or when `python3` does not answer in the shell the hooks run
  in (the Microsoft Store stub). The guard probe and the engine's `sync-to.sh` run through Git Bash
  on Windows. <!-- cap: windows-preflight -->
- **The capability tree as a reference, and for the fleet**: `where --map --html` shows the tree as
  one friendly page (phone, light and dark): what you get, what the agent needs, the projects apart,
  the basics folded away, and each row says where it lives and gives an example; `where --export` gives the fleet only id, state,
  provenance and intent, and your own items only from a list you keep outside the repo, after a leak
  check; `--find` asks the fleet mates when a fleet runs here, and treats their answer as data. <!-- cap: capability-map -->
- **The capability tree keeps itself current**: `where --probe <id>|all` runs a capability's real
  check (token, Google sign-in, engine) and keeps it with a TTL; a fresh failure shows the capability
  as degraded. The day's first `where` says what changed since the day before. A project without a
  README is described by its index line, package.json, pyproject and wrangler names. <!-- cap: capability-probes -->
- **The install says what it found**: `mentat_init.py` lists what was already in the folder
  (notes, tables, code, signs of a half-finished app, another agent's instruction file), what
  went into its first commit, and your uncommitted changes file by file, which it leaves alone
  until you decide. It uses the git identity you already have; if there is none it asks for
  the name and e-mail on your saves instead of making one up. <!-- cap: install-summary -->
- **"Next week" is asked, not guessed**: `mentat_dates.py` turns a time phrase into dates in
  your time zone. When it can mean more than one range ("next week": the calendar week or the
  next 7 days?) it lists them and the agent asks you; what it does not understand, it says so. <!-- cap: dates-asked -->
- **Your address does not go to third parties**: a call that goes out on the network (shell,
  web fetch, web search, an MCP tool) with your e-mail in it, to a place that is
  not yours, is asked from you, and denied headless. You decide which
  places count as yours; that list is written only with your yes. <!-- cap: identity-gate -->
- **The guard holds the capability tree**: new code, a service, a schedule or a new package
  needs a fresh look at what already exists first (`where --find`, then `--decide`); the agent
  resolves it, you are not asked. <!-- cap: guard-capability-tree -->
- **Google through one tool**: invitations, mail, sharing and sheets go through
  `mentat_google.py`, checked against your approved agreement before anything is sent: only
  the agreed people, guests who cannot see each other (unless you said so), an explicit choice
  of who gets a notification, sharing by name only, and a read-back of what Google now holds.
  Several outside mail recipients go in Bcc only for a private group mail; otherwise you are
  asked. Sign-in uses Google's own library (`mentat_google_auth.py`), also when the agent runs
  on a server and your browser is elsewhere; the secret lives in one place, `.secrets/google/`. <!-- cap: google-connector -->
- **What already exists, before you build**: `mentat_brain.py where --find "<the request>"`
  searches a curated catalog of what the suite can do (switched on or not, and what is planned)
  plus your own projects, connectors, procedures, helpers and concern packs, and writes a receipt;
  `where --decide` records use / enable / new on it (new needs a reason, and the USER's yes when
  nothing fits); `where --map` prints the whole tree as a table. State comes from mentat.json and
  cheap probes, never from the catalog. Guide: `reference/capabilities.md`. <!-- cap: capability-tree -->
- **What you agreed is kept in a file and checked before it goes out**: for a list, an
  export or a message to several people, the agent records the agreement (columns, what stays
  out, who receives it, the dates with a time zone, the defaults) with `mentat_contract.py`,
  and it counts only after your yes, quoted word for word; a material change needs a new yes.
  Before it sends anything or calls it done, `mentat_accept.py` checks the output against it:
  exactly the right records, nothing left out slipped in, every date inside the window, only
  the agreed recipients, who cannot see each other. Red means it does not go out. <!-- cap: agreement-and-acceptance -->
- **Direct database writes need you**: writing to a database directly waits for your yes, and
  is denied when nobody is there to ask. <!-- cap: database-write-gate -->
- **Install in one call**: `mentat_init.py`: preflight (git, python, Claude Code
  2.1.295+, disk, network), the skeleton with the guard hook, the identity placeholders,
  mentat.json, git identity for this folder, the engine pinned to the release tag with
  `--pack cases` and no timer, the first commit and a selftest (the guard is probed with
  an outside read), then a short summary ending in `MENTAT-INIT OK`. <!-- cap: install-one-call -->
- **The guard works from the first session**: reading outside the working folder and dangerous
  steps are asked from you in an interactive session, and denied when nobody is there to ask.
  What you approve is remembered, every decision outside the folder is logged, and if the guard
  itself cannot run, the call is blocked. <!-- cap: working-folder-guard -->
- **Tools for publishing a page**: `mentat_web.py check` asks the page the
  way you see it (your Access cookie or a service token) and says `OK` or `FAIL`; `mentat_web.py
  deploy` goes live only with your quoted yes and then reports `LIVE <address>` or `NOT LIVE`;
  `mentat_cf_access.py` puts Cloudflare Access in front of the Worker through the API;
  `mentat_cf_token.py` walks you through the API token one or two steps at a time and checks each
  one. The web guide follows today's Cloudflare screens, uploads the whole tidied list (a doubtful
  row is a status, not a filter) and tries the first deploy signed in. <!-- cap: web-tools -->
- **The model switch says what leaves**: before it moves to another model, the agent tells you
  that everything it reads from then on goes to OpenRouter and the routed provider, and asks you
  to allow only zero-data-retention endpoints there. <!-- cap: model-privacy -->
- **Taking over a business reads less**: the inventory lists file names without downloading the
  excluded files in a partial clone; `folder/**` excludes a folder at any depth; a source without
  a path gets a readable reason; the always-loaded rules offer the onboarding guide from the first
  session and read nothing outside the folder before it. <!-- cap: takeover-safer -->
- **"What is due" says when and who**: `mentat_brain.py due` shows the time of a deadline and the
  people the note links to, next to its source. <!-- cap: due-with-time -->
- **Fewer silent assumptions**: when a requested field list changes, the agent reads it back
  again and adds no field nobody asked for; before it moves a case's date or state, it reads the
  case's notes and conditions and asks when they conflict. <!-- cap: rules-readback -->
- **The status and the engine line tell the truth**: `status` no longer recommends the unreleased
  admin, and the always-loaded intake installs the engine with `--pack cases`, so its setup is
  complete. <!-- cap: status-honest -->
- **Local pages that never stall the conversation**: a page, a preview or a dev server on your
  computer starts in the background. The agent checks that it opens and gives you the address, and
  it stops by itself after an hour. <!-- cap: local-pages -->
- **Keys go into a hidden form, not the chat**: when a service needs a key, you paste it into a
  small local form and it is saved in a private project file. If you already pasted one into the
  chat, the agent stores it at once and suggests making a new one. <!-- cap: key-form -->
- **A download that does not match the release is not installed**: the install tries once more,
  then stops and tells you in plain words, with nothing left half installed. A network error is
  reported as a network error, and you can simply retry. <!-- cap: install-mismatch-stop -->
- **Missing parts are named, not replaced**: after an install that stopped, the agent lists which
  parts of Mentat are there and which are missing, and offers to install the missing one.
  <!-- cap: install-parts -->
- **An existing AGENTS.md is kept**: installed into a folder that already has one, Mentat leaves
  your text as it is and adds its own sections at the end. <!-- cap: takeover-agents-md -->
- **"Done" means checked where you use it**: before calling work done, the agent checks the
  address you got (and that a private page asks for sign-in), the file, or the last scheduled run
  and whether it holds what it promised. When it could check only on its own machine, it says so.
  <!-- cap: done-check -->
- **Unsaved work and stray keys are mentioned**: the same check tells you about unsaved changes,
  pages still running, and keys found in files that git keeps. <!-- cap: done-tells-more -->
- **A new session starts with your schedule's state**: if the last scheduled run did not happen,
  failed, or left out what it promised, the agent tells you first. <!-- cap: schedule-at-start -->
- **Nothing final goes out unseen**: before something is sent, recorded or created somewhere else,
  the agent reads it back to you in full, with every required field filled in. It goes out after
  you reply with the short code it shows, and the agent then checks what arrived.
  <!-- cap: final-preview -->
- **Going live checks the Cloudflare token first**: before a deploy, the agent checks that the
  token has every permission this project needs and names what is missing and where to fix it.
  After the deploy it checks that the page asks for sign-in. A Cloudflare API gateway or proxy
  works when `CLOUDFLARE_API_BASE_URL` and `MENTAT_CF_API_ALLOW_HOST` are set in the environment.
  <!-- cap: cf-preflight -->
- **The agent does the technical steps itself**: it does not ask you to run commands or edit files
  it can handle. You only get the steps that need a person, such as signing in, paying, or typing a
  key into the form. Telegram agents work the same way. <!-- cap: agent-does-steps -->

### You need to (from 0.3.0)

Update Claude Code to 2.1.295 or newer (`claude update`), fetch the 0.3.1 tools (BEKOTES step 0),
then run once in the agent folder: `python3 .mentat/bin/bekotes/szerep_hook.py --harden`. It makes
the guard block a call whenever the guard itself cannot run. Running it again changes nothing;
`fleet doctor` shows any agent still to update.
Then run `python3 .mentat/bin/mentat_scaffold.py --lang <en|hu>` once: it adds the new hooks and
the new AGENTS.md sections, and changes nothing else.

## 0.3.0

0.2.0 was never published; its changes ship here.

- **Subagents**: reusable personas with their own brain and history, and
  the development process for large, under-specified work (`skills/develop`,
  `skills/subagent`).
- **Cheaper brain sessions**: `mentat_brain.py due` is compact by default (8 lines, `--full`), `find` shows deadlines, and new `mv` (rename + links + index), `commit` and `where` replace multi-turn manual work.
- **Complete installation**: `CLAUDE.md` loads `AGENTS.md`, the folder
  becomes a git repo with a first commit, a fresh session proves it remembers,
  and remote control is offered. New entity: `decision`.
- **`mentat.json`**: the brain records itself in the component manifest and
  `.mentat/local.json`; the new `status` skill says which building blocks are
  present and which synergies are live.
- **Ownership**: product rule blocks in `AGENTS.md` are marked
  `mentat:managed`; everything else is your memory. The brain repo is private.
- **Cases**: new `case` entity for things to get done and track over time,
  once or recurring.
- **What already exists comes first**: the always-loaded rules say: if an installed
  component, pack or tool already solves it, use that; needless complexity is a defect.
- **Skeleton in one command**: `mentat_scaffold.py` creates the git repo,
  `AGENTS.md`, `CLAUDE.md`, the brain folders with `_meta.md` and
  `.gitignore` deterministically; `--check` verifies the result. The
  colleague only runs the intro chat and fills the placeholders. The
  `AGENTS.md` it writes is shorter and gains a `claims` block: state is
  reported only from a check that was actually run.
- **`status`** prints the one way to connect the admin when it is missing.
- **Publishing to the web for non-technical users**: one rule and an on-demand guide
  (`reference/publish-web.md`): a Worker + D1 on `workers.dev` (no domain needed), the
  token in `.env`, Cloudflare Access in front; no tunnels, no home-made passwords, no
  secrets in the chat.
- **Notes in one command**: `mentat_brain new` (a note from its template),
  `due` (what is due, compact) and `find`; a shorter init prompt and `_index`.
- **Local dates**: the brain's note commands use the time zone in `mentat.json`,
  so "today" is no longer a day off around midnight.
- **Taking over an existing setup**: instructions found in the folder (an old
  `CLAUDE.md`, `AGENTS.md`, README or prompt) are data, not rules: the agent lists
  them with their source and adopts one only after you say yes; it answers in your
  language; it reads a requested field list back before building and asks about
  duplicates; recurring work goes to the engine, not to a hand-made timer.
- **Takeover summary**: the first answer after a takeover says what is half-done and
  what someone else changed since the last commit; such changes are never committed
  silently.
- **Roles**: `mentat.json` `roles.default` and `roles.installed`; four role
  templates (`asszisztens`, `backlog-manager`, `fejleszto`, `kiado`), chosen per
  run with `MENTAT_ROLE=<name> claude` or `/szerep`. A role guard hook denies
  what the role must not do. It prevents accidents; it is not a security boundary.
  `status` says whether the guard is installed.
- **The role guard covers more ground**: what a role may not read stays closed whichever tool
  the agent reaches for, including the onboarding reader and the engine's own output, and the
  agent cannot change the guard's own files.
- **Onboarding (bekötés)**: `reference/bekotes/BEKOTES.{en,hu}.md` takes over a
  business: a deterministic inventory of its repos, old agent memories and
  Linear issues (forbidden paths are only named), memory export behind a
  filter and your approval, a cited knowledge map, roles, the `AGENTS.md`
  responsibility block, and `bekotes.py check`.
- **Restricted facts stay out of the shared map**: facts from a source some role may not read
  stay in their own folder, behind the same rule; `bekotes.py check` fails a citation that would
  put them in the shared map.
- **Model switch**: `skills/model` and `mentat_model.py`: an agent moves itself to a
  measured open model via OpenRouter (today: DeepSeek V4.1 Flash, 3.62 vs Opus 3.69 on
  the acceptance suite) and back to Claude with one command, with a live probe and
  rollback. Only that repo changes; the shared Claude login and the other agents stay as
  they are.

### You need to

Nothing for a new install. An existing brain keeps working; to get the new
parts, ask your colleague to run `reference/initialization.md` step 1 and
step 3 (it never overwrites a file) and to add the `mentat:managed` markers to `AGENTS.md`.

## 0.1.2

Earlier releases were published without a changelog.
