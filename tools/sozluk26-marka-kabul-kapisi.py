#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Kapali marka kumesi 26. tur kabul bataryasi (1 marka: Wacaco) — 5 eksen + KONTROL
+ 2 mutant + kontrol mutant.

Hedef: `tools/arama.py` UYUM_MARKA_IZINLI ve UYUM_MARKA_MIMAR_EKI kumesine 9 Ara 2026
TeKiN talebiyle 1 jeton eklendi (Wacaco; gerekce arama.py 26. tur basliginda). 25. tur
bataryasinin (`sozluk25-marka-kabul-kapisi.py`) kardesidir; ona DOKUNULMADI.

  A1 — jeton kanonik KABUL; yazim varyantlari (kucuk/buyuk harf, bas/son bosluk, tire,
       Kiril homoglif) RED — fail-closed, sessiz esleme YOK. Varyantlar jetondan TURETILIR.
  A2 — HASAT fiksturu: `{"marka":"Wacaco"}` (MODELSIZ) ve `{"marka":"Wacaco",
       "model":"Picopresso"}` uyum_sebebi() GECER, `marka_uyumdan_turet` dogru turer.
  A3 — MARKA/MODEL SINIRI: jeton MODEL alanina yazilamaz (`Keurig|Wacaco`,
       `Saeco|Wacaco`, `Philips|Wacaco` RED).
  A4 — KATALOG: urunler.json'da uyum ihlali 0; jetonun `marka[]`'si onu iceren kaydi VAR
       ve kanonik (urun main'de zaten var).
  A5 — URUN VAKASI: katalogdaki `kahve-picopresso-stand-398837` kaydina, dal indikten sonra
       duzelt.py ile yazilacak `uyum` (`[{"marka":"Wacaco","model":"Picopresso"}]`)
       BELLEKTE uygulanir: uyum_sebebi() GECER ve turetilen `marka` kaydin bugunku
       `marka[]`'sina ESIT (duzelt yazimi marka'yi degistirmez).
  KONTROL — FARK (izinli − eki) 139 SABIT; jeton IKI kumede de var; 25./24. tur jetonlari
            (Great Wall, Sterwins, Keurig) ve degismeyen `Mondial`/`Kuba` ayni durumda;
            23. turda DISARIDA birakilan 22 jetonun HICBIRI kumede DEGIL.

  M1 — jeton iki kumeden cikarilir                      -> beyan {A1, A2, A3, A4, A5}
  M2 — model alaninin varyant kontrolu susar           -> beyan {A3}
  KONTROL-MUTANT — UYUM_YIL_EN_ERKEN 1 azalir          -> beyan {} (hepsi YESIL)

