---
name: terv
description: Delegálás vagy fókusz, és fókusznál élő terv-oldal (terv-artifact) vezetése: elfogadási kritériumok fában, fázisok és lépések, review, döntésnapló, láncolható al-tervek. Hívd meg, mielőtt egy nagyobb feladatba kezdesz, ha a FELHASZNÁLÓ tervet kér, ha egy terv lépése alá al-terv kell, és minden munkablokk elején, amíg van nyitott fókuszod.
---

# Skill — `terv`

**Hívd meg**, mielőtt egy nagyobb feladatba kezdesz, ha a FELHASZNÁLÓ tervet kér, ha egy
lépés alá al-terv kell, és minden munkablokk elején, amíg van nyitott fókuszod.

A segédeszköz: `python3 .mentat/bin/mentat_terv.py` (lent: `terv …`). A hálózathoz nem nyúl:
az oldalt te publikálod és te írod az Artifact- és ArtifactData-eszközzel.

## 0. lépés — Delegálás vagy fókusz?

Két feladatfajta van. **Delegálás**: egyszeri feladat, terv nem kell, de az AC rögzítve van.
**Fókusz**: elég nagy és fontos ahhoz, hogy saját terve legyen. Lehetnek al-fókuszai és
delegálásai, és az AC-i menet közben bővülnek. Három kérdés dönt:

1. **Mennyire ismerem?** Ha jól ismert terep, delegálható.
2. **Meg akarom tanulni, vagy meg akarom védeni a döntéseimet?** Ha igen, fókusz.
3. **Meg tudom előre tervezni?** Ha egy menetben leírható, delegálás. Ha menet közben derül
   ki, mi a következő lépés, fókusz.

Ha bármelyik válasz fókuszt mond, fókusz. Ha nem tudod eldönteni, egyszer kérdezd meg a
FELHASZNÁLÓt, a három kérdéssel együtt.

## 1. lépés — Delegálásnál: hol áll az AC

Terv nincs, de az AC nem maradhat a fejedben. Ahol leírod, ott a mérhető „Kész, ha …”
forma érvényes, ahogy a `backlog` skill 2. lépése leírja; ne találj ki másikat.

- Ha másnak adod ki, és van Admin: backlog-tétel `--ac`-kel (`backlog` skill).
- Ha egy fókusz része: a szülő terv egy lépése, a lépés `acs` mezője a terv AC-ire mutat.
- Egyébként a feladat leírásában vagy a teendő jegyzetében, a kérő szó szerinti mondatával.

## 2. lépés — Fókusznál: a terv indítása

**Egyszerre egy fókusz.** Előbb nézd meg az `agy/plans/*/plan.json` terveket
(`terv review <plan.json>`): ha van, ami nem `may-close`, azt zárd le vagy tedd félre a
FELHASZNÁLÓ szavával, és ezt írd be a döntésnaplójába. Al-fókusz (al-terv) nem számít újnak.

1. Fájl-tükör: `terv new --title "Cím" --kind focus --lang hu --out agy/plans/<slug>/plan.json`
   (az első terv létrehozza az `agy/plans/` mappát).
   Töltsd ki a fejlécet (`summary`, `source`: ki kérte és hol, `workplace`: hol folyik a munka),
   az első AC-ket (státusz `none`, amíg a definíció nem kész), a fázisokat és a lépéseket,
   aztán `terv check`.
2. Az oldal: `terv page <plan.json> --out agy/plans/<slug>/page.html` a sablonból a terv saját
   példányát írja (a terv címével, adat nélkül). Ezt publikáld az Artifact eszközzel (`file_path`:
   ez a fájl, `capabilities: {"db": {}, "user": {}}`). Minden tervnek saját `page.html` kell,
   mert az Artifact eszköz az azonos útról publikált oldalt frissíti.
3. A feltöltés: `terv batch <plan.json>` kiírja az ArtifactData `batch` írásokat (legfeljebb
   50-es csomagokban); mindegyiket küldd el. Az új dokumentumokhoz nem kell `if_version`.
4. Írd be a linket a `plan.json` `url` mezőjébe, `terv md <plan.json> --out …/plan.md`, commit.
   A linket add oda a FELHASZNÁLÓnak.

## 3. lépés — Munka közben

