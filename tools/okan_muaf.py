#!/usr/bin/env python3
"""okan_muaf.py — Okan 3 Ara 2026 geri yukleme emrinin ADLI muafiyet listesi (TEK kaynak).

Okan 3 Ara 2026 emri: ata lisansiyla kaldirilan urunlerin HEPSI geri yuklenir (kapsam 614;
`4bea1533c` ile Okan'in kendi onayiyla silinen 2 urun HARIC); toplu silme YALNIZ Okan
penceresiyle. Kimlik listesi `tools/okan-geri-yukleme-3ara.json`dadir.

Tuketiciler (kapi GEVSETILMEZ — yalniz listede ADI gecen kimlik muaf, liste disi aynen RED):
  * tools/denetim-kapisi.py   — auto_sil + dedup.sil (SILME eksenleri; `ihlal` muaf DEGIL)
  * tools/ata-lisans-kapisi.py — ata zinciri hukmu MUAF-OKAN-3ARA olarak etiketlenir
    (asil hukum `asil_durum`da GORUNUR kalir)

Kural: dosya YOKSA muafiyet BOS (daha siki = guvenli); dosya BOZUKSA ValueError (sessiz-bos
muafiyet yok, cagiran kapi coker). Test kendini-testi: tools/okan-muaf-test.py.
"""
import json
import os

YOL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "okan-geri-yukleme-3ara.json")
DAYANAK = "Okan 3 Ara 2026 emri (adli muafiyet)"


def idler(yol=None):
    yol = yol or YOL
    if not os.path.exists(yol):
        return frozenset()
    with open(yol, encoding="utf-8") as f:
        veri = json.load(f)
    liste = veri.get("idler") if isinstance(veri, dict) else None
    if (not isinstance(liste, list) or not liste
            or not all(isinstance(x, str) and x.strip() for x in liste)):
        raise ValueError("okan muafiyet listesi bozuk (%s): 'idler' bos olmayan dizge "
                         "listesi olmali" % yol)
    return frozenset(liste)
