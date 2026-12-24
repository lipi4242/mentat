"""Who reads a heredoc's body, for szerep_bash.commands: plain text only when that is certain.

kind(k, segs, seps, body, quoted, tokens) -> "data" | "code" | "shell" | "sql"   (segs[k] holds the heredoc)

data:  a letter, a commit message, a note; nothing in it is opened. ONLY when a known text command or a
       named script takes it (takes_text), whatever stands after a later pipe does too, no variable
       carries it elsewhere, and the file it goes to is no script and is not run in the same command.
code:  an interpreter runs it, or it becomes a script file: its words are read as paths.
sql:   a database client's: judged as its SQL (szerep_kapu_db), and its words as paths.
shell: everything else, the unknown included: its lines are judged as commands.
"""
import os
import re

from szerep_heredoc import MARK

INTERP = {"python", "node", "perl", "ruby", "deno", "bun", "php", "osascript", "tsx", "Rscript", "lua"}
SHELLS = {"sh", "bash", "zsh", "dash", "ksh", "fish"}
DB = {"sqlite3", "psql", "mysql", "mariadb", "duckdb"}
TEXT = {"cat", "tee", "gh", "grep", "wc", "head", "tail", "sort", "uniq", "tr", "cut", "jq", "diff", "fold", "base64",
        "shasum", "sha256sum", "iconv", "column", "curl", "echo", "printf", "pbcopy", "mentat-todo"}
GIT = {"commit", "tag", "notes", "merge"}  # they take a message
KEEPS = {"ls", "rm", "stat", "file", "test", "[", "mv", "cp", "chmod", "cd", "mkdir", "git"}  # they name a file, and run nothing
SH_FILE, CODE_FILE = (".sh", ".bash", ".zsh"), (".py", ".js", ".mjs", ".cjs", ".ts", ".rb", ".pl")
VALUED = {"-r", "--require", "--import", "--loader", "-I", "-W", "-X", "--rcfile", "--init-file", "--env-file"}  # flag + value
WORDS = {"do", "then", "else", "{", "}", "!", "if", "fi", "done"}
ASSIGN = re.compile(r"^([A-Za-z_]\w*)=")
MARKED = re.compile(r"__heredoc_(\d+)__")
INNER = re.compile(r"[$`]\(?\s*cat\s*<<\s*__heredoc_\d+__[\s;]*[)`]")  # `"$(cat <<X … X)"`: the usual message


def lang_of(name):
    return name if name in INTERP else name.rstrip("0123456789.")


def bare(words):
    """The words from the program on; a `done <<X` (a loop's input) has none that is known."""
    i = 0
    while i < len(words) and (words[i] in WORDS and words[i] != "done" or ASSIGN.match(words[i])):
        i += 1
    return words[i:]


def script(words):
    """The script file a shell or an interpreter is given, or None: then its stdin or a flag is the program."""
    skip = False
    for i, w in enumerate(words[1:], 1):
        if skip or w in VALUED:
            skip = not skip and w in VALUED
        elif w == "-m":
            return None if (words[i + 1:] + ["code"])[0] in ("code", "IPython", "pdb") else " ".join(words[i:i + 2])
        elif w == "-" or re.match(r"^-[a-zA-Z]*[cepsi]$|^--(eval|command|print)", w):
            return None
        elif not w.startswith("-"):
            return w if not w.startswith("/dev/") and re.search(r"/|\.\w{1,5}$", w) and not MARKED.search(w) else None
    return None


def takes_text(words):
    words = bare(words)
    if not words:
        return True
    name = os.path.basename(words[0])
    if name in SHELLS or lang_of(name) in INTERP:
        return script(words) is not None
    if name == "git":
        return bool(GIT & set(words[1:4]))
    return name in TEXT or words[0].endswith(SH_FILE + CODE_FILE) and "$(" not in words[0]


def without_marks(words, docs):
    """The words without the heredocs' marks; a database client gets the body itself, as its SQL."""
    sql = bool(DB & {os.path.basename(w) for w in words})
    marks = {MARK % n: body for n, (body, _) in enumerate(docs)}
    return [marks.get(w, w) for w in words if sql or w not in marks]


