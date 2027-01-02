"""Vyhľadá nové modely, výkresy a chýbajúce údaje u výrobcu. Spúšťa sa len ručne.

python3 nastroje/aktualizuj.py --vyrobca Bosch --kategoria vsetky --uloha vsetko
"""
import argparse
import datetime
import hashlib
import io
import json
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

from PIL import Image

from evidencia import DATA, KOREN, citaj, slug, zapis, zosulad
from zostav import KATEGORIE, nacitaj, obsah_js

sys.path.insert(0, str(KOREN / "zdroje"))
import bsh  # noqa: E402
import electrolux  # noqa: E402
import hgr  # noqa: E402
import smeg  # noqa: E402
import teka  # noqa: E402
import elica  # noqa: E402
import liebherr  # noqa: E402
import lg  # noqa: E402
import mora  # noqa: E402
import whirlpool  # noqa: E402
import faber  # noqa: E402

VYROBCOVIA = {z: m for m in (bsh, electrolux, hgr, smeg, teka, elica, liebherr, lg, mora, whirlpool, faber) for z in m.ZNACKY}
DNES = datetime.date.today().isoformat()


def norm(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


def stiahni(url, cache=None):
    """Obsah adresy, alebo None pri 404. Po presmerovaní musí ostať na tej istej doméne."""
    f = cache and Path(cache) / slug(url)
    if f and f.is_file():
        return f.read_bytes()
    time.sleep(0.4)
    ziadost = urllib.request.Request(url, headers={"User-Agent": "technicka-kancelaria (github.com/ViktorKolsovsky/technicka-kancelaria)"})
    try:
        with urllib.request.urlopen(ziadost, timeout=60) as r:
            if urlparse(r.url).hostname != urlparse(url).hostname:
                return None
            obsah = r.read()
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise
    if f:
        f.write_bytes(obsah)
    return obsah


def je_vykres(obrazok):
    """Kresba je na bielom podklade, fotka nie."""
    maly = obrazok.convert("L").resize((64, 64))
    return maly.histogram()[235:] and sum(maly.histogram()[235:]) / 4096 > 0.55


def precitaj_list(pdf, je_strana_vykresov, ako_strana=False):
    """Text listu a výkresy zo strán, ktoré výrobca vyhradil rozmerovým výkresom."""
    with tempfile.TemporaryDirectory() as tmp:
        f = Path(tmp) / "list.pdf"
        f.write_bytes(pdf)
        text = subprocess.run(["pdftotext", f, "-"], capture_output=True, check=True).stdout.decode()
        vykresy = []
        strany = [(i, s) for i, s in enumerate(text.split("\f")[:-1], 1) if je_strana_vykresov(i, s)]
        if ako_strana and strany:
            # Viacjazyčný návod opakuje ten istý výkres v každom jazyku: stačí jedna strana, najradšej česká.
            # Medzi jazykmi vyhrá česká/slovenská strana, potom tá s najviac kótami v mm.
            strany = [max(strany, key=lambda x: (bool(re.search(r"ČESKY|SLOVENSKY", x[1])), x[1].count("mm"), len(re.findall(r"\d{2,4}", x[1]))))]
        for i, strana in strany:
            if ako_strana:
                # Výkres je kreslený priamo v PDF, nie ako obrázok.
                subprocess.run(["pdftoppm", "-r", "150", "-gray", "-png", "-f", str(i), "-l", str(i), f, f"{tmp}/s"], check=True)
                for o in Path(tmp).glob(f"s-*{i}.png"):
                    b = io.BytesIO()
                    Image.open(o).save(b, "WEBP", quality=88)
                    vykresy.append(b.getvalue())
                    o.unlink()
                continue
            subprocess.run(["pdfimages", "-all", "-p", "-f", str(i), "-l", str(i), f, f"{tmp}/o"], check=True, capture_output=True)
            for o in sorted(Path(tmp).glob(f"o-{i:03d}-*")):
                try:
                    im = Image.open(o)
                    im.load()
                except OSError:
                    continue
                # Malé a CMYK obrázky sú logá a čiarové kódy.
                if min(im.size) < 500 or im.mode == "CMYK" or not je_vykres(im):
                    continue
                b = io.BytesIO()
                im.convert("L").save(b, "WEBP", quality=88)
                if b.getvalue() not in vykresy:
                    vykresy.append(b.getvalue())
        return text, vykresy


def najdi_list(zdroj, znacka, model, cache):
    """(adresa, text, výkresy) overeného dokumentu, alebo (None, dôvod, skúšané adresy)."""
    if hasattr(zdroj, "najdi"):
        url, text, obrazky = zdroj.najdi(znacka, model, lambda u: stiahni(u, cache))
        if not url:
            return url, text, obrazky
        vykresy = []
        for o in obrazky:
            im = Image.open(io.BytesIO(o))
            if je_vykres(im):
                b = io.BytesIO()
                im.convert("L").save(b, "WEBP", quality=88)
                vykresy.append(b.getvalue())
        return url, text, vykresy
    adresy = list(zdroj.adresy_listov(znacka, model))
    dovod = getattr(zdroj, "NENAJDENE", "výrobca list na oficiálnej adrese nemá")
    for url in adresy:
        pdf = stiahni(url, cache)
        if not pdf or not pdf.startswith(b"%PDF"):
            continue
        text, vykresy = precitaj_list(pdf, zdroj.je_strana_vykresov, getattr(zdroj, "VYKRES_JE_STRANA", False))
        if re.search(rf"(?<![A-Z0-9]){re.escape(model)}(?![A-Z0-9])", text, re.I):  # Neff píše označenie malými
            return url, text, vykresy
        dovod = "list neobsahuje presné označenie modelu"
    return None, dovod, adresy


def uloz_vykresy(dokumenty, kategoria, znacka, model, url, vykresy, stav="overene"):
    """Uloží nové výkresy. Rovnaký obrázok sa druhýkrát neukladá, len sa priradí k modelu."""
    podla_obsahu = {z["sha256"]: z for z in dokumenty if z["subor"].startswith("drawings/najdene/")}
    nove = 0
    for n, b in enumerate(vykresy, 1):
        h = hashlib.sha256(b).hexdigest()
        z = podla_obsahu.get(h)
        if not z:
            # Obsadené meno (aj starý vyradený obrázok) sa nikdy neprepíše, vezme sa ďalšie voľné.
            obsadene = {d["subor"] for d in dokumenty}
            k = n
            while (cesta := f"drawings/najdene/{slug(znacka + ' ' + model)}-{k}.webp") in obsadene or (KOREN / cesta).exists():
                k += 1
            (KOREN / cesta).parent.mkdir(exist_ok=True)
            (KOREN / cesta).write_bytes(b)
            z = {"subor": cesta, "druh": "vykres", "stav": stav, "zdroj": url, "pridane": DNES, "sha256": h, "modely": []}
            dokumenty.append(z)
            podla_obsahu[h] = z
            nove += 1
        if not any((m["kategoria"], m["model"]) == (kategoria, model) for m in z["modely"]):
            z["modely"].append({"kategoria": kategoria, "znacka": znacka, "model": model, "poradie": n, "zdroj": url})
    return nove


def dopln(stary, novy):
    """Doplní len prázdne polia. Vráti (počet doplnených, rozpory); existujúce hodnoty nemení."""
    doplnene, rozpory = 0, []
    cele = ("tags", "f", "rows") if stary.get("has") is False else ()
    for pole, hodnota in novy.items():
        if hodnota in (None, [], {}) or pole in ("brand", "model", "verify", "status", "note", "sourceLabel", "hobType", "dims"):
            continue
        ma = stary.get(pole)
        if ma in (None, "") or pole in cele or (pole == "has" and ma is False):
            stary[pole] = hodnota
            doplnene += pole not in ("has", "source", "tags", "f", "avail", "stav", "typ")
        elif pole not in ("source", "tags", "f", "rows", "variants", "volt", "niche", "ductDiameter", "duct", "stav") and ma != hodnota:
            rozpory.append({"pole": pole, "v_databaze": ma, "vyrobca": hodnota})
    return doplnene, rozpory


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--vyrobca", default="vsetci", choices=["vsetci", *VYROBCOVIA])
    a.add_argument("--kategoria", default="vsetky", choices=["vsetky", *KATEGORIE])
    a.add_argument("--uloha", default="vsetko", choices=["vsetko", "modely", "vykresy", "udaje"])
    a.add_argument("--limit", type=int, default=0, help="najviac toľko modelov, 0 = bez limitu")
    a.add_argument("--znova", action="store_true", help="skontrolovať aj už skontrolované modely")
    a.add_argument("--cache", help="priečinok na stiahnuté súbory")
    a = a.parse_args()
    chce = lambda u: a.uloha in ("vsetko", u)
    v_kategorii = lambda k: a.kategoria in ("vsetky", k)

    dokumenty, chybajuce = zosulad()
    data, kandidati, skontrolovane = nacitaj(), citaj("kandidati.json"), citaj("skontrolovane.json") or {}
    hladane = {(z["kategoria"], z["znacka"], z["model"]): z["hladane"] for z in chybajuce}
    report = {"kedy": datetime.datetime.now().isoformat(timespec="minutes"), "vyrobca": a.vyrobca, "kategoria": a.kategoria,
              "uloha": a.uloha, "nove_modely": 0, "modely_s_novym_vykresom": 0, "ulozene_vykresy": 0, "doplnene_parametre": 0,
              "na_schvalenie": 0, "nenajdene": 0, "skontrolovane": 0, "chyby": []}

    def kandidat(z):
        if z not in kandidati:
            kandidati.append(z)
            report["na_schvalenie"] += 1

    praca = []  # (značka, model na adresu, kategória, existujúci záznam)
    for znacka in VYROBCOVIA if a.vyrobca == "vsetci" else [a.vyrobca]:
        zdroj = VYROBCOVIA[znacka]
        if getattr(zdroj, "chyba", lambda: None)():
            report["chyby"].append(zdroj.chyba())
            continue
        cita = getattr(zdroj, "CITA_UDAJE", True)
        zname = set()
        for k in KATEGORIE:
            for d in data[k]:
                if d["brand"].upper() != znacka.upper():
                    continue
                zname |= {norm(x) for x in [d["model"], *d["model"].split(" / ")]}
                bez_vykresu = (k, d["brand"], d["model"]) in hladane
                zlozeny = " / " in d["model"]  # záznam pre viac modelov: hľadáme len výkres podľa prvého
                if v_kategorii(k) and ((chce("udaje") and cita and not zlozeny) or (chce("vykresy") and bez_vykresu)):
                    praca.append((znacka, d["model"].split(" / ")[0].replace(" ", ""), k, d))
        if chce("modely"):
            for model, k, _ in zdroj.modely(znacka, lambda u: stiahni(u, a.cache)):
                if v_kategorii(k) and norm(model) not in zname:
                    zname.add(norm(model))
                    praca.append((znacka, model, k, None))
    if not a.znova:
        praca = [p for p in praca if f"{p[0]} {p[1]}" not in skontrolovane]
    if a.limit:
        praca = praca[:a.limit]

    for i, (znacka, model, k, d) in enumerate(praca, 1):
        zdroj = VYROBCOVIA[znacka]
        report["skontrolovane"] += 1
        try:
            url, text, vykresy = najdi_list(zdroj, znacka, model, a.cache)
        except (OSError, subprocess.CalledProcessError, KeyError, ValueError) as e:
            report["chyby"].append(f"{znacka} {model}: {e}")
            continue
        kluc = d and (k, d["brand"], d["model"])
        if not url:
            report["nenajdene"] += 1
            if kluc in hladane:
                hladane[kluc].append({"kedy": DNES, "kde": vykresy, "dotaz": model, "dovod": text})
            elif not d:
                kandidat({"typ": "novy-model", "znacka": znacka, "model": model, "kategoria": k, "dovod": text})
            skontrolovane[f"{znacka} {model}"] = {"kedy": DNES, "zdroj": None}
            continue
        skontrolovane[f"{znacka} {model}"] = {"kedy": DNES, "zdroj": url}
        precitane = zdroj.zaznam(znacka, model, k, text, url) if "/cs-CZ/" in url or "/Documents/specsheet/" not in url else None  # rozmery čítame len z českých listov
        if d is None:
            if not precitane:
                kandidat({"typ": "novy-model", "znacka": znacka, "model": model, "kategoria": k, "zdroj": url,
                          "dovod": "z listu sa nedali jednoznačne prečítať rozmery alebo typ"})
                continue
            k, d = precitane
            data[k].append(d)
            report["nove_modely"] += 1
            bez_vykresu = True
        else:
            bez_vykresu = kluc in hladane
            if chce("udaje") and precitane and precitane[0] == k and " / " not in d["model"]:
                n, rozpory = dopln(d, precitane[1])
                report["doplnene_parametre"] += n
                if rozpory:
                    kandidat({"typ": "rozpor", "kategoria": k, "znacka": znacka, "model": d["model"], "zdroj": url, "hodnoty": rozpory})
        if bez_vykresu and (chce("vykresy") or chce("modely")):
            if vykresy:
                report["modely_s_novym_vykresom"] += 1
                report["ulozene_vykresy"] += uloz_vykresy(dokumenty, k, d["brand"], d["model"], url, vykresy)
            else:
                hladane.setdefault((k, d["brand"], d["model"]), []).append(
                    {"kedy": DNES, "kde": [url], "dotaz": model, "dovod": "list nemá rozmerový výkres"})
        if i % 50 == 0:
            print(f"{i}/{len(praca)}", flush=True)

    for k in KATEGORIE:
        zapis(f"{k}.json", data[k])
    zapis("dokumenty.json", dokumenty)
    zapis("kandidati.json", kandidati)
    zapis("skontrolovane.json", skontrolovane)
    chybajuce = zosulad()[1]
    # Nové modely bez výkresu pribudli až teraz, ich hľadanie treba dopísať.
    zapis("chybajuce.json", [{**z, "hladane": hladane.get((z["kategoria"], z["znacka"], z["model"]), [])} for z in chybajuce])
    report["bez_vykresu_spolu"] = len(chybajuce)
    (DATA / "data.js").write_text(obsah_js(), encoding="utf-8")
    (DATA / "reporty").mkdir(exist_ok=True)
    zapis(f"reporty/{report['kedy'].replace(':', '')}.json", report)
    print(json.dumps(report, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
