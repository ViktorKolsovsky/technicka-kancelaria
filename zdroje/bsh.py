"""Bosch a Siemens: zoznam modelov z mapy stránok, údaje a výkresy z oficiálneho technického listu."""
import re

ZNACKY = {
    "Bosch": {"mapa": "https://www.bosch-home.com/cz/cs/sherpa-sitemap-1.xml", "listy": "media3.bosch-home.com"},
    "Siemens": {"mapa": "https://www.siemens-home.bsh-group.com/cz/cs/sherpa-sitemap-1.xml", "listy": "media3.bsh-group.com"},
    "Neff": {"mapa": None, "listy": "media3.neff-international.com"},  # Neff nemá český web, len listy
}


def je_strana_vykresov(cislo, text):
    """Siemens má nad výkresmi nadpis. Bosch ich dáva od 3. strany, kde okrem názvu nie je text."""
    if re.search(r"Rozměrové výkresy|Maßzeichnungen|Maßskizzen", text):
        return True
    return cislo >= 3 and len(re.sub(r"\s+", " ", text)) < 400



# Poradie rozhoduje: prvá zhoda s časťou adresy produktu platí.
CESTY = [
    (r"prislusen|accessor|cisti|robot|vysava|zehl|priprava-jidla|grill|sporak|kavovary-eq|tassimo|filtracni|mlynky|semi-auto", None),
    (r"odsavanim|inductionair", "varne-desky-odsavac"),
    (r"odsavace", "digestore"),
    (r"myc", "mycky"),
    (r"mikrovlnky/", "mikrovlnky"),
    (r"zasuvky|vestavne-plne-automaticke-kavovary|kavovary-s-home-connect", "kavovary"),
    (r"varne-desky|varnedesky", "varne-desky"),
    (r"trouby", "trouby"),
    (r"chlad|mraz|kombinace-s", "lednice"),
    (r"built-?in", "pracky"),
]


def modely(znacka, stiahni):
    """(model, kategória, adresa) pre všetky produkty z mapy stránok výrobcu."""
    if not ZNACKY[znacka]["mapa"]:
        return
    for url in re.findall(r"<loc>([^<]*/mkt-product/[^<]*)", stiahni(ZNACKY[znacka]["mapa"]).decode()):
        cesta, model = url.split("/mkt-product/")[1].rsplit("/", 1)
        kategoria = next((k for vzor, k in CESTY if re.search(vzor, cesta)), None)
        if kategoria and re.fullmatch(r"[A-Z]{2}[A-Z0-9]{5,}", model):
            yield model, kategoria, url


def adresy_listov(znacka, model):
    vlastny = ZNACKY[znacka]["listy"]
    for server in [vlastny] + [z["listy"] for z in ZNACKY.values() if z["listy"] != vlastny]:
        for jazyk in ("cs-CZ", "de-DE", "en-GB"):
            yield f"https://{server}/Documents/specsheet/{jazyk}/{model}.pdf"


# ---- čítanie údajov z českého listu ----

def _text(s):
    return re.sub(r"\s+", " ", re.sub(r"\.{2,}", " ", s))


def _rozsah(a, b):
    a, b = (re.sub(r"\.0+$", "", x) if x else None for x in (a, b))
    return f"{a}–{b}" if b and b != a else a


CISLO = r"(\d+(?:\.\d+)?)(?: ?[mc]m)?(?: ?- ?(\d+(?:\.\d+)?)(?: ?[mc]m)?)?"
TRI = CISLO + r" ?x ?" + CISLO + r" ?x ?" + CISLO


def trojica(t, popis):
    """Tri rozmery za popisom ako texty v mm, napr. ["815–875", "600", "550"]."""
    m = re.search(popis + r" ?:[. ]*" + TRI + r"(?: ?([mc]m))?", t)
    if not m:
        return None
    g = m.groups()[:6]
    if "cm" in m[0]:
        g = [x and f"{float(x) * 10:g}" for x in g]
    return [_rozsah(g[i], g[i + 1]) for i in (0, 2, 4)]


