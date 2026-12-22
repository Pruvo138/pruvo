# -*- coding: utf-8 -*-
"""KALICI YONLENDIRME TABLOSU — uretimden cikan icerik slug'lari icin 301 esdegeri.

NEDEN VAR
---------
Okan emri (29 Tem 2026) ile beyaz esya kapsam DISI ilan edildi ve konuya ait 5 icerik
sayfasi uretimden cikarildi. Duz silme (404) bilerek YAPILMADI: bu URL'ler aylardir
indekste ve baglanti degeri tasiyor. Silinen her slug, EN YAKIN kapsam ICI sayfaya
yonlendirilir; boylece arama motoru eski URL'yi indeksten dusurur ve sinyali hedefe
tasir — URL yayin yuzeyinden KAYBOLUR ama deger kaybolmaz.

MEKANIZMA — NEDEN META-REFRESH, NEDEN GERCEK 301 DEGIL
------------------------------------------------------
Yayin origin'i GitHub Pages'tir (`.github/workflows/deploy.yml`); GitHub Pages statik
dosya sunar, `_redirects` DESTEKLEMEZ ve sunucu tarafi 301 uretemez. Onunde Cloudflare
zone'u var; gercek 301 oradaki Redirect Rules ile kurulur ama bu PANEL/TOKEN yetkisi
ister = OKAN KAPISI. Repodan bugun kurulabilen en az mudahaleli, izin gerektirmeyen
mekanizma: eski yolda kalan MINIMUM bir sayfa +
  <link rel="canonical" href="<hedef>">        (sinyal konsolidasyonu)
  <meta http-equiv="refresh" content="0; url=<hedef>">  (arama motoru bunu yonlendirme
                                                         sayar, kullaniciyi da tasir)
  gorunur tek link                              (JS/refresh kapaliysa cikis yolu)
🔴 `noindex` BILEREK YOK: yonlendirme sayfasina noindex koymak sinyal konsolidasyonunu
ENGELLER — arama motoru sayfayi taramayi birakirsa canonical'i da isleyemez ve eski
URL'nin degeri hedefe GECMEZ, sadece kaybolur. Eski URL'nin SERP'ten dusmesini saglayan
sey noindex degil, canonical + refresh ciftidir.
Bu tablo AYNI ZAMANDA gercek 301 kuralinin girdisidir: CF tarafi acilirsa kural listesi
elle yazilmaz, buradan URETILIR (tek kaynak).

SAYFA YUZEYI DEGIL, YONLENDIRME HARITASIDIR
-------------------------------------------
Buradaki slug metinleri pazarlama metni degildir; stub sayfalarda kapsam disi hicbir
ibare GORUNMEZ (basliklar ve gorunur metin hedeften turetilir). `tools/sayfalar.py`
ve `index.html` kapsam taramasi (tools/beyaz-esya-kapsam-test.py) bu dosyayi metin
ekseninde taramaz; bunun yerine YONLENDIRME eksenini olcer: her kayit gecerli, her
hedef kapsam ICI ve CONTENT_PAGES'te MEVCUT olmak zorundadir (404 uretmek YASAK).
"""

# (eski_slug, hedef_slug, gerekce) — hedef, eski sayfanin isini devralan EN YAKIN
# kapsam ICI sayfadir. Sirasi onemsiz; hedefler CONTENT_PAGES'te var olmak ZORUNDA.
YONLENDIRMELER = [
    ("beyaz-esya-plastik-parca-uretimi",
     "kirik-plastik-parca-yaptirma",
     "genel kirik plastik parca uretimi — eski sayfanin en genis kapsam ICI karsiligi"),
    ("elektrikli-supurge-aparati-plastik-parca-uretimi",
     "robot-supurge-plastik-parca-yaptirma",
     "supurge aparati/hortum baglantisi ayni cihaz ailesinde kapsam ICI karsilik"),
    ("bulasik-makinesi-sepet-tekerlegi-yaptirma",
     "olcuye-ozel-tekerlek-makara-uretimi",
     "sepet tekerlegi = tekerlek/makara sinifi; parca tipi ayni, kapsam ICI"),
    ("buzdolabi-raf-sebzelik-plastik-parca-yaptirma",
     "olcuye-ozel-raf-pimi-tutucu-uretimi",
     "raf tasiyici/pim sinifi; parca tipi ayni, kapsam ICI"),
    ("camasir-makinesi-kapak-parcasi-yaptirma",
     "olcuye-ozel-mentese-uretimi",
     "kapak mentesesi/mandali sinifi; parca tipi ayni, kapsam ICI"),
]

