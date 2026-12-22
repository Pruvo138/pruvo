#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SIPARIS HUNISI — D1'deki siparis satirlarindan odeme hunisini SAYIYLA basar (salt-okuma).

    python3 tools/siparis-huni-olc.py --baslangic 2026-12-09 --bitis 2026-12-22
    python3 tools/siparis-huni-olc.py --baslangic 2026-12-16 --bitis 2026-12-18 --urun-deseni discovery-2
    python3 tools/siparis-huni-olc.py --d1-json <wrangler --json cevabi>     # test kolu

NE OLCER: pencere icindeki siparis satirlarinin durum x odeme yontemi dagilimi, odenmeyenlerin
sinifi (terk / kart reddi / inceleme / bekleyen), urun toplami kovasina gore odenme orani ve
tahsilat icinde kargonun payi. `--urun-deseni` verilirse kalem kimligi o deseni tasiyan
siparislerin deneme dizisi (gun-saat, durum, tutar) ayrica basilir.

NE OLCEMEZ (D1'de IZI YOK — sessizce sifir sanilmasin):
  * /baslat'a HIC ulasmayan ya da /baslat'in 400/403 ile reddettigi deneme satir DOGURMAZ.
    Satir, odeme saglayicisinin sayfasi hazirlandiktan sonra yazilir.
  * Odeme saglayicisinin hata KODU D1'e yazilmaz (yalniz Worker loguna); burada gorunen
    yalniz sonuc sinifidir.

GIZLILIK: ad / telefon / e-posta / adres kolonlari HIC secilmez; siparis numarasi basilmaz.
D1'e YAZMAZ. Sorgu tek SELECT'tir.

CIKIS: 0 olculdu · 2 arguman · 3 OLCULEMEDI (D1 / sekil).
"""

import argparse
import datetime as _dt
import importlib.util
import json
import os
import sys

TOOLS = os.path.dirname(os.path.abspath(__file__))

ALANLAR = ("tarih", "durum", "tutar_kurus", "kargo_kurus", "odeme_yontemi",
           "tokenli", "odeme_kimlikli", "durum_gecmisi", "urunler")

SQL = ("SELECT tarih, durum, tutar_kurus, kargo_kurus, odeme_yontemi, "
       "CASE WHEN token IS NULL THEN 0 ELSE 1 END AS tokenli, "
       "CASE WHEN iyzico_odeme_id IS NULL OR iyzico_odeme_id = '' THEN 0 ELSE 1 END AS odeme_kimlikli, "
       "durum_gecmisi, urunler FROM siparisler WHERE tarih >= {bas} AND tarih < {bit} ORDER BY tarih")

ODENMIS = ("odendi", "uretimde", "kargolandi", "tamamlandi")
KOVALAR = ((0, 50000, "<500 TL"), (50000, 100000, "500-999 TL"),
           (100000, 250000, "1000-2499 TL"), (250000, 10 ** 12, ">=2500 TL (kargo 0)"))


class SekilHatasi(Exception):
    pass


def _gun(g):
    try:
        return _dt.datetime.strptime(g or "", "%Y-%m-%d").date().isoformat()
    except (TypeError, ValueError):
        return None


def _satirlar_coz(raw):
    """wrangler `d1 execute --json` zarf listesi -> satir listesi (sekil disi -> SekilHatasi)."""
    if isinstance(raw, dict):
        raw = [raw]
    if not isinstance(raw, list) or not raw:
        raise SekilHatasi("D1 cevabi bos ya da liste degil")
    satirlar = []
    for zarf in raw:
        if not isinstance(zarf, dict) or not isinstance(zarf.get("results"), list):
            raise SekilHatasi("D1 zarfi 'results' listesi tasimiyor")
        for s in zarf["results"]:
            if not isinstance(s, dict) or not set(ALANLAR) <= set(s):
                raise SekilHatasi("D1 satiri beklenen alanlari tasimiyor")
            satirlar.append(s)
    return satirlar


def _d1_modulu():
    yol = os.path.join(TOOLS, "d1-sync.py")
    spec = importlib.util.spec_from_file_location("d1_sync_huni", yol)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _json(metin, varsayilan):
    try:
        v = json.loads(metin) if metin else varsayilan
    except (TypeError, ValueError):
        return varsayilan
    return v if isinstance(v, type(varsayilan)) else varsayilan


def sinif(s):
    """Satir -> huni sinifi (kapali kume)."""
    d = s.get("durum") or ""
    if d in ODENMIS:
        return "odenmis"
    if d == "iptal":
        terk = any(isinstance(g, dict) and g.get("s") == "terk"
                   for g in _json(s.get("durum_gecmisi"), []))
        return "terk (odeme sayfasi acildi, odeme yok)" if terk else "iptal (elle)"
    return {"basarisiz": "kart reddi / basarisiz", "incele": "inceleme",
            "bekliyor": "bekliyor (kart, sonuc yok)",
            "havale-bekliyor": "havale bekliyor"}.get(d, "diger:" + d[:20])


def _kalem_idleri(s):
    return sorted(str(k.get("id") or "") for k in _json(s.get("urunler"), [])
                  if isinstance(k, dict))


def _yuzde(a, b):
    return "%.0f%%" % (100.0 * a / b) if b else "-"


def rapor(satirlar, desen=None):
    cik = []
    n = len(satirlar)
    cik.append("SATIR=%d" % n)
    # 1) durum x yontem
    sayim = {}
    for s in satirlar:
        k = (sinif(s), s.get("odeme_yontemi") or "?")
        sayim[k] = sayim.get(k, 0) + 1
    for (sn, y), c in sorted(sayim.items(), key=lambda kv: (-kv[1], kv[0])):
        cik.append("SINIF %-44s %-7s %d" % (sn, y, c))
    od = [s for s in satirlar if sinif(s) == "odenmis"]
    cik.append("ODENMIS=%d ODENMEYEN=%d ODENME_ORANI=%s" % (len(od), n - len(od), _yuzde(len(od), n)))
    # 2) urun toplami kovasi
    for alt, ust, ad in KOVALAR:
        kova = [s for s in satirlar if alt <= int(s.get("tutar_kurus") or 0) < ust]
        ko = [s for s in kova if sinif(s) == "odenmis"]
        cik.append("KOVA %-22s satir=%d odenmis=%d oran=%s" % (ad, len(kova), len(ko), _yuzde(len(ko), len(kova))))

    # 3) kargo payi
    def pay(kume):
        urun = sum(int(s.get("tutar_kurus") or 0) for s in kume)
        kargo = sum(int(s.get("kargo_kurus") or 0) for s in kume)
        return kargo, urun + kargo

    for ad, kume in (("TUM", satirlar), ("ODENMIS", od),
                     ("ODENMEYEN", [s for s in satirlar if sinif(s) != "odenmis"])):
        kargo, toplam = pay(kume)
        kargolu = sum(1 for s in kume if int(s.get("kargo_kurus") or 0) > 0)
        cik.append("KARGO_PAYI %-9s kargolu_satir=%d/%d kargo=%d TL tahsilat=%d TL pay=%s"
                   % (ad, kargolu, len(kume), kargo // 100, toplam // 100, _yuzde(kargo, toplam)))
    # 4) ayni sepet tekrar denemesi (kisi DEGIL: kalem kimlik kumesi ekseni)
    sepet = {}
    for s in satirlar:
        sepet.setdefault(tuple(_kalem_idleri(s)), []).append(s)
    tekrar = {k: v for k, v in sepet.items() if len(v) > 1}
    cik.append("AYNI_SEPET_TEKRAR sepet=%d satir=%d (kalem kumesi ayni olan satirlar; kisi ekseni degil)"
               % (len(tekrar), sum(len(v) for v in tekrar.values())))
    # 5) desen
    if desen:
        d = desen.lower()
        hedef = [s for s in satirlar if any(d in i.lower() for i in _kalem_idleri(s))]
        cik.append("DESEN=%s SATIR=%d ODENMIS=%d" % (desen, len(hedef),
                                                    sum(1 for s in hedef if sinif(s) == "odenmis")))
        for s in hedef:
            cik.append("  %s %-7s %-40s urun=%d TL kargo=%d TL kalem=%d"
                       % ((s.get("tarih") or "")[:16], s.get("odeme_yontemi") or "?", sinif(s),
                          int(s.get("tutar_kurus") or 0) // 100, int(s.get("kargo_kurus") or 0) // 100,
                          len(_kalem_idleri(s))))
    return cik


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--baslangic", metavar="YYYY-MM-DD")
    ap.add_argument("--bitis", metavar="YYYY-MM-DD", help="haric (bu gunun 00:00 UTC'sine dek)")
    ap.add_argument("--urun-deseni", dest="desen", default=None)
    ap.add_argument("--d1-json", dest="d1_json", default=None, help="test kolu: wrangler --json cevabi")
    a = ap.parse_args()
    try:
        if a.d1_json:
            with open(a.d1_json, encoding="utf-8") as f:
                satirlar = _satirlar_coz(json.load(f))
        else:
            bas, bit = _gun(a.baslangic), _gun(a.bitis)
            if not bas or not bit or bas >= bit:
                print("HUNI=OLCULEMEDI sebep=GUN-BICIMI")
                return 2
            d1 = _d1_modulu()
            satirlar = _satirlar_coz(d1.sorgu(SQL.format(bas=d1.q(bas), bit=d1.q(bit))))
            print("PENCERE=%s..%s (bitis haric, UTC) KAYNAK=D1(canli,salt-okuma)" % (bas, bit))
    except SekilHatasi as e:
        print("HUNI=OLCULEMEDI sebep=D1-SEKIL (%s)" % str(e)[:60])
        return 3
    except BaseException as e:                       # SystemExit dahil: sessiz olme yok
        print("HUNI=OLCULEMEDI sebep=D1 (%s)" % str(e)[:120].replace("\n", " "))
        return 3
    for s in rapor(satirlar, a.desen):
        print(s)
    print("HUNI=OLCULDU")
    return 0


if __name__ == "__main__":
    sys.exit(main())
