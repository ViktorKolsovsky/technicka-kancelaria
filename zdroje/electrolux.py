"""AEG a Electrolux: návody výrobcu nájde Exa, montážny výkres je na úvodnej strane návodu.

Weby aeg.cz a electrolux.cz automatom nie sú dostupné, preto sa nové modely zatiaľ neobjavujú.
"""
import json
import os
import re
import urllib.request

ZNACKY = {"AEG": {}, "Electrolux": {}}
DOMENY = ["api.electrolux-medialibrary.com", "electrolux.bynder.com"]
CITA_UDAJE = False
VYKRES_JE_STRANA = True
NENAJDENE = "Exa nenašla oficiálny návod výrobcu s týmto modelom"


def chyba():
    if not os.environ.get("EXA_API_KEY") and not os.environ.get("EXA_ADRESY"):
        return "AEG a Electrolux potrebujú EXA_API_KEY v GitHub Secrets"


def modely(znacka, stiahni):
    return []


def adresy_listov(znacka, model):
    # Adresy vyhľadané vopred (napr. cez Exa v chate): {"MODEL": [url, ...]}
    if os.environ.get("EXA_ADRESY"):
        with open(os.environ["EXA_ADRESY"]) as f:
            return [u for u in json.load(f).get(model, []) if u.split("/")[2] in DOMENY]
    ziadost = urllib.request.Request(
        "https://api.exa.ai/search",
        data=json.dumps({"query": f"{znacka} {model} user manual", "numResults": 10, "includeDomains": DOMENY}).encode(),
        headers={"x-api-key": os.environ["EXA_API_KEY"], "Content-Type": "application/json"})
    with urllib.request.urlopen(ziadost, timeout=60) as r:
        vysledky = json.load(r)["results"]
    # Dokument s modelom v názve skúsi ako prvý, presnú zhodu aj tak overí aktualizuj.py.
    vysledky.sort(key=lambda x: model not in (x.get("title") or ""))
    return [x["url"] for x in vysledky if x["url"].split("/")[2] in DOMENY]


def je_strana_vykresov(cislo, text):
    """Montážna strana je medzi prvými stranami, má nadpis inštalácie a veľa kót."""
    cisla = len(re.findall(r"(?<![\w.])\d{2,4}(?![\w.])", text))
    return cislo <= 4 and bool(re.search(r"INSTAL|INŠTAL|MONTAGE", text)) and cisla >= 10


def zaznam(*_):
    return None
