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


def _liste(yol, anahtar, zorunlu):
    yol = yol or YOL
    if not os.path.exists(yol):
        return frozenset()
    with open(yol, encoding="utf-8") as f:
        veri = json.load(f)
    if not isinstance(veri, dict):
        raise ValueError("okan muafiyet listesi bozuk (%s): kok sozluk degil" % yol)
    if anahtar not in veri and not zorunlu:
        return frozenset()
    liste = veri.get(anahtar)
    if (not isinstance(liste, list) or not liste
            or not all(isinstance(x, str) and x.strip() for x in liste)):
        raise ValueError("okan muafiyet listesi bozuk (%s): '%s' bos olmayan dizge "
                         "listesi olmali" % (yol, anahtar))
    return frozenset(liste)


def idler(yol=None):
    """Geri yuklenen 614 kimlik (SILME eksenleri muafiyeti)."""
    return _liste(yol, "idler", zorunlu=True)


def gorselsiz_idler(yol=None):
    """Okan 3 Ara penceresi ("5'ini de yayinla"): YALNIZ gorselsiz ihlalinden muaf 3 kimlik.
    `idler`in ALT kumesi olmak ZORUNDA (geri yukleme disi urune gorselsiz muafiyeti YOK)."""
    g = _liste(yol, "gorselsiz_idler", zorunlu=False)
    disarida = g - idler(yol)
    if disarida:
        raise ValueError("gorselsiz_idler geri yukleme listesi DISINDA kimlik tasiyor: %s"
                         % sorted(disarida))
    return g


OLCUSUZ_YOL = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                           "okan-olcusuz-28ara.json")
OLCUSUZ_DAYANAK = "Okan 28 Ara 2026 emri: Ölçüsüz ekle (adli muafiyet)"


def olcusuz_idler(yol=None):
    """Okan 28 Ara 2026 ("Ölçüsüz ekle"): YALNIZ olcu satiri ekseninden muaf 28 kimlik.
    3 Ara listesinden AYRI dosya: lisans/maket/dedup/ihlal eksenleri bu kimliklerde AYNEN
    isler. Tuketiciler: denetim-kapisi (kapi 3 olcu) + parti-kontrol (madde 8)."""
    return _liste(yol or OLCUSUZ_YOL, "idler", zorunlu=True)
