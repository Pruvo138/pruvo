#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""FIYAT DILIM KURALI — katalogda SAYAR; istenirse `duzelt.py --toplu` icin ISLEM DOSYASI uretir.

    python3 tools/fiyat-dilim-kuru.py                          # kuru kosum (ana kopya)
    python3 tools/fiyat-dilim-kuru.py --katalog YOL
    python3 tools/fiyat-dilim-kuru.py --islem-dosyasi YOL      # + toplu islem dosyasi yazar

KURAL (22 Ara 2026 karari; katalogdaki `fiyat` = taban = PLA fiyati):
    300 TL'nin alti      -> 450 TL
    300 - 699 TL         -> x1,50
    700 - 999 TL         -> x1,30, en az 1.050 TL (29 Ara 2026 karari; yalniz yeni eklenen urunde)
    1.000 - 2.199 TL     -> x1,20, en az 1.300 TL (ayni karar)
    2.200 TL ve uzeri    -> ayni, en az 2.640 TL (ayni karar)
Sonuc en yakin tam TL'ye yuvarlanir, yarim yukari (699 -> 1.048,5 -> 1.049): katalog fiyat alani
tam TL tasir. Parantezli ek ("300 TL (30 cm)") korunur. Diger malzemeler tabana KATSAYIYLA
baglidir (secenekler.js); taban degisince oran kendiliginden korunur — bu arac onlara dokunmaz.
Boy farki (`boy_secenekleri[].fark_tl`) kurala DAHIL DEGILDIR, aynen kalir.

BU ARAC KATALOGA YAZMAZ. Yazim tek mesru yoldan yapilir:
    python3 tools/duzelt.py --toplu <islem-dosyasi>

🔴 KURAL IDEMPOTENT DEGILDIR (450 -> 675): ikinci uygulama fiyatlari bir kez daha artirir.
Koruma: katalogda 300 TL'nin altinda fiyatli urun KALMAMISSA (kuralin biraktigi iz) islem
dosyasi URETILMEZ, cikis 3 (`ZATEN_UYGULANMIS`).

Cikis: 0 olculdu · 2 katalog okunamadi · 3 zaten uygulanmis (islem dosyasi istenmisti).
"""

import argparse
import json
import os
import re
import sys
from fractions import Fraction

TOOLS = os.path.dirname(os.path.abspath(__file__))
_FIYAT_RE = re.compile(r"^(\d+) TL( \(.+\))?$")

DILIMLER = (            # (alt dahil, ust haric, ad, carpan ya da None = sabit TABAN_YENI)
    (0, 300, "300 alti -> 450", None),
    (300, 700, "300-699 x1,50", Fraction(3, 2)),
    (700, 1000, "700-999 x1,30", Fraction(13, 10)),
    (1000, 2200, "1000-2199 x1,20", Fraction(6, 5)),
    (2200, 10 ** 9, "2200+ ayni", Fraction(1, 1)),
)
TABAN_YENI = 450
# (eski tutar bu esikte ya da ustundeyse, yeni fiyatin alt siniri): dilim gecisinde pahali parca ucuza
# cikmasin (29 Ara 2026). Boya gore fiyatlanan urunun capalari da ayni sinirdan gecer.
ALT_SINIRLAR = ((700, 1050), (1000, 1300), (2200, 2640))
IZ_ESIGI = 300          # kural uygulanmis katalogda bu tutarin altinda fiyat kalmaz


def ana_katalog():
    """Worktree'den kosulsa da urun verisinin TEK kopyasi ana depodadir."""
    kok = os.path.dirname(TOOLS)
    isaret = os.sep + ".claude" + os.sep + "worktrees" + os.sep
    if isaret in kok:
        kok = kok.split(isaret)[0]
    return os.path.join(kok, "urunler.json")


def yeni_fiyat(eski):
    """Tam TL eski taban -> (dilim adi, yuvarlanmamis yeni fiyat Fraction)."""
    for alt, ust, ad, carpan in DILIMLER:
        if alt <= eski < ust:
            yeni = Fraction(TABAN_YENI) if carpan is None else eski * carpan
            return ad, max([yeni] + [Fraction(t) for esik, t in ALT_SINIRLAR if eski >= esik])
    raise ValueError(eski)


