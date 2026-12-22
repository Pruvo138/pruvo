#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Gorunur pazarlama yuzeyinde kargo ucreti/bedava-esik vaadini engeller.

Yasal muafiyet listesi bu dosyada tutulmaz; sayfalar.YASAL_SAYFALAR tek kaynaktir.
Style/comment govdeleri gorunur metin sayilmaz. Sepet gibi JavaScript'in kullaniciya
yazdigi metin dizgeleri de taranir. Ana sayfa, kurumsal statik sayfalar ve CONTENT_PAGES
ortak render yoluyla taranir.

🔴 TEK SERBEST IFADE — "Tüm ürünlerde ücretsiz kargo" (22 Ara 2026 isletme karari: tum sitede
gonderim ucretsiz; baslik rozeti, sepet seridi ve urun sayfasi seridi bu SABIT metni tasir).
Kapi GEVSETILMEDI, serbestlik DAR ve KAYNAGA BAGLI olculur (`kargo_sifir_mi`):
    S1 secenekler.js'te `var KARGO_UCRET_KURUS = 0;` TAM 1 kez ve degeri 0
    S2 secenekler.js'te `var KARGO_BEDAVA_ESIK_KURUS = 0;` TAM 1 kez ve degeri 0
       (Worker'in tahsil ettigi sabitler; ikisi de 0 iken vaat DOGRUDUR)
    S3 ifade HARFI HARFINE budur; baska her kargo vaadi (tutar, esik, "kargo bedava",
       "ucretsiz kargo firsati" ...) eskisi gibi KIRMIZI
  S1/S2'den biri tutmazsa serbestlik YOKTUR: ayni metin YANLIS VAAT olur ve kirmizi yanar
  (fail-closed; ucret yeniden acilirsa metni silmeden yayin gecmez).
  Serbest ifade taramada "kargo" sozcugune INDIRGENIR, silinmez: yanina eklenen kosul
  ("Tüm ürünlerde ücretsiz kargo, 2.500 TL üzeri") yine kirmizi yanar.
  `--kendini-test` bes mutantla (elle esik / ekli kosul / baska ifade / ucret geri / esik geri)
  serbestligin genislemedigini her push'ta yeniden olcer; onceki uc mutant da durur.

GECMIS: 2 Eyl 2026 baslik rozeti muafiyeti ("<esik> TL uzeri ucretsiz kargo", esigi calisma
aninda secenekler.js'ten okuyan script blogu) 22 Ara'da KALKTI — rozet artik sabit metin, o
script blogu sayfada yok. Esikli kural geri gelirse o muafiyet git gecmisinden alinir.
"""

import argparse
import hashlib
import os
import re
import sys
from html.parser import HTMLParser

import build
import sayfalar


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KARGO = r"\bkargo(?:nun|yu|ya|yla|lu|suz)?\b"
VAAT = (
    r"(?:ucretsiz|ücretsiz|bedava|ucret(?:i|li|siz)?|ücret(?:i|li|siz)?|"
    r"esik|eşik|\d{1,3}(?:[.\s]\d{3})*(?:,\d{1,2})?\s*tl)"
)
VAAT_DESENLERI = (
    re.compile(KARGO + r"[^.!?\n]{0,80}" + VAAT, re.IGNORECASE),
    re.compile(VAAT + r"[^.!?\n]{0,80}" + KARGO, re.IGNORECASE),
)


class GorunurMetin(HTMLParser):
    """HTML'den yalniz kullanicinin gordugu metni cikarir."""

    GIZLI = {"script", "style", "template", "noscript"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.gizli_derinlik = 0
        self.parcalar = []

    def handle_starttag(self, tag, attrs):
        if tag.casefold() in self.GIZLI:
            self.gizli_derinlik += 1
        elif not self.gizli_derinlik and tag.casefold() in {
                "br", "div", "p", "li", "section", "aside", "header", "footer"}:
            self.parcalar.append("\n")

    def handle_endtag(self, tag):
        if tag.casefold() in self.GIZLI:
            if self.gizli_derinlik:
                self.gizli_derinlik -= 1
        elif not self.gizli_derinlik and tag.casefold() in {
                "div", "p", "li", "section", "aside", "header", "footer"}:
            self.parcalar.append("\n")

    def handle_data(self, data):
        if not self.gizli_derinlik:
            self.parcalar.append(data)

    def metin(self):
        return re.sub(r"[ \t\r\f\v]+", " ", "".join(self.parcalar)).casefold()


def gorunur_metin(html):
    ayristirici = GorunurMetin()
    ayristirici.feed(html)
    return ayristirici.metin()


_SCRIPT_GOVDE_RE = re.compile(r"<script(?:\s[^>]*)?>(.*?)</script\s*>",
                              re.IGNORECASE | re.DOTALL)


def script_govdeleri(html):
    """Sayfadaki <script> govdeleri, kaynak sirasiyla."""
    return _SCRIPT_GOVDE_RE.findall(html)


def dizgeleri_ayir(kaynak):
    """TEK script govdesindeki JS dizgelerini yorumlardan ayirarak dondurur (casefold)."""
    bulunan = []
    i = 0
    while i < len(kaynak):
        if kaynak.startswith("//", i):
            son = kaynak.find("\n", i + 2)
            i = len(kaynak) if son < 0 else son + 1
            continue
        if kaynak.startswith("/*", i):
            son = kaynak.find("*/", i + 2)
            i = len(kaynak) if son < 0 else son + 2
            continue
        tirnak = kaynak[i]
        if tirnak not in "\"'`":
            i += 1
            continue
        i += 1
        parcalar = []
        while i < len(kaynak):
            karakter = kaynak[i]
            if karakter == "\\" and i + 1 < len(kaynak):
                parcalar.append(" " if kaynak[i + 1] in "nrt" else kaynak[i + 1])
                i += 2
                continue
            if karakter == tirnak:
                i += 1
                break
            parcalar.append(karakter)
            i += 1
        bulunan.append("".join(parcalar).casefold())
    return bulunan


def javascript_dizgeleri(html):
    """Script govdelerindeki JS dizgelerini yorumlardan ayirarak dondurur (tum bloklar)."""
    bulunan = []
    for kaynak in script_govdeleri(html):
        bulunan.extend(dizgeleri_ayir(kaynak))
    return bulunan


# --- "Tüm ürünlerde ücretsiz kargo" SERBEST IFADESI (22 Ara 2026; gerekce dosya basliginda) ---
SERBEST_IFADE = "Tüm ürünlerde ücretsiz kargo"
_SERBEST_KATLANMIS = SERBEST_IFADE.casefold()
KARGO_SABITLERI = ("KARGO_UCRET_KURUS", "KARGO_BEDAVA_ESIK_KURUS")
SECENEK_YOLU = os.path.join(ROOT, "secenekler.js")


def kargo_sifir_mi(secenek_kaynak=None):
    """(serbest_mi, gerekce). S1+S2: iki kargo sabiti de kaynakta TAM 1 kez tanimli ve 0.
    Dosya okunamazsa / tanim bulunamazsa / deger 0 degilse serbestlik YOK (fail-closed)."""
    if secenek_kaynak is None:
        try:
            secenek_kaynak = dosya_oku(SECENEK_YOLU)
        except OSError as hata:
            return False, "secenekler.js okunamadi: %s" % hata
    for ad in KARGO_SABITLERI:
        bulunan = re.findall(r"^[ \t]*var[ \t]+%s[ \t]*=[ \t]*([^;\n]+);" % ad,
                             secenek_kaynak, re.MULTILINE)
        if len(bulunan) != 1:
            return False, "%s tanimi %d kez (tam 1 olmali)" % (ad, len(bulunan))
        deger = bulunan[0].strip()
        if deger != "0":
            return False, "%s = %s (0 degil: 'ucretsiz kargo' YANLIS VAAT olur)" % (ad, deger)
    return True, "serbest: iki kargo sabiti de 0"


def serbest_ifadeyi_indir(metin):
    """Serbest ifadeyi 'kargo' sozcugune indirger (casefold metin bekler). Silmez: ifadenin
    yanina eklenen tutar/esik kosulu ayni cumlede 'kargo' ile yan yana kalir ve yakalanir."""
    return metin.replace(_SERBEST_KATLANMIS, " kargo ")


def ihlaller(html, serbest=False):
    bulunan = []
    metinler = [gorunur_metin(html)]
    for govde in script_govdeleri(html):
        metinler.extend(dizgeleri_ayir(govde))
    for metin in metinler:
        if serbest:
            metin = serbest_ifadeyi_indir(metin)
        for desen in VAAT_DESENLERI:
            for eslesme in desen.finditer(metin):
                ifade = re.sub(r"\s+", " ", eslesme.group(0)).strip()
                if ifade not in bulunan:
                    bulunan.append(ifade)
    return bulunan


def dosya_oku(yol):
    with open(yol, encoding="utf-8") as dosya:
        return dosya.read()


def yuzeyleri_bul(index_override=None, content_override=None):
    """(ad, html, yasal_mi) uclusu; muafiyet kanonik YASAL_SAYFALAR'dan gelir."""
    yasal = set(sayfalar.YASAL_SAYFALAR)
    yuzeyler = [("index.html", index_override if index_override is not None else
                 dosya_oku(os.path.join(ROOT, "index.html")), False)]

    for slug in sayfalar.STATIK_SAYFALAR:
        tam = os.path.join(ROOT, slug, "index.html")
        yuzeyler.append((slug, dosya_oku(tam), slug in yasal))

    overrides = content_override or {}
    for slug, title, meta, fn in sayfalar.CONTENT_PAGES:
        govde = fn()
        html = build.render_content_page(slug, title, meta, govde)
        if slug in overrides:
            html = overrides[slug]
        yuzeyler.append((slug, html, slug in yasal))
    return yuzeyler


def olc(index_override=None, content_override=None, ayrintili=True, secenek_override=None):
    yuzeyler = yuzeyleri_bul(index_override, content_override)
    serbest, gerekce = kargo_sifir_mi(secenek_override)
    pazarlama = []
    yasal_isabet = []
    for ad, html, yasal_mi in yuzeyler:
        bulunan = ihlaller(html, serbest=serbest)
        if not bulunan:
            continue
        if yasal_mi:
            yasal_isabet.append((ad, bulunan))
        else:
            pazarlama.append((ad, bulunan))

    if ayrintili:
        print("KARGO_SERBEST_IFADE=%s (%s)" % ("VAR" if serbest else "YOK", gerekce))
        print("YASAL_MUAF_KANONIK=%d (%s)" % (
            len(sayfalar.YASAL_SAYFALAR), ",".join(sayfalar.YASAL_SAYFALAR)))
        print("PAZARLAMA_YUZEYI=%d" % sum(not yasal for _ad, _html, yasal in yuzeyler))
        print("KARGO_PAZARLAMA_IHLALI=%d" % len(pazarlama))
        print("KARGO_YASAL_MUAF_ISABET=%d" % len(yasal_isabet))
        for ad, bulunan in pazarlama:
            print("KIRMIZI: %s -> %s" % (ad, " | ".join(bulunan)))
        for ad, _bulunan in yasal_isabet:
            print("YASAL_MUAF: %s" % ad)
    return pazarlama, yasal_isabet


def sha256(yol):
    with open(yol, "rb") as dosya:
        return hashlib.sha256(dosya.read()).hexdigest()


def kendini_test():
    """Sepet geri-mutanti kirmizi; yasal/tahsilat metni yanlis-pozitif uretmez; serbest ifade
    yalniz harfi harfine ve yalniz iki kargo sabiti 0 iken gecer."""
    izlenen = [os.path.join(ROOT, "index.html"), os.path.join(ROOT, "tools", "sayfalar.py"),
               SECENEK_YOLU]
    once = {yol: sha256(yol) for yol in izlenen}
    index_html = dosya_oku(izlenen[0])
    secenek = dosya_oku(SECENEK_YOLU)
    # Capa: sepet ozetinin ARA TOPLAM satiri (cartToplamTazele). Eski capa WhatsApp mesaj
    # kurucusundaydi; 433eb4ac (sepet WA butonu kaldirildi) onu sildi ve mutant sessizce
    # YAKMADI'ya dustu. Capa tam 1 kez gecmezse CAPA_YOK (ayri jeton) + KIRMIZI.
    capa = 'document.getElementById("cartAra").textContent = PRUVO_SECENEK.kurusMetni(ara);'
    mutant_capa = index_html.count(capa) == 1
    geri_mutant = index_html.replace(
        capa, capa + '\n    document.getElementById("cartAra").title = "2.500 TL üzeri kargo bedava";', 1)
    kirmizi, _yasal = olc(index_override=geri_mutant, ayrintili=False) if mutant_capa else ([], [])
    mutant_kargo = mutant_capa and geri_mutant != index_html and bool(kirmizi)

    teslimat = next(
        build.render_content_page(slug, title, meta, fn())
        for slug, title, meta, fn in sayfalar.CONTENT_PAGES
        if slug == "teslimat-iade"
    )
    yasal_mutant = teslimat.replace(
        "</main>",
        "<p>2.500 TL ve üzeri siparişlerde kargo ücretsiz</p></main>", 1)
    kirmizi_yasal, _muaf = olc(
        content_override={"teslimat-iade": yasal_mutant}, ayrintili=False)
    mutant_yasal = not kirmizi_yasal
    mutant_tahsilat = not ihlaller(
        '<div><span>Gönderim</span><span>250,00 TL</span></div>'
        '<script>lines.push("Gönderim: " + kurusMetni(kargo));</script>')

    # --- SERBEST IFADE (22 Ara): kontrol YESIL, bes mutant KIRMIZI ---
    # Kontrol: dokunulmamis kaynak serbestlikle YESIL olmali ve ifade kaynakta GERCEKTEN
    # gecmeli; yoksa mutantlarin kirmizisi "her sey kirmizi" totolojisidir
    # ([[fikstur-degeri-mutasyon-koru]]), yesili de "ifade zaten yok" vakumudur.
    serbest_var, _g = kargo_sifir_mi(secenek)
    kontrol_kirmizi, _k = olc(index_override=index_html, ayrintili=False)
    ifade_sayisi = gorunur_metin(index_html).count(_SERBEST_KATLANMIS)
    capalar_var = (ifade_sayisi >= 1 and SERBEST_IFADE in index_html
                   and all(("var %s = 0;" % ad) in secenek for ad in KARGO_SABITLERI))
    serbest_kontrol = serbest_var and not kontrol_kirmizi and capalar_var
    # Serbestlik olmadan ayni kaynak KIRMIZI yanmali (serbestlik gercekten bir sey tasiyor).
    serbestsiz_kirmizi = bool(ihlaller(index_html, serbest=False))

    def _mutant_kirmizi(metin=None, secenek_kaynak=None):
        kirmizi_m, _y = olc(index_override=metin if metin is not None else index_html,
                            ayrintili=False, secenek_override=secenek_kaynak)
        degisti = (metin is not None and metin != index_html) or (
            secenek_kaynak is not None and secenek_kaynak != secenek)
        return degisti and bool(kirmizi_m)

    m_esik = _mutant_kirmizi(index_html.replace(
        SERBEST_IFADE, "2.500 TL üzeri ücretsiz kargo", 1)) if capalar_var else False
    m_kosul = _mutant_kirmizi(index_html.replace(
        SERBEST_IFADE, SERBEST_IFADE + ", 2.500 TL üzeri", 1)) if capalar_var else False
    m_baska = _mutant_kirmizi(index_html.replace(
        SERBEST_IFADE, "Kargo bedava", 1)) if capalar_var else False
    m_ucret = _mutant_kirmizi(secenek_kaynak=secenek.replace(
        "var KARGO_UCRET_KURUS = 0;", "var KARGO_UCRET_KURUS = 25000;", 1)) if capalar_var else False
    m_esik_geri = _mutant_kirmizi(secenek_kaynak=secenek.replace(
        "var KARGO_BEDAVA_ESIK_KURUS = 0;", "var KARGO_BEDAVA_ESIK_KURUS = 250000;", 1)) \
        if capalar_var else False

    sonra = {yol: sha256(yol) for yol in izlenen}
    sha_esit = once == sonra
    print("MUTANT_KARGO_GERI=%s" % (
        "CAPA_YOK" if not mutant_capa else
        "KIRMIZI_YAKTI" if mutant_kargo else "YAKMADI"))
    print("MUTANT_YANLIS_POZITIF_YASAL=%s" % (
        "YAKMADI" if mutant_yasal else "YAKTI"))
    print("MUTANT_YANLIS_POZITIF_TAHSILAT=%s" % (
        "YAKMADI" if mutant_tahsilat else "YAKTI"))
    print("SERBEST_CAPALAR=%s (ifade gorunur metinde %d kez)" % (
        "VAR" if capalar_var else "YOK", ifade_sayisi))
    print("SERBEST_KONTROL_YESIL=%s" % ("EVET" if serbest_kontrol else "HAYIR"))
    print("SERBESTSIZ_AYNI_KAYNAK=%s" % ("KIRMIZI_YAKTI" if serbestsiz_kirmizi else "YAKMADI"))
    print("MUTANT_SERBEST_ELLE_ESIK=%s" % ("KIRMIZI_YAKTI" if m_esik else "YAKMADI"))
    print("MUTANT_SERBEST_EKLI_KOSUL=%s" % ("KIRMIZI_YAKTI" if m_kosul else "YAKMADI"))
    print("MUTANT_SERBEST_BASKA_IFADE=%s" % ("KIRMIZI_YAKTI" if m_baska else "YAKMADI"))
    print("MUTANT_SERBEST_UCRET_GERI=%s" % ("KIRMIZI_YAKTI" if m_ucret else "YAKMADI"))
    print("MUTANT_SERBEST_ESIK_GERI=%s" % ("KIRMIZI_YAKTI" if m_esik_geri else "YAKMADI"))
    print("SHA256_GERI_ALIM=%s" % ("ESIT" if sha_esit else "FARKLI"))
    if (mutant_kargo and mutant_yasal and mutant_tahsilat and sha_esit
            and capalar_var and serbest_kontrol and serbestsiz_kirmizi
            and m_esik and m_kosul and m_baska and m_ucret and m_esik_geri):
        print("SONUC: YESIL — uc eski + bes serbest-ifade mutanti ve iki kontrol olculdu")
        return 0
    print("SONUC: KIRMIZI — mutant kabulunde eksik var")
    return 1


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--kendini-test", action="store_true")
    args = parser.parse_args()
    if args.kendini_test:
        return kendini_test()
    pazarlama, _yasal = olc()
    if pazarlama:
        print("SONUC: KIRMIZI — pazarlama yuzeyinde kargo ucreti/bedava-esik vaadi var")
        return 1
    print("SONUC: YESIL — pazarlama yuzeyinde kargo ucreti/bedava-esik vaadi yok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
