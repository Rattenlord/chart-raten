"""Holt Wochenkerzen (10 Jahre) von Yahoo Finance und schreibt die Kursdateien fuer das Spiel.

Aufruf: python daten_holen.py
Kein Schluessel noetig. Ein Wert, der nicht kommt, wird uebersprungen.

Ausgabe:
  data/<slug>.js   eine Datei je Kategorie (nur die gewaehlten Kategorien werden im Spiel geladen)
  data/index.js    Stand, Kategorien mit Anzahl und die Namensliste aller Werte (ohne Kurse)
  listen/*.json    zuletzt geholte Mitgliederlisten (Fallback, wenn Wikipedia oder CoinGecko nicht antworten)

Schutz: kommen insgesamt oder in einer Kategorie weniger als 80 Prozent der bisherigen Werte an,
bricht das Skript mit Exitcode 2 ab und schreibt nichts (das Spiel soll nicht still schrumpfen).
"""
import json
import os
import re
import sys
import threading
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

WURZEL = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(WURZEL, "data")
LISTEN = os.path.join(WURZEL, "listen")
UA = "Mozilla/5.0 (compatible; chart-raten-datenholer/2.0; +https://github.com/Rattenlord/chart-raten)"
MIN_WOCHEN = 30
MAX_PARALLEL = 8
MIN_ANTEIL = 0.8
BINANCE_HOSTS = ["api.binance.com", "data-api.binance.vision"]  # zweiter Host, falls der erste (z. B. aus GitHub Actions) gesperrt ist
MAX_ALTER_TAGE = 45  # ein Wert, dessen letzte Kerze aelter ist, ist eingestellt

# Anzeigereihenfolge im Spiel
REIHENFOLGE = ["Nasdaq 100", "S&P 500", "DAX 40", "Krypto", "Dow Jones 30", "MDAX", "Euro Stoxx 50", "Tech-Aktien",
               "Indizes", "Edelmetalle", "Rohstoffe", "Währungspaare"]
SLUGS = {"Indizes": "indizes", "DAX 40": "dax-40", "MDAX": "mdax", "Euro Stoxx 50": "euro-stoxx-50",
         "S&P 500": "sp-500", "Nasdaq 100": "nasdaq-100", "Dow Jones 30": "dow-jones-30", "Tech-Aktien": "tech-aktien",
         "Krypto": "krypto", "Währungspaare": "waehrungen", "Edelmetalle": "edelmetalle", "Rohstoffe": "rohstoffe"}
# Umbenannte Kategorien: der Schutz gegen Schrumpfen vergleicht unter dem neuen Namen
ALTE_NAMEN = {"Währungen": "Währungspaare"}
AKTIEN_KATEGORIEN = {"DAX 40", "MDAX", "Euro Stoxx 50", "S&P 500", "Nasdaq 100", "Dow Jones 30", "Tech-Aktien"}