def tam_tl(kesir):
    """En yakin tam TL, yarim yukari."""
    return int((kesir * 2 + 1) // 2)


def _ayristir(fiyat):
    """Katalog fiyat metni -> (tam TL, parantezli ek ya da '') | None."""
    m = _FIYAT_RE.match(fiyat if isinstance(fiyat, str) else "")
    if not m:
        return None
    return int(m.group(1)), (m.group(2) or "")


def yeni_fiyat_metni(fiyat):
    """Katalog fiyat metni -> yeni metin. Ayristirilamayan/bos fiyat icin None."""
    a = _ayristir(fiyat)
    if a is None:
        return None
    _ad, yeni = yeni_fiyat(a[0])
    return "%d TL%s" % (tam_tl(yeni), a[1])


def yeni_konfigur(konfigur):
    """Boya gore fiyatlanan urunun (`konfigur.fiyatCapalari` = [[boy, PLA fiyati], [boy, PLA
    fiyati]]) capa FIYATLARINA ayni kurali uygular; boylar ve diger alanlar AYNEN kalir.
    Degisiklik yoksa ya da capa yapisi beklenen bicimde degilse None.

    Neden: bu urunlerde `fiyat` = capa-1 fiyatidir (uretec bunu dogrular) ve tahsil edilen
    tutar capalardan hesaplanir — yalniz `fiyat` degisseydi sayfa yeni, odeme eski tutari
    soylerdi. Iki capa arasi DOGRUSAL kalir (ara boylarda kuralin basamaklari olusmaz)."""
    if not isinstance(konfigur, dict):
        return None
    capalar = konfigur.get("fiyatCapalari")
    if not (isinstance(capalar, list) and len(capalar) == 2 and
            all(isinstance(c, list) and len(c) == 2 and isinstance(c[1], int)
                and not isinstance(c[1], bool) for c in capalar)):
        return None
    yeni_capa = [[c[0], tam_tl(yeni_fiyat(c[1])[1])] for c in capalar]
    if yeni_capa == capalar:
        return None
    if capalar[0] != capalar[1] and not yeni_capa[0][1] < yeni_capa[1][1]:
        return None                       # artan olma kosulu bozulurdu -> dokunma (olcumde sayilir)
    yeni = dict(konfigur)
    yeni["fiyatCapalari"] = yeni_capa
    return yeni


def islemler(urunler):
    """duzelt.py --toplu islem listesi: yalniz DEGISEN alanlar (fiyat; capali urunde konfigur)."""
    cikti = []
    for p in urunler:
        yeni = yeni_fiyat_metni(p.get("fiyat"))
        if yeni is not None and yeni != p.get("fiyat"):
            cikti.append({"id": p.get("id"), "alan": "fiyat", "deger": yeni})
        yk = yeni_konfigur(p.get("konfigur"))
        if yk is not None:
            cikti.append({"id": p.get("id"), "alan": "konfigur", "deger": yk})
    return cikti


def capa_uyumsuz(urunler):
    """Kural SONRASI `fiyat` != capa-1 kalacak urun id'leri (0 olmali; yayin oncesi olculur)."""
    kotu = []
    for p in urunler:
        k = p.get("konfigur")
        if not (isinstance(k, dict) and isinstance(k.get("fiyatCapalari"), list)):
            continue
        yk = yeni_konfigur(k) or k
        yf = _ayristir(yeni_fiyat_metni(p.get("fiyat")) or p.get("fiyat"))
        try:
            capa1 = yk["fiyatCapalari"][0][1]
        except (IndexError, TypeError, KeyError):
            kotu.append(p.get("id"))
            continue
        if yf is None or yf[0] != capa1:
            kotu.append(p.get("id"))
    return kotu


def uygulanmis_mi(urunler):
    """Kuralin izi: ayristirilabilen fiyatlarin HICBIRI IZ_ESIGI altinda degil (ve en az biri var)."""
    tutarlar = [a[0] for a in (_ayristir(p.get("fiyat")) for p in urunler) if a is not None]
    return bool(tutarlar) and min(tutarlar) >= IZ_ESIGI


def olc(urunler):
    dilim = {ad: {"n": 0, "eski": 0, "yeni": 0} for _, _, ad, _ in DILIMLER}
    fiyatsiz, bicim_disi, kusuratli, farkli, ekli = [], [], 0, 0, 0
    eskiler = []
    for p in urunler:
        f = p.get("fiyat")
        if f in (None, ""):
            fiyatsiz.append(p.get("id"))
            continue
        a = _ayristir(f)
        if a is None:
            bicim_disi.append("%s=%r" % (p.get("id"), f))
            continue
        eski = a[0]
        ad, yeni = yeni_fiyat(eski)
        d = dilim[ad]
        d["n"] += 1
        d["eski"] += eski
        d["yeni"] += tam_tl(yeni)
        if yeni.denominator != 1:
            kusuratli += 1
        if a[1]:
            ekli += 1
        if p.get("boy_secenekleri"):
            farkli += 1
        eskiler.append(eski)
    ters = []
    for (alt, ust, ad, carpan), (alt2, _u2, ad2, carpan2) in zip(DILIMLER, DILIMLER[1:]):
        esik_yeni = alt2 * carpan2            # ust dilimin tabaninin yeni fiyati
        if carpan is None:
            n = sum(1 for e in eskiler if alt <= e < ust and TABAN_YENI > esik_yeni)
        else:
            n = sum(1 for e in eskiler if alt <= e < ust and e * carpan > esik_yeni)
        ters.append((ad, ad2, n, esik_yeni))
    return dilim, fiyatsiz, bicim_disi, kusuratli, farkli, ters, len(eskiler), ekli


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--katalog", default=None)
    ap.add_argument("--islem-dosyasi", default=None, dest="islem_dosyasi",
                    help="duzelt.py --toplu icin islem listesini bu yola yazar (kataloga YAZMAZ)")
    ap.add_argument("--deneme-katalogu", default=None, dest="deneme_katalogu",
                    help="kural uygulanmis bir KOPYA yazar (dal agacinda deneme icin; ana kopyaya "
                         "yazmayi REDDEDER — gercek yazim duzelt.py'dendir)")
    a = ap.parse_args()
    yol = a.katalog or ana_katalog()
    if a.deneme_katalogu and os.path.realpath(a.deneme_katalogu) == os.path.realpath(ana_katalog()):
        print("FIYAT_DILIM=RED sebep=deneme kopyasi ana kataloga yazilamaz")
        return 2
    try:
        with open(yol, encoding="utf-8") as f:
            urunler = json.load(f)
    except (OSError, ValueError) as e:
        print("FIYAT_DILIM=OLCULEMEDI sebep=%s" % str(e)[:80])
        return 2
    dilim, fiyatsiz, bicim_disi, kusuratli, farkli, ters, n, ekli = olc(urunler)
    print("KATALOG=%d FIYATLI=%d FIYATSIZ=%d BICIM_DISI=%d PARANTEZ_EKLI=%d"
          % (len(urunler), n, len(fiyatsiz), len(bicim_disi), ekli))
    for _, _, ad, _ in DILIMLER:
        d = dilim[ad]
        if d["n"]:
            print("DILIM %-18s urun=%-6d eski_ort=%7.1f yeni_ort=%7.1f"
                  % (ad, d["n"], d["eski"] / d["n"], d["yeni"] / d["n"]))
        else:
            print("DILIM %-18s urun=0" % ad)
    top_eski = sum(d["eski"] for d in dilim.values())
    top_yeni = sum(d["yeni"] for d in dilim.values())
    if n:
        print("ORTALAMA eski=%.1f yeni=%.1f fark=%+.1f%%"
              % (top_eski / n, top_yeni / n, 100.0 * (top_yeni - top_eski) / top_eski))
    for ad, ad2, k, esik in ters:
        print("TERS_DONEN %-18s -> %-18s urun=%d (ust dilimin taban yeni fiyati %s TL'yi gecen)"
              % (ad, ad2, k, float(esik)))
    print("KUSURATLI_SONUC=%d (tam TL'ye yuvarlanan; ornek 699 x1,5 = 1048,5 -> 1049)" % kusuratli)
    print("VARYANT_FARKLI=%d (boy_secenekleri fark_tl tasiyan urun; fark_tl kurala DAHIL DEGIL)" % farkli)
    for b in bicim_disi[:5]:
        print("BICIM_DISI %s" % b)
    isl = islemler(urunler)
    kotu = capa_uyumsuz(urunler)
    print("DEGISECEK_URUN=%d ISLEM=%d CAPALI_URUN_ISLEMI=%d CAPA_UYUMSUZ=%d"
          % (len({i["id"] for i in isl}), len(isl),
             sum(1 for i in isl if i["alan"] == "konfigur"), len(kotu)))
    for k in kotu[:5]:
        print("CAPA_UYUMSUZ %s" % k)
    if kotu and (a.islem_dosyasi or a.deneme_katalogu):
        print("FIYAT_DILIM=RED sebep=kural sonrasi fiyat ile capa-1 ayrisiyor (%d urun)" % len(kotu))
        return 2
    if a.islem_dosyasi:
        if uygulanmis_mi(urunler):
            print("FIYAT_DILIM=ZATEN_UYGULANMIS (%d TL altinda fiyat yok) — islem dosyasi URETILMEDI"
                  % IZ_ESIGI)
            return 3
        with open(a.islem_dosyasi, "w", encoding="utf-8") as f:
            json.dump(isl, f, ensure_ascii=False)
        print("ISLEM_DOSYASI=%s ISLEM=%d" % (a.islem_dosyasi, len(isl)))
    if a.deneme_katalogu:
        if uygulanmis_mi(urunler):
            print("FIYAT_DILIM=ZATEN_UYGULANMIS — deneme kopyasi URETILMEDI")
            return 3
        yeni = {(i["id"], i["alan"]): i["deger"] for i in isl}
        for p in urunler:
            for alan in ("fiyat", "konfigur"):
                if (p.get("id"), alan) in yeni:
                    p[alan] = yeni[(p.get("id"), alan)]
        with open(a.deneme_katalogu, "w", encoding="utf-8") as f:
            json.dump(urunler, f, ensure_ascii=False, indent=2)
            f.write("\n")
        print("DENEME_KATALOGU=%s" % a.deneme_katalogu)
    print("FIYAT_DILIM=OLCULDU (katalog degismedi)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
