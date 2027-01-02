# Capability log

Generated from `capability-log.json` - do not edit by hand.

## 0.9.4 (2027-01-02)

### Memory and knowledge

- A cloned repo brings no orders. Its `CLAUDE.md`, `AGENTS.md`, `.claude/` and `.mcp.json` are left out, unless you set `utasitasok: true` on that source. (Improved: `takeover`)

### Proactivity and scheduling

- A background schedule on Windows. The engine installs on Windows and runs every hour while you are signed in, without a window and without administrator rights. Tried on a Windows Server machine, not yet on Windows 11 at home. (Extended: `engine.schedule`)
- A stranger's text arrives as data. Titles, file names and commit subjects from a connected source arrive cleaned and marked. With a trusted list set, an assistant does not see the text of a todo written by somebody off the list, in the wake-up line either. (Improved: `engine.todo`, `engine.core`)
- A token goes only where it was set for. The todo and cases tools do not follow a redirect with the token, and send nothing over plain http to a public address. (Improved: `engine.todo`)
- An archived list is silent. Assistants no longer get reminders about what is under an archived list. Reopen it and everything comes back. (Improved: `engine.todo`)
- A session start does not repeat a scheduled round. On Linux both could hand out the same work at the same moment. (Improved: `engine.schedule`)

### Safety and control

- The session start names what is new and runs by itself. A new or changed command, helper agent, skill, hook or MCP server is named at the next start. What the assistant cannot account for, it does not use, and tells you about. (New: `guard`)
- The guards see every way to run a command. A command stopped in one tool could pass through another one (Monitor, PowerShell). Now every tool that runs a command is judged the same way, and a path is measured where it ends up. (Improved: `guard`)
- Only your answer counts as your yes. The guard records consent only for the very call you were asked about. Starting another Claude with the protection off asks you first. (Improved: `guard`)
- The secret guard knows more ways to read a key. It recognises a key file in the other forms a command can name it, more sign-in files, and the programs that print their own token. It stops fewer files that only look like a key. (Improved: `guard`)
- Your address does not go to somebody else's repo. The identity gate treated every GitHub repo and Google bucket as yours. Now it asks before your e-mail address is written into another owner's, also when the real target is hidden behind a proxy or a header. (Improved: `guard`)
- An assistant without its tools repairs itself. After a `git pull` onto a second computer the guard was there, its tools were not, and the assistant stopped. Now it knows the two steps. A stopped upgrade also says how to go on, and that nothing has to be undone. (Improved: `guard`)

### Operation and flexibility

- A model picker that takes you through it. Ask the assistant to switch model and it shows what runs now, where you are signed in, and the models with their measured result and current price. It opens the provider's own sign-in page, so no key passes through the assistant. If the new model does not answer, the old one comes back. (Extended: `mentat.model`)
- `model-mentat` and `status-mentat`. Claude Code has its own `/model` and `/status`, and they hid ours. The two skills have new names; the upgrade removes the old folders, unless you changed them. (Improved: `mentat.model`, `mentat.status`)
- It says when its memory has no copy. At setup the assistant offers a private copy of its memory outside this computer. Until there is one, its status says so. (New: `mentat.status`)
- A stranger's text arrives as data. Titles, file names and commit subjects from a connected source arrive cleaned and marked. With a trusted list set, an assistant does not see the text of a todo written by somebody off the list, in the wake-up line either. (Improved: `fleet`)
- The Telegram bridge says who a text comes from. Forwarded text is marked, and a forwarded "yes" decides nothing. A name cannot imitate another sender. A stranger's name and text are not kept. The approval question says that the command itself is not shown. (Improved: `fleet`)
- A token goes only where it was set for. The todo and cases tools do not follow a redirect with the token, and send nothing over plain http to a public address. (Improved: `fleet`)
- A server upgrade checks who built the release. It compares the release's signed record before it switches, and stops when that does not match. It needs a signed-in `gh` on the server; without one it says that it could not check. (New: `fleet`)
- An agent starts with its own keys only. Agents on one server also got the keys of the one that started first. Under one account they can still read each other's files. (Improved: `fleet`)
- Mentat Admin: closed pages, limits, safer restore. Other sites cannot frame the pages or run scripts in them. One call carries at most 1 MB, an import 10 MB. A backup that does not fit is refused before anything is written. (Improved: `admin`)
- An archived list is silent. Assistants no longer get reminders about what is under an archived list. Reopen it and everything comes back. (Improved: `admin`)
- An assistant without its tools repairs itself. After a `git pull` onto a second computer the guard was there, its tools were not, and the assistant stopped. Now it knows the two steps. A stopped upgrade also says how to go on, and that nothing has to be undone. (Improved: `mentat.init`)
- A server does what follows its round. The five-minute check skipped its last steps: finishing agents that were busy during an upgrade, and the alert about a missed release. A new agent also no longer stops at Claude Code's first-start question. (Improved: `fleet`)

