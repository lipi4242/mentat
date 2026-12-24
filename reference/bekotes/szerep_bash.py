"""What a Bash command reads and writes, for szerep_rules.py (Read / Edit / Write rules).

    analyse(cmd, cwd) -> (reads, writes)   absolute paths when cwd is given

Reads: every word with a `/`, a bare word that exists in the segment's cwd, glob matches, path-like
text inside code (`python -c "open('a/b')"`, backticks), and the segment's own cwd. `cd` moves it.
Writes: redirect targets, `sed -i`/`perl -i`, WRITE_ALL (all arguments), WRITE_TARGET (the target),
`dd of=`, `curl -o`, `wget -O`, recursively inside `sh|bash|zsh -c` and `eval`. A heredoc body is
commands, code or plain text (szerep_olvaso), and a plain `D=bank; cat $D/x` is followed.
Not covered (an accident guard, not a security boundary): computed variables, writes made by
interpreters (`python -c`), git commands that rewrite files, a symlink made in the same command.
"""
import glob
import os
import re
import shlex

import szerep_heredoc as heredoc
import szerep_olvaso as olvaso
from szerep_szavak import _segments, _tokens, expand, learn

WRITE_ALL = {"rm", "rmdir", "touch", "truncate", "tee", "chmod", "chown", "unlink", "shred", "mv"}
WRITE_TARGET = {"cp", "ln", "install", "rsync"}
IN_PLACE = {"sed", "gsed", "perl"}
SHELLS = {"sh", "bash", "zsh", "dash"}
PREFIX = {"env", "sudo", "command", "nohup", "time", "nice", "exec"}
CD = {"cd", "pushd"}
ASKER = ".mentat/bin/bekotes/szerep_kerelem.py"  # it names outside places to ask for them, and opens none itself
CODE = set("()'\"`=;$")
EMBED = re.compile(r"(?:~|\$\{?HOME\}?)?[\w.@-]*/[\w./@-]*|[A-Za-z]:[\\/][^\s'\"()]*")  # Windows: C:\\… too
ASSIGN = re.compile(r"^[A-Za-z_]\w*=")
NOTE = re.compile(r"(^|\s)#\s.*")  # a comment in a script
NT = os.name == "nt"


def win_path(p, nt=None):
    """Windows: C:\\Users\\x, a mixed C:\\Users\\x/y and Git Bash's /c/Users/x are one C:/Users/x."""
    if not (NT if nt is None else nt):
        return p
    p = p.replace("\\", "/")
    m = re.match(r"^/([A-Za-z])(?=/|$)", p)
    return m.group(1).upper() + ":" + (p[2:] or "/") if m else p


def _expand(w):
    home = os.environ.get("HOME", "")
    return os.path.expanduser(re.sub(r"^\$\{?HOME\}?(?=/|$)", lambda _m: home, w) if home else w)  # C:\U… is no template


def _join(cwd, w):
    w = win_path(_expand(w))
    return os.path.normpath(w if os.path.isabs(w) or not cwd else os.path.join(cwd, w))


def _args(words):
    return [w for w in words[1:] if w and not w.startswith("-")]


def _writes(cmd, words):
    args = _args(words)
    if cmd in WRITE_ALL:
        return args
    if cmd in WRITE_TARGET:
        tgt = [w.split("=", 1)[1] for w in words if w.startswith("--target-directory=")]
        tgt += [words[i + 1] for i, w in enumerate(words[:-1]) if w == "-t"]
        return tgt or args[-1:]
    if cmd in IN_PLACE and any(re.match(r"^-[a-zA-Z]*i|^--in-place", w) for w in words[1:]):
        return args
    if cmd == "dd":
        return [w[3:] for w in words if w.startswith("of=")]
    if cmd in ("curl", "wget"):
        flags = ("-o", "--output") if cmd == "curl" else ("-O", "--output-document")
        return ([words[i + 1] for i, w in enumerate(words[:-1]) if w in flags]
                + [w.split("=", 1)[1] for w in words if w.startswith(flags[1] + "=")])
    return []