KATEGORIEN = {
    "DAX 40": {
        "ADS.DE": "Adidas", "AIR.DE": "Airbus", "ALV.DE": "Allianz", "BAS.DE": "BASF",
        "BAYN.DE": "Bayer", "BEI.DE": "Beiersdorf", "BMW.DE": "BMW", "BNR.DE": "Brenntag",
        "CBK.DE": "Commerzbank", "CON.DE": "Continental", "DTG.DE": "Daimler Truck",
        "DBK.DE": "Deutsche Bank", "DB1.DE": "Deutsche Börse", "DHL.DE": "DHL Group",
        "DTE.DE": "Deutsche Telekom", "EOAN.DE": "E.ON", "FRE.DE": "Fresenius",
        "HNR1.DE": "Hannover Rück", "HEI.DE": "Heidelberg Materials", "HEN3.DE": "Henkel",
        "IFX.DE": "Infineon", "MBG.DE": "Mercedes-Benz", "MRK.DE": "Merck KGaA",
        "MTX.DE": "MTU Aero Engines", "MUV2.DE": "Münchener Rück", "P911.DE": "Porsche AG",
        "PAH3.DE": "Porsche SE", "QIA.DE": "Qiagen", "RHM.DE": "Rheinmetall", "RWE.DE": "RWE",
        "SAP.DE": "SAP", "SRT3.DE": "Sartorius", "SIE.DE": "Siemens", "ENR.DE": "Siemens Energy",
        "SHL.DE": "Siemens Healthineers", "SY1.DE": "Symrise", "VOW3.DE": "Volkswagen",
        "VNA.DE": "Vonovia", "ZAL.DE": "Zalando", "G1A.DE": "GEA Group",
    },
    "MDAX": {
        "AIXA.DE": "Aixtron", "BOSS.DE": "Hugo Boss", "DUE.DE": "Dürr", "EVK.DE": "Evonik",
        "EVT.DE": "Evotec", "FNTN.DE": "Freenet", "FRA.DE": "Fraport", "FPE3.DE": "Fuchs",
        "G24.DE": "Scout24", "GXI.DE": "Gerresheimer", "HAG.DE": "Hensoldt", "HOT.DE": "Hochtief",
        "JUN3.DE": "Jungheinrich", "KBX.DE": "Knorr-Bremse", "KGX.DE": "Kion", "LHA.DE": "Lufthansa",
        "LEG.DE": "LEG Immobilien", "NEM.DE": "Nemetschek", "PUM.DE": "Puma", "RAA.DE": "Rational",
        "RRTL.DE": "RTL Group", "SDF.DE": "K+S", "TEG.DE": "TAG Immobilien", "TLX.DE": "Talanx",
        "TMV.DE": "TeamViewer", "UTDI.DE": "United Internet", "WCH.DE": "Wacker Chemie",
        "LXS.DE": "Lanxess", "AFX.DE": "Carl Zeiss Meditec", "BC8.DE": "Bechtle",
        "EVD.DE": "CTS Eventim", "HFG.DE": "HelloFresh", "KRN.DE": "Krones", "NDA.DE": "Aurubis",
        "SAX.DE": "Ströer", "TKA.DE": "Thyssenkrupp", "1U1.DE": "1&1", "DHER.DE": "Delivery Hero",
        "SIX2.DE": "Sixt", "FIE.DE": "Fielmann", "NDX1.DE": "Nordex", "TUI1.DE": "TUI",
        "PSM.DE": "ProSiebenSat.1", "R3NK.DE": "Renk", "OHB.DE": "OHB", "DWNI.DE": "Deutsche Wohnen",
    },
    "Euro Stoxx 50": {
        "ASML.AS": "ASML", "MC.PA": "LVMH", "OR.PA": "L'Oréal", "TTE.PA": "TotalEnergies",
        "SAN.PA": "Sanofi", "AI.PA": "Air Liquide", "SU.PA": "Schneider Electric", "BNP.PA": "BNP Paribas",
        "RMS.PA": "Hermès", "EL.PA": "EssilorLuxottica", "CS.PA": "AXA", "DG.PA": "Vinci",
        "SAF.PA": "Safran", "KER.PA": "Kering", "RI.PA": "Pernod Ricard", "BN.PA": "Danone",
        "ITX.MC": "Inditex (Zara)", "SAN.MC": "Banco Santander", "IBE.MC": "Iberdrola", "BBVA.MC": "BBVA",
        "ENEL.MI": "Enel", "ENI.MI": "Eni", "ISP.MI": "Intesa Sanpaolo", "UCG.MI": "UniCredit",
        "RACE.MI": "Ferrari", "STLAM.MI": "Stellantis", "ABI.BR": "AB InBev", "INGA.AS": "ING",
        "AD.AS": "Ahold Delhaize", "PRX.AS": "Prosus", "NOKIA.HE": "Nokia", "ADYEN.AS": "Adyen",
        "WKL.AS": "Wolters Kluwer",
        "SAP.DE": "SAP", "SIE.DE": "Siemens", "ALV.DE": "Allianz", "DTE.DE": "Deutsche Telekom",
        "AIR.DE": "Airbus", "MUV2.DE": "Münchener Rück", "MBG.DE": "Mercedes-Benz", "BMW.DE": "BMW",
        "BAS.DE": "BASF", "IFX.DE": "Infineon", "ADS.DE": "Adidas", "DB1.DE": "Deutsche Börse",
        "DHL.DE": "DHL Group", "VOW3.DE": "Volkswagen", "BAYN.DE": "Bayer", "RHM.DE": "Rheinmetall",
    },
    "Tech-Aktien": {
        "AAPL": "Apple", "MSFT": "Microsoft", "NVDA": "Nvidia", "AMZN": "Amazon",
        "GOOGL": "Alphabet (Google)", "META": "Meta (Facebook)", "TSLA": "Tesla", "NFLX": "Netflix",
        "INTC": "Intel", "AMD": "AMD", "ORCL": "Oracle", "CSCO": "Cisco", "IBM": "IBM",
        "PYPL": "PayPal", "UBER": "Uber", "ADBE": "Adobe", "CRM": "Salesforce", "AVGO": "Broadcom",
        "QCOM": "Qualcomm", "TSM": "TSMC", "ASML.AS": "ASML", "SAP.DE": "SAP", "PLTR": "Palantir",
        "SHOP": "Shopify", "SPOT": "Spotify", "CRWD": "CrowdStrike", "MU": "Micron", "TXN": "Texas Instruments",
        "ARM": "Arm Holdings", "COIN": "Coinbase", "ABNB": "Airbnb", "DELL": "Dell", "SONY": "Sony",
        "BABA": "Alibaba", "0700.HK": "Tencent", "005930.KS": "Samsung", "IFX.DE": "Infineon",
    },
    "Indizes": {
        "^GDAXI": "DAX", "^GSPC": "S&P 500", "^DJI": "Dow Jones", "^IXIC": "Nasdaq Composite",
        "^N225": "Nikkei 225", "^FTSE": "FTSE 100", "^FCHI": "CAC 40",
        "^STOXX50E": "Euro Stoxx 50", "^HSI": "Hang Seng", "^SSMI": "SMI",
        "^MDAXI": "MDAX", "000001.SS": "Shanghai Composite",
        "^TECDAX": "TecDAX", "^SDAXI": "SDAX", "^ATX": "ATX", "^BFX": "BEL 20", "^AEX": "AEX",
        "^IBEX": "IBEX 35", "FTSEMIB.MI": "FTSE MIB", "^OMX": "OMX Stockholm 30", "OBX.OL": "OBX Oslo",
        "PSI20.LS": "PSI", "^BVSP": "Bovespa", "^MXX": "IPC Mexiko", "^GSPTSE": "TSX Kanada",
        "^AXJO": "ASX 200", "^NZ50": "NZX 50", "^KS11": "KOSPI", "^TWII": "Taiex", "^BSESN": "Sensex",
        "^NSEI": "Nifty 50", "^JKSE": "Jakarta Composite", "^KLSE": "FTSE Malaysia KLCI",
        "^STI": "Straits Times", "^TA125.TA": "TA-125", "^RUT": "Russell 2000", "^NDX": "Nasdaq 100",
        "^SOX": "Philadelphia Semiconductor", "^VIX": "VIX", "XU100.IS": "BIST 100",
        "^STOXX": "STOXX Europe 600", "^N100": "Euronext 100", "^HSCE": "Hang Seng China Enterprises",
        "399001.SZ": "Shenzhen Component", "^DJT": "Dow Jones Transport", "^DJU": "Dow Jones Utilities",
        "^NYA": "NYSE Composite", "^W5000": "Wilshire 5000", "^FTMC": "FTSE 250", "^J203.JO": "JSE All Share",
    },
    # Nur echte Metallpreise (Futures in US-Dollar je Feinunze), keine Minenaktien und keine ETFs.
    # Euro-Reihen (z. B. Gold in Euro) fehlen mit Absicht: Im Vier-Antworten-Modus waeren Gold (USD) und
    # Gold (EUR) kaum zu unterscheiden, die Antwort waere Raten.
    "Edelmetalle": {
        "GC=F": "Gold (USD je Unze)", "SI=F": "Silber (USD je Unze)",
        "PL=F": "Platin (USD je Unze)", "PA=F": "Palladium (USD je Unze)",
    },
    # Nur Futures (=F), die Yahoo als Rohstoffpreis liefert. Mikro-, Mini- und Finanzkontrakte
    # (Zinsen, Indizes, Devisen) gehoeren nicht hierher, ETFs, ETCs und Minenaktien ebenso nicht.
    "Rohstoffe": {
        "CL=F": "Rohöl WTI (USD je Fass)", "BZ=F": "Rohöl Brent (USD je Fass)", "NG=F": "Erdgas (USD je MMBtu)",
        "HO=F": "Heizöl (USD je Gallone)", "RB=F": "Benzin (USD je Gallone)",
        "HG=F": "Kupfer (USD je Pfund)", "ALI=F": "Aluminium (USD je Tonne)", "HRC=F": "Stahl (USD je Tonne)",
        "TIO=F": "Eisenerz (USD je Tonne)",
        "ZW=F": "Weizen (US-Cent je Scheffel)", "KE=F": "Winterweizen (US-Cent je Scheffel)",
        "ZC=F": "Mais (US-Cent je Scheffel)", "ZS=F": "Sojabohnen (US-Cent je Scheffel)",
        "ZM=F": "Sojaschrot (USD je Tonne)", "ZL=F": "Sojaöl (US-Cent je Pfund)",
        "ZO=F": "Hafer (US-Cent je Scheffel)", "ZR=F": "Reis (USD je 100 Pfund)", "LBR=F": "Holz (USD je 1.000 Brettfuß)",
        "KC=F": "Kaffee (US-Cent je Pfund)", "CC=F": "Kakao (USD je Tonne)", "SB=F": "Zucker (US-Cent je Pfund)",
        "CT=F": "Baumwolle (US-Cent je Pfund)", "OJ=F": "Orangensaft (US-Cent je Pfund)",
        "LE=F": "Lebendrind (US-Cent je Pfund)", "GF=F": "Mastrind (US-Cent je Pfund)",
        "HE=F": "Magerschwein (US-Cent je Pfund)",
        "DC=F": "Milch (USD je 100 Pfund)", "GNF=F": "Magermilchpulver (US-Cent je Pfund)",
        "CB=F": "Butter (US-Cent je Pfund)",
        "GDK=F": "Milch Klasse IV (USD je 100 Pfund)", "CSC=F": "Käse (USD je Pfund)",
        "TTF=F": "Erdgas TTF (EUR je MWh)", "NBP=F": "Erdgas UK NBP (Pence je Therm)",
    },
    "Krypto": {
        "BTC-USD": "Bitcoin", "ETH-USD": "Ethereum", "SOL-USD": "Solana", "XRP-USD": "XRP",
        "DOGE-USD": "Dogecoin", "ADA-USD": "Cardano", "BNB-USD": "BNB", "LTC-USD": "Litecoin",
    },
}