## 0.9.3 (2026-12-28)

### Safety and control

- After an upgrade the assistant asks for less. Once a part of a folder is open, it no longer suggests asking for all of it, never asks for a place that is not on this computer, and the guard lets it fetch the list of what is new. (Improved: `guard`)

### Operation and flexibility

- A short check no longer takes the agent's place. The upgrade's memory check on a server was recorded as the agent's own conversation, and the next restart continued it. Now only the agent's own session is recorded. (Improved: `fleet`)
- No false "your message did not reach me". Before the Telegram bridge sends a message again or reports it lost, it also looks for it in the agent's other conversations. (Improved: `fleet`)
- Joining the fleet gives no second schedule. An agent whose own session keeps its schedule got an hourly timer next to it, so its rounds ran twice. Now its own schedule stays the only one. (Improved: `fleet`)
- The version history has dates. Every published version read "not released yet" in the capability log. (Improved: `mentat.status`)

## 0.9.2 (2026-12-28)

### Memory and knowledge

- An assistant that already has a job is not renamed. The upgrade no longer calls every assistant from before 0.5 a personal assistant. It keeps the job its own text describes until you give it a role. (Improved: `takeover`)

### Safety and control

- The plan shows what the guard would stop, before your yes. It also names the notes Claude Code keeps outside the assistant's folder, so they can be copied first, and stops when the assistant would lose its Telegram bridge. (Extended: `guard`)
- Both guards raise fewer false alarms. Replaying four agents' recent steps, the secret guard stopped 245 instead of 304, and nothing it used to let through. The role guard no longer takes a note followed by a Mentat tool for an attempt to rewrite itself. (Improved: `guard`)

### Operation and flexibility

- The secret guard closes the login files of other tools. The saved logins of gh, npm, docker, wrangler, rclone, PyPI and netrc can no longer be read, copied or searched. A project's own .npmrc stays open. (Improved: `fleet`)
- Mentat Admin: four known vulnerabilities closed. They were in react-router, now 7.18. The pages and their addresses did not change. (Improved: `admin`)

## 0.9.1 (2026-12-24)

### Safety and control

- The guard raises fewer false alarms. The session's own scratch folder is open. Text inside a heredoc (a letter, a note, a commit message) is not read as commands, while a script still is. A comment no longer hides the lines after it, plain shell variables are followed, and curl -G or -X GET counts as a lookup. (Improved: `guard`)
- One question opens a folder for good. An assistant that needs a place outside its own folder asks you once, with a four-digit code. Only your own reply with the code opens it, for reading unless the question said writing, and it can be closed again. (Extended: `guard`)
- The upgrade shows what the guard would stop. After an upgrade the assistant replays its own recent steps against the guard, without running or writing anything, and asks for the places its work needs in one message. (Extended: `guard`)

### Operation and flexibility

- One notes folder, and server assistants get the whole upgrade. An assistant from before 0.5 keeps the notes folder it has, instead of a second, empty one. An assistant on a server gets its brain and the news too, after fleet box-upgrade. (Improved: `mentat.status`)
- Home through Cloudflare: the key needs one more permission. The guide and the error message now also list Zone (Read). (Improved: `home`)

## 0.9.0 (2026-12-24)

### Proactivity and scheduling

- The todo commands work on Windows. On Windows every todo command used to refuse its key file, and an accented letter could crash it. Mac and Linux behave as before. Windows still has no background schedule. (Improved: `engine.todo`)

### Work and projects

- Several assistants can share one project. Claude Code, Codex, Pi and OpenCode sessions on one machine and repository reserve tasks and paths, ask each other questions, review an exact commit and hand tasks over. A lost session's task moves only on the owner's word. The board is an agreement, not a lock, and another session's approval is never permission to merge or release. (New: `board`)

### Safety and control

- Three more AI programs: Codex, Pi and OpenCode. Home shows the open sessions of Codex, Pi and OpenCode and whether they are signed in, and all three can join the shared board. One command puts the secret and identity gates into Pi and OpenCode, and --check says whether they are on; Codex does not get the gates yet, and they do not run on Windows yet. If the gates do not load, OpenCode shows an error and goes on without them; Pi does not start. Memory, roles, Telegram and the fleet still run in Claude Code. (New: `guard.harness`)
- A broken role guard no longer locks the agent out. When the guard cannot tell the role, the agent can still read inside its own folder and send messages. When the guard's own files are missing, only the documented download line passes. fleet doctor shows the fault with its repair. (Improved: `guard`)
- Fewer stalls on commands that only need rewriting. cd followed by a write, and rm with an unchecked variable in the path, are refused at once with the exact rewrite, so the agent goes on by itself. The secret gate has fewer false refusals and says what to do instead. (Improved: `guard`)

