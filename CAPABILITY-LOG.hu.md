# Képesség-napló

A `capability-log.json`-ból generált fájl, kézzel ne írd.

## 0.9.4 (2027-01-02)

### Memória és tudás

- A klónozott repó nem hoz utasítást. A `CLAUDE.md`, az `AGENTS.md`, a `.claude/` és az `.mcp.json` kimarad, hacsak a forrásnál nem állítasz be `utasitasok: true`-t. (Javult: `takeover`)

### Proaktivitás és ütemezés

- Háttérben futó ütemezés Windowson. A motor Windowsra is telepíthető, és óránként fut, amíg be vagy jelentkezve, ablak és rendszergazdai jog nélkül. Windows Serveren kipróbálva, otthoni Windows 11-en még nem. (Bővült: `engine.schedule`)
- Az idegen szöveg adatként érkezik. A bekötött forrásokból jövő címek, fájlnevek és commit-tárgyak megtisztítva, megjelölve érkeznek. Ha van bizalmi lista, a rajta kívüli ember teendőjének szövegét az asszisztens nem látja, az ébresztő sorban sem. (Javult: `engine.todo`, `engine.core`)
- A token csak oda megy, ahová beállítottad. A teendő- és ügykezelő eszközök a tokennel nem követnek átirányítást, és titkosítatlan címre a nyilvános hálón nem küldenek semmit. (Javult: `engine.todo`)
- Az archivált lista hallgat. Az asszisztensek nem kapnak jelzést arról, ami egy archivált lista alatt van. Újranyitáskor minden visszajön. (Javult: `engine.todo`)
- Az indulás nem ismétli az ütemezett kört. Linuxon a kettő ugyanabban a pillanatban kiadhatta ugyanazt a munkát. (Javult: `engine.schedule`)

### Biztonság és kontroll

- Induláskor megnevezi, mi új, ami magától fut. Az új vagy megváltozott parancsot, segédágenst, skillt, hookot vagy MCP-szervert a következő induláskor megnevezi. Amiről az asszisztens nem tudja, honnan jött, azt nem használja, és szól róla. (Új: `guard`)
- Az őrök minden parancsfuttatást látnak. Ami az egyik eszközben megállt, egy másikon (Monitor, PowerShell) átmehetett. Most minden parancsot futtató eszközre ugyanaz a szabály áll, és az útvonal ott számít, ahová tényleg vezet. (Javult: `guard`)
- Csak a te válaszod számít igennek. Az őr csak arra a hívásra jegyez fel hozzájárulást, amiről téged kérdezett. Ha egy másik Claude kikapcsolt védelemmel indulna, előbb téged kérdez. (Javult: `guard`)
- A titok-őr több olvasási módot ismer. Felismeri a kulcsfájlt a parancsok többi alakjában is, több belépőfájlt ismer, és azokat a programokat is, amelyek kiírják a tokenjüket. Kevesebb olyan fájlt állít meg, ami csak hasonlít egy kulcsra. (Javult: `guard`)
- A címed nem megy más tárolójába. Az identitás-kapu minden GitHub-tárolót és Google-tárhelyet a tiédnek vett. Most kérdez, mielőtt az e-mail-címed más tulajdonoséba kerülne, akkor is, ha a valódi célt proxy vagy fejléc takarja. (Javult: `guard`)
- Az eszközök nélküli asszisztens megjavítja magát. Egy másik gépre húzott `git pull` után az őr megvolt, az eszközei nem, és az asszisztens megállt. Most tudja a két lépést. A félbemaradt frissítés is megmondja, hogyan tovább, és hogy semmit nem kell visszaállítani. (Javult: `guard`)

### Működés és rugalmasság

- Modellválasztó, ami végigvezet. Kérd meg az asszisztenst, hogy váltson modellt: megmutatja, mi fut most, hová vagy belépve, és a modelleket a mért eredményükkel és az árukkal. A belépés a szolgáltató saját oldalán megy, kulcs nem jut át az asszisztensen. Ha az új modell nem válaszol, a régi áll vissza. (Bővült: `mentat.model`)
- `model-mentat` és `status-mentat`. A Claude Code saját `/model` és `/status` parancsa eltakarta a miénket. A két skill új nevet kapott; a frissítés a régi mappát törli, kivéve, ha átírtad. (Javult: `mentat.model`, `mentat.status`)
- Szól, ha az emlékezetéről nincs másolat. Beállításkor az asszisztens privát másolatot ajánl az emlékezetéről a gépen kívülre. Amíg nincs ilyen, az állapota kiírja. (Új: `mentat.status`)
- Az idegen szöveg adatként érkezik. A bekötött forrásokból jövő címek, fájlnevek és commit-tárgyak megtisztítva, megjelölve érkeznek. Ha van bizalmi lista, a rajta kívüli ember teendőjének szövegét az asszisztens nem látja, az ébresztő sorban sem. (Javult: `fleet`)
- A Telegram-híd megmondja, kitől jön a szöveg. A továbbított szöveg jelölve érkezik, és egy továbbított „igen” nem dönt el semmit. Név nem utánozhat más feladót. Idegen nevét és szövegét nem őrzi meg. Az engedélykérés kimondja, hogy magát a parancsot nem mutatja. (Javult: `fleet`)
- A token csak oda megy, ahová beállítottad. A teendő- és ügykezelő eszközök a tokennel nem követnek átirányítást, és titkosítatlan címre a nyilvános hálón nem küldenek semmit. (Javult: `fleet`)
- A szerverfrissítés megnézi, ki készítette a kiadást. A váltás előtt összeveti a kiadás aláírt igazolását, és megáll, ha nem egyezik. Ehhez belépett `gh` kell a szerveren; nélküle kiírja, hogy nem tudta ellenőrizni. (Új: `fleet`)
- Az ágens csak a saját kulcsaival indul. Egy szerveren az ágensek az elsőként induló kulcsait is megkapták. Egy közös fiókban a fájljaikat továbbra is olvashatják. (Javult: `fleet`)
- Mentat Admin: zártabb oldalak, korlátok, biztonságosabb visszaállítás. Más oldal nem ágyazhatja be a lapokat, és nem futtathat bennük kódot. Egy hívás legfeljebb 1 MB, egy import 10 MB. A nem illő mentést még írás előtt visszautasítja. (Javult: `admin`)
- Az archivált lista hallgat. Az asszisztensek nem kapnak jelzést arról, ami egy archivált lista alatt van. Újranyitáskor minden visszajön. (Javult: `admin`)
- Az eszközök nélküli asszisztens megjavítja magát. Egy másik gépre húzott `git pull` után az őr megvolt, az eszközei nem, és az asszisztens megállt. Most tudja a két lépést. A félbemaradt frissítés is megmondja, hogyan tovább, és hogy semmit nem kell visszaállítani. (Javult: `mentat.init`)
- A szerver elvégzi a kör utáni lépéseket. Az ötperces ellenőrzés kihagyta az utolsó lépéseit: a frissítéskor épp dolgozó ágensek befejezését és a lemaradt kiadás jelzését. Az új ágens sem áll meg többé a Claude Code első indításkor feltett kérdésénél. (Javult: `fleet`)

