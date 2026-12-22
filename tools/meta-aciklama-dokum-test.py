#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""META ACIKLAMA DOKUM KAPISI — arama sonucundaki tanitim satirina (meta description /
og:description / twitter:description) aciklamanin DOKUM satirlari girmez.

    python3 tools/meta-aciklama-dokum-test.py            # vakalar + katalog sayimi
    python3 tools/meta-aciklama-dokum-test.py --mutasyon # + bellekte mutantlar

NEDEN VAR (22 Ara 2026 olcumu): aciklamalara eklenen "- Model dosyasi: ..." / "- Uyum: ..."
satirlari sayfa govdesinde liste maddesidir. Meta aciklama aciklamanin ILK ~158 karakterinden
uretildigi icin, kisa aciklamali urunlerde bu satirlar tanitim satirinin icine dustu:
katalogda 3.565 urunun meta aciklamasinda dokum etiketi vardi. Onarim build.meta_kaynak():
meta, dokum satirlari CIKARILMIS metinden uretilir; govde / JSON-LD / feed degismez.

OLCULEN SEY SAYFA CIKTISIDIR: V5-V7 render_product'in urettigi HTML'i okur (fonksiyonun
kendisini degil) — sablon baska bir alandan beslenirse bu vakalar duser.

CIKIS: hepsi gecerse 0, biri duserse 1. Canli dosyaya YAZMAZ; mutantlar yalniz bellekte
(modul ozniteligi degistirilir, kosum sonunda geri konur).
"""

import argparse
import io
import json
import os
import re
import sys

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
sys.path.insert(0, TOOLS)
import build as B  # noqa: E402

DOKUM_RE = re.compile(r"(?:^|\s)-\s+(?:Model dosyası|Uyum)\s*:")
META_RE = {
    "description": re.compile(r'<meta\s+name="description"\s+content="([^"]*)"'),
    "og:description": re.compile(r'<meta\s+property="og:description"\s+content="([^"]*)"'),
    "twitter:description": re.compile(r'<meta\s+name="twitter:description"\s+content="([^"]*)"'),
}

KISA = ("Toyota Tundra için ek tahliye kulakçıklı tapa parçasıdır.\n"
        "- Model dosyası: 1 dosya, 1 parça (105,9 × 60,8 × 11,2 mm)\n"
        "- Uyum: Toyota Tundra; üretim yılı doğrulanamadı\n"
        "Yaklaşık dış ölçüler: 106 × 61 × 11 mm.")
YALNIZ_DOKUM = "- Model dosyası: 2 dosya, 3 parça\n- Uyum: Dacia Duster II"
DOKUMSUZ = "Dacia Duster II için bagaj kancası.\n- Malzeme: PETG\nYaklaşık dış ölçüler: 40 × 20 × 12 mm."


def _katalog():
    with io.open(os.path.join(ROOT, "urunler.json"), encoding="utf-8") as f:
        return json.load(f)


def _uretilen_meta(p):
    """render_product'in kullandigi AYNI secim: dalga-1 ise dalga-1 metni, degilse meta_desc."""
    d1 = B.baslik_meta_dalga1(p.get("id"), p.get("baslik") or "", p.get("kategori"),
                              p.get("aciklama") or "")
    return B.meta_desc(p) if d1 is None else d1[2]


