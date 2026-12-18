"""Elica: rozmerové výkresy rodiny výrobkov („techImages“) zo stránky rodiny na elica.com.
Model sa páruje len presne: celé označenie varianty zo stránky, kód PRF… alebo samotný názov rodiny."""
import html
import re
import unicodedata

ZNACKY = {"Elica": "www.elica.com"}
CITA_UDAJE = False  # z Elicy berieme len výkres
NENAJDENE = "model nie je medzi variantmi na elica.com"
MAPA = "https://www.elica.com/storage/sitemap/sitemap_www.elica.com_GB.xml"
_index = {}


def norm(s):
    s = unicodedata.normalize("NFKD", html.unescape(s)).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9+]", "", s.lower())


def varianty(stranka):
    """Označenia variantov z popisov obrázkov: veľkými písmenami pred slovom „thumb“."""
    for popis in re.findall(r'alt="([^"]+) thumb"', stranka):
        slova = html.unescape(popis).split()
        koniec = []
        for s in reversed(slova):
            if s != s.upper() or not re.search(r"[A-Z0-9]", s):
                break
            koniec.insert(0, s)
        if koniec:
            yield " ".join(koniec)


def index(stiahni):
    """norm(variant | PRF kód | názov rodiny) -> (adresa, výkresy)."""
    if not _index:
        mapa = (stiahni(MAPA) or b"").decode("utf-8", "ignore")
        for url in re.findall(r"<loc>(https://www\.elica\.com/GB-en/(?!service/)[^/<]+/[^/<]+/[^/<]+)</loc>", mapa):
            stranka = (stiahni(url) or b"").decode("utf-8", "ignore")
            tech = re.search(r"techImages&quot;:&quot;(.*?)&quot;,&quot;", stranka)
            vykresy = re.findall(r"ProductFamily\\\\?/([0-9a-f]{32}\.(?:jpg|png))", tech[1]) if tech else []
            if not vykresy:
                continue
            hodnota = (url, ["https://www.elica.com/storage/ProductFamily/" + v for v in dict.fromkeys(vykresy)])
            nazov = re.search(r"<title>([^,|<]+)", stranka)
            kluce = list(varianty(stranka)) + re.findall(r"PRF\d{7}[A-Z]?", stranka) + ([nazov[1]] if nazov else [])
            for k in kluce:
                _index.setdefault(norm(k), hodnota)
    return _index


def modely(znacka, stiahni):
    return []


def zaznam(znacka, model, kategoria, text, url):
    return None


def najdi(znacka, model, stiahni):
    idx = index(stiahni)
    kandidati = [model, *re.findall(r"PRF\d{7}[A-Z]?", model)]
    najdene = next((idx[norm(k)] for k in kandidati if norm(k) in idx), None)
    if not najdene:
        return None, NENAJDENE, [MAPA]
    url, adresy = najdene
    return url, model, [o for o in (stiahni(a) for a in adresy[:3]) if o]
