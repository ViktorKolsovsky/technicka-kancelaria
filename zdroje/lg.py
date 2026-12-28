"""LG: oficiálna stránka výrobku na lg.com/cz (adresu nájdeme v sitemape).
Stránka má v parametroch obrázok s rozmermi výrobku (…_Dimension_D.jpg).
Dokumenty na stiahnutie (lgecs.downloadFile.ldwf) zakazuje robots.txt, preto ich neberieme."""
import json
import re

ZNACKY = {"LG": "www.lg.com"}
CITA_UDAJE = False  # berieme len obrázok, rozmery v databáze nemeníme
NENAJDENE = "výrobca nemá stránku výrobku pre tento model"
SITEMAPA = "https://www.lg.com/cz/sitemap.xml"


def norm(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


def modely(znacka, stiahni):
    return []


def zaznam(znacka, model, kategoria, text, url):
    return None


def adresa(model, xml):
    """Stránka, ktorej posledná časť adresy je presne tento model."""
    for loc in re.findall(r"<loc>(https://www\.lg\.com/cz/[^<]+/)</loc>", xml):
        if norm(loc.rstrip("/").rsplit("/", 1)[1]) == norm(model):
            return loc
    return None


def vykresy(html, model):
    """Obrázky z parametrov s presne týmto modelom v názve súboru; mobilnú verziu (-m, _M) len ak inej niet."""
    m = re.escape(model.lower())
    vsetky = list(dict.fromkeys(c for c in re.findall(r"/content/dam/channel/wcms/cz/images/spec/[A-Za-z0-9_.-]+\.jpg", html)
                                if re.search(rf"(?<![a-z0-9]){m}(?![a-z0-9])", c.rsplit("/", 1)[1].lower())))
    desktop = [c for c in vsetky if not re.search(r"[-_]m\.jpg$", c, re.I)]
    return desktop or vsetky


def najdi(znacka, model, stiahni):
    url = adresa(model, (stiahni(SITEMAPA) or b"").decode("utf-8", "replace"))
    if not url:
        return None, NENAJDENE, [SITEMAPA]
    html = (stiahni(url) or b"").decode("utf-8", "replace")
    nazov = re.search(r"<title[^>]*>([^<]*)", html)
    if not nazov or not re.search(rf"(?<![A-Z0-9]){re.escape(model.upper())}(?![A-Z0-9])", html.upper()):
        return None, "stránka neobsahuje presné označenie modelu", [url]
    obrazky = [o for o in (stiahni("https://www.lg.com" + c) for c in vykresy(html, model)) if o]
    return url, json.dumps({"nazov": nazov.group(1)}, ensure_ascii=False), obrazky
