# Mi az újdonság, és mit lehetne bekapcsolni

> 🇬🇧 In English: [optional-parts.md](optional-parts.md)

Lépés a frissítés és az első telepítés végére, amikor a lényeg már kész, és beszámoltál róla.
Három rész, ebben a sorrendben. Itt minden választható: a frissítés enélkül is kész.

## 1. Mi az újdonság (csak frissítésnél)

```bash
curl -fsSL --create-dirs -o .mentat/state/capability-log.json https://raw.githubusercontent.com/lipi4242/mentat/v0.9.4/capability-log.json
python3 -I .mentat/bin/mentat_news.py --from <a frissítés előtti verzió> --lang hu
```

A verzió a terv `KIND` sorában van. Hétköznapi szavakkal meséld el a FELHASZNÁLÓNAK, ne a listát add át:

- **NEKED SZÓL:** a három-öt legérdekesebb, egyenként két-három mondatban: mit tud, és mi az az egy
  dolog, amit kimondva vagy megnyitva kipróbálhatja. Azt válaszd, ami illik ahhoz, ahogyan ezt az
  asszisztenst használja.
- **A HÁTTÉRBEN SEGÍT:** egy rövid bekezdés arról, mitől dolgozol jobban úgy, hogy neki nincs vele
  dolga (például a teendők, a backlog, az őr vagy a memória), és ebből mit fog észrevenni.
- **ITT NINCS BEKAPCSOLVA:** a két-három legérdekesebb, egy-egy mondatban, új lehetőségként, soha
  nem úgy, mintha már megvolna. Ami erre a gépre illik, a 3. részben jön elő.

Ha több kiadást ugrott át, témák szerint csoportosíts. A végén: „A többiről is tudok mesélni”
(a `--full` minden összefoglalót kiír). Ami nem kíván figyelmet, arról ne írj külön mondatot.

## 2. Ami már be van kapcsolva, kerüljön erre a kiadásra

```bash
python3 -I .mentat/bin/mentat_offers.py --lang hu
```

Az alábbi részek az egy Mentat-példányból futnak (`~/src/mentat`), nem ebből a mappából. Minden
`ON` sornál előbb a példány (3. rész, „A Mentat-példány”), aztán:

| ON | Parancs |
|---|---|
| `home` | `PYTHONPATH=~/src/mentat/fleet/src python3 -m fleet.home_service on --do` (újraindítja; a külső cím marad, ahogy volt) |
| `guard.harness` | `PYTHONPATH=~/src/mentat/fleet/src python3 -m fleet.harness_install pi opencode`, utána ugyanez `--check`-kel (csak a telepítetteket nevezd meg) |
| `board` | a projekt mappájában: `PYTHONPATH=~/src/mentat/fleet/src python3 -m fleet.pair setup` |

Ha a `claude plugin list` mutatja a `fleet@mentat`-ot: `claude plugin update fleet@mentat`.

## 3. Ajánld fel, ami illik hozzá, egy üzenetben

Csak az `OFFER` sorokat, legfeljebb hármat, az eszköz sorrendjében; a többit egy mondatban nevezd
meg. Mindegyiknél: mit kap, mi kell hozzá, és hogy a nem is jó válasz. Csak azt kapcsold be, amire
igent mond. Nem után: `python3 -I .mentat/bin/mentat_offers.py --no <rész>[,<rész>]`, így többet nem
kerül elő. A „később” nincs feljegyezve: a következő frissítés újra megkérdezi.

### A Mentat-példány

A `home`, a `guard.harness` és a `board` használja. Ha valamelyikre igent mondott, egyszer:

```bash
[ -d ~/src/mentat ] || git clone -q --depth 1 --branch v0.9.4 https://github.com/lipi4242/mentat ~/src/mentat
git -C ~/src/mentat fetch -q --depth 1 origin tag v0.9.4 && git -C ~/src/mentat checkout -q v0.9.4
```

Ha a git helyi változás miatt megtagadja, állj meg, és mutasd meg a FELHASZNÁLÓNAK, mi változott;
ne dobd el.

### `home`: egy oldal, ahol látszik, ki min dolgozik

Azon a gépen fut, ahol az ágenseket indítják. Fiók nem kell hozzá, és AI-keretet nem használ.
Kérdezd meg, **hol nyíljon meg**:

1. **Csak ezen a gépen** (kezdésnek ezt ajánld). Más nem kell hozzá.
2. **A telefonomon is, Tailscale-en át.** Tailscale kell a telefonra és erre a gépre.
3. **Bármelyik böngészőből, Cloudflare-en át.** Saját domain kell a Cloudflare-nél, és bekapcsolt
   Zero Trust (az ingyenes csomag elég, de fizetési adatot kér). Egyetlen e-mail-cím léphet be.
4. **Sehol.** Jegyezd fel: `--no home`.

Az 1., a 2. és a 3. válasznál (előbb `--do` nélkül: megmutatja, mit tenne):

