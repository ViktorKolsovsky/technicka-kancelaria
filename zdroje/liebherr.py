"""Liebherr: oficiálna stránka výrobku na liebherr.com (adresu nájdeme v sitemape).
Stránka má v sekcii Ke stažení samostatný obrázok typu „dimensional_drawing“ (Rozměrový výkres)."""
import json
import re

ZNACKY = {"Liebherr": "www.liebherr.com"}
CITA_UDAJE = False  # berieme len výkres, rozmery v databáze nemeníme
NENAJDENE = "výrobca nemá stránku výrobku pre tento model"
SITEMAPY = ["https://www.liebherr.com/sitemap-cs-cz.xml", "https://www.liebherr.com/sitemap-de-de.xml"]


def norm(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


def modely(znacka, stiahni):
    return []


def zaznam(znacka, model, kategoria, text, url):
    return None


def adresa(model, sitemapy):
    """Stránka výrobku s presne tým istým označením (koniec adresy je číslo stránky, nie model)."""
    for xml in sitemapy:
        for loc in re.findall(r"<loc>(https://www\.liebherr\.com/[a-z]{2}-[a-z]{2}/p/[^<]+)</loc>", xml):
            if norm(re.sub(r"-\d+$", "", loc.rsplit("/", 1)[1])) == norm(model):
                return loc
    return None


def vykresy(html):
    """Adresy originálov všetkých rozmerových výkresov na stránke."""
    return re.findall(r'"assetType":"dimensional_drawing"(?:(?!"assetType").)*?"url":"(https://assets-cdn\.liebherr\.com/versions/[0-9a-f-]+/)web/"', html)


def najdi(znacka, model, stiahni):
    sitemapy = [(stiahni(u) or b"").decode("utf-8", "replace") for u in SITEMAPY]
    url = adresa(model, sitemapy)
    if not url:
        return None, NENAJDENE, SITEMAPY
    html = (stiahni(url) or b"").decode("utf-8", "replace")
    nazov = re.search(r"<title[^>]*>([^<]*)", html)
    if not nazov or norm(model) not in norm(nazov.group(1)):
        return None, "stránka neobsahuje presné označenie modelu", [url]
    # "original" je EPS, "web" je JPG s 1200 px
    obrazky = [o for o in (stiahni(u + "web/") for u in dict.fromkeys(vykresy(html))) if o]
    return url, json.dumps({"nazov": nazov.group(1)}, ensure_ascii=False), obrazky
