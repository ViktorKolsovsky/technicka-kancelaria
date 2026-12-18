"""Teka: zoznam výrobkov zo sitemap teka.com, rozmerový výkres je na stránke výrobku obrázok „…Drawing…“.
Model sa páruje len presne: podľa kódu výrobku v zátvorke alebo podľa celého označenia."""
import html
import re

ZNACKY = {"Teka": "www.teka.com"}
CITA_UDAJE = False  # z Teky berieme len výkres
NENAJDENE = "model nie je v zozname výrobkov Teka"
_katalog = {}


def norm(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


def katalog(stiahni):
    """norm(označenie) aj kód výrobku -> adresa stránky."""
    if not _katalog:
        for n in ("", "2"):
            xml = (stiahni(f"https://www.teka.com/global/product-sitemap{n}.xml") or b"").decode("utf-8", "ignore")
            for url, oznacenie, kod in re.findall(r"<loc>(https://www\.teka\.com/global/product/([a-z0-9-]+)_(\d+)/)</loc>", xml):
                _katalog.setdefault(kod, url)
                _katalog.setdefault(norm(oznacenie), url)
    return _katalog


def modely(znacka, stiahni):
    return []


def zaznam(znacka, model, kategoria, text, url):
    return None


def najdi(znacka, model, stiahni):
    kod = re.search(r"\((\d{6,})\)", model)
    url = katalog(stiahni).get(kod[1] if kod else norm(model))
    if not url:
        return None, NENAJDENE, ["https://www.teka.com/global/product-sitemap.xml"]
    stranka = (stiahni(url) or b"").decode("utf-8", "ignore")
    nadpis = re.search(r"<h2>([^<]+)", stranka)
    zaklad = re.sub(r"\s*\(\d+\)$", "", model)
    if not nadpis or norm(html.unescape(nadpis[1])) != norm(zaklad):
        return None, "stránka výrobku nemá presne toto označenie", [url]
    obrazky = {}  # ten istý súbor býva na dvoch CDN, stačí raz
    for u in re.findall(r"https://[a-z0-9.-]+/CMP\d+/\d+/[^\"' ]*Drawing[^\"' ]*\.(?:jpg|png)", stranka, re.I):
        obrazky.setdefault(u.rsplit("/", 1)[-1], u)
    return url, stranka, [o for o in (stiahni(u) for u in list(obrazky.values())[:2]) if o]
