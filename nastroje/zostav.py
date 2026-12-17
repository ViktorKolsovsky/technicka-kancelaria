"""Zloží data/data.js zo súborov data/<kategória>.json. Spustenie: python3 nastroje/zostav.py"""
import json
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
KATEGORIE = ["digestore", "varne-desky-odsavac", "lednice", "varne-desky", "trouby",
             "mikrovlnky", "mycky", "pracky", "kavovary", "vinoteky"]


def nacitaj():
    return {k: json.loads((DATA / f"{k}.json").read_text(encoding="utf-8")) for k in KATEGORIE}


def obrazky():
    """kategória -> model -> obrázky v poradí, v akom sa majú ukázať."""
    vysledok = {k: {} for k in KATEGORIE}
    f = DATA / "dokumenty.json"
    for z in json.loads(f.read_text(encoding="utf-8")) if f.is_file() else []:
        if z["druh"] in ("chybny", "navod"):
            continue
        for m in z["modely"]:
            najdeny = z["subor"].startswith("drawings/najdene/")
            vysledok[m["kategoria"]].setdefault(m["model"], []).append((najdeny, m.get("poradie", 1), z["subor"]))
    return {k: {m: [x[2] for x in sorted(v)] for m, v in modely.items()} for k, modely in vysledok.items()}


def obsah_js():
    js = lambda x: json.dumps(x, ensure_ascii=False, separators=(",", ":"))
    return ("// Vytvára nastroje/zostav.py, neupravovať ručne.\nwindow.TZK_DATA=" + js(nacitaj())
            + ";\nwindow.TZK_OBRAZKY=" + js(obrazky()) + ";\n")


if __name__ == "__main__":
    (DATA / "data.js").write_text(obsah_js(), encoding="utf-8")
    print("data/data.js je aktuálny")
