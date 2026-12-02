"use strict";
// Tägliche Challenge, Rangliste, Freunde, Streak, Stufen und Abzeichen.
// Läuft nach dem Spielcode in index.html und nutzt dessen Variablen (S, wahl, IDX, ladeTeil ...).
// Alles Lokale (XP, Streak, Abzeichen) liegt in localStorage. Rangliste und Freunde brauchen rang.js (Firebase);
// ohne Netz läuft das Spiel weiter und die Ranglisten zeigen einen Hinweis.

// ---------- Hilfen ----------
const esc = s => String(s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const tagHeute = () => Math.floor(Date.now() / 86400000);
const tagText = t => new Date(t * 86400000).toISOString().slice(0, 10);
const lesen = (k, std) => { try { const v = JSON.parse(localStorage.getItem(k)); return v === null ? std : v; } catch { return std; } };
const speichern = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch {} };

function hash32(s) {
  let h = 2166136261 >>> 0;
  for (let i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 16777619) >>> 0; }
  h ^= h >>> 13; h = Math.imul(h, 0x5bd1e995) >>> 0; h ^= h >>> 15;
  return h >>> 0;
}
function mulberry32(a) {
  return () => { a = (a + 0x6D2B79F5) >>> 0; let t = a; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
}

// ---------- Länder und Kontinente ----------
const KONTINENTE = {
  EU: "AD AL AT AX BA BE BG BY CH CY CZ DE DK EE ES FI FO FR GB GG GI GR HR HU IE IM IS IT JE LI LT LU LV MC MD ME MK MT NL NO PL PT RO RS RU SE SI SJ SK SM UA VA",
  AS: "AE AF AM AZ BD BH BN BT CN GE HK ID IL IN IQ IR JO JP KG KH KP KR KW KZ LA LB LK MM MN MO MV MY NP OM PH PK PS QA SA SG SY TH TJ TL TM TR TW UZ VN YE",
  AF: "AO BF BI BJ BW CD CF CG CI CM CV DJ DZ EG EH ER ET GA GH GM GN GQ GW KE KM LR LS LY MA MG ML MR MU MW MZ NA NE NG RE RW SC SD SL SN SO SS ST SZ TD TG TN TZ UG YT ZA ZM ZW",
  NA: "AG AI AW BB BL BM BQ BS BZ CA CR CU CW DM DO GD GL GP GT HN HT JM KN KY LC MF MQ MS MX NI PA PM PR SV SX TC TT US VC VG VI",
  SA: "AR BO BR CL CO EC FK GF GY PE PY SR UY VE",
  OC: "AS AU CK FJ FM GU KI MH MP NC NF NR NU NZ PF PG PN PW SB TK TO TV VU WF WS"
};
const KONT_VON = {};
Object.entries(KONTINENTE).forEach(([k, l]) => l.split(" ").forEach(c => { KONT_VON[c] = k; }));
const KONT_NAME = { AF: "Afrika", AS: "Asien", EU: "Europa", NA: "Nordamerika", SA: "Südamerika", OC: "Ozeanien", AN: "Antarktis" };
const regionName = (() => { try { return new Intl.DisplayNames(["de"], { type: "region" }); } catch { return null; } })();
const landName = c => { try { return (regionName && regionName.of(c)) || c; } catch { return c; } };
const flagge = c => /^[A-Z]{2}$/.test(c) ? String.fromCodePoint(...[...c].map(x => 127397 + x.charCodeAt(0))) : "";
const LAENDER = Object.keys(KONT_VON).sort((a, b) => landName(a).localeCompare(landName(b), "de"));
function landErraten() {
  for (const l of (navigator.languages || [navigator.language || ""])) {
    const m = /[-_]([A-Za-z]{2})$/.exec(l || ""); if (m && KONT_VON[m[1].toUpperCase()]) return m[1].toUpperCase();
  }
  return "DE";
}
const REGIONEN = {
  DE: ["Baden-Württemberg", "Bayern", "Berlin", "Brandenburg", "Bremen", "Hamburg", "Hessen", "Mecklenburg-Vorpommern", "Niedersachsen", "Nordrhein-Westfalen", "Rheinland-Pfalz", "Saarland", "Sachsen", "Sachsen-Anhalt", "Schleswig-Holstein", "Thüringen"],
  AT: ["Burgenland", "Kärnten", "Niederösterreich", "Oberösterreich", "Salzburg", "Steiermark", "Tirol", "Vorarlberg", "Wien"],
  CH: ["Aargau", "Basel", "Bern", "Freiburg", "Genf", "Graubünden", "Luzern", "St. Gallen", "Tessin", "Waadt", "Wallis", "Zürich"]
};

// ---------- Profil ----------
const SPERRE = ["arsch", "fick", "scheiss", "scheis", "hure", "nazi", "hitler", "nutte", "wichs", "fotze", "schlampe", "neger", "fuck", "shit", "bitch", "cunt", "nigger", "nigga", "kanake", "hurensohn", "spast", "mongo", "porn", "adolf", "vergewalt", "rape"];
const namePruefen = n => {
  if (n.length < 3 || n.length > 20) return "Der Spitzname braucht 3 bis 20 Zeichen.";
  if (!/^[\p{L}\p{N} _.\-]+$/u.test(n)) return "Erlaubt sind Buchstaben, Zahlen, Leerzeichen, Punkt, Strich und Unterstrich.";
  const k = n.toLowerCase().replace(/ß/g, "ss").replace(/[0@]/g, "o").replace(/[1!]/g, "i").replace(/3/g, "e").replace(/4/g, "a").replace(/[5$]/g, "s").replace(/7/g, "t").replace(/[^a-z]/g, "");
  if (SPERRE.some(w => k.includes(w))) return "Dieser Spitzname ist nicht erlaubt.";
  return "";
};
const ort = s => s.trim().replace(/\s+/g, " ").slice(0, 30).toLowerCase().replace(/(^|[\s\-'])(\p{L})/gu, (m, a, b) => a + b.toUpperCase());
const ohnePrefix = s => s ? s.slice(s.indexOf("/") + 1) : "";

let RG = null;
// rang.js (Firebase) wird erst beim ersten Bedarf geladen, damit freies Spielen nichts nachlaedt
let rangVersuch = null;
function rangLaden() {
  if (rangVersuch) return rangVersuch;
  rangVersuch = new Promise((ok, nein) => {
    window.RANGP_ok = ok; window.RANGP_nein = nein;
    const s = document.createElement("script"); s.type = "module"; s.src = "rang.js?v=" + Date.now();
    s.onerror = () => nein(new Error("rang.js")); document.head.appendChild(s);
  });
  rangVersuch.catch(() => { rangVersuch = null; });
  return rangVersuch;
}
// Zufall: frei spielen = Math.random, Challenge = pro Runde neu gesaeter Generator (gleiche Charts fuer alle)
let rngQuelle = Math.random;
function rnd() { return rngQuelle(); }
     // Ergebnis von RANGP.bereit(), sobald verbunden
async function verbinden() {
  RG = await rangLaden().then(R => R.bereit());
  if (RG.profil) speichern("cr_profil", { name: RG.profil.name, land: RG.profil.land, kontinent: RG.profil.kontinent, region: RG.profil.region, stadt: RG.profil.stadt });
  return RG;
}
const OFFLINE_TEXT = "Gerade keine Verbindung zur Rangliste. Das Spiel läuft weiter, die Wertung wird später gesendet.";

function profilDialog() {
  return new Promise(fertig => {
    const alt = RG && RG.profil, dlg = $("dlg");
    $("dlgTitel").textContent = alt ? "Profil bearbeiten" : "Dein Profil für die Rangliste";
    $("pName").value = alt ? alt.name : "";
    $("pLand").innerHTML = LAENDER.map(c => `<option value="${c}">${flagge(c)} ${esc(landName(c))}</option>`).join("");
    $("pLand").value = alt ? alt.land : landErraten();
    $("pRegion").value = alt ? ohnePrefix(alt.region) : ""; $("pStadt").value = alt ? ohnePrefix(alt.stadt) : "";
    const liste = () => { $("pRegionen").innerHTML = (REGIONEN[$("pLand").value] || []).map(r => `<option value="${esc(r)}">`).join(""); };
    $("pLand").onchange = liste; liste();
    $("pFehler").textContent = "";
    dlg.classList.remove("versteckt"); $("pName").focus();
    const zu = ok => { dlg.classList.add("versteckt"); fertig(ok); };
    $("pAbbruch").onclick = () => zu(false);
    $("pSpeichern").onclick = async () => {
      const name = $("pName").value.trim().replace(/\s+/g, " "), fehler = namePruefen(name);
      if (fehler) { $("pFehler").textContent = fehler; return; }
      const land = $("pLand").value, region = ort($("pRegion").value), stadt = ort($("pStadt").value);
      $("pSpeichern").disabled = true; $("pFehler").textContent = "Speichere …";
      try {
        const R = await rangLaden();
        await R.profilSpeichern({ name, land, kontinent: KONT_VON[land] || "EU", region: region ? `${land}/${region}` : "", stadt: stadt ? `${land}/${stadt}` : "" });
        await verbinden();
        Z.pruefen(); zu(true);
      } catch (e) { $("pFehler").textContent = "Das Profil konnte nicht gespeichert werden. Internet prüfen und noch einmal versuchen."; }
      $("pSpeichern").disabled = false;
    };
  });
}
async function profilSicher() {
  try { await verbinden(); } catch { return { fehler: OFFLINE_TEXT }; }
  if (RG.profil) return { ok: true };
  return (await profilDialog()) ? { ok: true } : { fehler: "Ohne Profil gibt es keine Wertung." };
}

// ---------- XP, Streak, Abzeichen (lokal) ----------
const STAT0 = { xp: 0, runden: 0, richtig: 0, besteSerie: 0, kats: {}, arten: {}, kerzeRichtig: 0, kryptoRichtig: 0, challenges: 0, perfekt: 0, besterTag: 0, streak: 0, besteStreak: 0, letzterTag: -1, freunde: 0, profil: 0, abz: {} };
let ST = Object.assign({}, STAT0, lesen("cr_stat", {}));
const sichern = () => speichern("cr_stat", ST);
const stufeVon = xp => Math.floor(Math.sqrt(xp / 50)) + 1;
const streakAktuell = () => ST.letzterTag >= tagHeute() - 1 ? ST.streak : 0;

const ABZEICHEN = [
  ["start", "🎬", "Erste Runde", "Eine Runde gespielt", s => s.runden >= 1],
  ["serie5", "🔥", "Heißer Lauf", "5 richtige Antworten in Folge", s => s.besteSerie >= 5],
  ["serie10", "🔥", "Läuft bei dir", "10 richtige Antworten in Folge", s => s.besteSerie >= 10],
  ["serie25", "☄️", "Unaufhaltsam", "25 richtige Antworten in Folge", s => s.besteSerie >= 25],
  ["tage3", "📅", "Dranbleiber", "3 Tage Streak", s => s.besteStreak >= 3],
  ["tage7", "🗓️", "Wochenläufer", "7 Tage Streak", s => s.besteStreak >= 7],
  ["tage30", "🏔️", "Monatsmarathon", "30 Tage Streak", s => s.besteStreak >= 30],
  ["kats", "🧭", "Alles gesehen", "In jeder Kategorie gespielt", s => IDX && IDX.kategorien.length > 0 && IDX.kategorien.every(k => s.kats[k.name])],
  ["r100", "💯", "100 Runden", "100 Runden gespielt", s => s.runden >= 100],
  ["r500", "🎯", "500 Runden", "500 Runden gespielt", s => s.runden >= 500],
  ["r1000", "👑", "1000 Runden", "1000 Runden gespielt", s => s.runden >= 1000],
  ["ch1", "⭐", "Erste Challenge", "Eine Tägliche Challenge beendet", s => s.challenges >= 1],
  ["ch10", "🌟", "10 Challenges", "10 Tägliche Challenges beendet", s => s.challenges >= 10],
  ["ch50", "🏆", "50 Challenges", "50 Tägliche Challenges beendet", s => s.challenges >= 50],
  ["beide", "🎭", "Zwei Spielarten", "Challenge in beiden Spielarten gespielt", s => s.arten.name && s.arten.kerze],
  ["perfekt", "💎", "Perfekt", "Alle 10 Antworten einer Challenge richtig", s => s.perfekt >= 1],
  ["p50", "🚀", "Über 50", "50 Punkte oder mehr in einer Challenge", s => s.besterTag >= 50],
  ["kerze20", "🕯️", "Kerzenleser", "20 Kerzen richtig vorhergesagt", s => s.kerzeRichtig >= 20],
  ["krypto25", "🪙", "Krypto-Kenner", "25 Krypto-Werte richtig erkannt", s => s.kryptoRichtig >= 25],
  ["stufe5", "🥉", "Stufe 5", "Stufe 5 erreicht", s => stufeVon(s.xp) >= 5],
  ["stufe10", "🥇", "Stufe 10", "Stufe 10 erreicht", s => stufeVon(s.xp) >= 10],
  ["freund", "🤝", "Erster Freund", "Einen Freund hinzugefügt", s => s.freunde >= 1],
  ["profil", "🪪", "Im Spiel", "Profil für die Rangliste angelegt", s => s.profil >= 1]
];
function toast(text) {
  const t = document.createElement("div"); t.className = "toast"; t.textContent = text;
  $("toasts").appendChild(t); setTimeout(() => t.remove(), 4500);
}
function leiste() {
  const s = streakAktuell();
  $("leiste").innerHTML = `Stufe <b>${stufeVon(ST.xp)}</b> · ${ST.xp.toLocaleString("de-DE")} XP · ${s ? `🔥 ${s} ${s === 1 ? "Tag" : "Tage"} Streak` : "Streak: heute eine Challenge spielen"}`;
}
const Z = {
  saeen(seed, nr) { rngQuelle = seed === null ? Math.random : mulberry32(hash32(seed + "|" + nr)); },
  // Nach jeder Runde (frei und Challenge)
  runde(richtig, gewinn, wert, kerze) {
    ST.runden++; if (richtig) ST.richtig++;
    ST.besteSerie = Math.max(ST.besteSerie, S.serie);
    wert.kategorien.forEach(k => { ST.kats[k] = 1; });
    if (richtig && kerze) ST.kerzeRichtig++;
    if (richtig && wert.kategorien.includes("Krypto")) ST.kryptoRichtig++;
    ST.xp += richtig ? 5 + 2 * gewinn : 1;
    Z.pruefen();
  },
  pruefen() {
    ST.profil = RG && RG.profil ? 1 : ST.profil;
    ST.freunde = RG && RG.profil ? (RG.profil.freunde || []).length || ST.freunde : ST.freunde;
    ABZEICHEN.forEach(([id, sym, name, , bed]) => {
      if (!ST.abz[id] && bed(ST)) { ST.abz[id] = tagText(tagHeute()); toast(`${sym} Neues Abzeichen: ${name}`); }
    });
    sichern(); leiste();
  }
};
window.Z = Z;

// ---------- Ansichten ----------
const ANSICHTEN = { frei: "start", challenge: "challenge", rang: "rang", abz: "abz", spiel: "spiel", ende: "ende" };
function ansicht(name) {
  Object.entries(ANSICHTEN).forEach(([a, id]) => $(id).classList.toggle("versteckt", a !== name));
  const imSpiel = name === "spiel" || name === "ende";
  $("nav").classList.toggle("versteckt", imSpiel); $("leiste").classList.toggle("versteckt", imSpiel);
  document.querySelectorAll("#nav .chip").forEach(b => b.classList.toggle("an", b.dataset.ansicht === name));
  if (name === "challenge") challengeZeigen();
  if (name === "rang") rangZeigen();
  if (name === "abz") abzeichenZeigen();
  window.scrollTo(0, 0);
}
window.ansicht = ansicht;
document.querySelectorAll("#nav .chip").forEach(b => { b.onclick = () => ansicht(b.dataset.ansicht); });
$("leiste").onclick = () => ansicht("abz");

// ---------- Abzeichen ----------
function abzeichenZeigen() {
  const n = ABZEICHEN.filter(a => ST.abz[a[0]]).length;
  const st = stufeVon(ST.xp), von = 50 * (st - 1) ** 2, bis = 50 * st ** 2;
  $("abzKopf").innerHTML = `Stufe <b>${st}</b>, ${ST.xp.toLocaleString("de-DE")} XP (bis Stufe ${st + 1}: ${(bis - ST.xp).toLocaleString("de-DE")}). Beste Streak: ${ST.besteStreak} Tage. Abzeichen: ${n} von ${ABZEICHEN.length}.`
    + `<div class="balken"><div style="width:${Math.min(100, Math.round((ST.xp - von) / (bis - von) * 100))}%"></div></div>`;
  $("abzListe").innerHTML = ABZEICHEN.map(([id, sym, name, text]) => {
    const da = ST.abz[id];
    return `<div class="abz ${da ? "da" : ""}"><div class="sym">${da ? sym : "🔒"}</div><b>${esc(name)}</b><div class="leise">${esc(text)}</div>${da ? `<div class="leise">seit ${esc(da)}</div>` : ""}</div>`;
  }).join("");
}

// ---------- Tägliche Challenge ----------
const ch = { kat: null, art: "name" };
const chSchluessel = (t, kat, art) => `${t}_${kat}_${art}`;
const gespielt = () => lesen("cr_challenges", {});
function challengeZeigen() {
  if (!IDX) { $("chInfo").textContent = "Kursdaten werden noch geladen …"; return; }
  if (!ch.kat) ch.kat = (IDX.kategorien.find(k => k.name === "Krypto") || IDX.kategorien[0]).slug;
  $("chDatum").textContent = `Heute, ${new Date().toLocaleDateString("de-DE", { timeZone: "UTC", weekday: "long", day: "numeric", month: "long" })} (UTC-Tag, wechselt um 1 oder 2 Uhr nachts deutscher Zeit)`;
  const box = $("chKats"); box.innerHTML = "";
  IDX.kategorien.forEach(k => {
    const b = document.createElement("button"); b.className = "chip" + (k.slug === ch.kat ? " an" : ""); b.textContent = k.name;
    b.onclick = () => { ch.kat = k.slug; challengeZeigen(); }; box.appendChild(b);
  });
  document.querySelectorAll("#chArt .chip").forEach(b => {
    b.classList.toggle("an", b.dataset.wert === ch.art); b.onclick = () => { ch.art = b.dataset.wert; challengeZeigen(); };
  });
  const g = gespielt(), t = tagHeute(), e = g[chSchluessel(t, ch.kat, ch.art)];
  $("chStart").disabled = !!e;
  $("chInfo").textContent = e ? `Heute schon gespielt: ${e.punkte} Punkte (${e.richtig}/10). Morgen gibt es neue Charts.` : "";
  const heute = Object.entries(g).filter(([k]) => k.startsWith(t + "_"));
  $("chHeute").innerHTML = heute.length ? "<h3>Heute gespielt</h3>" + heute.map(([k, v]) => {
    const [, slug, art] = k.split("_"), kn = (IDX.kategorien.find(x => x.slug === slug) || { name: slug }).name;
    return `<div>${esc(kn)} · ${art === "kerze" ? "Nächste Kerze" : "Welcher Wert?"}: <b>${v.punkte}</b> Punkte (${v.richtig}/10)${v.gesendet ? "" : ' <span class="leise">(noch nicht gesendet)</span>'}</div>`;
  }).join("") : "";
  $("chHeute").classList.toggle("versteckt", !heute.length);
}
function challengeWerte(slug, art, t) {
  const kerze = art === "kerze", d = tagText(t);
  let topf = window.CHART_TEILE[slug].werte;
  if (kerze) topf = topf.filter(w => w.punkte.length >= 42);
  return topf.map(w => [hash32(`${d}|${slug}|${art}|${w.symbol}`), w])
    .sort((a, b) => a[0] - b[0] || (a[1].symbol < b[1].symbol ? -1 : 1)).slice(0, 10).map(x => x[1]);
}
$("chStart").onclick = async () => {
  if (!IDX) return;
  const t = tagHeute(), slug = ch.kat, art = ch.art;
  if (gespielt()[chSchluessel(t, slug, art)]) return;
  $("chStart").disabled = true; $("chInfo").textContent = "Prüfe Profil …";
  let p = await profilSicher();
  if (p.fehler && lesen("cr_profil", null)) p = { ok: true, offline: true };
  if (p.fehler) { $("chInfo").textContent = p.fehler; $("chStart").disabled = false; return; }
  try { $("chInfo").textContent = "Lade Kurse …"; await ladeTeil(slug); }
  catch { $("chInfo").textContent = "Laden fehlgeschlagen. Internet prüfen und noch einmal versuchen."; $("chStart").disabled = false; return; }
  const werte = challengeWerte(slug, art, t);
  if (werte.length < 10) { $("chInfo").textContent = "Diese Kategorie hat zu wenige Werte für eine Challenge."; $("chStart").disabled = false; return; }
  window.wahlSicher = Object.assign({}, wahl);
  Object.assign(wahl, { spielart: art, modus: "vier", zeitraum: "260", art: "linie", runden: "10" });
  spielartAnzeigen();
  $("hilfen").classList.toggle("versteckt", art === "kerze");
  S = { topf: werte, reihe: werte, runden: 10, nr: 0, punkte: 0, serie: 0, log: [], challenge: { slug, art, tag: t, seed: hash32(`${tagText(t)}|${slug}|${art}`) } };
  $("beenden").textContent = "Abbrechen";
  ansicht("spiel");
  naechste();
};
function challengeVerlassen() {
  rngQuelle = Math.random;
  if (window.wahlSicher) { Object.keys(wahl).forEach(k => delete wahl[k]); Object.assign(wahl, window.wahlSicher); window.wahlSicher = null; }
  spielartAnzeigen(); $("beenden").textContent = "Spiel beenden";
  $("nochmal").textContent = "Nochmal"; rekordZeigen();
}
Z.challengeAbbruch = () => {
  if (!confirm("Challenge abbrechen? Sie zählt dann nicht, du kannst sie heute noch einmal starten.")) return;
  S = null; challengeVerlassen(); ansicht("challenge");
};
Z.challengeEnde = async () => {
  const c = S.challenge, r = S.log.filter(l => l.richtig).length, punkte = S.punkte;
  const g = gespielt(); g[chSchluessel(c.tag, c.slug, c.art)] = { punkte, richtig: r, gesendet: false }; speichern("cr_challenges", g);
  // Streak
  if (ST.letzterTag !== c.tag) { ST.streak = ST.letzterTag === c.tag - 1 ? ST.streak + 1 : 1; ST.letzterTag = c.tag; ST.besteStreak = Math.max(ST.besteStreak, ST.streak); }
  ST.challenges++; ST.arten[c.art] = 1; if (r === 10) ST.perfekt++; ST.besterTag = Math.max(ST.besterTag, punkte);
  const bonus = 50 + Math.min(50, 5 * ST.streak); ST.xp += bonus;
  Z.pruefen();
  ansicht("ende");
  $("endText").textContent = `Challenge: ${punkte} Punkte, ${r} von 10 richtig`;
  $("endTabelle").innerHTML = S.log.map((l, i) => `<tr><td>${i + 1}</td><td>${esc(l.name)}</td><td>${l.richtig ? "✅ +" + l.gewinn : "❌"}</td></tr>`).join("")
    + `<tr><td colspan="3" class="leise">+${bonus} XP, 🔥 ${ST.streak} ${ST.streak === 1 ? "Tag" : "Tage"} Streak. <span id="sendStatus">Sende Wertung …</span></td></tr>`;
  $("nochmal").textContent = "Zur Challenge";
  window.wahlSicher && challengeVerlassen(); $("nochmal").textContent = "Zur Challenge";
  const rest = lesen("cr_ausstehend", []); rest.push({ tag: c.tag, kat: c.slug, art: c.art, punkte, richtig: r }); speichern("cr_ausstehend", rest);
  const ok = await ausstehendSenden();
  const el = $("sendStatus"); if (el) el.textContent = ok ? "Wertung gesendet, du bist in der Rangliste." : OFFLINE_TEXT;
};
async function ausstehendSenden() {
  let rest = lesen("cr_ausstehend", []); if (!rest.length) return true;
  try { await verbinden(); } catch { return false; }
  if (!RG.profil) return false;
  const neu = [];
  for (const e of rest) {
    try { await rangLaden().then(R => R.ergebnisSenden(e)); }
    catch (err) {
      // abgelehnt (schon gewertet, zu alt): verwerfen; nur Netzfehler bleiben liegen
      if (!(err && (err.code === "permission-denied" || err.code === "invalid-argument"))) neu.push(e);
    }
    const g = gespielt(), k = chSchluessel(e.tag, e.kat, e.art); if (g[k] && !neu.includes(e)) { g[k].gesendet = true; speichern("cr_challenges", g); }
  }
  speichern("cr_ausstehend", neu);
  return !neu.length;
}

// ---------- Rangliste ----------
const rg = { zeit: "heute", scope: "welt", kat: null, art: "name" };
const SCOPES = [["welt", "Welt"], ["kontinent", "Kontinent"], ["land", "Land"], ["region", "Region"], ["stadt", "Stadt"], ["freunde", "Freunde"]];
async function rangZeigen() {
  if (!IDX) return;
  if (!rg.kat) rg.kat = (IDX.kategorien.find(k => k.name === "Krypto") || IDX.kategorien[0]).slug;
  $("rgListe").textContent = "Lade …";
  try { await verbinden(); } catch { $("rgListe").innerHTML = `<div class="leise">${OFFLINE_TEXT}</div>`; rgKopf(); profilKarte(); return; }
  if (!RG.profil && !window.profilGefragt) { window.profilGefragt = true; await profilDialog(); }
  await ausstehendSenden().catch(() => {});
  rgKopf(); profilKarte(); rgLaden();
}
function rgKopf() {
  const p = RG && RG.profil;
  const z = $("rgZeit"); z.innerHTML = "";
  [["heute", "Heute (Challenge)"], ["woche", "Diese Woche"], ["allzeit", "Allzeit"]].forEach(([w, t]) => {
    const b = document.createElement("button"); b.className = "chip" + (rg.zeit === w ? " an" : ""); b.textContent = t;
    b.onclick = () => { rg.zeit = w; rgKopf(); rgLaden(); }; z.appendChild(b);
  });
  const s = $("rgScope"); s.innerHTML = "";
  SCOPES.forEach(([w, t]) => {
    const frei = w === "welt" || (p && (w === "freunde" || w === "kontinent" || w === "land" || (w === "region" && p.region) || (w === "stadt" && p.stadt)));
    const b = document.createElement("button"); b.className = "chip" + (rg.scope === w ? " an" : ""); b.disabled = !frei; b.style.opacity = frei ? 1 : .4;
    b.textContent = w === "kontinent" && p ? KONT_NAME[p.kontinent] : w === "land" && p ? landName(p.land) : w === "region" && p && p.region ? ohnePrefix(p.region) : w === "stadt" && p && p.stadt ? ohnePrefix(p.stadt) : t;
    b.onclick = () => { rg.scope = w; rgKopf(); rgLaden(); }; s.appendChild(b);
  });
  $("rgHeuteWahl").classList.toggle("versteckt", rg.zeit !== "heute");
  const k = $("rgKat"); k.innerHTML = IDX.kategorien.map(x => `<option value="${esc(x.slug)}">${esc(x.name)}</option>`).join(""); k.value = rg.kat;
  k.onchange = () => { rg.kat = k.value; rgLaden(); };
  const a = $("rgArt"); a.value = rg.art; a.onchange = () => { rg.art = a.value; rgLaden(); };
}
async function rgLaden() {
  const p = RG && RG.profil, box = $("rgListe");
  if (!RG) return;
  box.textContent = "Lade …";
  const wert = p ? { kontinent: p.kontinent, land: p.land, region: p.region, stadt: p.stadt }[rg.scope] : undefined;
  try {
    const zeilen = await rangLaden().then(R => R.liste({ zeitraum: rg.zeit, kat: rg.kat, art: rg.art, scope: rg.scope, wert }));
    if (!zeilen.length) { box.innerHTML = '<div class="leise">Noch keine Einträge. Sei die Erste oder der Erste!</div>'; return; }
    box.innerHTML = "<table>" + zeilen.map((z, i) => {
      const ich = RG.uid === z.uid, wo = [ohnePrefix(z.stadt), landName(z.land)].filter(Boolean).join(", ");
      return `<tr class="${ich ? "ich" : ""}"><td>${i + 1}</td><td>${flagge(z.land)} ${esc(z.name)}${ich ? " (du)" : ""}</td><td class="leise">${esc(wo)}</td><td><b>${z.punkte}</b></td></tr>`;
    }).join("") + "</table>";
  } catch (e) {
    box.innerHTML = `<div class="leise">${/index/i.test(String(e && e.message)) ? "Die Rangliste wird gerade vorbereitet. Bitte in einigen Minuten noch einmal ansehen." : OFFLINE_TEXT}</div>`;
  }
}
async function profilKarte() {
  const p = RG && RG.profil, box = $("rgProfil");
  if (!p) { box.innerHTML = '<h3>Profil</h3><div class="leise">Noch kein Profil. Ohne Profil kannst du frei spielen, aber nicht in die Rangliste.</div><div style="margin-top:10px"><button class="chip" id="pNeu">Profil anlegen</button></div>'; $("pNeu").onclick = async () => { await profilDialog(); rangZeigen(); }; return; }
  const link = "https://rattenlord.github.io/chart-raten/?freund=" + p.code;
  box.innerHTML = `<h3>Profil und Freunde</h3>
    <div>${flagge(p.land)} <b>${esc(p.name)}</b> <span class="leise">${esc([ohnePrefix(p.stadt), ohnePrefix(p.region), landName(p.land)].filter(Boolean).join(", "))}</span></div>
    <div class="reihe" style="margin-top:10px"><button class="chip" id="pEdit">Profil bearbeiten</button><button class="chip" id="pLoesch">Profil löschen</button></div>
    <div style="margin-top:14px">Dein Freundescode: <b style="letter-spacing:.1em">${esc(p.code)}</b></div>
    <div class="reihe" style="margin-top:8px"><button class="chip" id="pKopieren">Link kopieren</button></div>
    <div style="margin-top:14px" class="reihe"><input type="text" id="fCode" placeholder="Code eines Freundes" maxlength="8" style="max-width:240px"><button class="chip" id="fAdd">Hinzufügen</button></div>
    <div class="leise" id="fMeldung" style="margin-top:6px"></div>
    <div id="fListe" style="margin-top:10px"></div>`;
  $("pEdit").onclick = async () => { await profilDialog(); rangZeigen(); };
  $("pKopieren").onclick = async () => { try { await navigator.clipboard.writeText(link); $("fMeldung").textContent = "Link kopiert: " + link; } catch { $("fMeldung").textContent = "Link: " + link; } };
  $("fAdd").onclick = async () => { const c = $("fCode").value; if (c.trim()) await freundNeu(c); };
  $("pLoesch").onclick = async () => {
    if (!confirm("Profil und alle Ergebnisse in der Rangliste endgültig löschen? Dein lokaler Spielstand (XP, Abzeichen) bleibt auf diesem Gerät.")) return;
    $("fMeldung").textContent = "Lösche …";
    try { await rangLaden().then(R => R.loeschen()); RG = null; localStorage.removeItem("cr_profil"); localStorage.removeItem("cr_ausstehend"); $("rgListe").textContent = ""; toast("Profil gelöscht"); rangZeigen(); }
    catch { $("fMeldung").textContent = "Löschen fehlgeschlagen. Internet prüfen und noch einmal versuchen."; }
  };
  freundeListe();
}
async function freundeListe() {
  const box = $("fListe"); if (!box) return;
  try {
    const fs = await rangLaden().then(R => R.freundeProfile());
    box.innerHTML = fs.length ? "<h3>Freunde</h3>" + fs.map(f => `<div class="freund">${flagge(f.land)} ${esc(f.name)} <button class="chip" data-weg="${esc(f.uid)}">Entfernen</button></div>`).join("") : '<div class="leise">Noch keine Freunde. Tausche Codes aus, dann siehst du sie unter "Freunde".</div>';
    box.querySelectorAll("[data-weg]").forEach(b => { b.onclick = async () => { await rangLaden().then(R => R.freundWeg(b.dataset.weg)); freundeListe(); if (rg.scope === "freunde") rgLaden(); }; });
  } catch { box.textContent = ""; }
}
async function freundNeu(code) {
  let r;
  try { r = await rangLaden().then(R => R.freundHinzu(code)); } catch { r = { fehler: OFFLINE_TEXT }; }
  const m = $("fMeldung"); if (m) m.textContent = r.fehler || `${r.ok} ist jetzt dein Freund.`;
  if (r.ok) { toast("🤝 " + r.ok + " hinzugefügt"); await verbinden().catch(() => {}); Z.pruefen(); if ($("fCode")) $("fCode").value = ""; freundeListe(); if (rg.scope === "freunde") rgLaden(); }
}

// ---------- Start ----------
Z.start = () => {
  leiste();
  const code = new URLSearchParams(location.search).get("freund");
  if (code) {
    history.replaceState(null, "", location.pathname);
    ansicht("rang");
    (async () => {
      const p = await profilSicher();
      if (p.fehler) { toast(p.fehler); return; }
      await freundNeu(code); rangZeigen();
    })();
  }
};
