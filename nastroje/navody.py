"""Doplní chýbajúce výkresy zo strán návodov na manua.ls (neoficiálny zdroj). Strana s výkresom sa
hľadá podľa textu strany (veľa kót, málo slov), uloží sa obrázok celej strany so stavom „navod-web“.
Výsledky sa ukladajú priebežne, prerušený beh sa dá spustiť znova (stiahnuté súbory sú v cache).

python3 nastroje/navody.py --cache /tmp/cache [--limit 20] [--znacka GORENJE]
"""
import argparse
import hashlib
import html
import json
import io
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

from PIL import Image

from aktualizuj import stiahni, uloz_vykresy
from evidencia import zapis, zosulad
from zostav import DATA, obsah_js

SITEMAPY = [f"https://www.manua.ls/sitemaps/www.manua.ls/sitemap-{n}.xml" for n in range(16)]


def norm(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


def index_navodov(xml, znacky=None):
    """(značka v adrese, norm(časť adresy modelu)) -> adresy návodov; len pre zadané značky (inak by index mal milióny kľúčov)."""
    idx = {}
    for znacka, model in re.findall(r"<loc>https://www\.manua\.ls/([a-z0-9-]+)/([a-z0-9-]+)/manual</loc>", xml):
        if znacky is not None and znacka not in znacky:
            continue
        casti = model.split("-")
        for i in range(len(casti)):
            for j in range(i + 1, min(len(casti), i + 8) + 1):
                idx.setdefault((znacka, "".join(casti[i:j])), []).append(f"https://www.manua.ls/{znacka}/{model}/manual")
    return idx


def text_strany(fragment):
    return html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", fragment))).strip()


# Obsah, adresy, telefóny a obálky majú tiež veľa čísel (strany, PSČ), ale nie sú výkres.
NIE_VYKRES = re.compile(r"www\.|@|\btel\b|\bfax\b|contents|obsah|inhalt|sommaire|indice|spis treści|\bpage\b|\bstrana\b|"
                        r"instruction manual|user manual|návod k|installation tips|ENGLISH|DEUTSCH|ČESKY|POLSKI|"
                        r"kwh|energ|vsebina|sadržaj|съдържание|menu|menü|gewicht|waga|peso|pizza|popcorn|"
                        r"brenner|burner|bruciatore|injector|tryska|watt|\bW\b", re.I)


def skore(text):
    """Strana s rozmerovým výkresom: aspoň 4 rôzne kóty s 3–4 číslicami (čísla krokov a skrutky majú 1–2)
    a málo súvislého textu. 0 = nie je."""
    koty = set(re.findall(r"(?<![\d.,])\d{3,4}(?![\d.,]\d)", text))
    slova = len(re.findall(r"[^\W\d_]{4,}", text))
    if len(koty) < 4 or slova > 40 or NIE_VYKRES.search(text):
        return 0
    if len(koty) < 6 and not re.search(r"\bmm\b|\bmin\b|\bmax\b", text.lower()):
        return 0
    return 3 * len(koty) + 5 * text.lower().count("mm") + 10 * bool(re.search(r"\bmin\b", text.lower())) - slova


OCR_CACHE = {}  # sha1 obrázka -> výsledok; ukladá sa do cache priečinka, aby sa pri opakovanom behu OCR neopakovalo


def koty_ocr(obsah):
    k = hashlib.sha1(obsah).hexdigest()
    if k not in OCR_CACHE:
        OCR_CACHE[k] = _koty_ocr(obsah)
    return OCR_CACHE[k]


def _koty_ocr(obsah):
    """Počet rôznych kót (3–4 číslice) prečítaných cez OCR z obrázka strany; pre výkresy s kótami v obrázku.
    Strana, na ktorej OCR prečíta veľa slov, je text uložený ako obrázok, nie výkres: vráti 0."""
    with tempfile.NamedTemporaryFile(suffix=".png") as f:
        Image.open(io.BytesIO(obsah)).convert("L").resize((1200, 1702)).save(f.name)
        t = subprocess.run(["tesseract", f.name, "-", "--psm", "11"], capture_output=True, text=True, timeout=60).stdout
    if len(re.findall(r"[^\W\d_]{4,}", t)) > 25 or NIE_VYKRES.search(t):
        return 0
    return len(set(re.findall(r"(?<![\d.,])\d{3,4}(?![\d.,]\d)", t)))


def je_kresba(obsah):
    im = Image.open(io.BytesIO(obsah)).convert("L").resize((256, 256))
    h = im.histogram()
    return sum(h[230:]) / 65536 > 0.6 and sum(h[:128]) > 300


def najdi(idx, znacka, model, st):
    for variant in [x.strip() for x in model.split(" / ") if x.strip()]:
        if len(norm(variant)) < 5:
            continue
        for url in idx.get((re.sub(r"\s+", "-", znacka.lower()), norm(variant)), [])[:2]:
            stranka = (st(url) or b"").decode("utf-8", "replace")
            nazov = re.search(r"<title[^>]*>([^<]*)", stranka)
            vzor = r"[\s-]*".join(map(re.escape, re.sub(r"\s+", "", variant.upper())))
            if not nazov or not re.search(rf"(?<![A-Z0-9]){vzor}(?![A-Z0-9])", nazov.group(1).upper()):
                continue
            cesta = re.search(r'/viewer/(\d+/\d+)/1/bg1\.', stranka)
            pocet = re.search(r"(\d+) pages\)", nazov.group(1))
            if not cesta or not pocet:
                continue
            strany = range(1, min(int(pocet.group(1)), 200) + 1)
            with ThreadPoolExecutor(4) as pool:  # 4 súbežné malé požiadavky na strany jedného návodu
                texty = pool.map(lambda p: st(f"https://www.manua.ls/viewer/{cesta.group(1)}/{p}/page-{p}.page"), strany)
                texty = [text_strany((frag or b"").decode("utf-8", "replace")) for frag in texty]
            body = [(s, p) for p, t in zip(strany, texty) if (s := skore(t))]
            if not body:
                # Kóty sú často súčasťou obrázka: strany takmer bez textu prečítame cez OCR (najviac 40).
                obrazove = [p for p, t in zip(strany, texty) if len(re.findall(r"[^\W\d_]{4,}", t)) <= 12][:40]
                for p in obrazove:
                    o = st(f"https://www.manua.ls/viewer/{cesta.group(1)}/{p}/large.webp")
                    if o and je_kresba(o) and (k := koty_ocr(o)) >= 4:
                        body.append((3 * k, p))
            vykresy = []
            body.sort(reverse=True)
            for s, p in [b for b in body if b[0] >= 0.7 * body[0][0]][:6] if body else []:
                o = st(f"https://www.manua.ls/viewer/{cesta.group(1)}/{p}/large.webp")
                if o and je_kresba(o):
                    b = io.BytesIO()
                    Image.open(io.BytesIO(o)).convert("L").save(b, "WEBP", quality=88)
                    if b.getvalue() not in vykresy:
                        vykresy.append(b.getvalue())
                if len(vykresy) == 2:
                    break
            if vykresy:
                return f"{url}?p={body[0][1]}", vykresy
    return None, None


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--cache", required=True)
    a.add_argument("--limit", type=int, default=0)
    a.add_argument("--znacka", default="")
    a = a.parse_args()
    st = lambda u: stiahni(u, a.cache)
    ocr_subor = Path(a.cache) / "ocr.json"
    OCR_CACHE.update(json.loads(ocr_subor.read_text()) if ocr_subor.is_file() else {})
    dokumenty, chybajuce = zosulad()
    znacky = {re.sub(r"\s+", "-", z["znacka"].lower()) for z in chybajuce if z["znacka"]}
    idx = {}
    for u in SITEMAPY:
        for k, v in index_navodov((st(u) or b"").decode("utf-8", "replace"), znacky).items():
            idx.setdefault(k, []).extend(v)
    praca = [z for z in chybajuce if z["znacka"] and (not a.znacka or z["znacka"].upper() == a.znacka.upper())
             and any((re.sub(r"\s+", "-", z["znacka"].lower()), norm(v)) in idx for v in z["model"].split(" / "))]
    if a.limit:
        praca = praca[:a.limit]
    nove = 0
    for i, z in enumerate(praca, 1):
        try:
            url, vykresy = najdi(idx, z["znacka"], z["model"], st)
        except (OSError, ValueError) as e:
            print(f"chyba {z['znacka']} {z['model']}: {e}", file=sys.stderr)
            continue
        if url:
            nove += 1
            uloz_vykresy(dokumenty, z["kategoria"], z["znacka"], z["model"], url, vykresy, stav="navod-web")
        if i % 5 == 0 or i == len(praca):
            zapis("dokumenty.json", dokumenty)  # priebežne, aby sa prerušením nič nestratilo
            ocr_subor.write_text(json.dumps(OCR_CACHE))
            print(f"{i}/{len(praca)}, s výkresom {nove}", flush=True)
    hladane = {(z["kategoria"], z["znacka"], z["model"]): z["hladane"] for z in chybajuce}
    zapis("chybajuce.json", [{**z, "hladane": hladane.get((z["kategoria"], z["znacka"], z["model"]), [])} for z in zosulad()[1]])
    (DATA / "data.js").write_text(obsah_js(), encoding="utf-8")
    print(f"hotovo: skontrolovaných {len(praca)}, s novým výkresom {nove}")


if __name__ == "__main__":
    main()
