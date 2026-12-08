---
name: contribute-fix
description: Ha itt a Mentat SAJÁT fájljában javítottál hibát (egy eszköz a .mentat/bin/ alatt, a vendorolt motor), és a FELHASZNÁLÓ bekapcsolta az upstream-hozzájárulást, felajánlja a javítást a nyilvános Mentat-repónak hibajegyként vagy pull requestként — kitakarítva, csak a Mentat fájljaival, és csak a FELHASZNÁLÓ kifejezett igenje után.
---

# Skill — `contribute-fix`

**Hívd meg**, ha maga a Mentat volt hibás (nem a FELHASZNÁLÓ beállítása), a hibát már helyben
kijavítottad egy olyan fájlban, amit a Mentat szállít, a javítás működik, és a
`python3 -I .mentat/bin/mentat_contribute.py setting` azt mondja: `on`. Ha `off`, csak hibajelentést
ajánlj (`bug-report`), és ne kérd, hogy kapcsolja be: ezt a telepítés és a frissítés egyszer
megkérdezi (`reference/upstream-contribution.hu.md`).

**Nem erre való:** a FELHASZNÁLÓ saját fájljai, agya, adatai vagy beállításai (az eszköz
elutasítja: 7-es kilépés), új fájl, nagy változás (400 sor fölött: hibajegy legyen belőle), vagy
biztonsági hiba: az privátban megy ide: <https://github.com/lipi4242/mentat/security/advisories/new>
(5-ös kilépés).

## Lépések

1. **Előbb javíts helyben**, a szokásos munkád részeként, és nézd meg, hogy a javítás működik.
2. **Ajánld fel a két utat** egy kérdésben: „Ez magának a Mentatnak a hibája volt, itt kijavítottam.
   Elküldjem a Mentat karbantartóinak? (a) hibajelentésként, (b) javításként (pull request), (c) ne."
   Az (a) a `bug-report` skill. (c) vagy hallgatás: semmi nem megy ki, és erre a javításra nem
   kérdezel rá újra.
3. **A (b) piszkozata** (semmi nem hagyja el a gépet):

   ```
   python3 -I .mentat/bin/mentat_contribute.py draft --title "<egy sor>" --why "<mi volt rossz, mit csinál a javítás>" \
     --tested "<hogyan ellenőrizted>" [--file .mentat/bin/<a javított eszköz> ...]
   ```

   Csak a Mentat által szállított fájlokat veti össze a kiadással (az eredetiek a Mentat-checkoutból
   vagy a kiadási tag csak olvasható klónjából jönnek), kitakarítja a szöveget, és megáll, ha titok
   alakú érték, e-mail, home-út, hosztnév, privát név vagy azonosító marad a szövegben **vagy a kód
   hozzáadott soraiban** (2-es kilépés). Megállásnál mondd el a FELHASZNÁLÓnak, mit talált, és a kódot
   vagy a szöveget javítsd. Az ellenőrzést soha ne gyengítsd.
4. **Mutasd meg a FELHASZNÁLÓnak a teljes piszkozatot szó szerint**, ahogy kiírta (cél, szerzői
   szabály, cím, leírás, commit-üzenet, diff), és kérdezd meg: „Megnyissam ezt a pull requestet a
   GitHub-fiókodból?"
5. **Csak tiszta igenre**, a piszkozat kódjával és a válasz szó szerinti szövegével:

   ```
   python3 -I .mentat/bin/mentat_contribute.py post <piszkozat mappa> --approve <kód> --owner-said "<a válasza>"
   ```

   A feltételes igen („igen, de…") nem igen. Bármilyen változáshoz új piszkozat, új kód, új igen kell.
6. **Jelents vissza** a linkkel. 4-es kilépés (nincs `gh`, nincs bejelentkezve, nincs hálózat): a
   piszkozat a `.mentat/contrib/…` alatt marad (`draft.md`, `fix.patch`); később próbáld újra.
   6-os kilépés: ma már kettő ment ki.

## Mi megy ki, és mi soha

A PR a FELHASZNÁLÓ saját GitHub-fiókjában lévő forkról megy; a commit a GitHubon épül a jóváhagyott
fájlokból, a FELHASZNÁLÓ GitHub-nevével, annak `noreply` címével és UTC-időponttal. Helyi git-commit,
ág, e-mail, hosztnév vagy aláírás nem kerül bele. A publikus repó generált: egy elfogadott PR-t egy
karbantartó átvisz a fejlesztői repóba, és a FELHASZNÁLÓ társszerző marad (CONTRIBUTING.md). Az
`--as-issue` ugyanezt a patchet hibajegyben küldi.

## Korlátok

A kód az igent a pontos diffhez és szöveghez köti, nem ahhoz, ki mondta: ez a 4. lépésben a te
dolgod. A kitakarítás minta, nem bizonyíték: az utolsó ellenőrzés az, hogy a FELHASZNÁLÓ elolvassa a diffet.