def _chain(i, segs, seps):
    """The commands the output of segs[i] is piped into, in order."""
    out = []
    while i < len(seps) and "|" in seps[i] and "||" not in seps[i]:
        i = next((n for n in range(i + 1, len(segs)) if segs[n][0]), len(segs) - 1)
        out.append(segs[i][0])
    return out


def _runs(i, segs, seps, target):
    """This command runs the file just written, or does with it what we cannot tell."""
    words = bare(segs[i][0])
    name = os.path.basename(words[0]) if words else ""
    if name == "make" and target.lower().endswith("makefile"):
        return True
    named = [w for w in segs[i][0] if re.search(r"(?<![\w.-])%s(?![\w.-])" % re.escape(target), w)]
    if not named:
        return False
    held = segs[i - 1][0] if i and segs[i - 1][0][-1:] == ["$"] else None  # rm -rf $(cat list.txt)
    if held and not takes_text(held) or any("$(" in w or "`" in w for w in named) and not takes_text(words) or \
            not all(bare(ws) and takes_text(ws) for ws in _chain(i, segs, seps)):
        return True
    if words and (name == target or (name in SHELLS or lang_of(name) in INTERP) and os.path.basename(script(words) or target) == target):
        return True
    return any("x" in w or w[:1] == "7" for w in words[1:2]) if name == "chmod" else name not in KEEPS and not takes_text(words)


def _escapes(k, segs, seps, tokens):
    """The text may reach something that runs it: a pipe, `<(…)`, a function, a variable, `eval $(…)`."""
    marks = [(tokens[i - 1] if i else "", t) for i, t in enumerate(tokens) if t and set(t) <= set("();<>|&")]
    if any("<(" in t or ">(" in t or t == "()" for _, t in marks):
        return True
    group = any("(" in t and not before.endswith("$") for before, t in marks) or any({"{", "do", "then"} & set(w) for w, _ in segs)
    after = [ws for i in (range(k, len(segs)) if group else [k]) for ws in _chain(i, segs, seps)]  # a group's pipe takes it all
    if not all(bare(ws) and takes_text(ws) for ws in after):
        return True
    if k and segs[k - 1][0][-1:] == ["$"] and not takes_text(segs[k - 1][0]):  # an unquoted $(cat <<X …)
        return True
    held = [ASSIGN.match(w).group(1) for ws, _ in segs[max(k - 1, 0):k + 1] for w in ws if ASSIGN.match(w)]
    uses = [re.compile(r"\$\{?%s\b" % v) for v in held]
    return any(u.search(w) and (not takes_text(ws) or u.search((bare(ws) or [""])[0]))
               for i, (ws, _) in enumerate(segs) if i != k for w in ws for u in uses)


def kind(k, segs, seps, body, quoted, tokens):
    words, redir = segs[k]
    held = [w for w in words if MARKED.search(w)]
    base = {os.path.basename(w) for w in words}
    sure = takes_text([w for w in words if not MARKED.fullmatch(w)]) and \
        all(MARKED.fullmatch(w) or not MARKED.search(INNER.sub("", w)) for w in held) and not _escapes(k, segs, seps, tokens)
    if not quoted and ("$(" in body or "`" in body):
        return "shell"
    if base & DB:
        return "sql"
    if not sure:
        return "code" if {lang_of(b) for b in base} & INTERP and not base & SHELLS else "shell"
    files = redir + [w for ws in [words] + _chain(k, segs, seps) if bare(ws)[:1] == ["tee"] for w in bare(ws)[1:] if not w.startswith("-")]
    files = [f for f in files if not MARKED.search(f)]
    ran = any("/hooks/" in f or _runs(i, segs, seps, os.path.basename(f)) for f in files for i in range(len(segs)) if i != k)
    if files and re.match(r"#!.*(python|node|ruby|perl)", body) or any(f.endswith(CODE_FILE) for f in files):
        return "code"
    return "shell" if ran or any(f.endswith(SH_FILE) for f in files) or files and body.startswith("#!") else "data"
