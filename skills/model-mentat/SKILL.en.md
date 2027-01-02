---
name: model-mentat
description: Model picker by questions — provider (Claude, OpenRouter, Codex), sign-in, model — with a live probe and a way back. Use when the USER wants to change model, asks for a cheaper or Claude-independent run, wants to sign in to a provider, or asks what you run on.
---

# Skill — `model-mentat`

**Invoke when** the USER says "switch to DeepSeek", "run on a cheaper model", "back to Claude", or asks what you run on. If they named the model, skip the questions and go to step 4.

This switches **this agent** (this repo) only. The shared Claude login (`~/.claude`) is never touched, so other agents on the same machine stay on Claude. To switch another agent, ask **that** agent. It works in Claude Code only; Codex, Pi and OpenCode choose their model on their own screen.

## Step 1 — The tool

If `.mentat/bin/mentat_model_menu.py` is missing (it is not committed):

```bash
mkdir -p .mentat/bin
for f in mentat_model.py mentat_model_menu.py mentat_model_use.py mentat_model_cfg.py mentat_init_os.py mentat-models.json; do curl -fsSL https://raw.githubusercontent.com/lipi4242/mentat/v0.9.4/reference/manifest/$f -o .mentat/bin/$f; done
```

## Step 2 — Take them through it

The USER **never types a command**: you talk in plain language, you run the commands.

`python3 .mentat/bin/mentat_model.py menu` — ask from this, one question at a time:

1. **Where things stand:** one sentence from the `NOW` line, and which providers are signed in.
2. **Which provider?** Claude or OpenRouter. Where there is no sign-in, name the answer "… – sign in first" (step 3). Mention Codex only if it comes up: its subscription works only in Codex and does not run this agent; the sign-in can be started from here too.
3. **Which model?** Measured models first, with their score and price. Call the not recommended and the not measured ones what they are; for a not measured one use `menu --search <name>`. Take one only on their explicit request (`use … --force`).

**How you ask:** if the USER sits at this window, with choice buttons (`AskUserQuestion`); otherwise on their channel (Telegram) with a numbered list, and you wait for the answer. Never use `AskUserQuestion` over a channel: the question stays in the window, and you may go on without an answer.

## Step 3 — Sign-in

`python3 .mentat/bin/mentat_model.py login claude` (or `openrouter`, `codex`) opens the provider's own sign-in on this computer; the `NEXT` line says what to do. Never ask for a password or a code: they enter it on the provider's page. When they say it is done, run `menu` again and go on where you were.

OpenRouter needs a key, a **separate, credit-limited** one for this agent:

- **If you run on the same computer they sit at:** ask them to copy the key to the clipboard and say "done". Then YOU run `python3 .mentat/bin/mentat_model.py key --clipboard` — the key never enters the conversation. Afterwards ask them to copy something else.
- **For a remote agent** (reachable only by message): say honestly that a key sent in a message stays in the transcript and the channel; if they still want it, they send it **privately** (never in a group), and you pass it on stdin (`printf '%s\n' "<key>" | python3 .mentat/bin/mentat_model.py key`). Suggest a credit limit on the key.

Never echo the key back, and never write it to a file yourself.

## Step 4 — Switch

**Before the switch, sum up in one sentence what changes and ask for a yes.** For an OpenRouter model also say: from now on everything this agent reads (brain, files, conversation) goes to OpenRouter and the provider it routes to. Ask them to set openrouter.ai **Settings → Privacy**: zero-data-retention endpoints only, and no providers that train on inputs.

`python3 .mentat/bin/mentat_model.py use <model>` (`opus`, `sonnet`, `haiku`, `fable`, or the name of an OpenRouter model) — sets this repo's `.claude/settings.local.json` (git-ignored, 0600) and checks with a live probe that the answer really comes from the requested model. If not, it restores everything (`ROLLED BACK`) and the agent stays on its previous model: say so, do not work around it.

## Step 5 — Restart (yours to handle too)

The running session keeps its old model. The tool's last line says what happens:

- `RESTART in 20 s` (always-on agent): the tool scheduled your restart from outside. Tell the USER **right away**: "I'll restart on the new model in half a minute and report back". In the new session's first answer run `status` and say what you run on.
- `NEXT … no fleet command`: this machine has no fleet; ask the agent that deployed you to restart you. Never ask the USER for a command.
- `NEXT tell the USER…` (interactive session): say simply "close this window and open a new one in this folder".

Never restart your own unit from your own session (`systemctl restart`): it kills you mid-command.

## Step 6 — Back to Claude

`python3 .mentat/bin/mentat_model.py use claude` — the default Claude model of the installation; removes only its own keys; then the same restart, handled the same way by you.

## Tell the USER

One or two lines: what you run on now, what it costs per the measurement, what changed (this agent only), and the next step (restart). No JSON, no token.
