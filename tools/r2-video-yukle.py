#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Urun reel'i (dikey mp4) + posteri R2 medya kovasina yukler — `reel` alaninin dosya yolu.

NEDEN AYRI ARAC (20 Ara 2026): `tools/r2-upload.py` GORSEL yukleyicisidir ve mp4'u BILEREK
reddeder (AVIF marka whitelist'i; `ftyp` tek basina kabul delili degildir — bkz
tools/r2-avif-mutasyon-test.py). O kapiyi gevsetmek gorsel yolunu fail-open'a cevirirdi.
Bu arac yalniz `videolar/` onekine yazar ve iki gövde tipini kabul eder:
  videolar/<ad>.mp4  -> ISO-BMFF `ftyp` + MP4 markasi (isom/iso2/mp41/mp42/avc1), <= VIDEO_TAVAN
  videolar/<ad>.jpg  -> poster; gorsel yukleyicisinin R1/R2 dogrulamasi (JPEG) AYNEN kullanilir

KAPILAR (gorsel yukleyicisiyle AYNI yon, fonksiyonlar oradan gelir — kopya YAZILMAZ):
  V1 anahtar kalibi: `videolar/[a-z0-9][a-z0-9-]*.(mp4|jpg)` disi RED (yazma oncesi).
  V2 govde: mp4 anahtarina mp4 markali govde, jpg anahtarina JPEG govde; aksi RED.
  V3 ezme: anahtar R2'de VARSA RED (r2-upload R6; --ezmeye-izin-ver YOK — yeni ad kullan).
  V4 yazma: kosullu PUT (IfNoneMatch) + S3 API readback boyut teyidi (r2-upload R4).

KULLANIM:
  python3 tools/r2-video-yukle.py [--kuru-prova] <yerel> <anahtar> [<yerel> <anahtar> ...]
Cikti: her basarili anahtar icin public URL satiri. Kabul testi: tools/urun-video-test.py (V).
"""
import importlib.util
import json
import os
import re
import sys

_TOOLS = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("_r2u", os.path.join(_TOOLS, "r2-upload.py"))
_r2u = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_r2u)

VIDEO_TAVAN = 20 * 1024 * 1024          # reel'ler 2-5 MB; 20 MB ustu yanlis dosyadir
MP4_MARKALARI = (b"isom", b"iso2", b"mp41", b"mp42", b"avc1")
ANAHTAR_RE = re.compile(r"^videolar/[a-z0-9][a-z0-9-]{0,150}\.(mp4|jpg)$")
KOD_RED = 3
KOD_EZME = _r2u.KOD_EZME


class VideoReddi(Exception):
    """V1/V2 ihlali: yazma YAPILMADI."""


def mp4_mu(data):
    """Govde MP4 mu: offset 4'te `ftyp` VE offset 8'de MP4 markasi (AVIF/HEIC/mov degil)."""
    return len(data) >= 12 and data[4:8] == b"ftyp" and data[8:12] in MP4_MARKALARI


def on_dogrula(data, key):
    """V1 + V2: ContentType dondurur; gecmezse VideoReddi (yukleme ONCESI)."""
    m = ANAHTAR_RE.match(key)
    if not m:
        raise VideoReddi("V1 red: %r anahtari videolar/<ad>.mp4|.jpg kalibinda degil" % key)
    if m.group(1) == "mp4":
        if len(data) < _r2u.MIN_BOYUT or len(data) > VIDEO_TAVAN:
            raise VideoReddi("V2 red: %s boyut %dB (%d..%d disi)"
                             % (key, len(data), _r2u.MIN_BOYUT, VIDEO_TAVAN))
        if not mp4_mu(data):
            raise VideoReddi("V2 red: %s govdesi MP4 degil (ftyp + isom/iso2/mp41/mp42/avc1 "
                             "markasi yok)" % key)
        return "video/mp4"
    try:
        tip = _r2u.on_dogrula(data, key)
    except ValueError as exc:
        raise VideoReddi("V2 red (poster): %s" % exc)
    if tip != "image/jpeg":
        raise VideoReddi("V2 red: %s poster govdesi JPEG degil (%s)" % (key, tip))
    return tip


def dogrula_ve_yukle(s3, bucket, key, data, var_mi, kuru_prova=False):
    """V1-V4. var_mi ENJEKTE edilir (agsiz test)."""
    tip = on_dogrula(data, key)
    if var_mi(key):
        raise _r2u.EzmeReddi("V3 red: %s R2'de ZATEN VAR — yazma YAPILMADI; yeni ad kullan "
                             "(or. %s)" % (key, _r2u._v2_onerisi(key)))
    if kuru_prova:
        print("KURU PROVA: YENI -> %s (%d B, %s) YAZILMADI" % (key, len(data), tip))
        return tip
    _r2u.kosullu_put(s3, bucket, key, data, tip, kosullu=True)
    _r2u.readback_dogrula(s3, bucket, key, len(data))
    return tip


def main(argv):
    kuru = "--kuru-prova" in argv
    ciftler = [a for a in argv if a != "--kuru-prova"]
    if not ciftler or len(ciftler) % 2:
        print("Kullanim: r2-video-yukle.py [--kuru-prova] <yerel> <anahtar> [...]",
              file=sys.stderr)
        return 1
    import boto3
    cfg = json.load(open(_r2u.CFG_PATH))
    s3 = boto3.client("s3", endpoint_url=cfg["endpoint"], aws_access_key_id=cfg["access_key"],
                      aws_secret_access_key=cfg["secret"], region_name="auto")
    var_mi = _r2u.s3_var_mi(s3, cfg["bucket"])
    for i in range(0, len(ciftler), 2):
        yerel, key = ciftler[i], ciftler[i + 1]
        with open(yerel, "rb") as f:
            data = f.read()
        try:
            dogrula_ve_yukle(s3, cfg["bucket"], key, data, var_mi, kuru_prova=kuru)
        except VideoReddi as exc:
            print(str(exc), file=sys.stderr)
            return KOD_RED
        except _r2u.EzmeReddi as exc:
            print(str(exc), file=sys.stderr)
            return KOD_EZME
        print(cfg["public_base"] + "/" + key)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
