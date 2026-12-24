"""A szerep-őr a <brain root>/szerepek/<név>.md fájlt olvassa; ha a mentat.json-ban felvett szerepnek
nincs ilyen fájlja, minden eszközt tilt (#315). Ez a modul a hiányzót a szállított sablonból hozza
létre, ugyanúgy, mint a `bekotes szerepek` lépés, de bekotes.json nélkül is:

    python3 -I .mentat/bin/mentat_cli.py role-files [--repo .]

A business neve a bekotes.json-ból jön, ha pontosan egy van, különben az ágens nevéből (mentat.json
agent.name), végül a repó mappanevéből; a források ilyenkor "-". Meglévő szerepfájlhoz soha nem
nyúl. Saját szerep sablon nélkül: hangos hiba, a fájlt kézzel kell megírni.
"""
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
# a szállított sablonok és a szerep_onkep: telepítve .mentat/bin/bekotes/, a fejlesztői fában ../bekotes/
BEKOTES = (HERE / "bekotes", HERE.parent / "bekotes", HERE)


def _onkep():
    for d in BEKOTES:
        if (d / "szerep_onkep.py").is_file():
            if str(d) not in sys.path:  # a mentat_manifest/_rules már be van töltve: nem árnyékolja
                sys.path.insert(0, str(d))
            import szerep_onkep
            return szerep_onkep
    return None


def _template(name, lang):
    for d in BEKOTES:
        for lg in (lang, "en" if lang == "hu" else "hu"):
            p = d / "szerepek" / ("%s.%s.md" % (name, lg))
            if p.is_file():
                return p, lg
    return None, None


def _business(brain, manifest, repo):
    """(név, források): egyetlen bekotes.json-ból, különben az ágens neve és "-"."""
    found = []
    for p in sorted(brain.glob("business/*/bekotes.json")):
        try:
            cfg = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(cfg, dict):
            found.append((p.parent.name, cfg))
    if len(found) == 1:
        name, cfg = found[0]
        src = cfg.get("sources") if isinstance(cfg.get("sources"), list) else []
        return str(cfg.get("name") or name), ", ".join(str(s.get("name")) for s in src if isinstance(s, dict)) or "-"
    agent = manifest.get("agent") if isinstance(manifest.get("agent"), dict) else {}
    return str(agent.get("name") or pathlib.Path(repo).resolve().name), "-"


def missing(repo, names=None):
    """A felvett szerepek közül azok, amelyeknek nincs szerepfájlja: [(név, repó-relatív út)]."""
    import mentat_manifest as mm
    import mentat_rules as rules
    manifest = mm.load(repo) or {}
    brain = rules._get(manifest, "components", "brain", "root") or "."
    if names is None:
        names = rules._dict(manifest.get("roles")).get("installed") or []
    rel = [(n, pathlib.Path(brain) / "szerepek" / (str(n) + ".md")) for n in names]
    return [(n, p) for n, p in rel if not (pathlib.Path(repo) / p).is_file()]


def ensure(repo, names=None):
    """Megírja a hiányzó szerepfájlokat; a létrehozott repó-relatív utak listája.
    ManifestError, ha egy nem készülhet el (nincs sablon, vagy nincs meg a szerep_onkep)."""
    import mentat_manifest as mm
    import mentat_rules as rules
    import mentat_roles
    repo = pathlib.Path(repo)
    todo = missing(repo, names)
    if not todo:
        return []
    manifest = mm.load(repo) or {}
    brain = rules._get(manifest, "components", "brain", "root") or "."
    lang = "en" if rules._get(manifest, "agent", "language") == "en" else "hu"
    so, (business, sources) = _onkep(), _business(repo / brain, manifest, repo)
    made = []
    for name, rel in todo:
        tpl, lg = _template(name, lang) if mentat_roles.ROLE_NAME.fullmatch(str(name)) else (None, None)
        if so is None or tpl is None:
            raise mm.ManifestError(
                "role file %s is missing and there is no shipped template for %s: write it by hand "
                "(reference/roles.md, Custom roles), then run this again" % (rel, name))
        text = so.fill(so.pointer(tpl.read_text(encoding="utf-8"), name, lg), business, sources, brain)
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_bytes(text.encode("utf-8"))
        made.append(rel)
    so.write(repo, brain, [n for n, _ in todo], lang)  # az önkép-blokk is: a szerepfájl erre mutat
    return made


def for_roles(args):
    """`roles`: a --default és --install szerepek hiányzó fájljai, a mentat.json írása előtt
    (a mentat_roles.py-t az admin cases_cli is vendorolja, ezért a hívás a CLI-ben él). Érvénytelen
    nevet a `roles` maga utasít el."""
    import mentat_roles
    names = [args.default] + [x.strip() for x in args.install.split(",") if x.strip()]
    names = [n for n in names if mentat_roles.ROLE_NAME.fullmatch(n)]
    for rel in ensure(args.repo, list(dict.fromkeys(names))):
        print("role file created: %s" % rel)


def run(args):
    """`role-files`: a felvett szerepek hiányzó szerepfájljai."""
    made = ensure(args.repo)
    for rel in made:
        print("role file created: %s" % rel)
    print("role files: %d created (an existing one is never overwritten)" % len(made))
    return 0
