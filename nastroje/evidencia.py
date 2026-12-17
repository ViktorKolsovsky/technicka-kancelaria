"""Zosúladí data/dokumenty.json a data/chybajuce.json so súbormi v drawings/ a manualy/.
Nič nevyhľadáva ani nemaže. Spustenie: python3 nastroje/evidencia.py"""
import datetime
import hashlib
import json
import re
from zostav import DATA, nacitaj

KOREN = DATA.parent
PRIPONY = {".webp", ".png", ".jpg", ".pdf"}


def slug(t):
    """Rovnaké pravidlo ako slug() v index.html."""
    return re.sub(r"[^a-z0-9]+", "-", str(t).lower()).strip("-")


def citaj(meno):
    f = DATA / meno
    return json.loads(f.read_text(encoding="utf-8")) if f.is_file() else []


def zapis(meno, obsah):
    (DATA / meno).write_text(json.dumps(obsah, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def nazvy(kategoria, model):
    """Názvy súborov modelu. Len digestory majú viac modelov v jednom zázname (A / B)."""
    casti = model.split("/") if kategoria == "digestore" else []
    return {slug(x) for x in [model, *casti] if slug(x)}


def subory():
    return sorted(p for d in ("drawings", "manualy") for p in (KOREN / d).rglob("*") if p.suffix in PRIPONY)


def modely_suboru(data):
    """Cesta súboru -> modely, ku ktorým patrí."""
    podla_nazvu, vysledok = {}, {}
    for k, zaznamy in data.items():
        for d in zaznamy:
            m = {"kategoria": k, "znacka": d["brand"], "model": d["model"]}
            for n in nazvy(k, d["model"]):
                podla_nazvu.setdefault(n, []).append(m)
            for pole in ("drawingImage", "source"):
                # source býva aj celá adresa stránky, zaujíma nás len cesta v repozitári
                cesta = re.search(r"(?:^|/technicka-kancelaria/)((?:drawings|manualy)/.+)", d.get(pole) or "")
                if cesta:
                    vysledok.setdefault(cesta[1], []).append(m)
    for p in subory():
        cesta = p.relative_to(KOREN).as_posix()
        if p.parent.name == "drawings":
            zaklad, _, cislo = p.stem.rpartition("-")
            if p.stem not in podla_nazvu and cislo.isdigit():
                vysledok[cesta] = [{**m, "poradie": int(cislo)} for m in podla_nazvu.get(zaklad, [])]
            else:
                vysledok[cesta] = podla_nazvu.get(p.stem, [])
    return vysledok


def zosulad():
    data = nacitaj()
    patri = modely_suboru(data)
    stare = {z["subor"]: z for z in citaj("dokumenty.json")}
    dokumenty = []
    for p in subory():
        cesta = p.relative_to(KOREN).as_posix()
        odtlacok = hashlib.sha256(p.read_bytes()).hexdigest()
        z = stare.pop(cesta, None)
        if not z or z["sha256"] != odtlacok:
            z = {"subor": cesta, "druh": "neurcene", "stav": "na-kontrolu", "zdroj": None,
                 "pridane": datetime.date.today().isoformat(), "sha256": odtlacok}
        # Nájdené dokumenty majú modely určené pri overení, ostatné podľa názvu súboru.
        modely = z.get("modely", []) if cesta.startswith("drawings/najdene/") else patri.get(cesta, [])
        dokumenty.append({**z, "modely": modely})
    # Záznam o zmiznutom súbore ostáva, aby na stratu upozornila kontrola.py.
    zapis("dokumenty.json", dokumenty + list(stare.values()))

    druhy = {}
    for z in dokumenty:
        for m in z["modely"]:
            druhy.setdefault((m["kategoria"], m["znacka"], m["model"]), set()).add(z["druh"])
    hladane = {(z["kategoria"], z["znacka"], z["model"]): z["hladane"] for z in citaj("chybajuce.json")}
    chybajuce = []
    for k, zaznamy in data.items():
        for d in zaznamy:
            kluc = (k, d["brand"], d["model"])
            ma = druhy.get(kluc, set())
            if "vykres" not in ma:
                chybajuce.append({"kategoria": k, "znacka": d["brand"], "model": d["model"],
                                  "ine": sorted(ma), "hladane": hladane.get(kluc, [])})
    zapis("chybajuce.json", chybajuce)
    return dokumenty, chybajuce


if __name__ == "__main__":
    dok, chyb = zosulad()
    print(f"{len(dok)} súborov, {len(chyb)} modelov bez výkresu")
    for z in dok:
        if not z["modely"]:
            print("Súbor nepatrí k žiadnemu modelu:", z["subor"])