Mutasyon yalniz BELLEKTEKI metne uygulanir (exec ile ayri modul); canli arama.py'nin
sha256'si bas/son karsilastirilir. CIKTI yalniz stdout. rc=0 hepsi gectiyse, rc=1 tek
madde dustuyse.
"""
import hashlib
import json
import os
import sys

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARAC = os.path.join(KOK, "tools", "arama.py")
URUNLER = os.path.join(KOK, "urunler.json")

IZINLI_EKSI_EKI_TABAN = 139
HEDEF = ("Wacaco",)
HEDEF_SATIRI = '    "Wacaco",\n'
DISARIDA = ("La Scala", "Mr. Coffee", "Peak Design", "Proctor Silex", "MINI", "Alpine", "TRD", "Denso", "Nordlinger", "Acura", "Avanza", "Corsair",
            "Pontiac", "Brodit", "Givi", "Gurtner", "Haibike", "Mennekes", "OOONO",
            "Trail Tech", "SMEG", "Quad Lock")
KONUM = "Keurig|Wacaco"
# Kiril homoglifler (Latin -> Kiril): a e o c p x A E O C P T K M H B
HOMOGLIF = {"a": "а", "e": "е", "o": "о", "c": "с", "p": "р", "x": "х", "A": "А",
            "E": "Е", "O": "О", "C": "С", "P": "Р", "T": "Т", "K": "К", "M": "М",
            "H": "Н", "B": "В"}
FIKSTUR = [({"marka": "Wacaco"}, ["Wacaco"]),
           ({"marka": "Wacaco", "model": "Picopresso"}, ["Wacaco", "Picopresso"])]
SINIR_RED = [("Keurig", "Wacaco"), ("Saeco", "Wacaco"), ("Philips", "Wacaco")]
DEGISMEMESI_GEREKEN = ("Mondial", "Kuba")
ONCEKI_TUR = ("Great Wall", "Sterwins", "Keurig")
URUN_ID = "kahve-picopresso-stand-398837"
URUN_UYUM = [{"marka": "Wacaco", "model": "Picopresso"}]
VERI_SARTLI = HEDEF


def varyantlar(t):
    """Jetondan TURETILEN yazim varyantlari; jetonun kendisine esit olan elenir."""
    aday = [t.lower(), t.upper(), " " + t, t + " ", t + "-"]
    for i, ch in enumerate(t):
        if ch in HOMOGLIF:
            aday.append(t[:i] + HOMOGLIF[ch] + t[i + 1:])
            break
    goruldu, out = set(), []
    for v in aday:
        if v != t and v not in goruldu:
            goruldu.add(v)
            out.append(v)
    return out


def _sha(yol):
    with open(yol, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def _yukle_arama():
    sys.path.insert(0, os.path.dirname(ARAC))
    import arama                                                    # noqa: PLC0415
    return arama


def _mutant_yukle(metin):
    mod = type(sys)("arama_mutant")
    mod.__file__ = ARAC
    exec(compile(metin, ARAC, "exec"), mod.__dict__)
    return mod


def eksen_a1(A, katalog, sessiz=False):
    kabul_yok, sizan, toplam = [], [], 0
    for t in HEDEF:
        if A.uyum_marka_kanonik(t) != t:
            kabul_yok.append(t)
        for v in varyantlar(t):
            toplam += 1
            if A.uyum_marka_kanonik(v) != "":
                sizan.append(v)
    if not sessiz:
        print("A1 kanonik kabul %d/%d (kabul edilmeyen=%s) · varyant RED %d/%d sizan=%s"
              % (len(HEDEF) - len(kabul_yok), len(HEDEF), kabul_yok, toplam - len(sizan),
                 toplam, sizan))
    return not kabul_yok and not sizan and toplam > 0


def eksen_a2(A, katalog, sessiz=False):
    red = []
    turetim_bozuk = []
    for f, bekl in FIKSTUR:
        u = {"id": "s26-fikstur", "kategori": "Elektronik", "uyum": [f], "marka": bekl}
        s = A.uyum_sebebi(u)
        if s is not None:
            red.append((f, s[:80]))
        if A.marka_uyumdan_turet(u) != bekl:
            turetim_bozuk.append((f, A.marka_uyumdan_turet(u)))
    if not sessiz:
        print("A2 fikstur GECEN %d/%d (modelsiz + model'li) red=%s turetim_bozuk=%s"
              % (len(FIKSTUR) - len(red), len(FIKSTUR), red, turetim_bozuk))
    return not red and not turetim_bozuk


def eksen_a3(A, katalog, sessiz=False):
    sizan = [(mk, md) for mk, md in SINIR_RED
             if A.uyum_ogesi_sebebi({"marka": mk, "model": md}) is None]
    if not sessiz:
        print("A3 marka/model siniri (%s ...) RED %d/%d sizan=%s"
              % (KONUM, len(SINIR_RED) - len(sizan), len(SINIR_RED), sizan))
    return not sizan


def eksen_a4(A, katalog, sessiz=False):
    ihlal = [x.get("id") for x in katalog if A.uyum_sebebi(x)]
    sayi = {j: sum(1 for x in katalog if j in (x.get("marka") or [])) for j in HEDEF}
    eksik = [j for j in VERI_SARTLI if sayi[j] == 0]
    kanonik = all(A.uyum_marka_kanonik(j) == j for j in HEDEF)
    if not sessiz:
        print("A4 katalog %d kayit · uyum ihlali %d (ilk 3 %s) · marka[] kaydi olmayan jeton %d %s"
              " · kanonik=%s" % (len(katalog), len(ihlal), ihlal[:3], len(eksik), eksik,
                                 kanonik))
    return not ihlal and kanonik and not eksik


def eksen_a5(A, katalog, sessiz=False):
    kayit = [x for x in katalog if x.get("id") == URUN_ID]
    if len(kayit) != 1:
        if not sessiz:
            print("A5 urun vakasi %s katalogda %d kez (beklenen 1) -> KIRMIZI" % (URUN_ID, len(kayit)))
        return False
    u = dict(kayit[0])
    u["uyum"] = URUN_UYUM
    s = A.uyum_sebebi(u)
    turet = A.marka_uyumdan_turet(u)
    esit = turet == (kayit[0].get("marka") or [])
    if not sessiz:
        print("A5 urun vakasi %s + uyum %s -> sebep=%s · turetilen marka=%s bugunku=%s esit=%s"
              % (URUN_ID, URUN_UYUM, (s or "")[:80] or None, turet, kayit[0].get("marka"), esit))
    return s is None and esit


EKSENLER = [("A1", eksen_a1), ("A2", eksen_a2), ("A3", eksen_a3), ("A4", eksen_a4),
            ("A5", eksen_a5)]


def eksen_kontrol(A):
    fark = len(A.UYUM_MARKA_IZINLI) - len(A.UYUM_MARKA_MIMAR_EKI)
    iki_kume = all(j in A.UYUM_MARKA_IZINLI and j in A.UYUM_MARKA_MIMAR_EKI
                   for j in HEDEF + ONCEKI_TUR)
    sabit = all(b in A.UYUM_MARKA_IZINLI and b not in A.UYUM_MARKA_MIMAR_EKI
                for b in DEGISMEMESI_GEREKEN)
    sizan = [d for d in DISARIDA if d in A.UYUM_MARKA_IZINLI or d in A.UYUM_MARKA_MIMAR_EKI]
    print("KONTROL izinli=%d eki=%d FARK=%d (taban %d) · iki kumede (26.+25.+24. tur)=%s · "
          "%s degismedi=%s · disarida birakilan kumeye sizan=%s"
          % (len(A.UYUM_MARKA_IZINLI), len(A.UYUM_MARKA_MIMAR_EKI), fark,
             IZINLI_EKSI_EKI_TABAN, iki_kume, "/".join(DEGISMEMESI_GEREKEN), sabit, sizan))
    return fark == IZINLI_EKSI_EKI_TABAN and iki_kume and sabit and not sizan


def _kirmizi_kume(A, katalog):
    return {ad for ad, f in EKSENLER if not f(A, katalog, sessiz=True)}


def _mutant(ad, metin, eski, yeni, beyan, katalog, adet=1):
    m = metin.replace(eski, yeni)
    uygulandi = metin.count(eski) == adet and m != metin
    if not uygulandi:
        print("%s UYGULANAMADI (desen %d kez, beklenen %d) -> KUSUR"
              % (ad, metin.count(eski), adet))
        return False
    kirmizi = _kirmizi_kume(_mutant_yukle(m), katalog)
    esit = kirmizi == set(beyan)
    print("%s kirmizi=%s beyan=%s -> %s" % (ad, sorted(kirmizi), sorted(beyan),
                                            "ESIT" if esit else "ESIT DEGIL (KUSUR)"))
    return esit


def main():
    sha_bas = _sha(ARAC)
    A = _yukle_arama()
    with open(URUNLER, encoding="utf-8") as f:
        katalog = json.load(f)
    with open(ARAC, encoding="utf-8") as f:
        metin = f.read()

    sonuc = {ad: f(A, katalog) for ad, f in EKSENLER}
    sonuc["KONTROL"] = eksen_kontrol(A)
    print()
    sonuc["M1"] = _mutant("M1 (Wacaco iki kumeden cikti)", metin, HEDEF_SATIRI, "",
                          {"A1", "A2", "A3", "A4", "A5"}, katalog, adet=2)
    sonuc["M2"] = _mutant("M2 (model varyant kontrolu sustu)", metin,
                          "        sebep = marka_varyanti_sebebi(ad, oge.get(ad))\n",
                          "        sebep = None if ad == \"model\" else "
                          "marka_varyanti_sebebi(ad, oge.get(ad))\n",
                          {"A3"}, katalog)
    sonuc["KONTROL-MUTANT"] = _mutant("KONTROL-MUTANT (UYUM_YIL_EN_ERKEN -1)", metin,
                                      "UYUM_YIL_EN_ERKEN = 1900", "UYUM_YIL_EN_ERKEN = 1899",
                                      set(), katalog)
    sha_son = _sha(ARAC)
    sonuc["SHA"] = sha_bas == sha_son
    print("SHA arama.py bas=%s son=%s %s" % (sha_bas[:12], sha_son[:12],
                                             "AYNI" if sonuc["SHA"] else "DEGISTI (KUSUR)"))
    print()
    gecen = sum(1 for v in sonuc.values() if v)
    print("SONUC: %s — gecen %d · kalan %d · iddia %d"
          % ("YESIL" if gecen == len(sonuc) else "KIRMIZI", gecen, len(sonuc) - gecen,
             len(sonuc)))
    sys.exit(0 if gecen == len(sonuc) else 1)


if __name__ == "__main__":
    main()
