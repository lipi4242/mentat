# Inicializálási Eljárás

Hajtsd végre sorrendben. **Addig nem vagy kész, amíg a 4. lépés nincs kész.** A BASE: `https://raw.githubusercontent.com/lipi4242/mentat/v0.9.4/`

## 1. lépés — A döntések egyetlen üzenetben

Egy üzenetben kérdezd meg, a FELHASZNÁLÓ nyelvén (az első üzenetéé, hacsak nem kért mást):
1. Hogy hívják, és tegezd vagy magázd?
2. Milyen nevet ad neked? Adj 3 rövid javaslatot (pl. Thufir, Morzsa, Kompasz), vagy választhat sajátot.
3. Kér-e proaktív motort (reggeli összefoglaló a lejáró ügyekről)? Ha igen: az időzónája (javasold a gépét: `date +%Z`), és csak ha már használ Mentat-todót: a todo-azonosítója (`--todo-owner`; ha nincs, hagyd ki: a telepítés kiírja, hogyan pótolható később).

Más kérdés most nincs; a mentést és az ellenőrzést az eszköz intézi. `--lang`: `hu`, ha magyarul ír, különben `en` (válaszolni akkor is az ő nyelvén válaszolsz). Git-azonosság: az eszköz a már beállítottat használja; csak ha nincs, akkor áll meg, és kéri a mentésein szereplő nevet és e-mail-címet (kitalált címet soha).

## 2. lépés — Telepítés egy hívással