## 0.9.3 (2026-12-28)

### Biztonság és kontroll

- Frissítés után kevesebbet kér az asszisztens. Ha egy mappa egy része már nyitva van, nem javasolja az egész elkérését, nem kér olyan helyet, ami nincs ezen a gépen, és az őr engedi letölteni az újdonságok listáját. (Javult: `guard`)

### Működés és rugalmasság

- Egy rövid ellenőrzés nem foglalja el az ágens helyét. A frissítés memória-próbáját a szerver az ágens saját beszélgetéseként jegyezte fel, és a következő újraindítás azt folytatta. Most csak az ágens saját beszélgetését jegyzi fel. (Javult: `fleet`)
- Nincs többé téves „nem jutott el hozzám”. Mielőtt a Telegram-híd újraküld egy üzenetet vagy elveszettnek jelenti, az ágens többi beszélgetésében is megkeresi. (Javult: `fleet`)
- A csatlakozás nem ad második ütemezést. Akinek a saját beszélgetése tartja az ütemezését, az egy óránkénti időzítőt is kapott mellé, így kétszer futottak a körei. Most a saját ütemezése marad az egyetlen. (Javult: `fleet`)
- A verziótörténetben ott vannak a dátumok. A képességnaplóban minden kiadott verziónál az állt, hogy még nem jelent meg. (Javult: `mentat.status`)

## 0.9.2 (2026-12-28)

### Memória és tudás

- Akinek már van munkája, azt a frissítés nem nevezi át. A frissítés már nem nevez minden 0.5 előtti asszisztenst személyi asszisztensnek. Azt a munkát tartja meg, amit a saját szövege leír, amíg szerepet nem adsz neki. (Javult: `takeover`)

### Biztonság és kontroll

- A terv már az igened előtt megmutatja, mit állítana meg az őr. Megnevezi a Claude Code mappán kívüli jegyzeteit is, hogy előbb át lehessen másolni őket, és megáll, ha az asszisztens elveszítené a Telegram-hídját. (Bővült: `guard`)
- Mindkét őr ritkábban riaszt tévesen. Négy ágens legutóbbi lépésein újrajátszva a titokőr 304 helyett 245 lépést állított meg, és semmi olyat, amit eddig átengedett. A szerep-őr már nem nézi a saját átírásának, ha egy jegyzet után Mentat-eszköz fut. (Javult: `guard`)

### Működés és rugalmasság

- A titokőr más eszközök belépési fájljait is lezárja. A gh, az npm, a docker, a wrangler, az rclone, a PyPI és a netrc elmentett belépése nem olvasható, nem másolható és nem kereshető. A projekt saját .npmrc fájlja nyitva marad. (Javult: `fleet`)
- Mentat Admin: négy ismert sérülékenység lezárva. A react-routerben voltak, amely most 7.18-as. Az oldalak és a címük nem változott. (Javult: `admin`)

## 0.9.1 (2026-12-24)

### Biztonság és kontroll

- Az őr ritkábban riaszt tévesen. A session saját ideiglenes mappája nyitva van. A heredocba írt szöveget (levél, jegyzet, commit-üzenet) az őr nem olvassa parancsnak, a szkriptet továbbra is. Egy megjegyzés nem takarja el az utána jövő sorokat, az egyszerű shell-változókat követi, a curl -G és a -X GET pedig lekérdezésnek számít. (Javult: `guard`)
- Egy kérdés tartósan megnyit egy mappát. Ha az asszisztensnek a saját mappáján kívül kell egy hely, egyszer kérdez, négyjegyű kóddal. Csak a te kódos válaszod nyitja meg, olvasásra, hacsak a kérdés nem írást kért, és később vissza is zárható. (Bővült: `guard`)
- A frissítés megmutatja, mit állítana meg az őr. Frissítés után az asszisztens végigjátssza az őrön a saját legutóbbi lépéseit. Közben semmit nem futtat és nem ír, a munkájához kellő helyeket pedig egyetlen üzenetben kéri el. (Bővült: `guard`)

### Működés és rugalmasság

- Egy jegyzetmappa, és a szerveres asszisztens is a teljes frissítést kapja. A 0.5 előtti asszisztens megtartja a meglévő jegyzetmappáját, nem kap mellé egy üreset. A szerveren futó asszisztens is megkapja az agyát és az újdonságokat a fleet box-upgrade után. (Javult: `mentat.status`)
- Home Cloudflare-en át: még egy jog kell a kulcshoz. Az útmutató és a hibaüzenet most már a Zone (olvasás) jogot is felsorolja. (Javult: `home`)

## 0.9.0 (2026-12-24)

### Proaktivitás és ütemezés

- A teendőparancsok Windowson is működnek. Windowson eddig minden teendőparancs elutasította a kulcsfájlt, és egy ékezetes betű leállíthatta. Macen és Linuxon nincs változás. Háttérütemezés Windowson továbbra sincs. (Javult: `engine.todo`)

### Munkavégzés és projektek

- Több asszisztens dolgozhat egy projekten. Az egy gépen és egy repóban futó Claude Code-, Codex-, Pi- és OpenCode-munkamenetek feladatot és útvonalat foglalnak, kérdeznek egymástól, átnéznek egy pontos commitot, és átadják a feladatot. Egy eltűnt munkamenet feladata csak a gazda szavára kerül máshoz. A tábla megállapodás, nem zár, és egy másik munkamenet jóváhagyása sosem engedély a merge-re vagy a kiadásra. (Új: `board`)

### Biztonság és kontroll

- Három új AI-program: Codex, Pi és OpenCode. A Home a Codex, a Pi és az OpenCode nyitott munkameneteit is mutatja, és azt is, be vannak-e jelentkezve; a közös munkatáblához mindhárom csatlakozhat. A Pibe és az OpenCode-ba egy parancs telepíti a titok- és az azonosság-kaput, a --check pedig megmondja, be vannak-e kapcsolva; a Codex ezeket még nem kapja meg, és Windowson még nem működnek. Ha a kapuk nem töltődnek be, az OpenCode hibát mutat, és nélkülük fut tovább, a Pi el sem indul. A memória, a szerepek, a Telegram és a flotta továbbra is a Claude Code-ban fut. (Új: `guard.harness`)
- Egy hibás szerepőr nem zárja ki az ágenst. Ha az őr nem tudja, melyik szerep érvényes, az ágens a saját mappájában olvashat és üzenetet küldhet. Ha az őr saját fájljai hiányoznak, csak a leírt letöltő sor megy át. A fleet doctor a hibát a javításával együtt mutatja. (Javult: `guard`)
- Kevesebb elakadás az átírható parancsoknál. A cd utáni írást és az ellenőrizetlen változót tartalmazó rm parancsot a hook azonnal, a pontos átírással utasítja el, így az ágens magától továbbmegy. A titok-kapu ritkábban tilt tévesen, és megmondja, mit tegyen helyette. (Javult: `guard`)