### Operation and flexibility

- Home: see who is working on what. A page on your own computer shows the work packages with their agents, every agent, the machines and the backlog, each with a page of its own. It answers on this computer only; Tailscale or Cloudflare can open it to its owner, without the accounts page. It writes only what the owner does there, and what a program does not report is shown as unknown. (New: `home`)
- An upgrade tells you what is new, and what you could switch on. After an upgrade the agent says what changed since the version you had: what you will notice, and what helps it in the background. Then it offers the optional parts that fit your computer, such as Home, and asks where Home should open: on this computer only, also through Tailscale or Cloudflare, or not at all. A no is remembered. (Extended: `mentat.status`)
- An upgrade stops before it breaks your own pack. If a concern pack of your own does not accept the new engine, the upgrade changes nothing, names the file and says what to write there. It also writes a role file that mentat.json lists but the folder lacks, and never overwrites one. (Improved: `mentat.status`)
- Telegram: friendlier permission requests, and no silently cut message. A permission request says in plain words what is asked and has two buttons, and a reply can no longer reach a later request. A message Telegram cut is marked and the rest is asked for. delivery.mjs --events lists messages and reactions without their text. (Improved: `fleet`)
- Fleet alerts say what to do, and fewer arrive. Alerts are in plain words and end with one sentence to type; restarts and prompt changes that need nothing go to the log only. fleet doctor goes red when a running agent holds secret-looking variables that are not its own, and prints names, never values. (Improved: `fleet`)

## 0.8.3 (2026-12-16)

### Memory and knowledge

- The Linear import is optional and legacy. The fleet keeps its own work in the todo list; the docs and examples no longer suggest Linear or TickTick, and the takeover treats a Linear export as an optional source. The import still works for someone moving off Linear. (Improved: `takeover`)

### Proactivity and scheduling

- The tick tells the agent what on its list needs it. Changes by others, reviews and woken snoozes come on the next tick; overdue, stale and finished-container rows once a day (from 07:00 by default), at most five decisions and three containers, the most overdue first; drafts left lying once a week, and in quiet hours only reviews. todo ball --brief shows the same view; a row from someone not on the trusted list arrives without title or list, and a crashed run shows the rows again. (Extended: `engine.todo`)
- Closing, snoozing and acknowledging are real verbs. task close ends a task, a repeating one too, with a reason and evidence; task snooze moves it to a day with a reason; ack --batch acknowledges a run of alike events; item list and item receipt follow backlog items and their pull requests. A repeated close, snooze or batch ack writes nothing twice. Every verb and the mentat-todo wrapper exit 0, 1, 2 or 3 by one rule, 3 meaning try again later (unreachable, not configured, too old, 401, 408, 425, 429 or 5xx); every verb's --help shows the codes and every verb takes --json. tick --mark with an unknown name records it but exits 1 with close matches instead of saying marked done. (Extended: `engine.todo`)
- A task can point at the outside world and be closed from it. task ref links a task to a case, mail, calendar event, pull request, URL, brain note or source record; find-ref finds the tasks behind a link; close-ref closes every open, non-repeating todo with that link on the server in one call, and leaves a task with a deadline open unless asked. (Extended: `engine.todo`)
- Engine fixes. Runtime plan, summary and receipt files are readable only by their owner, a case's brain link cannot make the command line read outside the repository, find-chat --save keeps only an allowlisted chat, a future timestamp no longer stretches the 24-hour hold, and status warns when the todo is configured but its pack is not loaded. (Improved: `engine.core`, `engine.cases`)

### Work and projects

- The backlog skill sets the rules for commitments. Every commitment becomes a todo when it is made, finished work is closed in the same turn with evidence, a comment addressed to the agent is answered or acknowledged, and a task's comments are the channel between agents. The verb reference and the acceptance-criteria form are installed beside the skill. (Improved: `backlog`)

### Operation and flexibility

