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

import mora
_mx = '<loc>https://www.mora.cz/varna-deska-vdis-642-ffw/</loc><loc>https://www.mora.cz/varna-deska-vdis-642-ff/</loc><loc>https://www.mora.cz/vcn-1821/</loc>'
assert mora.adresa("VDIS642FF", _mx).endswith("vdis-642-ff/") and mora.adresa("VC1821", _mx) is None, "Mora: len presný model"
assert mora.galeria('src="/data/foto/vdis-658-ff/b_bi-6b-2020.webp?t=1" src="/data/foto/vdis-658-ff/m_x.webp" src="/data/foto/vdis-658-ff/b_bi-6b-2020.webp"') == ["/data/foto/vdis-658-ff/b_bi-6b-2020.webp"], "Mora: len veľké obrázky galérie"
import io as _io
from PIL import Image as _I, ImageDraw as _D
def _png(im):
    b = _io.BytesIO(); im.save(b, "PNG"); return b.getvalue()
_k = _I.new("L", (400, 300), 255); _D.Draw(_k).rectangle((50, 50, 350, 250), outline=0, width=3)
assert mora.je_kresba(_png(_k)) and not mora.je_kresba(_png(_I.new("L", (400, 300), 225))), "Mora: kresba áno, sivá fotka nie"
_p = _I.new("L", (400, 300), 255); _D.Draw(_p).rectangle((20, 140, 380, 160), fill=60)
assert not mora.je_kresba(_png(_p)), "Mora: bočná fotka varnej dosky (tenký pás) nie je výkres"

import whirlpool
_wx = '<loc>https://www.whirlpool.cz/w/vestavny-odsavac-par-whirlpool-akr-749-1-nb/859991551250</loc><loc>https://www.whirlpool.cz/w/vestavna-vinoteka-whirlpool-whw60d2b/859991711960</loc>'
assert whirlpool.adresa("AKR749/1NB", _wx).endswith("/859991551250") and whirlpool.adresa("AKR749/1", _wx) is None, "Whirlpool: len presný model"
assert whirlpool.je_kresba(_k) and not whirlpool.je_kresba(_p), "Whirlpool: kresba áno, tenký pás nie"

import faber
_fp = [{"title": "HOOD IN-NOVA SMART X A90 (P31)", "images": []}, {"title": "HOOD IN-NOVA SMART X A90", "images": [{"src": "https://cdn.shopify.com/f/PP001_1.jpg"}, {"src": "https://cdn.shopify.com/f/TE001_1.jpg?v=2"}]},
       {"title": "HOB EXTRACTOR GALILEO BOLD A830", "images": []}]
assert faber.produkt("IN-NOVASMARTXA90", _fp) is _fp[1] and faber.produkt("GALILEOBOLDA8300", _fp) is None, "Faber: len presný názov"
assert faber.vykresy(_fp[1]) == ["https://cdn.shopify.com/f/TE001_1.jpg?v=2"], "Faber: len technický nákres TE"
assert faber.produkt("GALILEOBOLDA83", _fp) is _fp[2] and faber.produkt("GALILEOBOLDA8", _fp) is None, "Faber: potvrdený alias A83 = A830, nič iné"

import predajci
_di = predajci.index_adries("<loc>https://www.datart.cz/odsavac-par-gorenje-g600-whi96236b-cerny</loc><loc>https://www.datart.cz/odsavac-par-electrolux-lfg716x-nerez.html</loc>")
assert _di.get("whi96236b") and _di.get("lfg716x") and "lfg716" not in _di, "Datart: model musí tvoriť celé časti adresy"
assert predajci.sedi_nazov("Odsavač par Gorenje G600 WHI96236B černý", "GORENJE", "WHI96236B") and not predajci.sedi_nazov("Odsavač par Gorenje WHI96236BX", "GORENJE", "WHI96236B") and not predajci.sedi_nazov("Odsavač par Mora WHI96236B", "GORENJE", "WHI96236B"), "Datart: značka a presný model v názve"
_dh = '<div class="product-gallery-slider owl-carousel">\n<div class="item" data-src="https://image.datart.cz/foto/ilustrace/800/1/a.jpg">\n</div>\n</div>\n<div data-src="https://image.datart.cz/foto/800/9/iny.jpg">'
assert predajci.galeria(_dh) == ["https://image.datart.cz/foto/ilustrace/800/1/a.jpg"], "Datart: len galéria výrobku"
_fb = _io.BytesIO(); _fs = _I.new("RGB", (400, 300), "white"); _D.Draw(_fs).rectangle((40, 40, 120, 260), fill=(0, 160, 60)); _fs.save(_fb, "PNG")
assert predajci.je_vykres(_png(_k)) and not predajci.je_vykres(_fb.getvalue()), "Datart: farebný štítok nie je výkres"
assert predajci.index_adries("<loc>https://www.nay.sk/mikrovlnna-rura-gorenje-retro-mo-4250-cli-bezova</loc>").get("mo4250cli"), "Nay: adresy sa indexujú"
assert predajci.galeria('<div class="product-gallery-slider owl-carousel">\n<div data-src="https://image.nay.sk/foto/800/4/x.jpg">\n</div>\n</div>') == ["https://image.nay.sk/foto/800/4/x.jpg"], "Nay: galéria"
import navody
_ni = navody.index_navodov("<loc>https://www.manua.ls/gorenje/bhi65138b/manual</loc><loc>https://www.manua.ls/de-dietrich/dop-7350-x/manual</loc>")
assert _ni.get(("gorenje", "bhi65138b")) and _ni.get(("de-dietrich", "dop7350x")) and ("gorenje", "bhi6513") not in _ni, "manua.ls: index"
assert navody.skore("305 mm 260 mm 351 mm 339 mm Ø 150 493 - 693 mm 260 mm") > 0, "manua.ls: strana s kótami"
assert navody.skore("13 14 15 16 40h 160h 17 18 16mm 19mm 20mm") == 0, "manua.ls: čísla krokov nie sú kóty"
assert navody.skore("Per collegare il dispositivo smart, è necessaria una rete Wi-Fi domestica 2,4 GHz e uno smartphone 1. Installare 2. Nell'applicazione 3. L'applicazione vi guiderà") == 0, "manua.ls: textová strana nie"
assert navody.skore("CONTENTS ENGLISH 03-19 DEUTSCH 20-37 ESPAÑOL 38-55 FRANÇAIS 56-72 POLSKI 73-92 104 126 143") == 0, "manua.ls: obsah nie je výkres"
assert navody.skore("Amica S.A. ul. Mickiewicza 52 64-510 Wronki tel. 67 25 46 100 fax 67 25 40 320 www.amica.pl 59387 0259") == 0, "manua.ls: adresa nie je výkres"
assert navody.skore("Menu Gewicht Scherm A-1 Pizza 200 g 400 250 350 450 600 Popcorn 100") == 0, "manua.ls: tabuľka programov nie je výkres"
# obsadené meno súboru (aj vyradený obrázok) sa nikdy neprepíše
import tempfile as _tf
_povodny_koren = a.KOREN
with _tf.TemporaryDirectory() as _t:
    a.KOREN = Path(_t); (a.KOREN / "drawings").mkdir()
    _doc = [{"subor": "drawings/najdene/x-y-1.webp", "druh": "chybny", "sha256": "stary", "modely": []}]
    a.uloz_vykresy(_doc, "trouby", "X", "Y", "u", [b"novy"])
    assert _doc[0]["druh"] == "chybny" and _doc[1]["subor"] == "drawings/najdene/x-y-2.webp", "výkres: nové meno, starý záznam ostáva"
a.KOREN = _povodny_koren
