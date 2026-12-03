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
    const b = F.writeBatch(db);
    b.set(F.doc(db, "ergebnisse", id), { uid: R.uid, ...prof, tag: e.tag, woche, kat: e.kat, art: e.art, punkte: e.punkte, richtig: e.richtig, zeit: F.serverTimestamp() });
    for (const zr of ["a", "w" + woche]) {
      b.set(F.doc(db, "summen", `${zr}_${R.uid}`), { uid: R.uid, zr, ...prof, punkte: F.increment(e.punkte), tage: F.increment(1), letzte: id }, { merge: true });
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
      return alle.sort((a, b) => b.punkte - a.punkte).slice(0, 50);
    }
    const q = F.query(F.collection(db, feld), ...filterKette(basis, o.scope, o.wert), F.orderBy("punkte", "desc"), F.limit(50));
    return zeilen(await mitZeit(F.getDocs(q)));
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
    const meine = s.data().punkte;
    const top = zeilen(await mitZeit(F.getDocs(F.query(F.collection(db, "summen"), F.where("zr", "==", "a"), F.orderBy("punkte", "desc"), F.limit(200)))));
    const i = top.findIndex(z => z.uid === R.uid);
    if (i >= 0) return top.filter(z => z.punkte > meine).length + 1;
    const n = await mitZeit(F.getCountFromServer(F.query(F.collection(db, "summen"), F.where("zr", "==", "a"), F.where("punkte", ">", meine))));
    return n.data().count + 1;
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
