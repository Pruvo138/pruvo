#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/fiyat-dilim-kuru.py kabul testi — kural sinirlari, yuvarlama, tekrar korumasi. Agsiz,
kataloga DOKUNMAZ (bellekteki sahte katalog + gecici dosya).

IDDIALAR
  S1  300 alti -> 450 (1, 150, 299)
  S2  300-699 x1,5: 300->450 · 450->675 · 449->674 (673,5 yarim yukari) · 699->1049
  S3  700-999 x1,3, en az 1050: 700->1050 · 807->1050 (1049,1) · 808->1050 (1050,4) · 809->1052 · 999->1299
  S4  1000-2199 x1,2, en az 1300: 1000->1300 · 1083->1300 (1299,6) · 1084->1301 · 2199->2639 (2638,8)
  S5  2200 ve uzeri AYNI, en az 2640: 2200->2640 · 2640->2640 · 2641->2641 · 5000->5000
  S6  parantezli ek korunur ("300 TL (30 cm)" -> "450 TL (30 cm)")
  S7  bos / bicim disi fiyat -> None (islem uretilmez)
  S8  islem listesi yalniz DEGISEN urunleri tasir (2640+ ve fiyatsiz yok), alan = fiyat
  S13 pahali parca ucuza CIKMAZ: 1-6000 TL araliginda yeni fiyat hic dusmez
  S9  uygulanmis katalogda (300 alti yok) islem dosyasi URETILMEZ, cikis 3
  S10 uygulanmamis katalogda islem dosyasi yazilir, cikis 0, katalog dosyasi BAYT-ESIT kalir
  S11 boya gore fiyatlanan urunde capa fiyatlari kuralla degisir, boylar/diger alanlar ayni; tek boy cifti es kalir
  S12 capali urun icin iki islem (fiyat + konfigur); kural sonrasi fiyat == capa-1 (uyumsuz 0)
  M1-M9 mutantlar: 1050 / 1300 / 2640 alt siniri tek tek kaldirilir · capa kuralsiz · taban 400 · x1,5 yerine x1,4 · yuvarlama asagi · ek dusurulur · tekrar korumasi kapali
