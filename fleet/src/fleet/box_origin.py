"""A letöltött kiadás eredete: a cél-commitot a nyilvános repó kiadó-folyamata írta-e alá.

A kiadás archívumához a GitHubon aláírt eredet-igazolás tartozik (Sigstore), és abban benne áll,
melyik commitból készült. Ha az igazolás a cél-tag commitjára szól, a checkout tartalma az, ami
kiment: a commit azonosítója a fáét is rögzíti. Egy átírt tag vagy egy kézzel feltöltött archívum
itt megáll, MIELŐTT a timerek állnának vagy a checkout váltana.

Három válasz van: igazolt (tovább), nem igazolt (StepFailed), és nem ellenőrizhető: nincs `gh`, nincs
belépve, vagy a --repo-url nem a nyilvános repó. Ez utóbbi nem állít meg, de kimondja, mi hiányzik: a
tervben (tehát --dry-runnál is), az összefoglaló fejlécében, a naplósorban és a nyugtában.
"""
from __future__ import annotations
import re
import shutil
import tempfile
from pathlib import Path

from fleet.box_ctx import Ctx, StepFailed
from fleet.plugin_source import PUBLIC_REPO

WORKFLOW = f"{PUBLIC_REPO}/.github/workflows/release.yml"
TIMEOUT_S = 120
SKIPPED = "⚠ a kiadás eredetét nem ellenőriztem: "
SKIPPED_PLAN = "⚠ a kiadás eredetét nem tudom majd ellenőrizni: "


def why_not(ctx: Ctx) -> str | None:
    """Miért nem ellenőrizhető (None = ellenőrizhető). Csak olvas."""
    if not re.search(r"github\.com[:/]%s(\.git)?/?$" % re.escape(PUBLIC_REPO), ctx.url.strip()):
        return f"a --repo-url nem a {PUBLIC_REPO}"
    if ctx.run(["gh", "--version"]).returncode != 0:
        return "nincs telepítve a `gh` (GitHub CLI)"
    if ctx.run(["gh", "auth", "status", "--hostname", "github.com"]).returncode != 0:
        return "a `gh` nincs belépve (gh auth login)"
    return None


def plan(ctx: Ctx) -> list[str]:
    """A terv sora: ellenőrizhető lesz-e a letöltött kiadás. Csak olvas."""
    skip = why_not(ctx)
    return [f"  → {SKIPPED_PLAN}{skip}" if skip else "  → előtte: a kiadás aláírt eredetének ellenőrzése"]


def check(ctx: Ctx, sha: str) -> str:
    """Az eredmény egy sora; nem igazolt kiadásnál StepFailed."""
    if skip := why_not(ctx):
        line, ctx.state["origin"] = SKIPPED + skip, f"skipped: {skip}"
    else:
        _verify(ctx, sha)
        ctx.state["origin"] = "verified"
        line = f"a {ctx.tag} eredete igazolt: a {PUBLIC_REPO} kiadó-folyamata írta alá ({sha[:10]})"
    ctx.say(line)
    return line


def _verify(ctx: Ctx, sha: str) -> None:
    name = f"mentat-{ctx.tag}.tar.gz"
    tmp = Path(tempfile.mkdtemp(prefix="fleet-origin-"))
    try:
        for what, cmd in (
            ("a kiadás archívuma nem tölthető le (friss kiadásnál pár perc, amíg elkészül)",
             ["gh", "release", "download", ctx.tag, "-R", PUBLIC_REPO, "-p", name, "-D", str(tmp)]),
            ("az aláírt eredet-igazolás nem erre a commitra szól, vagy nincs",
             ["gh", "attestation", "verify", str(tmp / name), "-R", PUBLIC_REPO, "--source-digest", sha,
              "--source-ref", f"refs/tags/{ctx.tag}", "--signer-workflow", WORKFLOW])):
            r = ctx.run_t(cmd, TIMEOUT_S)
            if r.returncode != 0:
                raise StepFailed(f"{ctx.tag} ({sha[:10]}): {what} — nem váltok rá: {(r.stderr or r.stdout or '').strip()[-300:]}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
