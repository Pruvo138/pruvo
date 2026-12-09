#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""KONFIGUR KABUL TESTI — konfigüre edilebilir DEKOR ürünü altyapısı (renk + boy kaydırıcı).

Kapsam (tools/build.py "konfigur" alanı + /konfigur.js + secenekler.js konfigur bayrağı):
  (a) ŞEMA: konfigur_dogrula geçerli şemayı kabul eder; bozuk mutantların HER BİRİNİ
      (min>=varsayilan, boş renkler, 'Diğer', bilinmeyen renk, hacim ref <=0, kötü görsel
      indeksi, fiyatsız ürün, parametrik:true birlikteliği...) reddeder. render_product
      geçersiz konfigur'da SystemExit ile DÜŞER (fail-closed — yanlış fiyat sessizce yayınlanamaz).
  (b) FİYAT (afin çapa modeli, mimar TUR-3): node ile GERÇEK /konfigur.js koşulur
      (kopya/taklit yok): fiyat 6 cm'den itibaren KESİN ARTAN, çapalar TAM tutar
      (6 cm = 150,00 TL · 30 cm = 1.300,00 TL), minimumun altına inilmez, tüm fiyatlar
      TAM TL, çapadan çözülen birim/sabit mimar türetimiyle örtüşür (≈1,2306 TL/cm³ /
      ≈140,72 TL) ve build.py'deki Python aynası (JS öncesi fiyat metni) node sonuçlarıyla
      kuruşu kuruşuna aynıdır (drift nöbeti). 6/10/15/20/25/30 cm tablosu rapor için basılır.
  (c) GERİ UYUMLULUK — konfigur'suz ürün sayfaları (panelsiz şemasız-Jeneratör, kart-seçim
      fonksiyonel, boy_secenekli, lisanslı, parametrik sarı + BEYAN EDİLMİŞ HER KATEGORİ
      için sade bir fonksiyonel fikstür). DÖRT AYRI İDDİA; ilk üçü
      REFERANSSIZ ve KALICI (CI'da kırmızı yakabilir), dördüncüsü referansa bağlı:
        c1 İZ YOKLUĞU (referanssız): konfigur'a ÖZGÜ hiçbir kanca konfigur'suz sayfaya
           sızmaz (URUN_KONFIGUR / konfigur.js / PRUVO_KONFIGUR / kaydırıcı / data-gorsel
           + malzeme EKSENİ kancaları #malzemeButonlar / .malzeme-btn / data-katsayi).
        c2 YAPISAL ÇEKİRDEK (referanssız, SAYFA BAZLI): her sayfa sınıfı kendi kimlik
           kancalarını KORUR (#filCipler, #opsiyonlar = kart-seçim paneli, büyük-buton
           açılış etiketi <button class="cart-btn", #boySec, .attribution, jenerator
           modülleri). Bayrak METNİ (KART_SECIM=..) ÇİVİSİ ÇIKARILDI (minify/config
           refaktörü yakıyordu; eksen #opsiyonlar'a taşındı). SAYI ÇAPASI YOK: "en az 1" /
           "hiç yok" aranır; metin/CSS/kategori/JS-biçim düzenlemesi bunları oynatmaz.
        c3 MALZEME ARAYÜZÜ XOR (referanssız, TÜM sayfalarda): her ürün sayfasında malzeme
           arayüzü TAM OLARAK BİR biçimdedir — konfigur+malzemeli sayfa #malzemeButonlar
           (kart bölümü YOK), diğer HER sayfa #filCipler (seçici YOK). Hem "çift-UI"yı
           hem de "konfigur'un kart gizlemesi tüm katalogda tetiklendi" sızıntısını yakar.
        KATEGORİ EKSENİ (c1/c2/c3'ün kapsaması): kategori sayfa sınıfına TEK yerden
           girer — `fonksiyonel = kategori in FONKSIYONEL_KATEGORILER`. Bir kategori bu
           listeden sessizce düşerse (yeniden adlandırma, yanlış birleştirme) O KATEGORİNİN
           BÜTÜN ürün sayfaları malzeme/renk seçicisini + sepet ikonunu kaybeder ve sayfa
           altı büyük butonlara döner; kimse ölçmüyorsa bu SESSİZ satış kaybıdır. Bu yüzden
           fikstür kümesi beyan edilmiş kategori evrenini (CATEGORIES + NAV_GIZLI) kapsar;
           fikstürsüz kalan kategori SESSİZ YEŞİL değil ⚪ ÖLÇÜLEMEDİ olarak raporlanır
           (yeni kategori eklemek yayını KİLİTLEMEZ, ama körlük de gizlenmez).
        c4 BAYT-EŞİTLİK (REFERANSA BAĞLI — DAL-İÇİ, BLOKLAMAZ): konfigur'suz sayfalar
           merge-base'deki ESKİ build.py çıktısıyla bayt-eşit mi? Bu bir DEĞİŞİM
           dedektörüdür, konfigur EKSENİNİ ölçmez: ana hatta (merge-base == HEAD ->
           referans build.py çalışanla AYNI) karşılaştırma TOTOLOJİdir, dalda ise her
           meşru build.py düzenlemesinde (CSS/metin/JSON-LD) ayrışır. Bu yüzden hard-red
           DEĞİL: ölçülemediğinde ⚪ ÖLÇÜLEMEDİ (çıkış 2, --anahat ile bloklamaz),
           ölçülüp ayrıştığında ⚠️ UYARI. Kalıcı koruma c1/c2/c3'tedir.
  (d) KONFIGUR SAYFASI: JSON-LD Offer.price = taban (EN KÜÇÜK boyun) fiyatı, Merchant
      feed aynı fiyatla basılır; sayfada URUN_KONFIGUR + /konfigur.js?v= + renk butonları
      (data-gorsel) + kaydırıcı + kancalar vardır; 'Diğer'/renkOzel ve büyük butonlar YOKTUR;
      JS öncesi fiyat metni varsayılan boyun kuruşlu fiyatıdır.
  (e) MALZEME EKSENLİ KONFIGUR SAYFASI + JSON-LD minimum. ⚠️ BÖLGE KURALI: gövde iddiaları
      TÜM sayfada değil ANA GÖVDEDE (`<main>`, script/style çıkarılmış) aranır. Ölçüldü:
      FOOT_NAV_HTML her sayfaya '<a href="/malzeme-rehberi/">Malzeme Rehberi</a>' basıyor —
      "Malzeme Rehberi linki KALIR" iddiası TÜM sayfada arandığı sürece footer nav'ın
      KENDİSİYLE karşılanıyordu, yani gövdedeki link silinse bile YEŞİL yanardı (ÖLÜ İDDİA;
      merge-base'de de ölüydü). Aynı tuzak WhatsApp notunda da vardı (wa.me sayfada ikon
      butonda da geçer) — o da kendi bloğunda aranır.
      ÇİVİ YASAĞI: taşıyıcılığı ÖLÇÜLMEMİŞ dizge çivisi (sınıf adı / öznitelik sırası /
      görünen metin / etiket adı) KULLANILMAZ. Rehber linki <main> içinde TEK kez geçtiği
      için tek başına BÖLGE yeterli (çivinin katkısı ölçüldü = 0, bedeli 4 yanlış-pozitif);
      wa.me <main> içinde İKİ kez geçtiği için orada blok GEREKLİ ama sınıf-adı temelli.
      Nöbetçinin kendi kör noktaları her koşumda ne_olculmedi() ile İLAN EDİLİR.

Offline (ağ yok), gerçek urunler.json OKUNMAZ (sentetik fikstürler), repo dosyasına YAZMAZ.
node ZORUNLU (deploy.yml setup-node kurar); yoksa FAIL-CLOSED kırmızı.

ÇIKIŞ KODLARI (repo sözleşmesi — parite-ortak.js / faz3-gecikme.js ile aynı):
  0 = YEŞİL       — bütün KALICI iddialar ölçüldü ve geçti.
  1 = KIRMIZI     — en az bir KALICI iddia (a/b/c1/c2/c3/d/e) ihlal edildi.
  2 = ÖLÇÜLEMEDİ  — kalıcı iddialar yeşil ama c4'ün referansı alınamadı/totoloji
                    (ne yeşil ne kırmızı). "--anahat" verilirse 2 yerine 0 döner.

Kullanım:
  python3 tools/konfigur-test.py             # geliştirici / dal: ölçülemedi = çıkış 2
  python3 tools/konfigur-test.py --anahat    # ANA HAT (deploy.yml): c4 yapısal olarak
                                             # ölçülemez (merge-base == HEAD) -> ⚪ raporlanır,
                                             # yayını KİLİTLEMEZ; koruma c1/c2/c3'te.
"""
import copy
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
sys.path.insert(0, TOOLS)

import build  # noqa: E402

# --- YAYIN YUZEYI SARGISI (2 Agu 2026) --------------------------------------------
# Sayfanin ORTAK CSS/JS'i artik sayfaya gomulu degil: icerik-adresli /varlik/<ad>-<hash>
# dosyalarindan REFERANSLA geliyor. Bu kapi sayfanin <script>/<style> govdesinde kural
# ariyor; ham HTML'i okursa aradigi kod TARAYICIYA INMEYE DEVAM ETTIGI HALDE metinde
# bulunmaz ve kapi SESSIZCE yesile doner (olculen yuzey kucuulur). Bu yuzden render
# ciktisi TEK KAYNAK tools/yayin_yuzey.py'den gecirilir: /varlik/ referanslari
# icerikleriyle yerine konur, olculen metin tasima ONCESIYLE ayni kurallari tasir.
import yayin_yuzey                                                       # noqa: E402
_HAM_RENDER_PRODUCT = build.render_product


def _yayin_yuzeyli_render_product(*a, **k):
    return yayin_yuzey.govde(_HAM_RENDER_PRODUCT(*a, **k))


build.render_product = _yayin_yuzeyli_render_product
# ----------------------------------------------------------------------------------


HATALAR = []        # KALICI iddia ihlali -> çıkış 1 (KIRMIZI)
UYARILAR = []       # ölçüldü ama BLOKLAMAYAN bulgu (c4 ayrışması) -> çıkış kodunu etkilemez
OLCULEMEDI = []     # ölçüm yapılamadı (referans yok / totoloji) -> çıkış 2 (--anahat ile 0)


def kontrol(kosul, mesaj):
    if kosul:
        print("  ✅ " + mesaj)
    else:
        print("  ❌ " + mesaj)
        HATALAR.append(mesaj)


def uyar(mesaj):
    """BLOKLAMAYAN bulgu: ölçüldü, ihlal olabilir ama yanlış-pozitif riski yüksek eksen."""
    print("  ⚠️  " + mesaj)
    UYARILAR.append(mesaj)


def olculemedi(mesaj):
    """SESSİZ YEŞİL YASAK: ölçüm yapılamadıysa 'geçti' deme, ÖLÇÜLEMEDİ de."""
    print("  ⚪ ÖLÇÜLEMEDİ — " + mesaj)
    OLCULEMEDI.append(mesaj)


# ------------------------------------------------------------------ SAYFA BÖLGESİ
# ÖLÜ İDDİA KAPISI: bir gövde iddiasını TÜM sayfada aramak, aynı metin footer/nav/head'de
# de geçiyorsa TOTOLOJİdir — iddia hiçbir şey ölçmez ama YEŞİL yanar. Bu yüzden gövdeye
# ait iddialar ANA GÖVDEDE aranır. Bölge daraltması NEGATİF iddialara uygulanmaz (onlar
# küresel kalır: bir kanca sayfanın HİÇBİR yerinde sızmamalı).
_BOLGE_DISI = re.compile(r"<script\b.*?</script>|<style\b.*?</style>", re.S | re.I)


def govde(html):
    """Sayfanın ANA GÖVDESİ: <main> bloğu, inline script/style çıkarılmış.

    <main> bulunamazsa BOŞ döner -> bu bölgede arayan her POZİTİF iddia KIRMIZI yanar
    (fail-closed: şablon bozulup gövde kaybolduğunda sessizce geçmek en kötü sonuç)."""
    m = re.search(r"<main\b[^>]*>(.*?)</main>", html, re.S | re.I)
    if not m:
        return ""
    return _BOLGE_DISI.sub("", m.group(1))


def blok(html, desen):
    """Tek bir HTML bloğunu (iç içe aynı etiket YOK) ayıklar; bulunamazsa boş metin."""
    m = re.search(desen, html, re.S | re.I)
    return m.group(0) if m else ""


# Büyük-buton (panelsiz düzen) AÇILIŞ etiketi — attribute SIRASINDAN BAĞIMSIZ: <button ...
# class="...cart-btn...". Neden regex: çıplak '<button class="cart-btn"' alt-dizesi
# attribute sırasına duyarlıydı -> meşru bir reorder (<button type="submit" class="cart-btn">)
# YANLIŞ-POZİTİF yakardı (panelsiz olmali "kayıp"). Footer <a class="cart-btn"> bunu
# KARŞILAMAZ (<button gerekir -> R11 refaktörü yeşil kalır); ikon butonu
# class="ikon-btn ikon-sepet" de karşılamaz (cart-btn kelime sınırıyla aranır).
BUTON_CART = re.compile(r'<button[^>]*\bclass="[^"]*\bcart-btn\b')

# Konfigur sayfasında kart-seçim malzeme kilidinin YANLIŞLIKLA AÇILMASINI (kart_secim=true)
# EMİSYON BİÇİMİNDEN BAĞIMSIZ yakalar. Bağımsız çürütme ölçtü (C1 sessiz delik): yalnız
# 'KART_SECIM = true' LİTERAL biçimini arayan negatif iddia, bayrak config objesine taşınırsa
# (var PRUVO_CFG = { kartSecim: true }) kilit-AÇIK regresyonunu KAÇIRIYORDU -> malzemesiz
# konfigur sayfasında "önce malzeme seç" kilidi açık kalır, Sepete Ekle kalıcı kilitli =
# SESSİZ satış kaybı, kapı yeşil. Bu desen HEM 'KART_SECIM = true' (snake, =) HEM
# 'kartSecim: true' (camel, config-obje :) biçimini kapsar (alt çizgi opsiyonel + [:=] +
# büyük/küçük harf duyarsız). Meşru panelsiz/konfigur sayfa (kart_secim=FALSE, hangi biçimde
# olursa) EŞLEŞMEZ -> R06/R07 refaktörü yeşil kalır (FP geri gelmez). KÖR NOKTA (ne_olculmedi
# beyanı): 'true' harfi yerine truthy başka kodlama (1 / !0 / Boolean(1)) kullanan bir
# regresyonu bu literal-truthy iddia görmez; o eksen build.py taraf test_sema fail-closed'una
# ve mimar gözden geçirmesine bırakılmıştır.
KILIT_ACIK_RE = re.compile(r"kart_?secim\s*[:=]\s*true\b", re.I)


def _iz_var(marker, html):
    """c2 marker'ı HTML'de var mı? Derlenmiş regex -> search (attribute-sıra dayanıklı);
    düz dizge -> alt-dize. Böylece element id'leri düz kalırken büyük-buton sıra-bağımsız aranır."""
    if hasattr(marker, "search"):
        return bool(marker.search(html))
    return marker in html


def _iz_goster(markerlar):
    """Rapor için: regex marker'ı desen metniyle, dizgeyi olduğu gibi gösterir."""
    return [getattr(m, "pattern", m) for m in markerlar]


# ------------------------------------------------------------------ fikstürler
GORSELLER = [
    "https://media.pruvo3d.com/urunler/test-kurt-siyah-1.jpg",
    "https://media.pruvo3d.com/urunler/test-kurt-beyaz-1.jpg",
    "https://media.pruvo3d.com/urunler/test-kurt-gri-1.jpg",
]

KURT_KONFIGUR = {
    "renkler": ["Siyah", "Beyaz", "Gri"],
    "renkGorselIndeks": {"Siyah": 0, "Beyaz": 1, "Gri": 2},
    "boyutMm": {"min": 60, "max": 300, "adim": 10, "varsayilan": 150, "etiket": "Yükseklik"},
    "hacim": {"refYukseklikMm": 1899.739, "refHacimCm3": 239222.8},
    # Afin fiyat modeli çapaları (mimar TUR-3, Okan onaylı band): 6 cm = 150 TL,
    # 30 cm = 1300 TL -> birim ≈ 1,2306 TL/cm³, sabit ≈ 140,72 TL (koddan çözülür).
    "fiyatCapalari": [[60, 150], [300, 1300]],
}
TABAN_TL = 150      # çapa-1 fiyatı = "fiyat" alanı = JSON-LD/feed minimum fiyatı
CAPA2_TL = 1300     # çapa-2 (en büyük boy) fiyatı — clamp'siz; 3× TAVAN'ı AŞAR (bkz. TAVAN_TL)
# 3× FİYAT TAVANI (Okan, 2026-07-27): müşteriye çıkan max fiyat = 3 × çapa-1 (malzeme+renk
# DAHİL, son-kuruş). Fixture çapa-2 (1300 TL) > tavan (450 TL) olduğundan en büyük boylarda
# clamp BİNER: fiyat DÜZ PLATO'ya oturur, malzeme farkı tavanda ERİR (ASA max = PLA max =
# 3× taban). Bu test o clamp'i DOĞRULAR (tavan-altı kesin artan + tavan-üstü plato).
TAVAN_TL = 3 * TABAN_TL      # 450 TL — 3× çapa-1
TAVAN_KR = TAVAN_TL * 100    # 45000 kr

# MALZEME EKSENİ (Okan KESİN katsayılar; ABS+Karbon SATIŞA KAPALI -> KOYULMAZ):
#   PLA 1.00 (taban/varsayılan) · PETG 1.30 · ASA 1.60.
# Katsayılar secenekler.js FILAMENT_FARK tek kaynağıyla örtüşür (konfigur_dogrula doğrular).
MALZEMELER = [{"ad": "PLA", "katsayi": 1.0},
              {"ad": "PETG", "katsayi": 1.3},
              {"ad": "ASA", "katsayi": 1.6}]
KURT_KONFIGUR_MALZEME = dict(KURT_KONFIGUR, malzemeler=[dict(m) for m in MALZEMELER],
                             varsayilanMalzeme="PLA")


def urun(konfigur=None, **ek):
    p = {
        "id": "test-dekor-kurt-figuru",
        "kategori": "Dekorasyon",
        "marka": [],
        "baslik": "Dekoratif Kurt Figürü",
        "aciklama": "Özel tasarım dekoratif figür. Farklı renk seçenekleriyle üretilir.\n"
                    "Yaklaşık dış ölçüler: 60 × 40 × 150 mm",
        "fiyat": "150 TL",
        "gorseller": list(GORSELLER),
    }
    if konfigur is not None:
        p["konfigur"] = copy.deepcopy(konfigur)
    p.update(ek)
    return p


# ------------------------------------------------------------------ (a) şema doğrulaması
def test_sema():
    print("\n(a) KONFIGUR ŞEMA DOĞRULAMASI")
    kontrol(build.konfigur_dogrula(urun(KURT_KONFIGUR)) == [],
            "geçerli konfigur şeması hatasız kabul edilir")

    def mutant(ad, degistir, urun_degistir=None):
        p = urun(KURT_KONFIGUR)
        if urun_degistir:
            urun_degistir(p)
        degistir(p["konfigur"])
        hatalar = build.konfigur_dogrula(p)
        kontrol(bool(hatalar), "mutant reddedilir: %s (%s)"
                % (ad, hatalar[0] if hatalar else "HATA YOK — sessiz kabul!"))

    mutant("min >= varsayilan", lambda k: k["boyutMm"].update({"min": 150}))
    mutant("varsayilan > max", lambda k: k["boyutMm"].update({"varsayilan": 400}))
    mutant("adim 0", lambda k: k["boyutMm"].update({"adim": 0}))
    mutant("max adıma oturmuyor", lambda k: k["boyutMm"].update({"max": 305}))
    mutant("etiket boş", lambda k: k["boyutMm"].update({"etiket": " "}))
    mutant("renkler boş", lambda k: k.update({"renkler": []}))
    # 19 Eki (Okan — Figür/Fidget "Diğer"): Diğer artık KABUL (yüzde çekirdekte + Worker'da).
    pd = urun(dict(KURT_KONFIGUR, renkler=["Siyah", "Diğer"],
                   renkGorselIndeks={"Siyah": 0, "Diğer": 1}))
    kontrol(build.konfigur_dogrula(pd) == [],
            "renkler 'Diğer' içeren şema KABUL edilir: %r" % build.konfigur_dogrula(pd))
    mutant("bilinmeyen renk", lambda k: k.update(
        {"renkler": ["Mor"], "renkGorselIndeks": {"Mor": 0}}))
    mutant("hacim ref yüksekliği 0", lambda k: k["hacim"].update({"refYukseklikMm": 0}))
    mutant("hacim ref hacmi negatif", lambda k: k["hacim"].update({"refHacimCm3": -1}))
    mutant("renkGorselIndeks eksik anahtar", lambda k: k["renkGorselIndeks"].pop("Gri"))
    mutant("görsel indeksi aralık dışı", lambda k: k["renkGorselIndeks"].update({"Gri": 9}))
    mutant("fiyat alanı boş (minimum fiyat yok)", lambda k: None,
           urun_degistir=lambda p: p.update({"fiyat": ""}))
    mutant("fiyat alanı çapa-1'den farklı", lambda k: None,
           urun_degistir=lambda p: p.update({"fiyat": "200 TL"}))
    mutant("parametrik:true birlikteliği", lambda k: None,
           urun_degistir=lambda p: p.update({"parametrik": True}))
    mutant("fiyatCapalari eksik", lambda k: k.pop("fiyatCapalari"))
    mutant("fiyatCapalari tek çapa", lambda k: k.update({"fiyatCapalari": [[60, 150]]}))
    mutant("capa1 en küçük boyda değil", lambda k: k.update(
        {"fiyatCapalari": [[100, 150], [300, 1300]]}))
    mutant("capa2.boy > max", lambda k: k.update(
        {"fiyatCapalari": [[60, 150], [400, 1300]]}))
    mutant("çapa fiyatları artan değil", lambda k: k.update(
        {"fiyatCapalari": [[60, 1300], [300, 150]]}))
    mutant("çapada negatif değer", lambda k: k.update(
        {"fiyatCapalari": [[60, -150], [300, 1300]]}))

    # --- MALZEME EKSENİ şeması (opsiyonel alan; varsa fail-closed) ---
    kontrol(build.konfigur_dogrula(urun(KURT_KONFIGUR_MALZEME)) == [],
            "geçerli MALZEME ekseni (PLA/PETG/ASA) hatasız kabul edilir")

    def mutant_m(ad, degistir):
        p = urun(KURT_KONFIGUR_MALZEME)
        degistir(p["konfigur"])
        hatalar = build.konfigur_dogrula(p)
        kontrol(bool(hatalar), "malzeme mutant reddedilir: %s (%s)"
                % (ad, hatalar[0] if hatalar else "HATA YOK — sessiz kabul!"))

    mutant_m("varsayilanMalzeme eksik", lambda k: k.pop("varsayilanMalzeme"))
    mutant_m("varsayilanMalzeme listede yok",
             lambda k: k.update({"varsayilanMalzeme": "TPU"}))
    mutant_m("malzemeler boş liste", lambda k: k.update({"malzemeler": []}))
    mutant_m("malzemeler öğesi obje değil",
             lambda k: k.update({"malzemeler": ["PLA", "PETG"]}))
    mutant_m("satışa kapalı malzeme (Karbon)", lambda k: k["malzemeler"].append(
        {"ad": "Karbon", "katsayi": 2.0}))
    mutant_m("satışa kapalı malzeme (ABS)", lambda k: k["malzemeler"].append(
        {"ad": "ABS", "katsayi": 1.5}))
    mutant_m("bilinmeyen malzeme adı", lambda k: k["malzemeler"].append(
        {"ad": "Naylon", "katsayi": 1.4}))
    mutant_m("PETG katsayısı yanlış (1.30!=1.50 — drift)",
             lambda k: k["malzemeler"].__setitem__(1, {"ad": "PETG", "katsayi": 1.5}))
    mutant_m("PLA katsayısı yanlış (1.00!=1.10)",
             lambda k: k["malzemeler"].__setitem__(0, {"ad": "PLA", "katsayi": 1.1}))
    mutant_m("katsayı ≤ 0", lambda k: k["malzemeler"].__setitem__(
        0, {"ad": "PLA", "katsayi": 0}))
    mutant_m("mükerrer malzeme adı", lambda k: k["malzemeler"].append(
        {"ad": "PLA", "katsayi": 1.0}))
    # En düşük malzeme (PLA 1.00) olmadan "fiyat"=150 min offer beyanı YALAN olur:
    mutant_m("PLA yok -> min offer (195) != fiyat (150)",
             lambda k: k.update({"malzemeler": [{"ad": "PETG", "katsayi": 1.3},
                                                 {"ad": "ASA", "katsayi": 1.6}],
                                 "varsayilanMalzeme": "PETG"}))

    # render_product fail-closed: geçersiz konfigur build'i DÜŞÜRÜR
    bozuk = urun(KURT_KONFIGUR)
    bozuk["konfigur"]["boyutMm"]["min"] = 500
    try:
        build.render_product(bozuk, [bozuk])
        kontrol(False, "render_product geçersiz konfigur'da SystemExit vermeli (sessiz üretti!)")
    except SystemExit:
        kontrol(True, "render_product geçersiz konfigur'da SystemExit ile düşer (fail-closed)")


# ------------------------------------------------------------------ (b) fiyat (gerçek JS, node)
NODE_RUNNER = r"""
"use strict";
var KONFIGUR = require(process.argv[2]);        // /konfigur.js modülü (gerçek dosya)
var k = JSON.parse(process.argv[3]);            // konfigur şeması (fiyatCapalari dahil)
var kat = process.argv[4];                      // opsiyonel malzeme katsayısı ("" -> 2-arg çağrı)
var useKat = (kat !== undefined && kat !== "");
var b = k.boyutMm, seri = [];
for (var boy = b.min; boy <= b.max + 1e-9; boy += b.adim) {
  var kurus = useKat ? KONFIGUR.fiyatKurus(k, boy, parseFloat(kat))
                     : KONFIGUR.fiyatKurus(k, boy);   // 2-arg = PLA/malzemesiz identity
  seri.push({ boy: boy, kurus: kurus });
}
process.stdout.write(JSON.stringify({ seri: seri, model: KONFIGUR.fiyatModeli(k) }));
"""


def _node_seri(node, konfigur, kat_arg=""):
    """/konfigur.js'i node ile koşup boy serisini (kuruş) döndürür. kat_arg="" -> 2-arg
    (PLA/malzemesiz identity); "1.3"/"1.6" -> o katsayıyla. (seri, model) döner (hata -> None)."""
    tmp = tempfile.mkdtemp(prefix="konfigur-test-")
    runner = os.path.join(tmp, "runner.js")
    with open(runner, "w", encoding="utf-8") as f:
        f.write(NODE_RUNNER)
    try:
        r = subprocess.run(
            [node, runner, os.path.join(ROOT, "konfigur.js"), json.dumps(konfigur), kat_arg],
            capture_output=True, text=True, timeout=60)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if r.returncode != 0:
        return None, r.stderr.strip() or "-"
    sonuc = json.loads(r.stdout)
    return (sonuc["seri"], sonuc.get("model") or {}), None


def _tavan_sekli(kuruslar, ad):
    """3× TAVAN clamp'inin ŞEKİL doğrulaması (Okan kuralını GERÇEKTEN sınar — [A]):
      (1) hiçbir boyda tavan AŞILMAZ (son-kuruş ≤ 3× taban),
      (2) fiyat boyla MONOTON (azalmaz),
      (3) tavan ALTINDA KESİN ARTAN (clamp binmeyen bölgede düz-plato artefaktı YOK),
      (4) tavana ULAŞINCA DÜZ PLATO (ilk tavan indeksinden sonrası hep tavan),
      (5) EN BÜYÜK boy = 3× taban PLATO (fixture çapa-2 tavanı aştığı için binmesi ZORUNLU).
    Clamp kaldırılırsa (1),(4),(5) KIRMIZI yanar -> vakum nöbeti gerçek."""
    kontrol(all(v <= TAVAN_KR for v in kuruslar),
            "%s: hiçbir boyda 3× tavan (%d kr) AŞILMAZ" % (ad, TAVAN_KR))
    kontrol(all(kuruslar[i] >= kuruslar[i - 1] for i in range(1, len(kuruslar))),
            "%s: fiyat boyla MONOTON (azalmaz)" % ad)
    alti = [i for i in range(1, len(kuruslar)) if kuruslar[i] < TAVAN_KR]
    kontrol(all(kuruslar[i] > kuruslar[i - 1] for i in alti),
            "%s: tavan ALTINDA fiyat KESİN ARTAN (clamp binmeyen bölge düz değil)" % ad)
    ilk = next((i for i, v in enumerate(kuruslar) if v == TAVAN_KR), None)
    kontrol(ilk is not None and all(v == TAVAN_KR for v in kuruslar[ilk:]),
            "%s: tavana ULAŞINCA DÜZ PLATO (ilk tavan idx=%s sonrası hep %d kr)"
            % (ad, ilk, TAVAN_KR))
    kontrol(kuruslar[-1] == TAVAN_KR,
            "%s: EN BÜYÜK boy = 3× taban PLATO (%d kr)" % (ad, TAVAN_KR))


def test_fiyat():
    print("\n(b) AFİN FİYAT MODELİ + MALZEME KATSAYISI — kesin artanlık + çapa/katsayı "
          "doğruluğu (node ile gerçek /konfigur.js)")
    node = shutil.which("node")
    kontrol(bool(node), "node bulunur (FAIL-CLOSED ön koşul — deploy.yml setup-node kurar)")
    if not node:
        return None

    taban, hata = _node_seri(node, KURT_KONFIGUR, "")   # 2-arg = PLA/malzemesiz identity
    kontrol(taban is not None, "node koşumu başarılı (stderr: %s)" % (hata or "-"))
    if taban is None:
        return None
    seri, model = taban

    bm = KURT_KONFIGUR["boyutMm"]
    beklenen_adet = int(round((bm["max"] - bm["min"]) / bm["adim"])) + 1
    kontrol(len(seri) == beklenen_adet,
            "tüm kaydırıcı adımları hesaplandı (%d/%d)" % (len(seri), beklenen_adet))
    kontrol(all(x["kurus"] is not None and x["kurus"] > 0 for x in seri),
            "her boyda pozitif fiyat üretilir")
    kontrol(seri[0]["kurus"] == TABAN_TL * 100,
            "ÇAPA-1: en küçük boyda (6 cm) fiyat TAM %s" % build.taban_fiyat_metni(TABAN_TL))
    # 3× TAVAN: fixture çapa-2 (1300 TL) tavanı (450) AŞAR -> en büyük boy artık ÇAPA-2 DEĞİL
    # PLATO (3× taban). Eski "çapa-2 == 1300" + "her boy KESİN ARTAN" iddiaları clamp platosuyla
    # KIRILIRDI; yerine clamp-uyumlu ŞEKİL kontrolü (tavan altı kesin artan + tavan üstü plato).
    _tavan_sekli([x["kurus"] for x in seri], "PLA")
    kontrol(all(x["kurus"] >= TABAN_TL * 100 for x in seri),
            "hiçbir boyda minimum (çapa-1) fiyatın altına inilmez")
    kontrol(all(x["kurus"] % 100 == 0 for x in seri),
            "görünen fiyat TAM TL'ye yuvarlanır (kuruş küsuratı yok)")

    # sabit/birim elle yazılmadı, çapadan çözüldü — mimarın verdiği değerlerle örtüşme.
    kontrol(abs(model.get("birim", 0) - 1.2306) < 0.001 and
            abs(model.get("sabit", 0) - 140.72) < 0.01,
            "çapadan çözülen model mimar türetimiyle örtüşür (birim=%.4f TL/cm³, sabit=%.2f TL)"
            % (model.get("birim", 0), model.get("sabit", 0)))

    # Python aynası (build.py JS-öncesi fiyat metni) node ile kuruşu kuruşuna aynı mı (drift)?
    sapmalar = [x["boy"] for x in seri
                if build.konfigur_fiyat_kurus(KURT_KONFIGUR, x["boy"]) != x["kurus"]]
    kontrol(not sapmalar,
            "build.py Python aynası node/JS ile kuruşu kuruşuna aynı (sapan boy: %s)"
            % (sapmalar or "-"))

    # PLA=1.00 IDENTITY: 2-arg (malzemesiz) çağrı, katsayi=1.0 açık çağrıyla BİREBİR aynı
    # (= "malzeme-öncesiyle tutar-eşit" / geri uyumluluk kanıtı).
    pla, phata = _node_seri(node, KURT_KONFIGUR, "1")
    kontrol(pla is not None, "node PLA (katsayi=1.0) koşumu (stderr: %s)" % (phata or "-"))
    pla_seri = pla[0] if pla else []
    kontrol(bool(pla_seri) and all(pla_seri[i]["kurus"] == seri[i]["kurus"]
                                   for i in range(len(seri))),
            "PLA katsayi=1.00 IDENTITY: malzeme-öncesi (2-arg) fiyatla BİREBİR tutar-eşit")

    # --- MALZEME KATSAYILARI: PETG ×1.30, ASA ×1.60 (Okan KESİN) ---
    tablolar = {"PLA": seri}
    for ad, kat, kat_str in (("PETG", 1.3, "1.3"), ("ASA", 1.6, "1.6")):
        malz, mhata = _node_seri(node, KURT_KONFIGUR, kat_str)
        kontrol(malz is not None, "node %s (katsayi=%.2f) koşumu (stderr: %s)"
                % (ad, kat, mhata or "-"))
        if malz is None:
            continue
        mseri = malz[0]
        tablolar[ad] = mseri
        kontrol(len(mseri) == len(seri), "%s: tüm boy adımları hesaplandı" % ad)
        kontrol(all(x["kurus"] % 100 == 0 for x in mseri),
                "%s: görünen fiyat TAM TL (kuruş küsuratı yok)" % ad)
        mkurus = [x["kurus"] for x in mseri]
        # 3× TAVAN clamp'i malzeme çarpanından SONRA biner -> aynı ŞEKİL kontrolü.
        _tavan_sekli(mkurus, ad)
        # ÇAPA-1 (6 cm, tavan ALTINDA): PLA 150×1.30=195 / ×1.60=240 < 450 tavan -> clamp BİNMEZ,
        # katsayı TAM biner (malzeme farkı yalnız tavanın ALTINDA görünür — Okan kuralının sonucu).
        kontrol(mseri[0]["kurus"] == int(round(TABAN_TL * kat)) * 100 and
                mseri[0]["kurus"] < TAVAN_KR,
                "%s ÇAPA-1 (6 cm) = %s TL = PLA %d × %.2f (tavan ALTI, malzeme farkı görünür)"
                % (ad, int(round(TABAN_TL * kat)), TABAN_TL, kat))
        kontrol(mseri[0]["kurus"] == seri[0]["kurus"] * kat,
                "%s çapa-1 = PLA × %.2f (tavan altı TAM tutar)" % (ad, kat))
        # ÇAPA-2 (30 cm): PLA×kat (1690/2080 TL) tavanı AŞAR -> clamp -> PLATO = 3× taban,
        # MALZEMEDEN BAĞIMSIZ (malzeme farkı tavanda ERİR — Okan kuralının doğrudan sonucu).
        kontrol(mseri[-1]["kurus"] == TAVAN_KR,
                "%s ÇAPA-2 (30 cm) = 3× taban PLATO %d kr (malzeme farkı tavanda erir)"
                % (ad, TAVAN_KR))
        # Katsayı MONOTONLUĞU (clamp-uyumlu): malzeme HİÇBİR boyda PLA'dan UCUZ değil;
        # kendi tavanının ALTINDA KESİN pahalı (tavanda ikisi de 3× tabanda eşitlenir).
        kontrol(all(mseri[i]["kurus"] >= seri[i]["kurus"] for i in range(len(seri))),
                "%s hiçbir boyda PLA'dan ucuz değil (clamp monoton)" % ad)
        kontrol(all(mseri[i]["kurus"] > seri[i]["kurus"]
                    for i in range(len(seri)) if mseri[i]["kurus"] < TAVAN_KR),
                "%s tavan ALTINDA PLA'dan KESİN pahalı (malzeme farkı görünür)" % ad)
        # Drift nöbeti: Python aynası node/JS ile kuruşu kuruşuna aynı (bu katsayıda).
        m_sap = [x["boy"] for x in mseri
                 if build.konfigur_fiyat_kurus(KURT_KONFIGUR, x["boy"], kat) != x["kurus"]]
        kontrol(not m_sap, "%s: build.py Python aynası node/JS ile kuruşu kuruşuna aynı "
                "(sapan boy: %s)" % (ad, m_sap or "-"))

    # ASA >= PETG her boyda; tavan ALTINDA KESİN pahalı (tavanda ikisi de 3× tabanda erir).
    if "ASA" in tablolar and "PETG" in tablolar:
        asa = [x["kurus"] for x in tablolar["ASA"]]
        petg = [x["kurus"] for x in tablolar["PETG"]]
        kontrol(all(asa[i] >= petg[i] for i in range(len(seri))),
                "ASA hiçbir boyda PETG'den ucuz değil (1.60 >= 1.30, clamp monoton)")
        kontrol(all(asa[i] > petg[i] for i in range(len(seri)) if asa[i] < TAVAN_KR),
                "ASA tavan ALTINDA PETG'den KESİN pahalı (üstte 3× tabanda eşitlenir)")
    # EN BÜYÜK BOY MALZEMEDEN BAĞIMSIZ: tavanda PLA = PETG = ASA = 3× taban (Okan kuralı;
    # "literal son-kuruş, malzeme+renk DAHİL" -> malzeme farkı tavanda YOK OLUR).
    if "PETG" in tablolar and "ASA" in tablolar:
        kontrol(seri[-1]["kurus"] == TAVAN_KR
                and tablolar["PETG"][-1]["kurus"] == TAVAN_KR
                and tablolar["ASA"][-1]["kurus"] == TAVAN_KR,
                "en büyük boy = 3× taban (%d kr) TÜM malzemede EŞİT (malzeme farkı erir)"
                % TAVAN_KR)

    print("  --- FİYAT TABLOSU (3 malzeme × 6 boy; afin %d TL @6cm .. %d TL @30cm, standart renk) ---"
          % (TABAN_TL, CAPA2_TL))
    print("      boy   |     PLA(1.00)  |    PETG(1.30)  |     ASA(1.60)")
    for i, x in enumerate(seri):
        if x["boy"] in (60, 100, 150, 200, 250, 300):
            hucre = []
            for ad in ("PLA", "PETG", "ASA"):
                v = tablolar.get(ad, [{}] * len(seri))[i].get("kurus")
                hucre.append(build.taban_fiyat_metni(v / 100.0) if v is not None else "-")
            print("    %5.1f cm | %14s | %14s | %14s"
                  % (x["boy"] / 10.0, hucre[0], hucre[1], hucre[2]))
    return seri


# ------------------------------------------------------------------ (c) geri uyumluluk
# c1 İZ LİSTESİ (NEGATİF, KÜRESEL): konfigur'a ÖZGÜ kancalar. Konfigur'suz HİÇBİR sayfada
# geçmemeli. Malzeme ekseni kancaları da buraya dahil — onlar da yalnız konfigur'lu sayfada
# üretilir; konfigur'suz sayfada görünmeleri "konfigur kodu genel yola sızdı" demektir.
KONFIGUR_IZLERI = ["URUN_KONFIGUR", "konfigur.js", "konfigurBoy", "konfigurKaydirici",
                   "PRUVO_KONFIGUR", "data-gorsel",
                   'id="malzemeButonlar"', "malzeme-btn", "data-katsayi"]

# c2 YAPISAL ÇEKİRDEK (POZİTİF, SAYFA BAZLI — [[kapi-kapsam-genisletme-tuzagi]]):
# her konfigur'suz sayfa sınıfının KİMLİK kancaları. Yalnız KALICI YAPI aranır: element
# id'si (#opsiyonlar = kart-seçim paneli VAR mı), büyük-buton AÇILIŞ ETİKETİ
# (<button class="cart-btn" = panelsiz düzen) ve modül yolu — görünen metin, CSS sınıf
# stili, kategori adı, fiyat, JS BAYRAK METNİ DEĞİL; böylece ilgisiz rutin düzenleme
# (metin/CSS/yeni kategori/yorum) bu nöbeti YAKMAZ.
# 🔴 EKSEN DÜZELTMESİ (biçim çivisi çıkarıldı — [[kapi-kapsam-eksen-secimi]]): eskiden
# "KART_SECIM = true/false" JS-SÖZDİZİM dizgesi ve ÇIPLAK 'class="cart-btn"' aranıyordu.
# İkisinin de KATKISI ÖLÇÜLDÜ = SIFIR (fonksiyonel/panelsiz ayrımını #opsiyonlar zaten
# taşır; kategori-ekseni mutantı #opsiyonlar EKSİK + <button class="cart-btn" FAZLA ile
# çift kanıtla KIRMIZI); BEDELİ 3 yanlış-pozitif: JS minify + KART_SECIM'in config
# objesine taşınması bayrak metnini kırıyordu, footer'a .cart-btn sınıflı <a> eklenmesi
# çıplak class dizgesini SIZDIRIYORDU. ÇÖZÜM: bayrak metni çivisi KALDIRILDI (eksen
# #opsiyonlar'a taşındı), 'class="cart-btn"' -> '<button class="cart-btn"' (büyük-buton
# AÇILIŞ etiketi; footer <a class="cart-btn"> bunu KARŞILAMAZ). Değer testi (d)/(e)'de.
# ÇAPA YOK: "en az bir kez geçmeli" (olmali) / "hiç geçmemeli" (olmamali); SAYI karşılaştırması
# yapılmaz -> filament sayısı, ilgili ürün sayısı vb. değişince kırmızı yanmaz.
YAPISAL_CEKIRDEK = {
    # panelsiz dal: opsiyon paneli YOK (#opsiyonlar yok), sayfa altında BÜYÜK buton var
    "test-panelsiz": (['id="filCipler"', BUTON_CART],
                      ['id="opsiyonlar"']),
    # kart-seçim dalı: opsiyon paneli + ikon düzeni (sayfa altı büyük buton YOK)
    "test-oto-parca": (['id="filCipler"', 'id="opsiyonlar"', 'id="cartBtn"'],
                       [BUTON_CART]),
    # boy seçenekli: boy açılır kutusu (#boySec) kart-seçim düzeninin İÇİNDE
    "test-boylu": (['id="filCipler"', 'id="opsiyonlar"', 'id="boySec"'],
                   [BUTON_CART]),
    # lisanslı: CC atıf bloğu KALIR (lisans kuralı — silinmesi ticari/hukuki risk)
    "test-lisansli": (['id="filCipler"', 'id="opsiyonlar"', 'class="attribution"',
                       'rel="license'],
                      [BUTON_CART]),
    # parametrik sarı: jeneratör konfigüratör modülleri sayfaya bağlanır
    "olcuye-ozel-huni": (['id="filCipler"', 'id="opsiyonlar"',
                          "jenerator/konfigurator.js", "jenerator/hacim.js"],
                         [BUTON_CART]),
}

# ---------------------------------------------------- KATEGORİ EKSENİ (c1/c2/c3 kapsaması)
# Yukarıdaki beş fikstür SAYFA SINIFI seçer (panelsiz / kart-seçim / boy_secenekli /
# lisanslı / parametrik) ve yanında yalnızca dört kategori render edilir; beyan edilmiş
# geri kalan kategoriler için c1/c2/c3 HİÇ sayfa üretmiyordu -> o kategorilerde nöbetçi
# sessizce YEŞİL yanıyordu (ölçüldü: katalogun onda birinden fazlası).
#
# Kategori sayfa sınıfına TEK yerden girer: `fonksiyonel = kategori in
# FONKSIYONEL_KATEGORILER`. Bir kategori o listeden sessizce düşerse (yeniden adlandırma,
# yanlış birleştirme, kopya listelerin ayrışması) O KATEGORİDEKİ BÜTÜN ürün sayfaları
# malzeme/renk seçicisini + sepet ikonunu kaybeder ve eski sayfa-altı büyük buton düzenine
# döner = SESSİZ satış kaybı. Bugüne dek bunu yalnız "Skan Art" için test-skan-art.py (B3)
# ölçüyordu; diğer kategoriler için ölçen kimse yoktu.
#
# BEKLENTİ ELLE YAZILIR, build.FONKSIYONEL_KATEGORILER'DEN TÜRETİLMEZ: türetilse iddia
# kendi kendini doğrular (totoloji) ve üyelik kaybını göremez — c4'te düzeltilen hatanın
# aynısı olurdu. Bedeli: Okan bir kategoriyi bilerek panelsize çevirirse bu liste de
# güncellenir (test-skan-art.py B3 ile aynı sözleşme).
# ÇAPA YOK: kategori SAYISI, ürün sayısı, SHA, tarih hiçbir yerde karşılaştırılmaz.
KART_SECIM_CEKIRDEK = (['id="filCipler"', 'id="opsiyonlar"', 'id="cartBtn"'],
                       [BUTON_CART])

# Sayfa-sınıfı fikstürlerinin ZATEN render ettiği kategoriler burada TEKRAR EDİLMEZ
# (Otomobil = test-oto-parca, Ev = test-boylu, Kamera = test-lisansli, Jeneratör =
# test-panelsiz + olcuye-ozel-huni). Kalan her fonksiyonel kategori için sade fikstür:
KATEGORI_FIKSTURLERI = ["Marin", "Motosiklet", "Bisiklet", "Tamirat", "Ofis", "Elektronik",
                        "Bahçe", "Dekorasyon", "Oyun/Hobi", "Fidget", "Skan Art"]

_SLUG_HARF = {"ç": "c", "ğ": "g", "ı": "i", "ö": "o", "ş": "s", "ü": "u", "â": "a"}


def _slug(ad):
    duz = "".join(_SLUG_HARF.get(ch, ch) for ch in (ad or "").lower())
    return re.sub(r"-+", "-", re.sub(r"[^a-z0-9]+", "-", duz)).strip("-")


def kategori_fiksturleri():
    """Her kategori için SADE (konfigur'suz / şemasız / lisanssız / boy'suz) fonksiyonel
    ürün fikstürü — [(ad, urun), ...]. Kategori dışında hiçbir alan sayfa sınıfını
    değiştirmez, yani bu fikstürlerde ölçülen TEK değişken kategoridir."""
    liste = []
    for kat in KATEGORI_FIKSTURLERI:
        pid = "test-kat-" + _slug(kat)
        liste.append(("kategori ekseni: %s" % kat,
                      urun(None, id=pid, kategori=kat,
                           baslik="Test %s Parçası" % kat, fiyat="500 TL")))
    return liste


for _kat in KATEGORI_FIKSTURLERI:
    YAPISAL_CEKIRDEK["test-kat-" + _slug(_kat)] = KART_SECIM_CEKIRDEK


def kategori_yoklamasi(fikstuler):
    """KAPSAMA YOKLAMASI — sessiz yeşil yasak: beyan edilmiş her kategori en az bir
    fikstürle GERÇEKTEN render edildi mi?

    Evren build.py'nin KENDİ beyanıdır (CATEGORIES + NAV_GIZLI) — sabit sayı/SHA çapası
    YOK. Fikstürsüz kategori KIRMIZI değil ⚪ ÖLÇÜLEMEDİ olur: yeni bir kategori açmak
    gürültülü raporlanır ama ilgisiz bir eklemede TÜM yayını durdurmaz."""
    beyan = list(build.CATEGORIES) + list(build.NAV_GIZLI)
    olculen = {}
    for _, p in fikstuler:
        olculen.setdefault(p.get("kategori") or "", []).append(p["id"])
    print("  --- KATEGORİ KAPSAMASI (evren: build.CATEGORIES + build.NAV_GIZLI) ---")
    eksik = []
    for kat in beyan:
        ids = olculen.get(kat) or []
        print("    %-12s %s" % (kat, ", ".join(ids) if ids else "⚪ FİKSTÜR YOK"))
        if not ids:
            eksik.append(kat)
    disi = sorted(set(olculen) - set(beyan))
    if disi:
        print("    (beyan dışı fikstür kategorisi: %s)" % ", ".join(disi))
    if eksik:
        olculemedi("kategori kapsaması: beyan edilmiş %d kategori fikstürsüz (%s) -> o "
                   "kategorilerin sayfa sınıfı c1/c2/c3'te HİÇ render edilmedi."
                   % (len(eksik), ", ".join(eksik)))
    else:
        print("  ✅ kategori kapsaması: beyan edilmiş %d kategorinin HEPSİ fikstürle "
              "render edildi" % len(beyan))


# c4 referans durumları
REF_OLCULDU = "OLCULDU"      # referans build.py alındı ve ÇALIŞANDAN FARKLI -> gerçek ölçüm
REF_TOTOLOJI = "TOTOLOJI"    # referans build.py çalışanla BAYT AYNI -> karşılaştırma boş
REF_YOK = "YOK"              # referans hiç alınamadı (sığ klon / ref yok / git yok)


def eski_build_modulu():
    """merge-base'deki (dal ayrım noktası) tools/build.py'yi ayrı modül olarak yükler.

    (modul, durum, ayrinti) döner. "HEAD" ARTIK REFERANS DEĞİL: `merge-base HEAD HEAD`
    daima HEAD'i verir -> karşılaştırma bir şeyi KENDİSİYLE karşılaştırır (totoloji) ve
    nöbetçi sessizce yeşil yanar. Ana hatta (main'e push) merge-base zaten HEAD olduğu
    için referans build.py çalışan build.py ile BAYT AYNI çıkar; bunu TOTOLOJI olarak
    ayrı raporlarız — "BAYT-EŞİT ✅" yazmak YALAN olurdu."""
    calisan = open(os.path.join(TOOLS, "build.py"), "rb").read()
    for ref in ("origin/main", "main"):
        mb = subprocess.run(["git", "-C", ROOT, "merge-base", "HEAD", ref],
                            capture_output=True, text=True)
        if mb.returncode != 0:
            continue
        commit = mb.stdout.strip()
        kaynak = subprocess.run(["git", "-C", ROOT, "show", commit + ":tools/build.py"],
                                capture_output=True)
        if kaynak.returncode != 0:
            continue
        taban = "%s (merge-base HEAD..%s)" % (commit[:12], ref)
        if kaynak.stdout == calisan:
            return None, REF_TOTOLOJI, taban
        g = {"__file__": os.path.join(TOOLS, "build.py"), "__name__": "build_eski"}
        try:
            exec(compile(kaynak.stdout.decode("utf-8"),
                         "build_eski<%s>" % commit[:12], "exec"), g)
        except SystemExit as e:
            # 18 Eki (Figür/Fidget): eski build.py GUNCEL secenekler.js'i okur; dal kategori
            # defterini genisletince eski build kendi tutarlilik kapisiyla SystemExit verir
            # (or. FILAMENT_KATEGORI_HARIC'te yeni kategori). Referans YUKLENEMEDI = olcum
            # yok; cokme degil ÖLÇÜLEMEDİ (merge sonrasi main'de durum TOTOLOJI'ye doner).
            return None, REF_YOK, "%s — eski build güncel secenekler.js ile yüklenemedi: %s" % (
                taban, str(e)[:160])
        return g, REF_OLCULDU, taban
    return None, REF_YOK, "merge-base/git show alınamadı (sığ klon / origin-main yok?)"


def _malzeme_arayuzu(html):
    """(kart_bolumu_var, secici_var) — sayfadaki malzeme arayüzünün biçimi."""
    return ('id="filCipler"' in html, 'id="malzemeButonlar"' in html)


def test_geri_uyumluluk():
    print("\n(c) KONFIGUR'SUZ SAYFA GERİ UYUMLULUĞU")
    print("    İDDİA c1 (referanssız/kalıcı): konfigur'a özgü kanca konfigur'suz sayfaya SIZMAZ.")
    print("    İDDİA c2 (referanssız/kalıcı): her sayfa sınıfı yapısal çekirdeğini KORUR.")
    print("    İDDİA c3 (referanssız/kalıcı): malzeme arayüzü XOR — kart bölümü ya da seçici,")
    print("             ikisi birden ya da hiçbiri DEĞİL.")
    print("    İDDİA c4 (referansa bağlı/BLOKLAMAZ): merge-base build.py ile bayt-eşitlik.")
    print("    MEŞRU DEĞİŞİKLİK (kırmızı yakmamalı): metin/CSS/yeni kategori/yeni sayfa/yorum/")
    print("             yeniden adlandırma/JSON-LD alanı — konfigur eksenine dokunmayan her şey.")
    fikstuler = [
        # Panelsiz (opsiyon paneli basılmayan, sayfa-altı büyük butonlu) dal: Okan 23 Tem
        # kararıyla Dekorasyon + Oyun/Hobi FONKSIYONEL oldu; bu dalı bugün yalnız FONKSIYONEL
        # dışı + parametrik olmayan kategori (şemasız Jeneratör) tetikler. Fikstür oraya
        # taşındı ki panelsiz kod yolu ölçülmeye devam etsin.
        ("panelsiz (şemasız Jeneratör)", urun(
            None, id="test-panelsiz", kategori="Jeneratör",
            baslik="Test Panelsiz Ürün", fiyat="150 TL")),
        ("kart-seçim fonksiyonel (Otomobil)", urun(
            None, id="test-oto-parca", kategori="Otomobil", marka=["Audi"],
            baslik="Test Oto Parçası", fiyat="850 TL")),
        ("boy_secenekli fonksiyonel", urun(
            None, id="test-boylu", kategori="Ev", baslik="Test Boylu Ürün", fiyat="300 TL",
            boy_secenekleri=[{"etiket": "20 cm"}, {"etiket": "30 cm", "fark_tl": 100}])),
        ("lisanslı (CC BY)", urun(
            None, id="test-lisansli", kategori="Kamera", baslik="Test Lisanslı",
            fiyat="450 TL", lisans={"tasarimci": "testci", "tur": "CC BY 4.0"})),
        ("parametrik sarı (gerçek şema: huni)", urun(
            None, id="olcuye-ozel-huni", kategori="Jeneratör",
            baslik="Ölçüye Özel Huni", fiyat="", parametrik=True)),
    ] + kategori_fiksturleri()
    tumu = [p for _, p in fikstuler]
    yeni_ciktilar = {}
    for ad, p in fikstuler:
        html = build.render_product(p, tumu)
        yeni_ciktilar[p["id"]] = html
        izler = [iz for iz in KONFIGUR_IZLERI if iz in html]
        kontrol(not izler, "c1 konfigur izi yok: %s (sızan: %s)" % (ad, izler or "-"))

    # --- c2: yapısal çekirdek (POZİTİF, sayfa bazlı) ---
    for ad, p in fikstuler:
        html = yeni_ciktilar[p["id"]]
        olmali, olmamali = YAPISAL_CEKIRDEK[p["id"]]
        eksik = [m for m in olmali if not _iz_var(m, html)]
        fazla = [m for m in olmamali if _iz_var(m, html)]
        kontrol(not eksik and not fazla,
                "c2 yapısal çekirdek yerinde: %s (kayıp: %s / sızan: %s)"
                % (ad, _iz_goster(eksik) or "-", _iz_goster(fazla) or "-"))

    # --- c3: malzeme arayüzü XOR — konfigur'lu sayfalar da dahil TÜM sınıflarda ---
    xor_fikstur = [(ad, p, False) for ad, p in fikstuler]
    xor_fikstur.append(("konfigur (malzemesiz)", urun(KURT_KONFIGUR), False))
    xor_fikstur.append(("konfigur + malzeme ekseni", urun(KURT_KONFIGUR_MALZEME), True))
    for ad, p, secici_beklenir in xor_fikstur:
        html = yeni_ciktilar.get(p["id"]) or build.render_product(p, [p])
        kart, secici = _malzeme_arayuzu(html)
        beklenen = (not secici_beklenir, secici_beklenir)
        kontrol((kart, secici) == beklenen,
                "c3 malzeme arayüzü XOR: %s (#filCipler=%s #malzemeButonlar=%s, beklenen %s/%s)"
                % (ad, kart, secici, beklenen[0], beklenen[1]))

    # --- kapsama yoklaması: hangi beyan edilmiş kategori GERÇEKTEN render edildi? ---
    kategori_yoklamasi(fikstuler)

    # --- c4: bayt-eşitlik (referansa bağlı; BLOKLAMAZ — gerekçe modül docstring'inde) ---
    eski, durum, taban = eski_build_modulu()
    if durum == REF_YOK:
        olculemedi("c4 bayt-eşitlik: referans build.py alınamadı (%s). "
                   "Kalıcı koruma c1/c2/c3'te koştu." % taban)
        return
    if durum == REF_TOTOLOJI:
        olculemedi("c4 bayt-eşitlik: referans build.py ÇALIŞANLA BAYT AYNI -> karşılaştırma "
                   "totoloji, hiçbir şey ölçülmedi. Taban: %s. (Ana hatta beklenen durum; "
                   "kalıcı koruma c1/c2/c3'te koştu.)" % taban)
        return
    print("  c4 referans build.py tabanı: %s (çalışandan FARKLI -> ölçülebilir)" % taban)
    for ad, p in fikstuler:
        eski_html = eski["render_product"](p, tumu)
        y = yeni_ciktilar[p["id"]]
        if eski_html == y:
            print("  ✅ c4 BAYT-EŞİT: %s" % ad)
            continue
        # ilk ayrışan bölgeyi raporla (tanılama). BLOKLAMAZ: build.py'ye yapılan MEŞRU
        # düzenleme (CSS/metin/JSON-LD) de burada ayrışır -> kırmızı yakmak yanlış-pozitif
        # olurdu; konfigur ekseni c1/c2/c3 ile ölçülür.
        i = next((j for j in range(min(len(y), len(eski_html)))
                  if y[j] != eski_html[j]), min(len(y), len(eski_html)))
        uyar("c4 BAYT AYRIŞTI (bloklamaz): %s — ilk fark ofset %d\n"
             "        eski=%r\n        yeni=%r"
             % (ad, i, eski_html[max(0, i - 40):i + 40], y[max(0, i - 40):i + 40]))


# ------------------------------------------------------------------ (d) konfigur sayfası
def test_konfigur_sayfasi(seri):
    print("\n(d) KONFIGUR'LU ÜRÜN SAYFASI + JSON-LD/FEED")
    p = urun(KURT_KONFIGUR)
    html = build.render_product(p, [p])

    ld_bloklar = re.findall(
        r'<script type="application/ld\+json">(.*?)</script>', html, re.S)
    kontrol(len(ld_bloklar) >= 2, "JSON-LD blokları basılır")
    product_ld = json.loads(ld_bloklar[0])
    offers = product_ld.get("offers") or {}
    kontrol(offers.get("price") == str(TABAN_TL),
            "JSON-LD Offer.price = taban (EN KÜÇÜK boy) fiyatı: %r" % offers.get("price"))
    kontrol(offers.get("priceCurrency") == "TRY", "JSON-LD priceCurrency TRY")

    feed_xml, feed_n = build.render_merchant_feed([p])
    kontrol(feed_n == 1 and ("<g:price>%d TRY</g:price>" % TABAN_TL) in feed_xml,
            "Merchant feed'e taban fiyatla girer (%d TRY)" % TABAN_TL)

    kontrol('var URUN_KONFIGUR = {"boyutMm"' in html, "inline URUN_KONFIGUR verisi basılır")
    kontrol('"fiyatCapalari":[[60,150],[300,1300]]' in html,
            "URUN_KONFIGUR fiyat çapalarını taşır (eğri çapadan çözülür)")
    kontrol('<script src="/konfigur.js?v=' in html, "/konfigur.js sürümlü (?v=hash) yüklenir")
    kontrol('id="konfigurKaydirici"' in html and 'type="range"' in html,
            "boy kaydırma çubuğu basılır")
    kontrol('id="konfigurBoy"' in html, "boy sayı kutusu basılır")
    kontrol(html.count("data-gorsel=") == len(KURT_KONFIGUR["renkler"]),
            "her renk butonu data-gorsel taşır (görsel değişimi)")
    for r, i in KURT_KONFIGUR["renkGorselIndeks"].items():
        kontrol(('data-renk="%s" data-gorsel="%s"' % (r, GORSELLER[i])) in html,
                "renk -> görsel eşlemesi doğru: %s" % r)
    kontrol('id="renkOzel"' not in html, "'Diğer'/serbest renk kutusu YOK (standart 3 renk)")
    kontrol("Diğer" not in html.split('id="renkButonlar"')[1].split("</div>")[0],
            "renk butonlarında 'Diğer' yok")
    kontrol(not BUTON_CART.search(html),
            "sayfa altı büyük butonlar yerine ikon düzeni kullanılır")
    kontrol('id="cartBtn"' in html and "ikon-sepet" in html, "Sepete Ekle ikonu vardır")
    kontrol("PRUVO_KONFIGUR.kur(URUN_KONFIGUR, URUN, render)" in html,
            "kur kancası bağlı (kaydırıcı/renk değişimi render'ı tetikler)")
    kontrol("PRUVO_KONFIGUR.satiraYaz(s)" in html,
            "sepet satırı kancası bağlı (seçimler siparişe taşınır)")
    kontrol("PRUVO_KONFIGUR.tazele()" in html, "fiyat tazeleme kancası bağlı")
    kontrol("PRUVO_KONFIGUR.eksikVurgula()" in html,
            "renk seçilmeden sepete ekleme kilidi bağlı")
    kontrol(" && !URUN_KONFIGUR" in html,
            "varsayılan fiyat yazıcısı konfigur sayfasında devre dışı (çakışma yok)")
    # DEĞER TESTİ (biçim çivisi DEĞİL): konfigur sayfası kart-seçim malzeme kilidini
    # AÇMAMALI. Eskiden "KART_SECIM = false" DİZGESİ aranıyordu -> JS minify (KART_SECIM=false)
    # ve bayrağın config objesine taşınması (var KART_SECIM = CFG.kartSecim) bu iddiayı
    # sahte-KIRMIZI yapıyordu. Biçimden bağımsız NEGATİF iddia (KILIT_ACIK_RE): bayrak
    # DOĞRUDAN true'ya kurulmuyor — hem 'KART_SECIM = true' hem config-obje 'kartSecim: true'
    # biçimini kapsar (C1 sessiz delik onarımı; gerekçe KILIT_ACIK_RE tanımında).
    kontrol(not KILIT_ACIK_RE.search(html),
            "konfigur sayfasında kart-seçim malzeme kilidi AÇILMAZ (kart_secim true'ya "
            "kurulmuyor; biçimden bağımsız — literal VE config-obje biçimi)")

    kontrol('id="malzemeButonlar"' not in html and "malzeme-btn" not in html,
            "MALZEMESİZ konfigur: malzeme seçici YOK (geri uyumluluk — renk+boy)")

    if seri:
        varsayilan = KURT_KONFIGUR["boyutMm"]["varsayilan"]
        beklenen_kurus = next(x["kurus"] for x in seri if x["boy"] == varsayilan)
        beklenen_metin = build.taban_fiyat_metni(beklenen_kurus / 100.0)
        kontrol(('id="opsiyonFiyat">%s<' % beklenen_metin) in html,
                "JS öncesi fiyat metni = varsayılan boyun kuruşlu fiyatı (%s)" % beklenen_metin)


# --------------------------------------------------------------- (e) malzeme ekseni sayfası
def test_konfigur_malzeme_sayfasi(seri):
    print("\n(e) MALZEME EKSENLİ KONFIGUR SAYFASI (PLA/PETG/ASA) + JSON-LD MİNİMUM")
    p = urun(KURT_KONFIGUR_MALZEME)
    html = build.render_product(p, [p])

    ld_bloklar = re.findall(
        r'<script type="application/ld\+json">(.*?)</script>', html, re.S)
    product_ld = json.loads(ld_bloklar[0])
    offers = product_ld.get("offers") or {}
    kontrol(offers.get("price") == str(TABAN_TL),
            "malzeme ekseninde JSON-LD Offer.price HALA MİNİMUM (PLA 6 cm = %d): %r"
            % (TABAN_TL, offers.get("price")))
    feed_xml, feed_n = build.render_merchant_feed([p])
    kontrol(feed_n == 1 and ("<g:price>%d TRY</g:price>" % TABAN_TL) in feed_xml,
            "Merchant feed minimum (PLA) fiyatla girer (%d TRY)" % TABAN_TL)

    # TEK malzeme arayüzü: seçici #malzemeButonlar İÇİNDE, standart filament KARTIYLA aynı
    # görsel bileşen (fancy .fil-cip) AMA /konfigur.js kancası .malzeme-btn + data-katsayi taşır
    # (Okan 24 Tem: fancy kartlar seçici olsun; üstteki basit selector + alttaki bilgi kartı
    # "çift-UI"si kalksın). Bayt-değişmez fiyat/JSON-LD/feed yukarıda kanıtlandı.
    kontrol('id="malzemeButonlar"' in html, "malzeme seçici (#malzemeButonlar) basılır")
    kontrol(html.count("malzeme-btn") == len(MALZEMELER),
            "her malzeme bir .malzeme-btn kartı (%d): %d" % (len(MALZEMELER), html.count("malzeme-btn")))
    for m in MALZEMELER:
        kontrol(('data-malzeme="%s"' % m["ad"]) in html, "malzeme kartı: %s" % m["ad"])
        kontrol(('data-katsayi="%s"' % build._sayi_metni(m["katsayi"])) in html,
                "malzeme %s -> data-katsayi=%s (fiyat çarpanı)" % (m["ad"], build._sayi_metni(m["katsayi"])))
    # Fancy kart görünümü: #malzemeButonlar kaplayıcı .fil-cipler + her malzeme .fil-cip;
    # ısı dayanımı + bilgi balonu (tooltip) filamentler.json'dan (kart-seçim ürünüyle aynı dil).
    m_cont = re.search(r'id="malzemeButonlar">(.*?)</div>', html, re.S)
    icerik = m_cont.group(1) if m_cont else ""
    kontrol(icerik.count('class="fil-cip') == len(MALZEMELER),
            "malzeme kartları fancy .fil-cip görünümünde (%d): %d"
            % (len(MALZEMELER), icerik.count('class="fil-cip')))
    kontrol("fil-isi" in icerik and "fil-balon" in icerik,
            "malzeme kartları ısı (fil-isi) + bilgi balonu (fil-balon/tooltip) taşır")
    for m_ad, isi in (("PLA", "~55-60°C"), ("PETG", "~70-75°C"), ("ASA", "~90-95°C")):
        kontrol(isi in icerik, "%s kartı ısı dayanımını (%s) gösterir" % (m_ad, isi))
    kontrol('class="fil-cip tavsiyeli malzeme-btn secili" data-malzeme="PLA"' in html,
            "varsayılan PLA fancy kartı önden 'secili' (fil-cip [tavsiyeli] malzeme-btn secili)")
    kontrol('data-malzeme="ABS"' not in html and 'data-malzeme="Karbon"' not in html,
            "ABS/Karbon malzeme SEÇENEĞİ YOK (satışa kapalı)")
    # Çift-UI kalktı: alttaki AYRI standart filament kart bölümü (#filCipler) BASILMAZ;
    # yalnız faydalı mühendislik-malzeme WhatsApp notu + Malzeme Rehberi linki KALIR.
    kontrol('id="filCipler"' not in html,
            "AYRI standart filament KART bölümü YOK (çift-UI kalktı — malzeme tek yerde seçilir)")
    # ⚠️ BÖLGE KURALI (ölü iddia onarımı): bu iki iddia TÜM sayfada aranırsa ÖLÜDÜR.
    # FOOT_NAV_HTML her sayfaya '<a href="/malzeme-rehberi/">Malzeme Rehberi</a>' basar ve
    # wa.me numarası sayfadaki WhatsApp İKON butonunda da geçer -> gövdedeki malzeme bloğu
    # tamamen silinse bile eski iddialar YEŞİL yanardı. Onarım = BÖLGE daraltması.
    #
    # 🔴 ÇİVİ YASAĞI (bu depoda ölçülmüş kural — emsal [[kapi-kapsam-eksen-secimi]]):
    # bir çivinin (CSS sınıf adı / öznitelik sırası / görünen metin / etiket adı) YAKALAMA
    # KATKISI ölçülmeden eklenmesi YASAKTIR; katkısı 0 + yanlış-pozitifi > 0 olan çivi
    # ÇIKARILIR. Bağımsız çürütücünün bölge haritası (konfigür+malzeme sayfası):
    #     href="/malzeme-rehberi/"   -> <main> içi 1 · <main> DIŞI 1 (footer nav)
    #     wa.me/<numara>             -> <main> içi 2 (biri #orderAlt İKON butonu) · dışı 2
    # -> REHBER LİNKİ: <main> içinde TEK geçiş var, yani bölge daraltması TEK BAŞINA ölü
    #    iddiayı öldürür. Ek sınıf/metin çivisinin yakalama katkısı ÖLÇÜLDÜ = SIFIR,
    #    bedeli 4 yanlış-pozitif (sınıf adı değişimi · ikinci CSS sınıfı · öznitelik
    #    sırası · link metninin yeniden yazımı) -> ÇİVİ ÇIKARILDI, yalnız href aranır.
    # -> WA NOTU: <main> İÇİNDE İKİ wa.me geçiyor (biri ikon buton) -> orada blok çivisi
    #    GERÇEKTEN taşıyıcı, kaldırılırsa iddia ölür. Ama <p> ETİKETİNE + TAM sınıf
    #    dizgesine çivilenmesi gereksizdi: blok artık SINIF-ADI temelli, etiket (p/div)
    #    ve ek sınıflar serbest.
    g = govde(html)
    kontrol('href="/malzeme-rehberi/"' in g,
            "'Malzeme Rehberi' linki ANA GÖVDEDE kalır (footer nav kopyası SAYILMAZ)")
    wa_blok = blok(g, r'<(p|div)\b[^>]*class="[^"]*malzeme-not[^"]*"[^>]*>.*?</\1>')
    kontrol(("wa.me/" + build.WHATSAPP) in wa_blok,
            "mühendislik malzemesi (Karbon/ABS) WhatsApp notu KENDİ BLOĞUNDA kalır "
            "(bulunan blok: %s)" % (("%d karakter" % len(wa_blok)) if wa_blok else "YOK"))
    kontrol('src="/konfigur.js' in html and 'id="cartBtn"' in html,
            "/konfigur.js + Sepete Ekle ikonu (malzeme sayfada da) bağlı")
    # DEĞER TESTİ (biçim çivisi DEĞİL — (d) ile aynı gerekçe): malzeme ekseninde de konfigur
    # kart-seçim kilidini AÇMAMALI; biçimden bağımsız NEGATİF iddia (KILIT_ACIK_RE: literal
    # VE config-obje biçimi — C1 sessiz delik onarımı).
    kontrol(not KILIT_ACIK_RE.search(html),
            "malzeme ekseninde de kart-seçim kilidi AÇILMAZ (kart_secim true'ya kurulmuyor)")

    if seri:
        varsayilan = KURT_KONFIGUR["boyutMm"]["varsayilan"]
        beklenen_kurus = next(x["kurus"] for x in seri if x["boy"] == varsayilan)  # PLA serisi
        beklenen_metin = build.taban_fiyat_metni(beklenen_kurus / 100.0)
        kontrol(('id="opsiyonFiyat">%s<' % beklenen_metin) in html,
                "JS öncesi fiyat = varsayılan boy × VARSAYILAN malzeme (PLA): %s" % beklenen_metin)


# --------------------------------------------------------------- (f) doğrusal fiyat modu
# Okan 18 Eki 2026 (pencere 02:2x): Figür fiyatı cm'ye DOĞRUSAL 100 TL/cm, 3× tavan YOK.
# Şema: aynı iki çapa + "fiyatModu": "dogrusal". Kabul: 6/15/22/25 cm = 600/1.500/2.200/2.500
# TL; site (/konfigur.js) = Worker (shop/src/konfigur.js konfigurHesapla) = build.py; hacim
# modunda (alan yok) değişim 0 — referans: fiyatModu'nu TAŞIMAYAN en yeni konfigur.js (git).
FIGUR_KONFIGUR = {
    "renkler": ["Siyah", "Beyaz", "Gri"],
    "renkGorselIndeks": {"Siyah": 0, "Beyaz": 1, "Gri": 2},
    "boyutMm": {"min": 60, "max": 250, "adim": 10, "varsayilan": 150, "etiket": "Yükseklik"},
    "hacim": {"refYukseklikMm": 150.0, "refHacimCm3": 120.0},
    "fiyatCapalari": [[60, 600], [250, 2500]],
    "fiyatModu": "dogrusal",
    "malzemeler": [dict(m) for m in MALZEMELER],
    "varsayilanMalzeme": "PLA",
}
# Okan'ın verdiği sayılar (formülden TÜRETİLMEZ — formül kayarsa yakalansın).
FIGUR_SABIT_KURUS = {(60, "PLA"): 60000, (150, "PLA"): 150000, (220, "PLA"): 220000,
                     (250, "PLA"): 250000, (220, "PETG"): 286000, (250, "ASA"): 400000}
KATSAYI = {m["ad"]: m["katsayi"] for m in MALZEMELER}
# Gerçek Figür/Fidget şeması HACİMSİZ (MaCiT 18 Eki 12:3x, Okan): ücretli kaynakta dosya
# indirilmez -> refHacimCm3 ÖLÇÜLEMEZ; uydurma değer yazılmaz. Doğrusal modda hacim opsiyonel.
FIGUR_KONFIGUR_HACIMSIZ = {a: v for a, v in FIGUR_KONFIGUR.items() if a != "hacim"}
KURT_KONFIGUR_HACIMSIZ = {a: v for a, v in KURT_KONFIGUR.items() if a != "hacim"}
# TEK BOY (19 Eki 2026, BaBa 01:1x — değişiklik izni olmayan "ND" tasarım): boyutMm min = max =
# doğal boy, iki çapa BİREBİR aynı [doğal boy, doğal cm × 100 TL]. Eski çekirdek (v2-v1)=0'a
# bölüp NaN üretiyordu. Okan sayısı: 12 cm PLA = 1.200 TL (formülden türetilmez).
TEK_KONFIGUR = dict(FIGUR_KONFIGUR_HACIMSIZ,
                    boyutMm={"min": 120, "max": 120, "adim": 10, "varsayilan": 120,
                             "etiket": "Yükseklik"},
                    fiyatCapalari=[[120, 1200], [120, 1200]], gorselOrnek=True)
TEK_KONFIGUR_CELISKI = dict(TEK_KONFIGUR, fiyatCapalari=[[120, 1200], [120, 1300]])
TEK_PLA_KURUS = 120000
# "DİĞER" RENK (Okan 19 Eki — Figür/Fidget): +%RENK_DIGER_YUZDE malzemeden sonra. Okan sayıları:
# 15 cm PLA Diğer = 1.725 TL, 22 cm PETG Diğer = 3.289 TL (formülden türetilmez).
FIGUR_DIGER = dict(FIGUR_KONFIGUR_HACIMSIZ, renkler=["Siyah", "Beyaz", "Gri", "Diğer"],
                   renkGorselIndeks={"Siyah": 0, "Beyaz": 0, "Gri": 0, "Diğer": 0},
                   gorselOrnek=True)
DIGER_SABIT_KURUS = {(150, "PLA"): 172500, (220, "PETG"): 328900}

# Her vaka try/catch'te: istisna "THROW", NaN/Infinity "NaN" döner (JSON.stringify NaN'ı null'a
# çevirip fail-closed null'u TAKLİT etmesin — mutant sessizce sağ kalmasın).
DOGRUSAL_RUNNER = r"""
"use strict";
var K = require(process.argv[2]);
var vakalar = JSON.parse(require("fs").readFileSync(process.argv[3], "utf8"));
process.stdout.write(JSON.stringify(vakalar.map(function (v) {
  var r;
  try {
    if (v.fn === "hacimMm3") { r = K.hacimMm3(v.k, v.boy); }
    else if (v.ry != null) { r = K.fiyatKurus(v.k, v.boy, v.kat, v.ry); }
    else { r = v.kat == null ? K.fiyatKurus(v.k, v.boy) : K.fiyatKurus(v.k, v.boy, v.kat); }
  } catch (e) { return "THROW"; }
  return (typeof r === "number" && !isFinite(r)) ? "NaN" : r;
})));
"""

WORKER_RUNNER = r"""
import fs from "node:fs";
const W = await import(process.argv[2]);
const vakalar = JSON.parse(fs.readFileSync(process.argv[3], "utf8"));
process.stdout.write(JSON.stringify(vakalar.map((v) =>
  W.konfigurHesapla({ malzeme: v.m, renk: v.r, parametreler: { boy_mm: v.boy } }, v.s || {}, v.k))));
"""

# Doğrusal mod mutantları: /konfigur.js'in GEÇİCİ kopyasına uygulanır (kaynak dokunulmaz).
DOGRUSAL_MUTANTLAR = [
    ("M1 tavan doğrusal modda da uygulanıyor",
     'if (m.mod === "hacim") {', "if (true) {"),
    ("M2 doğrusal eksen hacme dönmüş",
     'if (mod === "dogrusal") { return boyMm; }', "if (false) { return boyMm; }"),
    ("M3 bilinmeyen mod hacme düşüyor (fail-open)",
     'return m === "dogrusal" ? "dogrusal" : null;',
     'return m === "dogrusal" ? "dogrusal" : "hacim";'),
    ("M4 açık \"hacim\" modu reddediliyor",
     'if (m === undefined || m === "hacim")', "if (m === undefined)"),
    ("M5 hacim modunda tavan kalkmış",
     'if (m.mod === "hacim") {', 'if (m.mod === "yok") {'),
    ("M6 hacimsiz şemada hacimMm3 null korkuluğu yok (istisna)",
     'if (!h || typeof h !== "object") { return null; }', ""),
    ("M7 hacim modunda hacimsiz şema fiyat üretiyor (NaN, fail-open)",
     "if (v1 === null || v2 === null) { return null; }", ""),
    ("M8 hacim ekseni null'u sayıya çeviriyor (0 hacim)",
     "return v === null ? null : v / 1000;", "return v / 1000;"),
    ("M9 tek boy korkuluğu yok ((v2-v1)=0 bölümü NaN)",
     "    if (c[0][0] === c[1][0]) {\n", "    if (false) {\n"),
    ("M10 tek boyda çelişkili çapa fiyat üretiyor (fail-open)",
     "if (c[0][1] !== c[1][1]) { return null; }", ""),
    ("M11 Diğer renk yüzdesi uygulanmıyor (eksik tahsilat)",
     "tl = tl * (1 + renkYuzde / 100);", ""),
]


def _node_kos(node, runner_metni, uzanti, hedef, vakalar, tmp):
    runner = os.path.join(tmp, "runner" + uzanti)
    with open(runner, "w", encoding="utf-8") as f:
        f.write(runner_metni)
    veri = os.path.join(tmp, "vakalar.json")
    with open(veri, "w", encoding="utf-8") as f:
        json.dump(vakalar, f)
    r = subprocess.run([node, runner, hedef, veri], capture_output=True, text=True, timeout=120)
    if r.returncode != 0:
        return None, r.stderr.strip()[-300:] or "-"
    return json.loads(r.stdout), None


def _site_kurus(node, konfigur_js, vakalar):
    """Verilen /konfigur.js dosyasıyla vakaların fiyatKurus sonucunu döndürür."""
    tmp = tempfile.mkdtemp(prefix="konfigur-dogrusal-")
    try:
        return _node_kos(node, DOGRUSAL_RUNNER, ".js", konfigur_js, vakalar, tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _worker_sonuc(node, vakalar):
    """GERÇEK shop/src/konfigur.js'in .mjs kopyası (kök /konfigur.js'e mutlak import) ile
    konfigurHesapla — Node 20 uyumu: .js ESM algılamasına güvenilmez."""
    with open(os.path.join(ROOT, "shop", "src", "konfigur.js"), encoding="utf-8") as f:
        kaynak = f.read()
    eski_imp = 'from "../../konfigur.js"'
    if eski_imp not in kaynak:
        return None, "shop/src/konfigur.js kök çekirdeği %s ile import etmiyor" % eski_imp
    kaynak = kaynak.replace(eski_imp, 'from "file://%s"' % os.path.join(ROOT, "konfigur.js"))
    tmp = tempfile.mkdtemp(prefix="konfigur-dogrusal-w-")
    try:
        worker = os.path.join(tmp, "worker.mjs")
        with open(worker, "w", encoding="utf-8") as f:
            f.write(kaynak)
        return _node_kos(node, WORKER_RUNNER, ".mjs", "file://" + worker, vakalar, tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _dogrusal_js_iddialari(node, konfigur_js):
    """Site çekirdeği iddiaları (gerçek dosya VE mutantlar aynı fonksiyondan geçer).
    Döner: (ihlal listesi, {etiket: kuruş}) ya da koşum hatasında (None, hata)."""
    bm = FIGUR_KONFIGUR["boyutMm"]
    kb = KURT_KONFIGUR["boyutMm"]
    hacim_acik = dict(KURT_KONFIGUR, fiyatModu="hacim")
    vakalar, etiket = [], []
    for b in range(bm["min"], bm["max"] + 1, bm["adim"]):
        for ad, kat in KATSAYI.items():
            vakalar.append({"k": FIGUR_KONFIGUR, "boy": b, "kat": kat})
            etiket.append(("dog", b, ad))
    vakalar.append({"k": dict(FIGUR_KONFIGUR, fiyatModu="dogrusal-x"), "boy": 150, "kat": 1.0})
    etiket.append(("bilinmeyen", 150, "PLA"))
    # Hacimsiz (gerçek Figür/Fidget) şema: aynı fiyat; hacimMm3 null; hacim modunda fiyat YOK.
    for b in range(bm["min"], bm["max"] + 1, bm["adim"]):
        for ad, kat in KATSAYI.items():
            vakalar.append({"k": FIGUR_KONFIGUR_HACIMSIZ, "boy": b, "kat": kat})
            etiket.append(("dog-h0", b, ad))
    vakalar.append({"k": FIGUR_KONFIGUR_HACIMSIZ, "boy": 150, "fn": "hacimMm3"})
    etiket.append(("hmm3-h0", 150, "-"))
    vakalar.append({"k": KURT_KONFIGUR_HACIMSIZ, "boy": kb["min"], "kat": None})
    etiket.append(("hacim-h0", kb["min"], "PLA"))
    for ad, kat in KATSAYI.items():
        vakalar.append({"k": TEK_KONFIGUR, "boy": 120, "kat": kat})
        etiket.append(("tek", 120, ad))
    vakalar.append({"k": TEK_KONFIGUR_CELISKI, "boy": 120, "kat": 1.0})
    etiket.append(("tek-celiski", 120, "PLA"))
    for (b, ad) in DIGER_SABIT_KURUS:
        vakalar.append({"k": FIGUR_DIGER, "boy": b, "kat": KATSAYI[ad], "ry": build.RENK_DIGER_YUZDE})
        etiket.append(("diger", b, ad))
        vakalar.append({"k": FIGUR_DIGER, "boy": b, "kat": KATSAYI[ad], "ry": 0})
        etiket.append(("diger-0", b, ad))
    for b in range(kb["min"], kb["max"] + 1, kb["adim"]):
        vakalar.append({"k": KURT_KONFIGUR, "boy": b, "kat": None})
        etiket.append(("hacim-yok", b, "PLA"))
        vakalar.append({"k": hacim_acik, "boy": b, "kat": None})
        etiket.append(("hacim-acik", b, "PLA"))
    sonuc, hata = _site_kurus(node, konfigur_js, vakalar)
    if sonuc is None:
        return None, hata
    t = dict(zip(etiket, sonuc))
    ihlal = []
    for (b, ad), bek in FIGUR_SABIT_KURUS.items():
        if t[("dog", b, ad)] != bek:
            ihlal.append("Okan sayısı %d mm %s: %r != %d" % (b, ad, t[("dog", b, ad)], bek))
    for b in range(bm["min"], bm["max"] + 1, bm["adim"]):
        for ad, kat in KATSAYI.items():
            bek = int(math.floor(10 * b * kat + 0.5)) * 100     # 100 TL/cm × katsayı
            if t[("dog", b, ad)] != bek:
                ihlal.append("doğrusal seri %d mm %s: %r != %d" % (b, ad, t[("dog", b, ad)], bek))
    if not (t[("dog", bm["max"], "PLA")] or 0) > 3 * 600 * 100:
        ihlal.append("doğrusal modda 3× tavan binmiş (max boy %r)" % t[("dog", bm["max"], "PLA")])
    if t[("bilinmeyen", 150, "PLA")] is not None:
        ihlal.append("bilinmeyen fiyatModu fiyat üretti (%r) — fail-open"
                     % t[("bilinmeyen", 150, "PLA")])
    h0_sapan = [(b, ad) for b in range(bm["min"], bm["max"] + 1, bm["adim"]) for ad in KATSAYI
                if t[("dog-h0", b, ad)] != t[("dog", b, ad)]]
    if h0_sapan:
        ihlal.append("hacimsiz doğrusal şema hacimliden farklı fiyat: %s" % h0_sapan[:3])
    if t[("hmm3-h0", 150, "-")] is not None:
        ihlal.append("hacimsiz şemada hacimMm3 null değil: %r" % t[("hmm3-h0", 150, "-")])
    if t[("hacim-h0", kb["min"], "PLA")] is not None:
        ihlal.append("hacim modunda hacimsiz şema fiyat üretti (%r) — fail-open"
                     % t[("hacim-h0", kb["min"], "PLA")])
    fark = [b for b in range(kb["min"], kb["max"] + 1, kb["adim"])
            if t[("hacim-yok", b, "PLA")] != t[("hacim-acik", b, "PLA")]]
    if fark:
        ihlal.append("açık \"hacim\" modu alansız şemadan farklı: %s" % fark[:5])
    if t[("hacim-yok", kb["max"], "PLA")] != TAVAN_KR:
        ihlal.append("hacim modunda 3× tavan binmiyor (max boy %r != %d)"
                     % (t[("hacim-yok", kb["max"], "PLA")], TAVAN_KR))
    if t[("tek", 120, "PLA")] != TEK_PLA_KURUS:
        ihlal.append("tek boy 12 cm PLA: %r != %d" % (t[("tek", 120, "PLA")], TEK_PLA_KURUS))
    for ad, kat in KATSAYI.items():
        bek = int(math.floor(1200 * kat + 0.5)) * 100
        if t[("tek", 120, ad)] != bek:
            ihlal.append("tek boy 12 cm %s: %r != %d" % (ad, t[("tek", 120, ad)], bek))
    if t[("tek-celiski", 120, "PLA")] is not None:
        ihlal.append("tek boyda çelişkili çapa fiyat üretti (%r) — fail-open"
                     % t[("tek-celiski", 120, "PLA")])
    for (b, ad), bek in DIGER_SABIT_KURUS.items():
        if t[("diger", b, ad)] != bek:
            ihlal.append("Diğer renk %d mm %s: %r != %d (Okan sayısı)" % (b, ad, t[("diger", b, ad)], bek))
        if t[("diger-0", b, ad)] != FIGUR_SABIT_KURUS.get((b, ad), t[("dog", b, ad)]):
            ihlal.append("renkYuzde=0 fiyatı değiştirdi %d mm %s: %r" % (b, ad, t[("diger-0", b, ad)]))
    return ihlal, t


def _referans_konfigur_js():
    """fiyatModu'nu TAŞIMAYAN en yeni konfigur.js metni (git) -> (metin, ref) | (None, sebep)."""
    try:
        r = subprocess.run(["git", "-C", ROOT, "log", "--format=%H", "-S", "fiyatModu",
                            "--", "konfigur.js"], capture_output=True, text=True, timeout=60)
    except OSError as e:
        return None, "git yok (%s)" % e
    if r.returncode != 0:
        return None, "git log rc=%d" % r.returncode
    shalar = r.stdout.split()
    ref = (shalar[-1][:12] + "^") if shalar else "HEAD"
    s = subprocess.run(["git", "-C", ROOT, "show", ref + ":konfigur.js"],
                       capture_output=True, text=True, timeout=60)
    if s.returncode != 0:
        return None, "git show %s rc=%d" % (ref, s.returncode)
    if "fiyatModu" in s.stdout:
        return None, "referans %s fiyatModu taşıyor (eski kod değil)" % ref
    return s.stdout, ref


def test_dogrusal():
    print("\n(f) DOĞRUSAL FİYAT MODU (Figür 100 TL/cm, tavan YOK) — site = Worker = build.py, "
          "hacim modunda değişim 0, mutantlar")
    node = shutil.which("node")
    kontrol(bool(node), "node bulunur (doğrusal mod ön koşulu)")
    if not node:
        return
    gercek = os.path.join(ROOT, "konfigur.js")
    ihlal, t = _dogrusal_js_iddialari(node, gercek)
    kontrol(ihlal is not None, "site çekirdeği koşumu başarılı (%s)" % ("-" if ihlal is not None else t))
    if ihlal is None:
        return
    kontrol(not ihlal, "site /konfigur.js doğrusal + fail-closed + hacim kimliği iddiaları "
            "(%d ihlal%s)" % (len(ihlal), (": " + "; ".join(ihlal[:3])) if ihlal else ""))
    print("     ölçülen: 6 cm %s · 15 cm %s · 22 cm %s · 25 cm %s kr (PLA)"
          % tuple(t[("dog", b, "PLA")] for b in (60, 150, 220, 250)))

    # build.py ikizi (JS öncesi basılan fiyat) — tüm boy × malzeme kümesi.
    bm = FIGUR_KONFIGUR["boyutMm"]
    py_sapan = [(b, ad) for b in range(bm["min"], bm["max"] + 1, bm["adim"])
                for ad, kat in KATSAYI.items()
                if build.konfigur_fiyat_kurus(FIGUR_KONFIGUR, b, kat) != t[("dog", b, ad)]]
    kontrol(not py_sapan, "build.py konfigur_fiyat_kurus == /konfigur.js (doğrusal, %d boy × 3 "
            "malzeme; sapan %s)" % (len(range(bm["min"], bm["max"] + 1, bm["adim"])), py_sapan[:3]))
    try:
        build.konfigur_fiyat_kurus(dict(FIGUR_KONFIGUR, fiyatModu="dogrusal-x"), 150)
        kontrol(False, "build.py bilinmeyen fiyatModu'nda fiyat ÜRETMEMELİ (sessiz üretti)")
    except ValueError:
        kontrol(True, "build.py bilinmeyen fiyatModu'nda fiyat üretmez (ValueError)")
    py_h0 = [(b, ad) for b in range(bm["min"], bm["max"] + 1, bm["adim"])
             for ad, kat in KATSAYI.items()
             if build.konfigur_fiyat_kurus(FIGUR_KONFIGUR_HACIMSIZ, b, kat) != t[("dog", b, ad)]]
    kontrol(not py_h0, "build.py hacimsiz doğrusal şema == /konfigur.js (sapan %s)" % py_h0[:3])
    kontrol(build.konfigur_hacim_mm3(FIGUR_KONFIGUR_HACIMSIZ, 150) is None,
            "build.py konfigur_hacim_mm3 hacimsiz şemada None (uydurma hacim yok)")
    try:
        build.konfigur_fiyat_kurus(KURT_KONFIGUR_HACIMSIZ, KURT_KONFIGUR["boyutMm"]["min"])
        kontrol(False, "build.py hacim modunda hacimsiz şemada fiyat ÜRETMEMELİ (sessiz üretti)")
    except ValueError:
        kontrol(True, "build.py hacim modunda hacimsiz şemada fiyat üretmez (ValueError)")

    # Worker (para yolu): konfigurHesapla — sabit sayılar + site eşitliği + kırpma + fail-closed.
    w_vaka = [{"k": FIGUR_KONFIGUR, "boy": b, "m": ad} for (b, ad) in FIGUR_SABIT_KURUS]
    w_vaka.append({"k": FIGUR_KONFIGUR, "boy": 100000, "m": "PLA"})
    w_vaka.append({"k": dict(FIGUR_KONFIGUR, fiyatModu="dogrusal-x"), "boy": 150, "m": "PLA"})
    w_vaka.append({"k": FIGUR_KONFIGUR_HACIMSIZ, "boy": 220, "m": "PETG"})
    w_vaka.append({"k": dict(KURT_KONFIGUR_HACIMSIZ, malzemeler=[dict(m) for m in MALZEMELER]),
                   "boy": KURT_KONFIGUR["boyutMm"]["min"], "m": "PLA"})
    ws, whata = _worker_sonuc(node, w_vaka)
    kontrol(ws is not None, "Worker konfigurHesapla koşumu başarılı (%s)" % (whata or "-"))
    if ws is not None:
        sabit = list(FIGUR_SABIT_KURUS.items())
        w_sapan = [(k, ws[i].get("birimKurus")) for i, (k, bek) in enumerate(sabit)
                   if ws[i].get("birimKurus") != bek or bek != t[("dog", k[0], k[1])]]
        kontrol(not w_sapan, "Worker = site = Okan sayısı (6/15/22/25 cm PLA, 22 PETG, 25 ASA; "
                "sapan %s)" % w_sapan)
        kirp = ws[len(sabit)]
        kontrol(kirp.get("birimKurus") == 250000 and kirp.get("parametreler") == {"boy_mm": 250},
                "Worker istemcinin 100000 mm boyunu 250 mm'ye kırpar, fiyat 2.500 TL (tavan yok): %r"
                % kirp)
        kontrol(ws[len(sabit) + 1].get("hata") == "konfigur-fiyat-yok",
                "Worker bilinmeyen fiyatModu'nu REDDEDER (konfigur-fiyat-yok): %r"
                % ws[len(sabit) + 1])
        h0 = ws[len(sabit) + 2]
        kontrol(h0.get("birimKurus") == FIGUR_SABIT_KURUS[(220, "PETG")] and
                h0.get("hacimMm3") is None and h0.get("parametreler") == {"boy_mm": 220},
                "Worker hacimsiz Figür 22 cm PETG = 2.860 TL, hacimMm3 null (uydurma yok): %r" % h0)
        kontrol(ws[len(sabit) + 3].get("hata") == "konfigur-fiyat-yok",
                "Worker hacim modunda hacimsiz şemayı REDDEDER (konfigur-fiyat-yok): %r"
                % ws[len(sabit) + 3])

    # Şema kapıları: geçerli doğrusal şema kabul, bilinmeyen mod build'i düşürür.
    kontrol(build.konfigur_dogrula(urun(FIGUR_KONFIGUR, fiyat="600 TL")) == [],
            "konfigur_dogrula doğrusal Figür şemasını kabul eder: %r"
            % build.konfigur_dogrula(urun(FIGUR_KONFIGUR, fiyat="600 TL")))
    hatalar = build.konfigur_dogrula(urun(dict(FIGUR_KONFIGUR, fiyatModu="dogrusal-x"),
                                          fiyat="600 TL"))
    kontrol(any("fiyatModu" in h for h in hatalar),
            "konfigur_dogrula bilinmeyen fiyatModu'nu reddeder: %r" % hatalar)
    h0 = build.konfigur_dogrula(urun(FIGUR_KONFIGUR_HACIMSIZ, fiyat="600 TL"))
    kontrol(h0 == [], "konfigur_dogrula HACİMSİZ doğrusal Figür şemasını kabul eder: %r" % h0)
    hatalar = build.konfigur_dogrula(urun(KURT_KONFIGUR_HACIMSIZ))
    kontrol(any("hacim" in h for h in hatalar),
            "konfigur_dogrula hacim modunda hacimsiz şemayı reddeder: %r" % hatalar)
    hatalar = build.konfigur_dogrula(urun(dict(FIGUR_KONFIGUR, hacim={"refYukseklikMm": 0,
                                                                      "refHacimCm3": 1}),
                                          fiyat="600 TL"))
    kontrol(any("hacim" in h for h in hatalar),
            "konfigur_dogrula doğrusal modda VAR olan bozuk hacmi yine reddeder: %r" % hatalar)
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "konfigur_bundle_kapisi", os.path.join(ROOT, "tools", "konfigur-bundle-kapisi.py"))
    kbk = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(kbk)
    sema = [kbk._sema_dogrula("t", FIGUR_KONFIGUR_HACIMSIZ),
            kbk._sema_dogrula("t", KURT_KONFIGUR_HACIMSIZ),
            kbk._sema_dogrula("t", dict(FIGUR_KONFIGUR, hacim={"refYukseklikMm": "x"}))]
    kontrol(sema[0] == "" and "hacim" in sema[1] and "hacim" in sema[2],
            "bundle kapısı: hacimsiz doğrusal kabul, hacimsiz hacim-modu RED, bozuk hacim RED: %r"
            % sema)

    # Sayfa: doğrusal mod inline veride, JS öncesi fiyat 15 cm PLA = 1.500 TL, Offer = 600.
    p = urun(FIGUR_KONFIGUR, id="test-figur-dogrusal", fiyat="600 TL")
    html = build.render_product(p, [p])
    kontrol('"fiyatModu":"dogrusal"' in html, "doğrusal sayfanın inline URUN_KONFIGUR'u fiyatModu taşır")
    metin = build.taban_fiyat_metni(1500.0)
    kontrol(('id="opsiyonFiyat">%s<' % metin) in html,
            "doğrusal sayfada JS öncesi fiyat = 15 cm PLA (%s)" % metin)
    ld = json.loads(re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S)[0])
    kontrol((ld.get("offers") or {}).get("price") == "600",
            "doğrusal sayfada JSON-LD Offer.price = çapa-1 (600): %r" % (ld.get("offers") or {}).get("price"))
    p0 = urun(FIGUR_KONFIGUR_HACIMSIZ, id="test-figur-hacimsiz", fiyat="600 TL")
    html0 = build.render_product(p0, [p0])
    ik = re.search(r"var URUN_KONFIGUR = (\{.*?\});", html0)
    kontrol(ik is not None and "hacim" not in json.loads(ik.group(1)) and
            ('id="opsiyonFiyat">%s<' % metin) in html0,
            "hacimsiz doğrusal sayfa üretilir: inline veride hacim YOK, JS öncesi fiyat %s" % metin)
    pk = urun(KURT_KONFIGUR)
    ikk = re.search(r"var URUN_KONFIGUR = (\{.*?\});", build.render_product(pk, [pk]))
    kontrol(ikk is not None and list(json.loads(ikk.group(1))) == ["boyutMm", "hacim", "fiyatCapalari"],
            "modsuz (hacim) sayfanın inline anahtar sırası bugünkü gibi (boyutMm, hacim, "
            "fiyatCapalari): %r" % (list(json.loads(ikk.group(1))) if ikk else None))
    kontrol('"fiyatModu"' not in build.render_product(pk, [pk]),
            "modsuz (hacim) sayfanın inline verisine fiyatModu SIZMAZ (bayt-eşitlik korunur)")

    # GÖRSEL ÖRNEK ETİKETİ (BaBa 18 Eki 16:4x): render-setsiz Figür sayfası etiketi #opsiyonlar
    # içinde, renk butonlarından SONRA basar; alansız sayfa etiketi basmaz; şema yalnız true.
    beklenen_etiket = ("Görsel tasarımcı örneğidir — ürün seçtiğiniz tek renkte "
                       "(Siyah/Beyaz/Gri) üretilir.")
    pe = urun(dict(FIGUR_KONFIGUR_HACIMSIZ, gorselOrnek=True), id="test-figur-etiket",
              kategori="Dekorasyon", altkategori="Heykel ve Figür", fiyat="600 TL")
    kontrol(build.konfigur_dogrula(pe) == [],
            "konfigur_dogrula gorselOrnek=true şemasını kabul eder: %r" % build.konfigur_dogrula(pe))
    html_e = build.render_product(pe, [pe])
    ops = re.search(r'<div class="opsiyonlar konf" id="opsiyonlar">(.*?)<div class="opsiyon-fiyat"',
                    html_e, re.S)
    govde = ops.group(1) if ops else ""
    kontrol(beklenen_etiket in govde and 'id="renkButonlar"' in govde and
            govde.find(beklenen_etiket) > govde.rfind('class="renk-ad"'),
            "gorselOrnek sayfası etiketi #opsiyonlar içinde renk seçiciden sonra basar")
    kontrol("tasarımcı örneğidir" not in html0 and "tasarımcı örneğidir" not in
            build.render_product(pk, [pk]),
            "gorselOrnek alanı olmayan sayfalar etiketi BASMAZ (bayt-eşitlik korunur)")
    for kotu in (False, "evet", 1):
        h = build.konfigur_dogrula(urun(dict(FIGUR_KONFIGUR_HACIMSIZ, gorselOrnek=kotu),
                                        fiyat="600 TL"))
        kontrol(any("gorselOrnek" in x for x in h),
                "konfigur_dogrula gorselOrnek=%r reddeder: %r" % (kotu, h))

    # Hacim modunda değişim 0: katalog + KURT fikstürü, yeni /konfigur.js == eski (git referansı).
    eski, ref = _referans_konfigur_js()
    if eski is None:
        uyar("(f) hacim modu eski-kod karşılaştırması ÖLÇÜLEMEDİ: %s (KURT kimlik iddiası "
             "yukarıda koştu)" % ref)
    else:
        # Sentetik fikstürler (bu nöbetçi ürün verisi OKUMAZ — katalog ekseni
        # tools/eski-fiyat-test.py e2'de TAM KÜME): tavanlı KURT + malzemeli KURT + tavanın
        # hiç binmediği küçük hacimli geometri (afin bölgenin tamamı).
        vakalar = []
        konfler = [KURT_KONFIGUR, KURT_KONFIGUR_MALZEME,
                   dict(KURT_KONFIGUR_MALZEME, hacim={"refYukseklikMm": 150.0, "refHacimCm3": 9.5},
                        fiyatCapalari=[[60, 500], [300, 1400]])]
        for k in konfler:
            b = k["boyutMm"]
            mal = k.get("malzemeler") or [{"ad": "PLA", "katsayi": 1.0}]
            boy = b["min"]
            while boy <= b["max"] + 1e-9:
                for m in mal:
                    vakalar.append({"k": k, "boy": boy, "kat": m["katsayi"]})
                boy += b["adim"]
        tmp = tempfile.mkdtemp(prefix="konfigur-dogrusal-ref-")
        try:
            eski_yol = os.path.join(tmp, "konfigur-ref.js")
            with open(eski_yol, "w", encoding="utf-8") as f:
                f.write(eski)
            e_son, e_hata = _site_kurus(node, eski_yol, vakalar)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        y_son, y_hata = _site_kurus(node, gercek, vakalar)
        kontrol(e_son is not None and y_son is not None,
                "eski/yeni çekirdek koşumu başarılı (%s / %s)" % (e_hata or "-", y_hata or "-"))
        if e_son is not None and y_son is not None:
            sapan = sum(1 for a, b2 in zip(e_son, y_son) if a != b2)
            kontrol(len(vakalar) > 0 and sapan == 0,
                    "HACİM MODUNDA DEĞİŞİM 0: %d fikstür, %d kombinasyon, sapan %d "
                    "(referans %s)" % (len(konfler), len(vakalar), sapan, ref))

    # TEK BOY (19 Eki 2026): build.py ikizi + Worker + şema + sayfa (kaydırıcı donar).
    py_tek = [ad for ad, kat in KATSAYI.items()
              if build.konfigur_fiyat_kurus(TEK_KONFIGUR, 120, kat) != t[("tek", 120, ad)]]
    kontrol(not py_tek, "build.py tek boy == /konfigur.js (12 cm × 3 malzeme; sapan %s)" % py_tek)
    try:
        build.konfigur_fiyat_kurus(TEK_KONFIGUR_CELISKI, 120)
        kontrol(False, "build.py tek boyda çelişkili çapada fiyat ÜRETMEMELİ (sessiz üretti)")
    except ValueError:
        kontrol(True, "build.py tek boyda çelişkili çapada fiyat üretmez (ValueError)")
    tw, tw_hata = _worker_sonuc(node, [{"k": TEK_KONFIGUR, "boy": 250, "m": "PETG"},
                                       {"k": TEK_KONFIGUR_CELISKI, "boy": 120, "m": "PLA"}])
    kontrol(tw is not None, "Worker tek boy koşumu başarılı (%s)" % (tw_hata or "-"))
    if tw is not None:
        kontrol(tw[0].get("birimKurus") == t[("tek", 120, "PETG")] and
                tw[0].get("parametreler") == {"boy_mm": 120},
                "Worker tek boyda istemcinin 250 mm'sini 120'ye kırpar, fiyat = site (PETG): %r"
                % tw[0])
        kontrol(tw[1].get("hata") == "konfigur-fiyat-yok",
                "Worker tek boyda çelişkili çapayı REDDEDER (konfigur-fiyat-yok): %r" % tw[1])
    pt = urun(TEK_KONFIGUR, id="test-tek-boy", kategori="Dekorasyon", altkategori="Heykel ve Figür", fiyat="1200 TL")
    kontrol(build.konfigur_dogrula(pt) == [],
            "konfigur_dogrula tek boy şemasını kabul eder: %r" % build.konfigur_dogrula(pt))
    hc = build.konfigur_dogrula(urun(TEK_KONFIGUR_CELISKI, fiyat="1200 TL"))
    kontrol(any("tek boyda" in h for h in hc),
            "konfigur_dogrula tek boyda farklı çapaları reddeder: %r" % hc)
    hv = build.konfigur_dogrula(urun(dict(TEK_KONFIGUR, boyutMm=dict(TEK_KONFIGUR["boyutMm"],
                                                                    varsayilan=110)),
                                     fiyat="1200 TL"))
    kontrol(any("tek boy" in h for h in hv),
            "konfigur_dogrula tek boyda varsayilan != min'i reddeder: %r" % hv)
    hd = build.konfigur_dogrula(urun(dict(FIGUR_KONFIGUR, fiyatCapalari=[[60, 600], [60, 600]]),
                                     fiyat="600 TL"))
    kontrol(any("artan" in h for h in hd),
            "konfigur_dogrula ARALIKLI üründe eşit çapaları hâlâ reddeder: %r" % hd)
    kontrol(kbk._sema_dogrula("t", TEK_KONFIGUR) == "",
            "bundle kapısı tek boy şemasını kabul eder: %r" % kbk._sema_dogrula("t", TEK_KONFIGUR))
    html_t = build.render_product(pt, [pt])
    boy_blok = re.search(r'id="konfigurBoy"[^>]*>', html_t)
    kay_blok = re.search(r'id="konfigurKaydirici"[^>]*>', html_t)
    kontrol(bool(boy_blok and kay_blok) and " disabled" in boy_blok.group(0) and
            " disabled" in kay_blok.group(0),
            "tek boy sayfasında sayı kutusu ve kaydırıcı DONUK (disabled)")
    kontrol("tek boyda üretilir" in html_t and "arasında ayarlanabilir" not in html_t,
            "tek boy sayfası aralık değil tek boy beyanı basar")
    kontrol(('id="opsiyonFiyat">%s<' % build.taban_fiyat_metni(1200.0)) in html_t,
            "tek boy sayfasında JS öncesi fiyat = 12 cm PLA (%s)" % build.taban_fiyat_metni(1200.0))
    kontrol(" disabled" not in (re.search(r'id="konfigurKaydirici"[^>]*>', html).group(0)),
            "aralıklı doğrusal sayfanın kaydırıcısı donuk DEĞİL (değişim yok)")

    # "DİĞER" RENK (Okan 19 Eki): build.py ikizi + Worker (para yolu) + şema + sayfa.
    ry = build.RENK_DIGER_YUZDE
    py_dg = [(b, ad) for (b, ad) in DIGER_SABIT_KURUS
             if build.konfigur_fiyat_kurus(FIGUR_DIGER, b, KATSAYI[ad], ry) != t[("diger", b, ad)]]
    kontrol(not py_dg, "build.py Diğer renk == /konfigur.js (sapan %s)" % py_dg)
    sec = {"RENK_DIGER_YUZDE": ry}
    dw, dw_hata = _worker_sonuc(node, [
        {"k": FIGUR_DIGER, "boy": 150, "m": "PLA", "r": "Diğer", "s": sec},
        {"k": FIGUR_DIGER, "boy": 220, "m": "PETG", "r": "Diğer", "s": sec},
        {"k": FIGUR_DIGER, "boy": 150, "m": "PLA", "r": "Siyah", "s": sec},
        {"k": FIGUR_KONFIGUR_HACIMSIZ, "boy": 150, "m": "PLA", "r": "Diğer", "s": sec},
        {"k": FIGUR_DIGER, "boy": 150, "m": "PLA", "r": "Diğer", "s": {}}])
    kontrol(dw is not None, "Worker Diğer koşumu başarılı (%s)" % (dw_hata or "-"))
    if dw is not None:
        kontrol(dw[0].get("birimKurus") == DIGER_SABIT_KURUS[(150, "PLA")] and
                dw[1].get("birimKurus") == DIGER_SABIT_KURUS[(220, "PETG")],
                "Worker Diğer = Okan sayısı (15 cm PLA 1.725 · 22 cm PETG 3.289 TL): %r %r"
                % (dw[0], dw[1]))
        kontrol(dw[2].get("birimKurus") == FIGUR_SABIT_KURUS[(150, "PLA")],
                "Worker Diğer sunan üründe Siyah fiyatı değişmez (1.500 TL): %r" % dw[2])
        kontrol(dw[3].get("hata") == "gecersiz-renk",
                "Worker Diğer SUNMAYAN üründe Diğer'i REDDEDER (gecersiz-renk): %r" % dw[3])
        kontrol(dw[4].get("hata") == "konfigur-fiyat-yok",
                "Worker yüzde okunamazsa Diğer'i fiyatlamaz (konfigur-fiyat-yok): %r" % dw[4])
    pdg = urun(FIGUR_DIGER, id="test-figur-diger", kategori="Dekorasyon", altkategori="Heykel ve Figür", fiyat="600 TL")
    kontrol(build.konfigur_dogrula(pdg) == [],
            "konfigur_dogrula Diğer'li doğrusal şemayı kabul eder: %r" % build.konfigur_dogrula(pdg))
    html_dg = build.render_product(pdg, [pdg])
    rb = html_dg.split('id="renkButonlar"', 1)[1].split("</div>", 1)[0]
    kontrol(("Diğer (+%%%d)" % ry) in rb and 'id="renkOzel"' in html_dg,
            "Diğer'li sayfa 'Diğer (+%%%d)' butonu + serbest renk kutusu basar" % ry)
    kontrol("ya da yazdığınız renk" in html_dg,
            "Diğer'li sayfanın görsel örnek etiketi özel rengi de anar")
    kontrol('id="renkOzel"' not in build.render_product(pe, [pe]),
            "Diğer'siz konfigür sayfasında serbest renk kutusu YOK (bayt-eşitlik)")

    # Mutantlar: her biri en az bir iddiayı KIRMIZI yakmalı; değişmemiş kopya (kontrol) yeşil.
    with open(gercek, encoding="utf-8") as f:
        kaynak = f.read()
    tmp = tempfile.mkdtemp(prefix="konfigur-dogrusal-mut-")
    try:
        olen = 0
        for ad, eski_m, yeni_m in [("KONTROL değişmemiş kopya", "", "")] + DOGRUSAL_MUTANTLAR:
            if eski_m and kaynak.count(eski_m) != 1:
                kontrol(False, "mutant %s uygulanamadı (hedef dizge %d kez)" % (ad, kaynak.count(eski_m)))
                continue
            yol = os.path.join(tmp, "konfigur-mut.js")
            with open(yol, "w", encoding="utf-8") as f:
                f.write(kaynak.replace(eski_m, yeni_m, 1) if eski_m else kaynak)
            m_ihlal, _ = _dogrusal_js_iddialari(node, yol)
            if not eski_m:
                kontrol(m_ihlal == [], "mutasyon KONTROLÜ (değişmemiş kopya) yeşil: %r" % m_ihlal)
            elif m_ihlal:
                olen += 1
            else:
                kontrol(False, "mutant SAĞ KALDI: %s" % ad)
        kontrol(olen == len(DOGRUSAL_MUTANTLAR),
                "doğrusal mod mutantları öldü: %d/%d" % (olen, len(DOGRUSAL_MUTANTLAR)))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ------------------------------------------------------------------ kör nokta beyanı
def ne_olculmedi():
    """SESSİZ YEŞİL YASAĞININ İKİNCİ YARISI: bir kapı, YEŞİL çıktısında ne ölçmediğini
    ve hangi meşru düzenlemede kendi kendine kırmızı yanacağını İLAN ETMEK zorundadır
    (repo sözleşmesi).

    Buradaki iki kalem BEYAN EDİLMİŞ BORÇtur — kusur değil, ölçülmüş ve mimar onaylı
    bedel. Fikstürleri tools/konfigur-nobet-mutasyon.py bölüm C'de 🟠 olarak KOŞAR:
    yani borç kaybolursa ya da sessizce büyürse harness bunu görür.
    ⚠️ Bu metinde ✅/❌/⚪ İŞARETİ KULLANILMAZ (harness çıktıyı bu işaretlerle sayar)."""
    print("""
NE ÖLÇÜLMEDİ / BEYAN EDİLMİŞ BORÇ (yeşil çıktı bunları kapsamaz):
  · 🟠 KATEGORİ YENİDEN ADLANDIRMA — KATEGORI_FIKSTURLERI listesi ELLE yazılıdır
    (build.FONKSIYONEL_KATEGORILER'den TÜRETİLMEZ; türetilse iddia kendi kendini
    doğrular = totoloji, üyelik kaybını göremez). BEDELİ: bir kategori yeniden
    adlandırılırsa (or. Bahçe -> Bahce) bu nöbetçi eski adla fikstür render edip
    KIRMIZI yanar ve yayını KİLİTLER; doğrusu listeyi de güncellemektir. Kategori
    artık BEŞ yerde elle güncellenir: CATEGORIES · FONKSIYONEL_KATEGORILER ·
    secenekler.js · index.html · bu liste. (Aynı sözleşme: test-skan-art.py B3.)
    YENİ kategori EKLEMEK bloklamaz -> kapsama yoklamasında gürültülü raporlanır.
  · 🟠 <main> KAYBI = FAIL-CLOSED — bölge haritası (govde()) `<main>` etiketine
    dayanır. Şablon `<main>`'i bırakıp `<div id="main">`e geçerse gövde BOŞ döner ve
    (e) bölümünün POZİTİF iddiaları KIRMIZI yanar. Yön BİLEREK böyle: gövde kaybolduğunda
    sessizce geçmek en kötü sonuçtur. Kusur yalnız TEŞHİS metnindedir — kırmızı satır
    "link gövdede kalmadı" der, oysa kaybolan `<main>`dir.
  · 🔴 BU BÖLÜM ÜRÜN VERİSİNİ ÖLÇMEZ — nöbetçi urunler.json'u OKUMAZ (sentetik fikstür).
    Katalogda bir kategorinin tamamen boşalması, ürün silinmesi/eklenmesi bu kapıyı
    ETKİLEMEZ; o eksen kategori-kapisi.py'de. Buradaki yeşil "katalog sağlam" DEMEZ.
  · ↺ EKSEN TAŞINDI (eski MİRAS borcu): c2'nin biçim çivileri "KART_SECIM = true/false"
    (JS sözdizimi) ve ÇIPLAK 'class="cart-btn"' KALDIRILDI. Fonksiyonel/panelsiz ayrımı
    artık KALICI YAPIYLA ölçülür: #opsiyonlar (kart-seçim paneli VAR/YOK) + büyük-buton
    AÇILIŞ etiketi (BUTON_CART regex, attribute-sıra dayanıklı). Üç rutin refaktör (bayrağın
    config objesine taşınması · JS minify · footer'a .cart-btn sınıflı <a>) artık kapıyı
    YAKMAZ; katkısı ÖLÇÜLDÜ = 0 (kategori matrisi 14/14 KIRMIZI, nöbetsiz mutant ARTMADI).
    Fikstür KALICI: konfigur-nobet-mutasyon.py C bölümü R06/R07/R11 YEŞİL + H bölümü
    kilit-AÇIK true-flip'i (iki emisyon biçimi) KIRMIZI bekler.
  · 🔴 KİLİT-AÇIK REGRESYONU literal-truthy iddiadır ('true' harfi): (d)/(e) KILIT_ACIK_RE
    konfigur sayfasında kart_secim'in true'ya kurulmadığını hem 'KART_SECIM = true' hem
    config-obje 'kartSecim: true' biçiminde arar (bağımsız çürütme C1 sessiz deliği bu
    ikinci biçimi ölçtü — kapatıldı). AMA 'true' harfi yerine BAŞKA TRUTHY kodlama
    (kartSecim: 1 / !0 / Boolean(1)) kullanan bir kilit-açık regresyonunu bu iddia GÖRMEZ;
    o eksen build.py tarafı (kart_secim boolean üretimi) + test_sema fail-closed'una ve
    mimar gözden geçirmesine bırakılmıştır. Buradaki yeşil "kilit her biçimde kapalı" DEMEZ,
    "'true' literaliyle açılmıyor" DER.""")


# ------------------------------------------------------------------ ana akış
CIK_YESIL = 0
CIK_KIRMIZI = 1
CIK_OLCULEMEDI = 2


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    # ANA HAT modu: c4 (bayt-eşitlik) main'de YAPISAL OLARAK ölçülemez (merge-base == HEAD).
    # deploy.yml bu bayrakla koşar: ÖLÇÜLEMEDİ hâlâ GÜRÜLTÜLÜ raporlanır ama yayını
    # KİLİTLEMEZ — sessiz yeşil kadar, sürekli kırmızı da yanlış olurdu.
    anahat = "--anahat" in argv
    for a in argv:
        if a not in ("--anahat",):
            print("Bilinmeyen argüman: %s (yalnız --anahat)" % a)
            return CIK_KIRMIZI
    print("KONFIGUR KABUL TESTİ (dekor konfigüratörü altyapısı + malzeme ekseni)%s"
          % (" [ANA HAT MODU]" if anahat else ""))
    test_sema()
    seri = test_fiyat()
    test_geri_uyumluluk()
    test_konfigur_sayfasi(seri)
    test_konfigur_malzeme_sayfasi(seri)
    test_dogrusal()
    ne_olculmedi()
    print("-" * 70)
    if UYARILAR:
        print("UYARI (bloklamaz): %d bulgu" % len(UYARILAR))
    if HATALAR:
        print("SONUC: KIRMIZI ❌  (%d sorun)" % len(HATALAR))
        return CIK_KIRMIZI
    if OLCULEMEDI:
        # Kalıcı iddialar (a/b/c1/c2/c3/d/e) YEŞİL; yalnız referansa bağlı c4 ölçülemedi.
        print("SONUC: YESIL ✅ (kalıcı iddialar) — ANCAK %d iddia ÖLÇÜLEMEDİ ⚪:"
              % len(OLCULEMEDI))
        for m in OLCULEMEDI:
            print("   ⚪ " + m.split(".")[0])
        if anahat:
            print("   --anahat: ÖLÇÜLEMEDİ ana hatta BEKLENEN durumdur -> çıkış %d."
                  % CIK_YESIL)
            return CIK_YESIL
        print("   Çıkış %d = ÖLÇÜLEMEDİ (ne yeşil ne kırmızı). Ana hatta bu beklenendir:"
              " 'python3 tools/konfigur-test.py --anahat'." % CIK_OLCULEMEDI)
        return CIK_OLCULEMEDI
    print("SONUC: YESIL ✅")
    return CIK_YESIL


if __name__ == "__main__":
    sys.exit(main())
