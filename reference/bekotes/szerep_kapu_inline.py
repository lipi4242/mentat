"""Two nets for szerep_kapu (wired in _later): code run inline, and mail sent from the shell.

guard_write(tool, inp) -> True: a python/node command whose own code (`-c`, `-e`, a heredoc) names the
guard's or the product's files (.mentat/bin, .claude/settings*.json, .mcp.json, .git/hooks) and writes (open … 'w'/'a',
write_text, shutil, os.replace/rename/remove, writeFileSync): the same as editing them ("beallitas").
Running a product tool as its own command (`python3 .mentat/bin/mentat_brain.py …`) next to code that
writes a note does not name them (_named); a redirect onto them is szerep_kapu's (_written).
mail(tool, inp) -> True: a mail sender (sendmail, mail, mailx, msmtp, mutt, swaks) or inline code
that sends mail (smtplib): an outbound message ("post"), so it goes through the read-back.
Known limits: text patterns over the command line; a script file run from disk is not read.
"""
import re

from szerep_bash import commands
from szerep_heredoc import split

PROTECTED = re.compile(r"\.mentat/bin|\.claude/settings[\w.]*\.json|\.mentat/model\.env|\.git/hooks|\.mcp\.json")
WRITES = re.compile(r"open\([^)]*['\"][wax+]+b?['\"]|write_(text|bytes)\(|shutil\.|os\.(replace|rename|remove|unlink)\(|"
                    r"\.unlink\(|writeFileSync|appendFileSync|copyFileSync|fs\.rm")
RUN = re.compile(r"(^|[\n;&|(])[ \t]*python3?[ \t]+(?:-[IBEsSu]+[ \t]+)*\.mentat/bin/(?:[\w-]+/)*[\w-]+\.py(?=[\s;&|)]|$)"
                 r"(?![^\n;&|)]*<)")  # not one fed from stdin: it may run what it is fed
REUSE = re.compile(r"\$(_\b|\{_|\{?BASH_COMMAND)|PYTHONINSPECT")  # the run's own words, handed on
INTERP = re.compile(r"(^|[\s;&|(])(python[0-9.]*|node|bun|deno|perl|ruby)\b")
MAILERS = {"sendmail", "mail", "mailx", "msmtp", "mutt", "swaks"}


def _named(cmd):
    """The command without its plain tool runs; one in a heredoc or in quotes is text for the code: it stays."""
    if REUSE.search(cmd):
        return cmd
    shell, bodies = split(cmd)

    def run(m):
        before = re.sub(r"\\.", "", shell[:m.start()])
        return m.group(0) if before.count('"') % 2 or before.count("'") % 2 else m.group(1)
    return "\n".join([RUN.sub(run, shell)] + [b for b, _ in bodies])


def guard_write(tool, inp):
    cmd = str(inp.get("command", "")) if tool == "Bash" else ""
    return bool(cmd and INTERP.search(cmd) and WRITES.search(cmd) and PROTECTED.search(_named(cmd)))


def mail(tool, inp):
    cmd = str(inp.get("command", "")) if tool == "Bash" else ""
    if not cmd:
        return False
    if INTERP.search(cmd) and "smtplib" in cmd:
        return True
    return any(name in MAILERS for name, *_ in commands(cmd, None))