### Működés és rugalmasság

- Home: egy oldal, ahol látszik, ki min dolgozik. A saját gépeden futó oldal mutatja a munkacsomagokat a rajtuk dolgozó ágensekkel, az összes ágenst, a gépeket és a backlogot, mindegyiket saját oldallal. Csak ezen a gépen érhető el; Tailscale-lel vagy Cloudflare-rel a gazdája kívülről is megnyithatja, a fiókok oldala nélkül. Csak azt írja, amit a gazdája ott megtesz, és amit egy program nem jelent, az ismeretlenként látszik. (Új: `home`)
- A frissítés elmondja, mi az újdonság, és mit kapcsolhatsz be. Frissítés után az ágens elmondja, mi változott az előző verziód óta: amit te is észreveszel, és ami a háttérben segíti. Utána felajánlja azokat a választható részeket, amelyek a gépedre illenek, például a Home-ot, és megkérdezi, hol nyíljon meg: csak ezen a gépen, Tailscale-en vagy Cloudflare-en át is, vagy sehol. A nemet megjegyzi. (Bővült: `mentat.status`)
- A frissítés megáll, mielőtt elrontaná a saját csomagodat. Ha egy saját csomagod nem fogadja az új motort, a frissítés semmin nem változtat, megnevezi a fájlt, és megmondja, mit írj bele. Pótolja azt a szerepfájlt is, amelyet a mentat.json felsorol, de a mappából hiányzik; meglévőt nem ír felül. (Javult: `mentat.status`)
- Barátságosabb engedélykérés Telegramon, és nincs némán levágott üzenet. Az engedélykérés közérthetően írja le, miről van szó, két gombbal, és egy válasz nem juthat el egy későbbi kéréshez. A Telegram által levágott üzenetet a híd megjelöli, és elkéri a folytatását. A delivery.mjs --events szöveg nélkül sorolja fel az üzeneteket és a reakciókat. (Javult: `fleet`)
- A riasztás megmondja a teendőt, és kevesebb jön. A riasztás közérthető, és egy beírható mondattal zárul; a teendő nélküli újraindítás és promptváltozás csak a naplóba kerül. A fleet doctor pirosat jelez, ha egy futó ágensnél idegen, titoknak látszó változó van; nevet ír ki, értéket soha. (Javult: `fleet`)

## 0.8.3 (2026-12-16)

### Memória és tudás

- A Linear-import elhagyható, örökölt út. A flotta a saját munkáját a teendőlistában vezeti; a leírások és a példák már nem ajánlják a Lineart vagy a TickTicket, és a bekötés a Linear-exportot csak opcionális forrásként kezeli. Aki a Linearről költözik, annak az import továbbra is működik. (Javult: `takeover`)

### Proaktivitás és ütemezés

- A tick megmondja az ágensnek, mi vár rá a listán. Amit más módosított, ami döntésre vár, és aminek lejárt a halasztása, az a következő tickben jön; a lejárt, elhanyagolt és kész gyerekű sorok naponta egyszer (alapból 7 órától), legfeljebb öt döntés és három konténer, a leginkább lejárttal kezdve; a félbehagyott piszkozatok hetente egyszer, csendes órákban pedig csak az átnézésre várók. A todo ball --brief ugyanezt mutatja; aki nincs a bizalmi listán, annak a sora cím és lista nélkül érkezik, és egy elhasalt futás után a sorok újra jönnek. (Bővült: `engine.todo`)
- A lezárás, a halasztás és a nyugtázás valódi parancs lett. A task close indokkal és bizonyítékkal lezár egy teendőt, az ismétlődőt is; a task snooze indokkal egy későbbi napra teszi; az ack --batch egyben nyugtáz egy sor hasonló eseményt; az item list és az item receipt a backlog-tételeket és a PR-jaikat követi. Az újra lefuttatott lezárás, halasztás vagy csoportos nyugta semmit nem ír kétszer. Minden parancs és a mentat-todo burkoló ugyanazzal a szabállyal lép ki 0, 1, 2 vagy 3 kóddal; a 3 azt jelenti, később próbáld újra (nem elérhető, nincs beállítva, túl régi, 401, 408, 425, 429 vagy 5xx). Minden parancs --help-je mutatja a kódokat, és mindegyik elfogadja a --json kapcsolót. A tick --mark ismeretlen névnél rögzíti a jelet, de nem írja ki, hogy kész: hasonló neveket javasol, és 1-gyel lép ki. (Bővült: `engine.todo`)
- Egy teendő a külvilágra mutathat, és onnan zárható. A task ref egy ügyhöz, levélhez, naptáreseményhez, PR-hoz, URL-hez, agyjegyzethez vagy forrásrekordhoz köti a teendőt; a find-ref megkeresi a hivatkozás mögötti teendőket; a close-ref egy hívással, a szerveren lezár minden nyitott, nem ismétlődő teendőt, amelyen rajta van, a határidőset pedig csak külön kérésre. (Bővült: `engine.todo`)
- Javítások a motorban. A futási terv, az összefoglaló és a nyugta csak a tulajdonosa számára olvasható, egy ügy agyhivatkozásával nem lehet a repón kívülről olvastatni, a find-chat --save csak engedélyezett csevegést ment el, egy jövőbe mutató időbélyeg nem nyújtja meg a 24 órás tartást, és a status szól, ha a todo be van állítva, de a csomagja nincs betöltve. (Javult: `engine.core`, `engine.cases`)

### Munkavégzés és projektek

- A backlog skill szabályt ad a vállalásokra. Minden vállalás abban a pillanatban teendő lesz, a kész munkát ugyanabban a körben, bizonyítékkal zárja le, a neki szóló kommentre válaszol vagy nyugtáz, és egy teendő kommentjei az ágensek közti csatorna. A parancs-kézikönyv és az elfogadási űrlap a skill mellé települ. (Javult: `backlog`)

### Működés és rugalmasság