def _int(s):
    """Číslo len pre jednoznačný rozmer, nie pre rozsah."""
    return round(float(s)) if s and "–" not in s else None


def _hodnota(t, popis):
    m = re.search(popis + r" ?: ?(\d+) mm", t)
    return int(m[1]) if m else None


def nazov(text, model):
    return _text(text[:text.find(model)]).strip()


def zaznam(znacka, model, kategoria, text, url):
    """Záznam v tvare danej kategórie, alebo None, keď list nemá jednoznačné rozmery."""
    t, n = _text(text), nazov(text, model)
    maly = n.lower()
    telo = trojica(t, "Rozměry spotřebiče") or trojica(t, r"rozměry spotřebiče \(V x Š x H\)")
    nika = trojica(t, r"rozměry niky \(V x Š x H\)") \
        or trojica(t, r"Požadovaná velikost otvoru pro instalaci \(v x š x h\)") \
        or trojica(t, r"rozměry pro vestavbu ?\(V x Š x H\)")
    if kategoria == "digestore":
        return _digestor(znacka, model, t, maly, nika, url)
    if not telo:
        return None
    v, s, h = map(_int, telo)
    if not (v and s and h):
        return None
    spolocne = {"source": url, "verify": False}
    vyklenok = [["Výklenek (v × š × h)", " × ".join(nika)]] if nika else []

    if kategoria == "varne-desky" and "odsáváním" in maly:
        kategoria = "varne-desky-odsavac"
    if kategoria == "varne-desky-odsavac":
        oboje = re.search(r"provoz s odvětráním nebo s recirkulací", t)
        vyrez = f"; výřez {nika[1]} × {nika[2]} mm" if nika else ""
        return kategoria, {"brand": znacka, "model": model, "hobType": "Indukce s odsavačem",
                           "mode": "obojaké" if oboje else None, "duct": "Ploché potrubí NW 150" if "NW 150" in t else None,
                           "variants": [], "dims": f"Deska {s} × {h} mm, výška spotřebiče {v} mm{vyrez}", **spolocne, "note": None}
    if kategoria == "varne-desky":
        typ = "indukce" if "indukční" in maly else "plyn" if "plynová" in maly else "sklokeramika" if "elektrická" in maly else None
        if not typ or not nika:
            return None
        napatie = re.search(r"Napětí: ([\d/ -]+) V", t)
        prikon = re.search(r"[-•] příkon: ([\d.]+) kW", t)
        return kategoria, {"brand": znacka, "model": model, "type": typ, "w": s, "d": h, "h": v,
                           "cw": _int(nika[1]), "cd": int(nika[2].split("–")[0]), "ih": _int(nika[0]),
                           "volt": napatie and typ != "plyn" and napatie[1].strip() + " V" or None, "plug": None,
                           "kw": float(prikon[1]) if prikon and typ != "plyn" else None, "conn": None, "avail": None,
                           **spolocne, "note": f"Výřez {nika[1]} × {nika[2]} mm." if "–" in nika[2] else None}
    if kategoria == "lednice":
        vstavana = "Konstrukce spotřebiče: vestavný" in t or re.search(r"vestavn|podstavn", maly)
        typ = ("podstavná pod desku" if v < 900 else "vestavná") if vstavana else \
            "volně stojící 70 (americká/side by side)" if s >= 680 else "volně stojící 60 a méně"
        voda = "přívod vody (napojení na vodu)" if "Přívod vody: Přímé připojení na vodu" in t else None
        return kategoria, {"brand": znacka, "model": model, "type": typ, "h": v, "w": s, "d": h,
                           "niche": " × ".join(nika) if nika and vstavana else None, "clr": None,
                           "ice": True if "Automatický výrobník ledu" in t else None, "water": voda, "avail": None,
                           **spolocne, "note": None}

    if kategoria == "trouby":
        para = bool(re.search(r"parní|párou", maly))
        f = {"t": "s" if 585 <= v <= 600 else "k" if 450 <= v <= 460 else "j", "p": "a" if para else "n"}
        tagy = [{"s": "Standard 590", "k": "Kompaktní 450", "j": "Jiná výška"}[f["t"]]] + ["Parní"] * para
    elif kategoria == "mikrovlnky":
        gril, volna = "funkce Gril" in t or "grilem" in maly, "volně stojící" in maly
        f = {"g": "a" if gril else "n", "t": "f" if volna else "v"}
        tagy = ["Volně stojící" if volna else "Vestavná"] + ["Gril"] * gril
    elif kategoria == "mycky":
        sirka = "45" if s < 500 else "60"
        p = "v" if "volně stojící" in maly else "i" if "plně vestavná" in maly else "z"
        f = {"w": sirka, "h": "n" if v <= 460 else "s" if v <= 820 else "v", "p": p}
        tagy = [f"Šířka {sirka} cm", {"n": "Nízká 45", "s": "Standardní výška", "v": "Vysoká / XL"}[f["h"]]]
        if p == "v":
            vyklenok = []
    elif kategoria == "pracky":
        susi = "suš" in maly
        f, tagy = {"t": "s" if susi else "p"}, ["Vestavná", "Pračka se sušičkou" if susi else "Pračka"]
    elif kategoria == "kavovary":
        druh = "k" if "kávovar" in maly else "v" if "vaku" in maly else "z" if "ohřevn" in maly else None
        if not druh:
            return None
        f, tagy = {"t": druh}, [{"k": "Kávovar", "v": "Vakuovací zásuvka", "z": "Ohřevná zásuvka"}[druh], f"{v // 10} cm"]
    else:
        return None
    d = {"brand": znacka, "model": model, "has": True, "a": v, "b": s, "c": h, "tags": tagy, "f": f,
         "rows": vyklenok, **spolocne, "note": None}
    if kategoria == "mycky":
        d.update(typ={"v": "Volně stojící", "i": "Plně integrovaná", "z": "S panelem"}[p], stav="Aktuální model")
    return kategoria, d


