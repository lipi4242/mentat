// lib/messages.mjs — MINDEN szoveg, amit a hid a sajat neveben kuld az embernek. Egy helyen, hogy egy hangon
// szoljon. A rend alapja: mit var a cimzettol az uzenet?
//
//   KERDES   dontes kell, addig all a munka. Gombokkal; a valasz utan maga az uzenet lesz az eredmeny.
//   TEENDO   csak az ember tudja megtenni (pl. ujrakuldes). Egy lepes, a legelso mondatban, az erintett uzenetre valaszolva.
//   ZAVAR    valami nem er el hozza vagy tole. Mit vesz ebbol eszre, elveszett-e barmi, van-e dolga.
//   NYUGTA   a sajat lepesere valasz: a gomb felirata vagy az uzenet atirasa, uj uzenet nelkul.
//   UZEMI    nem neki szol (fajlnev, hibakod, tick): naplo es health, ide nem kerulhet.
//
// Szabalyok: elso sor = a lenyeg (felkover); egy ugy egy uzenet; nincs fajlnev, azonosito,
// hibakod vagy parancs; a reszlet a naploba megy. Az agens sajat leirasa mindig idezojelben all.
import { sanitize } from "./sanitize.mjs";

// Hosszu, szamot is tartalmazo szo kulcs vagy token is lehet: kimarad.
const safe = (s, max = 160) => {
  const t = sanitize(s, Infinity).replace(/\S{24,}/g, (w) => (/\d/.test(w) ? "…" : w));
  return t.length > max ? `${t.slice(0, max - 1).trimEnd()}…` : t;
};
const quote = (s) => `„${safe(s)}”`;
const join = (...parts) => parts.filter(Boolean).join("\n\n");

const DEFAULT_DESCRIPTION = /^(?:Run shell command|)$/i;

function what(d, call) {
  if (/^(?:Create|Edit|Write|Overwrite) file/i.test(d.title)) {
    return `${/^Create/i.test(d.title) ? "Létrehoznám" : "Átírnám"} ezt a fájlt: ${quote(d.description.split("/").pop())}`;
  }
  const site = d.description.match(/fetch content from (\S+)/)?.[1];
  if (site) return `Megnyitnám ezt a weboldalt: ${safe(site)}`;
  const own = [d.description, call?.description].find((x) => !DEFAULT_DESCRIPTION.test(x || ""));
  if (own) return `Ezt csinálnám: ${quote(own)}`;
  return "Egy parancsot futtatnék, de nem írtam mellé, mire kell.";
}

function why(d) {
  const t = d.why;
  if (/dangerous rm|remove files/i.test(t)) {
    return /unresolvable|possibly-empty|variable|command output|cannot be checked|could not be/i.test(t)
      ? "Azért kérdezem, mert törléssel jár, és előre nem látszik, pontosan mit törölne."
      : "Azért kérdezem, mert törléssel jár, és fontos helyet is érinthet.";
  }
  if (/e-?mail address/i.test(t)) return "Azért kérdezem, mert az e-mail-címed is benne van, és kikerülhet a gépről.";
  if (t) return `Azért kérdezem, mert egy biztonsági ellenőrzés megállított: ${quote(t)}`;
  return d.hook ? "Azért kérdezem, mert egy biztonsági ellenőrzés megállított." : "";
}

// A leirast az agens irja, es egy idegen szoveg hatasa alatt mast is irhat, mint amit futtatna. A parancs
// torzse titok miatt nem megy ki, ezert a kerdes kimondja, mit NEM lat, aki dont.
const LIMITS = "A leírást én írtam, a pontos parancsot itt nem látod. Ha nem vártál ilyen lépést, vagy fura "
  + "neked, válaszd a „Most ne” gombot, vagy nézd meg a gépnél.";

const minutes = (ms) => (ms > 90_000 ? "Két percen" : "Egy percen");