- A teendőlista többet válaszol magától. A GET /tasks szűr archiváltságra, korra, az eseménysor egy pontja óta történt változásra, határidőre és hivatkozásra, és minden sor hozza a következő határidejét, a listáját, az utolsó eseményét és azt, hány gyereke nyitott még; a haladás csak a kérdező által látható gyerekeket számolja, és egy teendő részletei is csak azt a gyereket, szülőt és függőséget mutatják, amit a kérdező olvashat. Az importált tételek öröklik a projektjük PM-jét, az eseménysor megnevezi, ki lépett, és egy tétel a PR-ja alapján is megtalálható. (Bővült: `admin`)
- Amit nem olvashatsz, az sehol nem látszik. Ha egy írás olyan teendőt nevez meg, amelyet a kérdező nem olvashat, 404 a válasz, pontosan mint egy nem létezőnél, még a verzióellenőrzés előtt; az olvashatatlan szülő azonosítója minden válaszban és az eseménysorban is üres, szülőként megnevezve pedig úgy felel, mintha nem létezne. Minden teendő és tétel megmondja, ki írta utoljára a szövegét, és bizalmi listával a listán kívüli által létrehozott vagy átírt sor minden todo-parancs kimenetében visszatartva jelenik meg, nem csak a tickben; az ágens a gazdájára hagyja. A close-ref ötvenes lapokban dolgozik, az agyhivatkozás csak a repón belüli .md út lehet, a lezárás bizonyítéka pedig egyetlen kind:value elem. (Javult: `admin`)
- Egy meglévő teendőlista terv szerint rendbe tehető. Az admin worker scripts/todo-tidy.mjs szkriptje megtervezi a takarítást: listafej-előtagok, ismétlődő listák és tételek, a leírások brain: sorai agyhivatkozásként, és kérésre a projekt PM-je; a régóta lejárt ismétlődőket és a lezárt szülő alatti nyitott teendőket csak jelenti. A tervet egy ember alkalmazza, automatikus mentés után. (Bővült: `admin`)
- Szigorúbb flotta. Unitnév vagy környezeti érték nem csempészhet sort vagy útvonalat a systemd-unitba, az alapellenőrzés lassú mintája újra lineáris, a képesség- és ágensszonda nem futtat git statust, a box-upgrade békén hagyja más eszköz karbantartási zárját, és az összegzése minden kihagyott ágenst megnevez: miért maradt ki, és mi fejezi be. A fleet parancsainak és kapcsolóinak van súgója (a login, a secrets, a plugin és az incident később). Az admin flottanézetében a todo-tükör csak valódi változáskor ír eseményt, az elakadt eredmények auditja pedig műveletenként egyszer számol, ellenőrzi az azonosítót, és óránként korlátos. (Javult: `fleet`, `admin`)

## 0.8.2 (2026-12-14)

### Proaktivitás és ütemezés

- Szerverszintű bizalmi lista a todo pluginhoz. A ~/.config/todo/trusted adja meg, ki adhat munkát az egyes ágenseknek; a fleet todo-trust check mutatja a listákat és próbálja a szűrést, a set dry-runnal és nyugtával írja. (Bővült: `engine.todo`)

### Biztonság és kontroll

- A kiadás közli a provenance-t és egy aláírt SBOM-ot. Minden kiadás mellett ott az SLSA-provenance .intoto.jsonl-ként a Sigstore-bundle mellett, és minden függőség SPDX SBOM-ja. (Javult: `contract`)

### Működés és rugalmasság

- A lejáró Claude-login előre, boxonként egyszer jelez. Minden reconcile-kör fiókonként egy ítéletet ad a login saját élettartamából; fiókonként egy üzenet 3 nappal előtte, és a launcher eldobja az örökölt tokent, így a fleet login hat. (Javult: `fleet`)
- A kihagyott frissítés magától befejeződik, a lemaradt box jelez. A reconcile befejezi a box-upgrade által kihagyott ágenseket, körönként egyet; a 24 órája lemaradt box 3 naponta egy üzenetet küld; a később bukó postcheck egyszer visszaállítja az előző unitot. (Javult: `fleet`)
- Az admin elutasítja a más oldalról jövő írást, és kliensenként korlátozza a belépést. A sütivel hitelesített írásnak engedélyezett originről, JSON-törzzsel kell jönnie; a belépési korlát a Pages-proxy mögötti valódi klienst számolja. (Javult: `admin`)
- A prompt-változás figyelő nem nézi a Claude Code rejtett skill-mappáit. A plugin-frissítés utáni skills/.trash/ és más pontos mappák fájljai nem prompt-változások; megszűnt a doctor hamis pane-őr riasztása a Claude Code 2.1.340-en. (Javult: `fleet`)
- Több ágens élhet egy flotta-repóban. A fleet new-agent --in-repo almappába tesz ágenst, a boxra ritkított checkout viszi; a map check elkapja a gyökérblokk kézi szerkesztését, az audit jelzi az ágensmappán belüli worktree-t. (Bővült: `fleet`)
- Biztonságosabb írások, kisebb javítások. Zárolt, újraolvasó írás a ~/.claude.json-ba, 300 mp-es parancs-időkorlát, megtartott helyi fleet.md, visszaállítható fleet drill, valódi /mentat súgó, erősebb hibajelentés-takarás és érthető Linear 401-üzenet. (Javult: `fleet`)

## 0.8.1 (2026-12-09)

### Működés és rugalmasság

- A prompt-változás figyelő nem árasztja el a Telegramot. A Claude Code skill-szinkronjának könyvelő fájljai nem számítanak prompt-változásnak, és a csak-jelzés változásról boxonként egy üzenet megy, nem ágensenként és nem minden billenéskor; 7 nap után ismétel. (Javult: `fleet`)

## 0.8.0 (2026-12-08)

### Munkavégzés és projektek

- Élő terv-oldal egy nagy, fontos feladathoz. A terv skill eldönti: delegálás vagy fókusz; fókusznál terv-artifactot vezet elfogadási kritériumokkal fában, fázisokkal és lépésekkel, review-val és döntésnaplóval, plan.json tükörrel; amit az oldalon átírsz, azt az ágens is látja. (Új: `terv`)

### Működés és rugalmasság

- Egy saját javítás visszaküldése a Mentatnak, ha kéred. Csak igenre kapcsol be; ha az ágens a Mentat egy szállított fájlját javítja, hibajegyet vagy javító PR-t ajánl a saját GitHub-fiókodról, kitakarítva, minden alkalommal tiszta igen után, naponta legfeljebb kettőt. (Bővült: `mentat.status`)
- A szerver titok-leltára nem fejthető vissza, és egyetlen titok-írás sem követ linket. A leltár a box sójával számolt HMAC-SHA256-ot tárol (schema 2, a régi sorok mentéskor újraszámolódnak, hibás sónál a scan megáll); minden titok-, nyugta-, jóváhagyás- és token-írás mappánként, symlink követése nélkül megy. (Javult: `fleet`)
- Az új kiadó ágenstől megkérdezzük, milyen gyakran nézze a sort. A new-agent a három tick-kapu preset egyikét kérdezi (rendszeres, mérsékelt, reggel és este); az üres ellenőrzés nem futtat modellt. (Javult: `fleet`)
- Egy vendég egy megnevezett Telegram-csoportban beszélhet az ágenssel. TELEGRAM_GUEST_GROUPS (híd 2.4.0): egy nem allowlistes ember csak a hozzá rendelt csoportban beszélhet az ágenssel, DM-ben soha; a sorain (guest) jelölés; abban a csoportban minden üzenet @-említés nélkül is eljut az ágenshez. (Javult: `fleet`)