- The task list answers more on its own. GET /tasks filters by archived, age, changes since a point in the feed, due date and link, and each row carries its next due date, its list, its last event and how many children are still open; progress counts only the children the caller can see, and a task's detail lists only the children, parent and dependencies the caller can read. Importer-owned items inherit their project's PM, the feed names who acted, and an item can be found by its pull request. (Extended: `admin`)
- A task you cannot read stays invisible, everywhere. A write naming a task the caller cannot read answers 404, exactly like a missing task, before any revision check; an unreadable parent is blanked in every answer and the change feed, and naming it as a parent answers like a missing one. Each task and item names who last wrote its text, and with a trusted list a row someone off the list created or rewrote is withheld in every todo command's output, not only in the tick; the agent leaves it to its owner. close-ref works in pages of 50, brain links must be .md paths inside the repository, and close evidence is one kind:value token. (Improved: `admin`)
- An existing todo list can be tidied, by plan. scripts/todo-tidy.mjs in the admin worker plans the clean-up: list-header prefixes, duplicate lists and leaves, brain: lines in descriptions as brain links, and a project's PM only when asked; long-overdue repeats and open tasks under closed parents are only reported. A person applies the plan after an automatic backup. (Extended: `admin`)
- Fleet hardening. A unit name or environment value cannot inject a line or path into a systemd unit, a slow pattern in the essentials check is linear again, the capability and agent probes no longer run git status, and box-upgrade leaves another tool's maintenance lock alone and its summary names every skipped agent, why, and how it gets finished. fleet commands and options have help text (login, secrets, plugin and incident follow). In the admin's fleet view the todo mirror writes an event only on a real change, and the stale-result audit counts each operation once, checks its id and is capped per hour. (Improved: `fleet`, `admin`)

## 0.8.2 (2026-12-14)

### Proactivity and scheduling

- A server-wide trusted list for the todo plugin. ~/.config/todo/trusted sets who may give each agent work; fleet todo-trust check shows the lists and tests screening, set writes them with a dry run and a receipt. (Extended: `engine.todo`)

### Safety and control

- The release ships its provenance and a signed SBOM. Each release carries its SLSA provenance as .intoto.jsonl next to the Sigstore bundle, and an SPDX SBOM of every dependency. (Improved: `contract`)

### Operation and flexibility

- An expiring Claude login is reported ahead, once per server. Each reconcile round gives every account one verdict from the login's own lifetime; one message per account 3 days ahead, and the launcher drops an inherited token so fleet login takes effect. (Improved: `fleet`)
- A skipped upgrade finishes on its own, and a server left behind is reported. The reconcile finishes agents the box-upgrade skipped, one per round; a server behind for 24 hours sends one message every 3 days; a failed later health check restores the previous unit once. (Improved: `fleet`)
- The admin refuses cross-site writes and limits sign-ins per client. Cookie-authenticated writes must come from an allowed origin and carry JSON; the sign-in limit counts the real client behind the Pages proxy. (Improved: `admin`)
- The prompt-change watcher ignores Claude Code's hidden skill folders. Files under skills/.trash/ and other dot-folders after a plugin update are not a prompt change; doctor's false pane-guard alarm on Claude Code 2.1.340 is gone. (Improved: `fleet`)
- Several agents can live in one fleet repository. fleet new-agent --in-repo creates an agent in a subfolder checked out sparsely on the server; map check catches hand edits of the root block and audit reports worktrees inside agent folders. (Extended: `fleet`)
- Safer writes and smaller fixes. Locked re-reading writes to ~/.claude.json, a 300-second command timeout, a kept local fleet.md, a reversible fleet drill, a real /mentat help, a stronger bug-report redactor and a clear Linear 401 message. (Improved: `fleet`)

## 0.8.1 (2026-12-09)

### Operation and flexibility

- The prompt-change watcher no longer floods Telegram. Claude Code's skill-sync bookkeeping files no longer count as a prompt change, and a report-only change is one message per server, not one per agent and per flip; it repeats after 7 days. (Improved: `fleet`)

## 0.8.0 (2026-12-08)

### Work and projects

- A live plan page for a large, important task. The terv skill decides delegate or focus; for a focus task it keeps a plan artifact with acceptance criteria as a tree, phases and steps, a review and a decision log, mirrored to plan.json; what you change on the page, the agent sees. (New: `terv`)

### Operation and flexibility

- Optionally send a fix you made to Mentat back. Off unless you say yes; when the agent fixes a file Mentat shipped, it offers a bug report or a fix pull request from your GitHub account, scrubbed, after a plain yes each time, at most 2 a day. (Extended: `mentat.status`)
- A server's secrets inventory cannot be guessed back, and no secret write follows a link. The inventory stores an HMAC-SHA256 with the box's salt (schema 2, old rows recomputed on save, an unsafe salt stops the scan); every secret, receipt, approval and token write goes folder by folder without following symlinks. (Improved: `fleet`)
- A new release agent is asked how often to check its queue. new-agent asks for one of three tick-gate presets (regular, moderate, morning and evening); an empty check runs no model. (Improved: `fleet`)
- A guest can talk to the agent in one named Telegram group. TELEGRAM_GUEST_GROUPS (bridge 2.4.0): a person not on the allowlist talks to the agent only in the group assigned to them, never by DM; their lines carry (guest); in that group every message reaches the agent without an @-mention. (Improved: `fleet`)

