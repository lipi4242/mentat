# Security policy

[Magyarul](SECURITY.hu.md)

## Supported versions

| Version | Supported |
|---|---|
| 0.9.x | yes |
| older | no |

## Reporting a vulnerability

Please report it privately, not in a public issue or pull request.

Use [**Report a vulnerability**](https://github.com/lipi4242/mentat/security/advisories/new)
(the **Security** tab of this repository; GitHub private vulnerability reporting). Only the
maintainers see it. Describe what you found, how to reproduce it, and which version or commit you
ran.

A Mentat agent's `bug-report` skill never files a security problem in public: when the error
looks like a leak or a way around a guard, it stops and points you here.

You get an acknowledgement within a few days. A fix ships as a patch release in the supported
line, and the advisory is published once the fix is available. We credit you in the advisory
unless you prefer not to be named.

## Verifying a release

Each release tag `vX.Y.Z` is created once and never moved or deleted (a repository ruleset
enforces it), and the GitHub Release is immutable once published. Its source archive comes with
`SHA256SUMS` and a signed build-provenance attestation:

```
sha256sum -c SHA256SUMS
gh attestation verify mentat-vX.Y.Z.tar.gz -R lipi4242/mentat
```

The release also lists every third-party dependency with its version, as an SPDX 2.3 SBOM per
npm lockfile: `mentat-vX.Y.Z.admin.spdx.json` (the admin app) and `mentat-vX.Y.Z.worker.spdx.json`
(the admin worker). The Python parts and the bridge use the standard library only. Both SBOMs are
signed for the source archive; to check the signature and see what was signed:

```
gh attestation verify mentat-vX.Y.Z.tar.gz -R lipi4242/mentat --predicate-type https://spdx.dev/Document/v2.3
```

## Scope

This repository is the product only. Values that belong to one installation (Telegram bot
tokens, Cloudflare secrets, agent tokens, the admin instance file) live outside it and must
never be committed. If you find such a value here, report it the same private way.

What matters most, by part:

- **Brain** (the root): the install downloads tools into `.mentat/bin/` and checks each against
  the sha256 list in `release.json` before anything runs. A way to make a changed file pass
  that check is in scope.
- **Engine** (`engine/`): code copied into your agent repo by `engine/sync-to.sh`. Writing
  outside the target repo, or running a pack whose version range the engine should refuse.
- **Fleet** (`fleet/`): runs on your own server and talks to the Telegram Bot API with a token
  you provide. Leaking that token, running commands for someone who is not on the bridge's
  allowlist, or writing outside an agent's own files.
- **Admin** (`admin/`): runs on your own Cloudflare account. Reading or changing data without
  the admin key, or an agent token reaching more than its own plugin.

## Known limits

These are known and accepted. None of them can be used from outside without a token or
a seat on the machine. This is the one list: the README and the changelog point here.

### Security

| Limit | What it means for you | Planned |
|---|---|---|
| One system user per server | Every agent on a server, and every test a gate runs there, runs as the same operating-system user. If that user may use `sudo`, so can every agent. The secrets gate, the manager's claim and the release gates keep well-behaved code apart; they are not a boundary against malicious code on the same server, which can read the other agents' tokens and files. Do not put an agent you do not trust on a server with one you do. | A separate system user for each agent |
| The secrets gate is a guardrail, not a boundary | It stops mistakes and the usual commands. An agent that deliberately evades it (an interpreter, a path decoded at run time, a config the agent can write) is not stopped. | A separate system user for each agent |
| The role guard is a guardrail, not a boundary | `MENTAT_ROLE` (`reference/bekotes/szerep_guard.py`) protects against accidental access. A role that sets out to get around it can run a script that swaps the guard's files in `.mentat/` for its own, start a nested session under another role, or forge your recorded reply and so open a folder it asked for. Deleting the folder alone leaves the agent read-only. | A role sees only what is mounted for it |
| Todo text written by others reaches the agent as data | Without a trusted list, everyone who can write to the board counts as trusted; `fleet doctor` warns about this. With a list (`components.engine.todo_trusted`, or `fleet todo-trust` on a server) the scheduled prompts and the wake-up line only say that a stranger's item exists. When the agent reads the store itself (`changes`, `item show`) it still sees what others wrote, cleaned and framed as data, and a model can still read a sentence in it. | — |
| The approval button on Telegram does not show the command | The question carries the agent's own description and the reason a guard stopped it. The command itself is left out, because it may hold a secret, and the question says so. An agent misled by something it read can describe a step wrongly: when a question surprises you, choose "not now" or look at it on the computer. Everyone on the bridge's allowlist can answer, unless you name who may (`BRIDGE_DIALOG_ANSWER_IDS`). | Showing the command with secrets removed |
| A bug report's yes cannot prove a person said it | The hash ties the post to the exact draft, but the agent computes it and passes on your answer. The scrubber is not complete, which is why you read every draft. | Further scrub patterns |
| Release tags are not signed, the plugin marketplace has no ref pin | Tags cannot be moved or deleted, and every release has `SHA256SUMS` and a provenance attestation. `fleet box-upgrade` checks the attestation before it switches, but only where the `gh` command is installed and signed in; otherwise it goes on, and its plan, summary and receipt say that the origin was not checked. `claude plugin update` takes whatever the repository's main branch holds. That branch receives releases only. | An option that refuses an unchecked release |
| Some security-relevant parts merge after automated gates only | The role guard and the bug-report scrubber can be merged without a human review once their gates are green. The bridge, the secrets gate, the sign-in code and the release tools need one. Publishing always needs a person. | Human review for these parts |
| An agent can rewrite the record that would show a change to its settings | `fleet doctor` compares each Claude home with a fingerprint saved on the same server, by the same user. It shows accidental changes, not a deliberate one. | A separate system user for each agent |
| Codex runs without Mentat's guards | Neither the secrets gate nor the role guard runs in Codex. Pi and OpenCode have the secrets and personal-details gates, except on Windows. | The gates in Codex and on Windows |
| No penetration test yet | The 0.6.0 notes planned a full penetration test before 1.0. It has not been done. What we do: a security review of the risky parts before larger releases, and a test that stays for what it finds. Nobody outside the project has tested it. | An independent test |

### Product

- **Windows:** the brain works on Windows, Mac and Linux. The always-on server side (the fleet,
  the Telegram bridge) runs on Linux only.
- **A desktop ticks only while it is awake:** the engine's scheduled work (a morning summary,
  reminders) runs hourly through LaunchAgent on a Mac, systemd or cron on Linux, and Task Scheduler
  on Windows. A computer that is off or asleep does nothing until it wakes.
- **Your agent's memory is one folder.** Nothing copies it off your computer until you give it a private
  repository or your own backup covers the folder.
- **Gmail:** the agent can send mail and see message headers (`gmail.send`, `gmail.metadata`). It
  cannot read mail bodies and does not delete.
- **Google Drive and Sheets:** if you connect them, the sign-in covers your whole Drive and every
  spreadsheet, not one folder (`drive`, `spreadsheets`). The product's own tool only shares, reads
  and writes tables, but the saved sign-in (`.secrets/google/`) could do more. Connect only what you
  need, and remember that a copy of the agent's folder carries this sign-in.
- **The admin app is a preview:** it ships in `admin/` as a preview, outside these
  guarantees and this support policy.
