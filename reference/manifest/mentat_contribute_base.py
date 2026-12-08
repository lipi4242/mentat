"""Where the original (release) files for a fix's diff come from. Only a source, never a proof: post
proves each original against the upstream blob before anything is sent (mentat_contribute_gh).

release_tree(given, repo, tag, version, offline) -> a tree in the public repo's layout, or None:
--base, else MENTAT_SRC or ~/src/mentat when its release.json is this version, else a cached or a
fresh shallow, read-only clone of the tag (isolated git config, no prompt). Offline: no clone.
"""
import json
import os
import pathlib
import subprocess

UPSTREAM_GIT = "https://github.com/lipi4242/mentat.git"
ISOLATED_GIT = dict(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", GIT_TERMINAL_PROMPT="0")


def _version(tree):
    try:
        return json.loads((pathlib.Path(tree) / "release.json").read_text(encoding="utf-8")).get("version")
    except (OSError, ValueError):
        return None


def release_tree(given, repo, tag, version, offline):
    if given:
        return pathlib.Path(given).resolve()
    for cand in (os.environ.get("MENTAT_SRC"), str(pathlib.Path.home() / "src/mentat")):
        if cand and _version(cand) == version:
            return pathlib.Path(cand).resolve()
    cache = pathlib.Path(repo) / ".mentat/contrib" / ("base-" + tag)
    if _version(cache) == version:
        return cache
    if offline:
        return None
    cache.parent.mkdir(parents=True, exist_ok=True)
    (cache.parent / ".gitignore").write_bytes(b"*\n")
    try:
        r = subprocess.run(["git", "-c", "protocol.allow=never", "-c", "protocol.https.allow=always", "clone", "-q",
                            "--depth", "1", "--branch", tag, UPSTREAM_GIT, str(cache)],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300, env=dict(os.environ, **ISOLATED_GIT))
    except (OSError, subprocess.TimeoutExpired):
        return None
    return cache if r.returncode == 0 and _version(cache) == version else None
