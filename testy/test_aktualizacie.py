"""python3 testy/test_aktualizacie.py"""
import io
import re
import sys
from pathlib import Path

KOREN = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(KOREN / "nastroje"), str(KOREN / "zdroje")]
import aktualizuj as a  # noqa: E402
import bsh  # noqa: E402
import electrolux  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

RURA = """Serie 4, Vestavná trouba s přídavnou párou, 60 x 60 cm, černá
HRA334EB1
Rozměry spotřebiče: .................... 595x594x548 mm
• rozměry niky (V x Š x H): 585 mm - 595 mm x 560 mm - 568 mm x
550 mm"""
DIGESTOR = """Serie 2, Nástěnný odsavač par, 60 cm
DWB63BC30
Minimální vzdálenost nad elektrickou varnou deskou: ............550 mm
Minimální vzdálenost nad plynovou varnou deskou: ............... 650 mm
Průměr odvětrávacího hrdla: ..... 120 / 150 mm"""

k, d = bsh.zaznam("Bosch", "HRA334EB1", "trouby", RURA, "u")
assert (k, d["a"], d["b"], d["c"], d["f"]) == ("trouby", 595, 594, 548, {"t": "s", "p": "a"})
assert d["rows"] == [["Výklenek (v × š × h)", "585–595 × 560–568 × 550"]]
k, d = bsh.zaznam("Bosch", "DWB63BC30", "digestore", DIGESTOR, "u")
assert (d["type"], d["gas"], d["electric"], d["ductDiameter"]) == ("kominovy", 65, 55, "Ø 120 / 150 mm")
# bez jednoznačných údajov záznam nevznikne
assert bsh.zaznam("Bosch", "HRA334EB1", "trouby", "Vestavná trouba HRA334EB1", "u") is None
assert bsh.zaznam("Bosch", "DWB63BC30", "digestore", "Nástěnný odsavač par DWB63BC30", "u") is None
# myčka udáva rozmery v cm
assert bsh.trojica("rozměry spotřebiče (V x Š x H): 86.5 x 59.8 x 55 cm", r"rozměry spotřebiče \(V x Š x H\)") == ["865", "598", "550"]


def najdi(text, model):
    """Presná zhoda označenia v texte listu, bez siete a PDF."""
    povodne = a.stiahni, a.precitaj_list
    a.stiahni, a.precitaj_list = lambda *_: b"%PDF", lambda *_: (text, [])
    try:
        return a.najdi_list(bsh, "Bosch", model, None)[0]
    finally:
        a.stiahni, a.precitaj_list = povodne


assert najdi("BBIM12300X\n", "BBIM12300X")
assert not najdi("BBIM12300XM\n", "BBIM12300X"), "podobné označenie sa nesmie uznať"

# existujúca hodnota sa neprepíše, prázdna sa doplní
stary = {"brand": "Bosch", "model": "X", "w": 600, "d": None, "source": "povodny"}
assert a.dopln(stary, {"w": 592, "d": 522, "source": "novy"}) == (1, [{"pole": "w", "v_databaze": 600, "vyrobca": 592}])
assert stary == {"brand": "Bosch", "model": "X", "w": 600, "d": 522, "source": "povodny"}

