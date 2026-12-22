#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""BOS YAYIN KAPISI — ana sayfa / site haritasi / urun sayfalari BOS GOVDEYLE yayina cikmaz.

    python3 tools/bos-yayin-kapisi.py --artefakt _site     # yayin ONCESI (build isi, BLOKLAR)
    python3 tools/bos-yayin-kapisi.py --canli              # yayin SONRASI (deploy isi, olcer)
    python3 tools/bos-yayin-kapisi.py --kendini-test       # tools/bos-yayin-kapisi-test.py

OLCULEN OLAY (13 Ara 2026, Pages 49141804332): dagitim "basarili" bitti (18:11:52Z) ama canli
`/index.html`, `sitemap.xml` ve bir kisim `/urun/<id>/` 200 + 0 BAYT govde verdi; ayni artefakt
yeniden dagitilinca (18:29:06Z) duzeldi. 17 dakika boyunca arama motoru bos sayfa ve bos site
haritasi okudu. Artefaktin kendisi SAGLAMDI: bosluk dagitim katmanindaydi.

IKI KOL — ikisi de ayni soruyu sorar ("govde bos mu"), farkli YERDE:
  --artefakt  Yuklenecek klasoru olcer. Bos/eksik ana sayfa, site haritasi ya da urun sayfasi
              varsa rc=1 -> build isi kirmizi -> dagitim HIC baslamaz -> canli eski surumde kalir.
  --canli     Dagitimdan sonra canli adresleri olcer (ana sayfa, site haritasi, haritadan secilen
              ornek urun sayfalari). Bos govde KALICIYSA rc=1: deploy isi ayni artefakti BIR KEZ
              daha dagitir (13 Ara'da elle yapilan onarim). 200 disi cevap / ag hatasi BOS sayilmaz
              (rc=2 OLCULEMEDI): gecici ariza yuzunden yeniden dagitim tetiklenmez.

CIKIS: 0 dolu · 1 BOS · 2 OLCULEMEDI. Hicbir yere YAZMAZ.
`PRUVO_K80_IC_KOSUM` ortaminda (push kapisi adimi temiz agacta kosturur; ne `_site` ne ag vardir)
kendi kabul testini kosar ve onun rc'sini doner — adim "olculmeden" gecmez.
"""

import argparse
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request

TOOLS = os.path.dirname(os.path.abspath(__file__))
SITE = "https://pruvo3d.com"
GOVDE_ASGARI_BAYT = 512            # tools/yayin-kapisi.py SOFT-404 esigiyle AYNI sayi
ANA_SAYFA_ASGARI_BAYT = 10000
HARITA_ASGARI_LOC = 1000
URUN_ASGARI_SAYFA = 1000
ORNEK_URUN = 12
CANLI_ORNEK_URUN = 6
CANLI_DENEME = 3
CANLI_BEKLEME_SN = 8

DOLU, BOS, OLCULEMEDI = 0, 1, 2
_LOC_RE = re.compile(r"<loc>\s*([^<\s]+)\s*</loc>")


def _oku(yol):
    try:
        with open(yol, "rb") as f:
            return f.read()
    except OSError:
        return None


def html_dolu(govde, asgari=GOVDE_ASGARI_BAYT, kanonik=False):
    """Govde gercek bir HTML sayfasi mi: asgari boyut + <title + </html> (+ istenirse kanonik)."""
    if govde is None or len(govde) < asgari:
        return False
    if b"<title" not in govde or b"</html>" not in govde:
        return False
    return (b'rel="canonical"' in govde) if kanonik else True


def harita_dolu(govde):
    """Site haritasi dolu mu: <urlset + en az HARITA_ASGARI_LOC adres."""
    if govde is None or b"<urlset" not in govde:
        return False
    return govde.count(b"<loc>") >= HARITA_ASGARI_LOC


def esit_aralikli(liste, n):
    """Listeden bas/son dahil esit aralikli n ornek (deterministik)."""
    if len(liste) <= n:
        return list(liste)
    return [liste[round(i * (len(liste) - 1) / (n - 1))] for i in range(n)]


def artefakt_olc(kok):
    """Yuklenecek klasorde bos/eksik govde ara. Doner: kusur listesi (bos = saglam)."""
    kusur = []
    if not os.path.isdir(kok):
        return ["yayin klasoru yok: %s" % kok]
    if not html_dolu(_oku(os.path.join(kok, "index.html")), ANA_SAYFA_ASGARI_BAYT):
        kusur.append("ana sayfa (index.html) yok / bos / %d bayttan kucuk" % ANA_SAYFA_ASGARI_BAYT)
    if not harita_dolu(_oku(os.path.join(kok, "sitemap.xml"))):
        kusur.append("sitemap.xml yok / bos / %d adresten az" % HARITA_ASGARI_LOC)
    urun_kok = os.path.join(kok, "urun")
    sayfalar, kucuk = [], []
    if os.path.isdir(urun_kok):
        with os.scandir(urun_kok) as it:
            for e in it:
                if not e.is_dir():
                    continue
                yol = os.path.join(e.path, "index.html")
                try:
                    boyut = os.stat(yol).st_size
                except OSError:
                    kucuk.append(e.name)
                    continue
                sayfalar.append(yol)
                if boyut < GOVDE_ASGARI_BAYT:
                    kucuk.append(e.name)
    if len(sayfalar) < URUN_ASGARI_SAYFA:
        kusur.append("urun sayfasi sayisi %d (< %d)" % (len(sayfalar), URUN_ASGARI_SAYFA))
    if kucuk:
        kusur.append("govdesi %d bayttan kucuk / eksik urun sayfasi: %d (ornek: %s)"
                     % (GOVDE_ASGARI_BAYT, len(kucuk), ", ".join(sorted(kucuk)[:3])))
    for yol in esit_aralikli(sorted(sayfalar), ORNEK_URUN):
        if not html_dolu(_oku(yol), kanonik=True):
            kusur.append("urun sayfasi govdesi eksik (title/kanonik/kapanis): %s"
                         % os.path.relpath(yol, kok))
    return kusur


def _getir(url):
    """(durum, govde) — ag hatasinda (None, None). 200 disi HTTP durumunda (durum, None)."""
    istek = urllib.request.Request(url, headers={"User-Agent": "pruvo-bos-yayin-kapisi",
                                                 "Cache-Control": "no-cache"})
    try:
        with urllib.request.urlopen(istek, timeout=30) as c:
            return c.status, c.read()
    except urllib.error.HTTPError as e:
        return e.code, None
    except Exception:
        return None, None


def canli_olc(getir=_getir, bekle=time.sleep, deneme=CANLI_DENEME):
    """Canli govdeleri olc. Doner: (hukum, satirlar). BOS yalniz TUM denemelerde 200 + bos ise."""
    satirlar = []

    def olc(url, dolu_mu):
        """DOLU / BOS / OLCULEMEDI — bir adres icin (gecici bosluk tekrar denenir)."""
        sinif = OLCULEMEDI
        for i in range(deneme):
            durum, govde = getir(url)
            if durum == 200 and govde is not None:
                if dolu_mu(govde):
                    return DOLU, govde
                sinif = BOS
            elif sinif != BOS:
                sinif = OLCULEMEDI
            if i + 1 < deneme:
                bekle(CANLI_BEKLEME_SN)
        return sinif, None

    sonuc = []
    s, _ = olc(SITE + "/", lambda g: html_dolu(g, ANA_SAYFA_ASGARI_BAYT))
    sonuc.append(s)
    satirlar.append("ana-sayfa=%s" % ("DOLU", "BOS", "OLCULEMEDI")[s])
    s, harita = olc(SITE + "/sitemap.xml", harita_dolu)
    sonuc.append(s)
    satirlar.append("site-haritasi=%s" % ("DOLU", "BOS", "OLCULEMEDI")[s])
    urunler = []
    if harita is not None:
        metin = harita.decode("utf-8", "replace")
        urunler = [u for u in _LOC_RE.findall(metin) if u.startswith(SITE + "/urun/")]
    for url in esit_aralikli(urunler, CANLI_ORNEK_URUN):
        s, _ = olc(url, lambda g: html_dolu(g, kanonik=True))
        sonuc.append(s)
        satirlar.append("urun=%s %s" % (("DOLU", "BOS", "OLCULEMEDI")[s], url[len(SITE):]))
    if BOS in sonuc:
        return BOS, satirlar
    if OLCULEMEDI in sonuc or not urunler:
        return OLCULEMEDI, satirlar
    return DOLU, satirlar


def _kendini_test():
    return subprocess.call([sys.executable, os.path.join(TOOLS, "bos-yayin-kapisi-test.py")])


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--artefakt", metavar="KLASOR")
    ap.add_argument("--canli", action="store_true")
    ap.add_argument("--olculemedi-gecer", action="store_true", dest="olculemedi_gecer",
                    help="--canli: OLCULEMEDI rc=0 doner (yalniz BOS kirmizi; yeniden dagitim "
                         "yalniz olculmus bos govdede tetiklensin)")
    ap.add_argument("--kendini-test", action="store_true", dest="kendini_test")
    a = ap.parse_args()
    if a.kendini_test or os.environ.get("PRUVO_K80_IC_KOSUM"):
        return _kendini_test()
    if a.artefakt:
        kusur = artefakt_olc(a.artefakt)
        for k in kusur:
            print("BOS: " + k)
        print("BOS_YAYIN_KAPISI kol=artefakt KUSUR=%d HUKUM=%s"
              % (len(kusur), "KIRMIZI" if kusur else "YESIL"))
        return BOS if kusur else DOLU
    if a.canli:
        hukum, satirlar = canli_olc()
        for s in satirlar:
            print(s)
        print("BOS_YAYIN_KAPISI kol=canli HUKUM=%s" % ("DOLU", "BOS", "OLCULEMEDI")[hukum])
        if hukum == OLCULEMEDI and a.olculemedi_gecer:
            print("OLCULEMEDI: yeniden dagitim TETIKLENMEZ; hukum yayin isindeki canli olcumde.")
            return DOLU
        return hukum
    ap.print_usage()
    return OLCULEMEDI


if __name__ == "__main__":
    sys.exit(main())
