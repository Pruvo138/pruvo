#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/bos-yayin-kapisi.py kabul testi — sahte yayin klasoru + sahte canli; ag YOK, canliya YAZMAZ.

IDDIALAR
  A1 saglam sahte klasor                      -> kusur 0
  A2 ana sayfa 0 bayt                         -> KIRMIZI (13 Ara sinifi: bos govde)
  A3 sitemap.xml 0 bayt                       -> KIRMIZI
  A4 sitemap var ama adres sayisi az          -> KIRMIZI
  A5 bir urun sayfasi 0 bayt (ornek DISINDA)  -> KIRMIZI (tam tarama: ornekleme kacirmaz)
  A6 urun sayfasi dolu ama kapanis (</html>) yok -> KIRMIZI
  A6b urun sayfasi dolu ama kanonik yok       -> KIRMIZI
  A7 klasor yok                               -> KIRMIZI (sessiz yesil yok)
  A8 arac alt sureci: bos ana sayfada rc=1, saglamda rc=0 (build adiminin gordugu rc)
  C1 canli hepsi dolu                         -> DOLU
  C2 ana sayfa 200 + 0 bayt (kalici)          -> BOS
  C3 site haritasi 200 + 0 bayt               -> BOS
  C4 ornek urun sayfasi 200 + 0 bayt          -> BOS
  C5 ilk deneme bos, ikincide dolu            -> DOLU (gecici bosluk yeniden dagitim tetiklemez)
  C6 503 / ag hatasi                          -> OLCULEMEDI (BOS degil)
  K1 deploy.yml'de bloklayan cagri (`--artefakt _site`) TEK ve ETKILI
  K2-K4 ayni metnin bellekteki bozuk kopyalari (continue-on-error · `|| true` · satir silindi) -> ETKISIZ
  M1-M4 mutantlar (bellekte): boyut esigi 0 · harita esigi 0 · tam tarama kapali · 503'u BOS say
