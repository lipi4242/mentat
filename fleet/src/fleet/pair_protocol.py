"""One protocol for every harness. The committed AGENTS.md block only points to a private,
per-clone copy under .git, so no local path is ever committed and all worktrees see it."""
import os
from pathlib import Path
import re
import shlex
import sys

SOURCE = Path(__file__).with_name("pair_protocol.md")
START, END = ("<!-- mentat:managed:%s shared-board -->" % edge for edge in ("start", "end"))
BLOCK = START + """
**Shared work board.** When the owner asks you to join shared work, or another session
works in this repository, first read `mentat-pair-v1/PROTOCOL.md` inside the folder that
`git rev-parse --git-common-dir` prints, and follow it. If the file is missing, the board
is not set up on this machine: tell the owner, and do not invent commands.
""" + END + "\n"


def text():
    src = shlex.quote(str(Path(__file__).resolve().parents[1]))
    command = "PYTHONPATH=%s %s -m fleet.pair" % (src, shlex.quote(sys.executable))
    return SOURCE.read_text(encoding="utf-8").replace("{{PAIR}}", command)


def placed(old):
    """Replace our own block in place, otherwise append; the owner's text never changes."""
    if old.count(START) != old.count(END) or old.count(START) > 1:
        raise ValueError("damaged shared-board block in AGENTS.md, repair it by hand")
    if START in old:
        return re.sub(re.escape(START) + ".*?" + re.escape(END) + "\n?", lambda _: BLOCK, old, flags=re.S)
    return old + ("" if not old or old.endswith("\n") else "\n") + ("\n" if old else "") + BLOCK


def write(path, content):
    if path.is_file() and path.read_bytes() == content.encode():
        return False
    tmp = path.with_name(".%s.%s.tmp" % (path.name, os.getpid()))
    try:
        tmp.write_bytes(content.encode())
        if path.exists():
            tmp.chmod(path.stat().st_mode & 0o777)
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)
    return True


def setup(root, private):
    """`private` is the board's own directory, already checked by pair.connect."""
    agents, claude = root / "AGENTS.md", root / "CLAUDE.md"
    if agents.is_symlink() or not agents.is_file():
        raise ValueError("no regular AGENTS.md here, install Mentat in this project first")
    block = placed(agents.read_bytes().decode("utf-8"))
    write(private / "PROTOCOL.md", text())
    linked = claude.is_file() and (claude.resolve() == agents.resolve() or
        re.search(r"^@(\./)?AGENTS\.md\s*$", claude.read_text(encoding="utf-8"), re.M) is not None)
    return {"agents_md": "updated" if write(agents, block) else "unchanged",
            "claude_md": "reads AGENTS.md" if linked else "does not include @AGENTS.md"}