## 0.7.0 (2026-11-26)

### Memory and knowledge

- Your own entity types. A type is one file in the brain (fields, folder, template); type add/adopt/edit, new <type>, find --type, due and check know them; type suggest, collect, rename, merge and split let types grow with the brain. (New: `brain.types`)
- The agent knows who it is: a self-image at the top of AGENTS.md. A generated self-image block (name, roles, the self-image file) leads AGENTS.md and your text stays below it; a release replaces only role self-images you never changed. (Improved: `takeover`)

### Proactivity and scheduling

- Scheduled runs on your Mac, and a catch-up when a session starts. setup --install adds an hourly LaunchAgent on macOS; without a schedule each new session runs one tick --once; tick --render prints the actions' prompts. (Extended: `engine.schedule`)
- A planned action that nobody runs is no longer silent. A pack can name its own executor; an action nobody takes is counted as unhandled in last-tick.json and anytime_engine last, and the tick exits 3. (Improved: `engine.last`, `engine.core`)
- Untrusted text reaches the agent as data, or not at all. Shared-store text is cleaned, capped and framed as data; with a trust list, todos and cases created or rewritten by others arrive only as notices; new installs seed the list. (Improved: `engine.todo`, `engine.cases`)

### Work and projects

- The brain's skills are installed in your project. The six skills install once as native Claude Code skills in .claude/skills, checked against the release hashes; a skill you edited is kept. (Improved: `develop`)
- Todo store: an agent writes and reads only what it takes part in. Object-level write rules, no PM-and-developer on one item, involvement-based reads with 404 for the rest, and the changes feed is your own. (Improved: `backlog`)

### Safety and control

- Six standard roles, a consultant template, and roles of your own. Assistant, developer, consultant, product manager, release agent and fleet manager, in one role map; roles --install refuses a role without a file or template; a fresh install brings the role tools. (Extended: `roles`)
- The agent knows who it is: a self-image at the top of AGENTS.md. A generated self-image block (name, roles, the self-image file) leads AGENTS.md and your text stays below it; a release replaces only role self-images you never changed. (Improved: `roles`)
- Mentat installs and runs on Windows. UTF-8 and LF everywhere, Git Bash found next to git.exe, Windows paths in the guard's boundary, and tzdata added by the install and the upgrade. (Improved: `guard`)
- Your own account address is never written into a command. The brain's rules read the owner's address from configuration or the environment, so a headless agent is not stopped by a privacy check. (Improved: `guard`)

### Operation and flexibility

- Upgrade from any earlier version with one prompt. UPGRADE.md: plan first, backup branch, your files and changed role self-image kept, brains from before 0.5 included; UPGRADE-ALL.md upgrades a fleet one agent at a time, canary first; INSTALL.md is now FIRST-INSTALL.md. (Extended: `mentat.init`; Improved: `fleet`)
- /mentat help, a status line and /whoami. A hand-written, versioned help with /mentat status and /mentat todo; a status line with name, roles, model and context; Telegram /help answers with the same text. (Extended: `mentat.status`)
- The brain's skills are installed in your project. The six skills install once as native Claude Code skills in .claude/skills, checked against the release hashes; a skill you edited is kept. (Improved: `mentat.init`)
- Mentat installs and runs on Windows. UTF-8 and LF everywhere, Git Bash found next to git.exe, Windows paths in the guard's boundary, and tzdata added by the install and the upgrade. (Improved: `mentat.init`)
- Todo store: an agent writes and reads only what it takes part in. Object-level write rules, no PM-and-developer on one item, involvement-based reads with 404 for the rest, and the changes feed is your own. (Improved: `admin`)
- The admin's e-mail sign-in code cannot be guessed from many addresses. Ten wrong codes lock an address for 15 minutes across IPs and codes; unknown addresses get the wrong-code answer; agent tokens no longer see e-mail addresses. (Improved: `admin`)
- The local admin on a Mac runs as a service; connecting is one command. connect --local installs a LaunchAgent on macOS; connect --plugins swaps the token when the scopes change and binds the todo handle in mentat.json. (Improved: `admin`)
- Fleet map: one file says who is who in a fleet. fleet-map.json with validate, show, render, check, audit and move-check; a fleet-place block in each AGENTS.md; the map-karbantartas skill for the fleet manager. (Extended: `fleet`)
- Fleet files reach an agent's repository as a pull request. fleet upgrade --pr delivers the fleet-place block, --rules the rules file; doctor and status name stale rules; box-upgrade lists them and can open the pull requests. (Improved: `fleet`)
- Fewer missed alerts and skipped repair rounds on a server. A second quarantine and a lasting budget exhaustion alert again; the full repair round waits for the lock and skipped rounds are reported. (Improved: `fleet`)
- A waiting permission dialog is reported and answered from Telegram. doctor and the fleet report turn red and name the reason; the bridge alerts once with the options and accepts /igen or /nem from an allowed sender while the dialog is still there. (Improved: `fleet`)
- An agent whose prompt changed is restarted with its conversation. When released prompt files change, the repair round restarts the idle agent with --resume, rate-limited and logged; fleet request-restart asks for it, and an agent never restarts itself. (Extended: `fleet`)
- An agent's unit can load extra environment files. The optional extra_env_files registry field lists files the agent's session sources after its own, guarded and validated; the bridge does not get them. (Improved: `fleet`)
- A secret value is handed over without entering a chat. fleet secrets put reads the value only from stdin, with an itemised single-use approval, writes it 0600 and atomically, and keeps it out of output and receipts. (Extended: `fleet`)

