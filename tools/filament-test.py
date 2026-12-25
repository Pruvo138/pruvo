#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""FILAMENT REHBERI KABUL TESTLERI — tools/paket-filament-rehberi.md'deki 7 test.

Kullanim:
    python3 tools/filament-test.py              # 7 testin hepsi (parite dahil, ag gerekir)
    PARITE=0 python3 tools/filament-test.py     # test 5 (parite, ag) atlanir

Once tools/build.py'yi CALISTIRIR (uretilen sayfalar taze olsun), sonra sirayla:
  1. urunler.json bu kosumda DEGISMEDI (sha256 once/sonra esit — paket urun verisine
     YAZMAZ); 17 Agu 2026: eski eksen "git diff --name-only -- urunler.json" BOS olsun idi;
     bu checkout 5 ev paylasiyor, komşunun meşru yarim isi dosyayi kirletir -> TEST 1 komsunun
     durumunu olcuyordu (16 Agu'da olculdu: 25/26 yesil, TEST 1 komsunun kirli urunler.json'i
     yuzunden kirmizi). Yeni eksen "bu kosum dosyayi DEGISTIRDI MI?" — paylasilan agacta
     komsunun kirli ağaci kapıyı YAKMAZ ve iddia GUCELENIR.
  2. 20 rastgele urun sayfasi (+ EN AZ BIR parametrik ZORLA dahil): sitede satilan filament
     cipleri (Karbon HARIC; ABS 14 Agu'dan beri satilir ama KATEGORIYE BAGLI — secenekler.js
     FILAMENT_KATEGORI_HARIC) + tavsiye rozeti + balon metni filamentler.json ile birebir +
     kategori haritasina gore dogru tavsiye (parametrik urunde OZEL KILIF YOK — F kalemi)
  3. hicbir uretilen sayfada "3d bask" / "her renk" yok
  4. /malzeme-rehberi/ uretildi, footer linki var, sitemap'te
  5. node tools/parite-test.js 300 YESIL (aciklama degismedi)
  6. override: tavsiyeFilament alanli sahte urunle render -> harita degil override basiliyor
  7. mobil tooltip: DOM/CSS duzeyinde dogrulama (balon + .acik toggle JS + aria-expanded)
  8. O SAYFADA SUNULMAYAN malzeme (Karbon Katkili her yerde; ABS haric kategorilerde)
     CIP/OPTION olarak basilmiyor — sadece /malzeme-rehberi/ + WhatsApp notu

KART-SECIM (Okan, 16 Tem — malzeme dropdown -> kart secici):
  9  (a) fonksiyonel sayfada malzeme dropdown YOK; kartlar data-malzeme tasir; tiklama SECER
 10  (b) sayfa acilisinda secili kart YOK + fiyat "…'den baslayan" halinde
 11  (c) secimsiz "Sepete Ekle" -> sepete eklenmez + titreme/kirmizi sinifi eklenir (CSS+JS)
 12  (d) secimle fiyat KATSAYILI guncellenir (JS wiring + secenekler.js kuruş matematigi)
 13  (e) alt paragraf ("Sepete ekleyip…") HICBIR urun sayfasinda yok
 14  (f) "WhatsApp'tan Sor" secim SARTI ARAMAZ (link her zaman calisir)

KART SADELESTIRME (Okan, 16 Tem — liste kartlarindan iki oge kalkti):
 20  ana sayfa kartlarinda "Sepete Ekle" butonu ve "Tavsiye:" cipi YOK (hizli-ekleme yolu
     tamamen kalkti -> hicbir UI yolu malzemesiz/varsayilan-PLA kalem ekleyemez); urun
     sayfasinda cartBtn + malzeme kartlari DURUYOR (regresyon)

