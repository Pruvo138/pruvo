#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tum sitede ucretsiz kargo kabul testi (agsiz).

Okan karari (22 Ara): kargo her tutarda ucretsiz. Bu test uc seyi olcer:
  K1  secenekler.js hesabi: kargoKurus(1/249999/250000/10000000) = 0, kargoBedavaKalanKurus(1) = 0
  K2  musteriye gorunen kaynaklarda "250 TL" / "2.500 TL" kargo ifadesi YOK
  K3  "Tüm ürünlerde ücretsiz kargo" seridi UC yuzeyin kaynaginda var:
      (a) site basligi (index.html #hgKargoMetinYazi), (b) sepet paneli (#cartKargoEsik,
      toplamin ustunde), (c) urun sayfasi fiyat blogu (tools/build.py KARGO_SERIT_HTML,
      fiyat_satiri icinden basilir)
  K4  ayni metin HER sayfanin en ustundeki yesil bantta (tools/build.py KARGO_BANT_HTML): dort
      sayfa sablonu + ana sayfanin yayin kopyasi + statik sayfalar
Mutant adimi (her kosuda): kaynak, IZOLE kopyada bozulur (en az 4 mutant); her mutant testi
KIRMIZI yakmali. Gercek agac degismez; kopya is bitince silinir.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOSYALAR = ("secenekler.js", "index.html", "tools/build.py", "tools/sayfalar.py",
            "tools/landing_hub_build.py", "tools/marka_model_build.py")
SERIT = "Tüm ürünlerde ücretsiz kargo"

NODE_BETIK = r"""
const path = process.argv[1];
require(path);
const S = globalThis.PRUVO_SECENEK;
const o = {
  k1: S.kargoKurus(1), k249999: S.kargoKurus(249999), k250000: S.kargoKurus(250000),
  k10m: S.kargoKurus(10000000), kalan1: S.kargoBedavaKalanKurus(1)
};
console.log(JSON.stringify(o));
"""

# Kargo/gonderim ile ayni satirda gecen esik/ucret ifadeleri (musteriye gorunen kaynak).
TUTAR = re.compile(r"(?:2\.?500|250)(?:,00)?\s*TL", re.IGNORECASE)
KARGO_SOZ = re.compile(r"kargo|gönderim|gonderim|ücretsiz|ucretsiz", re.IGNORECASE)
KALDI = re.compile(r"[Üü]cretsiz gönderime|TL (?:ve )?üzeri|altındaki siparişlerde", re.IGNORECASE)
YORUM = re.compile(r"^\s*(?:#|//|/\*|\*|<!--)")


def _oku(kok, rel):
    with open(os.path.join(kok, rel), encoding="utf-8") as f:
        return f.read()


