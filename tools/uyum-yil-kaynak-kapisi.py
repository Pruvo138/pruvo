#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""KABUL — otomobil/motosiklet uyumunda KAYNAKSIZ yil YAZILMAZ.

  python3 tools/uyum-yil-kaynak-kapisi.py \
      --taban <git-ref> --hedef <git-ref|DOSYA> \
      --defter <defter.jsonl> [--defter <defter2.jsonl> ...]

NEDEN VAR (Okan, 3 Ara 2026): bir urunun "2005-2011 Ford Focus" gibi yazilmis
aciklamasi, o yil araliginin GERCEKTEN o arac modeline uydugunun KAYNAGINI gostermeli.
Kaynaksiz yil, musterinin aracini TESPIT edip urunu ALMAMASINA yol acar (guven kaybi).
Bu kapi, DALDA YENI eklenen her yil jetonunun ayni id'li bir kaynak satiriyla
KAPSANMASINI zorunlu kilar; kapsanmayan (id, yil) KIRMIZI'dir.

SOZLESME
  --taban <git-ref>   urunler.json bu ref'ten okunur  (`git show <ref>:urunler.json`)
  --hedef <git-ref>   ayni sekil; VAR OLAN BIR DOSYA YOLU ise dosyadan okunur
  --defter <jsonl>    kaynak defteri (birden fazla olabilir). Satir bicimi:
                       {"id": str, "yil": str, "kaynak": str}
                       — `kaynak` `http://` veya `https://` ile baslamali ve
                         nokta iceren bir HOST tasimali ("kitap: ..." YETMEZ).

OLCULEME
  1) Hedef `aciklama` metnindeki yil jetonlari:  \\b(19[5-9]\\d|20[0-4]\\d)\\b
     — coklu kume (bir yil birden kez geciyorsa TEK sayilir).
  2) Taban'da AYNI id'de bulunan yil jetonlari dusulur -> kalanlar YENI yil.
     Tabanda o id YOKSA id'nin TUM yillari yeni sayilir.
  3) Bir yeni yil, ayni id'li bir defter satirinda `yil` metninin ICINDE ayni 4 hane
     geciyorsa ("2012-2019" -> 2012 ve 2019) ve o satirin `kaynak`'i gecerli bicimdeyse
     KAPSANIR.

CIKTI
  Kapsanmayan her (id, yil) icin:  KAYNAKSIZ id=<id> yil=<yyyy>
  Son satir:
    SONUC=YESIL yeni_yil=<n> kapsanan=<n>      (rc 0)   n = yeni (id, yil) CIFT sayisi
    SONUC=KIRMIZI kaynaksiz=<n>                 (rc 1)
    SONUC=OLCULEMEDI sebep=<...>                (rc 2)   fail-closed: YESIL DEGIL
  OLCULEMEDI: bozuk JSONL satiri, okunamayan ref, eksik/bozuk dosya, defter YOK.

