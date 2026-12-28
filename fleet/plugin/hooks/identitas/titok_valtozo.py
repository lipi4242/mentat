"""Kulcs változóban (titok-kapu, 12-17): átadni szabad, kiírni nem.

    leak(cmd) -> ok-szöveg | None

A kanonikus `GWS_TOKEN=$(scripts/get-token.sh fiok) gws …` és az `export T=$(…); parancs "$T"`
szabad: a kulcs a parancsnak megy, nem a kontextusba. Tilt, ha egy kulcs-változót
- kiíró parancs kap (echo, printf, cat, tee, base64 …; a fájlba irányított kiírás is ez),
- here-string (`<<< "$T"`) ad tovább, vagy `declare -p` / `typeset -p` mutat meg,
- értelmező-kód (python -c, node -e, heredoc) a környezetből kiolvasva kiír.
Kulcs-változó: aminek a NEVE az (…TOKEN, …SECRET, …PASSW…, …API_KEY, …_KEY), vagy amit a parancs
egy kulcsot adó parancs kimenetéből tölt (`T=$(get-token …)`, `T=\\`… token …\\``).
"""
import re

from bash_szavak import tokens

SECRET_NAME = re.compile(r"TOKEN|SECRET|PASSW|API_?KEY|PRIVATE_?KEY|CREDENTIAL|_KEY$|^KEY$", re.I)
SOURCE_HINT = re.compile(r"token|secret|key|passw|credential|auth", re.I)
ASSIGN = re.compile(r"(?:^|[\s;&|(])(?:export\s+|local\s+|readonly\s+|declare\s+(?:-\w+\s+)*)?"
                    r"([A-Za-z_]\w*)=(\$\(|`)")
REF = re.compile(r"\$\{?#?!?([A-Za-z_]\w*)")
PRINTERS = {"echo", "printf", "print", "cat", "tee", "base64", "xxd", "od", "hexdump", "logger", "rev", "say",
            "pbcopy", "wl-copy", "xclip"}
SKIP = {"sudo", "env", "command", "builtin", "exec", "nohup", "time", "do", "then", "else", "!", "{", "export"}
SEPS = {";", "&&", "||", "|", "&", "(", ")", "|&"}
ENV_READ = re.compile(r"""(?:environ(?:\.get\(|\[)|getenv\(|process\.env(?:\.|\[)|ENV\[)\s*["']?([A-Za-z_]\w*)""")
AWK_ENV = re.compile(r"""ENVIRON\[\s*(?:[A-Za-z_]\w*\s*\]|["'](\w+))""")  # `ENVIRON[k]` minden értéket kiad
SHOW = re.compile(r"print|console\.|puts|say\b|write|log\(|dump", re.I)


def _assigned(cmd):
    """A parancsban parancs-kimenetből töltött kulcs-változók."""
    out = set()
    for m in ASSIGN.finditer(cmd):
        src = cmd[m.end():m.end() + 160]
        if SECRET_NAME.search(m.group(1)) or SOURCE_HINT.search(src.split(")")[0].split("`")[0]):
            out.add(m.group(1))
    return out


def _secret(name, own):
    return name in own or bool(SECRET_NAME.search(name))


def _commands(cmd):
    words = []
    for tok in tokens(cmd.replace("\n", " ; ")) + [";"]:
        if tok in SEPS or re.fullmatch(r"[;&|()]+", tok):
            if words:
                yield words
            words = []
        else:
            words.append(tok)


def leak(cmd):
    own = _assigned(cmd)
    for name in ENV_READ.findall(cmd):  # értelmező-kód, -c/-e és heredoc egyaránt
        if _secret(name, own) and SHOW.search(cmd):
            return "kulcs-változó kiírása értelmezőből: %s" % name
    for m in AWK_ENV.finditer(cmd):
        if (not m.group(1) or _secret(m.group(1), own)) and SHOW.search(cmd):
            return "kulcs-változó kiírása awk-ból: ENVIRON[%s]" % (m.group(1) or "…")
    for words in _commands(cmd):
        i = 0
        while i < len(words) and (words[i] in SKIP or re.match(r"^\w+=", words[i])):
            i += 1
        name = words[i].rsplit("/", 1)[-1] if i < len(words) else ""
        refs = [r for w in words[i + 1:] for r in REF.findall(w) if _secret(r, own)]
        if refs and name in PRINTERS:
            return "kulcs-változó kiírása (%s $%s)" % (name, refs[0])
        if name in ("declare", "typeset") and "-p" in words:
            hit = next((w for w in words if _secret(w, own)), None)
            if hit:
                return "kulcs-változó kiírása (%s -p %s)" % (name, hit)
        for k, w in enumerate(words[:-1]):
            if w == "<<<" and any(_secret(r, own) for r in REF.findall(words[k + 1])):
                return "kulcs-változó here-stringben (<<< %s)" % words[k + 1]
    return None