export function permissionAsk(d, call = null) {
  return join("🙋 Egy lépéshez az engedélyed kell", what(d, call),
    call?.task ? `Ehhez a feladathoz kell: ${quote(call.task)}` : "", why(d),
    LIMITS, d.timedMs ? `${minutes(d.timedMs)} belül tudsz dönteni, utána kihagyom, és megyek tovább.`
      : "A döntésedig állok. Ha most nem engeded, ezt a lépést kihagyom, a többit folytatom.");
}
export const permissionReminder = () => join("🙋 Még a döntésedre várok",
  "Ha nem tudod, mi ez, nyugodtan válaszd a „Most ne” gombot: csak ezt az egy lépést hagyom ki.");
export const permissionPlain = (text) => `${text}\n\nVálasz: /igen vagy /nem`;
export const BUTTON = { igen: "✅ Engedem", nem: "✋ Most ne" };
export const permissionOutcome = (state, d, call) => join({
  igen: "✅ Megvan az engedély, csinálom", nem: "✋ Rendben, ezt kihagyom",
  gone: "Ez a kérdés lezárult, nincs vele dolgod" }[state], what(d, call));
export const permissionRefusal = {
  owner: "Erről csak a tulajdonos dönthet.",
  gone: "Ez a kérdés már lezárult, nincs vele dolgod.",
  other: "Közben már egy másik lépésnél tartok, arról külön kérdezek.",
  early: "Pillanat, még összeszedem, mit kérdezek. Fél percen belül itt lesz.",
  option: "Erről most csak a gépnél lehet dönteni.",
  failed: "Nem ment át a válaszod. Próbáld újra egy perc múlva.",
};
// Ezt az agens kapja (nem az ember): a „Most ne” utan a fo beszelgetes megall, enelkul ott maradna.
export const declinedLine = "Most ne. Ezt a lépést hagyd ki, más úton se próbáld meg; a feladat többi részét folytasd.";

const waiting = (n) => (n === 1 ? "Egy üzeneted vár" : `${n} üzeneted vár`);
export const pendingStuck = (n) => join("⏳ Most nem érem el az üzeneteidet",
  `${waiting(n)}, egyik sem veszett el. Amint újra dolgozom, sorban megkapom őket, nem kell újraküldened.`);
export const pendingDone = () => join("✅ Újra itt vagyok", "Minden várakozó üzenetedet megkaptam.");
export const pendingFull = () => join("⚠️ Túl sok üzenet gyűlt össze",
  "A legrégebbiek kiesnek a sorból. Ami fontos, azt küldd el újra, amikor már válaszolok.");
export const pollConflict = () => join("⏳ Negyed órája nem érnek el hozzám az üzeneteid",
  "Egy másik program is ezt a botot figyeli. Amit közben írsz, megvárja, hogy ez rendeződjön.");
export const storeFailed = () => join("⚠️ Most nem tudom elmenteni az üzeneteidet",
  "Ezért meg sem kezdem őket. Nem vesznek el, újra le fognak jönni, de a gépre rá kell nézni: valószínűleg betelt a lemez.");
export const stateReset = () => join("⚠️ Lehet, hogy egy-két üzeneted kimaradt",
  "Megsérült az a jegyzetem, amiben a várakozó üzeneteket tartom. Ha valamire nem válaszolok, küldd el újra.");
export const albumFailed = () => join("⚠️ Az utoljára küldött képeidet még nem kaptam meg",
  "Megvannak, az újraindulásom után újra megpróbálom átvenni őket.");
export const notArrived = () => join("⚠️ Ez az üzeneted nem jutott el hozzám", "Kérlek, küldd el újra.");
export const unsure = (n) => join(`⚠️ ${n === 1 ? "Egy üzenetedről" : `${n} üzenetedről`} nem tudom biztosan, hogy megkaptam-e`,
  "Akkor jött, amikor éppen nem futottam. Ha nem válaszoltam rá, küldd el újra.");
export const cutNotice = (tail) => join("✂️ Küldd el még egyszer az üzeneted végét",
  `A Telegram csak az első 4000 karaktert adta át. Eddig jutott el: „…${tail}”`);
export const agentsLooping = () => join("🔁 Két ágens körbe-körbe írogat egymásnak egy teendőn",
  "Lelassítottam őket, semmi nem vész el. Ha újra szólok emiatt, érdemes ránézni.");
