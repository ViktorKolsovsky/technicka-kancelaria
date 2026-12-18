"""Candy, Hoover a Haier (skupina Haier Europe): katalóg z products.json, údaje zo stránky produktu,
technický výkres je obrázok produktu s písmenom „n“ v názve súboru."""
import html
import json
import re

ZNACKY = {"Candy": "www.candy-home.com", "Hoover": "www.hoover-home.com", "Haier": "www.haier-europe.com"}
NENAJDENE = "model nie je v katalógu výrobcu alebo nemá technický výkres"
_katalog = {}


def norm(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


def katalog(znacka, stiahni):
    """norm(model) -> produkt; model je predposledná časť názvu „Typ - Rad - MODEL - kód“."""
    if znacka not in _katalog:
        produkty, strana = {}, 1
        while True:
            obsah = stiahni(f"https://{ZNACKY[znacka]}/cs_CZ/products.json?limit=250&page={strana}")
            davka = json.loads(obsah)["products"] if obsah else []
            for p in davka:
                casti = p["title"].split(" - ")
                if len(casti) >= 3:
                    produkty.setdefault(norm(casti[-2]), {**p, "model": casti[-2].strip()})
            if len(davka) < 250:
                break
            strana += 1
        _katalog[znacka] = produkty
    return _katalog[znacka]


def kategoria(p):
    """Len vstavané kuchynské spotrebiče, ktoré výrobca označuje BI."""
    if "BI" not in p["tags"]:
        return None
    return next((k for vzor, k in [("Trouba|Trouby", "trouby"), ("Varná", "varne-desky"), ("Mikrovln", "mikrovlnky"),
                                   ("Myčk", "mycky"), ("Odsavač|Digesto", "digestore"),
                                   ("Chladni|Mrazák|chladnička", "lednice")] if re.search(vzor, p["product_type"])), None)


def adresa(znacka, p):
    return f"https://{ZNACKY[znacka]}/cs_CZ/products/{p['handle']}"


def modely(znacka, stiahni):
    for p in katalog(znacka, stiahni).values():
        k = kategoria(p)
        if k:
            yield p["model"], k, adresa(znacka, p)


def text_stranky(obsah):
    s = re.sub(r"<script.*?</script>|<style.*?</style>", "", obsah.decode("utf-8", "ignore"), flags=re.S)
    return re.sub(r"\s*\|[\s|]*", "|", html.unescape(re.sub(r"<[^>]+>", "|", s)))


def najdi(znacka, model, stiahni):
    """(adresa, text, obrázky výkresov) pre presne zhodný model, inak (None, dôvod, kde sa hľadalo)."""
    p = katalog(znacka, stiahni).get(norm(model))
    kde = [f"https://{ZNACKY[znacka]}/cs_CZ/products.json"]
    if not p:
        return None, "model nie je v katalógu výrobcu", kde
    url = adresa(znacka, p)
    obrazky = [stiahni(i["src"]) for i in p["images"] if re.search(r"_\d{2,3}_n_", i["src"].split("?")[0].rsplit("/", 1)[-1])]
    text = f"{p['title']}\nTAGY: {' '.join(p['tags'])}\nTYP: {p['product_type']}\n" + text_stranky(stiahni(url) or b"")
    return url, text, [o for o in obrazky if o]


def _hodnota(t, *popisy):
    for popis in popisy:
        m = re.search(r"\|" + re.escape(popis) + r"\|([^|]*)", t)
        if m:
            return m[1].strip()


def _mm(s):
    m = re.fullmatch(r"(\d+(?:[.,]\d+)?)", s or "")
    return round(float(m[1].replace(",", "."))) if m else None


def zaznam(znacka, model, kategoria_, text, url):
    """Záznam v tvare kategórie, alebo None, keď údaje nie sú jednoznačné."""
    nazov, t = text.split("\n", 1)[0], text
    v = _mm(_hodnota(t, "Čistá výška (mm)", "Výška (mm)"))
    s = _mm(_hodnota(t, "Šířka produktu (mm)", "Šířka (mm)"))
    h = _mm(_hodnota(t, "Čistá hloubka (mm)", "Hloubka (mm)"))
    instal = _hodnota(t, "Požadované rozměry pro instalaci (mm)")
    spolocne = {"source": url, "verify": False}
    if kategoria_ == "digestore":
        typ = "integrovany" if "Vestavný odsavač" in nazov else "kominovy" if "Vertikální odsavač" in nazov else None
        if not typ or not (s and h):
            return None
        hrdlo = _hodnota(t, "Průměr sacího potrubí (mm)")
        rozmery = f"VxŠxH: {v or '?'} × {s} × {h} mm." if v else f"Šířka {s} mm, hloubka {h} mm."
        return "digestore", {"brand": znacka.upper(), "model": model, "status": "problem", "type": typ, "gas": None,
                             "electric": None, "ductDiameter": f"Ø {hrdlo} mm" if _mm(hrdlo) else None,
                             "note": rozmery + " Odstupy od varnej dosky výrobca na stránke neuvádza.",
                             "source": url, "sourceLabel": "stránka výrobcu"}
    if kategoria_ == "varne-desky":
        druh = {"Indukce": "indukce", "Sklokeramika": "sklokeramika", "Plyn": "plyn", "Plyn na skle": "plyn"}.get(
            _hodnota(t, "Typ varné desky"))
        vyrez = re.fullmatch(r"(\d{3})\s*[xX×]\s*(\d{3})", instal or "")
        if not (druh and s and h and vyrez):
            return None
        napatie = _hodnota(t, "Napětí (V)", "Elektrické napětí (V)")
        return "varne-desky", {"brand": znacka, "model": model, "type": druh, "w": s, "d": h, "h": None,
                               "cw": int(vyrez[1]), "cd": int(vyrez[2]), "ih": None,
                               "volt": f"{napatie} V" if napatie and druh != "plyn" else None, "plug": None, "kw": None,
                               "conn": None, "avail": None, **spolocne, "note": None}
    if not (v and s and h):
        return None
    if kategoria_ == "lednice":
        return "lednice", {"brand": znacka, "model": model, "type": "vestavná" if v > 900 else "podstavná pod desku",
                           "h": v, "w": s, "d": h, "niche": None, "clr": None, "ice": None, "water": None, "avail": None,
                           **spolocne, "note": None}
    riadky = [["Výklenek (údaj výrobce)", instal]] if instal else []
    if kategoria_ == "trouby":
        f = {"t": "s" if 585 <= v <= 600 else "k" if 450 <= v <= 460 else "j"}
        tagy = [{"s": "Standard 590", "k": "Kompaktní 450", "j": "Jiná výška"}[f["t"]]]
        if re.search(r"Steam|párou|Parní", nazov):
            f["p"] = "a"
            tagy.append("Parní")
    elif kategoria_ == "mikrovlnky":
        volna = s < 560
        f, tagy = {"t": "f" if volna else "v"}, ["Volně stojící" if volna else "Vestavná"]
        if re.search(r"Grilovací mřížka|funkcí grilu|\bGril\b", t):
            f["g"] = "a"
            tagy.append("Gril")
    elif kategoria_ == "mycky":
        druh = {"Plně integrovaná": "i", "Částečně integrovaná": "z"}.get(_hodnota(t, "Vestavná/Volně stojící"))
        if not druh:
            return None
        sirka = "45" if s < 500 else "60"
        f = {"w": sirka, "h": "n" if v <= 460 else "s" if v <= 820 else "v", "p": druh}
        tagy = [f"Šířka {sirka} cm", {"n": "Nízká 45", "s": "Standardní výška", "v": "Vysoká / XL"}[f["h"]]]
    else:
        return None
    d = {"brand": znacka, "model": model, "has": True, "a": v, "b": s, "c": h, "tags": tagy, "f": f, "rows": riadky,
         **spolocne, "note": None}
    if kategoria_ == "mycky":
        d.update(typ={"i": "Plně integrovaná", "z": "S panelem"}[druh], stav="Aktuální model")
    return kategoria_, d
