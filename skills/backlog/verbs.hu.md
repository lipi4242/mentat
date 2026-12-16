# Todo-parancsok (0.8.3) — a `backlog` skill kézikönyve

`todo` = `python3 -m anytime_todo.cli` (a boxon: `mentat-todo`). Minden parancs JSON-t ír ki;
a `--json` mindenhol elfogadott, és vele a hiba is `{"error", "exit"}` alakban jön.
A `REF` egy teendő azonosítója, vagy ahol tétel illik, egy tételkulcs (`WEB-12`). A `--assignee`,
`--pm`, `--dev` és `--ball` handle-t vagy azonosítót kap; ismeretlen handle-re 2-vel lép ki,
és felsorolja a hasonlókat.

## Lezárás, halasztás, nyugta

| Parancs | Mit csinál |
|---|---|
| `todo task close REF --reason done\|obsolete\|done-elsewhere\|duplicate [--evidence kind:value] [--children close\|keep]` | LEZÁRJA, az ismétlődőt is (nem gördül tovább), és egy `[closed: reason]` kommentet hagy. Újrafuttatható: az `"already": true` azt jelenti, hogy már le volt zárva, és semmi nem íródik kétszer |
| `todo task done REF` | EGY előfordulás: az ismétlődő teendő továbbgördül, és kiírja a `rolled_to`-t |
| `todo task snooze REF --until ÉÉÉÉ-HH-NN --reason "<miért>"` | most nem: beállítja a `planned_date`-et, és egy `[snooze until D] miért` kommentet hagy. Azon a napon a sor `woke`-ként jön vissza |
| `todo ack REF [--note …]` | láttam, nincs teendő: egy `[ack]` komment; senkit nem ébreszt |
| `todo ack --batch SEQ,SEQ,…` | egy `bulk` sor: pontosan az `event_seqs`-ét add meg. Teendőnként egy `[ack]`; ha egy seq nem a tiéd, az egész parancs elutasít. A kurzort nem mozgatja: azt továbbra is a `changes --ack` teszi |
| `todo changes --ack <last_seq>` | eddig a seq-ig mindent elintéztél: a kurzor odalép |

Tételt nem így zársz vagy halasztasz: a CLI 2-vel lép ki, és megnevezi a tétel-parancsot
(PM: `item accept` / `item drop` / `item hold`; fejlesztő: `item submit` / `item handback`).

A `--evidence` alakja `kind:value`: `pr:<url>`, `commit:<sha>`, `mail:<message-id>`, `url:<link>`.

## Hivatkozások (refs) — egy teendő kapcsai a külvilághoz

Egy hivatkozás `kind:value`, a kind egyike: `case`, `mail`, `event`, `pr`, `url`, `brain`,
`source`; az értékben nincs szóköz. Szokás: `case:<handle>/<ügy-id>`, `mail:<message-id>`,
`event:<naptáresemény-id>`, `pr:<https url>`, `brain:<repó-relatív út>`, `source:<rendszer>:<id>`.

| Parancs | Mit csinál |
|---|---|
| `todo task new --title … --ref kind:value` | hivatkozás létrehozáskor; `source:` hivatkozással ugyanannak az újbóli importja a meglévő teendődet adja vissza (`deduplicated: true`) |
| `todo task ref REF --add kind:value … --remove kind:value …` | hivatkozások módosítása egy hívással |
| `todo task find-ref kind:value [--status open]` | a teendők, amelyeken rajta van; minden sorban egy `todo:<id>`, amit a külső oldal eltehet |
| `todo task close-ref kind:value --note "<miért>" [--reason …] [--include-due] [--dry-run]` | egy hívással lezár minden nyitott, sima, nem ismétlődő teendőt ezzel a hivatkozással. Kiírja a `closed` és `skipped` listát. A határidős teendőt kihagyja (`still open: deadline`), hacsak nincs `--include-due`: arról te döntesz. A `--dry-run` semmit nem ír |

Ha lezársz egy ügyet: `todo task close-ref case:<handle>/<ügy-id> --note "az ügy lezárult"`.

## Listák és nyugták

| Parancs | Mit csinál |
|---|---|
| `todo ball [--brief] [--changed acked] [--due-before D]` | a soraid; a `--brief` hozzáadja a `reason`-t (a skill 1. lépése) |
| `todo task list [--archived 0\|1] [--older-than NAP] [--changed-since SEQ] [--next-due-before D]` | teendők szűrővel |
| `todo item list [--stage …] [--all] [--older-than 30d] [--pr URL] [--brief]` | a kész és ejtett tételek rejtve, hacsak nincs `--all` vagy `--stage`; `--brief` = key, stage, age_days, pm, dev, title |
| `todo item receipt KULCS --pr URL [--merged REPO#N] [--deployed ok\|unknown] [--sha SHA]` | egy PR beérkezett: (egyszer) hozzákapcsolja, és egy `[receipt]` kommentet hagy. Újrafuttatva semmit nem ír (`"already": true`). A tétel marad, ahol van: a PM dönt |

## Kilépési kódok — mit teszel mindegyiknél

| Kód | Jelentés | Te |
|---|---|---|
| `0` | kész, vagy már kész volt | mész tovább |
| `1` | nincs ilyen, nem látod, vagy a szerver elutasította | olvasd el az üzenetet; javítsd a kérést, vagy szólj a gazdának; változatlanul ne ismételd |
| `2` | a parancsod hibás; semmi nem ment el | javítsd a parancsot |
| `3` | infrastruktúra: hálózat, hitelesítés, 5xx, vagy „the Admin … is older than 0.8.3” | a teendő maradjon nyitva, a következő tickben próbáld újra; ha tartós, egyszer szólj a gazdának (régi Adminhoz az ő telepítése kell). Sosem adod fel szó nélkül |