- **Minden munkablokk elején olvasd vissza** az oldalt, mert a FELHASZNÁLÓ közben
  szerkeszthetett (átrendezés, új AC, státusz). ArtifactData `list` minden gyűjteményre
  (`meta`, `acs`, `phases`, `steps`, `log`) ugyanabba az `out_dir`-be, aztán
  `terv import <out_dir> --url <link> --out <plan.json> --md <plan.md>`. A `git diff`
  megmutatja, mit változtatott. Ezt vedd tudomásul, ne írd vissza a régit.
- **Frissíts, amikor történik valami**: lépés `doing`/`done`, új AC, AC-státusz, új
  döntés a `log`-ba (`at`: dátum). Kis változásnál ArtifactData `update` az adott
  dokumentumra, `if_version`-nel (a legutóbbi olvasás verziója). Sok változásnál írd át a
  `plan.json`-t, és `terv batch <plan.json> --against <a legutóbb importált plan.json>
  --versions <v.json>`, ahol a `v.json` a `"gyűjtemény/id": verzió` párokat tartalmazza az
  olvasásból. Ütközés (a verzió elmozdult) esetén olvass újra, és csináld meg újra. Soha ne írj felül
  pin nélkül.
- Az AC-k státusza: `none` (a definíció nincs kész) → `defined` (a definíció kész) → `review` →
  `done` (elkészült). Review-ból előre és vissza is lehet lépni. A lépésé: `todo` → `doing` → `done`.
  Az oldal a felhasználó nyelvén írja ki őket. A 0.8 előtti magyar értékeket (`nincs`, `kesz`,
  `elkeszult`, `folyamatban`) az eszköz és az oldal is az angolként olvassa, írni már csak az
  angolt írd. AC-t ne törölj, ha egy lépés hivatkozik rá; írd át a szövegét.

## 4. lépés — Al-terv csatolása

Ha egy lépés maga is fókusz: `terv new --title "Al-cím" --kind focus --parent <szülő
plan.json> --parent-url <szülő link> --out agy/plans/<al-slug>/plan.json`. A gyerek `path`-ja
a szülőé, plusz maga a szülő (`terv child` ugyanezt kiírja). Publikáld és töltsd fel a 2.
lépés szerint, aztán a szülő lépésének `child` mezőjébe írd be: `{"title": …, "url": …}`.
Csak https link mehet be; a séma és az oldal is elutasítja a többit.

## 5. lépés — Review

`terv review <plan.json>`: `in-progress`, amíg van nyitott lépés; `may-start`, ha minden
lépés `done`; `may-close`, ha minden AC is `done`. A review-t te vezeted, a tervgazda:

1. Csak `may-start` állapotban kezdd el. Egy al-tervvel rendelkező lépés csak akkor `done`,
   ha az al-terv `may-close`.
2. Menj végig minden AC-n a bizonyítékával (teszt, fájl, PR, link). Ami teljesült, `done`.
   Ami nem, `defined`-ba kerül vissza, és kap egy új lépést, ami megcsinálja. Ezt a döntést
   indokkal írd a `log`-ba.
3. A terv `may-close` állapotban zárható. Mondd el a FELHASZNÁLÓnak, mi készült el, és mi
   maradt ki szándékosan.

## Hol mi működik

- **Asztal, claude.ai-bejelentkezéssel (Artifact-eszközökkel):** az oldal az élő példány, a
  `plan.json` a git-tükör. Mindkettő működik, a FELHASZNÁLÓ az oldalon szerkeszt.
- **Box vagy headless futás (nincs Artifact-eszköz):** a `plan.json` a fő példány. Minden
  lépés ugyanígy megy (`new`, `check`, `md`, `review`, `child`), csak publikálás és
  visszaolvasás nincs. A FELHASZNÁLÓ a `plan.md`-t látja. Ha később egy asztali session
  publikálja, a `terv batch` egy menetben feltölti.
- Az oldal csak bejelentkezve tölti be az adatot. Ha a FELHASZNÁLÓnak üres, ezt mondd el neki,
  ne publikálj újat.

## Soha

- Ne vezess egyszerre két fókuszt.
- Ne írj az oldal adatbázisába `if_version` nélkül egy már létező dokumentumra.
- Ne tegyél a terv szövegébe titkot vagy jelszót. Az oldal megosztható, a `plan.json` commitba kerül.
- Ne írj olyan tervet, amely más fókuszát írja át; annak a gazdája a saját tervét vezeti.