## 0.6.1 (2026-11-09)

### Proactivity and scheduling

- The todo command line says what is late and how to acknowledge. ball marks overdue rows and lists them first; changes returns ack_command and ack_when. (Improved: `engine.todo`)

### Operation and flexibility

- The secrets gate stops fewer ordinary commands. ps -eo and the bridge's log files pass; ps -E and an environ column are blocked; a refused transcript read names where to look instead. (Improved: `fleet`)
- Admin app without known critical or high vulnerabilities. better-auth 1.7.18, Vite 8, Vitest 4 and wrangler 4.158: npm audit reports no critical and no high issue in either admin package. (Improved: `admin`)

## 0.6.0 (2026-11-09)

### Proactivity and scheduling

- A handed-over todo reaches the agent within a minute. The Telegram bridge polls the todo store every 20 seconds and writes one line into the session when the ball is with the agent; mentat-todo ack is the receipt; the same code runs as a session hook on your own computer. (Extended: `engine.todo`)
- The todo command line fills the gaps. task show/list, project list, repeating tasks, backlog keys everywhere; changes and ball no longer show your own writes and drafts; mentat-todo works without a server unit. (Improved: `engine.todo`)

### Work and projects

- A handed-over todo reaches the agent within a minute. The Telegram bridge polls the todo store every 20 seconds and writes one line into the session when the ball is with the agent; mentat-todo ack is the receipt; the same code runs as a session hook on your own computer. (Improved: `backlog`)

### Operation and flexibility

- Central fleet check. Every box reports its agents' capability probe to the Admin's flotta plugin; a red check opens an incident, a silent box a dead-man incident, and the owner gets an e-mail when nobody fixes it. (Extended: `admin`, `fleet`)
- Fleet managers repair fallen agents. Ranked manager agents get a task for each incident, claim it for 30 minutes, repair only through five fixed repair steps, and close it only on a fresh green check; the next manager takes over when one does not answer. (Extended: `fleet`)
- Ask your agent to file a bug report. The agent drafts a scrubbed issue with every part's version, shows it word for word, and posts it with your own gh only after a plain yes to that exact draft. (Extended: `mentat.status`)
- Telegram groups: the sender counts. Only an allowlisted sender reaches the agent from its group; one filter removes invisible characters from everything that reaches the session. (Improved: `fleet`)
- The secrets gate blocks less of your work, more of others'. The agent's own project memory is writable; transcripts and other projects' memory are a secret store; cd and run-time paths are followed; the scan no longer installs the gate. (Improved: `fleet`)
- fleet doctor measures what agents actually do. doctor and every postcheck run the essentials (send dry run, todo, state files, git); user-level settings change through one canary; the box row shows the release lag. (Improved: `fleet`)
- Installs on the Python your Mac already has. Python 3.9 or newer is the one minimum in the install check, the engine and the guides; the install guide links the engine and the fleet at the release tag. (Improved: `mentat.init`)

## 0.5.1 (2026-11-07)

### Proactivity and scheduling

- mentat-todo: the backlog command for every agent on a server. Every agent on a server gets the backlog command without a copy of the engine; the agent's name comes from its unit. (Extended: `engine.todo`)

### Operation and flexibility

- One command to upgrade a server. fleet box-upgrade --to vX.Y.Z plans, snapshots, upgrades a canary agent first, skips busy agents, checks the result and rolls back on its own. (Extended: `fleet`)
- Fewer false alarms on a server. Install no longer fails falsely on restart, a bridge that is behind is a to-do instead of an error, and the out-of-memory helper ships in the repository. (Improved: `fleet`)

## 0.5.0 (2026-11-07)

### Proactivity and scheduling