EYLEM IKONLARI (Okan madde 7, 16 Tem — buyuk butonlar -> Adet satirinda ikon cifti):
 21  (l) kart-secim sayfasinda sayfa alti buyuk buton YOK; Adet satirinda aria-label+title'li
     2 ikon buton VAR (44px dokunma alani CSS'te); SEMALI PARAMETRIK (sari) sayfa da ayni
     kart-secim duzeninde (F kalemi, 16 Tem gece — commit 68cf6939 ile Okan karari)
 22  (m) ikon sepet butonu ayni cartBtn — secimsiz ekleme kapisi + titreme AYNEN calisiyor
 23  (n) WhatsApp ikonu dogru wa.me hedefine gidiyor (statik href + JS canli mesaj guncelleme)
 24  NOBETCI: buyuk buton yolu (build.py BUYUK_BUTONLAR_HTML) hala CANLI — SENTETIK panelsiz
     (semasiz Jeneratör) urunde buyuk butonlar YERINDE, ikon cifti YOK. Test 21'den parametrik
     iddiasi kalkinca bu kod dalini olcen tek test burasidir (Dekorasyon/Oyun-Hobi 23 Tem
     FONKSIYONEL oldu -> gercek katalogda panelsiz urun kalmadi, nobetci sentetik olcer).
 25  KAPI: urunler.json'da FIILEN kullanilan her kategori ya tavsiye uretir ya da testin
     icindeki BILINCLI-BOS listesinde yer alir (yeni kategori sessizce tavsiyesiz kalamaz).

FIKSTUR NOBETI (1 Agu — bu paketin fiksturu KAYMISTI):
 26  Bu dosyadaki iddialarin TAMAMI OZEL URETIM (baski) urun sayfasi icindir: filament cipi,
     malzeme karti, renk butonu, kart-secim kapisi. `"tur":"fiziksel"` tasiyan kayit HAZIR
     TICARI MALDIR ve build.py o sayfaya bu arayuzu BILEREK basmaz (bkz.
     tools/fiziksel-urun-kapisi.py). Fikstur eskiden `urunler[0]` / "ilk fonksiyonel urun"
     ile secildigi icin katalogun basina fiziksel urunler girince testler ANLAMSIZ bir vaka
     uzerinde kirmizi yaniyordu ("7/25") — kod degil FIKSTUR yanlisti, ama cikti bunu
     SOYLEMIYORDU. Artik fikstur `fikstur_sec()` ile EHLIYET suzgecinden gecerek secilir ve
     TEST 26 kaymayi ACIKCA "YANLIS VAKA" diye kirmizi yakar.
"""
import hashlib
import html
import json
import os
import random
import re
import subprocess
import sys
import time

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
sys.path.insert(0, TOOLS)
import filament_ortak

# BUILD SIZINTISI: adim 0'da kosan build.py, asagidaki 4 IZLENEN yasal sayfaya Meta
# piksel enjekte eder ve ana checkout'u KIRLETIR (git status M gizlilik/... vb.). Testler
# uretilmis sayfalara karsi kosulduktan SONRA bu 4 dosyayi HEAD'e geri yukleyip calisma
# agacini temiz birakiyoruz (aksi halde baska bir oturumun genis commit'i uretilmis izleme
# kodunu KAYNAGA sokabilir). Bu liste build.py'nin dokundugu TEK tracked dosya kumesidir
# (urun/, sitemap.xml, robots.txt vb. gitignore'da).
YASAL_SAYFALAR = [
    "gizlilik/index.html", "hakkimizda/index.html",
    "iletisim/index.html", "sss/index.html",
]


def _yasal_sayfalari_geri_yukle():
    """build.py'nin Meta-piksel enjeksiyonuyla kirlettigi 4 yasal sayfayi HEAD'e geri yukle.
    Bu adim KALDIRILIRSA 'git status' KIRLI doner (kirmizi-mutasyon nobeti — kabul testi #5)."""
    subprocess.run(["git", "checkout", "--", *YASAL_SAYFALAR],
                   cwd=ROOT, capture_output=True, text=True)

SONUC = []


# ── FIKSTUR EHLIYETI (SAF — kabul iddialari TEST 26'da) ────────────────────────────────
# 🔴 NEDEN: bu paketin her iddiasi OZEL URETIM (baski) urun sayfasinin arayuzunu olcer.
# `tur == "fiziksel"` kayit HAZIR TICARI MALDIR; build.py o sayfaya filament cipi / malzeme
# karti / renk butonu BILEREK basmaz. Fikstur oraya duserse test "kod kirik" der ama gercekte
# VAKA yanlistir. Bu iki fonksiyon o kaymayi imkansiz kilar (secim) + gorunur yapar (TEST 26).
class FiksturKaymasi(Exception):
    """Fikstur secimi EHIL urun bulamadi. Sessiz/anlamsiz sonuc yerine ACIK duruş."""


def baski_urunu_mu(u):
    """Fikstur EHLIYETI. FAIL-CLOSED: `tur` alani YOK/BOS olan kayit ozel uretim (baski)
    urunudur; tanidigimiz ("fiziksel") ya da TANIMADIGIMIZ her deger fikstur DISIDIR.
    Yarin yeni bir `tur` degeri eklenirse bu paket sessizce kaymak yerine DARALIR.
    `gizli` kayitlar kalici taslaktir; build.py onlarin sayfasini URETMEZ, fikstur/orneklem
    DISI tutulur (aksi halde dosya bulunamadi diye anlamsiz kirmizi yanar)."""
    if not isinstance(u, dict):
        return False
    # gizli kayit = kalici taslak; build.py (products filtresi, gizli) sayfasini URETMEZ -> fikstur/orneklem disi
    if u.get("gizli"):
        return False
    return not (u.get("tur") or "").strip()


def fikstur_sec(urunler, sart, ad):
    """Sarti saglayan ILK EHIL urun (deterministik: katalog sirasi). Yoksa PATLAR —
    fikstursuz kosum "yesil" de "anlamsiz kirmizi" de olmamali."""
    for u in urunler or []:
        if sart(u) and baski_urunu_mu(u):
            return u
    raise FiksturKaymasi(
        "YANLIS VAKA (%s): sarti saglayan EHIL (ozel uretim) urun YOK — bu paketin "
        "iddialari yalniz baski urun sayfasi icin anlamli." % ad)


# ── SUNULAN FILAMENT (SAF — kabul iddialari `--konfigur-testi`, main'de build ONCESI) ────
# 🔴 5 Eki 2026 (SERIT B run 37229683799 kirmizisi): beklenti eskiden HER urunde kategoriden
# turerdi. Ama build.py KONFIGUR-malzemeli urunde cipleri _konfigur_malzeme_html ile YALNIZ
# `konfigur.malzemeler` listesinden basar (filament_html o sayfada kartlar_gizli=True ->
# kategori cipi BASMAZ). Skan Art kategorisi 4 malzeme sunar, konfigur listesi 3 -> "3 != 4"
# SAHTE kirmizisi; 16 konfigur urunu rastgele 20'lik orneklemde ara sira yakalandigi icin
# kirmizi yazi-tura yaniyordu.
def konfigur_malzemeleri(p):
    """Urunun `konfigur.malzemeler` listesi (yoksa/bossa None). build.py ile AYNI kosul:
    `kartlar_gizli=bool(... konfigur and konfigur.get("malzemeler"))`."""
    k = p.get("konfigur")
    if not isinstance(k, dict):
        return None
    return k.get("malzemeler") or None


def sunulan_filamentler(p, filamentler, uygun_mu):
    """Bu urun sayfasinda FIILEN cip olarak basilan filament kayitlari (build.py aynasi).
    (a) konfigur.malzemeler DOLU: liste sirasiyla, filamentler.json'da tanimsiz ad atlanir
        (_konfigur_malzeme_html savunmaci `continue`); kategori suzgeci UYGULANMAZ.
    (b) digerleri — konfigur'u malzemesiz olan DAHIL (kartlar_gizli=False, filament_html
        kategori ciplerini basar): site=True ∧ malzeme kategoriye uygun."""
    malz = konfigur_malzemeleri(p)
    if malz:
        fmap = {f["ad"]: f for f in filamentler}
        return [fmap[m["ad"]] for m in malz
                if isinstance(m, dict) and m.get("ad") in fmap]
    return [f for f in filamentler
            if f.get("site") and uygun_mu(f["ad"], p.get("kategori"))]


def beklenen_rozetler(tavsiye_adlari, sunulan):
    """Rozet YALNIZ basilan cipte durabilir (build iki dalda da `tavs.get(ad)`'i cip
    dongusunun ICINDE okur) -> beklenti = tavsiye ∩ sunulan."""
    adlar = {f["ad"] for f in sunulan}
    return [a for a in tavsiye_adlari if a in adlar]


def konfigur_testi():
    """`python3 tools/filament-test.py --konfigur-testi` — agsiz, build'siz, katalogsuz.
    Sentetik filament listesi + sahte kategori kapisi; gercek build cagrilmaz."""
    fil = [{"ad": "PLA", "site": True}, {"ad": "PETG", "site": True},
           {"ad": "ASA", "site": True}, {"ad": "TPU", "site": True},
           {"ad": "ABS", "site": True}, {"ad": "Karbon", "site": False}]

    def uygun(ad, kat):  # sahte FILAMENT_KATEGORI_HARIC: Dekor'da ABS yok
        return not (ad == "ABS" and kat == "Dekor")

    gecen = toplam = 0

    def ona(kosul, ad):
        nonlocal gecen, toplam
        toplam += 1
        gecen += bool(kosul)
        print("  %s KONFIGUR-%s" % ("✅" if kosul else "❌", ad), flush=True)

    duz = {"id": "d", "kategori": "Dekor"}
    kon = {"id": "k", "kategori": "Dekor", "konfigur": {"malzemeler": [
        {"ad": "PLA", "katsayi": 1.0}, {"ad": "PETG", "katsayi": 1.3},
        {"ad": "ASA", "katsayi": 1.6}]}}
    kon_tanimsiz = {"id": "t", "kategori": "Dekor", "konfigur": {"malzemeler": [
        {"ad": "PLA", "katsayi": 1.0}, {"ad": "YOK-BOYLE", "katsayi": 2.0}]}}
    kon_malzsiz = {"id": "m", "kategori": "Dekor", "konfigur": {"renkler": ["Siyah"]}}
    ad = lambda L: [f["ad"] for f in L]
    ona(ad(sunulan_filamentler(duz, fil, uygun)) == ["PLA", "PETG", "ASA", "TPU"],
        "K1: duz urun KATEGORIDEN (site ∧ uygun; ABS haric, Karbon satis disi)")
    ona(ad(sunulan_filamentler(kon, fil, uygun)) == ["PLA", "PETG", "ASA"],
        "K2: konfigur.malzemeler DOLU -> YALNIZ liste (3, kategori 4 DEGIL)")
    ona(ad(sunulan_filamentler(kon_tanimsiz, fil, uygun)) == ["PLA"],
        "K3: filamentler.json'da tanimsiz malzeme atlanir")
    ona(ad(sunulan_filamentler(kon_malzsiz, fil, uygun)) == ["PLA", "PETG", "ASA", "TPU"],
        "K4: konfigur VAR malzemeler YOK -> filament_html kategori cipleri (build aynasi)")
    ona(beklenen_rozetler(["TPU", "PLA"], sunulan_filamentler(kon, fil, uygun)) == ["PLA"],
        "K5: rozet beklentisi sunulan kumeyle KESISIR (TPU listede yok -> dusulur)")
    return (gecen, toplam)


# ── PARITE CIKIS KODU ESLEMESI (SAF — kabul testi asagida, `--parite-eslem-testi`) ──────
# 🔴 CIKIS KODU SOZLESMESI TEK KAYNAKTADIR: tools/parite-ortak.js dosya basindaki
#    "CIKIS KODU SOZLESMESI" blogu. Burada tablo TEKRARLANMAZ (dort tuketicide dort ayri
#    surum olusmasi tam olarak yasanan hataydi). Bu dosyanin sozlesmedeki YERI:
#        exit 3 -> ATLANDI (GORUNUR sebep, bu testi BLOKLAMAZ)
#    Diger uc tuketici ve gerekceleri o blokta yazilidir; eslesmenin dordu birden
#    tools/parite-sozlesme-test.py ile TEK TEK olculur.
# ⚠️ TUZAK (yasandi): baska bir betigin exit 2'si yanlislikla FAIL sayilmisti. Bu yuzden
# eslesme SAF fonksiyona alindi ve fikstur'le tek tek olculuyor — tahminle degil.
PARITE_GECTI = "GECTI"
PARITE_KIRMIZI = "KIRMIZI"
PARITE_ATLANDI = "ATLANDI"


def parite_sebep_ayikla(cikti):
    """Cikis 3'un GORUNUR sebebi. SAF.

    ⚠️ Sebep metni OLCULEN kanittan turetilir; 'checkout bayat' KESIN HUKUM olarak
    yazilmaz (ayni imza D1'deki yetim satirdan da cikar — parite-ortak.js "TESHIS
    DURUSTLUGU"). Sirasi ONEMLI: fikstur modu ve sert arizalar once."""
    c = cikti or ""
    # 🔴 EN BASTA: kardes depo (pruvo-bot) bu ortamda YOKSA olcum hic KURULAMAMISTIR;
    # asagidaki ag/katalog imzalarindan HICBIRI uretilmez, o yuzden sirasi once.
    if "BOT KAYNAGI YOK" in c:
        return ("olculemedi: BOT KAYNAGI YOK — pruvo-bot AYRI depo (HocA), bu ortamda "
                "(GitHub kosucusu) mevcut degil; ege paritesi BELGELENMEDI")
    if "FIKSTUR MODU" in c:
        return ("olculemedi: FIKSTUR MODU (test-only env) — kanonik katalog/uc OLCULMEDI, "
                "parite BELGELENMEDI")
    # KOD-SENKRON (25 Eki, KraL halef-61): dal index.html arama semantigini degistirdi,
    # uc (D1 marka_arama) merge build'ine kadar origin/main evreninde; ayrisan her sorgu
    # main sitesiyle BIREBIR (parite-test.js kodSenkronMu). Kirmizi varsa cikis 1 olurdu.
    if "sebep=kod-senkron" in c:
        return ("olculemedi: sebep=kod-senkron — uc origin/main sitesiyle birebir, dal "
                "arama semantigi ileride; parite BELGELENMEDI, deploy nobetinde kapanir")
    # VERİ-SENKRON (3 Ara 2026, KraL): dal yalniz VERI degistirdi (urun metni) -> uc
    # (D1 = main verisi) main VERISIYLE kurulan referansa birebir; arama kodu ayni.
    # Kirmizi varsa cikis 1 olurdu. Kapalı (kod farkı / git show hatası) -> KIRMIZI kalir.
    if "sebep=veri-senkron" in c:
        return ("olculemedi: sebep=veri-senkron — uc origin/main VERISIYLE birebir, dal "
                "verisi ileride; parite BELGELENMEDI, deploy nobetinde kapanir")
    # TEK DENEME (BaBa 21 Eki 22:4x): canli < yerel + yayin hali okunamadi -> beklenmez.
    if "sebep=yayin-kuyrugu" in c:
        return ("olculemedi: sebep=yayin-kuyrugu — canli sayi yerelin altinda, TEK deneme "
                "(bekleme 0 sn); parite BELGELENMEDI, deploy nobetinde kapanir")
    # SUPURME (27 Eki, KraL halef-66 — BaBa tik 258 A): id supurmesi tamamlanamadi
    # (SERIT B 40490950948: 199./60. partide dustu). 429 ise mevcut 429 metni (jeton 429);
    # hata basi WAF/ZAMAN ASIMI/TAVAN kelimesi tasiyabilir, o yuzden bu kol onlardan ONCE.
    if "sebep=supurme" in c:
        if "HIZ SINIRI (429)" in c:
            return "olculemedi: hiz siniri (429) — yeniden denemeler tukendi"
        m = re.search(r"sebep=supurme tur=(\S+)", c)
        return ("olculemedi: sebep=supurme tur=%s — id supurmesi tamamlanamadi, 'yerel ⊆ D1' "
                "kaniti yok; parite BELGELENMEDI" % (m.group(1) if m else "diger"))
    if "WAF/UA" in c:
        return "olculemedi: WAF/UA duvari (403) — ayrisma SAYILMADI"
    if "HIZ SINIRI" in c:
        return "olculemedi: hiz siniri (429) — yeniden denemeler tukendi"
    if "ZAMAN ASIMI" in c:
        return "olculemedi: zaman asimi — canli uc susuyor"
    if "TAVAN" in c:
        return "olculemedi: supurme tavani asildi — 'yerel ⊆ D1' kaniti uretilemedi"
    m = re.search(r"D1 FAZLALIGI: yerel=(\d+) < canli=(\d+) \| fazla=(\d+)", c)
    if m:
        return ("olculemedi: katalog farki — yerel %s < canli %s (D1'de %s fazla satir); "
                "sebep AYIRT EDILEMEDI: dal bayat ya da D1'de yetim satir"
                % (m.group(1), m.group(2), m.group(3)))
    if "SENKRON GEC" in c:
        return "olculemedi: katalog farki (senkron gecikmesi ya da yetim satir)"
    return "olculemedi (sebep cikti'da bulunamadi)"


def parite_exit_yorumla(exit_kodu, cikti=""):
    """SAF. Doner (ok, etiket, sebep). ok=False ise TEST 5 KIRMIZI yanar."""
    if exit_kodu == 0:
        return (True, PARITE_GECTI, "")
    if exit_kodu == 3:
        return (True, PARITE_ATLANDI, parite_sebep_ayikla(cikti))
    if exit_kodu == 1:
        return (False, PARITE_KIRMIZI, "aciklanamayan ayrisim (yerelde var/D1'de yok ya da SIRA)")
    if exit_kodu == 2:
        return (False, PARITE_KIRMIZI,
                "test KOSULAMADI (exit 2) — bot kaynagi VAR ama sozlesmesi KIRIK "
                "(beklenen fonksiyon disa aktarilmiyor)")
    return (False, PARITE_KIRMIZI, "beklenmeyen cikis kodu: %s" % exit_kodu)


def parite_jetonu(etiket, sebep):
    """SAF. TEST 5'in makine okunur satiri; tools/serit-b-uc-kapisi.py bunu okur.
    GECTI disindaki her hal parite BORCUDUR (deploy nobetinde kapanir)."""
    if etiket == PARITE_GECTI:
        return "PARITE_TEST5=GECTI"
    if etiket == PARITE_ATLANDI:
        s = sebep or ""
        return "PARITE_TEST5=OLCULEMEDI sebep=%s" % (
            "yayin-kuyrugu" if "sebep=yayin-kuyrugu" in s else
            "kod-senkron" if "sebep=kod-senkron" in s else
            "veri-senkron" if "sebep=veri-senkron" in s else
            "429" if "hiz siniri (429)" in s else
            "supurme" if "sebep=supurme" in s else "diger")
    return "PARITE_TEST5=KIRMIZI"


# ── 429 GORUNURLUGU (27 Eki, KraL halef-64 — BaBa tik 234 (C)(a)) ──────────────────────
# OLCULEN VAKA: SERIT B 40259398624 TEST 5 hiz siniri (429) yeniden denemeleri tukendi;
# jeton `sebep=diger` basti, sayilar CI logunda YOKTU -> borcun sinifi ve buyuklugu
# gorunmedi. Jeton satiri uc kapisi regex'ine sabitli (sebep'ten sonra alan YOK), o yuzden
# sayilar AYRI satira duser. Sayac satiri yoksa `sayac-yok=1` (sessiz bosluk DEGIL).
_SAYAC_RE = re.compile(r"canli istek: (\d+) \(429: (\d+) \| yeniden deneme: (\d+)")
_FREN_RE = re.compile(r"fren suresi (\d+) sn")


def parite_429_satiri(cikti):
    """SAF. 429 tukenmesinde sayilarin makine okunur satiri."""
    c = cikti or ""
    m = _SAYAC_RE.search(c)
    if not m:
        return "PARITE_TEST5_429 sayac-yok=1"
    f = _FREN_RE.findall(c)
    return "PARITE_TEST5_429 istek=%s r429=%s yeniden=%s fren_sn=%s" % (
        m.group(1), m.group(2), m.group(3), f[-1] if f else "0")


def test5_makine_satirlari(etiket, sebep, cikti, bas_utc, son_utc):
    """SAF. TEST 5'in bastigi TUM makine okunur satirlar (calisma zamani YALNIZ bunu basar;
    kabul testi ayni govdeyi olcer). Ilk satir DAIMA jeton."""
    jeton = parite_jetonu(etiket, sebep)
    satirlar = [jeton]
    if jeton.endswith("sebep=429"):
        satirlar.append(parite_429_satiri(cikti))
    if etiket == PARITE_KIRMIZI:
        satirlar.extend(parite_aciklanamayan_satirlari(cikti, bas_utc, son_utc))
    return satirlar


def _parite_node_kos():
    p = subprocess.run(["node", os.path.join(TOOLS, "parite-test.js"), "300"],
                       capture_output=True, text=True, cwd=ROOT)
    return p.returncode, p.stdout + p.stderr


def test5_parite_kos(kos=_parite_node_kos, yaz=None, hata_yaz=None):
    """TEST 5 govdesi. Doner (ok, det). `kos` -> (rc, cikti): uretimde node parite-test.js 300;
    kabul testinde sahte kosucu (ag yok). `yaz`/`hata_yaz` stdout/stderr satir yazicilari."""
    yaz = yaz or (lambda s: print(s, flush=True))
    hata_yaz = hata_yaz or (lambda s: print(s, file=sys.stderr, flush=True))
    bas = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    rc, cikti = kos()
    son = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    ok, et, sb = parite_exit_yorumla(rc, cikti)
    det = "site:%s" % et
    # ⚪ ATLANDI'nin SEBEBI DAIMA GORUNUR olsun: yoksa "yesil sanip gecmek" riski dogar.
    if sb:
        det += " | site: " + sb
    if not ok:
        det += " | " + cikti.strip()[-300:]
    # Makine okunur satirlar (serit-b-uc-kapisi.py jetonu okur): GECTI disi = parite borcu.
    # KIRMIZI TESHISI: 300 karakter kuyrugu adlari KESER -> her sorgu tam satirda.
    for s in test5_makine_satirlari(et, sb, cikti, bas, son):
        yaz(s)
    # A15 NOBETI: ATLANDI sessizce "yesil" gorunmesin — STDERR'e de dusur.
    if et == PARITE_ATLANDI:
        hata_yaz("⚪ PARITE ATLANDI (parite BELGELENMEDI, cikis 3): %s" % det)
    return ok, det


# ── TEST 5 KIRMIZI TESHISI (26 Eki, KraL halef-62) ──────────────────────────────────────
# TUZAK (yasandi, SERIT B 40227520254 attempt 1+2): kirmizida yalniz ciktinin SON 300
# karakteri basiliyordu -> "2 aciklanamayan / 299" sayisi gorundu, sorgu ADLARI kesildi;
# kok/sinif (dal-ici / dal-disi) kurulamadi. Artik her aciklanamayan sorgu ADIYLA +
# TARAFIYLA + UTC zaman damgasiyla makine okunur satira dusar.
_ACIKLANAMAYAN_BLOK = "AYRISAN SORGULAR — AÇIKLANAMAYAN"


def parite_taraf(sebep):
    """SAF. Ayrisimin hangi tarafta oldugu (parite-ortak.js sebep metninden)."""
    s = sebep or ""
    if "YERELDE VAR" in s:
        return "yerel-var-d1-yok"
    if "D1 EKSIK" in s:
        return "d1-eksik"
    if "SIRA farki" in s:
        return "sira"
    return "diger"


def parite_aciklanamayan_ayikla(cikti):
    """SAF. parite-ortak.js'in 'AYRISAN SORGULAR — AÇIKLANAMAYAN' blogundan her sorguyu
    {q, kat, marka, sebep, taraf} olarak cikarir. Blok yoksa []."""
    c = cikti or ""
    i = c.find(_ACIKLANAMAYAN_BLOK)
    if i < 0:
        return []
    satirlar = c[i:].splitlines()[1:]
    out = []
    j = 0
    while j < len(satirlar):
        m = re.match(r'^\s+q=(".*?")(?: kat=(".*?") marka=(.*))?\s*$', satirlar[j])
        if not m:
            if out and not satirlar[j].strip():
                break
            j += 1
            continue
        try:
            q = json.loads(m.group(1))
        except ValueError:
            q = m.group(1)
        try:
            kat = json.loads(m.group(2)) if m.group(2) else None
        except ValueError:
            kat = m.group(2)
        marka = m.group(3).strip() if m.group(3) else None
        sebep = ""
        if j + 1 < len(satirlar):
            m2 = re.match(r"^\s+-> (.*)$", satirlar[j + 1])
            if m2:
                sebep = m2.group(1)
                j += 1
        out.append({"q": q, "kat": kat, "marka": marka, "sebep": sebep,
                    "taraf": parite_taraf(sebep)})
        j += 1
    return out


def parite_aciklanamayan_satirlari(cikti, bas_utc, son_utc):
    """SAF. Her aciklanamayan sorgu icin makine okunur satir. Blok bulunamazsa bunu
    ACIKCA soyleyen tek satir (sessiz bos liste YOK)."""
    kalemler = parite_aciklanamayan_ayikla(cikti)
    if not kalemler:
        return ["PARITE_TEST5_ACIKLANAMAYAN yok-blok=1 bas=%s son=%s "
                "(cikti'da '%s' blogu BULUNAMADI)" % (bas_utc, son_utc, _ACIKLANAMAYAN_BLOK)]
    return ["PARITE_TEST5_ACIKLANAMAYAN q=%s taraf=%s kat=%s marka=%s bas=%s son=%s sebep=%s"
            % (json.dumps(k["q"], ensure_ascii=False), k["taraf"],
               json.dumps(k["kat"], ensure_ascii=False), k["marka"] or "null",
               bas_utc, son_utc, k["sebep"]) for k in kalemler]


def parite_eslem_testi():
    """`python3 tools/filament-test.py --parite-eslem-testi` — agsiz, build'siz fikstur."""
    kalan = []

    def ona(kosul, ad):
        print("  %s %s" % ("✅" if kosul else "❌", ad))
        if not kosul:
            kalan.append(ad)

    # VERI CAPASI YOK: asagidaki sayilar SENTETIK fikstur girdisidir, gercek katalog/sorgu
    # sayisi DEGILDIR (atil bir "1199" literali burada capa gorevi goruyordu — kaldirildi).
    ok, et, sb = parite_exit_yorumla(0, "SONUC: BIREBIR PARITE ✅ (N sorgu, site ile ayni)")
    ona(ok and et == PARITE_GECTI and sb == "", "exit 0 -> GECTI")

    ok, et, sb = parite_exit_yorumla(1, "SONUC: PARITE YOK ❌ (7 aciklanamayan / 300 sorgu)")
    ona((not ok) and et == PARITE_KIRMIZI, "exit 1 -> KIRMIZI")

    cikti3 = ("  D1 FAZLALIGI: yerel=1234 < canli=1299 | fazla=65 satir; supurme kaniti: "
              "yerel id'lerin TAMAMI D1'de. SEBEP AYIRT EDILEMEDI -> (a) dal/checkout BAYAT "
              "ya da (b) D1'de YETIM satir.\n"
              "⚪ SENKRON GECİKMESİ / KATALOG FARKI (108 ayrisim) — PARITE KIRIK DEGIL.")
    ok, et, sb = parite_exit_yorumla(3, cikti3)
    ona(ok and et == PARITE_ATLANDI, "exit 3 -> ATLANDI (KIRMIZI DEGIL)")
    ona("1234" in sb and "1299" in sb and "65" in sb,
        "exit 3 sebebi SAYIYLA GORUNUR (olculen kanit)")
    ona("AYIRT EDILEMEDI" in sb and "yetim" in sb.lower(),
        "exit 3 sebebi KESIN HUKUM basmiyor (iki olasilik ADIYLA)")

    ok, et, sb = parite_exit_yorumla(3, "⚪ ÖLÇÜLEMEDİ: WAF/UA — canli uc HTTP 403 dondu")
    ona(ok and et == PARITE_ATLANDI and "WAF/UA" in sb, "exit 3 (WAF/UA) -> ATLANDI + sebep")

    ok, et, sb = parite_exit_yorumla(3, "⚪ ÖLÇÜLEMEDİ: HIZ SINIRI (429) — 3 deneme TUKENDI")
    ona(ok and et == PARITE_ATLANDI and "429" in sb, "exit 3 (429) -> ATLANDI + sebep")

    ok, et, sb = parite_exit_yorumla(3, "⚪ ÖLÇÜLEMEDİ: ZAMAN ASIMI (20000 ms/istek)")
    ona(ok and et == PARITE_ATLANDI and "zaman asimi" in sb.lower(),
        "exit 3 (zaman asimi) -> ATLANDI + sebep")

    ok, et, sb = parite_exit_yorumla(3, "⚪ ÖLÇÜLEMEDİ: TAVAN — supurme TAVANI asildi")
    ona(ok and et == PARITE_ATLANDI and "tavan" in sb.lower(),
        "exit 3 (supurme tavani) -> ATLANDI + sebep")

    # A15 NOBETI: alt-kume/fikstur kosumu ATLANDI'ya dusse bile sebebi tuketiciye ULASMALI.
    ok, et, sb = parite_exit_yorumla(3, "⚠️ FIKSTUR MODU: test-only env verildi (PARITE_URUNLER)")
    ona(ok and et == PARITE_ATLANDI and "FIKSTUR MODU" in sb,
        "exit 3 (PARITE_URUNLER/fikstur modu) -> ATLANDI + GORUNUR uyari (yutulmaz)")

    # TEK DENEME: Pages kuyrugu ATLANDI'dir (yesil DEGIL) ve jetonu makine okunur kalir.
    ok, et, sb = parite_exit_yorumla(
        3, "   • OLCULEMEDI sebep=yayin-kuyrugu: canli=40 < yerel=43, 3 id canlida yok")
    ona(ok and et == PARITE_ATLANDI and "sebep=yayin-kuyrugu" in sb,
        "exit 3 (yayin kuyrugu) -> ATLANDI + sebep=yayin-kuyrugu")
    ona(parite_jetonu(et, sb) == "PARITE_TEST5=OLCULEMEDI sebep=yayin-kuyrugu",
        "yayin kuyrugu jetonu: PARITE_TEST5=OLCULEMEDI sebep=yayin-kuyrugu")
    # KOD-SENKRON (25 Eki): uc main evreninde, dal ileride -> ATLANDI (borc), jeton ADIYLA.
    ok, et, sb = parite_exit_yorumla(
        3, "   • KOD-SENKRON: 3 sorgu yalniz dal index.html arama semantigiyle ayrisiyor "
           "(uc = origin/main sitesi) -> parite BELGELENMEDI sebep=kod-senkron "
           "kapanis=deploy-nobeti")
    ona(ok and et == PARITE_ATLANDI and "sebep=kod-senkron" in sb,
        "exit 3 (kod-senkron) -> ATLANDI + sebep=kod-senkron")
    ona(parite_jetonu(et, sb) == "PARITE_TEST5=OLCULEMEDI sebep=kod-senkron",
        "kod-senkron jetonu: PARITE_TEST5=OLCULEMEDI sebep=kod-senkron")
    # VERİ-SENKRON (3 Ara 2026): dal yalniz VERI degistirdi -> uc main VERISIYLE birebir;
    # ayrica ACIKLANAMAYAN varsa cikis 1 KIRMIZI kalir (sinif kirmiziyi MASKELEMEZ).
    ok, et, sb = parite_exit_yorumla(
        3, "   • VERİ-SENKRON: 2 sorgu yalniz dal VERİSİ ile ayrisiyor (uc = origin/main "
           "verisi) -> parite BELGELENMEDI sebep=veri-senkron kapanis=deploy-nobeti")
    ona(ok and et == PARITE_ATLANDI and "sebep=veri-senkron" in sb,
        "exit 3 (veri-senkron) -> ATLANDI + sebep=veri-senkron")
    ona(parite_jetonu(et, sb) == "PARITE_TEST5=OLCULEMEDI sebep=veri-senkron",
        "veri-senkron jetonu: PARITE_TEST5=OLCULEMEDI sebep=veri-senkron")
    ok, et, sb = parite_exit_yorumla(
        1, "VERİ-SENKRON (2 sorgu) ...\nSONUC: PARITE YOK ❌ (1 aciklanamayan / 300 sorgu)")
    ona((not ok) and et == PARITE_KIRMIZI,
        "TERS YON: veri-senkron + aciklanamayan -> exit 1 KIRMIZI (sinif kirmiziyi MASKELEMEZ)")
    # SUPURME (27 Eki, BaBa tik 258 A): SERIT B 40490950948 vakasi ADIYLA, 'diger' DEGIL.
    # Hata basi kasten TAVAN/ZAMAN ASIMI sozu tasir: supurme kolu onlardan ONCE okunmali.
    ok, et, sb = parite_exit_yorumla(
        3, "   ⚪ OLCULEMEDI sebep=supurme tur=AG | id supurmesi TAMAMLANAMADI -> kanit "
           "URETILEMEDI | hata: istek yapilamadi (ZAMAN ASIMI sonrasi, TAVAN degil)")
    ona(ok and et == PARITE_ATLANDI and parite_jetonu(et, sb) ==
        "PARITE_TEST5=OLCULEMEDI sebep=supurme",
        "supurme jetonu: PARITE_TEST5=OLCULEMEDI sebep=supurme (diger/tavan DEGIL)")
    ok, et, sb = parite_exit_yorumla(
        3, "   ⚪ OLCULEMEDI sebep=supurme tur=429 | HIZ SINIRI (429) | id supurmesi "
           "TAMAMLANAMADI | hata: HTTP 429 (hiz siniri, 8/8)")
    ona(ok and et == PARITE_ATLANDI and parite_jetonu(et, sb) ==
        "PARITE_TEST5=OLCULEMEDI sebep=429",
        "supurme 429 ise jeton 429 (429 supurmeden ONCE okunur)")
    # TERS YON: kod-senkron sozu gecse bile cikis 1 KIRMIZI kalir (bypass DEGIL).
    ok, et, sb = parite_exit_yorumla(
        1, "KOD-SENKRON (2 sorgu) ...\nSONUC: PARITE YOK ❌ (1 aciklanamayan / 300 sorgu)")
    ona((not ok) and et == PARITE_KIRMIZI,
        "TERS YON: kod-senkron + aciklanamayan -> exit 1 KIRMIZI (sinif kirmiziyi MASKELEMEZ)")
    ona(parite_jetonu(PARITE_GECTI, "") == "PARITE_TEST5=GECTI",
        "GECTI jetonu: PARITE_TEST5=GECTI")
    ona(parite_jetonu(PARITE_ATLANDI, "olculemedi: WAF/UA duvari (403)") ==
        "PARITE_TEST5=OLCULEMEDI sebep=diger",
        "baska exit 3 jetonu OLCULEMEDI sebep=diger (GECTI'ye dusmez)")
    # 429 GORUNURLUGU (27 Eki): SERIT B 40259398624 vakasinin BIREBIR metni.
    c429 = ("⚪ ÖLÇÜLEMEDİ: HIZ SINIRI (429) — adaptif fren tavanda, 8 deneme TUKENDI "
            "(fren 1000 ms, fren suresi 412 sn / butce 2400 sn duvar saati)\n"
            "canli istek: 455 (429: 61 | yeniden deneme: 61 | supurme partisi: 0)\n"
            "adaptif hiz freni: aralik 1000 ms | fren suresi 415 sn / butce 2400 sn (duvar saati)")
    ok, et, sb = parite_exit_yorumla(3, c429)
    ona(ok and et == PARITE_ATLANDI and parite_jetonu(et, sb) ==
        "PARITE_TEST5=OLCULEMEDI sebep=429",
        "429 tukenmesi jetonu ADIYLA: PARITE_TEST5=OLCULEMEDI sebep=429 (diger DEGIL)")
    ona(parite_429_satiri(c429) == "PARITE_TEST5_429 istek=455 r429=61 yeniden=61 fren_sn=415",
        "429 sayac satiri: istek/r429/yeniden/fren_sn (son fren suresi)")
    ona(parite_429_satiri("HIZ SINIRI (429)") == "PARITE_TEST5_429 sayac-yok=1",
        "429 sayac satiri yoksa sayac-yok=1 (sessiz bosluk DEGIL)")
    ona(test5_makine_satirlari(et, sb, c429, "T0", "T1") ==
        ["PARITE_TEST5=OLCULEMEDI sebep=429",
         "PARITE_TEST5_429 istek=455 r429=61 yeniden=61 fren_sn=415"],
        "TEST 5 basilan satirlar (429): jeton + sayac satiri, baska satir YOK")
    ona(test5_makine_satirlari(PARITE_GECTI, "", "", "T0", "T1") == ["PARITE_TEST5=GECTI"],
        "TEST 5 basilan satirlar (GECTI): yalniz jeton")
    # GERCEK TEST 5 GOVDESI sahte kosucuyla (ag yok): calisma zamani yolu da olculur.
    _out, _err = [], []
    _ok, _det = test5_parite_kos(kos=lambda: (3, c429), yaz=_out.append, hata_yaz=_err.append)
    ona(_ok and _out == ["PARITE_TEST5=OLCULEMEDI sebep=429",
                         "PARITE_TEST5_429 istek=455 r429=61 yeniden=61 fren_sn=415"]
        and len(_err) == 1 and "hiz siniri (429)" in _err[0],
        "TEST 5 govdesi (sahte 429 kosumu): stdout jeton + sayac satiri, stderr ATLANDI uyarisi")
    # Kahin uc kapisinin KENDI regex'i (ikinci kopya yazilmaz).
    import importlib.util
    _sp = importlib.util.spec_from_file_location(
        "serit_b_uc_kapisi", os.path.join(TOOLS, "serit-b-uc-kapisi.py"))
    _uc = importlib.util.module_from_spec(_sp)
    _sp.loader.exec_module(_uc)
    _m = _uc.PARITE_JETON.search(parite_jetonu(et, sb))
    ona(_m is not None and _m.group(1) == "OLCULEMEDI" and _m.group(2) == "429",
        "429 jetonu uc kapisinin PARITE_JETON regex'ine uyar (sebep=429 okunur)")

    ok, et, sb = parite_exit_yorumla(2, "index.js'te urunAra() bulunamadi")
    ona((not ok) and et == PARITE_KIRMIZI, "exit 2 -> KIRMIZI (fail-closed, kosulamadi)")

    # 🔴 6 Eyl 2026 — UCUNCU SINIF (kaynak YOK) artik 2'ye DEGIL 3'e duser. Iki kollu
    # nobet: (a) ortam olgusu ATLANDI olmali, (b) sozlesme kirigi KIRMIZI KALMALI.
    # (b) olmadan bu degisiklik bir BYPASS'a donusurdu.
    ok, et, sb = parite_exit_yorumla(
        3, "⚪ ÖLÇÜLEMEDİ: BOT KAYNAGI YOK — /Users/okan/dev/pruvo-bot/worker/src/index.js")
    ona(ok and et == PARITE_ATLANDI and "BOT KAYNAGI YOK" in sb,
        "exit 3 (BOT KAYNAGI YOK) -> ATLANDI + sebep ADIYLA (CI'da kardes depo yok)")
    ona("AYRI depo" in sb and "BELGELENMEDI" in sb,
        "exit 3 (BOT KAYNAGI YOK) sebebi 'yesil' DEMIYOR (parite belgelenmedi diyor)")
    ok2, et2, sb2 = parite_exit_yorumla(2, "index.js'te markaSorguKanonu() bulunamadi")
    ona((not ok2) and et2 == PARITE_KIRMIZI and "sozlesmesi KIRIK" in sb2,
        "TERS YON: kaynak VAR + sozlesme KIRIK -> hala KIRMIZI (bypass DEGIL)")

    ok, et, sb = parite_exit_yorumla(None, "zaman asimi")
    ona((not ok) and et == PARITE_KIRMIZI, "exit None -> KIRMIZI")

    # TEST 5 KIRMIZI TESHISI: adlar + taraf + zaman kesilmeden cikar
    kirmizi_cikti = (
        "baslik\n\nAYRISAN SORGULAR — AÇIKLANAMAYAN (ilk 25):\n"
        '  q="leica m3" kat="Kamera" marka="Leica"\n'
        "    -> YERELDE VAR / D1 ARAMASINDA YOK: en az 1 urun (Ege GOREMEZ = x)\n"
        '  q="byd"\n'
        "    -> SIRA farki (katalog farkiyla aciklanamaz) 3. sirada: /ara=a yerel=b\n"
        "\nSONUC: PARITE YOK ❌ (2 aciklanamayan / 299 sorgu) [/ara Worker]\n")
    k = parite_aciklanamayan_ayikla(kirmizi_cikti)
    ona(len(k) == 2, "aciklanamayan blok: 2 sorgu ADIYLA cikti")
    ona(bool(k) and k[0]["q"] == "leica m3" and k[0]["kat"] == "Kamera"
        and k[0]["taraf"] == "yerel-var-d1-yok", "1. sorgu q/kat/taraf=yerel-var-d1-yok")
    ona(len(k) > 1 and k[1]["q"] == "byd" and k[1]["kat"] is None and k[1]["taraf"] == "sira",
        "2. sorgu (kat'siz) taraf=sira")
    sat = parite_aciklanamayan_satirlari(kirmizi_cikti, "T0", "T1")
    ona(len(sat) == 2 and all("bas=T0 son=T1" in x for x in sat)
        and 'q="leica m3"' in sat[0], "makine satiri: ad + zaman damgasi")
    ona(parite_taraf("D1 EKSIK eslesme: /ara toplam=1 < yerel=2") == "d1-eksik",
        "taraf: D1 EKSIK -> d1-eksik")
    bos = parite_aciklanamayan_satirlari("SONUC: PARITE YOK ❌ (1 aciklanamayan / 3 sorgu)",
                                         "T0", "T1")
    ona(len(bos) == 1 and "yok-blok=1" in bos[0],
        "TERS YON: blok yoksa SESSIZ bos liste DEGIL, 'yok-blok=1' satiri")
    ona(parite_aciklanamayan_ayikla("") == [], "bos cikti -> []")

    print("-" * 70)
    if kalan:
        print("PARITE ESLEM FIKSTURU: %d iddia KALDI ❌" % len(kalan))
        return 1
    print("PARITE ESLEM FIKSTURU: hepsi YESIL ✅")
    return 0


def ehil_testi(urunler):
    """`python3 tools/filament-test.py --ehil-testi` — agsiz, build'siz fikstur.
    baski_urunu_mu'nun EHLIYETI: duz kayit EHIL, gizli/tur=fiziksel EHIL DEGIL; GERCEK
    katalog + sentetik gizli kayitta EHIL seciminden gizli SIFIR kacar VE gercek katalogda
    gizli = 0 (Okan kurali 6 Eki 2026)."""
    gecen = 0
    toplam = 0

    def ona(kosul, ad):
        nonlocal gecen, toplam
        toplam += 1
        if kosul:
            gecen += 1
            print("  ✅ EHIL-%s" % ad, flush=True)
        else:
            print("  ❌ EHIL-%s" % ad, flush=True)

    ona(baski_urunu_mu({"id": "x"}) is True, "E1: duz kayit EHIL (id='x')")
    ona(baski_urunu_mu({"id": "x", "gizli": True}) is False,
        "E2: gizli=True kayit EHIL DEGIL")
    ona(baski_urunu_mu({"id": "x", "tur": "fiziksel"}) is False,
        "E3: tur='fiziksel' kayit EHIL DEGIL")
    ona(baski_urunu_mu({"id": "x", "gizli": False}) is True,
        "E4: gizli=False olan duz kayit EHIL")
    # OKAN 6 Eki 2026: `gizli` alani YASAK -> gercek katalogda gizli kayit 0. E5'in ayirt
    # ediciligi artik gercek gizli kayda degil, kataloga EKLENEN sentetik gizli kayda dayanir.
    sinama = list(urunler) + [{"id": "sinama-gizli-ehil", "gizli": True}]
    gizli_ehilde = [u for u in sinama if baski_urunu_mu(u) and u.get("gizli")]
    ona(len(gizli_ehilde) == 0 and len(sinama) > len(urunler),
        "E5: GERCEK katalog + 1 sentetik gizli kayit -> EHIL seciminden gizli SIFIR kacar (len=%d)"
        % len(gizli_ehilde))
    toplam_gizli = sum(1 for u in urunler if "gizli" in u)
    ona(toplam_gizli == 0,
        "E6: GERCEK katalogda `gizli` alanli kayit = 0 (Okan kurali 6 Eki; count=%d)"
        % toplam_gizli)
    return (gecen, toplam)


def kayit(no, ad, gecti, detay=""):
    SONUC.append((no, ad, gecti, detay))
    print("  %s TEST %d — %s%s" % ("✅" if gecti else "❌", no, ad,
                                   (" | " + detay) if detay else ""), flush=True)


def sayfa(pid):
    """URETILEN urun sayfasinin YAYIN YUZEYI (sayfa + referans ettigi /varlik/ dosyalari).

    2 Agu 2026: ortak CSS/JS sayfaya gomulu olmaktan cikip icerik-adresli
    /varlik/<ad>-<hash> dosyalarina tasindi. Ham index.html okunursa bu testin aradigi
    kural (44x44 dokunma alani, renk butonu mantigi, canli WhatsApp mesaji ...) hala
    TARAYICIYA INIYOR ama bu metinde bulunmaz -> olcum SESSIZCE korelir, test yalanci
    yesil yanar. TEK KAYNAK sargi: tools/yayin_yuzey.py."""
    import yayin_yuzey
    with open(os.path.join(ROOT, "urun", pid, "index.html"), encoding="utf-8") as f:
        return yayin_yuzey.govde(f.read(), ROOT)


def main():
    # ---- 1'in on-eksi (SHA256) burada ALINIR, karsilastirmasi TEST 1'de EN SONDA yapilir.
    # Eski eksen "git diff --name-only -- urunler.json" BOS olsun idi; bu checkout 5 ev
    # paylasiyor, komşunun meşru yarim isi dosyayi kirletiyor ve kapı kırmızı yanıyordu
    # (paylasilan agacta komsunun durumu, iddia olmasi gereken sey degil — olculdu 16 Agu).
    # Yeni eksen: BU KOSUM urunler.json'a YAZDI MI? once/sonra sha256 esitligi.
    with open(os.path.join(ROOT, "urunler.json"), "rb") as f:
        URUNLER_JSON_SHA_ONCE = hashlib.sha256(f.read()).hexdigest()


    try:

        with open(os.path.join(ROOT, "urunler.json"), encoding="utf-8") as f:
            urunler = json.load(f)
        # ---- 27 EHIL NOBETI: fikstur secimi EHIL OLMAYAN bir kaydi orneklediginde sayfa
        # uretilmez (build.py gizli'yi filtreler) ve "dosya bulunamadi" diye ANLAMSIZ kirmizi
        # yanar — TEST 26 kayma nobetinin ayni sebeple burada da gerekli. Build ONCESI kos:
        # katalog zaten build girdisi, build'in EK bir sey degistirmesi (gizli ekleme vb.)
        # bu nobeti yaniltmamali.
        _gecen, _toplam = ehil_testi(urunler)
        if _gecen != _toplam:
            print("  ❌ TEST 27 — EHIL NOBETI | baski_urunu_mu EHIL DEGIL "
                  "(%d/%d gecti) — orneklem kirmizi yanar, build durur" %
                  (_gecen, _toplam), flush=True)
            sys.exit(1)
        # ---- 28 KONFIGUR NOBETI (saf, build ONCESI): TEST 2'nin beklenti fonksiyonu
        # konfigur-malzemeli dali build.py'deki gibi ayiriyor mu. Kategori dalina geri
        # cevrilirse (5 Eki oncesi hal) burasi kirmizi yanar.
        _gecen, _toplam = konfigur_testi()
        kayit(28, "KONFIGUR NOBETI: sunulan_filamentler build aynasi (%d/%d)"
              % (_gecen, _toplam), _gecen == _toplam)

        print("0) tools/build.py calisiyor (uretim taze olsun)...", flush=True)
        r = subprocess.run([sys.executable, os.path.join(TOOLS, "build.py")],
                           capture_output=True, text=True, cwd=ROOT)
        if r.returncode != 0:
            print(r.stdout + r.stderr)
            sys.exit("build.py HATA verdi — testler kosulmadi.")
        print("   " + r.stdout.strip())

        with open(os.path.join(ROOT, "urunler.json"), encoding="utf-8") as f:
            urunler = json.load(f)
        ref = filament_ortak.referans()
        site_fil = [f for f in ref["filamentler"] if f.get("site")]

        # ── FIKSTUR SECIMI (TEK YER — kayma nobeti TEST 26) ────────────────────────────────
        # TEK KAYNAK: build.FONKSIYONEL_KATEGORILER (elle kopya YOK -> drift olmaz).
        import importlib
        build = importlib.import_module("build")
        # YAYIN YUZEYI SARGISI (2 Agu 2026): sayfanin ORTAK CSS/JS'i artik gomulu degil,
        # icerik-adresli /varlik/<ad>-<hash> dosyalarindan REFERANSLA geliyor. Bu test
        # sayfanin <style>/<script> govdesinde kural (44x44 dokunma alani, renk butonu
        # mantigi ...) ariyor; ham HTML'i okursa aradigi kural TARAYICIYA INMEYE DEVAM
        # ETTIGI HALDE metinde bulunmaz -> olcum SESSIZCE korelir. TEK KAYNAK sargi:
        # tools/yayin_yuzey.py referanslari icerikleriyle yerine koyar.
        if not getattr(build.render_product, "_yayin_yuzeyli", False):
            yayin_yuzey = importlib.import_module("yayin_yuzey")
            _ham = build.render_product

            def _sarili(*a, **k):
                return yayin_yuzey.govde(_ham(*a, **k))
            _sarili._yayin_yuzeyli = True
            build.render_product = _sarili
        FONK = set(build.FONKSIYONEL_KATEGORILER)

        # 🔴 KATEGORI SUZGECI (14 Agu): "sitede satilan malzeme" ile "BU SAYFADA sunulan
        # malzeme" ARTIK AYNI SEY DEGIL. ABS satilir ama Ev/Ofis/Dekorasyon/Skan Art/
        # Oyun-Hobi'de sunulmaz (secenekler.js FILAMENT_KATEGORI_HARIC; ureteci build.py
        # okur). Beklenti bu yuzden SABIT bir sayi degil, urunun kategorisinden TURER —
        # elle sayi yazsaydik fikstur haric bir kategoriye dustugu gun SAHTE kirmizi
        # yanardi ve gercek bir eksik cip'ten ayirt edilemezdi.
        # 🔴 5 Eki: konfigur-malzemeli urunde kategori DEGIL konfigur listesi (bkz.
        # sunulan_filamentler — saf, build'siz kabulu `--konfigur-testi`).
        def sunulan_fil(p):
            """Bu urun sayfasinda FIILEN cip olarak basilan filament kayitlari."""
            return sunulan_filamentler(p, ref["filamentler"],
                                       build.malzeme_kategori_uygun_mu)

        def sunulmayan_fil(p):
            """Bu sayfada basilMAYAcak kayitlar: satisa kapali olanlar + kategori disi olanlar."""
            sunulan = {f["ad"] for f in sunulan_fil(p)}
            return [f for f in ref["filamentler"] if f["ad"] not in sunulan]
        # HAVUZ = TEST 2'nin ornekleme evreni; fiziksel (hazir ticari mal) kayit DISARIDA.
        # Eskiden duz `random.sample(urunler, 20)` idi ve katalogtaki 806 fiziksel urun yuzunden
        # her kosumda ~%63 olasilikla anlamsiz kirmizi yaniyordu (olculdu).
        havuz = [u for u in urunler if baski_urunu_mu(u)]
        # 🔴 19 Eki (SERIT B 39162510914 TEST 7/9 KIRMIZI): katalog basina konfigurlu
        # Figur/Fidget eklendi; o sayfalarda kart-secim ve cip balonu BILEREK yok
        # (kartlar_gizli, cipler `_konfigur_malzeme_html`den — TEST 28 + TEST 2 olcer).
        # TEST 7/9 iddialari STANDART urun sayfasina aittir -> konfigurlu urun fikstur DISI.
        try:
            ornek_urun = fikstur_sec(
                urunler, lambda u: not u.get("parametrik") and not u.get("konfigur"),
                "ornek urun sayfasi")
            fonk_urun = fikstur_sec(
                urunler, lambda u: u.get("kategori") in FONK and not u.get("parametrik")
                and not u.get("konfigur"),
                "fonksiyonel kart-secim sayfasi")
            # 22 Ara 2026: parametrik (sari) seri katalogdan SILINDI (Okan penceresi). Katalogda
            # `parametrik` alanli kayit HIC yoksa bu sinifin sayfasi da yoktur -> fikstur ASKIDA
            # (par_u=None, TEST 21/26 parametrik kollari kosmaz ve bunu ACIKCA yazar). Kayit
            # VARSA ama hicbiri EHIL degilse bu kayma'dir ve eskisi gibi PATLAR: askiya alma
            # yalniz "sinif katalogda yok" durumunu kapsar, "sinif var, fikstur kaydi" durumunu degil.
            par_katalogda = sum(1 for u in urunler if isinstance(u, dict) and u.get("parametrik"))
            if par_katalogda:
                par_u = fikstur_sec(urunler, lambda u: bool(u.get("parametrik")),
                                    "parametrik (sari) sayfa")
            else:
                par_u = None
        except FiksturKaymasi as e:
            # Fikstursuz kosum RAPOR URETMEZ: sessizce anlamsiz kirmizi yakmaktansa DUR.
            print("  ❌ TEST 26 — FIKSTUR NOBETI | %s" % e, flush=True)
            sys.exit(1)
        ornek_sayfa = sayfa(ornek_urun["id"])
        fs = sayfa(fonk_urun["id"])
        ps21 = sayfa(par_u["id"]) if par_u is not None else None
        if par_u is None:
            print("  ℹ️  PARAMETRIK FIKSTUR ASKIDA: katalogda `parametrik` alanli kayit 0 "
                  "(sinif silindi) — TEST 21/26 parametrik kollari kosmaz; kayit geri gelirse "
                  "fikstur yeniden secilir.", flush=True)

        # ---- 1) urunler.json bu kosumda DEGISMEMIS — sha256 once/sonra esit
        # Eski eksen "git diff --name-only -- urunler.json" BOS olsun idi; paylasilan checkout'ta
        # komsunun kirli agaci kapıyı YAKIYORDU (TEST 1 = komsunun durumu, paketin iddiasi degil).
        # Karsilastirma main()'in SONUNDA yapilir (URUNLER_JSON_SHA_ONCE ile AFTER).

        # ---- 2) 20 rastgele urun sayfasi (parametrik KAPSAMI garantili): cipler + rozet + balon
        # DETERMINIZM: 7903 urunun yalnizca 21'i parametrik -> duz random.sample parametrigi
        # ~%5 olasilikla yakalar; test o yuzden yazi-tura kirmizi/yesil olurdu. Rastgeleligi
        # koruyoruz (genis kapsam) ama en az BIR parametrik urunu ZORLA orneklemin icine koyuyoruz.
        par_hepsi = [u for u in havuz if u.get("parametrik")]
        ornek = random.sample(havuz, 20)
        if par_hepsi and not any(u.get("parametrik") for u in ornek):
            ornek[random.randrange(len(ornek))] = random.choice(par_hepsi)
        # 🔴 5 Eki: KONFIGUR-malzemeli dal da ayni sebeple ZORLA orneklenir (16/~8000 kayit;
        # zorlanmazsa konfigur dalinin duzeltmesi cogu kosumda OLCULMEZ). Parametrik slotu
        # EZILMEZ (konfigur ile parametrik birlikte olamaz -> ayri slot secilir).
        kon_hepsi = [u for u in havuz if konfigur_malzemeleri(u)]
        if kon_hepsi and not any(konfigur_malzemeleri(u) for u in ornek):
            _bos = [i for i, u in enumerate(ornek) if not u.get("parametrik")]
            ornek[random.choice(_bos)] = random.choice(kon_hepsi)
        hatalar = []
        for p in ornek:
            s = sayfa(p["id"])
            # 🔴 11 Agu: bir cip ONDEN SECILI gelir (`class="fil-cip ... secili"`), sessiz
            # sepet arizasinin onarimi. Sayim kalibi `( tavsiyeli)?` ile SABITLENMISTI ->
            # secili cipi SAYMIYORDU ve "3 != 4" diye SAHTE kirmizi yakiyordu. Kalip artik
            # sinif listesini bir BUTUN olarak okur (fil-cip ile BASLAYAN sinif dizesi).
            # ⚠️ Kapsayicinin sinifi `fil-cipler` -> `fil-cip[^"]*` onu da SAYAR (ilk yazimda
            # sayardi, 5 != 4 sahte kirmizisi). Sinif adi TAM eslesmeli: "fil-cip" ya da
            # "fil-cip <bir seyler>".
            beklenen_cip = sunulan_fil(p)
            cip_n = len(re.findall(r'class="fil-cip(?:\s[^"]*)?"', s))
            if cip_n != len(beklenen_cip):
                hatalar.append("%s (%s): cip sayisi %d != %d"
                               % (p["id"], p.get("kategori"), cip_n, len(beklenen_cip)))
                continue
            for f in beklenen_cip:
                if html.escape(f["uzun"], quote=True) not in s:
                    hatalar.append("%s: '%s' balon metni birebir degil" % (p["id"], f["ad"]))
            for f in sunulmayan_fil(p):
                if html.escape(f["uzun"], quote=True) in s:
                    hatalar.append("%s (%s): '%s' sunulmadigi halde cip olarak var"
                                   % (p["id"], p.get("kategori"), f["ad"]))
            # OZEL KILIF YOK: F kalemi (Okan, 16 Tem gece) sonrasi parametrik (sari) sayfa normal
            # sayfayla BIREBIR -> rozet beklentisi HER uronde ayni sekilde kategoriden turer.
            # Bugun "Jeneratör" kategoriTavsiye haritasinda olmadigi icin sonuc bos liste cikiyor
            # (ayni bosluk TEST 25 kapisinda BILINCLI olarak kayitli); harita doldurulunca bu
            # test rozeti gormek isteyecek.
            beklenen = beklenen_rozetler([t["ad"] for t in filament_ortak.tavsiyeler(
                p.get("kategori"), p.get("tavsiyeFilament"))], beklenen_cip)
            rozetli = [m.group(1) for m in re.finditer(
                r'fil-cip tavsiyeli[^>]*>.*?<span class="fil-ad">([^<]+)</span>', s)]
            if sorted(rozetli) != sorted(beklenen):
                hatalar.append("%s (%s): rozet %s != beklenen %s"
                               % (p["id"], p.get("kategori"), rozetli, beklenen))
        kayit(2, "20 rastgele sayfa (+en az 1 parametrik, +en az 1 konfigur [%d havuzda]): "
              "cip sayisi KATEGORIDEN turer (en cok %d; Karbon HARIC, ABS haric kategoride "
              "DUSER), konfigur-malzemeli urunde konfigur LISTESINDEN + rozet (∩ sunulan) + "
              "balon birebir + dogru tavsiye" % (len(kon_hepsi), len(site_fil)),
              not hatalar, "; ".join(hatalar[:4]))

        # ---- 3) yasak ifadeler: uretilen HICBIR sayfada "3d bask" / "her renk" yok
        yasak = []
        for pat in ["3d bask", "her renk"]:
            g = subprocess.run(["grep", "-rli", pat, "urun", "malzeme-rehberi",
                                "teslimat-iade", "mesafeli-satis", "filament-veri.js",
                                "sitemap.xml", "index.html", "sss", "hakkimizda",
                                "iletisim", "gizlilik"],
                               capture_output=True, text=True, cwd=ROOT)
            if g.stdout.strip():
                yasak.append("%r: %s" % (pat, g.stdout.strip().splitlines()[:3]))
        kayit(3, "'3D bask' ve 'her renk' hicbir uretilen sayfada yok", not yasak,
              "; ".join(yasak))

        # ---- 4) /malzeme-rehberi/ uretildi + footer linki + sitemap
        reh_yol = os.path.join(ROOT, "malzeme-rehberi", "index.html")
        reh_var = os.path.exists(reh_yol)
        reh = open(reh_yol, encoding="utf-8").read() if reh_var else ""
        sm = open(os.path.join(ROOT, "sitemap.xml"), encoding="utf-8").read()
        kosullar = {
            "sayfa uretildi": reh_var,
            "%d malzemenin hepsi rehberde" % len(ref["filamentler"]):
                reh_var and all((f.get("uzunAd") or f["ad"]) in reh for f in ref["filamentler"]),
            "karsilastirma tablosu": "karsilastirma" in reh and "HDT @ 0.45 MPa" in reh,
            "urun sayfasi footer linki": '/malzeme-rehberi/' in ornek_sayfa,
            "sitemap kaydi": "https://pruvo3d.com/malzeme-rehberi/" in sm,
        }
        kayit(4, "/malzeme-rehberi/ + footer + sitemap", all(kosullar.values()),
              ", ".join(k for k, v in kosullar.items() if not v) or "hepsi tamam")

        # ---- 5) parite testleri (ag gerekir; PARITE=0 ile atlanabilir)
        if os.environ.get("PARITE", "1") == "0":
            kayit(5, "parite testleri", True, "ATLANDI (PARITE=0)")
            print(parite_jetonu(PARITE_ATLANDI, ""), flush=True)
        else:
            ok, det = test5_parite_kos()
            kayit(5, "parite (site) — aciklama degismedi kaniti", ok, det)

        # ---- 6) override: sahte urunle render -> harita degil override basiliyor
        sahte = {"id": "test-override-sahte", "kategori": "Ev", "marka": [],
                 "baslik": "Override Test", "aciklama": "test", "fiyat": "100 TL",
                 "gorseller": [], "tavsiyeFilament": ["ASA"]}
        h = build.render_product(sahte, [sahte])
        rozetli = [m.group(1) for m in re.finditer(
            r'fil-cip tavsiyeli[^>]*>.*?<span class="fil-ad">([^<]+)</span>', h)]
        kayit(6, "tavsiyeFilament override haritayi eziyor (Ev+override[ASA] -> rozet ASA)",
              rozetli == ["ASA"], "rozetli=%s" % rozetli)

        # ---- 7) mobil tooltip: DOM/CSS duzeyinde dogrulama
        s = ornek_sayfa
        # 🔴 11 Agu: kart-secim sayfasinda filament CIPLERI `.malzeme-blok`tan CIKIP opsiyon
        # panelinin icine (butonun USTUNE) tasindi; asagidaki blokta yalniz muhendislik-malzeme
        # notu + rehber linki kaldi. Bu bolum CIPLERIN kendisini olcuyor -> olculen yuzey
        # `#filCipler` KAPSAYICISIDIR (nerede basiliyorsa orada). Kapsayici yoksa blok BOS
        # kalir ve asagidaki "title= kullanilmamis" iddiasi fail-closed kirmizi yakar.
        if 'id="filCipler">' in s:
            blok = s.split('id="filCipler">', 1)[1].split("</div>", 1)[0]
        elif 'class="malzeme-blok"' in s:
            blok = s.split('class="malzeme-blok"', 1)[1].split("</a></div>", 1)[0]
        else:
            blok = ""
        kosullar7 = {
            "balon her cipte": s.count('class="fil-balon"') == len(sunulan_fil(ornek_urun)),
            "CSS: .acik ile balon acilir": ".fil-cip.acik .fil-balon{display:block}" in s,
            "CSS: hover ile balon acilir": ".fil-cip:hover .fil-balon" in s,
            "JS: dokunma toggle": 'classList.toggle("acik")' in s,
            "JS: disari dokununca kapanir": 'document.addEventListener("click"' in s,
            "aria-expanded var": 'aria-expanded="false"' in blok,
            "title= kullanilmamis (mobilde calismaz)": blok != "" and "title=" not in blok,
        }
        kayit(7, "mobil tooltip DOM/CSS dogrulamasi", all(kosullar7.values()),
              ", ".join(k for k, v in kosullar7.items() if not v) or "hepsi tamam")

        # ---- 8) O SAYFADA SUNULMAYAN malzeme SECENEK OLARAK basilmiyor
        # Kapsam iki kaynaklidir: satisa kapali malzeme (Karbon — her sayfada) VE kategori
        # suzgeciyle elenen malzeme (ABS — haric kategorilerde). Ikisi de ayni yerde biter:
        # o sayfada <option>/cip olarak GORUNMEZ.
        hatalar8 = []
        for f in sunulmayan_fil(ornek_urun):
            if ('value="%s"' % f["ad"]) in ornek_sayfa:
                hatalar8.append("%s: <option> olarak dropdown'da var (kategori: %s)"
                                % (f["ad"], ornek_urun.get("kategori")))
        if "wa.me/905451386526" not in ornek_sayfa:
            hatalar8.append("WhatsApp muhendislik-malzeme linki yok")
        kayit(8, "sunulmayan malzeme SECENEK olarak basilmiyor (satisa kapali + kategori disi; "
              "WA notu var)", not hatalar8, "; ".join(hatalar8) or "temiz")

        # ================= KART-SECIM (malzeme dropdown -> kart secici) =================
        # fonk_urun / fs yukarida (FIKSTUR SECIMI blogu) secildi — EHLIYET suzgecinden gecti.

        # ---- 9 (a) dropdown YOK + kartlar data-malzeme + tiklama SECER
        h9 = []
        if 'id="malzemeSec"' in fs:
            h9.append("malzeme dropdown hala var")
        for f in sunulan_fil(fonk_urun):
            if ('data-malzeme="%s"' % html.escape(f["ad"], quote=True)) not in fs:
                h9.append("%s karti data-malzeme tasimıyor" % f["ad"])
        # KART-SECIM BAYRAGI (2 Agu 2026): paylasilan JS govdesi /varlik/urun-<hash>.js'e
        # tasindi; sayfaya-ozel deger artik SAYFADAKI veri blogundan gelir
        # (`var URUN_KART_SECIM = true;`) ve ortak govde onu okur
        # (`var KART_SECIM = URUN_KART_SECIM;`). IKI CAPA da aranir: yalniz birine bakmak,
        # bagin bir ucu koparsa (deger basiliyor ama okunmuyor / okunuyor ama basilmiyor)
        # testi YESIL birakirdi.
        for parca in ["var URUN_KART_SECIM = true;",
                      "var KART_SECIM = URUN_KART_SECIM;",
                      'seciliMalzeme = this.getAttribute("data-malzeme")',
                      'classList.toggle("secili"']:
            if parca not in fs:
                h9.append("secim JS eksik: %s" % parca)
        kayit(9, "(a) malzeme dropdown YOK + kartlar data-malzeme + tiklama secim JS'i",
              not h9, "; ".join(h9[:4]) or "temiz")

        # ---- 10 (b) 🔴 IDDIA IKI KEZ DEGISTI, SON HALI: acilista URUNUN ONERILEN malzemesi
        # ONDEN SECILI ve sayfadaki tutar ONDAN turer.
        #   1. donem: "acilista secili kart YOK" -> sessiz sepet arizasinin ta kendisiydi.
        #   2. donem: "acilista secili kart = bosSatir varsayilani (PLA)" + fiyat "…den baslayan".
        #   3. donem (11 Agu, isletme karari): urun sayfasi ONERILEN malzemeyi on-secer;
        #      malzeme+renk zaten seciliyken "…den baslayan" YANLIS olur, sayfa KESIN tutari
        #      yazar. LISTE tutari kart/besleme/markup yuzeyinde KALIR (ayri kapi olcer).
        # 🔴 BEKLENTI CIVILENMEZ, KURALDAN TURER ([[bayat-kabul-testi]]): iddia "PLA yaziyor mu"
        # degil, "sayfa KURALIN sectigi malzemeyi ve ONUN tutarini basiyor mu"dur.
        h10 = []
        _bt = __import__("build")
        _bek_malzeme = _bt.on_secim_malzeme(fonk_urun)
        _bek_kurus = _bt.ilan_kurus(fonk_urun)
        sec_kart = re.findall(r'class="fil-cip[^"]*\bsecili\b[^"]*" data-malzeme="([^"]+)"', fs)
        if sec_kart != [_bek_malzeme]:
            h10.append("acilista secili malzeme %r degil: %r" % (_bek_malzeme, sec_kart))
        if 'var seciliMalzeme = _ilkSecim(cipler, ".fil-cip.secili", "data-malzeme");' not in fs:
            h10.append("seciliMalzeme baslangici sayfadaki .secili karttan okunmuyor")
        m10 = re.search(r'id="opsiyonFiyat">([^<]*)<', fs)
        _gorunen = m10.group(1).strip() if m10 else None
        _beklenen_metin = (None if _bek_kurus is None
                           else _bt.taban_fiyat_metni(_bek_kurus / 100.0))
        if _beklenen_metin is not None and _gorunen != _beklenen_metin:
            h10.append("opsiyonFiyat on-secimli tutar degil: %r (beklenen %r)"
                       % (_gorunen, _beklenen_metin))
        if _gorunen and "başlayan" in _gorunen:
            h10.append("malzeme+renk SECILIYKEN hala '…den baslayan' yaziyor (kesin tutar olmali)")
        # TABAN SECENEK GORUNURLUGU (azaltici, Okan karari): kart/besleme tutari sayfadan
        # okunabilir kalmali -> taban malzemenin cipi KENDI tutarini tasir.
        _taban = _bt.VARSAYILAN_MALZEME
        if ('data-malzeme="%s" data-kurus="%d"'
                % (html.escape(_taban, quote=True), _bt.cip_kurus(fonk_urun, _taban))) not in fs:
            h10.append("taban malzeme cipi kendi tutarini (data-kurus) tasimiyor")
        kayit(10, "(b) acilista ONERILEN malzeme secili + tutar ONDAN turer + taban tutar gorunur",
              not h10, "; ".join(h10) or "temiz")

        # ---- 11 (c) secimsiz Sepete Ekle -> eklenmez + titreme/kirmizi
        h11 = []
        for parca in ["var eksikM = !seciliMalzeme;",
                      "if(eksikM){ titret(cipler); }",
                      'el.classList.add("titre", kutu ? "hata" : "hata-vurgu")',
                      "@keyframes pruvoTitre",
                      ".titre{animation:pruvoTitre",
                      ".hata-vurgu .fil-cip,.hata-vurgu .renk-btn{border-color:var(--red)"]:
            if parca not in fs:
                h11.append("eksik: %s" % parca)
        kayit(11, "(c) secimsiz Sepete Ekle -> eklenmez + titreme/kirmizi (CSS+JS)",
              not h11, "; ".join(h11[:3]) or "temiz")

        # ---- 12 (d) secimle fiyat KATSAYILI guncellenir (JS wiring + kuruş matematigi)
        h12 = []
        # 24 Ara 2026: "baslayan" eki yalniz EN DUSUK tutara eklenir; one cikan tutar eksizdir.
        if "enAz.fiyatMetni + PRUVO_SECENEK.BASLAYAN_SONEK" not in fs:
            h12.append("secimsiz 'baslayan' (en dusuk tutar) JS dali yok")
        if "ozet.fiyatMetni + " in fs:
            h12.append("ek yeniden SECILI/ONERILEN tutara yapismis")
        if "fiyatEl.textContent = ozet.fiyatMetni;" not in fs:
            h12.append("secili kesin fiyat JS dali yok")
        # secenekler.js kuruş matematigi: PETG (+%30) PLA tabanindan farkli olmali
        r12 = subprocess.run(
            ["node", "-e",
             "require('./secenekler.js');var P=globalThis.PRUVO_SECENEK;"
             "var b=P.hesaplaFiyatKurus(350,'PLA','Siyah',0);"
             "var g=P.hesaplaFiyatKurus(350,'PETG','Siyah',0);"
             "if(b===35000 && g===45500 && g===Math.round(b*1.30)){console.log('OK')}"
             "else{console.error('base',b,'petg',g);process.exit(1)}"],
            capture_output=True, text=True, cwd=ROOT)
        if r12.returncode != 0:
            h12.append("kuruş matematigi: " + (r12.stdout + r12.stderr).strip())
        kayit(12, "(d) secimle fiyat KATSAYILI guncellenir (JS wiring + PETG +%30 kuruş)",
              not h12, "; ".join(h12[:3]) or "temiz")

        # ---- 13 (e) alt paragraf HICBIR urun sayfasinda yok
        g13 = subprocess.run(["grep", "-rl", "Sepete ekleyip birden çok", "urun"],
                             capture_output=True, text=True, cwd=ROOT)
        kayit(13, "(e) alt paragraf ('Sepete ekleyip…') hicbir urun sayfasinda yok",
              g13.stdout.strip() == "", g13.stdout.strip().splitlines()[:3])

        # ---- 14 (f) Adet satirinda WhatsApp ikonu YOK (Okan 16 Eki: "whatsapp butonunu
        #   burdan kaldır") — sayfa scripti orderAlt'i `if(orderAlt)` ile korur, kilit de YOK
        h14 = []
        if 'id="orderAlt"' in fs or 'ikon-wa" id="orderAlt"' in fs:
            h14.append("kart-secim sayfasinda WhatsApp ikonu (orderAlt) hala var")
        if "if(orderAlt)" not in fs:
            h14.append("sayfa scripti orderAlt yokluguna korumasiz (if(orderAlt) yok)")
        # titret/gate yalniz cartBtn tiklamasinda; orderAlt bir <a href> ve kilitlenmiyor
        if "orderAlt.disabled" in fs or "orderAlt.classList.add(\"kilitli\")" in fs:
            h14.append("orderAlt secime kilitlenmis")
        kayit(14, "(f) WhatsApp'tan Sor secim sarti aramaz (link her zaman calisir)",
              not h14, "; ".join(h14) or "temiz")

        # ================= RENK BUTONLARI (dropdown -> buton, Okan ek madde) =================
        # Renk listesi TEK KAYNAK secenekler.js (build.py da oradan okur).
        sec_js = open(os.path.join(ROOT, "secenekler.js"), encoding="utf-8").read()
        RENK_SECENEKLERI = json.loads(re.search(r'var RENK_SECENEKLERI = (\[.*?\]);', sec_js).group(1))

        # ---- 15 (g) renk dropdown YOK + 4 buton var + Diger'de gradyan
        h15 = []
        if 'id="renkSec"' in fs:
            h15.append("renk dropdown hala var")
        # 11 Agu: bir buton ONDEN SECILI (`class="renk-btn secili"`) -> sayim sinif dizesini
        # BUTUN olarak okur; sabit `class="renk-btn"` kalibi secili butonu SAYMIYORDU.
        renk_btn_n = len(re.findall(r'class="renk-btn[^"]*"', fs))
        if renk_btn_n != len(RENK_SECENEKLERI):
            h15.append("renk-btn sayisi %d != %d" % (renk_btn_n, len(RENK_SECENEKLERI)))
        for r in RENK_SECENEKLERI:
            if ('data-renk="%s"' % html.escape(r, quote=True)) not in fs:
                h15.append("data-renk=%s butonu yok" % r)
        if "renk-yuvar-gokkusagi" not in fs or "conic-gradient" not in fs:
            h15.append("Diger gokkusagi gradyan yuvarlagi yok")
        kayit(15, "(g) renk dropdown yok + %d buton + Diger gradyan" % len(RENK_SECENEKLERI),
              not h15, "; ".join(h15[:4]) or "temiz")

        # ---- 16 (h) 🔴 IDDIA 11 Agu'da TERSINE CEVRILDI — acilista renk ONDEN SECILI
        # Eski iddia ("acilista renk secimsiz") SESSIZ SEPET ARIZASINI KUTSUYORDU: secim
        # yapilmadan tiklanan "Sepete Ekle" hicbir hata METNI basmadan dusuyordu ve sepet
        # bos kaliyordu ([[test-hatali-davranisi-kutsar]]). Artik varsayilan renk onden
        # secilidir ve DEGERI secenekler.js bosSatir()'dan turer (fiyat carpani 1,00).
        # 🔴 3 ARA 2026 (Okan aynen: "bu tur varyasyonlarda on secim olmamali musteri
        # yanlislikla siparis verebilir"; renkli+boylu ekran goruntusuyle "varyasyonlar neden
        # hala onden secmeli"): renk YENIDEN SECIMSIZ acilir. 11 Agu'daki sessiz-sepet
        # arizasi bu kez KAPALI: secimsiz tiklama GORUNUR "renk secin" metni basar —
        # tools/sepet-secim-kapisi.py c1/c1b node:vm'de KOSARAK olcer.
        h16 = []
        sec_renk = re.findall(r'class="renk-btn secili" data-renk="([^"]+)"', fs)
        if sec_renk:
            h16.append("acilista renk SECILI geliyor (Okan 3 Ara: secimsiz olmali): %r"
                       % sec_renk)
        # Baslangic durumu SAYFADAN okunur (JS'te ikinci varsayilan listesi TUTULMAZ)
        if 'var seciliRenk = _ilkSecim(renkBtnlar, ".renk-btn.secili", "data-renk");' not in fs:
            h16.append("seciliRenk baslangici sayfadaki .secili butondan okunmuyor")
        # renkOzel kutusu acilista gizli
        m16 = re.search(r'id="renkOzel"[^>]*style="display:none"', fs)
        if not m16:
            h16.append("renkOzel kutusu acilista gizli degil")
        kayit(16, "(h) acilista renk SECIMSIZ (Okan 3 Ara) + renkOzel gizli",
              not h16, "; ".join(h16) or "temiz")

        # ---- 17 (i) Diger seçince metin kutusu görünür + boşken sepete eklenmez
        h17 = []
        for parca in ['renkOzel.style.display = (seciliRenk === "Diğer") ? "block" : "none"',
                      'var eksikO = seciliRenk === "Diğer" && renkOzel && !renkOzel.value.trim();',
                      "if(eksikO){ titret(renkOzel); }",
                      ".renk-ozel.hata{border-color:var(--red)",
                      # Okan 19 Eki: kutunun ardında "4 renge kadar" notu; kutu gizliyken not da
                      # gizli (CSS), kutu 4 renk adını sığdırır (Worker sınırı 60).
                      'class="renk-ozel-not">En fazla 4 renk yazılabilir.</span>',
                      '#renkOzel[style*="none"]+.renk-ozel-not{display:none}',
                      'id="renkOzel" class="renk-ozel" maxlength="60"']:
            if parca not in fs:
                h17.append("eksik: %s" % parca)
        kayit(17, "(i) Diger -> metin kutusu gorunur; bosken sepete eklenmez (titrer)",
              not h17, "; ".join(h17[:3]) or "temiz")

        # ---- 18 (j) Diger + metin dolu -> not alaniyla sepete + fiyat +%15
        #   Veri modeli: r="Diğer" kalir, musteri metni renk_ozel'de tasinir; secenekler.js
        #   satirOzeti bunu WhatsApp mesajina koyar ve +%15 uygular. Runtime (node) ile dogrula.
        r18 = subprocess.run(
            ["node", "-e",
             "require('./secenekler.js');var P=globalThis.PRUVO_SECENEK;"
             "var u={id:'x',kategori:'Marin',fiyat:'350 TL'};"
             "var s={id:'x',malzeme:'PLA',renk:'Diğer',renk_ozel:'turuncu',boy_etiket:null,adet:1};"
             "var o=P.satirOzeti(u,s);"
             # +%15: 350*100*100*115/10000 = 40250 kuruş
             "var beklenen=Math.round(350*100*100*115/10000);"
             "if(o.birimKurus===beklenen && o.detay.indexOf('turuncu')>=0){console.log('OK')}"
             "else{console.error('birim',o.birimKurus,'bek',beklenen,'detay',o.detay);process.exit(1)}"],
            capture_output=True, text=True, cwd=ROOT)
        h18 = [] if r18.returncode == 0 else [(r18.stdout + r18.stderr).strip()]
        # JS wiring: renk_ozel'i satira 60 karakterle yaziyor (istemci de sinirliyor)
        if "renkOzel.value.trim().slice(0, 60)" not in fs:
            h18.append("renkOzel istemci tarafi 60 karakter sinir yok")
        kayit(18, "(j) Diger + metin dolu -> renk_ozel not alaniyla sepete + fiyat +%15",
              not h18, "; ".join(h18[:3]) or "temiz")

        # ---- 19 (k) Siyah seçiminde fiyata renk farki BINMEZ (PLA/Siyah = taban)
        r19 = subprocess.run(
            ["node", "-e",
             "require('./secenekler.js');var P=globalThis.PRUVO_SECENEK;"
             "var u={id:'x',kategori:'Marin',fiyat:'350 TL'};"
             "var siyah=P.satirOzeti(u,{id:'x',malzeme:'PLA',renk:'Siyah',renk_ozel:'',boy_etiket:null,adet:1});"
             "var diger=P.satirOzeti(u,{id:'x',malzeme:'PLA',renk:'Diğer',renk_ozel:'mor',boy_etiket:null,adet:1});"
             "if(siyah.birimKurus===35000 && diger.birimKurus===40250){console.log('OK')}"
             "else{console.error('siyah',siyah.birimKurus,'diger',diger.birimKurus);process.exit(1)}"],
            capture_output=True, text=True, cwd=ROOT)
        h19 = [] if r19.returncode == 0 else [(r19.stdout + r19.stderr).strip()]
        kayit(19, "(k) Siyah/Beyaz/Gri renk farki binmez; Diger +%15 (kuruş)",
              not h19, "; ".join(h19[:2]) or "temiz")

        # ---- 20 liste kartlari sade: "Sepete Ekle" butonu + "Tavsiye:" cipi YOK; urun sayfasi regresyonsuz
        ih = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
        h20 = []
        # Hizli-ekleme yolunun TUM parcalari kalkti (buton, toggle, sync, cip).
        for yasak in ["setCartBtn", "syncCardButtons", "toggleCart(",
                      '"Tavsiye: "', "card-fil"]:
            if yasak in ih:
                h20.append("index.html'de hala var: %s" % yasak)
        # 🔴 KAPSAM DARALTMASI (11 Agu, on-secili malzeme): malzeme veri dosyasinin ANA SAYFAYA
        # INMESI artik YASAK DEGIL — kart tutari o referansi okuyan kuraldan turer.
        # Dosya adini topyekun yasaklamak bu mesru kullanimi da keserdi. YASAK OLAN SEY,
        # referansin KART UI'ina (tavsiye cipi) geri sizmasidir -> KULLANIM YERI olculur.
        # 🔴 MESRU CAGRI ADI DEGISTI (11 Agu aksami, isletme karari): kart yuzeyi KENDI
        # turetmesini cagirir (vitrinBirimKurus). Urun sayfasi turetmesinin (ilanBirimKurus)
        # burada gorunmesi KAPSAM SIZINTISIDIR ve ayrica tools/d1-fiyat-parite-kapisi.py
        # eksen E2'de fail-closed olculur.
        _kullanim = re.findall(r"[^\s(,]*PRUVO_FILAMENT[^\s);,]*", ih)
        _mesru = len(re.findall(r"vitrinBirimKurus\(\s*p\s*,\s*window\.PRUVO_FILAMENT\s*\)", ih))
        if _kullanim and _mesru != len(_kullanim):
            h20.append("PRUVO_FILAMENT ilan tutari disinda okunuyor (%d kullanim / %d mesru)"
                       % (len(_kullanim), _mesru))
        # bosSatir SADECE goc icin secenekler.js'te kalir; index.html'de dogrudan cagri kalmadi.
        if "bosSatir(" in ih:
            h20.append("index.html hala bosSatir cagiriyor (varsayilan-PLA ekleme yolu)")
        # build.py ilgili-urunler kartlari da temiz (rel-card yalniz gorsel+baslik+fiyat).
        m20 = re.search(r'<section class="related">.*?</section>', fs, re.S)
        rel_html = m20.group(0) if m20 else ""
        if "Sepete Ekle" in rel_html:
            h20.append("ilgili-urunler kartinda Sepete Ekle var")
        if "Tavsiye:" in rel_html:
            h20.append("ilgili-urunler kartinda Tavsiye cipi var")
        # REGRESYON: urun sayfasinda sepete ekleme + malzeme kartlari DURUYOR.
        for gerekli in ['id="cartBtn"', 'id="filCipler"', "data-malzeme="]:
            if gerekli not in fs:
                h20.append("urun sayfasinda kayip: %s" % gerekli)
        kayit(20, "liste kartlarinda Sepete Ekle + Tavsiye yok; urun sayfasi regresyonsuz",
              not h20, "; ".join(h20[:4]) or "temiz")

        # ================= EYLEM IKONLARI (madde 7: buyuk butonlar -> Adet satirina ikon) ==========
        # ---- 21 (l) buyuk butonlar yok + Adet satirinda 2 aria-label'li ikon; PARAMETRIK DE AYNI
        h21 = []
        if 'class="cart-btn"' in fs or 'class="order-wa"' in fs:
            h21.append("kart-secim sayfasinda buyuk buton hala var")
        if not re.search(r'opsiyon-adet-eylem.*?id="adetArti".*?eylem-ikonlar.*?'
                         r'ikon-sepet" id="cartBtn"[^>]*aria-label="Sepete Ekle" title="Sepete Ekle"', fs, re.S):
            h21.append("Adet satirinda aria-label+title'li sepet butonu eksik/sirasiz")
        if re.search(r'<a class="ikon-btn ikon-wa"', fs):
            h21.append("Adet satirinda WhatsApp ikonu hala var (Okan 16 Eki kaldirdi)")
        if ".ikon-btn{width:44px;height:44px" not in fs:
            h21.append("44x44 dokunma alani CSS'i yok")
        # SEMALI PARAMETRIK (sari) SAYFA DA KART-SECIM MODUNDA — F kalemi (Okan, 16 Tem gece;
        # commit 68cf6939 "Faz D ek kalemler E+F"): parametrik sayfa duzeni normal sayfayla
        # ESITLENDI. build.py:1197 `kart_secim = bool(sema) or (fonksiyonel and not parametrik)`
        # -> semali parametrikte butonlar Adet satirinda, sayfa altina buyuk buton BASILMAZ.
        # (16 Tem 15:44'te yazilan "parametrik duzene dokunulmadi" iddiasi Okan'in SONRAKI
        #  karariyla gecersiz kaldi; test o gun bayatladi.) Buyuk buton yolunun NOBETCISI -> TEST 24.
        # par_u / ps21 yukarida (FIKSTUR SECIMI blogu) secildi — EHLIYET suzgecinden gecti.
        # 22 Ara: ps21 None = katalogda parametrik sinif YOK (fikstur askida) -> bu uc iddianin konusu yok.
        if ps21 is not None:
            if "ikon-btn ikon-sepet" not in ps21:
                h21.append("parametrik sayfada ikon sepet yok (kart-secim duzeni bekleniyor)")
            if "ikon-btn ikon-wa" in ps21:
                h21.append("parametrik sayfada WhatsApp ikonu hala var (Okan 16 Eki kaldirdi)")
            if 'class="cart-btn" id="cartBtn"' in ps21 or 'class="order-wa" id="orderAlt"' in ps21:
                h21.append("parametrik sayfada eski BUYUK butonlar geri gelmis (F kalemi geri alinmis)")
        kayit(21, "(l) buyuk butonlar kalkti, Adet satirinda 2 ikon (aria+title+44px); "
              "semali parametrik sayfa da AYNI kart-secim duzeninde",
              not h21, "; ".join(h21[:4]) or "temiz")

        # ---- 22 (m) ikon sepet = ayni cartBtn -> secimsiz kapi + titreme AYNEN (id + kapi JS'i)
        h22 = []
        if fs.count('id="cartBtn"') != 1:
            h22.append("cartBtn id'si tek degil (%d)" % fs.count('id="cartBtn"'))
        for parca in ["var eksikM = !seciliMalzeme;",          # kapi ayni kodla duruyor
                      "if(eksikM){ titret(cipler); }",
                      '"Sepette ✓ — Sepete git"']:  # ikonda durum title/aria ile (22 Ara: ikinci dokunus sepeti acar, cikarmaz)
            if parca not in fs:
                h22.append("eksik: %s" % parca)
        kayit(22, "(m) ikon sepet butonu = ayni kapi (secimsiz eklemez + titrer) + durum aria/title",
              not h22, "; ".join(h22[:3]) or "temiz")

        # ---- 23 (n) Okan 16 Eki: kart-secim sayfasinda statik orderAlt (WhatsApp ikonu) YOK;
        #   JS canli guncelleme satiri BUYUK-buton sayfalari icin KALIR ve `if(orderAlt)` korumali
        h23 = []
        m23 = re.search(r'id="orderAlt" href="([^"]+)"', fs)
        if m23:
            h23.append("kart-secim sayfasinda statik orderAlt hala var: %r" % m23.group(1)[:60])
        if 'orderAlt.href = "https://wa.me/905451386526?text=" + encodeURIComponent(mesaj);' not in fs:
            h23.append("JS canli mesaj guncellemesi yok (BUYUK-buton sayfalari kirilir)")
        kayit(23, "(n) WhatsApp ikonu yok + JS guncellemesi korumali kaldi", not h23,
              "; ".join(h23[:2]) or "temiz")

        # ---- 24 NOBETCI: BUYUK buton yolu (build.py BUYUK_BUTONLAR_HTML) hala CANLI.
        # TEST 21'den parametrik iddiasi kalkinca bu kod dalini olcen baska iddia kalmiyordu ->
        # dal silinse/bosalsa kimse yakalamazdi. Okan 23 Tem: Dekorasyon + Oyun/Hobi FONKSIYONEL
        # oldu -> gercek katalogda panelsiz urun KALMADI; nobetci artik SENTETIK panelsiz urunle
        # olcer: FONKSIYONEL disi + parametrik olmayan kategori (semasiz Jeneratör) opsiyon paneli
        # basmaz, eylem butonlari sayfa altinda BUYUK halde kalir.
        h24 = []
        pnl_sahte = {"id": "test-panelsiz-nobetci", "kategori": "Jeneratör", "marka": [],
                     "baslik": "Panelsiz Nobetci", "aciklama": "test", "fiyat": "100 TL",
                     "gorseller": []}
        if pnl_sahte["kategori"] in FONK or pnl_sahte.get("parametrik"):
            h24.append("sentetik urun panelsiz dala girmiyor (kategori FONKSIYONEL/parametrik)")
        pnls = build.render_product(pnl_sahte, [pnl_sahte])
        if 'class="cart-btn" id="cartBtn"' not in pnls:
            h24.append("buyuk 'Sepete Ekle' butonu yok (BUYUK_BUTONLAR_HTML dali bosalmis)")
        if 'class="order-wa" id="orderAlt"' not in pnls:
            h24.append("buyuk 'WhatsApp'tan Sor' butonu yok")
        if "ikon-btn ikon-sepet" in pnls:
            h24.append("panelsiz sayfaya ikon cifti tasinmis")
        kayit(24, "NOBETCI: panelsiz (sentetik semasiz-Jeneratör) sayfada BUYUK butonlar yerinde, ikon yok",
              not h24, "; ".join(h24[:3]) or "temiz")

        # ---- 25 KAPI: kategori <-> tavsiye haritasi boslugu FAIL-CLOSED
        # urunler.json'da FIILEN kullanilan her kategori icin ya filament_ortak.tavsiyeler()
        # bir tavsiye uretecek, ya da kategori asagidaki BILINCLI-BOS listesinde olacak.
        # Yarin yeni bir kategori acilip tavsiyesiz kalirsa bu test KIRMIZI yanar (sessiz gecmez).
        BILINCLI_BOS = {
            # Jeneratör = sari/parametrik seri. F kalemi eski "konusarak belirleriz" notunu
            # kaldirdi, yerine kategori-geneli tavsiye HENUZ KARARLASTIRILMADI (OKAN KAPISI).
            # Karar verilince filamentler.json kategoriTavsiye'ye eklenip buradan cikarilacak.
            "Jeneratör",
        }
        h25 = []
        kullanilan_kat = sorted({(u.get("kategori") or "").strip() for u in urunler} - {""})
        for k in kullanilan_kat:
            if filament_ortak.tavsiyeler(k):
                continue
            if k in BILINCLI_BOS:
                continue
            h25.append("%s: tavsiye uretmiyor + BILINCLI_BOS listesinde de degil" % k)
        # ters yon — liste bayatlamasin: haritaya eklendiyse BILINCLI_BOS'tan cikarilmali
        for k in sorted(BILINCLI_BOS):
            if filament_ortak.tavsiyeler(k):
                h25.append("%s: artik tavsiye uretiyor -> BILINCLI_BOS listesinden cikarilmali" % k)
        kayit(25, "KAPI: kullanilan %d kategorinin hepsi ya tavsiye uretir ya BILINCLI_BOS'ta "
              "(bugun bilincli bos: %s)" % (len(kullanilan_kat), ", ".join(sorted(BILINCLI_BOS))),
              not h25, "; ".join(h25[:4]) or "temiz")

        # ---- 26 FIKSTUR NOBETI: kayma "YANLIS VAKA" diye YANAR, sessiz anlamsiz sonuc URETMEZ
        # 🔴 NEDEN VAR (olculdu, 1 Agu): fikstur `urunler[0]` / "ilk fonksiyonel urun" ile
        # seciliyordu. Katalogun basina hazir ticari mal (`"tur":"fiziksel"`) girince fikstur
        # oraya dustu; build.py o sayfaya filament/renk/kart arayuzunu BILEREK basmaz, dolayisiyla
        # 6 test "kod kirik" gibi kirmizi yandi. Kirmizi GERCEKTI ama SEBEBI YANLISTI ve cikti bunu
        # SOYLEMIYORDU. Bu iddia o ayrimi yapar: fikstur EHIL degilse mesaj "YANLIS VAKA" der.
        h26 = []
        # (a) FIILEN kullanilan fiksturler EHIL mi (secim helper'i baypas edilirse burasi yanar)
        for ad, u in [("ornek urun sayfasi", ornek_urun),
                      ("fonksiyonel kart-secim", fonk_urun),
                      ("parametrik (sari)", par_u)]:
            if u is None:      # 22 Ara: parametrik fikstur askida (katalogda sinif yok)
                continue
            if not baski_urunu_mu(u):
                h26.append("YANLIS VAKA — %s fiksturu '%s' EHIL DEGIL (tur=%r); bu paketin "
                           "iddialari YALNIZ ozel uretim sayfasi icin anlamlidir"
                           % (ad, u.get("id"), u.get("tur")))
        # (b) TEST 2 ornekleme havuzu: ehil olmayan urun SIZMAMALI + ornek alacak kadar buyuk
        havuz_disi = [u for u in havuz if not baski_urunu_mu(u)]
        if havuz_disi:
            h26.append("TEST 2 havuzunda %d EHIL OLMAYAN kayit (ilk: %s)"
                       % (len(havuz_disi), havuz_disi[0].get("id")))
        if len(havuz) < 20:
            h26.append("TEST 2 havuzu 20 ornek icin kucuk (%d)" % len(havuz))
        # (c) URETILEN SAYFA ekseni (veri ile uretim ayrismasi): fikstur sayfasi hazir ticari mal
        #     isaretini TASIMAMALI (build.py yalniz fiziksel uruntte `"tur":"fiziksel"` basar).
        for ad, s in [("ornek", ornek_sayfa), ("fonksiyonel", fs), ("parametrik", ps21)]:
            if s is None:      # 22 Ara: parametrik fikstur askida
                continue
            if '"tur":"fiziksel"' in s:
                h26.append("%s fikstur SAYFASI hazir ticari mal isareti tasiyor "
                           "(urunler.json ile uretim ayrismis olabilir)" % ad)
        # (d) SECICI FAIL-LOUD MU: yalniz ehil-olmayan kayit iceren sentetik katalogda SESSIZCE
        #     bir urun dondurmemeli, FiksturKaymasi ATMALI.
        try:
            kacan = fikstur_sec([{"id": "sentetik-fiziksel", "kategori": "Marin", "tur": "fiziksel"},
                                 {"id": "sentetik-bilinmeyen", "kategori": "Marin", "tur": "dijital"}],
                                lambda u: True, "sentetik nobet")
            h26.append("secici EHIL OLMAYAN kaydi SESSIZCE dondurdu: %s" % kacan.get("id"))
        except FiksturKaymasi:
            pass
        # (e) TERS YON — nobetci fazla dar olmasin: ehil kayit VARSA secici onu BULMALI.
        try:
            secilen = fikstur_sec([{"id": "sentetik-fiziksel", "tur": "fiziksel"},
                                   {"id": "sentetik-baski"}], lambda u: True, "sentetik ehil")
            if secilen.get("id") != "sentetik-baski":
                h26.append("secici ehil kaydi atladi: %s" % secilen.get("id"))
        except FiksturKaymasi:
            h26.append("secici ehil kayit VARKEN de patliyor (nobetci fazla dar)")
        kayit(26, "FIKSTUR NOBETI: fiksturler ozel uretim urunu (kayma 'YANLIS VAKA' diye yanar); "
              "havuz %d urun, %d fiziksel disarida" % (len(havuz), len(urunler) - len(havuz)),
              not h26, "; ".join(h26[:3]) or "temiz")

        print("-" * 70)
        kaldi = [x for x in SONUC if not x[2]]
        if kaldi:
            print("SONUC (ara): %d/%d test KIRMIZI ❌ (TEST 1 henuz eklenmedi, finally'ye bakin)"
                  % (len(kaldi), len(SONUC)))
            sys.exit(1)
        print("SONUC (ara): %d/%d test YESIL ✅ (TEST 1 henuz eklenmedi, finally'ye bakin)"
              % (len(SONUC), len(SONUC)))



    finally:
        # ---- 1) urunler.json bu kosumda DEGISMEDI (sha256 once/sonra esit)
        # Eski eksen ('git diff --name-only -- urunler.json' BOS olsun)
        # paylasilan checkout'ta komsunun kirli agaci kapıyı YAKIYORDU — iddia
        # olmasi gereken sey degil. Yeni eksen: bu kosum dosyayi DEGISTIRDI MI?
        # on-eksi SHA256 main() basinda alindi; karsilastirma finally'de (paketin
        # tum testleri bittikten SONRA + erken crash / sys.exit yollarinda bile) yapilir
        # -> komsunun kirli ağaci kapıyı yakmaz ve iddia GUCELENIR.
        try:
            with open(os.path.join(ROOT, 'urunler.json'), 'rb') as f:
                _sonra = hashlib.sha256(f.read()).hexdigest()
        except Exception as _ex:
            kayit(1, 'urunler.json bu kosumda DEGISMEDI (sha256 once/sonra esit)',
                  False, 'sha256 okunamadi: %r' % _ex)
        else:
            _degisti = _sonra != URUNLER_JSON_SHA_ONCE
            kayit(1, 'urunler.json bu kosumda DEGISMEDI (sha256 once/sonra esit — paket'
                  ' urun verisine YAZMAZ; paylasilan agacta komsunun kirli durumu'
                  ' kapıyı YAKMAZ)',
                  not _degisti,
                  ('degisti: %s... -> %s...' % (URUNLER_JSON_SHA_ONCE[:12], _sonra[:12]))
                  if _degisti else 'temiz (%s... esit)' % URUNLER_JSON_SHA_ONCE[:12])

        # Nihai ozet (finally icinde — TEST 1 dahil)
        print("-" * 70)
        _kaldi = [x for x in SONUC if not x[2]]
        if _kaldi:
            print("SONUC: %d/%d test KIRMIZI ❌" % (len(_kaldi), len(SONUC)))
            sys.exit(1)
        print("SONUC: %d/%d test YESIL ✅" % (len(SONUC), len(SONUC)))
if __name__ == "__main__":
    # Agsiz + build'siz alt-kapi: parite cikis kodu eslemesi (0/1/2/3). build.py CALISMAZ,
    # checkout kirlenmez -> yasal sayfa geri yukleme de gerekmez.
    if "--parite-eslem-testi" in sys.argv[1:]:
        sys.exit(parite_eslem_testi())
    # Agsiz + build'siz alt-kapi: baski_urunu_mu EHLILIK fiksturu (6 iddia, gizli+tur=fiziksel).
    if "--ehil-testi" in sys.argv[1:]:
        with open(os.path.join(ROOT, "urunler.json"), encoding="utf-8") as _f:
            _urunler = json.load(_f)
        _gecen, _toplam = ehil_testi(_urunler)
        print("-" * 70)
        if _gecen == _toplam:
            print("SONUC: EHIL %d/%d YESIL" % (_gecen, _toplam))
            sys.exit(0)
        print("SONUC: EHIL KIRMIZI")
        sys.exit(1)
    # Agsiz + build'siz + katalogsuz alt-kapi: TEST 2 beklentisinin konfigur dali (K1-K5).
    if "--konfigur-testi" in sys.argv[1:]:
        _gecen, _toplam = konfigur_testi()
        print("-" * 70)
        print("SONUC: KONFIGUR %d/%d %s" % (_gecen, _toplam,
                                            "YESIL" if _gecen == _toplam else "KIRMIZI"))
        sys.exit(0 if _gecen == _toplam else 1)
    try:
        main()
    finally:
        # main() sys.exit ile de cikabilir (SystemExit) ya da istisna atabilir; finally her
        # iki durumda da kosar -> kosum SONRASI checkout DAIMA temiz (kabul testi #5).
        _yasal_sayfalari_geri_yukle()
