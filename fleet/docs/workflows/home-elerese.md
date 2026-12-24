# Hol fut a Home, és honnan nyitható meg

A Home azon a gépen fut, ahol az ágenseket indítod. Alapból csak az a gép éri el: `http://127.0.0.1:4517/`.

```
PYTHONPATH=fleet/src python3 -m fleet.home_reader --open
```

Fiók, domain és felhő nem kell hozzá. A többi géped állapotát ssh-n olvassa.

Hogy ne kelljen kézzel indítani:

```
PYTHONPATH=fleet/src python3 -m fleet.home_service on --do    # bejelentkezéskor indul, és ha leáll, újraindul
PYTHONPATH=fleet/src python3 -m fleet.home_service status
PYTHONPATH=fleet/src python3 -m fleet.home_service off --do
```

Macen a launchd, Linuxon a felhasználó systemd-je tartja futva. Ha a Cloudflare-elérés be van állítva, az alagutat is viszi.

## Melyiket válaszd

| | Mikor | Mi kell hozzá |
|---|---|---|
| Csak ezen a gépen | egy gépen dolgozol | semmi |
| Tailscale | te nézed, telefonról is | Tailscale a telefonon és a gépen |
| Cloudflare | böngészőből kell, bárhonnan, telepítés nélkül | domain a Cloudflare-nél, Zero Trust bekapcsolva |
| Más proxy | van már saját belépésed (SSO) | aláírt (RS256) belépési fejléc |

A Home olyan gépen legyen, amelyik be van kapcsolva, amikor nézni akarod. Egy állandó szerveren is futtatható ugyanígy; ott a szerver
a saját gép, és a laptop megnyitott munkái nem látszanak.

## Tailscale

```
python3 -m fleet.home_publish tailscale --host gep.halo.ts.net --email en@example.com --do
python3 -m fleet.home_service on --do
tailscale serve --bg 4518
```

A cím csak a saját hálózatodon létezik. A `tailscale funnel` nyilvános lenne: a Home azt visszautasítja, mert ott nincs meg, ki kérdez.

## Cloudflare

Előkészület a Cloudflare felületén, egyszer:

1. Kapcsold be a Zero Trustot (az ingyenes csomag elég, de fizetési adatot kér).
2. Állíts be benne egy belépési módot. Ha a Cloudflare-fiókod kétlépcsős, a Cloudflare-belépés a legerősebb; az egyszer használatos e-mail-kód annyira biztos, mint a postafiókod.
3. Készíts API-kulcsot ezekkel a jogokkal: Access: Apps and Policies (szerkesztés), Access: Organizations, Identity Providers and Groups (olvasás), Cloudflare Tunnel (szerkesztés), és csak erre a domainre Zone (olvasás) és DNS (szerkesztés). Adj neki pár napos lejáratot: egyszer kell.

Utána:

```
python3 -m fleet.home_publish cloudflare --host home.pelda.hu --email en@example.com        # csak megmutatja
python3 -m fleet.home_publish cloudflare --host home.pelda.hu --email en@example.com --do   # megcsinálja
python3 -m fleet.home_service on --do                                                      # Home és alagút a háttérben
python3 -m fleet.home_publish check                                                       # belépés nélkül zárva van-e
```

A kulcsot nem menti el. Ha kész, töröld a Cloudflare felületén. Bezárás és takarítás: `python3 -m fleet.home_service off --do`, majd `python3 -m fleet.home_publish off --do`.

## Más proxy vagy más szolgáltató

A `~/.config/mentat/home.json` fájlban:

```json
{"remote": {"kind": "signed", "host": "home.pelda.hu", "email": "en@example.com", "port": 4518, "issuer": "https://belepes.pelda.hu",
            "audience": "mentat-home", "header": "X-Belepes-Jwt", "keys": "https://belepes.pelda.hu/keys.json"}}
```

A proxy a `127.0.0.1:4518` címre továbbítson, és az eredeti `Host` fejlécet hagyja meg. Olyan proxy, amely csak egy e-mail-címet ír a fejlécbe, nem elég: azt bármi hamisíthatja, ami eléri a portot. A belépést adó szolgáltatás csak ellenőrzött e-mail-címet írjon alá.

## Mit tekintünk elég biztonságosnak

- Kívülről egyetlen e-mail-cím léphet be. Nyilvános vagy kivételezett út nincs.
- A belépést két hely ellenőrzi egymástól függetlenül: a Cloudflare alagútja és maga a Home. A Home az aláírást, a kibocsátót, a címzettet, a lejáratot és az e-mail-címet nézi, minden kérésnél. Az aláíró kulcsokat óránként újra lekéri; ha hat órán át nem sikerül, bezár.
- Egy belépés 24 óráig él, utána a Cloudflare újat ad, amíg a saját munkameneted tart. Ennek hosszát a Zero Trust beállításaiban adhatod meg.
- A gépen nem nyílik port kifelé: mindkét ajtó csak a 127.0.0.1-en hallgat.
- A cím akkor jön létre, amikor a védelem már áll, és bezáráskor a cím tűnik el előbb.
- A fiókok és a belépési kódok kívülről nem érhetők el, csak a gépen. Kívülről egy dolog módosítható: a backlog itteni sorrendje.
- Kérésre csak olvasó, előre rögzített lekérdezést indít: egy feladat részleteit ssh-n kéri le. Tetszőleges parancsot nem fogad el.
- A gazda kívülről is látja a gépek ssh-címét és a hibakereső parancsokat.

Amit ez nem véd ki:

- A gépen futó minden program és minden felhasználó megbízhatónak számít. A helyi címet bármelyik megnyithatja, látja rajta a fiókok e-mail-címét, és belépést is indíthat; a Tailscale-ajtónál pedig a gazda nevében is kérhet. Olyan szerverre, ahol idegenek is belépnek, ne tedd.
- Ha valaki a bejelentkezett telefonodat vagy a belépésre használt fiókodat szerzi meg, látja a Home-ot. Ezért legyen azon a fiókon kétlépcsős belépés.
