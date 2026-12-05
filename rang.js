// Ranglisten-Anbindung (Firebase, Spark-Tarif). Wird nur geladen, wenn der Nutzer Challenge oder Rangliste oeffnet.
// Faellt das Netz oder Firebase aus, laeuft das Spiel normal weiter: das Versprechen aus rangLaden() lehnt dann ab.
const V = "12.6.0";
const CDN = `https://www.gstatic.com/firebasejs/${V}/`;
const KONFIG = {
  apiKey: "AIzaSyBVIaWP_P_GQMPes3I-DBCGfYz35JStaX0",
  authDomain: "chart-guesser.firebaseapp.com",
  projectId: "chart-guesser",
  storageBucket: "chart-guesser.firebasestorage.app",
  messagingSenderId: "764165335857",
  appId: "1:764165335857:web:34dbe2cb55da414b1d5e10"
};

// Gesamtscore einer Wertung. stat = { punkte, n (beantwortet), k (richtig), summeSekunden (je Frage auf 30 s gedeckelt), besteSerie }.
// Echte Punktvergabe im Spiel: 1 bis 6 je richtiger Antwort, meist 2 bis 4 (3 Grundpunkte minus Tipps plus Serienbonus bis 3).
// Grobe Groessenordnung bei 300 von 400 richtig: Punkte ~900, Quote-Teil ~1000, Tempo-Teil ~350, Serie ~180. So zaehlt jedes Stueck spuerbar.
//   w     = n / (n + 40)               Vertrauen: wenige Antworten lassen Quote und Tempo kaum zaehlen (1 von 1 landet nie vorn)
//   quote = (k + 10 * 0.25) / (n + 10) geglaettet Richtung Zufall (25 % bei vier Antworten); sinkt die Quote, sinkt der Score
//   tempo = clamp((20 - avgSek) / 17, 0, 1)   3 s oder schneller = 1, 20 s oder langsamer = 0
//   koennen = max(0, (quote - 0.25) / 0.75)   Anteil ueber Zufall: blindes Raten (25 %) ergibt 0
//   score = punkte + round(w * koennen * (1600 + 800 * tempo)) + 15 * besteSerie
// Tempo zaehlt nur mal Koennen: schnelles Blindklicken (5 von 15 in 0,7 s) brachte vorher +260, jetzt rund +40.
// Bestandsprofile ohne n/k/Zeit: w = 0, also punkte + 15 * besteSerie.
function gesamtScore(stat) {
  const punkte = +stat.punkte || 0, n = +stat.n || 0, k = +stat.k || 0, serie = +stat.besteSerie || 0;
  const w = n / (n + 40);
  const quote = (k + 10 * 0.25) / (n + 10);
  const avgSek = n ? (+stat.summeSekunden || 0) / n : 20;
  const tempo = Math.min(1, Math.max(0, (20 - avgSek) / 17));
  const koennen = Math.max(0, (quote - 0.25) / 0.75);
  return punkte + Math.round(w * koennen * (1600 + 800 * tempo)) + 15 * serie;
}
// Zeile aus Firestore mit Score und Anzeigewerten (Quote %, Sekunden, Serie) anreichern
function wertung(z, mitScore) {
  const n = +z.n || 0;
  const r = { ...z, quotePro: n ? Math.round(100 * (+(z.k ?? z.richtig) || 0) / n) : null, avgSek: n ? (+z.sek || 0) / n : null, serie: +z.serie || 0 };
  r.score = mitScore ? gesamtScore({ punkte: z.punkte, n, k: z.k, summeSekunden: z.sek, besteSerie: z.serie }) : z.punkte;
  return r;
}
const SUMMEN_MAX = 300; // Summen werden serverseitig nach Punkten begrenzt und dann nach Score sortiert (Index bleibt, Bestandsprofile ohne Score-Feld fehlen nicht)