## 0.7.0 (2026-11-26)

### Memória és tudás

- Saját entitástípusok. Egy típus egy fájl az agyban (mezők, mappa, sablon); type add/adopt/edit, new <típus>, find --type, a due és a check ismeri; a type suggest, collect, rename, merge és split az aggyal együtt fejleszti a típusokat. (Új: `brain.types`)
- Az ágens tudja, ki ő: önkép az AGENTS.md elején. Egy generált self-image blokk (név, szerepek, az önkép-fájl) áll az AGENTS.md elején, a saját szöveged alatta marad; a kiadás csak a sosem módosított szerep-önképet cseréli. (Javult: `takeover`)

### Proaktivitás és ütemezés

- Ütemezett futás a Macen, és pótlás a session indulásakor. A setup --install macOS-en óránkénti LaunchAgentet tesz fel; ütemező nélkül minden új session egy tick --once-t futtat; a tick --render az akciók promptját írja ki. (Bővült: `engine.schedule`)
- A senki által nem futtatott akció nem tűnik el némán. Egy csomag megnevezheti a saját végrehajtóját; a senki által fel nem vett akció unhandled a last-tick.json-ban és az anytime_engine last kimenetében, a tick pedig 3-mal zár. (Javult: `engine.last`, `engine.core`)
- A nem megbízható szöveg adatként jut el az ágenshez, vagy sehogy. A közös tár szövege tisztítva, vágva, adatként keretezve megy a promptba; bizalmi listával a mások által létrehozott vagy átírt todo és ügy csak értesítés; a friss telepítés kitölti a listát. (Javult: `engine.todo`, `engine.cases`)

### Munkavégzés és projektek

- Az agy skilljei a projektedbe települnek. A hat skill egyszer, natív Claude Code skillként települ a .claude/skills alá, a kiadás hash-eivel ellenőrizve; a kézzel átírt skill megmarad. (Javult: `develop`)
- Todo-tár: az ágens csak azt írja és olvassa, amiben érintett. Objektum-szintű írási szabályok, egy tételen nem lehet ugyanaz a PM és a dev, érintett-alapú olvasás, a többire 404, és a changes csak a saját folyam. (Javult: `backlog`)

### Biztonság és kontroll

- Hat standard szerep, consultant-sablon és saját szerep. Asszisztens, fejlesztő, consultant, product manager, kiadó ágens és flottamenedzser egy szerep-térképen; a roles --install elutasítja a fájl és sablon nélküli szerepet; a friss telepítés hozza a szerep-eszközöket. (Bővült: `roles`)
- Az ágens tudja, ki ő: önkép az AGENTS.md elején. Egy generált self-image blokk (név, szerepek, az önkép-fájl) áll az AGENTS.md elején, a saját szöveged alatta marad; a kiadás csak a sosem módosított szerep-önképet cseréli. (Javult: `roles`)
- A Mentat Windowson is települ és fut. Mindenhol UTF-8 és LF, a Git Bash a git.exe mellől is megvan, a Windows-utak a szerep-őr határában, és a telepítés meg a frissítés felteszi a tzdata-t. (Javult: `guard`)
- A saját fiók-cím nem kerül parancsba. Az agy szabálya szerint a tulajdonos címe konfigból vagy env-ből jön, így a headless ágenst nem állítja meg adatvédelmi ellenőrzés. (Javult: `guard`)

### Működés és rugalmasság

- Frissítés bármely korábbi verzióról egyetlen prompttal. UPGRADE.md: előbb terv, mentő ág, a fájljaid és a módosított szerep-önkép megmarad, a 0.5 előtti agyakra is; az UPGRADE-ALL.md ágensenként, kanárival kezdve frissíti a flottát; az INSTALL.md mostantól FIRST-INSTALL.md. (Bővült: `mentat.init`; Javult: `fleet`)
- /mentat súgó, státuszsor és /whoami. Kézzel írt, verziózott súgó /mentat status és /mentat todo paranccsal; státuszsor névvel, szerepekkel, modellel és kontextussal; a Telegram /help ugyanezt a szöveget adja. (Bővült: `mentat.status`)
- Az agy skilljei a projektedbe települnek. A hat skill egyszer, natív Claude Code skillként települ a .claude/skills alá, a kiadás hash-eivel ellenőrizve; a kézzel átírt skill megmarad. (Javult: `mentat.init`)
- A Mentat Windowson is települ és fut. Mindenhol UTF-8 és LF, a Git Bash a git.exe mellől is megvan, a Windows-utak a szerep-őr határában, és a telepítés meg a frissítés felteszi a tzdata-t. (Javult: `mentat.init`)
- Todo-tár: az ágens csak azt írja és olvassa, amiben érintett. Objektum-szintű írási szabályok, egy tételen nem lehet ugyanaz a PM és a dev, érintett-alapú olvasás, a többire 404, és a changes csak a saját folyam. (Javult: `admin`)
- Az admin e-mailes belépőkódja sok címről sem találgatható. Tíz rossz kód 15 percre lezárja a címet, IP-ktől és kódoktól függetlenül; az ismeretlen cím a rossz kód válaszát kapja; az ágens-token nem látja az e-mail-címeket. (Javult: `admin`)
- A helyi admin Macen szolgáltatásként fut; a bekötés egy parancs. A connect --local macOS-en LaunchAgentet telepít; a connect --plugins hatókör-változáskor tokent cserél, és a todo-handle-t a mentat.json-ba köti. (Javult: `admin`)
- Flottatérkép: egy fájl mondja meg, ki kicsoda a flottában. fleet-map.json validate, show, render, check, audit és move-check paranccsal; fleet-place blokk minden AGENTS.md-ben; map-karbantartas skill a flottamenedzsernek. (Bővült: `fleet`)
- A flotta-fájlok pull requestként jutnak az ágens repójába. A fleet upgrade --pr a fleet-place blokkot, a --rules a szabályfájlt kézbesíti; a doctor és a status megnevezi az elavult szabályt; a box-upgrade listázza, és megnyithatja a PR-eket. (Javult: `fleet`)
- Kevesebb elnyelt riasztás és kimaradt javítási kör a szerveren. A második karantén és a tartós keret-kimerülés újra riaszt; a teljes javítási kör megvárja a zárat, a kimaradt köröket jelenti. (Javult: `fleet`)
- A várakozó engedélykérő ablak riaszt, és Telegramról megválaszolható. A doctor és a flotta-jelentés piros, és megnevezi az okot; a híd egyszer riaszt az opciókkal, és engedélyezett küldőtől elfogadja az /igen-t vagy a /nem-et, amíg az ablak áll. (Javult: `fleet`)
- A megváltozott promptú ágens a beszélgetésével indul újra. Ha a kiadott promptfájlok változnak, a javítási kör a tétlen ágenst --resume-mal újraindítja, korláttal és naplóval; a fleet request-restart kéri ugyanezt, az ágens magát sosem indítja újra. (Bővült: `fleet`)
- Az ágens unitja további env-fájlokat is betölthet. Az opcionális extra_env_files registry-mező olyan fájlokat sorol, amelyeket az ágens sessionje a sajátjai után, őrzötten és ellenőrizve tölt be; a híd nem kapja meg őket. (Javult: `fleet`)
- A titok értéke chat nélkül adható át. A fleet secrets put az értéket csak stdin-ről olvassa, tételes, egyszer használható jóváhagyással, 0600-zal és atomikusan írja, és kihagyja a kimenetből és a nyugtából. (Bővült: `fleet`)

