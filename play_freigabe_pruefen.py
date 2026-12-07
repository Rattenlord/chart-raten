"""Vorpruefung fuer Chat-Wecker: ist ein Release von Chart Guesser freigegeben?

Liest per CDP (Chrome-Port 9334, dort ist die Play Console angemeldet) den
Produktions-Track und die Veroeffentlichungsuebersicht. Kein Modell, keine Tokens.
Vertrag wie betrieb/wecker-lauf.ps1 in benj-os:

  0  Chat noetig: Release mit versionCode >= --code ist live, oder Google hat
     etwas abgelehnt (mit --still bei Freigabe stattdessen 2)
  1  noch nicht: Release noch in Pruefung, spaeter erneut fragen
  2  erledigt, kein Chat (nur mit --still)
  3  Pruefung nicht moeglich (Chrome, Anmeldung, Seite): der Chat entscheidet

Beispiel fuer einen Wecker:
  wecker-anlegen.ps1 ... -Vorpruefung "python C:\\Users\\Benj\\chart-raten\\play_freigabe_pruefen.py --code 9"
"""
import argparse
import os
import re
import subprocess
import sys
import time
import urllib.request

BASIS = ("https://play.google.com/console/u/0/developers/8689672194191411663"
         "/app/4972663395581315030")
PORT = 9334
NEIN_FENSTER = 0x08000000  # CREATE_NO_WINDOW


def port_offen() -> bool:
    try:
        urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json/version", timeout=3)
        return True
    except Exception:
        return False


def chrome_starten() -> bool:
    """Startet das Semrush-Chrome versteckt am Bildschirmrand (Memory chart-raten-app)."""
    kandidaten = [
        os.path.expandvars(r"%ProgramFiles%\Google\Chrome\Application\chrome.exe"),
        os.path.expandvars(r"%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe"),
        os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
    ]
    exe = next((k for k in kandidaten if os.path.exists(k)), None)
    if not exe:
        return False
    subprocess.Popen([
        exe, f"--remote-debugging-port={PORT}",
        "--user-data-dir=" + os.path.expandvars(r"%LOCALAPPDATA%\semrush_chrome"),
        "--profile-directory=Default", "--window-position=-32000,-32000",
    ], creationflags=NEIN_FENSTER, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(30):
        time.sleep(1)
        if port_offen():
            return True
    return False


def seitentext(pg, url: str, merkmal: str) -> str:
    pg.goto(url, wait_until="domcontentloaded")
    for _ in range(30):  # bis 30 s, die Console laedt nach
        time.sleep(1)
        t = pg.inner_text("body")
        if merkmal in t:
            return t
    return pg.inner_text("body")


def bewerten(track: str, uebersicht: str, code: int) -> tuple[int, str]:
    """Reine Logik, ohne Browser testbar. Gibt (Exitcode ohne --still, Meldung)."""
    if "Anmelden" in track and "Neuester Release" not in track:
        return 3, "Play Console nicht angemeldet"
    if re.search(r"abgelehnt|Ablehnung|Richtlinienversto", uebersicht + track, re.I):
        return 0, "Google meldet eine Ablehnung oder einen Richtlinienverstoss"
    m = re.search(r"Neuester Release:\s*(\d+)\s*\(([^)]+)\)", track)
    if not m:
        return 3, "Produktions-Track ohne 'Neuester Release' (Seite geaendert?)"
    live, name = int(m.group(1)), m.group(2)
    if live >= code:
        return 0, f"freigegeben: Produktion zeigt {live} ({name})"
    return 1, f"noch nicht: Produktion zeigt {live} ({name}), erwartet {code}"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--code", type=int, required=True, help="erwarteter versionCode")
    ap.add_argument("--still", action="store_true", help="bei Freigabe 2 statt 0")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    if not port_offen() and not chrome_starten():
        print("Chrome-Port 9334 zu und nicht startbar")
        return 3
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            b = p.chromium.connect_over_cdp(f"http://127.0.0.1:{PORT}")
            pg = b.contexts[0].new_page()
            try:
                track = seitentext(pg, BASIS + "/tracks/production", "Neuester Release")
                uebersicht = seitentext(pg, BASIS + "/publishing", "Zuletzt")
            finally:
                pg.close()
    except Exception as e:  # Seite, CDP, Playwright
        print(f"Pruefung gescheitert: {e}")
        return 3
    finally:
        versteck = os.path.expanduser(r"~\benj-os\betrieb\hilfschrome-verstecken.ps1")
        if os.path.exists(versteck):
            subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", versteck],
                           creationflags=NEIN_FENSTER, capture_output=True, timeout=60)
    rc, meldung = bewerten(track, uebersicht, a.code)
    print(meldung)
    if rc == 0 and a.still and meldung.startswith("freigegeben"):
        return 2
    return rc


if __name__ == "__main__":
    sys.exit(main())
