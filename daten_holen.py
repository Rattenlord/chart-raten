"""Holt Wochenkerzen (10 Jahre) von Yahoo Finance und schreibt data.js fuer das Spiel.

Aufruf: python daten_holen.py
Kein Schluessel noetig. Ein Wert, der nicht kommt, wird uebersprungen.
"""
import json
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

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
    "US-Aktien": {
        "AAPL": "Apple", "MSFT": "Microsoft", "NVDA": "Nvidia", "AMZN": "Amazon",
        "GOOGL": "Alphabet (Google)", "META": "Meta (Facebook)", "TSLA": "Tesla",
        "BRK-B": "Berkshire Hathaway", "JPM": "JPMorgan Chase", "V": "Visa",
        "MA": "Mastercard", "KO": "Coca-Cola", "PEP": "PepsiCo", "MCD": "McDonald's",
        "DIS": "Disney", "NKE": "Nike", "INTC": "Intel", "AMD": "AMD", "NFLX": "Netflix",
        "WMT": "Walmart", "XOM": "ExxonMobil", "PFE": "Pfizer", "JNJ": "Johnson & Johnson",
        "BA": "Boeing", "IBM": "IBM", "ORCL": "Oracle", "CSCO": "Cisco", "GS": "Goldman Sachs",
        "PYPL": "PayPal", "UBER": "Uber", "SBUX": "Starbucks", "GME": "GameStop",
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
    },
    "Edelmetalle": {
        "GC=F": "Gold", "SI=F": "Silber", "PL=F": "Platin", "PA=F": "Palladium",
    },
    "Rohstoffe": {
        "CL=F": "Rohöl WTI", "BZ=F": "Rohöl Brent", "NG=F": "Erdgas", "HG=F": "Kupfer",
        "ZW=F": "Weizen", "ZC=F": "Mais", "ZS=F": "Sojabohnen", "KC=F": "Kaffee",
        "CC=F": "Kakao", "SB=F": "Zucker", "CT=F": "Baumwolle", "OJ=F": "Orangensaft",
        "LE=F": "Lebendrind", "ALI=F": "Aluminium",
    },
    "Krypto": {
        "BTC-USD": "Bitcoin", "ETH-USD": "Ethereum", "SOL-USD": "Solana", "XRP-USD": "XRP",
        "DOGE-USD": "Dogecoin", "ADA-USD": "Cardano", "BNB-USD": "BNB", "LTC-USD": "Litecoin",
    },
}


def holen(symbol):
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(symbol)}?range=10y&interval=1wk"
    anfrage = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    for versuch in range(3):
        try:
            daten = json.load(urllib.request.urlopen(anfrage, timeout=20))
            ergebnis = daten["chart"]["result"][0]
            zeiten = ergebnis["timestamp"]
            q = ergebnis["indicators"]["quote"][0]
            punkte = []
            for t, o, h, l, c in zip(zeiten, q["open"], q["high"], q["low"], q["close"]):
                if None in (o, h, l, c):
                    continue
                punkte.append([t // 86400] + [float(f"{x:.4g}") for x in (o, h, l, c)])
            return punkte if len(punkte) >= 30 else None
        except Exception:
            time.sleep(1 + versuch)
    return None


def main():
    import urllib.parse  # noqa: F401
    # Ein Wert kann in mehreren Kategorien stehen (SAP: DAX, Euro Stoxx 50, Tech)
    namen, kategorien = {}, {}
    for kat, eintraege in KATEGORIEN.items():
        for sym, name in eintraege.items():
            namen.setdefault(sym, name)
            kategorien.setdefault(sym, []).append(kat)
    auftraege = list(namen)
    with ThreadPoolExecutor(max_workers=8) as pool:
        reihen = list(pool.map(holen, auftraege))
    werte, fehlend = [], []
    for sym, punkte in zip(auftraege, reihen):
        if punkte:
            werte.append({"kategorien": kategorien[sym], "symbol": sym, "name": namen[sym], "punkte": punkte})
        else:
            fehlend.append(sym)
    with open("data.js", "w", encoding="utf-8", newline="\n") as f:
        f.write("window.CHART_DATEN = ")
        json.dump({"stand": time.strftime("%d.%m.%Y"), "werte": werte}, f, ensure_ascii=False, separators=(",", ":"))
        f.write(";\n")
    print(f"{len(werte)} von {len(auftraege)} Werten geholt. Fehlend: {', '.join(fehlend) or 'keine'}")


if __name__ == "__main__":
    import urllib.parse
    main()