def vakalar(urunler):
    """[(ad, gecti_mi, ayrinti)]"""
    s = []

    def ekle(ad, kosul, ayrinti=""):
        s.append((ad, bool(kosul), ayrinti))

    m = B.meta_desc({"aciklama": KISA})
    ekle("V1 kisa aciklamada meta dokum tasimaz", not DOKUM_RE.search(m), m)
    ekle("V2 dokum disi cumleler metada kalir",
         m.startswith("Toyota Tundra için ek tahliye") and "Yaklaşık dış ölçüler" in m, m)
    m3 = B.meta_desc({"aciklama": YALNIZ_DOKUM})
    ekle("V3 tamami dokum olan aciklamada meta bos kalmaz", len(m3) > 0, repr(m3))
    m4 = B.meta_desc({"aciklama": DOKUMSUZ})
    ekle("V4 baska liste maddesi (Malzeme) metadan cikarilmaz", "- Malzeme: PETG" in m4, m4)
    md = B._meta_dalga1(KISA, oneki="")
    ekle("V4b dalga-1 meta ureticisi de dokum tasimaz", not DOKUM_RE.search(md), md)

    # --- SAYFA CIKTISI: gercek katalogdan, aciklamasinin ilk 158 karakterine dokum dusen urun
    def _eski_meta_dokumlu(p):
        duz = re.sub(r"\s+", " ", (p.get("aciklama") or "")).strip()
        return bool(DOKUM_RE.search(duz[:158]))

    fikstur = next((p for p in urunler if _eski_meta_dokumlu(p)
                    and p.get("id") not in B.DALGA1_IDLER), None)
    if fikstur is None:
        ekle("V5 sayfa fiksturu (meta bolgesine dokum dusen urun) katalogda var", False,
             "katalogda boyle urun yok: vaka OLCULEMEDI, fiksturu elle guncelle")
    else:
        html = B.render_product(dict(fikstur), urunler, None)
        bulunan = {ad: (r.search(html).group(1) if r.search(html) else None)
                   for ad, r in META_RE.items()}
        ekle("V5 sayfada uc meta alani da var (%s)" % fikstur["id"],
             all(v is not None for v in bulunan.values()), str(bulunan)[:200])
        ekle("V6 sayfanin uc meta alaninda dokum yok",
             all(v is not None and not DOKUM_RE.search(v) for v in bulunan.values()),
             str(bulunan)[:300])
        ekle("V7 sayfa govdesi dokumu AYNEN tasir (desc-satir)",
             re.search(r'<div class="desc-satir">-\s+(?:Model dosyası|Uyum)\s*:', html) is not None)
        ekle("V8 JSON-LD description dokumu AYNEN tasir",
             re.search(r'"description":\s*"[^"]*-\s+(?:Model dosyası|Uyum)\s*:', html) is not None)

    # --- KATALOG SAYIMI: uretilen meta'da dokum kalan urun (tamami dokum olanlar haric)
    kalan, tamami_dokum = [], 0
    for p in urunler:
        if p.get("gizli"):
            continue
        meta = _uretilen_meta(p)
        if not DOKUM_RE.search(meta):
            continue
        satirlar = [ln for ln in (p.get("aciklama") or "").split("\n") if ln.strip()]
        if satirlar and all(B._META_DOKUM_SATIRI_RE.match(ln) for ln in satirlar):
            tamami_dokum += 1
            continue
        kalan.append(p.get("id"))
    ekle("V9 katalogda meta aciklamasinda dokum kalan urun = 0", not kalan,
         "KALAN=%d ornek=%s" % (len(kalan), kalan[:3]))
    print("KATALOG urun=%d META_DOKUMLU=%d TAMAMI_DOKUM=%d" % (len(urunler), len(kalan), tamami_dokum))
    return s


def _kos(urunler, sessiz=False):
    sonuc = vakalar(urunler)
    dusen = [ad for ad, ok, _ in sonuc if not ok]
    if not sessiz:
        for ad, ok, ayr in sonuc:
            print("%s %s%s" % ("GECTI" if ok else "DUSTU", ad, "" if ok else " | " + ayr))
    return sonuc, dusen


def mutasyon(urunler):
    """Her mutant ADLI en az bir vakayi dusurmeli. Mutasyon BELLEKTE: modul ozniteligi."""
    eski_kaynak, eski_re = B.meta_kaynak, B._META_DOKUM_SATIRI_RE

    def m1(a):  # onarim yok: eski davranis
        return re.sub(r"\s+", " ", a or "").strip()

    def m3(a):  # geri-dusus yok: tamami dokumse bos meta
        ham = a or ""
        return re.sub(r"\s+", " ", " ".join(
            ln for ln in ham.split("\n") if not eski_re.match(ln))).strip()

    mutantlar = [
        ("M1 meta_kaynak dokumu cikarmaz", "kaynak", m1, "V1"),
        ("M2 yalniz Model dosyasi cikarilir (Uyum kalir)", "re",
         re.compile(r"^\s*-\s+(?:Model dosyası)\s*:"), "V1"),
        ("M3 tamami dokumse bos meta", "kaynak", m3, "V3"),
        ("M4 her liste maddesi cikarilir (Malzeme de)", "re",
         re.compile(r"^\s*-\s+[^:]{2,28}:"), "V4 "),
    ]
    olen = 0
    try:
        for ad, tur, deger, beklenen in mutantlar:
            B.meta_kaynak, B._META_DOKUM_SATIRI_RE = eski_kaynak, eski_re
            if tur == "kaynak":
                B.meta_kaynak = deger
            else:
                B._META_DOKUM_SATIRI_RE = deger
            _sonuc, dusen = _kos(urunler, sessiz=True)
            oldu = any(d.startswith(beklenen) for d in dusen)
            olen += 1 if oldu else 0
            print("%s %s -> dusen: %s" % ("OLDU" if oldu else "YASADI", ad,
                                          ", ".join(d.split(" ")[0] for d in dusen) or "YOK"))
    finally:
        B.meta_kaynak, B._META_DOKUM_SATIRI_RE = eski_kaynak, eski_re
    return olen, len(mutantlar)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mutasyon", action="store_true")
    a = ap.parse_args()
    urunler = _katalog()
    sonuc, dusen = _kos(urunler)
    olen = toplam = 0
    if a.mutasyon:
        olen, toplam = mutasyon(urunler)
    rc = 1 if dusen or (a.mutasyon and olen != toplam) else 0
    print("META_ACIKLAMA_DOKUM VAKA=%d/%d MUTANT=%d/%d rc=%d"
          % (len(sonuc) - len(dusen), len(sonuc), olen, toplam, rc))
    return rc


if __name__ == "__main__":
    sys.exit(main())
