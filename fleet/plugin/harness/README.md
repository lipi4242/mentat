# The safety gates in Pi and OpenCode

In Claude Code the plugin's `hooks/hooks.json` runs two gates before a tool call: the secret gate
(with the agent boundary) and the identity gate. These adapters run **the same two gates** in Pi and
OpenCode. They only translate the call; every rule, reason, time limit and failure setting stays in
`hooks/`.

| File | Role |
|---|---|
| `gate.mjs` | reads `hooks.json`, runs the matching gates, returns the reason for a block |
| `search.mjs` | a folder search, as the files it would really open |
| `pi/index.js` | Pi extension (`tool_call`) |
| `opencode/index.js` | OpenCode server plugin (`execute.before`) |

## Turning it on

Needs `python3`, `git` and `sh`. One command installs these gates and the reporting extension, as
self-contained copies in the folders both programs load by themselves; no settings file is edited:

```
python3 -m fleet.harness_install pi opencode            # again after every Mentat upgrade: it is a copy
python3 -m fleet.harness_install pi opencode --check    # is the protection really on? exit code 0 = yes
python3 -m fleet.harness_install pi opencode --remove
```

`--check` starts the real program in an empty HOME with a stand-in model that asks for an invented
key: no account, no cost. Windows that are already open are protected after their next start.

## What differs from Claude Code

- **It never asks.** What the identity gate would ask about is denied, in attended sessions too.
- **The identity gate never steps aside** for a user-level Claude Code gate: that one does not run here.
- **Folder searches are stricter.** Both programs' search reads hidden files, so a search is blocked if
  it would open a file with a key-like name. Searching a narrower folder or file type gets through.
- **Unknown tools** (extensions, MCP) count as sending data out, so the identity gate checks them.
- The secret gate's warnings, which do not block, are not shown.

## Known limits

- **OpenCode runs without the gate if the plugin does not load** (syntax error, switched off): by itself
  it only logs a warning. The reporting extension then shows an error and writes `guard: false`; that
  needs a window, so `opencode run` stays silent. A broken gate stops Pi from starting.
- A project's own OpenCode settings can switch the gate off (`"plugins": ["-mentat-gates"]`).
- The settings that load the gate are protected here only with a gate version that knows
  `MENTAT_HARNESS`; the same version refuses these programs' sign-in files.
- Another extension that changes a call after this one is not seen.
- A tool that opens files under another name than the built-in ones is not checked for secrets.
- The gates' own limits apply: they slow accidents down, they do not contain a hostile program.

## Tests

`node --test harness/test/gate.test.mjs` (also part of the plugin gate) uses a mock harness.
`node harness/test/real.mjs [pi|opencode]` runs the installed programs in an empty HOME against a
stand-in model: no account, no cost. Measured with Pi 1.11.0 and OpenCode 2.5.1.

`node harness/test/pair-real.mjs [gates|dry]` runs Pi and OpenCode together on one shared work board: join,
a refused double claim, commit, review, verdict, handover, take-over. Also free and signed in nowhere.