```bash
PYTHONPATH=~/src/mentat/fleet/src python3 -m fleet.home_service on --do
PYTHONPATH=~/src/mentat/fleet/src python3 -m fleet.home_service status
```

Utána add meg a címet: `http://127.0.0.1:4517/`. Bejelentkezéskor magától indul. Windowson nincs
háttérszolgáltatás: ott a `PYTHONPATH=~/src/mentat/fleet/src python3 -m fleet.home_reader --open`
addig fut, amíg az ablaka nyitva van (ő indítja a saját terminálában), csak a
Claude Code munkameneteit mutatja, és a 2. és a 3. lehetőséget ott ne ajánld fel.

A 2. és a 3. válasznál, csak ha az 1. már működik. A `publish-web.hu.md` tiltja az alagutat ahhoz, amit
te építesz; ez a két parancs csak a Home-hoz való, amely csak a gazdáját engedi be, és maga is
ellenőrzi a belépést:

- **Tailscale:** `PYTHONPATH=~/src/mentat/fleet/src python3 -m fleet.home_publish tailscale --host <a gép
  teljes Tailscale-neve, .ts.net a vége> --email <az e-mail-címe> --do`, utána újra `home_service on --do`, végül
  `tailscale serve --bg 4518`. A `tailscale funnel` tilos: az nyilvános.
- **Cloudflare:** egyszer elő kell készítenie a Cloudflare oldalán: Zero Trust bekapcsolva, egy
  belépési mód, és egy API-kulcs ezekkel: Access: Apps and Policies (Edit), Access: Organizations,
  Identity Providers and Groups (Read), Cloudflare Tunnel (Edit), és csak erre a domainre Zone (Read)
  és DNS (Edit). Elég pár napos érvényesség: egyszer kell.
  A `cloudflared` legyen telepítve. Ezt **ő** futtatja a saját terminálában, mert ott kéri be rejtve
  a kulcsot; a kulcs soha nem kerül a chatbe:

  ```bash
  PYTHONPATH=~/src/mentat/fleet/src python3 -m fleet.home_publish cloudflare --host home.<a domainje> --email <az e-mail-címe> --do
  ```

  Utána te: újra `home_service on --do`, majd `python3 -m fleet.home_publish check`; azt kell mondania,
  hogy belépés nélkül zárva van. A kulcsot ezután törölheti a Cloudflare oldalán.
- **Visszavonás:** `home_service off --do`, utána `home_publish off --do`.

Ha vannak szerverei ágensekkel, a Home azokat is mutathatja, csak olvasva, a saját ssh-kulcsával:
`~/.config/mentat/home.json`, benne `{"boxes": ["felhasználó@szerver"]}`. Kérdezd meg, melyiket;
magadtól egyet se vegyél fel.

### `guard.harness`: a biztonsági kapuk a Piben és az OpenCode-ban

Csak akkor kerül elő, ha valamelyik telepítve van; Windowson nem, mert ott ezek a kapuk még nem működnek. `PYTHONPATH=~/src/mentat/fleet/src python3 -m
fleet.harness_install pi opencode` (csak a telepítettek), utána ugyanez `--check`-kel. Programonként
két saját mappát tesz be, más beállításhoz nem nyúl; a `--remove` kiveszi.

### `board`: több AI-program egy projekten

Akkor kerül elő, ha a Claude Code, a Codex, a Pi és az OpenCode közül legalább kettő telepítve van.
Csak akkor érdemes, ha kettő tényleg ugyanazon a projekten dolgozna: kérdezd meg, melyiken. Annak a
mappájában: `PYTHONPATH=~/src/mentat/fleet/src python3 -m fleet.pair setup`. Egy blokkot tesz a
projekt `AGENTS.md`-jébe; mutasd meg, és az igenjével commitold. Utána elég annyit mondania
mindegyik programban: „csatlakozz a közös munkához”. Windowson két dolog hiányzik: egy munkamenet nem
veszi észre magától az üzenetet (mondd neki, hogy nézze meg az üzeneteit), és egy eltűnt munkamenet
feladata nem adható át másiknak.

### A többi

| Rész | Mit mondj | Hogyan |
|---|---|---|
| `engine.core` | reggeli összefoglaló arról, mi esedékes | [engine/README.hu.md](https://raw.githubusercontent.com/lipi4242/mentat/v0.9.4/engine/README.hu.md), „Hozzáadás egy meglévő kollégához” |
| `engine.schedule` | az összefoglaló magától jön, amíg a gép ébren van (Mac és Linux) | `python3 -m anytime_engine.setup --tz <időzóna>`, majd `--install`-lal |
| `admin` | teendők, ügyek és backlog egy webes felületen, közösen az ágenseivel | `python3 .mentat/bin/mentat_help.py todo` |
| `google.calendar` | meghívó, levél, táblázat és fájlmegosztás a Google-fiókjában | [google.hu.md](https://raw.githubusercontent.com/lipi4242/mentat/v0.9.4/reference/google.hu.md) |

Állandóan futó, Telegramos ágenshez Linux-szerver kell: csak akkor említsd, ha rákérdez.
