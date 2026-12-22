#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/siparis-huni-olc.py kabul testi — GERCEK wrangler zarfiyla (ortak fikstur), ag YOK.

    python3 tools/siparis-huni-olc-test.py

IDDIALAR (aracin CIKTISI olculur — alt surec, --d1-json kolu):
  V1 siniflar: odenmis / terk (gecmiste s=terk) / elle iptal / kart reddi / havale bekliyor ayrisir
  V2 ODENMIS / ODENMEYEN sayisi ve oran
  V3 kova: <500 TL ve 500-999 TL satir/odenmis sayilari
  V4 kargo payi ODENMEYEN kumesinde dogru (kargo / (urun+kargo))
  V5 --urun-deseni yalniz o kalemi tasiyan satirlari ve odenmis sayisini basar
  V6 ciktida musteri alani / siparis numarasi YOK (fiksture bilerek konan isaret metni sizmaz)
  V7 zarf 'results' tasimiyorsa OLCULEMEDI rc=3 (sessiz sifir yok)
  V8 beklenen alan eksikse OLCULEMEDI rc=3
  M1 arac kaynagi: SELECT'te musteri_ kolonu YOK ve tek ifade (';' yok)
"""

import json
import os
import subprocess
import sys
import tempfile

TOOLS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TOOLS)
import d1_zarf_fikstur                                   # noqa: E402  (ortak gercek zarf)

ARAC = os.path.join(TOOLS, "siparis-huni-olc.py")
ISARET = "SIZMAMALI-ISARET"


def satir(tarih, durum, tutar, kargo, yontem="kart", gecmis="", kalem="ornek-urun"):
    return {"tarih": tarih, "durum": durum, "tutar_kurus": tutar, "kargo_kurus": kargo,
            "odeme_yontemi": yontem, "tokenli": 0 if yontem == "havale" else 1,
            "odeme_kimlikli": 1 if durum == "odendi" else 0, "durum_gecmisi": gecmis,
            "urunler": json.dumps([{"id": kalem, "baslik": "Ornek", "adet": 1}]),
            # araca GITMEMESI gereken alanlar (SELECT'te yok; fikstur sizinti tuzagi):
            "musteri_ad": ISARET, "siparis_no": ISARET}


SATIRLAR = [
    satir("2026-12-10T08:00:00Z", "odendi", 30000, 25000),
    satir("2026-12-10T09:00:00Z", "kargolandi", 80000, 25000, kalem="discovery-2-ornek"),
    satir("2026-12-11T09:00:00Z", "iptal", 20000, 25000, gecmis=json.dumps([{"d": "iptal", "s": "terk"}])),
    satir("2026-12-11T10:00:00Z", "iptal", 22000, 25000, gecmis=json.dumps([{"d": "iptal"}])),
    satir("2026-12-12T10:00:00Z", "basarisiz", 60000, 25000, kalem="discovery-2-ornek"),
    satir("2026-12-12T11:00:00Z", "havale-bekliyor", 45000, 25000, yontem="havale"),
]


def kos(govde_metni, *ek):
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
        f.write(govde_metni)
        yol = f.name
    try:
        p = subprocess.run([sys.executable, ARAC, "--d1-json", yol] + list(ek),
                           capture_output=True, text=True)
        return p.returncode, p.stdout
    finally:
        os.unlink(yol)


def main():
    s = []
    rc, cikti = kos(d1_zarf_fikstur.zarf_metni(SATIRLAR), "--urun-deseni", "discovery-2")
    satirlar = cikti.splitlines()

    def var(parca):
        return any(parca in " ".join(x.split()) for x in satirlar)

    s.append(("V1", rc == 0 and var("SINIF odenmis kart 2")
              and var("SINIF terk (odeme sayfasi acildi, odeme yok) kart 1")
              and var("SINIF iptal (elle) kart 1") and var("SINIF kart reddi / basarisiz kart 1")
              and var("SINIF havale bekliyor havale 1")))
    s.append(("V2", var("ODENMIS=2 ODENMEYEN=4 ODENME_ORANI=33%")))
    s.append(("V3", var("KOVA <500 TL satir=4 odenmis=1 oran=25%")
              and var("KOVA 500-999 TL satir=2 odenmis=1 oran=50%")))
    # odenmeyen: urun 200+220+600+450=1470 TL, kargo 4x250=1000 TL -> 1000/2470 = %40
    s.append(("V4", var("KARGO_PAYI ODENMEYEN kargolu_satir=4/4 kargo=1000 TL tahsilat=2470 TL pay=40%")))
    s.append(("V5", var("DESEN=discovery-2 SATIR=2 ODENMIS=1")))
    s.append(("V6", ISARET not in cikti and "siparis_no" not in cikti))
    rc7, c7 = kos(json.dumps([{"success": True, "meta": {}}]))
    s.append(("V7", rc7 == 3 and "HUNI=OLCULEMEDI" in c7))
    eksik = [dict(SATIRLAR[0])]
    del eksik[0]["kargo_kurus"]
    rc8, c8 = kos(d1_zarf_fikstur.zarf_metni(eksik))
    s.append(("V8", rc8 == 3 and "HUNI=OLCULEMEDI" in c8))
    with open(ARAC, encoding="utf-8") as f:
        kaynak = f.read()
    sql = kaynak.split('SQL = (', 1)[1].split('ODENMIS = ', 1)[0]
    s.append(("M1", "musteri_" not in sql and ";" not in sql and sql.count("SELECT") == 1))

    dusen = [ad for ad, ok in s if not ok]
    for ad, ok in s:
        print("%s %s" % ("GECTI" if ok else "DUSTU", ad))
    if dusen:
        print(cikti)
    print("SIPARIS_HUNI_TEST IDDIA=%d/%d rc=%d" % (len(s) - len(dusen), len(s), 1 if dusen else 0))
    return 1 if dusen else 0


if __name__ == "__main__":
    sys.exit(main())
