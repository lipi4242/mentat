---
name: model-mentat
description: Modellválasztó kérdésekkel — szolgáltató (Claude, OpenRouter, Codex), belépés, modell —, átállás és visszaállás élő próbával. Használd, ha a FELHASZNÁLÓ modellt váltana, olcsóbb vagy Claude-független futást kér, egy szolgáltatóba belépne, vagy azt kérdezi, min futsz.
---

# Skill — `model-mentat`

**Mikor:** a FELHASZNÁLÓ azt kéri, hogy „állj át DeepSeekre”, „fuss olcsóbb modellen”, „vissza Claude-ra”, vagy megkérdezi, min futsz. Ha megnevezte a modellt, a választó kérdéseit hagyd ki, és menj a 4. lépésre.

Ez csak **ezt az ágenst** (ezt a repót) állítja át. A közös Claude-belépéshez (`~/.claude`) nem nyúl, ezért ugyanazon a gépen a többi ágens Claude-on marad. Egy másik ágenst úgy állítasz át, hogy **neki** szólsz. Csak a Claude Code-ban fut; a Codex, a Pi és az OpenCode a saját felületén választ modellt.

## 1. lépés — Az eszköz

Ha hiányzik a `.mentat/bin/mentat_model_menu.py` (nincs commitolva):

```bash
mkdir -p .mentat/bin
for f in mentat_model.py mentat_model_menu.py mentat_model_use.py mentat_model_cfg.py mentat_init_os.py mentat-models.json; do curl -fsSL https://raw.githubusercontent.com/lipi4242/mentat/v0.9.4/reference/manifest/$f -o .mentat/bin/$f; done
```

## 2. lépés — Végigvezetés

A FELHASZNÁLÓ **soha nem gépel parancsot**: emberi nyelven beszéltek, a parancsokat te futtatod.

`python3 .mentat/bin/mentat_model.py menu` — ebből kérdezel, egyszerre egyet:

1. **Hol tart most:** egy mondat a `NOW` sorból, és hogy mely szolgáltatókba van belépve.
2. **Melyik szolgáltató?** Claude vagy OpenRouter. Amelyikbe nincs belépve, ott a válasz neve „… – előbb belépés” (3. lépés). A Codexet csak akkor említsd, ha szóba kerül: az előfizetése csak a Codexben használható, ezt az ágenst nem futtatja; belépni onnan is lehet.
3. **Melyik modell?** Elöl a mért modellek a pontjukkal és az árukkal. A nem ajánlottat és a nem mértet is így nevezd; nem mért modellhez `menu --search <név>`. Ilyet csak az ő kifejezett kérésére válassz (`use … --force`).

**Hogyan kérdezel:** ha a FELHASZNÁLÓ ennél az ablaknál ül, választógombokkal (`AskUserQuestion`), különben a csatornáján (Telegram) számozott listával, és megvárod a válaszát. Csatornán át soha ne használj `AskUserQuestion`-t: a kérdés az ablakban marad, és válasz nélkül továbbmehetsz.

## 3. lépés — Belépés

`python3 .mentat/bin/mentat_model.py login claude` (vagy `openrouter`, `codex`) megnyitja a szolgáltató saját belépését ezen a gépen; a `NEXT` sor mondja meg, mi a teendő. Jelszót, kódot soha ne kérj: azt ő adja meg a szolgáltató oldalán. Ha azt mondja, kész, futtasd újra a `menu`-t, és onnan folytasd, ahol abbahagytátok.

Az OpenRouterhez kulcs kell, **külön, keretlimites** kulcs ennek az ágensnek:

- **Ha ugyanazon a gépen vagy, ahol ő ül:** kérd meg, hogy másolja a vágólapra, és szóljon („kész”). Ekkor TE futtatod: `python3 .mentat/bin/mentat_model.py key --clipboard` — a kulcs így nem kerül a beszélgetésbe. Utána kérd meg, hogy másoljon valami mást a vágólapra.
- **Távoli ágensnél** (csak üzenetben elérhető): mondd meg őszintén, hogy az üzenetbe írt kulcs a beszélgetésnaplóban és a csatornán is megmarad; ha így is kéri, **privátban** küldje (csoportban soha), és add át stdin-en (`printf '%s\n' "<kulcs>" | python3 .mentat/bin/mentat_model.py key`). Javasold a kulcs keretlimitjét.

A kulcsot soha ne írd vissza, és ne tedd fájlba magad.

## 4. lépés — Átállás

**Átváltás előtt foglald össze egy mondatban, mi változik, és kérj rá igent.** OpenRouter-modellnél ezt is mondd el: innentől minden, amit ez az ágens olvas (agy, fájlok, beszélgetés), az OpenRouterhez és az általa választott szolgáltatóhoz megy. Kérd meg, hogy az openrouter.ai **Settings → Privacy** alatt állítsa be: csak zero-data-retention végpontok, és tiltsa a bemenetből tanuló szolgáltatókat.

`python3 .mentat/bin/mentat_model.py use <modell>` (`opus`, `sonnet`, `haiku`, `fable`, vagy egy OpenRouter-modell neve) — beállítja ennek a repónak a `.claude/settings.local.json`-ját (git-ignorált, 0600), és egy élő próbával ellenőrzi, hogy a válasz tényleg a kért modelltől jön. Ha nem, mindent visszaállít (`ROLLED BACK`), és az ágens a régi modellen marad: ezt mondd meg, ne próbáld kerülőúton.

## 5. lépés — Újraindulás (ezt is te intézed)

A futó session a régi modellen marad. Az eszköz utolsó sora mondja meg, mi történik:

- `RESTART in 20 s` (always-on ágens): az eszköz kívülről ütemezte az újraindulásodat. **Azonnal** mondd meg a FELHASZNÁLÓNAK: „fél perc múlva újraindulok az új modellen, utána szólok”. Az új session első válaszában futtasd a `status`-t, és mondd meg, min futsz.
- `NEXT … no fleet command`: ezen a gépen nincs flotta; kérd meg az ágenst, aki téged kitelepített, hogy indítson újra. A FELHASZNÁLÓTÓL parancsot ne kérj.
- `NEXT tell the USER…` (interaktív session): mondd neki egyszerűen: „zárd be ezt az ablakot, és nyiss egy újat ebben a mappában”.

A saját unitodat a saját sessionödből soha ne indítsd újra (`systemctl restart`): az a parancs közepén téged öl meg.

## 6. lépés — Visszaállás

`python3 .mentat/bin/mentat_model.py use claude` — a telepítés alap Claude-modellje; csak a saját kulcsait veszi ki; utána ugyanaz az újraindulás, és ugyanúgy te intézed.

## Mondd el a FELHASZNÁLÓNAK

Egy-két sorban: min futsz most, mennyibe kerül a mérés szerint, mi változott (csak ez az ágens), és mi a következő lépés (újraindulás). Ne mutass JSON-t és tokent.
