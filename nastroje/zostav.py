"""Zloží data/data.js zo súborov data/<kategória>.json. Spustenie: python3 nastroje/zostav.py"""
import json
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
KATEGORIE = ["digestore", "varne-desky-odsavac", "lednice", "varne-desky", "trouby",
             "mikrovlnky", "mycky", "pracky", "kavovary", "vinoteky"]


def nacitaj():
    return {k: json.loads((DATA / f"{k}.json").read_text(encoding="utf-8")) for k in KATEGORIE}


def obsah_js():
    data = json.dumps(nacitaj(), ensure_ascii=False, separators=(",", ":"))
    return "// Vytvára nastroje/zostav.py, neupravovať ručne.\nwindow.TZK_DATA=" + data + ";\n"


if __name__ == "__main__":
    (DATA / "data.js").write_text(obsah_js(), encoding="utf-8")
    print("data/data.js je aktuálny")