# URUN ADRESI YONLENDIRMELERI (17 Ara 2026) — (eski_id, yeni_id, gerekce): birlestirilip
# silinen urunun /urun/<eski>/ adresi, isini devralan urunun /urun/<yeni>/ adresine GERCEK
# 301 ile gider. Mekanizma YALNIZ Cloudflare Bulk Redirects listesidir (cf-bulk-yonlendirme.py
# bu tablodan uretir/olcer); build bu kayitlar icin stub sayfa YAZMAZ (urun/ dizini her
# build'de sifirdan kurulur ve urun/*/index.html'i tarayan JSON-LD/butunluk kapilari stub'i
# urun sayilirdi). Kural (dogrula_urun): yeni_id katalogda VAR, eski_id katalogda YOK.
URUN_YONLENDIRMELERI = [
    ("peugeot-107-ve-citroen-c1-sa-arka-far-tutucu-klips",
     "peugeot-107-ve-citroen-c1-arka-sol-far-tutucu-klips",
     "Sag/Sol tek urunde birlesti (boy_secenekleri Sol/Sag); eski Sag adresi bu urune"),
]


# SILINEN URUN ADRESLERI -> ANA SAYFA (22 Ara 2026, Okan): "Ölçüye Özel Üretim" serisinin 24
# ürünü katalogdan TAMAMEN silindi. Adresleri 404 OLMAZ: build her biri için /urun/<id>/ altına
# YÖNLENDİRME sayfası yazar (canonical + 0 sn meta-refresh + görünür link → ANA SAYFA; `noindex`
# YOK — sinyal konsolidasyonu). Bu sayfalar ÜRÜN DEĞİLDİR: JSON-LD/sepet/sitemap/feed taşımaz.
# Yeni bir ürün buraya YAZILMAZ; tablo yalnız "silindi, adres ana sayfaya gider" kayıtlarıdır.
SILINEN_URUN_ADRESLERI = [
    "olcuye-ozel-saksi-vazo", "olcuye-ozel-cerceve", "olcuye-ozel-toka",
    "olcuye-ozel-hortum-adaptoru", "olcuye-ozel-kutu-organizer",
    "olcuye-ozel-vidali-kavanoz-tapa", "kisiye-ozel-jeton-cip-madalyon",
    "olcuye-ozel-damga-kase", "olcuye-ozel-cetvel", "olcuye-ozel-vida-civata-somun-pul",
    "olcuye-ozel-rulman", "olcuye-ozel-triger-kayisi", "olcuye-ozel-triger-kasnagi",
    "olcuye-ozel-montaj-braketi", "olcuye-ozel-baglanti-konektor",
    "olcuye-ozel-yay-dalga-flexure", "olcuye-ozel-petek-delikli-panel", "olcuye-ozel-huni",
    "olcuye-ozel-izgara-menfez-kapak", "olcuye-ozel-pervane-fan-cark", "olcuye-ozel-profil-beam",
    "olcuye-ozel-ramp-sim-takoz", "olcuye-ozel-oring-conta", "ozel-disli-kramayer-uretimi",
    # Katalogda HIC olmamis ama 9 icerik sayfasinin bag verdigi adres (olu bag, 22 Ara olcumu):
    # ayni muamele — sayfalardaki baglar WhatsApp yoluna doner, adres ana sayfaya yonlenir.
    "olcuye-ozel-kulp-tutamak",
]

URUN_ANA_SAYFA_STUB = u"""<!DOCTYPE html>
<html lang="tr">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
{ga_head}
<title>PRUVO</title>
<link rel="canonical" href="%(hedef_url)s">
<meta http-equiv="refresh" content="0; url=%(hedef_url)s">
</head>
<body>
<p><a href="%(hedef_url)s">PRUVO ana sayfa</a></p>
</body>
</html>
"""


def silinen_urun_stub_html(site, ga_head):
    """Silinen ürün adresleri için ANA SAYFAYA giden yönlendirme sayfası (hepsi aynı gövde)."""
    return (URUN_ANA_SAYFA_STUB % {"hedef_url": site + "/"}).replace("{ga_head}", ga_head, 1)


def dogrula_silinen(urun_idleri):
    """(hata_listesi, kayit_sayisi) — silinen id katalogda OLMAMALI (olursa stub gerçek ürünü ezer)."""
    mevcut = set(urun_idleri)
    hatalar = ["silinen urun HALA katalogda (stub urun sayfasini ezerdi): %s" % i
               for i in SILINEN_URUN_ADRESLERI if i in mevcut]
    if len(set(SILINEN_URUN_ADRESLERI)) != len(SILINEN_URUN_ADRESLERI):
        hatalar.append("SILINEN_URUN_ADRESLERI tekrar eden id iceriyor")
    return hatalar, len(SILINEN_URUN_ADRESLERI)