def _reads(words, cwd):
    out = []
    for w in words:
        if not w or w.startswith("-"):
            continue
        cands = [w] + ([w.split("=", 1)[1]] if "=" in w else [])
        if CODE & set(w):
            cands += [m for m in EMBED.findall(w) if re.search(r"\w", m)]  # not a bare `/`
        for c in cands:
            p = _join(cwd, c)
            if "/" in win_path(c) or (cwd and os.path.lexists(p)):
                out.append(p)
            if cwd and set("*?[") & set(c) and c.count("/") < 99:
                out += glob.glob(p)
    return out


def _bodies(k, segs, seps, tokens, docs, cwd, depth, env):
    """The heredocs of one simple command, as commands: a shell's lines, or a script's words (no redirects)."""
    out = []
    for n in {int(m) for w in segs[k][0] + segs[k][1] for m in olvaso.MARKED.findall(w)}:
        body, quoted = docs[n] if n < len(docs) else ("", True)
        kind = olvaso.kind(k, segs, seps, body, quoted, tokens) if body else "data"
        if kind == "shell" and depth < 3:
            out += commands(body, cwd, depth + 1, env)
        elif kind in ("code", "sql"):
            out += [("", [""] + [x for x in ws if x.strip("/")], cwd, [], [])
                    for line in body.splitlines() for ws, _ in _segments(_tokens(NOTE.sub("", line)))]
    return out


def commands(cmd, cwd=None, depth=0, env=None):
    """[(name, words, cwd, redirect targets, path-like VAR=values)] per simple command
    (`D=~/x; cat $D/y` reads ~/x/y); cd/pushd move cwd; sh -c and heredocs: see _bodies."""
    out, env, seps = [], {} if env is None else env, []
    cmd, docs = heredoc.split(cmd.replace("\0", ""))
    tokens = _tokens(cmd)
    segs = _segments(tokens, seps)
    for k, (words, redir) in enumerate(segs):
        learn(words, env)
        inner = _bodies(k, segs, seps, tokens, docs, cwd, depth, env) if docs else []
        words, redir, assigns = [expand(w, env) for w in words], [expand(w, env) for w in redir], []
        words = olvaso.without_marks(words, docs) if docs else words
        while words and (ASSIGN.match(words[0]) or os.path.basename(words[0]) in PREFIX):
            assigns += [words[0].split("=", 1)[1]] if ASSIGN.match(words[0]) else []
            words = words[1:]
        name = os.path.basename(words[0]) if words else ""
        out.append((name, words, cwd, redir, [a for a in assigns if "/" in a or a.startswith("~")]))
        out += inner
        if name in CD:
            target = _args(words)[:1] or (["~"] if name == "cd" else [])
            cwd = _join(cwd, target[0]) if target and cwd else cwd
        elif depth < 3 and (name in SHELLS and "-c" in words or name == "eval"):
            for c in words[words.index("-c") + 1:][:1] if name in SHELLS else [" ".join(words[1:])]:
                out += commands(c, cwd, depth + 1)
        elif depth < 3 and "--" in words and any(os.path.basename(w) == "mentat_serve.py" for w in words):
            out += commands(shlex.join(words[words.index("--") + 1:]), cwd, depth + 1)  # the wrapped command
    return out


def analyse(cmd, cwd=None):
    reads, writes = [], []
    for name, words, cwd_, redir, assigned in commands(cmd, cwd):
        reads += [_join(cwd_, a) for a in assigned]
        if name in CD:
            target = _args(words)[:1] or (["~"] if name == "cd" else [])
            reads += [_join(cwd_, t) for t in target]
            continue
        if name.startswith("python") and win_path((_args(words) or [""])[0]).endswith(ASKER) and not re.search(r"[$`]", " ".join(words)):
            words = _args(words)[:1]  # the script itself is judged
        writes += [_join(cwd_, w) for w in redir + _writes(name, words)]
        reads += _reads(words, cwd_) + [_join(cwd_, w) for w in redir] + ([cwd_] if cwd_ and words else [])
    return reads, writes