```bash
curl -fsSL --fail-early --create-dirs -o ".mentat/bin/#1" "https://raw.githubusercontent.com/lipi4242/mentat/v0.9.4/reference/manifest/{mentat_manifest.py,mentat_rules.py,mentat_roles.py,mentat_role_files.py,mentat_cli.py,mentat_scaffold.py,mentat_scaffold_check.py,mentat_self_image.py,mentat_statusline.py,mentat_statusline_install.py,mentat_help.py,mentat-help.hu.md,mentat_skills.py,mentat_init.py,mentat_init_checks.py,mentat_init_inventory.py,mentat_init_os.py,mentat_init_parts.py,mentat_upgrade.py,mentat_upgrade_inv.py,mentat_upgrade_steps.py,mentat_upgrade_blocks.py,mentat_upgrade_onkep.py,mentat_upgrade_packs.py,mentat_news.py,mentat_offers.py,mentat_verify.py,mentat_dates.py,mentat_dates_text.py,mentat_dates_words.py,mentat_brain.py,mentat_brain_read.py,mentat_brain_ops.py,mentat_brain_types.py,mentat_brain_tipus.py,mentat_brain_tipus_cmd.py,mentat_brain_tipus_note.py,mentat_brain_tipus_adopt.py,mentat_brain_tipus_move.py,mentat_brain_tipus_life.py,mentat_brain_tipus_split.py,mentat_brain_tipus_suggest.py,mentat_web.py,mentat_serve.py,mentat_serve_proc.py,mentat_serve_run.py,mentat_secret.py,mentat_secret_scan.py,mentat_final.py,mentat_final_to.py,mentat_done.py,mentat_done_sched.py,mentat_contract.py,mentat_contract_store.py,mentat_contract_terms.py,mentat_contract_text.py,mentat_accept.py,mentat_accept_checks.py,mentat_accept_load.py,scaffold-meta.json,scaffold-agents.hu.md,mentat_caps.py,mentat_caps_check.py,mentat_caps_html.py,mentat_caps_ki.py,kepessegfa-map.html,mentat_caps_index.py,mentat_caps_napi.py,mentat_caps_own.py,mentat_caps_probe.py,mentat_caps_receipt.py,mentat_caps_ref.py,mentat_caps_search.py,mentat_caps_text.py,mentat_bugreport.py,mentat_bugreport_draft.py,mentat_bugreport_env.py,mentat_bugreport_gh.py,mentat_bugreport_redact.py,mentat_bugreport_names.py,mentat_contribute.py,mentat_contribute_base.py,mentat_contribute_gh.py,mentat_contribute_post.py,mentat_contribute_scope.py,mentat_contribute_text.py,mentat_terv.py,mentat_terv_schema.py,mentat_terv_io.py,mentat_terv_md.py,terv.html}" -o ".mentat/bin/capabilities/#1" "https://raw.githubusercontent.com/lipi4242/mentat/v0.9.4/reference/manifest/capabilities/{brain.json,contract.json,engine.json,google.json,suite.json,web.json}" -o ".mentat/bin/bekotes/#1" "https://raw.githubusercontent.com/lipi4242/mentat/v0.9.4/reference/bekotes/{szerep_guard.py,szerep_pin.py,szerep_rules.py,szerep_tiltott.py,szerep_git.py,szerep_bash.py,szerep_szavak.py,szerep_heredoc.py,szerep_olvaso.py,szerep_ut.py,szerep_kerelem.py,szerep_proba.py,szerep_lepesek.py,szerep_kint.py,szerep_engedely.py,szerep_hook.py,szerep_dontes.py,szerep_kapu.py,szerep_kapu_db.py,szerep_kapu_kepesseg.py,szerep_kapu_id.py,szerep_kapu_iras.py,szerep_kapu_szerver.py,szerep_kapu_fut.py,szerep_stop.py,szerep_kuldes.py,szerep_prompt.py,szerep_kapu_inline.py,szerep_szoveg.py,szerep_start_sched.py,szerep_ujdonsag.py,szerep_csakolvas.py,szerep_letoltes.py,szerep_kapu_final.py,szerep_kapu_git.py,szerep_id.py,szerep_id_bash.py,szerep_id_celgep.py,szerep_id_elsofel.py,szerep_id_halozat.py,szerep_id_javaslat.py,szerep_id_felhasznaloi.py,szerep_naplo.py,fajlszuro.py,bekotes.py,szerepek.py,szerep_onkep.py,szerep_onkep_frissit.py,blokk.py,check.py,elokeszit.py,hely.py,hivatkozas.py,klon.py,korlatozott.py,leltar.py,memoria.py,olvas.py,olvas_szerep.py,osszefoglalo.py,szuro.py,szuro_kor.py}" -o ".mentat/bin/bekotes/szerepek/#1" "https://raw.githubusercontent.com/lipi4242/mentat/v0.9.4/reference/bekotes/szerepek/{asszisztens.hu.md,backlog-manager.hu.md,consultant.hu.md,fejleszto.hu.md,kiado.hu.md}" -o ".mentat/bin/bekotes/#1" "https://raw.githubusercontent.com/lipi4242/mentat/v0.9.4/reference/manifest/{mentat_roles.py,mentat_manifest.py,mentat_rules.py,mentat_self_image.py}" -o ".mentat/bin/skills/#1" "https://raw.githubusercontent.com/lipi4242/mentat/v0.9.4/skills/{develop/SKILL.hu.md,subagent/SKILL.hu.md,status-mentat/SKILL.hu.md,backlog/SKILL.hu.md,backlog/ac-form.hu.md,backlog/verbs.hu.md,model-mentat/SKILL.hu.md,bug-report/SKILL.hu.md,contribute-fix/SKILL.hu.md,terv/SKILL.hu.md}" -o .mentat/bin/release.json "https://raw.githubusercontent.com/lipi4242/mentat/v0.9.4/release.json" && python3 -I .mentat/bin/mentat_init.py --lang hu --user "<név>" --address <tegez|magaz> --agent "<ügynök neve>" --base https://raw.githubusercontent.com/lipi4242/mentat/v0.9.4/ [--engine --tz <időzóna> [--todo-owner <a tulajdonos todo-azonosítója>]]
```