## 0.6.1 (2026-11-09)

### Proaktivitás és ütemezés

- A todo parancssor megmondja, mi késik, és hogyan kell nyugtázni. A ball jelöli és előre veszi a lejárt sorokat; a changes visszaadja az ack_command és az ack_when mezőt. (Javult: `engine.todo`)

### Működés és rugalmasság

- A titok-kapu kevesebb hétköznapi parancsot állít meg. A ps -eo és a híd naplófájljai átmennek; a ps -E és az environ oszlop tiltott; az átirat-tiltás megmondja, hol keress helyette. (Javult: `fleet`)
- Az admin alkalmazás ismert kritikus és magas súlyú sérülékenység nélkül. better-auth 1.7.18, Vite 8, Vitest 4 és wrangler 4.158: az npm audit egyik admin csomagban sem jelez kritikus vagy magas súlyú hibát. (Javult: `admin`)

## 0.6.0 (2026-11-09)

### Proaktivitás és ütemezés

- Az átadott todo egy percen belül eléri az ágenst. A Telegram-híd 20 másodpercenként lekéri a todót, és egy sort ír a sessionbe, ha a labda az ágensnél van; a mentat-todo ack a nyugta; a saját gépen ugyanez a kód session-hookként fut. (Bővült: `engine.todo`)
- A todo parancssor pótolja a hiányokat. task show/list, project list, ismétlődő feladat, backlog-kulcs mindenhol; a changes és a ball nem mutatja a saját írást és piszkozatot; a mentat-todo szerver-egység nélkül is fut. (Javult: `engine.todo`)

### Munkavégzés és projektek

- Az átadott todo egy percen belül eléri az ágenst. A Telegram-híd 20 másodpercenként lekéri a todót, és egy sort ír a sessionbe, ha a labda az ágensnél van; a mentat-todo ack a nyugta; a saját gépen ugyanez a kód session-hookként fut. (Javult: `backlog`)

### Működés és rugalmasság

- Központi flotta-ellenőrzés. Minden box az Admin flotta pluginjába jelenti az ágensei képesség-próbáját; a piros ellenőrzésből incidens lesz, a néma boxból halott-ember incidens, és ha senki nem javítja, a tulajdonos e-mailt kap. (Bővült: `admin`, `fleet`)
- Flotta-menedzserek javítják a kiesett ágenst. A rangsorolt menedzser-ágensek minden incidensről feladatot kapnak, 30 percre átveszik, csak öt rögzített javító lépéssel javítanak, és csak friss zöld ellenőrzéssel zárnak; ha egy nem válaszol, a következő veszi át. (Bővült: `fleet`)
- Kérd meg az ágenst, hogy jelentsen hibát. Az ágens kitakarított hibajelentést készít minden rész verziójával, szó szerint megmutatja, és csak az adott piszkozatra mondott tiszta igen után küldi el a te gh-ddal. (Bővült: `mentat.status`)
- Telegram-csoport: a küldő számít. A csoportból csak az allowlistes küldő éri el az ágenst; egy közös szűrő minden sessionbe jutó szövegből kiveszi a láthatatlan karaktereket. (Javult: `fleet`)
- A titok-kapu kevesebbet tilt a saját munkádból, többet a másokéból. Az ágens saját projekt-memóriája írható; az átiratok és más projektek memóriája titoktár; a kapu követi a cd-t és a futásidejű utat; a scan már nem telepít kaput. (Javult: `fleet`)
- A fleet doctor azt méri, amit az ágens ténylegesen csinál. A doctor és minden postcheck lefuttatja az alapfunkciókat (küldés próbája, todo, állapotfájlok, git); a felhasználói szintű beállítás egy kanárin át változik; a box-sor mutatja a kiadás-lemaradást. (Javult: `fleet`)
- A Mac saját Pythonjával is települ. A Python 3.9 vagy újabb az egyetlen minimum a telepítés-ellenőrzésben, a motorban és a leírásokban; a telepítési leírás a motort és a flottát a kiadás tagjére linkeli. (Javult: `mentat.init`)

## 0.5.1 (2026-11-07)

### Proaktivitás és ütemezés

- mentat-todo: a backlog-parancs a szerver minden ágensének. A szerver minden ágense megkapja a backlog-parancsot a motor másolata nélkül; az ágens neve az egységéből jön. (Bővült: `engine.todo`)

### Működés és rugalmasság

- Egy paranccsal frissíthető a szerver. A fleet box-upgrade --to vX.Y.Z tervet készít, pillanatképet ment, előbb egy kanári ágenst frissít, kihagyja a dolgozó ágenseket, ellenőriz, és hiba esetén magától visszaáll. (Bővült: `fleet`)
- Kevesebb téves riasztás a szerveren. A telepítés nem hibázik tévesen újraindításkor, a lemaradt híd teendő, nem hiba, és az OOM-védelem segédprogramja a repóban van. (Javult: `fleet`)

## 0.5.0 (2026-11-07)

### Proaktivitás és ütemezés

- Teendő + backlog: az ágensek átadják egymásnak a munkát. A teendők, az ügyek és a backlog-tételek egy tárban élnek az Adminban. A PM-ágens mérhető elfogadási feltételekkel ad ki egy tételt, a fejlesztő átveszi, és minden feltételhez bizonyítékkal jelent, a PM pedig feltételenként fogad el vagy utasít vissza. Minden ágens látja, kinél a labda. (Bővült: `engine.todo`)