"""

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
from fractions import Fraction

TOOLS = os.path.dirname(os.path.abspath(__file__))
ARAC = os.path.join(TOOLS, "fiyat-dilim-kuru.py")
_spec = importlib.util.spec_from_file_location("fiyat_dilim_kuru", ARAC)
K = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(K)


def y(tl):
    return K.yeni_fiyat_metni("%d TL" % tl)


KATALOG = [{"id": "a", "fiyat": "200 TL"}, {"id": "b", "fiyat": "450 TL"},
           {"id": "c", "fiyat": "2700 TL"}, {"id": "d", "fiyat": ""},
           {"id": "e", "fiyat": "300 TL (30 cm)"}, {"id": "f", "fiyat": "699 TL"}]
UYGULANMIS = [{"id": "a", "fiyat": "450 TL"}, {"id": "b", "fiyat": "675 TL"},
              {"id": "c", "fiyat": "2500 TL"}, {"id": "d", "fiyat": ""}]


def _kos(katalog):
    """Araci alt surecte kos: (rc, islem listesi ya da None, katalog bayt-esit mi)."""
    with tempfile.TemporaryDirectory(prefix="fiyat-dilim-test-") as d:
        kyol, iyol = os.path.join(d, "katalog.json"), os.path.join(d, "islem.json")
        with open(kyol, "w", encoding="utf-8") as f:
            json.dump(katalog, f, ensure_ascii=False)
        with open(kyol, "rb") as f:
            once = f.read()
        rc = subprocess.run([sys.executable, ARAC, "--katalog", kyol, "--islem-dosyasi", iyol],
                            capture_output=True, text=True).returncode
        with open(kyol, "rb") as f:
            esit = f.read() == once
        isl = None
        if os.path.exists(iyol):
            with open(iyol, encoding="utf-8") as f:
                isl = json.load(f)
        return rc, isl, esit


def vakalar():
    s = []
    s.append(("S1", y(1) == "450 TL" and y(150) == "450 TL" and y(299) == "450 TL"))
    s.append(("S2", y(300) == "450 TL" and y(450) == "675 TL" and y(449) == "674 TL"
              and y(699) == "1049 TL"))
    s.append(("S3", y(700) == "1050 TL" and y(807) == "1050 TL" and y(808) == "1050 TL"
              and y(809) == "1052 TL" and y(999) == "1299 TL"))
    s.append(("S4", y(1000) == "1300 TL" and y(1083) == "1300 TL" and y(1084) == "1301 TL"
              and y(2199) == "2639 TL"))
    s.append(("S5", y(2200) == "2640 TL" and y(2640) == "2640 TL" and y(2641) == "2641 TL"
              and y(5000) == "5000 TL"))
    dizi = [K.tam_tl(K.yeni_fiyat(n)[1]) for n in range(1, 6001)]
    s.append(("S13", all(a <= b for a, b in zip(dizi, dizi[1:]))))
    s.append(("S6", K.yeni_fiyat_metni("300 TL (30 cm)") == "450 TL (30 cm)"))
    s.append(("S7", K.yeni_fiyat_metni("") is None and K.yeni_fiyat_metni(None) is None
              and K.yeni_fiyat_metni("1.200 TL") is None and K.yeni_fiyat_metni("abc") is None))
    isl = K.islemler(KATALOG)
    s.append(("S8", [i["id"] for i in isl] == ["a", "b", "e", "f"]
              and all(i["alan"] == "fiyat" for i in isl)
              and {i["id"]: i["deger"] for i in isl} == {"a": "450 TL", "b": "675 TL",
                                                         "e": "450 TL (30 cm)", "f": "1049 TL"}))
    kf = {"renkler": ["Siyah"], "fiyatModu": "dogrusal", "fiyatCapalari": [[60, 600], [250, 2500]]}
    tek = {"fiyatCapalari": [[104, 1040], [104, 1040]]}
    yk = K.yeni_konfigur(kf)
    s.append(("S11", yk is not None and yk["fiyatCapalari"] == [[60, 900], [250, 2640]]
              and yk["renkler"] == ["Siyah"] and kf["fiyatCapalari"] == [[60, 600], [250, 2500]]
              and K.yeni_konfigur(tek)["fiyatCapalari"] == [[104, 1300], [104, 1300]]
              and K.yeni_konfigur({"fiyatCapalari": [[220, 2200], [250, 2500]]}) is None
              and K.yeni_konfigur(None) is None and K.yeni_konfigur({"renkler": []}) is None))
    capali = [{"id": "k", "fiyat": "600 TL", "konfigur": kf}]
    isl_k = K.islemler(capali)
    s.append(("S12", [(i["alan"]) for i in isl_k] == ["fiyat", "konfigur"]
              and K.capa_uyumsuz(capali) == []
              and K.capa_uyumsuz([{"id": "z", "fiyat": "700 TL", "konfigur": kf}]) == ["z"]))
    s.append(("S9", K.uygulanmis_mi(UYGULANMIS) and not K.uygulanmis_mi(KATALOG)
              and K.uygulanmis_mi([{"id": "x", "fiyat": ""}]) is False))
    return s


def alt_surec_vakalari():
    rc1, isl1, esit1 = _kos(UYGULANMIS)
    rc2, isl2, esit2 = _kos(KATALOG)
    return [("S9-alt", rc1 == 3 and isl1 is None and esit1),
            ("S10", rc2 == 0 and isl2 is not None and len(isl2) == 4 and esit2)]


def mutantlar():
    asil = {"taban": K.TABAN_YENI, "dilim": K.DILIMLER, "tam": K.tam_tl, "re": K._FIYAT_RE,
            "uyg": K.uygulanmis_mi, "alt": K.ALT_SINIRLAR}

    def geri():
        K.TABAN_YENI, K.DILIMLER, K.tam_tl = asil["taban"], asil["dilim"], asil["tam"]
        K._FIYAT_RE, K.uygulanmis_mi = asil["re"], asil["uyg"]
        K.ALT_SINIRLAR = asil["alt"]

    def m1():
        K.TABAN_YENI = 400

    def m2():
        K.DILIMLER = tuple((a, u, ad, Fraction(7, 5) if c == Fraction(3, 2) else c)
                           for a, u, ad, c in asil["dilim"])

    def m3():
        K.tam_tl = lambda kesir: int(kesir)

    def m4():
        eski = asil["re"]

        class _Eksiz:
            @staticmethod
            def match(metin):
                m = eski.match(metin)
                if not m:
                    return None

                class _M:
                    @staticmethod
                    def group(i):
                        return m.group(1) if i == 1 else None
                return _M
        K._FIYAT_RE = _Eksiz

    def m5():
        K.uygulanmis_mi = lambda urunler: False

    asil["yk"] = K.yeni_konfigur
    geri_eski = geri

    def geri():                                   # noqa: F811 — yeni_konfigur'u da geri al
        geri_eski()
        K.yeni_konfigur = asil["yk"]

    def m6():
        K.yeni_konfigur = lambda konfigur: None

    def sinirsiz(esik):
        def uygula():
            K.ALT_SINIRLAR = tuple(c for c in asil["alt"] if c[0] != esik)
        return uygula
    return [("M7 1050 alt siniri yok", sinirsiz(700), geri, "S3"),
            ("M8 1300 alt siniri yok", sinirsiz(1000), geri, "S13"),
            ("M9 2640 alt siniri yok", sinirsiz(2200), geri, "S13"),
            ("M6 capa fiyatlari kuralsiz kalir", m6, geri, "S12"),("M1 taban 400", m1, geri, "S1"), ("M2 x1,5 yerine x1,4", m2, geri, "S2"),
            ("M3 yuvarlama asagi", m3, geri, "S2"), ("M4 parantezli ek dusurulur", m4, geri, "S6"),
            ("M5 tekrar korumasi kapali", m5, geri, "S9")]


def main():
    sonuc = vakalar() + alt_surec_vakalari()
    dusen = [ad for ad, ok in sonuc if not ok]
    for ad, ok in sonuc:
        print("%s %s" % ("GECTI" if ok else "DUSTU", ad))
    olen = 0
    liste = mutantlar()
    for ad, uygula, geri, beklenen in liste:
        uygula()
        try:
            md = [a for a, ok in vakalar() if not ok]
        finally:
            geri()
        oldu = beklenen in md
        olen += 1 if oldu else 0
        print("%s %s -> dusen: %s" % ("OLDU" if oldu else "YASADI", ad, ",".join(md) or "YOK"))
    rc = 1 if dusen or olen != len(liste) else 0
    print("FIYAT_DILIM_TEST VAKA=%d/%d MUTANT=%d/%d rc=%d"
          % (len(sonuc) - len(dusen), len(sonuc), olen, len(liste), rc))
    return rc


if __name__ == "__main__":
    sys.exit(main())