"""

import importlib.util
import os
import subprocess
import sys
import tempfile

TOOLS = os.path.dirname(os.path.abspath(__file__))
ARAC = os.path.join(TOOLS, "bos-yayin-kapisi.py")
_spec = importlib.util.spec_from_file_location("bos_yayin_kapisi", ARAC)
K = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(K)

SAYFA = ("<!doctype html><html><head><title>Ornek</title>"
         '<link rel="canonical" href="https://pruvo3d.com/urun/x/"></head><body>'
         + "x" * 1200 + "</body></html>").encode()
ANA = ("<!doctype html><html><head><title>Ana</title></head><body>" + "y" * 12000
       + "</body></html>").encode()


def harita(n):
    return ("<urlset>" + "".join("<url><loc>https://pruvo3d.com/urun/u%05d/</loc></url>" % i
                                 for i in range(n)) + "</urlset>").encode()


def klasor_kur(kok, urun=1100, ana=ANA, hrt=None, ozel=None):
    with open(os.path.join(kok, "index.html"), "wb") as f:
        f.write(ana)
    with open(os.path.join(kok, "sitemap.xml"), "wb") as f:
        f.write(harita(urun) if hrt is None else hrt)
    for i in range(urun):
        d = os.path.join(kok, "urun", "u%05d" % i)
        os.makedirs(d)
        with open(os.path.join(d, "index.html"), "wb") as f:
            f.write((ozel or {}).get(i, SAYFA))


def artefakt_vakalari():
    s = []

    def kusur(**kw):
        with tempfile.TemporaryDirectory(prefix="bos-yayin-test-") as kok:
            klasor_kur(kok, **kw)
            return K.artefakt_olc(kok)

    s.append(("A1", kusur() == []))
    s.append(("A2", any("ana sayfa" in k for k in kusur(ana=b""))))
    s.append(("A3", any("sitemap" in k for k in kusur(hrt=b""))))
    s.append(("A4", any("sitemap" in k for k in kusur(hrt=harita(10)))))
    s.append(("A5", any("kucuk / eksik urun sayfasi: 1" in k for k in kusur(ozel={537: b""}))))
    s.append(("A6", any("govdesi eksik" in k for k in
                        kusur(ozel={0: b"<html><title>x</title>" + b"z" * 2000}))))
    s.append(("A6b", any("govdesi eksik" in k for k in
                         kusur(ozel={0: b"<html><title>x</title>" + b"z" * 2000 + b"</html>"}))))
    s.append(("A7", K.artefakt_olc(os.path.join(tempfile.gettempdir(), "bos-yayin-olmayan-yol"))
              != []))
    return s


def canli_vakalari():
    s = []
    hrt = harita(1200)

    def sahte(ozel=None, sira=None):
        sayac = {}

        def getir(url):
            sayac[url] = sayac.get(url, 0) + 1
            if sira and url in sira:
                dizi = sira[url]
                return dizi[min(sayac[url] - 1, len(dizi) - 1)]
            if ozel and url in ozel:
                return ozel[url]
            if url == K.SITE + "/":
                return 200, ANA
            if url == K.SITE + "/sitemap.xml":
                return 200, hrt
            return 200, SAYFA
        return getir

    def olc(**kw):
        return K.canli_olc(getir=sahte(**kw), bekle=lambda sn: None)[0]

    s.append(("C1", olc() == K.DOLU))
    s.append(("C2", olc(ozel={K.SITE + "/": (200, b"")}) == K.BOS))
    s.append(("C3", olc(ozel={K.SITE + "/sitemap.xml": (200, b"")}) == K.BOS))
    s.append(("C4", olc(ozel={K.SITE + "/urun/u00000/": (200, b"")}) == K.BOS))
    s.append(("C5", olc(sira={K.SITE + "/": [(200, b""), (200, ANA)]}) == K.DOLU))
    s.append(("C6", olc(ozel={K.SITE + "/": (503, None)}) == K.OLCULEMEDI
              and olc(ozel={K.SITE + "/sitemap.xml": (None, None)}) == K.OLCULEMEDI))
    return s


def alt_surec_vakasi():
    def rc(**kw):
        with tempfile.TemporaryDirectory(prefix="bos-yayin-test-") as kok:
            klasor_kur(kok, **kw)
            ortam = {k: v for k, v in os.environ.items() if k != "PRUVO_K80_IC_KOSUM"}
            return subprocess.run([sys.executable, ARAC, "--artefakt", kok], env=ortam,
                                  capture_output=True, text=True).returncode
    return [("A8", rc(ana=b"") == 1 and rc() == 0)]


ADIM_KOMUT = "run: python3 tools/bos-yayin-kapisi.py --artefakt _site"
DEPLOY_YML = os.path.join(TOOLS, os.pardir, ".github", "workflows", "deploy.yml")


def artefakt_adimi_bloklar(metin):
    """deploy.yml metninde BLOKLAYAN cagri (`--artefakt _site`) TEK ve ETKILI mi?
    Etkisiz sayilan: satir yok / birden cok · `|| true` eki · adimda `continue-on-error`
    ya da `if: false`. (Is akisi kapisinin beyan tablosu bu araci dosya duzeyinde muaf
    tuttugu icin bloklayan cagrinin sessizce oldurulmesini BU iddia yakalar.)"""
    satirlar = metin.splitlines()
    yer = [i for i, s in enumerate(satirlar) if s.strip() == ADIM_KOMUT]
    if len(yer) != 1:
        return False
    i = yer[0]
    girinti = len(satirlar[i]) - len(satirlar[i].lstrip())
    bas = i
    while bas > 0 and not satirlar[bas].lstrip().startswith("- "):
        bas -= 1
    son = i + 1
    while son < len(satirlar):
        s = satirlar[son]
        if s.strip() and (s.lstrip().startswith("- ") or len(s) - len(s.lstrip()) < girinti):
            break
        son += 1
    adim = [s.strip() for s in satirlar[bas:son] if not s.strip().startswith("#")]
    return not any(s.startswith("continue-on-error") or s.startswith("if: false")
                   or "|| true" in s for s in adim)


def kablo_vakalari():
    with open(DEPLOY_YML, encoding="utf-8") as f:
        asil = f.read()
    satir = "        " + ADIM_KOMUT
    return [("K1", artefakt_adimi_bloklar(asil)),
            ("K2", satir in asil and not artefakt_adimi_bloklar(
                asil.replace(satir, "        continue-on-error: true\n" + satir, 1))),
            ("K3", satir in asil and not artefakt_adimi_bloklar(
                asil.replace(satir, satir + " || true", 1))),
            ("K4", satir in asil and not artefakt_adimi_bloklar(asil.replace(satir, "", 1)))]


def tum_vakalar():
    return artefakt_vakalari() + canli_vakalari()


def mutantlar():
    """(ad, uygula, geri_al, beklenen_dusen)"""
    asil = {"g": K.GOVDE_ASGARI_BAYT, "a": K.ANA_SAYFA_ASGARI_BAYT, "h": K.HARITA_ASGARI_LOC,
            "html": K.html_dolu, "stat": K.os.stat}

    def geri():
        K.GOVDE_ASGARI_BAYT, K.ANA_SAYFA_ASGARI_BAYT = asil["g"], asil["a"]
        K.HARITA_ASGARI_LOC, K.html_dolu = asil["h"], asil["html"]

    def m1():
        K.html_dolu = lambda govde, asgari=0, kanonik=False: govde is not None

    def m2():
        K.HARITA_ASGARI_LOC = 0


    def m3():
        K.GOVDE_ASGARI_BAYT = 0

    def m4():
        eski = asil["html"]
        K.html_dolu = lambda govde, asgari=K.GOVDE_ASGARI_BAYT, kanonik=False: (
            eski(govde, asgari, False))
    return [("M1 html govde olcumu yok", m1, geri, "A2"),
            ("M2 harita adres esigi 0", m2, geri, "A4"),
            ("M3 tam tarama esigi 0 (0 bayt urun sayfasi gecer)", m3, geri, "A5"),
            ("M4 kanonik aranmaz", m4, geri, "A6b")]


def main():
    sonuc = tum_vakalar() + alt_surec_vakasi() + kablo_vakalari()
    dusen = [ad for ad, ok in sonuc if not ok]
    for ad, ok in sonuc:
        print("%s %s" % ("GECTI" if ok else "DUSTU", ad))
    olen = 0
    liste = mutantlar()
    for ad, uygula, geri, beklenen in liste:
        uygula()
        try:
            md = [a for a, ok in tum_vakalar() if not ok]
        finally:
            geri()
        oldu = beklenen in md
        olen += 1 if oldu else 0
        print("%s %s -> dusen: %s" % ("OLDU" if oldu else "YASADI", ad, ",".join(md) or "YOK"))
    rc = 1 if dusen or olen != len(liste) else 0
    print("BOS_YAYIN_TEST VAKA=%d/%d MUTANT=%d/%d rc=%d"
          % (len(sonuc) - len(dusen), len(sonuc), olen, len(liste), rc))
    return rc


if __name__ == "__main__":
    sys.exit(main())
