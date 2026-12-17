"""Kontrola integrity databázy. Nič nemení. Pri chybe skončí s kódom 1. Spustenie: python3 nastroje/kontrola.py"""
import hashlib
import re
import sys
from evidencia import citaj, subory
from zostav import DATA, KATEGORIE, nacitaj, obsah_js

KOREN = DATA.parent
# Najmenej toľko záznamov a obrázkov musí ostať po migrácii 17. 12. 2026.
MIN_ZAZNAMOV = dict(zip(KATEGORIE, [421, 127, 280, 499, 496, 186, 396, 34, 60, 49]))
MIN_OBRAZKOV = 1256
KLUC = re.compile(r"fc-[0-9a-f]{32}|gh[pousr]_\w{30,}|github_pat_\w{30,}")

DRUHY = {"vykres", "pripojenie", "montaz", "navod", "text", "foto", "chybny", "neurcene"}
# Na stránke majú byť len technické údaje.
NEZIADUCE = re.compile(r"katal[oó]g|let[áa]k|cen[ní]í?k|möbelix|\d ?(Kč|EUR)\b", re.I)


def chyby():
    data = nacitaj()
    for k in KATEGORIE:
        if len(data[k]) < MIN_ZAZNAMOV[k]:
            yield f"{k}: {len(data[k])} záznamov, má byť aspoň {MIN_ZAZNAMOV[k]}"
        for i, d in enumerate(data[k]):
            if not d.get("model") or "brand" not in d:
                yield f"{k}[{i}]: chýba model alebo pole brand"
            if NEZIADUCE.search(str([d.get("note"), d.get("rows"), d.get("conn")])):
                yield f"{k}[{i}] {d.get('model')}: poznámka o cenníku, katalógu, letáku alebo cene"
            obrazok = d.get("drawingImage")
            if obrazok and not (KOREN / obrazok).is_file():
                yield f"{k}[{i}] {d.get('model')}: chýba súbor {obrazok}"
    n = len(list((KOREN / "drawings").glob("*.webp")))
    if n < MIN_OBRAZKOV:
        yield f"drawings: {n} obrázkov, má byť aspoň {MIN_OBRAZKOV}"
    evidovane = {z["subor"]: z for z in citaj("dokumenty.json")}
    existuju = {p.relative_to(KOREN).as_posix(): p for p in subory()}
    for cesta in sorted(evidovane.keys() ^ existuju.keys()):
        yield f"{cesta}: " + ("súbor zmizol" if cesta in evidovane else "chýba v evidencii, spustite nastroje/evidencia.py")
    for cesta in evidovane.keys() & existuju.keys():
        z = evidovane[cesta]
        if z["sha256"] != hashlib.sha256(existuju[cesta].read_bytes()).hexdigest():
            yield f"{cesta}: obsah nesedí s evidenciou, spustite nastroje/evidencia.py"
        if z["druh"] not in DRUHY:
            yield f"{cesta}: neznámy druh {z['druh']}"
    if (DATA / "data.js").read_text(encoding="utf-8") != obsah_js():
        yield "data/data.js nie je aktuálny, spustite nastroje/zostav.py"
    for f in [KOREN / "index.html", *DATA.rglob("*.js*")]:
        if KLUC.search(f.read_text(encoding="utf-8")):
            yield f"{f.name}: obsahuje API kľúč"


if __name__ == "__main__":
    zoznam = list(chyby())
    print("\n".join(zoznam) or "Databáza je v poriadku")
    sys.exit(bool(zoznam))