def _cm(mm):
    return mm and (mm // 10 if mm % 10 == 0 else mm / 10)


def _digestor(znacka, model, t, maly, nika, url):
    plyn = _hodnota(t, "Minimální vzdálenost nad plynovou varnou deskou")
    elektro = _hodnota(t, "Minimální vzdálenost nad elektrickou varnou deskou")
    typ = next((k for vzor, k in [("strop|ostrův", "stropny"), ("stolní", "pracovna"), ("teleskop", "vysuvny"),
                                  ("podstav", "podvesny"), ("nástěnn", "kominovy"), ("vestavn", "integrovany")]
                if re.search(vzor, maly)), None)
    # Stropný a stolný digestor odstup od dosky v liste neuvádza.
    if not typ or (not (plyn and elektro) and typ not in ("stropny", "pracovna")):
        return None
    hrdlo = re.search(r"Průměr odvětrávacího hrdla ?: ?(\d+(?: / \d+)?) mm", t)
    rozmery = [f"{popis} {' × '.join(r)} mm" for popis, vzor in [
        ("rozmery", r"[Rr]ozměry spotřebiče \(V ?x ?Š ?x ?H\)"),
        ("odťah", r"rozměry spotřebiče pro odvětrávání \(V x Š x H\)"),
        ("recirkulácia", r"rozměry spotřebiče pro recirkulaci \(V x Š x H\)")] if (r := trojica(t, vzor))]
    casti = (["VxŠxH: " + "; ".join(rozmery) + "."] if rozmery else []) + ([f"Výrez {' × '.join(nika)} mm."] if nika else [])
    return "digestore", {"brand": znacka.upper(), "model": model, "status": "current", "type": typ,
                         "gas": _cm(plyn), "electric": _cm(elektro),
                         "ductDiameter": f"Ø {hrdlo[1]} mm" if hrdlo else None,
                         **({"note": " ".join(casti)} if casti else {}), "source": url, "sourceLabel": "technický list"}