A kimenetet mondd el röviden, saját szavaiddal (az utolsó sor nélkül): mit talált a mappában, mi került az első commitba, és hogy a nem commitolt változásaihoz nem nyúltál; aztán kérdezd meg, mi legyen velük. `MENTAT-INIT HIBA: …` → az az egy dolog a teendő: mondd el, javítsd, futtasd újra ugyanazt; kivétel, ha a letöltés nem egyezik a kiadással: akkor csak azt tedd, amit az üzenete mond. Nincs `python3` vagy letöltési hiba: `reference/initialization-background.hu.md`.

## 3. lépés — Bemutatkozó beszélgetés

WebFetch-eld és futtasd: `https://raw.githubusercontent.com/lipi4242/mentat/v0.9.4/reference/intro-chat/intro-questions.hu.md` — egyszerre egy kérdés; a név és az ügynök neve már megvan. A brain-dump demót ne hagyd ki: az az aktiváló esemény.

- Entitás (ügy, ember, teendő, döntés, brain dump, konnektor): `python3 .mentat/bin/mentat_brain.py new <típus> "Cím" [--due ÉÉÉÉ-HH-NN]` — kitölti a sablont, kiírja az útvonalat. Sablont ezekhez ne olvass. Az első ügynél szabd a FELHASZNÁLÓra az `agy/cases/_meta.md` definícióját.
- A válaszokkal cseréld le az `AGENTS.md` maradék két `<… TBD>` helyőrzőjét (munka; stílus) egyetlen szerkesztéssel. `mentat:managed` blokkon belül ne írj.

## 4. lépés — Mentés

Előbb az egy upstream-hozzájárulási kérdés: töltsd le a `https://raw.githubusercontent.com/lipi4242/mentat/v0.9.4/reference/upstream-contribution.hu.md` fájlt, tedd fel úgy, ahogy írva van, és a választ írd el a benne megadott paranccsal. Friss agyban a kulcs még nincs ott, ezért itt mindig kérdezz.

`python3 .mentat/bin/mentat_scaffold.py --lang hu --commit && python3 .mentat/bin/mentat_scaffold.py --lang hu --check` — az `OK` sor nélkül nem vagy kész: amit hiányként ír, javítsd, és futtasd újra. Remote-ot ne adj hozzá, ne pusholj.

## 5. lépés — Remote control és az első ajánlatok

Ajánld fel; a `/rc`-t a FELHASZNÁLÓ gépeli be (a sessiont a Claude-fiókjához köti: asztali app, web, telefon). Ha nem indul, egy mondatban mondd el, hogy később visszatérhet rá.

Utána az első napra szóló ajánlatok: `python3 -I .mentat/bin/mentat_offers.py --lang hu --first`. `NONE` esetén hagyd ki. Különben töltsd le a `https://raw.githubusercontent.com/lipi4242/mentat/v0.9.4/reference/optional-parts.hu.md`-t, és csak az `OFFER` sorokra kövesd a 3. részét, egy üzenetben. A Home-nál ebben benne van a kérdés, hol nyíljon meg; a nem is jó válasz.

Végül egy mondat a biztonságról: az egész emlékezete ez az egy mappa, tehát egy lemezhiba elviszi. Ajánlj másolatot a gépen kívülre: **privát** repót (az igenje után te állítod be; nyilvánosat soha), vagy a gép saját mentését, ha ezt a mappát is viszi. A nem is jó válasz; igen nélkül ne adj hozzá távoli repót.

## A befejezés után

Top-down összefoglaló: az agy kész, az első commit, a motor, remote control be / kihagyva, Home bekapcsolva (a címével) / kihagyva. A **subagentek** és a **fejlesztési folyamat** skillként futnak (`skills/subagent`, `skills/develop`; `skills/status` a telepített elemeket mutatja).

Zárd így: *„Mostantól szólj, ha valamit érdemes elmenteni (commitolni) — vagy én ajánlom fel."*
