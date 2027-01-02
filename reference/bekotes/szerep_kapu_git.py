"""For szerep_kapu._bash: git options that rewrite history or settings (force-push, -c, config,
sparse-checkout), and a nested Claude without the guard."""
import os


def _git(words, root, cwd):
    out, i = [], 1
    while i < len(words) and words[i].startswith("-"):
        if words[i] in ("-c", "--config-env") or words[i].startswith("--config-env="):
            out.append("git-config")
        i += 2 if words[i] in ("-C", "-c", "--git-dir", "--work-tree", "--namespace") else 1
    sub, rest = (words[i], words[i + 1:]) if i < len(words) else ("", [])
    if sub == "push" and any(w in ("-f", "--mirror") or w.startswith(("--force", "+")) for w in rest):
        out.append("force-push")
    if sub == "config" and not (set(rest) & {"--get", "--get-all", "--list", "-l", "--get-regexp"}
                                or set(rest) & {"user.name", "user.email"}):
        out.append("git-config")
    if sub == "sparse-checkout" and rest[:1] != ["list"]:
        out.append("git-config")
    return out


#: flags that take the project's guard, or every question, away from a nested Claude
UNGUARDED = ("--dangerously-skip-permissions", "--allow-dangerously-skip-permissions", "--bare", "--settings",
             "--setting-sources")


def child(name, words, root, wd):
    """`claude …` started without this project's guard: by a flag, or from a folder where its hooks are not read."""
    if name != "claude" or words[1:] in (["--version"], ["-v"], ["--help"], ["-h"]):
        return []
    loose = any(w.split("=")[0] in UNGUARDED or "bypassPermissions" in w for w in words[1:])
    return ["gyerek"] if loose or os.path.realpath(wd or ".") != os.path.realpath(root) else []