def urun_hedef_haritasi():
    """{eski_id: yeni_id} — urun adresi yonlendirmeleri."""
    return {eski: yeni for eski, yeni, _g in URUN_YONLENDIRMELERI}


def dogrula_urun(urun_idleri):
    """(hata_listesi, kayit_sayisi) — hedef urun katalogda VAR, eski urun YOK, dongu yok."""
    mevcut = set(urun_idleri)
    hatalar = []
    eskiler = {e for e, _y, _g in URUN_YONLENDIRMELERI}
    for eski, yeni, _g in URUN_YONLENDIRMELERI:
        if yeni not in mevcut:
            hatalar.append("hedef urun katalogda YOK: %s -> %s" % (eski, yeni))
        if eski in mevcut:
            hatalar.append("eski urun HALA katalogda (yonlendirme cakisiyor): %s" % eski)
        if eski == yeni or yeni in eskiler:
            hatalar.append("dongu/zincir: %s -> %s" % (eski, yeni))
    return hatalar, len(URUN_YONLENDIRMELERI)


# Stub sayfa iskeleti. Gorunur metinde kapsam disi HICBIR ibare gecmez: baslik ve link
# etiketi HEDEF sayfadan gelir, eski slug yalnizca URL olarak (dizin adi) yasar.
STUB_SABLON = u"""<!DOCTYPE html>
<html lang="tr">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
{ga_head}
<title>%(hedef_baslik)s — PRUVO</title>
<link rel="canonical" href="%(hedef_url)s">
<meta http-equiv="refresh" content="0; url=%(hedef_url)s">
<style>body{font-family:system-ui,-apple-system,'Segoe UI',Arial,sans-serif;margin:0;
padding:3rem 1.25rem;background:#f5f6f8;color:#12294d;line-height:1.6}
main{max-width:34rem;margin:0 auto;background:#fff;border-radius:.75rem;padding:2rem;
box-shadow:0 1px 3px rgba(18,41,77,.12)}h1{font-size:1.25rem;margin:0 0 .75rem}
a{color:#12294d;font-weight:600}</style>
</head>
<body>
<main>
<h1>Bu sayfa taşındı</h1>
<p>Aradığınız içerik şu sayfada devam ediyor:
<a href="%(hedef_url)s">%(hedef_baslik)s</a>.</p>
</main>
</body>
</html>
"""


def hedef_haritasi():
    """{eski_slug: hedef_slug} — CF Redirect Rules uretimi de bunu kullanir."""
    return {eski: hedef for eski, hedef, _g in YONLENDIRMELER}


def dogrula(content_pages):
    """(hata_listesi, kayit_sayisi) — her hedef CONTENT_PAGES'te MEVCUT mu.

    Hedefi olmayan bir kayit stub'i 404'e yonlendirir; fail-closed sayilir.
    """
    mevcut = {slug for slug, _b, _m, _f in content_pages}
    hatalar = []
    for eski, hedef, _g in YONLENDIRMELER:
        if hedef not in mevcut:
            hatalar.append("hedef CONTENT_PAGES'te YOK: %s -> %s" % (eski, hedef))
        if eski in mevcut:
            hatalar.append("eski slug HALA uretiliyor (yonlendirme ile cakisiyor): %s" % eski)
        if eski == hedef:
            hatalar.append("kendine yonlendirme: %s" % eski)
    return hatalar, len(YONLENDIRMELER)


def stub_html(eski_slug, content_pages, site, ga_head):
    """Eski slug icin yonlendirme sayfasinin HTML'i.

    `ga_head` = build.py::GA_HEAD_SNIPPET (ZORUNLU arguman, varsayilani YOK: unutulursa
    build fail-closed coker). 🔴 13 Eyl 2026: sablon `{ga_head}` capasi TASIMIYORDU ve
    tools/reklam-etiket-kapisi.py (serit-b) 71f99576'dan beri KIRMIZI yakiyordu — stub
    ziyaretleri etiketsiz, yani olcum disi cikiyordu. Capa %-bicimlemesinden SONRA
    yerlestirilir: snippet icindeki `%` karakterleri bicimlemeyi kirmasin.
    """
    basliklar = {slug: baslik for slug, baslik, _m, _f in content_pages}
    hedef = hedef_haritasi()[eski_slug]
    return (STUB_SABLON % {
        "hedef_url": site + "/" + hedef + "/",
        "hedef_baslik": basliklar[hedef],
    }).replace("{ga_head}", ga_head, 1)


def dizinler():
    """Yayin manifestine (`_yayin-icerik-dizinleri.txt`) girecek dizin adlari.

    sitemap'e GIRMEZ: yonlendirme sayfasi indekslenecek icerik degildir.
    """
    return [eski for eski, _h, _g in YONLENDIRMELER]
