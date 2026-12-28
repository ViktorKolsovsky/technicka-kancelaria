"""Doplní chýbajúce výkresy z galérie výrobku v e-shopoch Datart (CZ) a Nay (SK, rovnaký systém). Spúšťa sa len ručne
alebo mesačnou úlohou. Výkresy sa uložia so stavom „predajca“ a s odkazom na stránku e-shopu.

python3 nastroje/predajci.py --cache /tmp/cache [--limit 20] [--znacka GORENJE]
"""
import argparse
import io
import re
import sys

from PIL import Image

from aktualizuj import DNES, stiahni, uloz_vykresy
from evidencia import citaj, zapis, zosulad
from zostav import DATA, obsah_js

SITEMAPY = [f"https://{d}/sitemap/sitemap-products-{n}.xml" for d in ("www.datart.cz", "www.nay.sk") for n in (1, 2)]


def norm(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


def index_adries(xml):
    """norm(súvislý úsek častí adresy) -> adresy; model musí v adrese tvoriť celé časti."""
    idx = {}
    for u in re.findall(r"<loc>(https://www\.(?:datart\.cz|nay\.sk)/[^<]+)</loc>", xml):
        casti = u.rstrip("/").rsplit("/", 1)[-1].removesuffix(".html").lower().split("-")
        for i in range(len(casti)):
            for j in range(i + 1, min(len(casti), i + 8) + 1):
                idx.setdefault("".join(casti[i:j]), []).append(u)
    return idx


def sedi_nazov(nazov, znacka, model):
    """Názov stránky obsahuje značku a presne tento model (medzery v modeli môžu chýbať alebo pribudnúť)."""
    vzor = r"\s*".join(map(re.escape, re.sub(r"\s+", "", model.upper())))
    return znacka.lower() in nazov.lower() and bool(re.search(rf"(?<![A-Z0-9]){vzor}(?![A-Z0-9])", nazov.upper()))


def galeria(html):
    """Obrázky len z galérie tohto výrobku (blok product-gallery-slider), nie z odporúčaní."""
    i = html.find('class="product-gallery-slider')
    blok = html[i:html.find("</div>\n</div>", i)] if i >= 0 else ""
    return list(dict.fromkeys(re.findall(r'data-src="(https://image\.(?:datart\.cz|nay\.sk)/foto/[^"]+\.jpg)"', blok)))


def je_vykres(obsah):
    """Čiarová kresba: takmer celá biela, s tmavými čiarami, nie tenký pás, a takmer bez farby
    (energetický štítok a fotky farbu majú)."""
    im = Image.open(io.BytesIO(obsah)).convert("RGB").resize((256, 256))
    sive = im.convert("L")
    h = sive.histogram()
    obal = sive.point(lambda v: 255 if v < 230 else 0).getbbox()
    farebne = sum(1 for r, g, b in im.getdata() if max(r, g, b) - min(r, g, b) > 60)
    return (bool(obal) and sum(h[245:]) / 65536 > 0.85 and sum(h[:128]) > 100
            and (obal[3] - obal[1]) > 0.25 * (obal[2] - obal[0]) and farebne / 65536 < 0.02)


def najdi(idx, znacka, model, stiahni_):
    """(adresa, výkresy) alebo (None, dôvod)."""
    for variant in [x.strip() for x in model.split(" / ") if x.strip()]:
        for url in idx.get(norm(variant), [])[:4]:
            html = (stiahni_(url) or b"").decode("utf-8", "replace")
            nazov = re.search(r"<title[^>]*>([^<]*)", html)
            if not nazov or not sedi_nazov(nazov.group(1), znacka, variant):
                continue
            vykresy = []
            for u in galeria(html):
                o = stiahni_(u)
                if o and je_vykres(o):
                    b = io.BytesIO()
                    Image.open(io.BytesIO(o)).convert("L").save(b, "WEBP", quality=88)
                    vykresy.append(b.getvalue())
            return (url, vykresy) if vykresy else (None, f"galéria na {url} nemá výkres")
    return None, "e-shop model nemá"


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--cache", required=True)
    a.add_argument("--limit", type=int, default=0)
    a.add_argument("--znacka", default="")
    a = a.parse_args()
    st = lambda u: stiahni(u, a.cache)
    idx = index_adries("".join((st(u) or b"").decode("utf-8", "replace") for u in SITEMAPY))
    dokumenty, chybajuce = zosulad()
    praca = [z for z in chybajuce if z["znacka"] and (not a.znacka or z["znacka"].upper() == a.znacka.upper())]
    praca = [z for z in praca if any(norm(v) in idx for v in z["model"].split(" / "))]
    if a.limit:
        praca = praca[:a.limit]
    s_vykresom = 0
    for i, z in enumerate(praca, 1):
        try:
            url, vysledok = najdi(idx, z["znacka"], z["model"], st)
        except (OSError, ValueError) as e:
            print(f"chyba {z['znacka']} {z['model']}: {e}", file=sys.stderr)
            continue
        if url:
            s_vykresom += 1
            uloz_vykresy(dokumenty, z["kategoria"], z["znacka"], z["model"], url, vysledok, stav="predajca")
        if i % 25 == 0:
            print(f"{i}/{len(praca)}, s výkresom {s_vykresom}", flush=True)
    zapis("dokumenty.json", dokumenty)
    hladane = {(z["kategoria"], z["znacka"], z["model"]): z["hladane"] for z in chybajuce}
    zapis("chybajuce.json", [{**z, "hladane": hladane.get((z["kategoria"], z["znacka"], z["model"]), [])} for z in zosulad()[1]])
    (DATA / "data.js").write_text(obsah_js(), encoding="utf-8")
    print(f"hotovo {DNES}: skontrolovaných {len(praca)}, s novým výkresom {s_vykresom}")


if __name__ == "__main__":
    main()