# ---------------------------------------------------------------- Waehrungspaare
# Rangfolge der Waehrungen; ein Paar heisst "frueher/spaeter" (EUR/USD, USD/JPY, EUR/TRY).
WAEHRUNGEN = ["EUR", "GBP", "AUD", "NZD", "USD", "CAD", "CHF", "JPY", "SEK", "NOK", "PLN", "CZK", "HUF",
              "TRY", "ZAR", "MXN", "CNY", "SGD", "INR", "BRL", "KRW", "ILS", "THB"]
WAEHRUNGS_KANDIDATEN = 120  # mehr als 100, falls Yahoo einzelne Paare nicht hat
WAEHRUNGS_ZIEL = 100


def waehrungspaare():
    paare = [(i + j, i, WAEHRUNGEN[i], WAEHRUNGEN[j]) for i in range(len(WAEHRUNGEN)) for j in range(i + 1, len(WAEHRUNGEN))]
    paare.sort()
    return [(f"{a}{b}=X", f"{a}/{b}") for _, _, a, b in paare[:WAEHRUNGS_KANDIDATEN]]


# ---------------------------------------------------------------- Namen kuerzen
SUFFIX = {"inc", "incorporated", "corp", "corporation", "co", "company", "ltd", "limited", "plc", "ag", "se",
          "nv", "sa", "holdings", "holding", "group", "llc", "lp", "and", "&", "class", "platforms", "international"}


def kurzname(roh):
    n = re.sub(r"<ref.*?(</ref>|/>)", "", roh, flags=re.S)
    n = re.sub(r"\{\{.*?\}\}", "", n)
    n = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", n)
    n = n.replace("&amp;", "&").replace("'''", "").replace("''", "")
    n = re.sub(r"\(.*?\)", "", n)
    n = re.sub(r"[\[\]]", "", n)
    n = re.sub(r"\s+", " ", n).strip(" ,.")
    n = re.sub(r"^The\s+", "", n)
    teile = n.replace(",", " ").split()
    while len(teile) > 1:
        letzt = teile[-1].strip(".").lower()
        if letzt in SUFFIX:
            teile.pop()
            continue
        break
    # "N.V." und Co. am Ende
    text = " ".join(teile)
    text = re.sub(r"\s+(N\.V\.|S\.A\.|SE|AG|plc|PLC|Ltd\.?|Co\.?)$", "", text).strip(" ,.&")
    return text or roh.strip()


def norm(s):
    s = unicodedata.normalize("NFD", s.lower())
    return re.sub(r"[^a-z0-9]", "", "".join(c for c in s if not unicodedata.combining(c)))


# ---------------------------------------------------------------- Quellen mit Fallback
def web_text(url, versuche=3):
    letzter = None
    for v in range(versuche):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=30) as r:
                return r.read().decode("utf-8")
        except Exception as e:  # noqa: BLE001
            letzter = e
            time.sleep(2 + 3 * v)
    raise RuntimeError(f"{url}: {letzter}")


def liste_laden(name):
    pfad = os.path.join(LISTEN, name + ".json")
    with open(pfad, encoding="utf-8") as f:
        return [tuple(x) for x in json.load(f)]


