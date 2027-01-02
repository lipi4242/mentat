"""F-41, a flotta prototípusának (celgep.py) átvétele. Hova megy valójában egy hálózati parancs: burkolók, álcázott célgép, idegen GitHub-bérlő (F-41).

    strip(seg) -> (words, env)    a burkolók (`timeout 5s`, `sudo -u x`, `setsid`) és az `A=b` előtagok nélkül
    github_owner(args, env)       akinek a repójába a `gh` ÍR; olvasásnál és ismeretlennél ""
    curl_owner(args, text)        ugyanez a GitHub API-ra írt curl/wget hívásnál
    behind(args, bare, url)       a látszólagos cím mögötti gépek: --resolve, --connect-to, proxy, Host fejléc
    dev_tcp(bare)                 a `> /dev/tcp/gép/port` célgépei

Közös host nem közös bérlő: a github.com első fél, egy idegen repó issue-ja nem az.
"""
import re

ASSIGN = re.compile(r"^([A-Za-z_]\w*)=(.*)$", re.S)
# burkoló -> (értéket váró kapcsolók, a parancs előtti pozicionális szavak száma)
WRAP = {"timeout": ("-s -k --signal --kill-after", 1), "env": ("-u -C --unset --chdir", 0),
        "sudo": ("-u -g -h -p -C -U -T -r -t", 0), "doas": ("-u -C", 0), "nice": ("-n", 0),
        "ionice": ("-c -n", 0), "xargs": ("-I -n -P -L -d -a -s -E -J -R", 0), "stdbuf": ("-i -o -e", 0),
        "time": ("-f -o", 0), "exec": ("-a", 0), "npx": ("-p --package", 0), "uvx": ("--from --with", 0),
        "flock": ("-w -E", 1), "script": ("-c", 1), "caffeinate": ("-t -w", 0),
        **{w: ("", 0) for w in ("command", "builtin", "nohup", "setsid", "busybox", "unbuffer", "chronic", "do",
                                "then", "else", "elif", "if", "while", "until", "!")}}
GH_READ = {"view", "list", "status", "checks", "diff", "clone", "download", "watch", "verify"}
REPO_PATH = re.compile(r"(?:^|api\.github\.com)/?repos/([\w.-]+)/", re.I)
GH_FIELDS = ("-f", "-F", "--field", "--raw-field", "--input")
BODY = ("-d", "-F", "-T", "--data", "--json", "--form", "--upload-file", "--post-data", "--post-file", "--body-data",
        "--body-file", "--url-query")
PROXY_FLAG = ("-x", "--proxy", "--preproxy", "--socks4", "--socks4a", "--socks5", "--socks5-hostname", "--proxy1.0")
PROXY_ENV = re.compile(r"\b(?:https?|all|ftp)_proxy=['\"]?([^\s'\";&|]+)", re.I)
HOST_HEADER = re.compile(r"(?:^|[\s=])Host:\s*([A-Za-z0-9.-]+)", re.I)
DEV_TCP = re.compile(r"[<>]\s*['\"]?/dev/(?:tcp|udp)/([^/\s'\"]+)/")


def strip(seg):
    env = {}
    while seg:
        m = ASSIGN.match(seg[0])
        name = seg[0].rsplit("/", 1)[-1]
        if m:
            env[m.group(1)] = m.group(2)
            seg = seg[1:]
        elif name in WRAP and len(seg) > 1:
            valued, skip = WRAP[name][0].split(), WRAP[name][1]
            seg = seg[1:]
            while len(seg) > 1 and (seg[0].startswith("-") or skip and not ASSIGN.match(seg[0])):
                skip -= not seg[0].startswith("-")
                seg = seg[2 if seg[0] in valued and len(seg) > 2 else 1:]
        else:
            break
    return seg, env


def _values(args, *flags):
    """`-R x`, `-Rx`, `--repo x`, `--repo=x`."""
    for i, a in enumerate(args):
        for f in flags:
            if a == f and i + 1 < len(args):
                yield args[i + 1]
            elif a.startswith(f + "=") or (len(f) == 2 and a.startswith(f) and len(a) > 2):
                yield a[len(f):].lstrip("=")


def _owner(repo):
    """`x/r`, `github.com/x/r`, `https://github.com/x/r` -> x"""
    parts = [p for p in re.sub(r"^\w+://", "", repo).split("/") if p]
    return parts[-2].lower() if len(parts) > 1 else ""


def _method(args):
    return next(_values(args, "-X", "--method", "--request"), "").upper()


def github_owner(args, env):
    words = [a for a in args if not a.startswith("-")]
    if words[:1] == ["api"]:
        path = next((m for m in map(REPO_PATH.search, args[1:]) if m), None)
        sends = any(True for _ in _values(args, *GH_FIELDS))
        writes = (_method(args) or ("POST" if sends else "GET")) != "GET"
        return path.group(1).lower() if path and writes else ""
    if words[:2] == ["gist", "create"]:  # a public gist is read by anyone, whoever's account it is under
        return "<nyilvanos gist>" if {"--public", "-p"} & set(args) else ""
    if len(words) > 1 and words[1] in GH_READ:
        return ""
    return _owner(next(_values(args, "-R", "--repo"), "") or env.get("GH_REPO", ""))


def curl_owner(args, text):
    m = REPO_PATH.search(text) if "api.github.com" in text.lower() else None
    sends = any(True for _ in _values(args, *BODY)) or any(a.startswith(("--data-", "--form-")) for a in args)
    return m.group(1).lower() if m and (sends or _method(args) not in ("", "GET", "HEAD")) else ""


def _host(url):
    return re.sub(r"^\w+://", "", url).split("@")[-1].split("/")[0].rsplit(":", 1)[0].lower()


def behind(args, bare, url=True):
    out = {_host(v) for v in _values(args, *PROXY_FLAG)} | {_host(v) for v in PROXY_ENV.findall(bare)}
    out |= {v.split(":", 2)[2].strip("[]").split(",")[0] for v in _values(args, "--resolve") if v.count(":") > 1}
    out |= {v.split(":")[2] for v in _values(args, "--connect-to") if v.count(":") > 2}
    out |= {m.group(1).lower() for a in args for m in [HOST_HEADER.search(a)] if m}
    out -= {""}
    return out | {"<ismeretlen cel>"} if out and not url else out  # `curl -x localhost:1 idegen.hu/x`


def dev_tcp(bare):
    return {h.lower() for h in DEV_TCP.findall(bare)}
