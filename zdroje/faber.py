"""Faber: oficiálny katalóg faberspa.com (Shopify, products.json).
Technický výkres je obrázok produktu, ktorého súbor začína „TE“ (TE001_<kód>…); PP/AP/PD sú fotky."""
import json
import re

ZNACKY = {"Faber": "www.faberspa.com"}
CITA_UDAJE = False  # berieme len výkres, rozmery v databáze nemeníme
NENAJDENE = "model nie je v katalógu výrobcu"
PREDPONY = r"^(HOOD|HOB EXTRACTOR|HOB INDUCTION|HOB)\s+"
_katalog = []


def norm(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


def modely(znacka, stiahni):
    return []


def zaznam(znacka, model, kategoria, text, url):
    return None


def katalog(stiahni):
    if not _katalog:
        strana = 1
        while True:
            obsah = stiahni(f"https://www.faberspa.com/en/products.json?limit=250&page={strana}")
            davka = json.loads(obsah)["products"] if obsah else []
            _katalog.extend(davka)
            if len(davka) < 250:
                break
            strana += 1
    return _katalog


def produkt(model, produkty):
    """Produkt, ktorého názov bez druhu (HOOD, HOB …) je presne tento model."""
    return next((p for p in produkty if norm(re.sub(PREDPONY, "", p["title"].strip())) == norm(model)), None)


def vykresy(p):
    return [i["src"] for i in p["images"] if re.match(r"TE\d{3}_", i["src"].split("?")[0].rsplit("/", 1)[-1])]


def najdi(znacka, model, stiahni):
    p = produkt(model, katalog(stiahni))
    if not p:
        return None, NENAJDENE, ["https://www.faberspa.com/en/products.json"]
    url = f"https://www.faberspa.com/en/products/{p['handle']}"
    obrazky = [o for o in (stiahni(u) for u in vykresy(p)) if o]
    return url, json.dumps({"nazov": p["title"]}, ensure_ascii=False), obrazky
