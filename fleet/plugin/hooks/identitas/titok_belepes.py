"""Más programok belépési fájljai a titok-kapu szemével (12-23): a Pi, az OpenCode és a Codex kulcsai, 12-27
óta a gh, a wrangler, az rclone, a docker, az npm, a PyPI és a netrc tokenje is.

    files()     a gépen létező belépési fájlok valódi útja
    add(lel)    ugyanezek a leltárba téve (titok_minta.Leltar): innen a leltár szabályai védik őket
                (közvetlen olvasás, glob, rekurzív mappa, hardlink)

A név (`auth.json`) nem árulkodó, egy projekt saját auth.json-ja szabad: csak ezek a HELYEK számítanak.
Az alapértelmezett hely akkor is titok, ha a program változója (PI_CODING_AGENT_DIR, XDG_DATA_HOME,
CODEX_HOME, OPENCODE_DB, GH_CONFIG_DIR, …) máshová mutat: a régi kulcs ott maradhatott. A változót a kapu a saját
környezetéből olvassa; amit csak a parancs állít be (`CODEX_HOME=/x codex …`), azt nem látja.
Az OpenCode adatbázisa is kulcstár: az auth.json-t a `credential` táblába másolja (2.5.1-en mérve).
"""
import glob
import os


def _dirs(var, *default):
    out = [os.path.join(os.path.expanduser("~"), *default)]
    return out + ([os.path.expanduser(os.environ[var])] if os.environ.get(var) else [])


#: (a program változója, ha magát a fájlt adja meg; az alaphelyek a HOME alatt). Egy projekt .npmrc-je szabad.
TOOLS = (("NETRC", ".netrc"), ("NPM_CONFIG_USERCONFIG", ".npmrc"), (None, ".pypirc"),
         ("RCLONE_CONFIG", ".config/rclone/rclone.conf"),
         (None, ".config/.wrangler/config/default.toml", ".wrangler/config/default.toml",
          "Library/Preferences/.wrangler/config/default.toml"),
         ("PGPASSFILE", ".pgpass"), ("KUBECONFIG", ".kube/config"), (None, ".claude.json"),
         (None, ".mentat/titkok/nyugta-so"))  # a nyugták lenyomatának sója: vele egy rövid érték visszafejthető


def _tools():
    out = [os.path.join(d, "hosts.yml") for d in _dirs("GH_CONFIG_DIR", ".config", "gh")]
    out += [os.path.join(d, "config.json") for d in _dirs("DOCKER_CONFIG", ".docker")]
    for var, *rels in TOOLS:
        out += [os.path.join(os.path.expanduser("~"), r) for r in rels]
        if var and os.environ.get(var):
            out.append(os.path.expanduser(os.environ[var]))
    return out


def files():
    home = glob.escape(os.path.expanduser("~"))  # a promptok naplója és a Claude saját beállítása (MCP-kulcsok)
    out = [f for n in ("history.jsonl", ".claude.json") for f in glob.glob(os.path.join(home, ".claude*", n))] + _tools() + [os.path.join(d, "auth.json") for d in
           _dirs("PI_CODING_AGENT_DIR", ".pi", "agent") + _dirs("CODEX_HOME", ".codex")]
    dbs = []
    for d in _dirs("XDG_DATA_HOME", ".local", "share"):
        out.append(os.path.join(d, "opencode", "auth.json"))
        dbs.append(os.path.join(glob.escape(os.path.join(d, "opencode")), "opencode*.db*"))
    if os.environ.get("OPENCODE_DB"):
        db = os.path.join(_dirs("XDG_DATA_HOME", ".local", "share")[-1], "opencode",
                          os.path.expanduser(os.environ["OPENCODE_DB"]))
        dbs.append(glob.escape(db) + "*")
    out += [f for pat in dbs for f in glob.glob(pat)]
    return {os.path.realpath(f) for f in out if os.path.isfile(f)}


def add(lel):
    for f in files():
        try:
            st = os.stat(f)
        except OSError:
            continue
        lel.belepes.add(f)
        lel.paths.add(f)
        lel.ids.add((st.st_dev, st.st_ino))
    return lel