- Todo + backlog: agents hand work to each other. Todos, cases and backlog items live in one store in the Admin. A PM agent issues an item with measurable acceptance criteria, the developer takes it and reports with evidence for every criterion, and the PM accepts or rejects per criterion. Every agent sees whose ball each item is. (Extended: `engine.todo`)

### Work and projects

- Todo + backlog: agents hand work to each other. Todos, cases and backlog items live in one store in the Admin. A PM agent issues an item with measurable acceptance criteria, the developer takes it and reports with evidence for every criterion, and the PM accepts or rejects per criterion. Every agent sees whose ball each item is. (New: `backlog`)

### Operation and flexibility

- One repository, one install. The brain, the engine, the fleet and the admin now live in one repository. One clone at the release tag gives the engine and the fleet, and the fleet plugin installs from the same place. (Improved: `mentat.init`, `fleet`)

## 0.4.0 (2026-10-30)

### Proactivity and scheduling

- Recurring duties are repeating todos. The agent's due todos from the Mentat Admin todo list arrive on every tick, and a todo is closed only after the work is done. Requires the Mentat Admin todo plugin, which is not public yet. (New: `engine.todo`)
- Outward hold. While a hold is set, every tick is a dry run and nothing is sent, for at most 24 hours. (Improved: `engine.core`)
- Packs move to the 0.4 engine. Bundled packs declare >=0.4,<0.5; a pack of your own that stops at 0.4 must widen its range. (Extended: `engine.core`)

### Safety and control

- The identity gate asks only when your address could really leak. Only the part of a command that goes out on the network counts; your own GitHub account counts as yours once GitHub confirms the sign-in. (Improved: `guard`)
- Only you decide what counts as yours. A file the agent can edit, an ssh target or a private-network address no longer makes a place yours; only the list you approved and localhost do. (Improved: `guard`)

## 0.3.1 (2026-10-25)

### Memory and knowledge

- Taking over a business reads less. The inventory no longer downloads excluded files, whole folders can be excluded, and the takeover is offered from the first session. (Improved: `takeover`)
- "What is due" says when and who. The due list shows the time and the people a note refers to. (Improved: `brain.due`)
- Fewer silent assumptions. A changed field list is read back again, and a case's notes and conditions are read before its date or state is changed. (Improved: `brain.new`)
- An existing AGENTS.md is kept. Installed into a folder that already has an AGENTS.md, Mentat keeps your text as it is and adds its own sections at the end. (Improved: `takeover`)

### Proactivity and scheduling

- The status and the engine line tell the truth. status no longer points to the unreleased admin, and the intake installs the engine with its cases pack. (Improved: `engine.cases`)
- Deadlines straight from a table. A CSV list of deadlines feeds the morning summary and reminders without any code of your own. (New: `engine.csv_deadlines`; Extended: `engine.cases`)
- setup --doctor. Compares the installed timers with what setup would write and shows a hand edit line by line. (Extended: `engine.schedule`)
- Faster engine install. setup can record the settings without a timer, a handwritten due: date is understood, and the install clones the release tag. (Improved: `engine.schedule`, `engine.cases`)
- The schedule remembers what each output must contain. setup --expect stores what every scheduled message must hold, such as the people to call, and asks for it when it is missing; the brain's checks read it from there. (Extended: `engine.schedule`)

### Work and projects

- "Next week" is asked, not guessed. A time phrase becomes dates in your time zone; when it can mean two things, the agent asks. (New: `dates`)

### Connection to the outside world

- Google through one tool. Invitations, mail, sharing and sheets go through one tool with safe defaults, checked against your agreement first. (New: `google.auth`, `google.calendar`, `google.gmail`, `google.drive`, `google.sheets`)
- Tools for publishing a page. Check the page the way you see it, go live only on your yes, put Cloudflare Access in front and create the token one step at a time. (New: `web.check`, `web.deploy`, `cf.token`; Improved: `web.publish`)
- Local pages that never stall the conversation. A page, preview or dev server on your computer starts in the background; the agent checks it opens, gives you the address, and it stops by itself after an hour. (New: `web.local`)
- Keys go into a hidden form, not the chat. When a service needs a key, you paste it into a small local form and it is saved in a private project file. A key already pasted into the chat is stored at once, with a suggestion to make a new one. (Extended: `web.local`)
- Going live checks the Cloudflare token first. Before a deploy the agent checks that the token has every permission this project needs and names what is missing and where to fix it; afterwards it checks that the page asks for sign-in. A Cloudflare API gateway set in the environment works too. (Improved: `web.publish`)

### Safety and control

