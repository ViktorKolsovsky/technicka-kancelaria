"""Mora: oficiálna stránka výrobku na mora.cz (adresu nájdeme v sitemape).
Galéria výrobku (/data/foto/<model>/b_*) obsahuje okrem fotiek aj montážny výkres."""
import io
import json
import re

from PIL import Image

ZNACKY = {"Mora": "www.mora.cz"}
CITA_UDAJE = False  # berieme len výkres, rozmery v databáze nemeníme
NENAJDENE = "výrobca nemá stránku výrobku pre tento model"
SITEMAPA = "https://www.mora.cz/sitemap.xml"


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def modely(znacka, stiahni):
    return []


def zaznam(znacka, model, kategoria, text, url):
    return None


def adresa(model, xml):
    """Stránka, ktorej adresa končí presne označením modelu (napr. …/varna-deska-vdis-642-ff/)."""
    m = re.sub(r"[^a-z0-9]", "", model.lower())
    for loc in re.findall(r"<loc>(https://www\.mora\.cz/[^/<]+/)</loc>", xml):
        casti = loc.rstrip("/").rsplit("/", 1)[1].split("-")
        if any("".join(casti[i:]) == m for i in range(len(casti))):
            return loc
    return None


def galeria(html):
    """Veľké obrázky galérie výrobku (predpona b_), bez parametra ?t=."""
    return list(dict.fromkeys(re.findall(r"/data/foto/[^/\"']+/b_[^\"'?]+\.(?:webp|jpg|png)", html)))


def je_kresba(obsah):
    """Čiarová kresba: aspoň 85 % takmer bielych bodov; fotka bieleho spotrebiča má veľa sivých odtieňov.
    Bočná fotka varnej dosky je tiež biela, ale jej obsah je len tenký vodorovný pás."""
    im = Image.open(io.BytesIO(obsah)).convert("L").resize((256, 256))
    h = im.histogram()
    obal = im.point(lambda v: 255 if v < 230 else 0).getbbox()
    return bool(obal) and sum(h[245:]) / 65536 > 0.85 and sum(h[:128]) > 100 and (obal[3] - obal[1]) > 0.25 * (obal[2] - obal[0])


def najdi(znacka, model, stiahni):
    url = adresa(model, (stiahni(SITEMAPA) or b"").decode("utf-8", "replace"))
    if not url:
        return None, NENAJDENE, [SITEMAPA]
    html = (stiahni(url) or b"").decode("utf-8", "replace")
    nazov = re.search(r"<title[^>]*>([^<]*)", html)
    vzor = r"\s*".join(map(re.escape, model.upper()))  # model prichádza bez medzier, v názve ich má
    if not nazov or not re.search(rf"(?<![A-Z0-9]){vzor}(?![A-Z0-9])", nazov.group(1).upper()):
        return None, "stránka neobsahuje presné označenie modelu", [url]
    # Ten istý obrázok býva v galérii vo formáte webp aj jpg.
    obrazky = [o for o in (stiahni("https://www.mora.cz" + c) for c in galeria(html) if not c.endswith(".jpg")) if o and je_kresba(o)]
    return url, json.dumps({"nazov": nazov.group(1)}, ensure_ascii=False), obrazky