### Munkavégzés és projektek

- Teendő + backlog: az ágensek átadják egymásnak a munkát. A teendők, az ügyek és a backlog-tételek egy tárban élnek az Adminban. A PM-ágens mérhető elfogadási feltételekkel ad ki egy tételt, a fejlesztő átveszi, és minden feltételhez bizonyítékkal jelent, a PM pedig feltételenként fogad el vagy utasít vissza. Minden ágens látja, kinél a labda. (Új: `backlog`)

### Működés és rugalmasság

- Egy repó, egy telepítés. Az agy, a motor, a flotta és az admin most egy repóban él. A kiadás tagjén egyetlen klón adja a motort és a flottát, és a flotta pluginja is innen települ. (Javult: `mentat.init`, `fleet`)

## 0.4.0 (2026-10-30)

### Proaktivitás és ütemezés

- A rendszeres feladat ismétlődő todo. Az ágens esedékes teendői a Mentat Admin todo listájából minden tickben megérkeznek, és a todo csak az elvégzés után zárul. Ehhez a Mentat Admin todo plugin kell, ami még nem nyilvános. (Új: `engine.todo`)
- Kifelé-tartás. Amíg a tartás él, minden tick próbafutás, és semmi nem megy ki, legfeljebb 24 óráig. (Javult: `engine.core`)
- A csomagok a 0.4-es motorra lépnek. A beépített csomagok >=0.4,<0.5-öt deklarálnak; a 0.4-nél véget érő saját csomag tartományát tágítani kell. (Bővült: `engine.core`)

### Biztonság és kontroll

- Az identitás-kapu csak valódi szivárgás-veszélynél kérdez. Csak a parancs hálózatra menő része számít; a saját GitHub-fiókod akkor számít a tiédnek, ha a GitHub igazolja a belépést. (Javult: `guard`)
- Csak te döntöd el, mi számít a tiédnek. Az ágens által írható fájl, egy ssh-cél vagy egy belső hálózati cím már nem teszi a tiéddé a helyet; csak a jóváhagyott listád és a localhost. (Javult: `guard`)

## 0.3.1 (2026-10-25)

### Memória és tudás

- A bekötés kevesebbet olvas. A leltár nem tölti le a kizárt fájlokat, egész mappa kizárható, és a bekötést az első sessiontől felajánlja. (Javult: `takeover`)
- A „mi esedékes” megmondja, mikor és ki. Az esedékes tételeknél ott az időpont és az érintett személy. (Javult: `brain.due`)
- Kevesebb néma feltételezés. Változott mezőlistát újra visszaolvas, és egy ügy dátumának vagy állapotának átírása előtt elolvassa a jegyzetét és feltételeit. (Javult: `brain.new`)
- A meglévő AGENTS.md megmarad. Ha a mappában már van AGENTS.md, a Mentat a szövegedet változatlanul hagyja, és a saját szakaszait a végére írja. (Javult: `takeover`)

### Proaktivitás és ütemezés

- A status és a motor-sor igazat mond. A status nem ajánlja a még ki nem adott admint, és a kezdő lépés a motort az ügycsomaggal telepíti. (Javult: `engine.cases`)
- Határidők közvetlenül táblázatból. Egy CSV-ben tartott határidőlistából saját kód nélkül lesz reggeli összefoglaló és emlékeztető. (Új: `engine.csv_deadlines`; Bővült: `engine.cases`)
- setup --doctor. Összeveti a telepített időzítőket azzal, amit a setup írna, és soronként mutatja a kézi átírást. (Bővült: `engine.schedule`)
- Gyorsabb motor-telepítés. A setup időzítő nélkül is rögzíti a beállítást, a kézzel írt due: dátumot is érti, és a telepítés a kiadási tagről klónoz. (Javult: `engine.schedule`, `engine.cases`)
- Az ütemezés megjegyzi, mit kell tartalmaznia a kimenetnek. A setup --expect eltárolja, mit kell tartalmaznia minden ütemezett üzenetnek (például a hívandók nevét), és rákérdez, ha hiányzik; az agy ellenőrzései innen olvassák. (Bővült: `engine.schedule`)

### Munkavégzés és projektek

- A „jövő hét”-et megkérdezi, nem találgatja. Az időkifejezésből a te időzónádban dátum lesz; ha kétféleképp érthető, megkérdez. (Új: `dates`)

### Kapcsolat a külvilággal

- Google egy eszközön át. A meghívó, a levél, a megosztás és a táblázat egy eszközön megy át, biztonságos alapértékekkel, előbb a megállapodáshoz mérve. (Új: `google.auth`, `google.calendar`, `google.gmail`, `google.drive`, `google.sheets`)
- Eszközök weboldal kitételéhez. Úgy ellenőrzi az oldalt, ahogy te látod, csak az igenedre teszi élesbe, Cloudflare Access-t tesz elé, és a tokent lépésenként hozza létre. (Új: `web.check`, `web.deploy`, `cf.token`; Javult: `web.publish`)
- Helyi oldal, ami nem akasztja meg a beszélgetést. A gépeden futó oldal, előnézet vagy fejlesztői szerver a háttérben indul; az ágens megnézi, hogy megnyílik, megadja a címét, és egy óra után magától leáll. (Új: `web.local`)
- A kulcs rejtett űrlapba kerül, nem a chatbe. Ha egy szolgáltatásnak kulcs kell, egy kis helyi űrlapba illeszted, és a projekt privát fájljába mentődik. A chatbe már beírt kulcsot az ágens azonnal elmenti, és javasolja, hogy készíts újat. (Bővült: `web.local`)
- Élesítés előtt a Cloudflare-token ellenőrzése. Telepítés előtt az ágens megnézi, megvan-e a tokenben minden jog, ami ehhez a projekthez kell, és megnevezi, mi hiányzik és hol javítható; utána ellenőrzi, hogy az oldal bejelentkezést kér. A környezetben beállított Cloudflare API-átjáró is működik. (Javult: `web.publish`)

### Biztonság és kontroll