- The guard works from the first session. Reading outside the working folder and dangerous steps are asked from you, and denied when nobody is there to ask; if the guard itself cannot run, the call is blocked. (New: `guard`)
- Direct database writes need you. Writing to a database directly waits for your yes, and is denied when nobody is there to ask. (Extended: `guard`)
- Your address does not go to third parties. A network call that carries your e-mail to a place that is not yours is asked from you, or denied headless. (Extended: `guard`)
- The guard holds the capability tree. New code, services, schedules or packages need a fresh look at what already exists first. (Extended: `guard`)
- What you agreed is kept in a file and checked before it goes out. Lists, exports and group messages are checked against the agreement you approved; red means it does not go out. (New: `contract`, `accept`)
- Tools for publishing a page. Check the page the way you see it, go live only on your yes, put Cloudflare Access in front and create the token one step at a time. (New: `cf.access`)
- Fewer silent assumptions. A changed field list is read back again, and a case's notes and conditions are read before its date or state is changed. (Improved: `contract`)
- Nothing final goes out unseen. Before something is sent, recorded or created elsewhere, the agent reads it back in full with every required field filled. It goes out after you reply with the short code it shows, and the agent then checks what arrived. (New: `final`)
- The agent does the technical steps itself. It does not ask you to run commands or edit files it can handle; you only get what needs a person, such as signing in, paying or typing a key into the form. Telegram agents work the same way. (Improved: `guard`)
- Scheduled messages are checked before they are sent. A message tied to an agreement is held back when it does not match it. (Extended: `accept`)
- The identity gate as a fleet plugin hook. Every agent on a box gets the same check before your e-mail leaves for a third party. (Extended: `guard`)

### Operation and flexibility

- Install in one call. The brain, the guard, mentat.json, the git setup and the engine are installed by one command, which ends with a self-test. (New: `mentat.init`)
- Install with three lines. A three-line prompt in Claude Desktop or Claude Code points the agent at INSTALL.md, which says each step before it is done; a missing git or Python is installed after your yes. (Extended: `mentat.init`)
- The install checks what it downloaded before it runs it. release.json lists a hash for every downloaded file, and the install stops on a partial, mixed or changed download. (Improved: `mentat.init`)
- Windows-aware preflight. On Windows the install stops early, with the one-line fix, when Git Bash or a working python3 is missing. (Improved: `mentat.init`)
- The install says what it found. It lists what was already in the folder and what went into the first commit, and leaves your own uncommitted changes alone. (Extended: `mentat.init`)
- The guard holds the capability tree. New code, services, schedules or packages need a fresh look at what already exists first. (Extended: `brain.where`)
- What already exists, before you build. where --find searches what the suite and your own setup can already do; --decide records the choice; --map draws the tree. (Extended: `brain.where`)
- The capability tree as a reference, and for the fleet. where --map --html shows what you get and what the agent can do on one friendly page; where --export shares a filtered view with the other agents of a fleet. (Extended: `brain.where`)
- The capability tree keeps itself current. Real checks with an expiry show a broken capability as degraded, and the day's first look says what changed. (Improved: `brain.where`)
- The model switch says what leaves. Before moving to another model it tells you that everything it reads goes to that provider, and asks for the privacy setting. (Improved: `mentat.model`)
- The status and the engine line tell the truth. status no longer points to the unreleased admin, and the intake installs the engine with its cases pack. (Improved: `mentat.status`)
- A download that does not match the release is not installed. The install tries once more, then stops and says so in plain words; nothing is left half installed. A network error is reported as one, with a retry. (Improved: `mentat.init`)
- Missing parts are named, not replaced. After an install that stopped, the agent lists which parts of Mentat are there and which are missing, and offers to install the missing one instead of building a substitute. (Improved: `mentat.init`)
- "Done" means checked where you use it. Before calling work done, the agent checks the address you got and that a private page asks for sign-in, the file, or the last scheduled run and its promised content. When it could check only on its own machine, it says so. (New: `brain.done`)
- Unsaved work and stray keys are mentioned. The same check names unsaved changes, pages still running, and keys found in files that git keeps, so you hear about them. (Extended: `brain.done`)
- A new session starts with your schedule's state. When the last scheduled run did not happen, failed, or left out what it promised, the agent tells you first. (Extended: `brain.done`)
- The identity gate as a fleet plugin hook. Every agent on a box gets the same check before your e-mail leaves for a third party. (Extended: `fleet`)
- doctor checks every agent's guard. It shows red when an agent's guard or Claude Code is not up to date. (Improved: `fleet`)
- New agents come up cleanly. Runbooks next to the registry are found, and the session id is recorded for new and older agents alike. (Improved: `fleet`)
- Safer defaults on the server. Fewer elevated rights, and no menu questions for an unattended agent. (Improved: `fleet`)
- The capability tree across the fleet. fleet capabilities collects what each agent on a box can do, so an agent can find what a neighbour already has. (Extended: `brain.where`, `fleet`)