YALNIZ stdlib. AĞ ÇAĞRISI YOK (URL'nin canlılığı ölçülmez, YALNIZ biçimi ölçülür).
`git show`, CALISMA DIZINININ deposuna göre yorumlanır (test sahte repo kullanır).
urunler.json YALNIZCA OKUNUR; bu kapi HİÇBİR veri dosyasına YAZMAZ.
"""
import argparse
import json
import os
import re
import subprocess
import sys
from collections import Counter

sys.dont_write_bytecode = True
TOOLS = os.path.dirname(os.path.abspath(__file__))
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)
from git_ortami import git_ortami  # noqa: E402

YIL_DESEN = re.compile(r"\b(19[5-9]\d|20[0-4]\d)\b")
KAYNAK_DESEN = re.compile(r"^https?://([^/?#\s]+)")
OLCULEMEDI_RC = 2


class Olculemedi(Exception):
    """Kapinin OLCULEMEDI (fail-closed) durumu: rc=2, YESIL DEGIL."""


def kaynak_gecerli(kaynak):
    """kaynak 'http(s)://' ile baslar VE nokta iceren bir host'a sahip olmali."""
    m = KAYNAK_DESEN.match(kaynak.strip())
    host = m.group(1) if m else ""
    return bool(m) and "." in host


def yil_gecer(yil_metin, yil):
    """`yil` metninde ayni 4 hane geciyor mu? ("2012-2019" -> 2012 ve 2019)."""
    if not isinstance(yil_metin, str):
        return False
    return re.search(r"(?<!\d)" + re.escape(yil) + r"(?!\d)", yil_metin) is not None


def id_eslesiyor(satir, pid):
    """Defter satiri, urunle ayni id'yi mi tasiyor?"""
    return str(satir.get("id", "")).strip() == str(pid).strip()


def satir_kapsar(satir, pid, yil):
    """Bu defter satiri (pid, yil) ciftini kapsiyor mu?"""
    if not id_eslesiyor(satir, pid):
        return False
    if not yil_gecer(satir.get("yil", ""), yil):
        return False
    return kaynak_gecerli(satir.get("kaynak", ""))


def git_show_urunler(ref):
    """`git show <ref>:urunler.json` -> ham metin. Okunamazsa Olculemedi."""
    try:
        p = subprocess.run(["git", "show", "%s:urunler.json" % ref],
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           env=git_ortami())
    except OSError as e:
        raise Olculemedi("git calistirilamadi: %s" % e)
    if p.returncode != 0:
        hata = p.stderr.decode("utf-8", "replace").strip().splitlines()
        raise Olculemedi("okunamayan ref: %s (%s)" % (ref, hata[-1] if hata else "bilinmiyor"))
    return p.stdout.decode("utf-8", "replace")


def urunleri_coz(metin, etiket):
    """JSON -> urun listesi. Kok tipi dizi olmali; kayitlar dict olmali."""
    try:
        veri = json.loads(metin)
    except ValueError as e:
        raise Olculemedi("%s JSON okunamadi: %s" % (etiket, e))
    if not isinstance(veri, list):
        raise Olculemedi("%s kok tipi dizi degil: %s" % (etiket, type(veri).__name__))
    for kayit in veri:
        if not isinstance(kayit, dict):
            raise Olculemedi("%s icinde gecersiz kayit (sozluk degil)" % etiket)
    return veri


def yillari_uret(urunler):
    """id -> yil jetonlari COKLU KUMESI (Counter): mevcut bir yilin yanina ayni yili
    kaynaksiz EKLEMEK de yeni jetondur (KraL 3 Ara; tekil kume bunu kacirirdi)."""
    harita = {}
    for kayit in urunler:
        pid = kayit.get("id")
        if not isinstance(pid, str) or not pid:
            continue
        aciklama = kayit.get("aciklama")
        if not isinstance(aciklama, str):
            continue
        harita.setdefault(pid, Counter()).update(YIL_DESEN.findall(aciklama))
    return harita


def defter_oku(yollar):
    """JSONL defter(ler)ini satirlar listesine cevirir. Bozuk satir -> Olculemedi."""
    satirlar = []
    for yol in yollar:
        # `isfile` /dev/null'u (karakter aygiti) elerdi; spec BOS defter olarak /dev/null
        # kabul edilmesini istiyor -> varlik yeterli, okuma hatası ayrica yakalanir.
        if not os.path.exists(yol):
            raise Olculemedi("defter dosyasi yok: %s" % yol)
        try:
            with open(yol, "r", encoding="utf-8") as f:
                ham = f.read()
        except OSError as e:
            raise Olculemedi("defter okunamadi: %s (%s)" % (yol, e))
        for no, satir in enumerate(ham.splitlines(), 1):
            if not satir.strip():
                continue
            try:
                kayit = json.loads(satir)
            except ValueError as e:
                raise Olculemedi("bozuk JSONL satiri: %s:%d (%s)" % (yol, no, e))
            if not isinstance(kayit, dict):
                raise Olculemedi("gecersiz JSONL satiri (nesne degil): %s:%d" % (yol, no))
            for alan in ("id", "yil", "kaynak"):
                if alan not in kayit:
                    raise Olculemedi("eksik alan '%s': %s:%d" % (alan, yol, no))
                if not isinstance(kayit[alan], str):
                    raise Olculemedi("alan '%s' metin degil: %s:%d" % (alan, yol, no))
            satirlar.append(kayit)
    return satirlar


def _okan_muaf_idleri():
    import okan_muaf                     # TEK kaynak liste (tools/okan_muaf.py)
    return okan_muaf.idler()


def okan_muaf_ayir(kaynaksiz, muaf, taban_ids):
    """Okan 3 Ara 2026 geri yukleme emri: listede ADI gecen VE tabanda OLMAYAN (yani bu
    dalda GERI YUKLENEN) kimligin yillari git gecmisindeki govdeden AYNEN gelir -> adli
    muaf, GORUNUR basilir. Tabanda zaten var olan kimlige sonradan eklenen yil MUAF DEGIL
    (sonraki her parti kaynak ister). Doner: (kaynaksiz_kalan, okan_muaf)."""
    kalan, ayrilan = [], []
    for pid, yil in kaynaksiz:
        if pid in muaf and pid not in taban_ids:
            ayrilan.append((pid, yil))
        else:
            kalan.append((pid, yil))
    return kalan, ayrilan


def kapi(taban, hedef, defterler):
    """(rc, ...) -> hüküm. 0=YESIL, 1=KIRMIZI."""
    if not taban:
        raise Olculemedi("taban verilmedi")
    if not hedef:
        raise Olculemedi("hedef verilmedi")
    if not defterler:
        raise Olculemedi("defter verilmedi")

    taban_urunler = urunleri_coz(git_show_urunler(taban), "taban %s" % taban)

    if os.path.isfile(hedef):
        try:
            with open(hedef, "r", encoding="utf-8") as f:
                hedef_metin = f.read()
        except OSError as e:
            raise Olculemedi("hedef okunamadi: %s (%s)" % (hedef, e))
        hedef_etiket = "hedef %s" % hedef
    else:
        hedef_metin = git_show_urunler(hedef)
        hedef_etiket = "hedef %s" % hedef
    hedef_urunler = urunleri_coz(hedef_metin, hedef_etiket)

    base = yillari_uret(taban_urunler)
    hedef_yillari = yillari_uret(hedef_urunler)
    satirlar = defter_oku(defterler)

    yeni_sayi = 0
    kapsanan_sayi = 0
    kaynaksiz = []
    for pid in sorted(hedef_yillari):
        yillar = hedef_yillari[pid]
        yeni = yillar - base.get(pid, Counter())
        for yil, adet in sorted(yeni.items()):
            yeni_sayi += adet
            if any(satir_kapsar(s, pid, yil) for s in satirlar):
                kapsanan_sayi += adet
            else:
                kaynaksiz.append((pid, yil))

    kaynaksiz, okan_muaf = okan_muaf_ayir(
        kaynaksiz, _okan_muaf_idleri(), {k.get("id") for k in taban_urunler})
    for pid, yil in sorted(okan_muaf):
        print("MUAF_OKAN_3ARA id=%s yil=%s" % (pid, yil))
    for pid, yil in sorted(kaynaksiz):
        print("KAYNAKSIZ id=%s yil=%s" % (pid, yil))
    if kaynaksiz:
        print("SONUC=KIRMIZI kaynaksiz=%d" % len(kaynaksiz))
        return 1
    print("SONUC=YESIL yeni_yil=%d kapsanan=%d" % (yeni_sayi, kapsanan_sayi))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Otomobil/motosiklet uyumunda kaynaksiz yil yazilmasini engeller.")
    ap.add_argument("--taban", default="", help="urunler.json okunacak git ref (taban)")
    ap.add_argument("--hedef", default="", help="git ref veya VAR OLAN dosya yolu (hedef)")
    ap.add_argument("--defter", action="append", default=[],
                    help="kaynak defteri (JSONL); birden fazla verilebilir")
    args = ap.parse_args(argv)
    try:
        return kapi(args.taban, args.hedef, args.defter)
    except Olculemedi as e:
        print("SONUC=OLCULEMEDI sebep=%s" % e)
        return OLCULEMEDI_RC


if __name__ == "__main__":
    sys.exit(main())