kresba = Image.new("RGB", (1200, 1200), "white")
ImageDraw.Draw(kresba).rectangle((200, 200, 900, 900), outline="black", width=4)
assert a.je_vykres(kresba) and not a.je_vykres(Image.new("RGB", (1200, 1200), (90, 90, 90)))
montazna = "INSTALACE / INŠTALÁCIA (*mm) 559 548 21 600 550 560 576 589 594 595 453 198 523 1500"
assert electrolux.je_strana_vykresov(2, montazna)
assert electrolux.je_strana_vykresov(30, montazna), "montážna strana môže byť aj ďalej v návode"
assert not electrolux.je_strana_vykresov(6, "Installazione " + "Altezza minima del mobile 600 mm " * 60), "tabuľka rozmerov nie je výkres"
assert not electrolux.je_strana_vykresov(2, "2.1 Installation Only a qualified person must install this appliance.")
obsah = "OBSAH\n" + "\n".join(f"{n}. INSTALACE A NASTAVENI ........ {n*7}" for n in range(1, 12))
assert not electrolux.je_strana_vykresov(2, obsah), "obsah návodu nie je výkres"
udaje = "9. TECHNICAL DATA installation " + "Cooking zone Left front power 1800 W " * 25
assert not electrolux.je_strana_vykresov(16, udaje), "strana technických údajov bez kót v mm nie je výkres"
import smeg
assert smeg.najdi("Smeg", "KBT700XE", lambda u: b"<html>")[0] is None, "bez PDF listu sa nič neuloží"
print("testy v poriadku")

import liebherr
_sm = '<loc>https://www.liebherr.com/cs-cz/p/uwpri-3672-3066560</loc><loc>https://www.liebherr.com/cs-cz/p/uwpri-3661-3066552</loc>'
assert liebherr.adresa("UWpri3661", [_sm]).endswith("uwpri-3661-3066552"), "číslo stránky na konci adresy nie je súčasť modelu"
assert liebherr.adresa("UWpri366", [_sm]) is None, "podobné označenie nie je ten istý model"
_h = '{"assetType":"product_image","url":"https://assets-cdn.liebherr.com/versions/aa/web/"},{"assetType":"dimensional_drawing","metaInfos":[{"key":"t"}],"url":"https://assets-cdn.liebherr.com/versions/8a69-b/web/"}'
assert liebherr.vykresy(_h) == ["https://assets-cdn.liebherr.com/versions/8a69-b/"], "berie sa len rozmerový výkres"
assert liebherr.vykresy('{"assetType":"dimensional_drawing","x":1},{"assetType":"product_image","url":"https://assets-cdn.liebherr.com/versions/cc/web/"}') == [], "fotka iného súboru sa nepriradí výkresu"
assert liebherr.najdi("Liebherr", "EWPi9470", lambda u: b'<loc>https://www.liebherr.com/cs-cz/p/ewpi-9470-1</loc>' if "sitemap" in u else b'<title data-next-head="">EWPi 9470 Vino</title>' + _h.encode() if u.endswith("-1") else b"IMG")[2] == [b"IMG"], "názov stránky s atribútmi sa prečíta"

import lg
_lx = '<loc>https://www.lg.com/cz/chladnicky/kombinovane-chladnicky/gbv5240cpy/gbv5250cpy/</loc><loc>https://www.lg.com/cz/chladnicky/kombinovane-chladnicky/gbv5240csw/</loc>'
assert lg.adresa("GBV5240CSW", _lx).endswith("/gbv5240csw/") and lg.adresa("GBV5240", _lx) is None, "LG: len presný model"
_lh = '/content/dam/channel/wcms/cz/images/spec/4e98f8de_gtfn256ser_Dimension_D.jpg /content/dam/channel/wcms/cz/images/spec/b5_gtfn256ser_Dimension_M.jpg /content/dam/channel/wcms/cz/images/spec/aa_gtfn256set_Dimension_D.jpg'
assert lg.vykresy(_lh, "GTFN256SER") == ["/content/dam/channel/wcms/cz/images/spec/4e98f8de_gtfn256ser_Dimension_D.jpg"], "LG: obrázok iného modelu sa nepriradí"
assert lg.vykresy("/content/dam/channel/wcms/cz/images/spec/GBBS312CSW-dimenion-d.jpg /content/dam/channel/wcms/cz/images/spec/GBBS312CSW-dimension-m.jpg /content/dam/channel/wcms/cz/images/spec/GBBS312CSWX-d.jpg", "GBBS312CSW") == ["/content/dam/channel/wcms/cz/images/spec/GBBS312CSW-dimenion-d.jpg"], "LG: iný názov súboru, bez mobilnej verzie a bez podobného modelu"
