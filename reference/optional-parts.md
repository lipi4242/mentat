# What is new, and what could be switched on

> 🇭🇺 Magyarul: [optional-parts.hu.md](optional-parts.hu.md)

A step for the end of an upgrade and of a first install, after the main work is done and reported.
Three parts, in this order. Everything here is optional: the upgrade is complete without it.

## 1. What is new (upgrade only)

```bash
curl -fsSL --create-dirs -o .mentat/state/capability-log.json https://raw.githubusercontent.com/lipi4242/mentat/v0.9.3/capability-log.json
python3 -I .mentat/bin/mentat_news.py --from <the version before the upgrade> --lang en
```

The version is on the plan's `KIND` line. Retell it to the USER in plain words, not as the list:

- **FOR YOU:** the three to five most interesting, two or three sentences each: what it does, and
  one thing they could say or open to try it. Pick what fits how they use this assistant.
- **BEHIND THE SCENES:** one short paragraph on what helps you work better without them doing
  anything, such as the todos, the backlog, the guard or the memory, and what they will notice of it.
- **NOT ON HERE:** the two or three most interesting, one sentence each, as something new they could
  have, never as something they already have. The ones that fit this computer come up in part 3.

After a jump over several releases group them by topic. Close with: "I can tell you about the rest
too" (`--full` has every summary). Nothing that needs no attention gets a sentence of its own.

## 2. Bring what is already on to this release

```bash
python3 -I .mentat/bin/mentat_offers.py --lang en
```

The parts below run from the one Mentat copy, `~/src/mentat`, not from this folder. For every
`ON` line, first the copy (part 3, "The Mentat copy"), then:

| ON | Command |
|---|---|
| `home` | `PYTHONPATH=~/src/mentat/fleet/src python3 -m fleet.home_service on --do` (restarts it; an outside address stays as it was) |
| `guard.harness` | `PYTHONPATH=~/src/mentat/fleet/src python3 -m fleet.harness_install pi opencode`, then the same with `--check` (name only the installed ones) |
| `board` | in the project's folder: `PYTHONPATH=~/src/mentat/fleet/src python3 -m fleet.pair setup` |

If `claude plugin list` shows `fleet@mentat`: `claude plugin update fleet@mentat`.

## 3. Offer what fits, in one message

Only the `OFFER` lines, at most three, in the tool's order; name the others in one sentence. For
each: what they get, what it needs, and that no is a fine answer. Switch on only what they say yes
to. After a no: `python3 -I .mentat/bin/mentat_offers.py --no <part>[,<part>]`, so it is not offered
again. "Later" is not recorded: the next upgrade asks again.

### The Mentat copy

`home`, `guard.harness` and `board` need it. With their yes to one of these, once:

```bash
[ -d ~/src/mentat ] || git clone -q --depth 1 --branch v0.9.3 https://github.com/lipi4242/mentat ~/src/mentat
git -C ~/src/mentat fetch -q --depth 1 origin tag v0.9.3 && git -C ~/src/mentat checkout -q v0.9.3
```

If git refuses because of local changes, stop and show the USER what changed; do not discard it.

### `home`: a page that shows who is working on what

It runs on the computer where the agents are started and needs no account and no AI usage. The page
is in Hungarian for now: tell a USER who does not read Hungarian before they choose. Ask **where it
should open**:

1. **Only on this computer** (recommended to start with). Nothing else is needed.
2. **Also on my phone, through Tailscale.** Needs Tailscale on the phone and on this computer.
3. **From any browser, through Cloudflare.** Needs a domain of their own at Cloudflare and Zero
   Trust switched on (the free plan is enough, but it asks for payment details). One e-mail address
   can sign in.
4. **Not at all.** Record it with `--no home`.

For 1, 2 and 3 (first without `--do`: it shows what it would do):

```bash
PYTHONPATH=~/src/mentat/fleet/src python3 -m fleet.home_service on --do
PYTHONPATH=~/src/mentat/fleet/src python3 -m fleet.home_service status
```

Then give them the address: `http://127.0.0.1:4517/`. It starts by itself at sign-in. On Windows
there is no background service: `PYTHONPATH=~/src/mentat/fleet/src python3 -m fleet.home_reader --open`
runs it while its window is open (they start it in a terminal of their own), it shows Claude Code
sessions only, and 2 and 3 are not offered there.

For 2 and 3, only after 1 works. `publish-web.md` bans tunnels for what you build yourself; these two
commands are for Home alone, which lets in only its owner and checks the sign-in itself:

- **Tailscale:** `PYTHONPATH=~/src/mentat/fleet/src python3 -m fleet.home_publish tailscale --host <this
  computer's full Tailscale name, ending in .ts.net> --email <their e-mail> --do`, then `home_service on --do` again, then
  `tailscale serve --bg 4518`. Never `tailscale funnel`: that is public.
- **Cloudflare:** they prepare it once on Cloudflare's page: Zero Trust on, a sign-in method, and an
  API token with Access: Apps and Policies (Edit), Access: Organizations, Identity Providers and
  Groups (Read), Cloudflare Tunnel (Edit) and, for this one domain, Zone (Read) and DNS (Edit). A
  few days of validity are enough: it is used once. `cloudflared` has to be installed. Then **they** run this in their own terminal, because it asks for the token there,
  hidden; the token never goes into the chat:

  ```bash
  PYTHONPATH=~/src/mentat/fleet/src python3 -m fleet.home_publish cloudflare --host home.<their domain> --email <their e-mail> --do
  ```

  Then you: `home_service on --do` again and `python3 -m fleet.home_publish check`; it must say that
  the page is closed without signing in. They can delete the token on Cloudflare's page afterwards.
- **To take it back:** `home_service off --do`, then `home_publish off --do`.

If they have servers with agents, Home can show those too, read-only, through their own ssh key:
`~/.config/mentat/home.json` with `{"boxes": ["user@server"]}`. Ask which ones; add none by yourself.

### `guard.harness`: the safety gates in Pi and OpenCode

Offered only when one of them is installed, and not on Windows, where these gates do not run yet. `PYTHONPATH=~/src/mentat/fleet/src python3 -m
fleet.harness_install pi opencode` (only the installed ones), then the same with `--check`. It adds
two folders of its own to each program and changes no other setting; `--remove` takes them out.

### `board`: several AI programs on one project

Offered when at least two of Claude Code, Codex, Pi and OpenCode are installed. Worth it only if
they want two of them to work on the same project: ask which one. In that project's folder:
`PYTHONPATH=~/src/mentat/fleet/src python3 -m fleet.pair setup`. It adds one block to the project's
`AGENTS.md`; show it and commit it with their yes. After that it is enough to say in each program:
"join the shared work". On Windows two things are missing: a session does not notice a message by
itself (tell it to look at its messages), and the task of a session that is gone cannot be given to
another one.

### The rest

| Part | What to say | How |
|---|---|---|
| `engine.core` | a morning summary of what is due | [engine/README.md](https://raw.githubusercontent.com/lipi4242/mentat/v0.9.3/engine/README.md), "Installing it" |
| `engine.schedule` | the summary comes by itself while the computer is awake (Mac and Linux) | `python3 -m anytime_engine.setup --tz <timezone>`, then with `--install` |
| `admin` | todos, cases and a backlog on a web page, shared by them and their agents | `python3 .mentat/bin/mentat_help.py todo` |
| `google.calendar` | invitations, mail, sheets and shared files in their Google account | [google.md](https://raw.githubusercontent.com/lipi4242/mentat/v0.9.3/reference/google.md) |

An always-on agent with Telegram needs a Linux server: mention it only if they ask.
