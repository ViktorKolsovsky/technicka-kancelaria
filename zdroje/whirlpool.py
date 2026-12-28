"""Whirlpool: oficiálna stránka výrobku na whirlpool.cz (adresu nájdeme v sitemape).
Stránka odkazuje na „Produktový list“ (PDF), v ktorom je rozmerový výkres ako obrázok."""
import io
import json
import re
import subprocess
import tempfile
from pathlib import Path

from PIL import Image

ZNACKY = {"Whirlpool": "www.whirlpool.cz"}
CITA_UDAJE = False  # berieme len výkres, rozmery v databáze nemeníme
NENAJDENE = "výrobca nemá stránku výrobku pre tento model"
SITEMAPA = "https://www.whirlpool.cz/wp-sitemaps/sitemap.xml"


def norm(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


def modely(znacka, stiahni):
    return []


def zaznam(znacka, model, kategoria, text, url):
    return None


def adresa(model, xml):
    """Stránka …/w/<popis>-<model>/<12NC>, ktorej koniec popisu je presne tento model."""
    for loc in re.findall(r"<loc>(https://www\.whirlpool\.cz/w/[^<]+)</loc>", xml):
        casti = loc.rstrip("/").rsplit("/", 2)[1].split("-")
        if any("".join(casti[i:]) == norm(model) for i in range(len(casti))):
            return loc
    return None


def je_kresba(im):
    """Čiarová kresba: aspoň 85 % takmer bielych bodov a obsah nie je len tenký pás."""
    im = im.convert("L").resize((256, 256))
    h = im.histogram()
    obal = im.point(lambda v: 255 if v < 230 else 0).getbbox()
    return bool(obal) and sum(h[245:]) / 65536 > 0.85 and sum(h[:128]) > 100 and (obal[3] - obal[1]) > 0.25 * (obal[2] - obal[0])


def vykresy_z_pdf(pdf):
    with tempfile.TemporaryDirectory() as t:
        Path(t, "l.pdf").write_bytes(pdf)
        subprocess.run(["pdfimages", "-png", Path(t, "l.pdf"), Path(t, "x")], check=True, capture_output=True)
        vysledok = []
        for f in sorted(Path(t).glob("x-*.png")):
            im = Image.open(f)
            if im.mode != "L" and min(im.size) >= 500 and je_kresba(im):  # L sú masky
                b = io.BytesIO()
                im.convert("RGB").save(b, "PNG")
                vysledok.append(b.getvalue())
        return vysledok


def najdi(znacka, model, stiahni):
    url = adresa(model, (stiahni(SITEMAPA) or b"").decode("utf-8", "replace"))
    if not url:
        return None, NENAJDENE, [SITEMAPA]
    html = (stiahni(url) or b"").decode("utf-8", "replace")
    nazov = re.search(r"<title[^>]*>([^<]*)", html)
    vzor = r"\s*".join(map(re.escape, model.upper()))  # model prichádza bez medzier, v názve ich má
    if not nazov or not re.search(rf"(?<![A-Z0-9]){vzor}(?![A-Z0-9])", nazov.group(1).upper()):
        return None, "stránka neobsahuje presné označenie modelu", [url]
    listy = list(dict.fromkeys(re.findall(r"https://digitalassets-cdn\.thron\.com/[^\"'\s<>]+/pdf/Produktov-list\.pdf", html)))
    obrazky = []
    for u in listy:
        pdf = stiahni(u)
        if pdf and pdf.startswith(b"%PDF"):
            obrazky += vykresy_z_pdf(pdf)
    return url, json.dumps({"nazov": nazov.group(1), "listy": listy}, ensure_ascii=False), obrazky