def _k1(kok):
    hatalar = []
    try:
        c = subprocess.run(["node", "-e", NODE_BETIK, os.path.join(kok, "secenekler.js")],
                           capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as e:
        return ["K1 node kosamadi: %s" % e]
    if c.returncode != 0:
        return ["K1 node rc=%d: %s" % (c.returncode, c.stderr.strip()[-200:])]
    import json
    try:
        o = json.loads(c.stdout.strip().splitlines()[-1])
    except Exception as e:  # noqa: BLE001
        return ["K1 node ciktisi okunamadi: %s" % e]
    beklenen = {"k1": 0, "k249999": 0, "k250000": 0, "k10m": 0, "kalan1": 0}
    for ad, deger in beklenen.items():
        if o.get(ad) != deger:
            hatalar.append("K1 %s=%r (beklenen %r)" % (ad, o.get(ad), deger))
    return hatalar


def _k2(kok):
    hatalar = []
    for rel in ("index.html", "tools/build.py", "tools/sayfalar.py"):
        for no, satir in enumerate(_oku(kok, rel).splitlines(), 1):
            if YORUM.match(satir):
                continue
            if TUTAR.search(satir) and KARGO_SOZ.search(satir):
                hatalar.append("K2 %s:%d kargo tutar ifadesi: %s" % (rel, no, satir.strip()[:100]))
            elif KALDI.search(satir) and re.search(r"kargo|gönderim", satir, re.IGNORECASE):
                hatalar.append("K2 %s:%d esik/kalan ifadesi: %s" % (rel, no, satir.strip()[:100]))
    return hatalar


def _k3(kok):
    hatalar = []
    idx = _oku(kok, "index.html")
    if not re.search(r'id="hgKargoMetinYazi">\s*' + re.escape(SERIT) + r"\s*<", idx):
        hatalar.append("K3a baslik seridi yok (index.html #hgKargoMetinYazi)")
    m = re.search(r'id="cartKargoEsik">\s*' + re.escape(SERIT) + r"\s*<", idx)
    if not m:
        hatalar.append("K3b sepet seridi yok (index.html #cartKargoEsik)")
    elif idx.find('id="cartTotalRow"') != -1 and m.start() > idx.find('id="cartTotalRow"'):
        hatalar.append("K3b sepet seridi toplamin ALTINDA")
    if 'getElementById("cartKargoEsik").textContent' in idx:
        hatalar.append("K3b sepet seridi betikle eski metne eziliyor")
    if "Ücretsiz gönderim uygulandı" in idx or "cartKargoKalan" in idx:
        hatalar.append("K3b eski 'kalan' notu hala var")
    if 'kargo > 0 ? PRUVO_SECENEK.kurusMetni(kargo) : "Ücretsiz"' not in idx:
        hatalar.append("K3b sepet gonderim satiri 'Ücretsiz' gostermiyor")
    b = _oku(kok, "tools/build.py")
    for ad, sinif, kural in (("KARGO_SERIT_HTML", "kargo-serit", "K3c urun sayfasi seridi"),
                             ("KARGO_BANT_HTML", "kargo-bant", "K4a her sayfanin ustundeki bant")):
        tanim = re.search(r"^" + ad + r" = \((.*?)^\S", b, re.DOTALL | re.MULTILINE)
        if not tanim or ('class="%s"' % sinif) not in tanim.group(1) \
                or ("<span>" + SERIT + "</span></div>") not in tanim.group(1):
            hatalar.append("%s tanimi yok (build.py %s)" % (kural, ad))
    # K4 (22 Ara, Okan: "tum sayfalarda belirgin"): bant HER sayfa sablonunda `<header>`in hemen
    # ustunde; sablondan uretilmeyen ana sayfa + 4 statik sayfa kargo_bant_ekle ile alir.
    for rel, doldurma, adet in (("tools/build.py", "kargo_bant=KARGO_BANT_HTML,", 2),
                                ("tools/landing_hub_build.py", 'kargo_bant=ctx["KARGO_BANT_HTML"],', 1),
                                ("tools/marka_model_build.py", 'kargo_bant=ctx["KARGO_BANT_HTML"],', 1)):
        s = _oku(kok, rel)
        baslik = len(re.findall(r"^<header>$", s, re.MULTILINE))
        bantli = len(re.findall(r"^<body>\n\{kargo_bant\}\n<header>$", s, re.MULTILINE))
        if baslik != adet or bantli != baslik or s.count(doldurma) != baslik:
            hatalar.append("K4b %s: %d basligin %d tanesi bantli (beklenen %d), doldurma %d"
                           % (rel, baslik, bantli, adet, s.count(doldurma)))
    if "surumle_scriptler(kargo_bant_ekle(" not in b:
        hatalar.append("K4c ana sayfanin yayin kopyasi bandi almiyor (yayin_index)")
    if "yenilenmis = kargo_bant_ekle(" not in b:
        hatalar.append("K4d statik sayfalar bandi almiyor")
    fs = re.search(r"def fiyat_satiri\(.*?\n\n\n", b, re.DOTALL)
    if not fs or fs.group(0).count("KARGO_SERIT_HTML") < 2:
        hatalar.append("K3c fiyat_satiri iki dalda da seridi basmiyor")
    # K3e (22 Ara, canli olcum): 144 konfigurlu urun sayfasinda serit YOKTU — konfigur kolu fiyati
    # fiyat_satiri yardimcisiyla degil sablonun icinde basiyordu. Iddia: build.py'de fiyat blogunu
    # (`id="opsiyonFiyat"`) basan HER yer seridi de basar: ya fiyat_satiri(...) cagrisinin icindedir
    # ya da sablonda hemen ardindan `{kargo_serit}` gelir. Yeni bir fiyat sablonu seritsiz eklenirse yanar.
    fiyat_yerleri = [m.start() for m in re.finditer(r'<div class="opsiyon-fiyat" id="opsiyonFiyat">', b)]
    seritsiz = [y for y in fiyat_yerleri
                if "fiyat_satiri(" not in b[max(0, y - 160):y]
                and not re.match(r'[^\n]*\n\s*\{kargo_serit\}', b[y:y + 200])]
    if not fiyat_yerleri:
        hatalar.append("K3e build.py'de fiyat blogu (opsiyonFiyat) bulunamadi — olcum capasi bayat")
    elif seritsiz:
        hatalar.append("K3e %d/%d fiyat blogu seritsiz basiliyor (konfigur/parametrik sablon)"
                       % (len(seritsiz), len(fiyat_yerleri)))
    if b.count("kargo_serit=KARGO_SERIT_HTML") < b.count("{kargo_serit}"):
        hatalar.append("K3e sablondaki {kargo_serit} yer tutucusu KARGO_SERIT_HTML ile doldurulmuyor")
    sp = _oku(kok, "tools/sayfalar.py")
    if "Gönderiler <strong>%s</strong> ile yapılır. " + SERIT not in sp:
        hatalar.append("K3d teslimat-iade kaynaginda ucretsiz kargo cumlesi yok")
    return hatalar


def olc(kok):
    return _k1(kok) + _k2(kok) + _k3(kok)


def _degistir(kok, rel, eski, yeni):
    p = os.path.join(kok, rel)
    s = open(p, encoding="utf-8").read()
    if eski not in s:
        raise RuntimeError("mutant hedefi yok: %s %r" % (rel, eski[:40]))
    open(p, "w", encoding="utf-8").write(s.replace(eski, yeni, 1))


MUTANTLAR = (
    ("ucret 250 TL + esik 2.500 TL geri dondu", "secenekler.js",
     "var KARGO_UCRET_KURUS = 0;\n  var KARGO_BEDAVA_ESIK_KURUS = 0;",
     "var KARGO_UCRET_KURUS = 25000;\n  var KARGO_BEDAVA_ESIK_KURUS = 250000;"),
    ("esik 2.500 TL'ye geri dondu", "secenekler.js",
     "var KARGO_BEDAVA_ESIK_KURUS = 0;", "var KARGO_BEDAVA_ESIK_KURUS = 250000;"),
    ("baslik seridi eski esik metni", "index.html",
     'id="hgKargoMetinYazi">' + SERIT, 'id="hgKargoMetinYazi">2.500 TL üzeri ücretsiz kargo'),
    ("baslik seridi silindi", "index.html",
     'id="hgKargoMetinYazi">' + SERIT, 'id="hgKargoMetinYazi">'),
    ("sepet seridi silindi", "index.html",
     'id="cartKargoEsik">' + SERIT, 'id="cartKargoEsik">'),
    ("sepet gonderim satiri eski tutar", "index.html",
     'kargo > 0 ? PRUVO_SECENEK.kurusMetni(kargo) : "Ücretsiz"', "PRUVO_SECENEK.kurusMetni(kargo)"),
    ("urun sayfasi seridi silindi", "tools/build.py",
     SERIT + "</span></div>')", "</span></div>')"),
    ("ust bant metni silindi", "tools/build.py",
     "font-weight:800;line-height:1.3;text-align:center\">'\n    + KARGO_KAMYON_SVG + '<span>" + SERIT,
     "font-weight:800;line-height:1.3;text-align:center\">'\n    + KARGO_KAMYON_SVG + '<span>"),
    ("urun/icerik sablonundan bant dustu", "tools/build.py", "{kargo_bant}\n<header>", "<header>"),
    ("marka/kategori sablonundan bant dustu", "tools/marka_model_build.py",
     "{kargo_bant}\n<header>", "<header>"),
    ("liste sablonundan bant dustu", "tools/landing_hub_build.py",
     "{kargo_bant}\n<header>", "<header>"),
    ("ana sayfadan bant dustu", "tools/build.py",
     "surumle_scriptler(kargo_bant_ekle(attribution_ekle(metin)))",
     "surumle_scriptler(attribution_ekle(metin))"),
    ("statik sayfalardan bant dustu", "tools/build.py",
     "yenilenmis = kargo_bant_ekle(top_btn_ekle(meta_ekle(attribution_ekle(statik_html))))",
     "yenilenmis = top_btn_ekle(meta_ekle(attribution_ekle(statik_html)))"),
    ("konfigur sayfasi seridi silindi", "tools/build.py",
     '      {kargo_serit}\n      <div class="konf-hacim">{boy_not}</div>',
     '      <div class="konf-hacim">{boy_not}</div>'),
    ("teslimat-iade eski cumle", "tools/sayfalar.py",
     "Tüm ürünlerde ücretsiz kargo.</li>",
     "2.500 TL altındaki siparişlerde kargo ücreti 250 TL'dir.</li>"),
)


def kendini_test():
    hatalar = []
    gecici = tempfile.mkdtemp(prefix="ucretsiz-kargo-mutant-")
    try:
        for ad, rel, eski, yeni in MUTANTLAR:
            kopya = os.path.join(gecici, "k")
            if os.path.exists(kopya):
                shutil.rmtree(kopya)
            os.makedirs(os.path.join(kopya, "tools"))
            for d in DOSYALAR:
                shutil.copyfile(os.path.join(ROOT, d), os.path.join(kopya, d))
            _degistir(kopya, rel, eski, yeni)
            bulgu = olc(kopya)
            durum = "YAKALANDI" if bulgu else "KACTI"
            print("MUTANT %-38s %s" % (ad, durum))
            if not bulgu:
                hatalar.append("mutant kacti: " + ad)
    finally:
        shutil.rmtree(gecici, ignore_errors=True)
    return hatalar


def main():
    bulgu = olc(ROOT)
    for b in bulgu:
        print("KIRMIZI", b)
    print("GERCEK AGAC: %s" % ("KIRMIZI" if bulgu else "YESIL"))
    mut = kendini_test()
    for m in mut:
        print("KIRMIZI", m)
    print("MUTANT SAYISI=%d KACAN=%d" % (len(MUTANTLAR), len(mut)))
    sys.exit(1 if (bulgu or mut) else 0)


if __name__ == "__main__":
    main()