def liste_speichern(name, eintraege):
    os.makedirs(LISTEN, exist_ok=True)
    with open(os.path.join(LISTEN, name + ".json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump([list(e) for e in eintraege], f, ensure_ascii=False, indent=0)
        f.write("\n")


def mit_fallback(name, holer, mindestens):
    """Holt eine Liste frisch; bei Fehler oder zu kleinem Ergebnis gilt die gespeicherte letzte Liste."""
    try:
        eintraege = holer()
        if len(eintraege) < mindestens:
            raise RuntimeError(f"nur {len(eintraege)} Eintraege (erwartet mindestens {mindestens})")
        liste_speichern(name, eintraege)
        print(f"Liste {name}: {len(eintraege)} frisch geholt", flush=True)
        return eintraege
    except Exception as e:  # noqa: BLE001
        eintraege = liste_laden(name)
        print(f"Liste {name}: Quelle nicht nutzbar ({e}), gespeicherte Liste mit {len(eintraege)} Eintraegen", flush=True)
        return eintraege


def wiki_tabelle(seite, symbolspalte_regex):
    roh = web_text(f"https://en.wikipedia.org/w/index.php?title={urllib.parse.quote(seite)}&action=raw")
    tab = roh[roh.index('id="constituents"'):]
    tab = tab[:tab.index("\n|}")]
    zeilen = tab.split("\n|-")[1:]
    aus = []
    for z in zeilen:
        zellen = [c.strip() for c in re.split(r"\n\|\|?|\s\|\|\s", z.strip("\n")) if c.strip()]
        zellen = [re.sub(r"^\|\s*", "", c) for c in zellen]
        if len(zellen) < 2:
            continue
        m = re.search(symbolspalte_regex, zellen[0])
        if not m:
            continue
        sym = m.group(1).strip().replace(".", "-").upper()
        aus.append((sym, kurzname(zellen[1])))
    return aus


def dj30():
    roh = web_text("https://en.wikipedia.org/w/index.php?title=List_of_Dow_Jones_Industrial_Average_companies&action=raw")
    tab = roh[roh.index('id="constituents"'):]
    tab = tab[:tab.index("\n|}")]
    aus = []
    for z in tab.split("\n|-")[1:]:
        zeilen = [re.sub(r"^\|\s*", "", x.strip()) for x in z.strip("\n").split("\n") if x.startswith("|")]
        if len(zeilen) < 3:
            continue
        m = re.search(r"\{\{[A-Za-z]+ link\|([A-Za-z.\-]{1,6})\}\}", zeilen[2])
        if m:
            aus.append((m.group(1).upper().replace(".", "-"), kurzname(re.sub(r"<br\s*/?>.*", "", zeilen[0]))))
    return aus


def sp500():
    return wiki_tabelle("List_of_S&P_500_companies", r"(?:Symbol\|)?([A-Za-z.\-]{1,6})\}\}")


def nasdaq100():
    def holen():
        roh = web_text("https://en.wikipedia.org/w/index.php?title=List_of_NASDAQ-100_companies&action=raw")
        tab = roh[roh.index('id="constituents"'):]
        tab = tab[:tab.index("\n|}")]
        aus = []
        for z in tab.split("\n|-")[1:]:
            teile = re.split(r"\s\|\|\s", re.sub(r"^\s*\|\s*", "", z.strip("\n"), count=1))
            if len(teile) < 2:
                continue
            sym = teile[0].strip()
            if not re.fullmatch(r"[A-Z.\-]{1,6}", sym):
                continue
            aus.append((sym.replace(".", "-"), kurzname(teile[1])))
        return aus
    return holen()


STABIL_SYMBOLE = {"usdt", "usdc", "dai", "usde", "usds", "busd", "tusd", "fdusd", "usdd", "pyusd", "gusd", "usdp",
                  "frax", "lusd", "susd", "eurc", "eurs", "usdb", "usd0", "usdy", "usdt0", "rlusd", "usdg", "bfusd",
                  "usdtb", "usdf", "crvusd", "gho", "mim", "usdx", "usd1", "usdai", "ustb", "buidl", "usyc", "usdo",
                  "paxg", "xaut", "kau", "wbtc", "weth", "steth", "wsteth", "weeth", "cbbtc", "cbeth", "reth", "wbeth",
                  "wbnb", "solvbtc", "lbtc", "ezeth", "rseth", "jitosol", "msol", "bnsol", "bsol", "susde", "sdai",
                  "susds", "eeth", "oseth", "ethx", "tbtc", "fbtc", "wrbtc", "stbtc", "unibtc", "pumpbtc", "wtrx"}
STABIL_NAME = re.compile(r"wrapped|staked|staking|restaked|bridged|\bpeg\b|tokenized|stablecoin|\busd\b|dollar|"
                         r"treasury|liquid|yield|btc\.b", re.I)
# Tokenisierte Aktien, ETFs, Metalle und Waehrungs-Token sind keine Krypto-Coins
KEIN_COIN = re.compile(r"xstock|tokenized|\bgold\b|\bsilver\b|coinvertible|jpy coin|brazilian digital|^usd|^eur |"
                       r"^usa?t$|^a7a5$|\(ondo", re.I)


KRYPTO_PREIS = {}  # aktueller CoinGecko-Kurs je Symbol, Plausibilitaetsprobe fuer die Zweitquellen


def krypto_kandidaten():
    aus = []
    for seite in (1, 2):
        url = ("https://api.coingecko.com/api/v3/coins/markets?vs_currency=usd&order=market_cap_desc"
               f"&per_page=250&page={seite}&sparkline=false")
        aus += json.loads(web_text(url))
        time.sleep(2)
    erg = []
    for c in aus:
        sym, name, preis = c["symbol"].lower(), c["name"], c.get("current_price") or 0
        if KEIN_COIN.search(name) or sym in STABIL_SYMBOLE or c["id"].startswith(("wrapped-", "staked-", "binance-peg", "bridged-")):
            continue
        if STABIL_NAME.search(name) and (0.97 < preis < 1.03 or re.search(r"wrapped|staked|staking|bridged|peg", name, re.I)):
            continue
        erg.append((sym.upper() + "-USD", name))
        KRYPTO_PREIS[sym.upper() + "-USD"] = preis
    return erg


# ---------------------------------------------------------------- Yahoo
_pause = threading.Lock()
_naechster = [0.0]


def takt(abstand=0.12):
    """Dosiert die Anfragen: alle Threads zusammen hoechstens ein Aufruf je 'abstand' Sekunden."""
    with _pause:
        jetzt = time.time()
        warte = max(0.0, _naechster[0] - jetzt)
        _naechster[0] = max(jetzt, _naechster[0]) + abstand
    if warte:
        time.sleep(warte)


def bereinige(symbol, punkte):
    """Kappt unplausible Dochte (Datenfehler) auf Eroeffnung/Schluss. Liefert die Zahl bereinigter Kerzen.
    Normal: Tief < 0,6 * min(O,C) oder Hoch > 1,6 * max(O,C); Krypto grosszuegiger (0,2 / 5,0)."""
    krypto = symbol.endswith("-USD")
    unten, oben = (0.2, 5.0) if krypto else (0.6, 1.6)
    anzahl = 0
    for k in punkte:
        lo, hi = min(k[1], k[4]), max(k[1], k[4])
        if lo <= 0:
            continue
        geaendert = False
        if k[3] < unten * lo:
            k[3] = lo; geaendert = True
        if k[2] > oben * hi:
            k[2] = hi; geaendert = True
        anzahl += geaendert
    return anzahl


def vorhandene_bereinigen():
    """Einmal-Schritt: bereinigt die vorhandenen data/*.js ohne neues Herunterladen."""
    gesamt = 0
    for datei in sorted(os.listdir(DATA)):
        if not datei.endswith(".js") or datei == "index.js":
            continue
        pfad = os.path.join(DATA, datei)
        text = open(pfad, encoding="utf-8").read()
        kopf, rest = text.split("]=", 1)
        daten = json.loads(rest.rstrip().rstrip(";"))
        n = sum(bereinige(w["symbol"], w["punkte"]) for w in daten["werte"])
        if n:
            with open(pfad, "w", encoding="utf-8", newline="\n") as f:
                f.write(kopf + "]=")
                json.dump(daten, f, ensure_ascii=False, separators=(",", ":"))
                f.write(";\n")
        print(f"{datei}: {n} Kerzen bereinigt")
        gesamt += n
    print(f"Gesamt: {gesamt} Kerzen bereinigt")


def holen(symbol, stellen=4):
    """Liefert (punkte, yahoo_name) oder (None, grund)."""
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(symbol)}?range=10y&interval=1wk"
    anfrage = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    grund = "?"
    for versuch in range(4):
        takt()
        try:
            with urllib.request.urlopen(anfrage, timeout=25) as r:
                daten = json.load(r)
            ergebnis = daten["chart"]["result"][0]
            q = ergebnis["indicators"]["quote"][0]
            punkte = []
            for t, o, h, l, c in zip(ergebnis["timestamp"], q["open"], q["high"], q["low"], q["close"]):
                if None in (o, h, l, c):
                    continue
                punkte.append([t // 86400] + [float(f"{x:.{stellen}g}") for x in (o, h, l, c)])
            bereinige(symbol, punkte)
            meta = ergebnis.get("meta", {})
            name = meta.get("longName") or meta.get("shortName") or ""
            if len(punkte) < MIN_WOCHEN:
                return None, f"nur {len(punkte)} Wochen"
            if time.time() / 86400 - punkte[-1][0] > MAX_ALTER_TAGE:
                return None, "eingestellt (letzte Kerze alt)"
            return punkte, name
        except urllib.error.HTTPError as e:
            grund = f"HTTP {e.code}"
            if e.code == 404:
                return None, grund
            time.sleep(5 * (versuch + 1) if e.code == 429 else 1 + versuch)
        except Exception as e:  # noqa: BLE001
            grund = type(e).__name__
            time.sleep(1 + versuch)
    return None, grund


_binance_gesperrt = set()   # Hosts, die gesperrt sind (z. B. HTTP 451 aus GitHub Actions) oder dauernd ausfallen
_binance_fehler = {}


def _binance_host_meldet(host, ok):
    """Merkt sich Ausfaelle; nach 3 Ausfaellen in Folge gilt der Host fuer den ganzen Lauf als gesperrt."""
    _binance_fehler[host] = 0 if ok else _binance_fehler.get(host, 0) + 1
    if _binance_fehler[host] >= 3:
        _binance_gesperrt.add(host)


def binance(symbol, stellen=4):
    """Zweitquelle fuer Krypto: woechentliche Spot-Kerzen <COIN>USDT von Binance (kein Schluessel).
    Liefert (punkte, grund). Weicht der letzte Schluss um mehr als Faktor 2 vom CoinGecko-Kurs ab,
    gilt das Paar als anderer Coin gleichen Kuerzels und wird verworfen.
    Ein gesperrter oder ausgefallener Host wird nach 3 Fehlern in Folge fuer den Lauf uebersprungen,
    damit der Lauf nicht minutenlang auf Wiederholungen wartet."""
    basis = symbol[:-4]
    grund = "Binance gesperrt"
    for host in BINANCE_HOSTS:
        if host in _binance_gesperrt:
            continue
        url = f"https://{host}/api/v3/klines?symbol={urllib.parse.quote(basis)}USDT&interval=1w&limit=530"
        try:
            time.sleep(0.15)
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=15) as r:
                roh = json.load(r)
        except urllib.error.HTTPError as e:
            grund = f"Binance HTTP {e.code}"
            if e.code == 400:  # Host antwortet, das Paar gibt es nicht
                _binance_host_meldet(host, True)
                return None, grund
            _binance_host_meldet(host, False)
            continue
        except Exception as e:  # noqa: BLE001
            grund = "Binance " + type(e).__name__
            _binance_host_meldet(host, False)
            continue
        _binance_host_meldet(host, True)
        punkte = [[int(k[0]) // 86400000] + [float(f"{float(x):.{stellen}g}") for x in k[1:5]] for k in roh]
        bereinige(symbol, punkte)
        if len(punkte) < MIN_WOCHEN:
            return None, f"Binance nur {len(punkte)} Wochen"
        if time.time() / 86400 - punkte[-1][0] > MAX_ALTER_TAGE:
            return None, "Binance eingestellt"
        preis = KRYPTO_PREIS.get(symbol)
        if preis and not (0.5 < punkte[-1][4] / preis < 2.0):
            return None, f"Binance-Kurs {punkte[-1][4]} passt nicht zu CoinGecko {preis}"
        return punkte, "Binance"
    return None, grund

# Drittquelle fuer Krypto: Coins, bei denen Yahoo und Binance zusammen unter KRYPTO_ZIEL_WOCHEN (44 = 10 Monate) liefern.
# Alle Quellen sind schluessellos, liefern Tageskerzen und werden hier zu Wochenkerzen (Montag) zusammengefasst.
KRYPTO_ZIEL_WOCHEN = 44
_hl_namen = []   # None = noch nicht geladen; sonst Menge der Hyperliquid-Perp-Namen


def tage_zu_wochen(tage, stellen=4):
    """Fasst Tageskerzen [tag, o, h, l, c] zu Wochenkerzen mit Montag als Wochenbeginn (Tag-Nummer wie bei Yahoo)."""
    wochen = {}
    for t, o, h, l, c in sorted(tage):
        w = (t + 3) // 7 * 7 - 3
        if w not in wochen:
            wochen[w] = [w, o, h, l, c]
        else:
            k = wochen[w]
            k[2], k[3], k[4] = max(k[2], h), min(k[3], l), c
    return [[w] + [float(f"{x:.{stellen}g}") for x in k[1:]] for w, k in sorted(wochen.items())]


def _json_holen(host, url, daten=None):
    """Eine Anfrage mit Host-Sperre nach 3 Fehlern in Folge (wie bei Binance). None bei Fehler oder Sperre."""
    if host in _binance_gesperrt:
        return None
    try:
        time.sleep(0.2)
        kopf = {"User-Agent": "Mozilla/5.0", "Content-Type": "application/json"}
        with urllib.request.urlopen(urllib.request.Request(url, data=daten, headers=kopf), timeout=15) as r:
            erg = json.load(r)
        _binance_host_meldet(host, True)
        return erg
    except urllib.error.HTTPError as e:
        _binance_host_meldet(host, e.code in (400, 404))  # Paar unbekannt: Host lebt
    except Exception:  # noqa: BLE001
        _binance_host_meldet(host, False)
    return None


def _tage_hyperliquid(basis):
    global _hl_namen
    host = "api.hyperliquid.xyz"
    if not _hl_namen:
        meta = _json_holen(host, f"https://{host}/info", b'{"type":"meta"}')
        _hl_namen = [u["name"] for u in meta["universe"]] if meta else []
        if not _hl_namen:
            return None
    if basis not in _hl_namen:
        return None
    jetzt = int(time.time() * 1000)
    req = {"type": "candleSnapshot", "req": {"coin": basis, "interval": "1d", "startTime": jetzt - 1500 * 86400000, "endTime": jetzt}}
    roh = _json_holen(host, f"https://{host}/info", json.dumps(req).encode())
    return [[k["t"] // 86400000, float(k["o"]), float(k["h"]), float(k["l"]), float(k["c"])] for k in roh] if roh else None


def _tage_kucoin(basis):
    jetzt = int(time.time())
    roh = _json_holen("api.kucoin.com", f"https://api.kucoin.com/api/v1/market/candles?symbol={urllib.parse.quote(basis)}-USDT&type=1day&startAt={jetzt - 1500 * 86400}&endAt={jetzt}")
    if not roh or not roh.get("data"):
        return None
    return [[int(k[0]) // 86400, float(k[1]), float(k[3]), float(k[4]), float(k[2])] for k in roh["data"]]  # Reihenfolge O,C,H,L


def _tage_gate(basis):
    roh = _json_holen("api.gateio.ws", f"https://api.gateio.ws/api/v4/spot/candlesticks?currency_pair={urllib.parse.quote(basis)}_USDT&interval=1d&limit=1000")
    if not isinstance(roh, list):
        return None
    return [[int(k[0]) // 86400, float(k[5]), float(k[3]), float(k[4]), float(k[2])] for k in roh]  # t, Vol, C, H, L, O


def _tage_bybit(basis):
    roh = _json_holen("api.bybit.com", f"https://api.bybit.com/v5/market/kline?category=spot&symbol={urllib.parse.quote(basis)}USDT&interval=D&limit=1000")
    if not roh or not roh.get("result", {}).get("list"):
        return None
    return [[int(k[0]) // 86400000] + [float(x) for x in k[1:5]] for k in roh["result"]["list"]]


def _tage_okx(basis):
    tage, danach = [], ""
    for _ in range(4):  # 100 Kerzen je Seite
        roh = _json_holen("www.okx.com", f"https://www.okx.com/api/v5/market/history-candles?instId={urllib.parse.quote(basis)}-USDT&bar=1D&limit=100{danach}")
        if not roh or not roh.get("data"):
            break
        tage += [[int(k[0]) // 86400000] + [float(x) for x in k[1:5]] for k in roh["data"]]
        danach = "&after=" + roh["data"][-1][0]
    return tage or None


DRITTQUELLEN = [("Hyperliquid", _tage_hyperliquid), ("KuCoin", _tage_kucoin), ("Gate", _tage_gate),
                ("Bybit", _tage_bybit), ("OKX", _tage_okx)]


def drittquelle(symbol, stellen=4):
    """Liefert (punkte, quelle) der Quelle mit dem laengsten Verlauf; hoert auf, sobald eine KRYPTO_ZIEL_WOCHEN erreicht.
    Gleiche Pruefungen wie bei Binance: Kerzen bereinigt, letzte Kerze jung, Kurs binnen Faktor 2 zu CoinGecko."""
    basis = symbol[:-4]
    preis = KRYPTO_PREIS.get(symbol)
    beste, name = None, None
    for qname, fkt in DRITTQUELLEN:
        try:
            tage = fkt(basis)
        except Exception:  # noqa: BLE001
            tage = None
        if not tage:
            continue
        punkte = tage_zu_wochen([t for t in tage if min(t[1:]) > 0], stellen)
        bereinige(symbol, punkte)
        if len(punkte) < MIN_WOCHEN or time.time() / 86400 - punkte[-1][0] > MAX_ALTER_TAGE:
            continue
        if preis and not (0.5 < punkte[-1][4] / preis < 2.0):
            continue
        if beste is None or len(punkte) > len(beste):
            beste, name = punkte, qname
        if len(beste) >= KRYPTO_ZIEL_WOCHEN:
            break
    return (beste, name) if beste else (None, "Drittquelle ohne Treffer")


def passt_zu_coin(coin, yahoo):
    """Yahoo vergibt Kuerzel mehrfach; die Namen muessen sich zumindest beruehren."""
    y = norm(yahoo)
    teile = [norm(t) for t in re.split(r"\s+", coin) if len(norm(t)) >= 3]
    return bool(y) and (any(t in y for t in teile) or norm(coin) in y or y.replace("usd", "") in norm(coin))


# ---------------------------------------------------------------- Zusammenbau
def aktie_zusammenfuehren(kat, eintraege, namen, kategorien, schluessel):
    """Haengt Eintraege einer Aktienliste an; gleiche Symbole oder gleiche Firmennamen werden zusammengelegt."""
    for sym, name in eintraege:
        k = norm(re.sub(r"\(.*?\)", "", name))
        ziel = sym if sym in namen else schluessel.get(k)
        if ziel is None:
            ziel = sym
            namen[sym] = name
            schluessel[k] = sym
        if kat not in kategorien.setdefault(ziel, []):
            kategorien[ziel].append(kat)


def main():
    for strom in (sys.stdout, sys.stderr):
        strom.reconfigure(encoding="utf-8", errors="replace")  # Windows-Konsole kennt kein UTF-8 von Haus aus
    start = time.time()
    nur_kats = set(REIHENFOLGE)
    if "--nur" in sys.argv:
        slug = sys.argv[sys.argv.index("--nur") + 1]
        nur_kats = {k for k, v in SLUGS.items() if v == slug}
        if not nur_kats:
            print(f"Unbekannter Slug {slug}; erlaubt: {', '.join(SLUGS.values())}", file=sys.stderr)
            return 1
    namen, kategorien, schluessel = {}, {}, {}
    for kat, eintraege in KATEGORIEN.items():
        for sym, name in eintraege.items():
            namen.setdefault(sym, name)
            kategorien.setdefault(sym, []).append(kat)
            if kat in AKTIEN_KATEGORIEN:
                schluessel.setdefault(norm(re.sub(r"\(.*?\)", "", name)), sym)

    if "S&P 500" in nur_kats:
        aktie_zusammenfuehren("S&P 500", mit_fallback("sp500", sp500, 400), namen, kategorien, schluessel)
    if "Nasdaq 100" in nur_kats:
        aktie_zusammenfuehren("Nasdaq 100", mit_fallback("nasdaq100", nasdaq100, 80), namen, kategorien, schluessel)
    if "Dow Jones 30" in nur_kats:
        aktie_zusammenfuehren("Dow Jones 30", mit_fallback("dj30", dj30, 28), namen, kategorien, schluessel)

    krypto = mit_fallback("krypto", krypto_kandidaten, 150) if "Krypto" in nur_kats else []
    coinname = {}
    for sym, name in krypto:
        if sym not in namen:
            namen[sym] = name
            kategorien[sym] = ["Krypto"]
        elif "Krypto" not in kategorien[sym]:
            kategorien[sym].append("Krypto")
        coinname[sym] = name
    krypto_reihenfolge = list(dict.fromkeys(s for s, _ in krypto))  # ohne Doppelte, sonst zaehlt die Top-200-Grenze einen Coin zweimal

    paare = waehrungspaare() if "Währungspaare" in nur_kats else []
    for sym, name in paare:
        namen[sym] = name
        kategorien[sym] = ["Währungspaare"]
    waehr_reihenfolge = [s for s, _ in paare]
    waehr_set = set(waehr_reihenfolge)

    if nur_kats != set(REIHENFOLGE):
        for sym in list(namen):
            if not nur_kats & set(kategorien[sym]):
                del namen[sym]
    auftraege = list(namen)
    print(f"{len(auftraege)} Symbole werden geholt (max. {MAX_PARALLEL} gleichzeitig)", flush=True)

    def job(sym):
        return holen(sym, 5 if sym in waehr_set else 4)

    with ThreadPoolExecutor(max_workers=MAX_PARALLEL) as pool:
        reihen = list(pool.map(job, auftraege))

    ergebnis, fehlend = {}, {}
    for sym, (punkte, info) in zip(auftraege, reihen):
        if punkte and sym in coinname and kategorien[sym] == ["Krypto"] and not passt_zu_coin(coinname[sym], info):
            punkte, info = None, f"Kuerzel gehoert bei Yahoo zu '{info}'"
        if punkte:
            ergebnis[sym] = punkte
        else:
            fehlend[sym] = info

    # Zweitquelle Binance fuer Coins, die Yahoo nicht (richtig) kennt; nur bis die Top 200 voll sind
    quellen = {s: "Yahoo" for s in ergebnis}
    ersetzt, dritte = [], []
    if krypto_reihenfolge and "Krypto" in nur_kats:
        gefuellt = 0
        for sym in krypto_reihenfolge:
            if gefuellt >= 200:
                break
            punkte, info = (ergebnis[sym], "Yahoo") if sym in ergebnis else binance(sym)
            quelle = "Yahoo" if sym in ergebnis else "Binance"
            if not punkte or len(punkte) < KRYPTO_ZIEL_WOCHEN:
                p3, q3 = drittquelle(sym)
                if p3 and (not punkte or len(p3) > len(punkte)):
                    punkte, quelle, info = p3, q3, q3
                    dritte.append(f"{sym[:-4]} ({q3}, {len(p3)} W.)")
            if punkte:
                if sym not in ergebnis or quellen.get(sym) != quelle:
                    ergebnis[sym] = punkte
                    quellen[sym] = quelle
                    if quelle == "Binance":
                        ersetzt.append(sym)
                    fehlend.pop(sym, None)
            else:
                fehlend[sym] = fehlend.get(sym, "") + " / " + info
            if sym in ergebnis:
                gefuellt += 1
        print(f"Krypto-Zweitquelle Binance: {len(ersetzt)} Coins ergaenzt: " + ", ".join(s[:-4] for s in ersetzt), flush=True)
        print(f"Krypto-Drittquelle: {len(dritte)} Coins: " + ", ".join(dritte), flush=True)

    # Obergrenzen: Krypto 200 (nach Marktkapitalisierung), Waehrungen 100 (nach Wichtigkeit)
    def kappen(reihenfolge, kat, grenze):
        vorhanden = [s for s in reihenfolge if s in ergebnis and kat in kategorien[s]]
        for s in vorhanden[grenze:]:
            kategorien[s].remove(kat)
            if not kategorien[s]:
                del ergebnis[s]
    kappen(krypto_reihenfolge, "Krypto", 200)
    kappen(waehr_reihenfolge, "Währungspaare", WAEHRUNGS_ZIEL)

    werte = []
    for sym in auftraege:
        if sym in ergebnis:
            kats = sorted(kategorien[sym], key=lambda k: REIHENFOLGE.index(k) if k in REIHENFOLGE else 99)
            werte.append({"kategorien": kats, "symbol": sym, "name": namen[sym], "punkte": ergebnis[sym]})

    if nur_kats != set(REIHENFOLGE):
        werte = mit_vorhandenen_mischen(werte, nur_kats)

    # Schutz gegen stilles Schrumpfen
    alt = None if "--umbau" in sys.argv else bisherige_anzahl()  # --umbau: Kategorie wurde absichtlich verkleinert (einmalig)
    neu = {k: sum(1 for w in werte if k in w["kategorien"]) for k in REIHENFOLGE}
    if alt:
        probleme = []
        if len(werte) < MIN_ANTEIL * alt["gesamt"]:
            probleme.append(f"gesamt {len(werte)} statt bisher {alt['gesamt']}")
        for k, n_alt in alt["kategorien"].items():
            if n_alt >= 5 and neu.get(k, 0) < MIN_ANTEIL * n_alt:
                probleme.append(f"{k}: {neu.get(k, 0)} statt bisher {n_alt}")
        if probleme:
            print("ABBRUCH, zu wenige Werte, nichts geschrieben: " + "; ".join(probleme), file=sys.stderr)
            print(f"Fehlend ({len(fehlend)}): " + ", ".join(f"{s} [{g}]" for s, g in list(fehlend.items())[:60]), file=sys.stderr)
            return 2

    schreiben(werte, None if nur_kats == set(REIHENFOLGE) else nur_kats)
    dauer = time.time() - start
    print(f"{len(ergebnis)} von {len(auftraege)} Werten geholt in {dauer:.0f} s.")
    for k in REIHENFOLGE:
        print(f"  {k}: {neu[k]}")
    print(f"Fehlend ({len(fehlend)}): " + ", ".join(f"{s} [{g}]" for s, g in fehlend.items()))
    return 0


def mit_vorhandenen_mischen(neu, nur_kats):
    """Bei --nur: die Kategorien ausserhalb der Auswahl bleiben aus den vorhandenen data/*.js erhalten."""
    alt, bekannt = [], {w["symbol"]: w for w in neu}
    gesehen = set()
    for datei in sorted(os.listdir(DATA)):
        if not datei.endswith(".js") or datei == "index.js":
            continue
        text = open(os.path.join(DATA, datei), encoding="utf-8").read()
        for w in json.loads(text.split("]=", 1)[1].rstrip().rstrip(";"))["werte"]:
            if w["symbol"] in gesehen:
                continue
            gesehen.add(w["symbol"])
            rest = [ALTE_NAMEN.get(k, k) for k in w["kategorien"]]
            rest = [k for k in rest if k in REIHENFOLGE and k not in nur_kats]
            if not rest:
                continue
            if w["symbol"] in bekannt:
                bekannt[w["symbol"]]["kategorien"] = sorted(set(rest) | set(bekannt[w["symbol"]]["kategorien"]), key=REIHENFOLGE.index)
            else:
                w["kategorien"] = rest
                alt.append(w)
    gemischt = alt + neu
    pfad = os.path.join(DATA, "index.js")
    try:  # Reihenfolge des bisherigen Index beibehalten, damit andere Dateien unveraendert bleiben
        with open(pfad, encoding="utf-8") as f:
            reihe = {n["symbol"]: i for i, n in enumerate(json.loads(f.read().split("=", 1)[1].rstrip().rstrip(";"))["namen"])}
        gemischt.sort(key=lambda w: reihe.get(w["symbol"], 10 ** 9))
    except Exception:  # noqa: BLE001
        pass
    return gemischt


def bisherige_anzahl():
    pfad = os.path.join(DATA, "index.js")
    if not os.path.exists(pfad):
        return None
    try:
        with open(pfad, encoding="utf-8") as f:
            idx = json.loads(f.read().split("=", 1)[1].rstrip().rstrip(";"))
        kats = {ALTE_NAMEN.get(k["name"], k["name"]): k["anzahl"] for k in idx["kategorien"]}
        weg = sum(n for k, n in kats.items() if k not in REIHENFOLGE)  # entfernte Kategorie zaehlt nicht als Schwund
        return {"gesamt": len(idx["namen"]) - weg, "kategorien": {k: n for k, n in kats.items() if k in REIHENFOLGE}}
    except Exception:  # noqa: BLE001
        return None


def schreiben(werte, nur_kats=None):
    """Mit nur_kats (Schalter --nur) werden nur diese Kategoriedateien neu geschrieben und nichts geloescht."""
    os.makedirs(DATA, exist_ok=True)
    stand = time.strftime("%d.%m.%Y")
    kats = []
    geschrieben = set()
    for k in REIHENFOLGE:
        teil = [w for w in werte if k in w["kategorien"]]
        if not teil:
            continue
        slug = SLUGS[k]
        if nur_kats is not None and k not in nur_kats:
            kats.append({"name": k, "slug": slug, "anzahl": len(teil)})
            continue
        with open(os.path.join(DATA, slug + ".js"), "w", encoding="utf-8", newline="\n") as f:
            f.write('window.CHART_TEILE=window.CHART_TEILE||{};window.CHART_TEILE["%s"]=' % slug)
            json.dump({"name": k, "werte": teil}, f, ensure_ascii=False, separators=(",", ":"))
            f.write(";\n")
        kats.append({"name": k, "slug": slug, "anzahl": len(teil)})
        geschrieben.add(slug + ".js")
    index = {"stand": stand, "kategorien": kats,
             "namen": [{"name": w["name"], "symbol": w["symbol"], "kategorien": w["kategorien"]} for w in werte]}
    with open(os.path.join(DATA, "index.js"), "w", encoding="utf-8", newline="\n") as f:
        f.write("window.CHART_INDEX=")
        json.dump(index, f, ensure_ascii=False, separators=(",", ":"))
        f.write(";\n")
    for datei in os.listdir(DATA):
        if nur_kats is None and datei.endswith(".js") and datei != "index.js" and datei not in geschrieben:
            os.remove(os.path.join(DATA, datei))


if __name__ == "__main__":
    if "--bereinigen" in sys.argv:
        vorhandene_bereinigen()
        sys.exit(0)
    sys.exit(main())
