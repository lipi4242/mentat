---
name: new-agent
description: Új ágens létrehozása a három komponensből (Mentat AI Brain, anytime reducer, fleet) — repó, agy, motor, flottatagság, opcionálisan kihelyezés egy boxra. Használd, ha a tulajdonos új ágenst kér.
---

# /fleet:new-agent — új ágens a három komponensből

Egy ágens három választható részből áll, mind az egy Mentat-repóban
(`lipi4242/mentat`, egy klón: `~/src/mentat`); fork vagy tükör esetén azt a
fiókot írd a helyére (a fleet plugin marketplace-e: `FLEET_MARKETPLACE_REPO`):

| komponens | hol a repóban | mit ad |
|---|---|---|
| **Mentat AI Brain** | a gyökér (`INSTALL.md`, `reference/`) | `AGENTS.md` + `brain/` tudásmappák, a személyiség és a munkamód |
| **anytime reducer** | `engine/` | proaktív motor: concernek, triggerek, állapot, heartbeat |
| **fleet** | `fleet/` | flottatagság: szabályok, névsor, kérés, felügyelet, kihelyezés |

A klón, ha még nincs (a kiadás tagjén): `git clone -q --depth 1 --branch v<verzió>
https://github.com/lipi4242/mentat ~/src/mentat`.

## 0. A kötelező kérdések (ezeket KÉRDEZD MEG, ne döntsd el)
1. **Név** (slug: kisbetű, szám, kötőjel) és **szerep** egy mondatban.
2. **Melyik komponensek** kellenek a háromból.
3. Ha fleet: **melyik boxra** kerüljön (a registry `boxes.json`-ja), vagy
   egy fejlesztői gépen marad felügyelet nélkül (`supervision: none`).
4. Ha fleet: **kell-e Telegram-híd** (saját bot, a tulajdonos BotFatherén).
5. Ha reducer: **milyen kadencia** (`tick_period_s`).
6. Ha **kiadó ágens** (PR-okat kapuz és mergel): a kadencia a tick-kapué
   (`tick_gate`), nem a session saját cronjáé. Kérdezd meg szó szerint
   (`fleet tick-gate presets` kiírja):

   > Milyen gyakran nézzen rá a kiadó ágens a sorra? Az üres ellenőrzés nagyon
   > olcsó: nem fut AI, csak egy gyors lekérdezés — AI-kör csak akkor indul, ha
   > van munka.
   > 1. Rendszeres (aktív fejlesztéshez) (ajánlott) — 30 percenként; ha 3 órája
   >    nem volt munka, óránként.
   > 2. Mérsékelt — óránként; ha 3 órája nem volt munka, 3 óránként.
   > 3. Reggel és este — napi két fix ellenőrzés (alapból 08:07 és 18:07,
   >    átállítható).

   A válasz a registry `tick_gate.preset`-je: `rendszeres` | `mersekelt` |
   `reggel-este` (az utóbbinál `at` állítja az időpontokat). Mellé
   `tick_cmd` (a tick promptja), `check: "builtin:release"` és a `release`
   blokk (`repos_file` vagy `repos`, `state_file`, `todo_handle`); a
   session saját cronját ilyenkor ne húzd fel (kettős tick). Részletek: a fleet-guide
   „Tick-kapu” szakasza.

## 1. Repó
```bash
gh repo create <fiókod>/<név>-assistant --private --clone
cd <név>-assistant && git commit --allow-empty -m "chore: <név> születik"
```

**Almappás ágens (opcionális).** Ha a flottának van fő repója (a gyökerében a
generált CLAUDE.md, `fleet map render --root`), az önálló repó helyett az
ágens kerülhet annak egy almappájába. Az alapút továbbra is az önálló repó.
```bash
fleet new-agent <név> --in-repo <a fő repó gyökere>   # almappa + join + postcheck
```
A postcheck minden sora `ok` legyen, utána commit a fő repóban. Ilyenkor a
4. lépés (`fleet join`) kimarad, mert a parancs már elvégezte. A boxon minden
ágens saját sparse klónt kap, amelyben csak a gyökér-CLAUDE.md és a saját
mappája van kint, a testvérmappák nem:
```bash
git clone -q --no-checkout <a fő repó URL-je> ~/flotta-<név>
git -C ~/flotta-<név> sparse-checkout set --no-cone /CLAUDE.md /<név>/
git -C ~/flotta-<név> checkout -q
```
A registryben a `workdir` ekkor `%h/flotta-<név>/<név>`. Worktree-t az
ágensmappán belül ne hozz létre, mert megörökli a personát.

## 2. Agy (ha kell)
Kövesd a bootstrap eljárást: `WebFetch
https://raw.githubusercontent.com/lipi4242/mentat/v0.9.0/reference/initialization.md`
és hajtsd végre a repóban (AGENTS.md, brain/, intro-chat). Jegyezd fel a
verziót (a README-ben áll), a `fleet join --brain <verzió>` ezt teszi a
manifestbe.

## 3. Motor (ha kell)
```bash
~/src/mentat/engine/sync-to.sh "$PWD"        # vendorolt másolat + VENDORED.md
```
Aztán `entry.py` a gyökérben (a sablon a repó README-jében), egy `concerns/`
mappa, és `python3 entry.py --validate` zöld.

## 4. Flottatagság
```bash
fleet join "$PWD" --agent <név> --brain <v> --reducer <v>
```
Ez teszi be a `.claude/rules/fleet.md`-t, a `.claude/fleet.json`-t és a
plugin engedélyezését. Commitold.

## 5. Registry + kihelyezés (ha boxra kerül)
1. PR a registry-repódba (amire a `FLEET_REGISTRY` mutat): egy bejegyzés az
   `agents.json`-ban (`agent, unit, session, workdir, model, host, status,
   rc_name, proactive, loop_cmd, tick_period_s, tick_gate (kiadó ágensnél), telegram_bot, bridge,
   runbook`) és egy runbook `runbooks/<név>.md` (a runbook útvonala a
   registry könyvtárához relatív). Ez emberi jóváhagyású sáv.
2. A boxon, merge után: a registry-checkout frissítése (`git pull`), aztán
   ```bash
   fleet setup <név> --check  # nem ír; mi hiányzik (tmux, login, első indítás)
   fleet setup <név>          # validate → join → preflight → install → híd → plugin → reconcile → doctor
   ```
   Egy összefoglaló sorral zár (0 kész · 3 függő · 1 hiba + a javító parancs).
   A bot-token a `~/.config/<név>/telegram.env`-ben él (0600). Ha a unit nem
   lát Claude-logint: `fleet auth <név>` abban a shellben, ahol a claude be
   van jelentkezve. Leállítás/újraindítás csak `fleet stop|restart <név>`.
3. Az első tick megérkezéséig `fleet doctor` `pending`-et mutat; utána
   `armed`. Ha `stale` marad: a startup skill nem húzta fel a loopot.

## Mit ne
- Ne másolj motort kézzel egy másik ágensből (verziótlan másolat).
- Ne tedd a bot-tokent a repóba.
- Ne kapcsold be a telegram-plugint a repóban.
