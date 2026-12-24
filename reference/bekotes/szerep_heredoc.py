"""Heredocs, for szerep_bash.commands.

split(cmd) -> (cmd, [(body, quoted)])   each heredoc body is taken out; the word MARK % i stands in its
place. Who reads the body, and so what it is: szerep_olvaso.
Quotes are followed (`"$(cat <<'X' … X)"` too); a `<<` inside quoted text, in arithmetic or without
its closing line is no heredoc. Comments are taken out as well: an apostrophe in one is no quote.
"""
import bisect
import re

MARK = "__heredoc_%d__"
OPEN = re.compile(r"<<(-?)[ \t]*(?:'([^'\n]+)'|\"([^\"\n]+)\"|\\?([\w.+-]+))")


def _lines(cmd):
    """{(line text, tabs stripped?): [(start, end)]}, so that a closing line is found at once."""
    out, pos = {}, 0
    for line in cmd.split("\n"):
        text, end = line.rstrip("\r"), pos + len(line)
        for key in ((text, False), (text.lstrip("\t"), True)):
            out.setdefault(key, []).append((pos, end))
        pos = end + 1
    return out


def _body(cmd, start, tab, word, lines):
    """(end of the heredoc, its body) from the line after `start`; None without a closing line."""
    at = lines.get((word, tab), [])
    n = bisect.bisect_left(at, (start, 0))
    return (at[n][1], cmd[start:at[n][0]]) if n < len(at) else None


def split(cmd):
    if "<<" not in cmd and "#" not in cmd:
        return cmd, []
    lines = _lines(cmd) if "<<" in cmd else {}
    out, bodies, waiting, stack, i = [], [], [], [""], 0  # stack: "" plain, '"' quoted, "(" a $(…)
    while i < len(cmd):
        c, q = cmd[i], stack[-1]
        if c == "\\":
            out.append(cmd[i:i + 2])
            i += 2
            continue
        if q == '"' and c not in '"$' or q != '"' and c == "'":
            j = cmd.find("'", i + 1) if q != '"' else i
            j = len(cmd) - 1 if j < 0 else j
            out.append(cmd[i:j + 1])
            i = j + 1
            continue
        if cmd.startswith("$((", i) and cmd.find("))", i) > 0:
            j = cmd.index("))", i) + 2
            out.append(cmd[i:j])
            i = j
            continue
        if cmd.startswith("$(", i):
            stack.append("(")
            out.append("$(")
            i += 2
            continue
        if q != '"' and c == "#" and (not i or cmd[i - 1] in " \t\n;"):
            j = cmd.find("\n", i)
            i = len(cmd) if j < 0 else j
            continue
        m = OPEN.match(cmd, i) if q != '"' and c == "<" and cmd[i + 2:i + 3] != "<" and cmd[i - 1:i] != "<" else None
        if m:
            word = m.group(2) or m.group(3) or m.group(4)
            waiting.append((len(out), bool(m.group(1)), word, not m.group(4) or "\\" in m.group(0)))
            out.append(m.group(0))
            i = m.end()
            continue
        if c == '"':
            stack.pop() if q == '"' else stack.append('"')
        elif c == "(" and q == "(":
            stack.append("(")
        elif c == ")" and q == "(":
            stack.pop()
        out.append(c)
        i += 1
        if c == "\n" and waiting and q != '"':
            for at, tab, word, quoted in waiting:
                got = _body(cmd, i, tab, word, lines)
                if got:
                    out[at] = "<< " + MARK % len(bodies)
                    bodies.append((got[1], quoted))
                    i = min(got[0] + 1, len(cmd))
            waiting = []
    return "".join(out), bodies
