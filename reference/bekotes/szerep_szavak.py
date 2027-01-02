"""A Bash command's words, for szerep_bash.commands: tokens, simple commands, plain variables; does a curl send.

Variables: `S=/x; cat $S/y` reads /x/y. Only a plain value counts; a computed one, a loop variable
and `read` make the name unknown, and then the word stays as written.
"""
import os
import re
import shlex

VAR = re.compile(r"\$(?:\{([A-Za-z_]\w*)\}|([A-Za-z_]\w*))")
DATA = ("-d", "--data", "--data-raw", "--data-binary", "--data-urlencode", "-F", "--form",
        "-T", "--upload-file", "--json", "--post-data", "--post-file")
ASSIGN = re.compile(r"^([A-Za-z_]\w*)=(.*)$", re.S)


def _tokens(cmd):
    try:
        lex = shlex.shlex(cmd.replace("\n", " ; "), posix=True, punctuation_chars=True)
        lex.whitespace_split, lex.commenters = True, ""  # a `#` must not hide the lines after it
        return list(lex)
    except ValueError:  # an unclosed quote: the separators still separate
        return re.findall(r"[;&|()<>]+|[^\s;&|()<>]+", cmd.replace("\n", " ; "))


def _segments(tokens, seps=None):
    """[(words, redirect targets)] split on ; && || | & ( ); seps gets the separators, in order."""
    out, words, redir, i = [], [], [], 0
    while i < len(tokens):
        t = tokens[i]
        if t and set(t) <= set("();<>|&"):
            if ">" in t:
                nxt = tokens[i + 1] if i + 1 < len(tokens) else ""
                if nxt and not (nxt.isdigit() or nxt == "-"):
                    redir.append(nxt)
                i += 2
                continue
            if "<" not in t:
                out.append((words, redir))
                words, redir = [], []
                if seps is not None:
                    seps.append(t)
        else:
            words.append(t.strip("`"))
        i += 1
    return out + [(words, redir)]


def expand(word, env):
    return VAR.sub(lambda m: env.get(m.group(1) or m.group(2), m.group(0)), word) if env and "$" in word else word


def learn(words, env):
    """Update env from one simple command: `A=/x`, `export A=/x`; `for A in`, `read A` forget it."""
    if words[:1] and words[0] in ("for", "read", "unset", "select"):
        for w in words[1:]:
            env.pop(w, None)
        return
    names = words[1:] if words[:1] and words[0] in ("export", "local", "declare", "readonly", "typeset") else words
    found = [ASSIGN.match(w) for w in names]
    if not names or not all(found) and names is words:
        return
    for m in filter(None, found):
        val = expand(m.group(2), env)
        if set(val) & set("$`") or len(val) > 4096:
            env.pop(m.group(1), None)
        else:
            env[m.group(1)] = val


def sends(name, words):
    """The curl/wget call sends something: data or an upload, or a method other than GET/HEAD/OPTIONS.
    `curl -G`: the data is the query of a lookup, unless it comes from a file."""
    pairs = list(zip(words, words[1:] + [""]))
    method = [re.sub(r"^(-X|--request|--method)=?", "", w) or nxt for w, nxt in pairs
              if re.match(r"-X|--(request|method)(=|$)", w)]
    if any(m.upper() not in ("GET", "HEAD", "OPTIONS") for m in method):
        return True
    data = [w.partition("=")[2] or nxt for w, nxt in pairs if w in DATA or w.startswith(tuple(d + "=" for d in DATA))]
    files = any(w in ("-F", "--form", "-T", "--upload-file", "--next", "-:") for w in words) or \
        any("@" in d.split("=")[0] or "$(" in d or "`" in d for d in data)
    query = name == "curl" and not files and any(  # -G on its own: not the value of a flag before it (`-H -G`, `-oG`)
        re.fullmatch(r"--get|-[#sSfLkgviN]*G", w) and not re.fullmatch(r"-\w*[HouAebxwXTcmKErdF]", p) for p, w in pairs)
    return bool(data) and not query


SECRET = re.compile(r"^(\.env.*|.*\.(pem|key|p12|pfx)|id_(rsa|dsa|ecdsa|ed25519).*|\.netrc|\.npmrc|"
                    r"\.pypirc|credentials(\.json)?|\.credentials\.json|claude-auth\.env|settings\.local\.json)$", re.I)
STORE = re.compile(r"(^|/)\.secrets/+[^/]", re.I)  # the product's own sign-ins (.secrets/google/token.json)


def secret(word):
    """The word names a file that holds a key or a sign-in."""
    w = str(word).replace("\\", "/").rstrip("/")
    return bool(SECRET.match(os.path.basename(w)) or STORE.search(w))
