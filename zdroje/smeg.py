"""Smeg: oficiálny technický list výrobku (pi-exchange.smeg.it). Rozmerový výkres je v liste
obrázok s priehľadným pozadím (smask), fotky výrobku a príslušenstva ho nemajú."""
import io
import re
import subprocess
import tempfile
from pathlib import Path

from PIL import Image

ZNACKY = {"Smeg": "pi-exchange.smeg.it"}
CITA_UDAJE = False  # z listu berieme len výkres, rozmery v databáze nemeníme
NENAJDENE = "výrobca nemá technický list pre tento model"


def modely(znacka, stiahni):
    return []


def zaznam(znacka, model, kategoria, text, url):
    return None


def vykresy_z_pdf(pdf):
    """Obrázky so smask aspoň 300 px, zložené na biele pozadie."""
    with tempfile.TemporaryDirectory() as t:
        p = Path(t, "list.pdf")
        p.write_bytes(pdf)
        zoznam = subprocess.run(["pdfimages", "-list", p], capture_output=True, text=True, check=True).stdout.splitlines()[2:]
        riadky = [r.split() for r in zoznam]
        subprocess.run(["pdfimages", "-png", p, Path(t, "x")], check=True)
        vysledok = []
        for a, b in zip(riadky, riadky[1:]):
            if a[2] == "image" and b[2] == "smask" and int(a[3]) >= 300 and int(a[4]) >= 300:
                obr = Image.open(Path(t, f"x-{int(a[1]):03d}.png")).convert("RGB")
                maska = Image.open(Path(t, f"x-{int(b[1]):03d}.png")).convert("L").resize(obr.size)
                biele = Image.new("RGB", obr.size, "white")
                biele.paste(obr, mask=maska)
                buf = io.BytesIO()
                biele.save(buf, "PNG")
                vysledok.append(buf.getvalue())
        return vysledok


def najdi(znacka, model, stiahni):
    url = f"https://pi-exchange.smeg.it/catalog/{model}/cs-CZ"
    pdf = stiahni(url)
    if not pdf or not pdf.startswith(b"%PDF"):
        return None, NENAJDENE, [url]
    with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
        f.write(pdf)
        f.flush()
        text = subprocess.run(["pdftotext", f.name, "-"], capture_output=True, text=True).stdout
    if not re.search(rf"(?<![A-Z0-9]){re.escape(model)}(?![A-Z0-9])", text):
        return None, "list neobsahuje presné označenie modelu", [url]
    return url, text, vykresy_z_pdf(pdf)
