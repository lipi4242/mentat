# Biztonsági irányelv

[English version](SECURITY.md)

## Támogatott verziók

| Verzió | Támogatott |
|---|---|
| 0.9.x | igen |
| régebbi | nem |

## Sérülékenység bejelentése

Privátban jelezd, ne nyilvános issue-ban vagy pull requestben.

Használd a [**Report a vulnerability**](https://github.com/lipi4242/mentat/security/advisories/new)
gombot (a repó **Security** fülén; GitHub privát sérülékenység-bejelentés). Csak a karbantartók
látják. Írd le, mit találtál, hogyan reprodukálható, és melyik verziót vagy commitot futtattad.

Egy Mentat-ágens `bug-report` skillje biztonsági hibát sosem tesz nyilvános issue-ba: ha a hiba
szivárgásnak vagy egy védelem megkerülésének tűnik, megáll, és ide irányít.

Pár napon belül visszaigazolást kapsz. A javítás a támogatott ágon patch kiadásként érkezik, a
tanácsadó pedig a javítás elérhetővé válása után publikálódik. Ha nem kéred másképp, a
tanácsadóban név szerint megköszönjük.

## Egy kiadás ellenőrzése

Minden `vX.Y.Z` kiadási tag egyszer jön létre, és soha nem mozdul el és nem törlődik (ezt egy
repó-ruleset kényszeríti ki); a GitHub Release a közzététel után nem változtatható. A forrásarchívum
mellett ott a `SHA256SUMS` és egy aláírt build-provenance tanúsítvány:

```
sha256sum -c SHA256SUMS
gh attestation verify mentat-vX.Y.Z.tar.gz -R lipi4242/mentat
```

A kiadás minden külső függőséget verzióval együtt felsorol, npm-lockfájlonként egy SPDX 2.3
SBOM-ban: `mentat-vX.Y.Z.admin.spdx.json` (az admin-app) és `mentat-vX.Y.Z.worker.spdx.json`
(az admin-worker). A Python-részek és a híd csak a standard könyvtárat használják. Mindkét SBOM a
forrásarchívumhoz van aláírva. Az aláírást és az aláírt tartalmat így ellenőrizheted:

```
gh attestation verify mentat-vX.Y.Z.tar.gz -R lipi4242/mentat --predicate-type https://spdx.dev/Document/v2.3
```

## Mire vonatkozik

Ez a repó csak a termék. Ami egy-egy telepítéshez tartozik (Telegram-bot token, Cloudflare-titkok,
ágens-tokenek, az admin példányfájlja), az nincs benne, és soha nem kerülhet bele. Ha mégis ilyet
találsz itt, ugyanígy, privátban jelezd.

Részenként a legfontosabbak:

- **Agy** (a gyökér): a telepítés a `.mentat/bin/` mappába tölti az eszközöket, és mindegyiket
  összeveti a `release.json` sha256-listájával, mielőtt bármi lefutna. Ha egy módosított fájl
  át tud jutni ezen, az ide tartozik.
- **Motor** (`engine/`): az `engine/sync-to.sh` másolja az ágens repójába. Írás a célrepón
  kívülre, vagy olyan csomag futtatása, amelynek a verziótartományát a motornak el kellene utasítania.
- **Flotta** (`fleet/`): a saját szervereden fut, és a megadott tokennel beszél a Telegram Bot
  API-val. A token kiszivárgása, parancs futtatása olyasvalakinek, aki nincs a híd engedélylistáján,
  vagy írás egy ágens saját fájljain kívülre.
- **Admin** (`admin/`): a saját Cloudflare-fiókodon fut. Adat olvasása vagy módosítása admin-kulcs
  nélkül, vagy ha egy ágens-token többhöz fér hozzá, mint a saját pluginja.

## Ismert korlátok

Ezek ismertek és elfogadottak. Egyik sem használható ki kívülről token vagy a gépen
való jelenlét nélkül. Ez az egyetlen lista: a README és a változásnapló ide mutat.

### Biztonság

| Korlát | Mit jelent neked | Terv |
|---|---|---|
| Szerverenként egy rendszerfelhasználó | Egy szerveren minden ágens, és minden teszt, amelyet egy kapu ott futtat, ugyanazzal az operációs rendszeri felhasználóval fut. Ha ez a felhasználó használhat `sudo`-t, akkor minden ágens használhat. A titok-kapu, a menedzser-foglalás és a kiadási kapuk a jóhiszemű kódot tartják külön; az ugyanazon a szerveren futó rosszindulatú kód ellen nem határ, az olvashatja a többi ágens tokenjeit és fájljait. Ne tegyél egy szerverre olyan ágenst, amelyben nem bízol, olyannal, amelyben igen. | Ágensenként külön rendszerfelhasználó |
| A titok-kapu védőkorlát, nem határ | A tévedéseket és a szokásos parancsokat megállítja. Azt az ágenst, amely szándékosan megkerüli (értelmező, futás közben dekódolt útvonal, az ágens által írható beállítás), nem állítja meg. | Ágensenként külön rendszerfelhasználó |
| A szerep-őr védőkorlát, nem határ | A `MENTAT_ROLE` (`reference/bekotes/szerep_guard.py`) a véletlen hozzáférés ellen véd. Egy szerep, amely meg akarja kerülni, futtathat olyan szkriptet, amely a sajátjára cseréli az őr fájljait a `.mentat/` mappában, indíthat beágyazott sessiont más szereppel, vagy meghamisíthatja a rögzített válaszodat, és így megnyithat egy mappát, amelyet kért. Ha csak a mappát törli, az ágens csak olvasni tud. | Egy szerep csak azt látja, amit neki csatolnak |
| Mások todo-szövege adatként jut el az ágenshez | Megbízható lista nélkül mindenki megbízhatónak számít, aki a táblára írhat; erre a `fleet doctor` figyelmeztet. Listával (`components.engine.todo_trusted`, szerveren `fleet todo-trust`) az ütemezett promptok és az ébresztő sor csak annyit mond, hogy egy idegen tétele létezik. Amikor az ágens maga olvassa a tárat (`changes`, `item show`), továbbra is látja, amit mások írtak, megtisztítva és adatként keretezve, és egy modell ebből is kiolvashat egy mondatot. | — |
| A telegramos engedélygomb nem mutatja a parancsot | A kérdésben az ágens saját leírása áll, és az, hogy egy őr miért állította meg. Maga a parancs kimarad, mert titok is lehet benne, és ezt a kérdés ki is mondja. Egy olvasott szöveggel félrevezetett ágens rosszul is leírhat egy lépést: ha egy kérdés meglep, válaszd a „Most ne” gombot, vagy nézd meg a gépnél. A híd engedélylistáján mindenki válaszolhat, hacsak meg nem nevezed, ki (`BRIDGE_DIALOG_ANSWER_IDS`). | A parancs megmutatása a titkok nélkül |
| A hibajelentés igenje nem bizonyítja, hogy ember mondta | A hash a bejegyzést a pontos piszkozathoz köti, de az ágens számolja ki, és ő adja tovább a válaszodat. A kitakaró nem teljes, ezért olvasol el minden piszkozatot. | További kitakarási minták |
| A kiadási tagek nincsenek aláírva, a plugin-piactérnek nincs rögzített refje | A tagek nem mozdíthatók és nem törölhetők, és minden kiadásnak van `SHA256SUMS`-a és eredet-igazolása. A `fleet box-upgrade` a váltás előtt ellenőrzi az igazolást, de csak ott, ahol a `gh` parancs telepítve van és be van lépve; máshol továbbmegy, és a terve, az összefoglalója és a nyugtája is kimondja, hogy az eredet ellenőrizetlen. A `claude plugin update` azt hozza, ami a repó fő ágán van. Arra az ágra csak kiadás kerül. | Beállítás, amely ellenőrizetlen kiadásnál megáll |
| Néhány biztonsági szempontból fontos rész gépi kapuk után mergelődik | A szerep-őr és a hibajelentés-kitakaró emberi átnézés nélkül mergelhető, ha a kapui zöldek. A hídhoz, a titok-kapuhoz, a belépés kódjához és a kiadó eszközökhöz ember kell. Publikálni mindig csak ember tud. | Emberi átnézés ezekre |
| Az ágens átírhatja azt a feljegyzést, amely a beállításai változását mutatná | A `fleet doctor` minden Claude-mappát egy ugyanazon a szerveren, ugyanazzal a felhasználóval mentett lenyomathoz hasonlít. A véletlen változást megmutatja, a szándékosat nem. | Ágensenként külön rendszerfelhasználó |
| A Codex a Mentat őrei nélkül fut | A Codexben sem a titok-kapu, sem a szerep-őr nem fut. A Piben és az OpenCode-ban a titkok és a személyes adatok kapuja fut, Windowson ott sem. | A kapuk a Codexben és Windowson |
| Még nincs behatolásteszt | A 0.6.0 leírása teljes behatolástesztet tervezett az 1.0 elé. Ez nem készült el. Amit teszünk: a nagyobb kiadások előtt biztonsági átnézés a kockázatos részekre, és maradó teszt arra, amit talál. A projekten kívülről még senki nem tesztelte. | Független teszt |

### Termék

- **Windows:** az agy Windowson, Macen és Linuxon is működik. A mindig futó szerveroldal (a flotta,
  a Telegram-híd) csak Linuxon fut.
- **Az asztali gép csak ébren dolgozik:** a motor ütemezett munkája (reggeli összefoglaló,
  emlékeztetők) óránként fut, Macen LaunchAgenttel, Linuxon systemd-vel vagy cronnal, Windowson a
  Feladatütemezővel. A kikapcsolt vagy alvó gép addig nem csinál semmit, amíg fel nem ébred.
- **Az ágens emlékezete egy mappa.** Amíg nem kap privát repót, vagy a saját mentésed nem fedi a mappát,
  semmi nem másolja le a gépedről.
- **Gmail:** az ágens levelet küldhet, és a levelek fejlécét látja (`gmail.send`, `gmail.metadata`).
  A levelek törzsét nem olvassa, és nem töröl.
- **Google Drive és Táblázatok:** ha bekötöd, a belépés a teljes Drive-odra és minden táblázatodra
  szól, nem egy mappára (`drive`, `spreadsheets`). A termék saját eszköze csak megoszt, olvas és
  táblázatot ír, de a mentett belépés (`.secrets/google/`) ennél többre is képes. Csak azt kösd be,
  amire szükséged van, és számolj vele, hogy az ágens mappájának másolata ezt a belépést is viszi.
- **Az admin alkalmazás előzetes:** az `admin/` mappában, ezeken a
  garanciákon és ezen a támogatási szabályon kívül.