async function aufbauen() {
  const [A, Au, F] = await Promise.all([
    import(CDN + "firebase-app.js"), import(CDN + "firebase-auth.js"), import(CDN + "firebase-firestore.js")
  ]);
  const app = A.initializeApp(KONFIG);
  const auth = Au.initializeAuth(app, { persistence: Au.browserLocalPersistence });
  const db = F.initializeFirestore(app, { experimentalAutoDetectLongPolling: true });
  const mitZeit = (p, ms = 15000) => Promise.race([p, new Promise((_, nein) => setTimeout(() => nein(new Error("Zeit")), ms))]);

  const R = { profil: null, uid: null };
  const profilRef = uid => F.doc(db, "spieler", uid);

  async function anmelden() {
    if (!auth.currentUser) {
      await mitZeit(new Promise((ok, nein) => {
        const ab = Au.onAuthStateChanged(auth, u => { ab(); ok(u); });
      }), 8000).catch(() => {});
    }
    if (!auth.currentUser) await mitZeit(Au.signInAnonymously(auth));
    R.uid = auth.currentUser.uid;
    const s = await mitZeit(F.getDoc(profilRef(R.uid)));
    R.profil = s.exists() ? s.data() : null;
    return R;
  }
  R.bereit = anmelden;

  const code8 = () => { const z = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"; let c = ""; const b = crypto.getRandomValues(new Uint8Array(8)); b.forEach(x => c += z[x % z.length]); return c; };

  // Profil anlegen oder aendern: f = { name, land, kontinent, region, stadt }
  R.profilSpeichern = async f => {
    await anmelden();
    if (!R.profil) {
      const neu = { uid: R.uid, name: f.name, land: f.land, kontinent: f.kontinent, region: f.region, stadt: f.stadt, code: code8(), erstellt: F.serverTimestamp(), freunde: [] };
      await mitZeit(F.setDoc(profilRef(R.uid), neu));
    } else {
      await mitZeit(F.updateDoc(profilRef(R.uid), { name: f.name, land: f.land, kontinent: f.kontinent, region: f.region, stadt: f.stadt }));
    }
    const s = await mitZeit(F.getDoc(profilRef(R.uid)));
    R.profil = s.data();
    return R.profil;
  };

  // Ergebnis einer Challenge: ein Ergebnis plus Summen fuer Allzeit und Woche, alles in einem Schreibvorgang
  R.ergebnisSenden = async e => {
    await anmelden();
    if (!R.profil) throw new Error("Kein Profil");
    const p = R.profil, woche = Math.floor((e.tag + 3) / 7);
    const id = `${e.tag}_${e.kat}_${e.art}_${R.uid}`;
    const prof = { name: p.name, land: p.land, kontinent: p.kontinent, region: p.region, stadt: p.stadt };
    // Alte, noch wartende Ergebnisse ohne Messwerte: 15 Fragen, 10 s je Frage, keine Serie (neutral)
    const n = e.n || 15, sek = Math.round(e.sek === undefined ? 10 * n : e.sek), serie = e.serie || 0;
    const b = F.writeBatch(db);
    b.set(F.doc(db, "ergebnisse", id), { uid: R.uid, ...prof, tag: e.tag, woche, kat: e.kat, art: e.art, punkte: e.punkte, richtig: e.richtig, n, sek, serie, zeit: F.serverTimestamp() });
    for (const zr of ["a", "w" + woche]) {
      const ref = F.doc(db, "summen", `${zr}_${R.uid}`);
      const alt = await mitZeit(F.getDoc(ref)), a = alt.exists() ? alt.data() : {};
      // beste Serie ist ein Maximum, das kann increment() nicht: darum erst lesen, dann setzen (Regeln pruefen max(alt, neu))
      b.set(ref, { uid: R.uid, zr, ...prof, punkte: F.increment(e.punkte), tage: F.increment(1), n: F.increment(n), k: F.increment(e.richtig), sek: F.increment(sek), serie: Math.max(a.serie || 0, serie), letzte: id }, { merge: true });
    }
    await mitZeit(b.commit());
  };

  const zeilen = s => s.docs.map(d => d.data());
  const filterKette = (basis, scope, wert) => scope && scope !== "welt" ? [...basis, F.where(scope, "==", wert)] : basis;

  // Rangliste: art "heute" | "woche" | "allzeit"; scope "welt" | "kontinent" | "land" | "region" | "stadt" | "freunde"
  R.liste = async o => {
    await anmelden();
    const heute = Math.floor(Date.now() / 86400000);
    let basis, feld;
    if (o.zeitraum === "heute") { basis = [F.where("tag", "==", heute), F.where("kat", "==", o.kat), F.where("art", "==", o.art)]; feld = "ergebnisse"; }
    else { basis = [F.where("zr", "==", o.zeitraum === "woche" ? "w" + Math.floor((heute + 3) / 7) : "a")]; feld = "summen"; }
    if (o.scope === "freunde") {
      const ids = [R.uid, ...((R.profil && R.profil.freunde) || [])];
      let alle = [];
      for (let i = 0; i < ids.length; i += 30) {
        const s = await mitZeit(F.getDocs(F.query(F.collection(db, feld), ...basis, F.where("uid", "in", ids.slice(i, i + 30)))));
        alle = alle.concat(zeilen(s));
      }
      return alle.map(z => wertung(z, feld === "summen")).sort((a, b) => b.score - a.score).slice(0, 50);
    }
    const q = F.query(F.collection(db, feld), ...filterKette(basis, o.scope, o.wert), F.orderBy("punkte", "desc"), F.limit(feld === "summen" ? SUMMEN_MAX : 50));
    return zeilen(await mitZeit(F.getDocs(q))).map(z => wertung(z, feld === "summen")).sort((a, b) => b.score - a.score).slice(0, 50);
  };

  // Einstellung im Konto merken (nur Chartart "linie" oder "kerzen")
  R.einstellung = async e => {
    await anmelden();
    if (!R.profil || (e.chartart !== "linie" && e.chartart !== "kerzen")) return;
    await mitZeit(F.updateDoc(profilRef(R.uid), { chartart: e.chartart }));
    R.profil.chartart = e.chartart;
  };

  // Weltrang in der Allzeit-Wertung: Platz in den besten 200, sonst Zaehlung aller Besseren; null ohne Wertung
  R.weltrang = async () => {
    await anmelden();
    const s = await mitZeit(F.getDoc(F.doc(db, "summen", "a_" + R.uid)));
    if (!s.exists()) return null;
    const meine = wertung(s.data(), true).score;
    const top = zeilen(await mitZeit(F.getDocs(F.query(F.collection(db, "summen"), F.where("zr", "==", "a"), F.orderBy("punkte", "desc"), F.limit(SUMMEN_MAX))))).map(z => wertung(z, true));
    return top.filter(z => z.uid !== R.uid && z.score > meine).length + 1;
  };

  R.freundeProfile = async () => {
    await anmelden();
    const ids = (R.profil && R.profil.freunde) || [];
    let alle = [];
    for (let i = 0; i < ids.length; i += 30) {
      alle = alle.concat(zeilen(await mitZeit(F.getDocs(F.query(F.collection(db, "spieler"), F.where("uid", "in", ids.slice(i, i + 30)))))));
    }
    return alle;
  };

  R.freundHinzu = async code => {
    await anmelden();
    if (!R.profil) throw new Error("Kein Profil");
    const s = await mitZeit(F.getDocs(F.query(F.collection(db, "spieler"), F.where("code", "==", code.trim().toUpperCase()), F.limit(1))));
    if (s.empty) return { fehler: "Kein Spieler mit diesem Code gefunden." };
    const f = s.docs[0].data();
    if (f.uid === R.uid) return { fehler: "Das ist dein eigener Code." };
    if ((R.profil.freunde || []).includes(f.uid)) return { fehler: f.name + " ist schon in deiner Liste." };
    if ((R.profil.freunde || []).length >= 29) return { fehler: "Mehr als 29 Freunde gehen nicht." };
    await mitZeit(F.updateDoc(profilRef(R.uid), { freunde: F.arrayUnion(f.uid) }));
    R.profil.freunde = [...(R.profil.freunde || []), f.uid];
    return { ok: f.name };
  };
  R.freundWeg = async uid => {
    await anmelden();
    await mitZeit(F.updateDoc(profilRef(R.uid), { freunde: F.arrayRemove(uid) }));
    R.profil.freunde = (R.profil.freunde || []).filter(x => x !== uid);
  };

  // Profil loeschen: erst das Profil (danach duerfen die Regeln das Loeschen der Ergebnisse zu), dann alles andere, dann das Konto
  R.loeschen = async () => {
    await anmelden();
    const uid = R.uid;
    await mitZeit(F.deleteDoc(profilRef(uid)));
    for (const feld of ["ergebnisse", "summen"]) {
      for (;;) {
        const s = await mitZeit(F.getDocs(F.query(F.collection(db, feld), F.where("uid", "==", uid), F.limit(10))));
        if (s.empty) break;
        const b = F.writeBatch(db); s.docs.forEach(d => b.delete(d.ref));
        await mitZeit(b.commit());
      }
    }
    try { await Au.deleteUser(auth.currentUser); } catch { try { await Au.signOut(auth); } catch {} }
    R.profil = null; R.uid = null;
  };
  return R;
}

aufbauen().then(window.RANGP_ok, window.RANGP_nein);