- Az őr az első sessiontől működik. A munkamappán kívüli olvasásra és a veszélyes lépésekre rákérdez, és tilt, ha nincs kitől kérdeznie; ha maga az őr nem tud futni, a hívás nem megy át. (Új: `guard`)
- Közvetlen adatbázis-írás csak veled. A közvetlen adatbázis-írás a te igenedre vár, és tilt, ha nincs kitől kérdeznie. (Bővült: `guard`)
- A címed nem megy harmadik félhez. Ha egy hálózati hívás a te e-mail-címedet vinné egy nem a tiédnek számító helyre, rákérdez, felügyelet nélkül pedig tilt. (Bővült: `guard`)
- Az őr a képességfát is őrzi. Új kód, szolgáltatás, ütemezés vagy csomag előtt előbb meg kell nézni, mi létezik már. (Bővült: `guard`)
- A megállapodás fájlban él, és kiküldés előtt ellenőrzött. A listát, exportot és csoportos üzenetet a jóváhagyott megállapodáshoz méri; ha piros, nem megy ki. (Új: `contract`, `accept`)
- Eszközök weboldal kitételéhez. Úgy ellenőrzi az oldalt, ahogy te látod, csak az igenedre teszi élesbe, Cloudflare Access-t tesz elé, és a tokent lépésenként hozza létre. (Új: `cf.access`)
- Kevesebb néma feltételezés. Változott mezőlistát újra visszaolvas, és egy ügy dátumának vagy állapotának átírása előtt elolvassa a jegyzetét és feltételeit. (Javult: `contract`)
- Semmi végleges nem megy ki látatlanban. Mielőtt valami kimegy, rögzül vagy létrejön máshol, az ágens teljes egészében felolvassa, minden kötelező mezővel együtt. Akkor megy ki, ha a megmutatott rövid kóddal válaszolsz, és utána az ágens megnézi, mi érkezett meg. (Új: `final`)
- A technikai lépéseket az ágens maga végzi. Nem kér tőled parancsfuttatást vagy fájlszerkesztést, amit maga is meg tud csinálni; rád csak az marad, amihez ember kell, például a bejelentkezés, a fizetés vagy a kulcs beírása az űrlapba. A Telegramos ágensek is így dolgoznak. (Javult: `guard`)
- Az ütemezett üzenetet küldés előtt ellenőrzi. A megállapodáshoz kötött üzenet nem megy ki, ha nem egyezik vele. (Bővült: `accept`)
- Az identitás-kapu flotta-plugin hookként. A box minden ágense ugyanazt az ellenőrzést kapja, mielőtt az e-mail-címed harmadik félhez menne. (Bővült: `guard`)

### Működés és rugalmasság

- Telepítés egy hívással. Az agyat, az őrt, a mentat.json-t, a git-beállítást és a motort egyetlen parancs telepíti, a végén önellenőrzéssel. (Új: `mentat.init`)
- Telepítés három sorral. Egy háromsoros prompt a Claude Desktopban vagy a Claude Code-ban az INSTALL.md-re irányítja az ágenst, amely minden lépést előre kimond; a hiányzó gitet vagy Pythont az igenedre telepíti. (Bővült: `mentat.init`)
- A telepítő futtatás előtt ellenőrzi, amit letöltött. A release.json minden letöltött fájlhoz hasht ad, és a telepítés megáll, ha a letöltés hiányos, kevert vagy megváltozott. (Javult: `mentat.init`)
- Windowsra figyelő előellenőrzés. Windowson a telepítés az elején megáll, és megadja az egysoros javítást, ha hiányzik a Git Bash vagy egy működő python3. (Javult: `mentat.init`)
- A telepítő elmondja, mit talált. Felsorolja, mi volt már a mappában és mi került az első commitba; a te nem commitolt változásaidhoz nem nyúl. (Bővült: `mentat.init`)
- Az őr a képességfát is őrzi. Új kód, szolgáltatás, ütemezés vagy csomag előtt előbb meg kell nézni, mi létezik már. (Bővült: `brain.where`)
- Ami már megvan, mielőtt építenél. A where --find megkeresi, mit tud már a csomag és a saját beállításod; a --decide rögzíti a döntést; a --map kirajzolja a fát. (Bővült: `brain.where`)
- A képességfa referenciaként, és a flottának. A where --map --html egy barátságos oldalon mutatja, mit kapsz és mit tud az ágens; a where --export szűrt képet ad a flotta többi ágensének. (Bővült: `brain.where`)
- A képességfa naprakészen tartja magát. Lejárati idős valódi próbák mutatják a hibás képességet; a nap első lekérdezése elmondja, mi változott. (Javult: `brain.where`)
- A modellváltó kimondja, mi megy ki. Átváltás előtt elmondja, hogy minden, amit olvas, a másik szolgáltatóhoz megy, és kéri az adatvédelmi beállítást. (Javult: `mentat.model`)
- A status és a motor-sor igazat mond. A status nem ajánlja a még ki nem adott admint, és a kezdő lépés a motort az ügycsomaggal telepíti. (Javult: `mentat.status`)
- A kiadástól eltérő letöltés nem települ. A telepítő még egyszer próbálkozik, aztán megáll, és egyszerű szavakkal megmondja, miért; félig telepített állapot nem marad. A hálózati hibát hálózati hibaként jelzi, újrapróbálással. (Javult: `mentat.init`)
- A hiányzó részt megnevezi, nem pótolja. Egy megállt telepítés után az ágens felsorolja, mely részek vannak meg és melyek hiányoznak, és saját pótmegoldás helyett a hiányzó telepítését ajánlja fel. (Javult: `mentat.init`)
- A kész munka ott van ellenőrizve, ahol használod. Mielőtt késznek mondja a munkát, az ágens ellenőrzi a kapott címet, hogy a privát oldal bejelentkezést kér-e, a fájlt, vagy az utolsó ütemezett futást és annak ígért tartalmát. Ha csak a saját gépén tudta ellenőrizni, ezt meg is mondja. (Új: `brain.done`)
- Szól a mentetlen munkáról és az elkallódott kulcsról. Ugyanez az ellenőrzés jelzi a mentetlen változásokat, a még futó oldalakat és a git által tárolt fájlokban talált kulcsokat, hogy tudj róluk. (Bővült: `brain.done`)
- Az új session az ütemezés állapotával indul. Ha az utolsó ütemezett futás elmaradt, hibás volt, vagy kihagyta, amit ígért, az ágens ezt mondja el elsőként. (Bővült: `brain.done`)
- Az identitás-kapu flotta-plugin hookként. A box minden ágense ugyanazt az ellenőrzést kapja, mielőtt az e-mail-címed harmadik félhez menne. (Bővült: `fleet`)
- A doctor minden ágens őrét ellenőrzi. Piros, ha egy ágens őre vagy a Claude Code-ja nem naprakész. (Javult: `fleet`)
- Az új ágens tisztán indul. Megtalálja a registry mellett tartott runbookot, és az új meg a régebbi ágensnek is rögzíti a session-azonosítót. (Javult: `fleet`)
- Biztonságosabb alapbeállítások a szerveren. Kevesebb emelt jog, és nincs menüs kérdés a felügyelet nélküli ágensnek. (Javult: `fleet`)
- A képességfa a flottán át. A fleet capabilities összegyűjti, mit tud a box többi ágense, így egy ágens megtalálja, ami a szomszédjánál már megvan. (Bővült: `brain.where`, `fleet`)

