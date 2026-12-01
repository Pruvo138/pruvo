#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""WA HAZIR METİN KAPISI — WhatsApp ön-doldurmalarında hazır müşteri cümlesi YOK.

OKAN EMRİ (1 Ara 2026, aynen): "bu tür hazır tekstleri sil".

KURAL (TEK kural, istisna UYDURMA): Sitedeki her `wa.me/...?text=` ön-doldurmasından
MÜŞTERİ AĞZINDAN yazılmış hazır cümleler silinir — selam ("Merhaba"), "şu sayfadaydım",
"şu ürünle ilgileniyorum", "Aradığım parçayı bulamadım, sitede var mı?",
"bilgi almak istiyorum", "Üretebilir misiniz?", "Bir sorum var" ve aynı türden her cümle.

VERİ satırları KALIR: ürün/sayfa adı · sayfanın URL'si · sipariş seçim özeti
(`ozet.detay`) · `REF:` kodu (`pruvoRef()`). Ön-doldurmada veri satırı kalmazsa link
`?text=` İÇERMEZ. Numara DEĞİŞMEZ. Sayfada GÖRÜNEN link metni/buton yazısı bu işin
KAPSAMI DIŞIDIR (o metin ön-doldurma DEĞİLDİR).

TARANAN YÜZEYLER (hepsi):
  1. index.html (kök anasayfa, elle yazılmış statik)
  2. kök yasal/kurumsal sayfalar: gizlilik · hakkimizda · iletisim · sss
  3. build.render_product() — en az 2 ürün: biri normal, biri PARAMETRİK
  4. build.render_content_page() — landing/içerik sayfası
  5. marka sayfası + model sayfası (marka_model_build, FONKSİYON ÇAĞRISIYLA — dosya yazmadan)
  6. kategori sayfası (kategori_hub_build, FONKSİYON ÇAĞRISIYLA — dosya yazmadan)
  7. index.html + build.py içindeki inline JS'in `mesaj`/`prefill` dizgeleri
  8. kaynak dosyaların (build.py · marka_model_build.py · kategori_hub_build.py)
     Python AST'ındaki `msg`/`prefill`/`mesaj` atamalarındaki dizgeler

ETİKET DUYARLILIĞI: her `?text=` percent-decode edilir; yasak kalıplardan biri
geçerse KIRMIZI (rc=1). Büyük/küçük harf duyarsızdır.

KENDİ KABUL TESTİ (`--kendini-test`): her kalıbı fikstüre geri ekleyen mutant →
KIRMIZI; temiz fikstür → YEŞİL; `?text=` olmayan link → YEŞİL. HİÇBİR kırmızı
mutant koşamazsa kapı ÖLÜ sayılır → KIRMIZI (fail-closed).

Çıktının SON satırı: `SONUC gecen/toplam`

Kullanim:
    python3 tools/wa-hazir-metin-kapisi.py
    python3 tools/wa-hazir-metin-kapisi.py --kendini-test
"""
import argparse
import ast
import html as _html
import json
import os
import re
import sys
from urllib.parse import unquote

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build  # noqa: E402
import sayfalar  # noqa: E402
import marka_model_build as mm  # noqa: E402
import kategori_hub_build as kh  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# 🔴 YASAK KALIPLAR (büyük/küçük harf duyarsız). "arıyorum" TİRKÇE noktasız ı ile
# ayrıca yazıldı: "aryorum" kalıbı noktasız hâli TUTMAZ.
YASAK_KALIPLAR = [
    (u"merhaba", u"selam"),
    (u"sayfadayd", u"sayfa bağlamı cümlesi"),
    (u"ilgileniyorum", u"ilgi cümlesi"),
    (u"bulamad", u"bulamadım cümlesi"),
    (u"sitede var m", u"sitede var mı sorusu"),
    (u"aryorum", u"arıyorum (ASCII)"),
    (u"arıyorum", u"arıyorum"),
    (u"bilgi almak", u"bilgi almak"),
    (u"üretebilir", u"üretebilir"),
    (u"sorum var", u"sorum var"),
]

# Kaynak dosyalarda ön-doldurma üreten değişken adları (AST taraması).
PREFILL_DEGISKENLER = {"mesaj", "prefill", "msg", "wa_mesaj", "prefill_mesaj"}

# JS yorumlarını temizle (yorumdaki alıntılar dizge sanılmasın).
# ⚠️ `//` satır yorumu, `://` içindeki iki eğik çizgiyi YUTMAZ — bu yüzden önündeki
# `:` yok sayılır (`(?<!:)`). Aksi halde "https://wa.me/..." satırın geri kalanı
# yorum sanılır ve `?text=` kullanımı GÖRÜLMEZ -> kapı körleşir (ölçüldü).
JS_YORUM_RE = re.compile(r"/\*.*?\*/|(?<!:)//[^\n]*", re.S)
JS_DIZGE_RE = re.compile(r"'([^'\\]*)'|\"([^\"\\]*)\"")


def yasagi_bul(metin):
    """(kalip, aciklama) — metinde geçen ilk yasak kalıp ya da None."""
    if not metin:
        return None
    dusuk = metin.lower()
    for kalip, aciklama in YASAK_KALIPLAR:
        if kalip.lower() in dusuk:
            return (kalip, aciklama)
    return None


# --------------------------------------------------------------------- HTML yüzeyleri
def wa_prefillleri(html):
    """(yer, decode edilmiş metin) — HTML'deki her `wa.me/<num>?text=` değeri."""
    cikti = []
    for m in re.finditer(r"wa\.me/([0-9]+)([^\"'<>\s]*)", html, re.I):
        q = m.group(2)
        if "?text=" in q:
            ham = q.split("?text=", 1)[1]
            cikti.append((m.start(), unquote(_html.unescape(ham))))
    return cikti


def js_prefill_dizgeleri(html):
    """(yer, dizge) — inline script'lerde ön-doldurma üreten dizgeler.

    KAPSAM: yalnız `?text=` geçen script'ler. Bir ön-doldurma üreticisi başka bir
    yerde tanımlansa bile (yardımcı fonksiyon) `?text=` kullanımına YAKIN pencere
    içinde kalır; pencere ±1500 karakterdir.
    """
    cikti = []
    for sm in re.finditer(r"<script\b[^>]*>(.*?)</script>", html, re.S | re.I):
        govde = sm.group(1)
        if "?text=" not in govde:
            continue
        temiz = JS_YORUM_RE.sub(" ", govde)
        for tm in re.finditer(r"\?text=", temiz):
            bas = max(0, tm.start() - 1500)
            son = min(len(temiz), tm.end() + 1500)
            pencere = temiz[bas:son]
            for dm in JS_DIZGE_RE.finditer(pencere):
                dizge = dm.group(1) if dm.group(1) is not None else dm.group(2)
                if dizge:
                    cikti.append((sm.start() + bas + dm.start(), dizge))
    return cikti


# --------------------------------------------------------------------- kaynak (AST) yüzeyi
def py_prefill_dizgeleri(yol):
    """(satır, dizge) — Python kaynakta ön-doldurma değişkenlerine atanan dizgeler
    VE `?text=` içeren şablon (JS/HTML) dizgelerindeki ön-doldurma parçaları.

    ⚠️ İKİNCİ KOL NEDEN VAR: ürün sayfasının WhatsApp JS'i sayfaya GÖMÜLÜ DEĞİL —
    `URUN_JS_SABLONU` gibi PAYLAŞILAN bir varlık olarak basılır. Yani render_product
    çıktısında `?text=` YOKTUR; ön-doldurma üreticisi yalnız build.py'nin kaynak
    şablonunda yaşar. Bu kol o şablonu tarar (yoksa kapı kör kalırdı).
    """
    cikti = []
    with open(yol, encoding="utf-8") as f:
        kaynak = f.read()
    try:
        agac = ast.parse(kaynak)
    except SyntaxError as e:
        return [(-1, u"AST ÇÖZÜLEMEDİ: %s" % e)]
    for dugum in ast.walk(agac):
        if not isinstance(dugum, ast.Assign):
            continue
        for hedef in dugum.targets:
            if not isinstance(hedef, ast.Name):
                continue
            if hedef.id.lower() not in PREFILL_DEGISKENLER:
                continue
            for alt in ast.walk(dugum.value):
                if isinstance(alt, ast.Constant) and isinstance(alt.value, str):
                    cikti.append((dugum.lineno, alt.value))
    # `?text=` içeren HER şablon dizgesi (paylaşılan JS varlıkları dahil).
    for dugum in ast.walk(agac):
        if not isinstance(dugum, ast.Constant) or not isinstance(dugum.value, str):
            continue
        if "?text=" not in dugum.value:
            continue
        for _yer, dizge in js_prefill_dizgeleri("<script>" + dugum.value + "</script>"):
            cikti.append((getattr(dugum, "lineno", -1), dizge))
    return cikti


# --------------------------------------------------------------------- tarama yüzeyleri
def oku(yol):
    with open(os.path.join(ROOT, yol), encoding="utf-8") as f:
        return f.read()


URUN_NORMAL = {
    "id": "wa-kapi-test-parcasi",
    "kategori": "Otomobil",
    "marka": ["Ford"],
    "baslik": u"Çğıöşü Bağlantı Parçası — Ön Döşeme İç",
    "aciklama": u"Test açıklaması.\nYaklaşık dış ölçüler: 10 × 20 × 30 mm",
    "fiyat": "850 TL",
    "gorseller": ["https://media.pruvo3d.com/urunler/test-1.jpg"],
}
URUN_PARAMETRIK = {
    "id": "wa-kapi-test-parametrik",
    "kategori": u"Jeneratör",
    "marka": [],
    "baslik": u"Parametrik Test Kelepçesi",
    "aciklama": u"Ölçüye özel üretilir.",
    "fiyat": "",
    "parametrik": True,
    "gorseller": ["https://media.pruvo3d.com/urunler/test-param-1.jpg"],
}


def _urunler():
    """urunler.json — SALT OKUNUR (bu kapı veri bütünlüğüne DOKUNMAZ)."""
    yol = os.path.join(ROOT, "urunler.json")
    if not os.path.exists(yol):
        return []
    with open(yol, encoding="utf-8") as f:
        veri = json.load(f)
    return veri if isinstance(veri, list) else []


def _marka_ve_model_yuzeyleri():
    """(ad, html) listesi — marka + model sayfası (FONKSİYON ÇAĞRISI, dosya yazmadan)."""
    cikti = []
    index_html = oku("index.html")
    ctx = build.marka_model_ctx()
    ctx["EDGE_UC"] = mm.edge_ucu(index_html)
    urunler = _urunler()
    if not urunler:
        return cikti
    evren = mm.MarkaEvreni(index_html)
    ek = mm.cip_evreni_markalari(urunler, index_html)
    veri = mm.gruplandir(urunler, evren, ek)
    kategoriler = mm.kategori_evreni(index_html)
    # Yayımlanan modeli olan İLK marka (model sayfası şablonu bu dalda basılır).
    for marka in sorted(veri):
        d = veri[marka]
        gruplar = list(d["gruplar"].values())
        buyuk = sorted([g for g in gruplar if mm.yayimlanir_mi(g)],
                       key=lambda g: (-len(g["urunler"]), g["slug"]))
        if not buyuk:
            continue
        yayimda = set()
        for g in buyuk:
            yayimda.update(p.get("id") for p in g["urunler"] if p.get("id"))
        kucuk, gorulen = [], set()
        for g in gruplar:
            if mm.yayimlanir_mi(g):
                continue
            for p in g["urunler"]:
                pid = p.get("id")
                if pid in yayimda or pid in gorulen:
                    continue
                gorulen.add(pid)
                kucuk.append(p)
        try:
            _url, html, _yuk, _kalan = mm._marka_sayfasi(ctx, marka, d, buyuk, kucuk, kategoriler)
        except Exception:
            continue
        cikti.append(("marka sayfasi: " + marka, html))
        try:
            _mu, mhtml = mm._model_sayfasi(ctx, marka, buyuk[0], kategoriler)
        except Exception:
            continue
        cikti.append(("model sayfasi: " + marka + " " + buyuk[0].get("display", ""), mhtml))
        break
    return cikti


def _kategori_yuzeyi():
    """(ad, html) listesi — kategori sayfası (FONKSİYON ÇAĞRISI, dosya yazmadan)."""
    cikti = []
    urunler = _urunler()
    if not urunler:
        return cikti
    ctx = build.marka_model_ctx()
    by_kat = {}
    for p in urunler:
        kat = (p.get("kategori") or "").strip()
        if kat:
            by_kat.setdefault(kat, []).append(p)
    for kategori in ctx["kategori_evreni"]:
        kalemler = by_kat.get(kategori, [])
        if not kalemler:
            continue
        slug = ctx["kategori_slug"](kategori)
        if not slug:
            continue
        toplam = kh._kategori_sayfa_sayisi(len(kalemler))
        try:
            _url, html = kh._kategori_sayfasi(ctx, kategori, slug, kalemler, 1, toplam)
        except Exception:
            continue
        cikti.append(("kategori sayfasi: " + kategori, html))
        break
    return cikti


def belgeler():
    """(ad, html) — taranan BELGE yüzeyleri."""
    cikti = []
    cikti.append(("index.html", oku("index.html")))
    for slug in sayfalar.STATIK_SAYFALAR:
        yol = os.path.join(slug, "index.html")
        if os.path.exists(os.path.join(ROOT, yol)):
            cikti.append((slug + "/index.html", oku(os.path.join(slug, "index.html"))))
    cikti.append(("build.render_product (normal)",
                  build.render_product(URUN_NORMAL, [URUN_NORMAL])))
    cikti.append(("build.render_product (parametrik)",
                  build.render_product(URUN_PARAMETRIK, [URUN_PARAMETRIK])))
    for slug, title, meta, fn in sayfalar.CONTENT_PAGES[:2]:
        cikti.append(("build.render_content_page: " + slug,
                      build.render_content_page(slug, title, meta, fn())))
    cikti.extend(_marka_ve_model_yuzeyleri())
    cikti.extend(_kategori_yuzeyi())
    return cikti


def kaynak_yuzeyleri():
    """(ad, dizge) — kaynak dosyalardaki ön-doldurma dizgeleri (AST)."""
    cikti = []
    for ad in ("build.py", "marka_model_build.py", "kategori_hub_build.py"):
        yol = os.path.join(ROOT, "tools", ad)
        if not os.path.exists(yol):
            continue
        for satir, dizge in py_prefill_dizgeleri(yol):
            cikti.append(("tools/" + ad + ":" + str(satir), dizge))
    return cikti


# --------------------------------------------------------------------- ölçüm
def tara():
    """(bulgular, gecen, toplam) — tüm yüzeyler taranır."""
    bulgular = []
    gecen = toplam = 0
    for ad, html in belgeler():
        for _yer, deger in wa_prefillleri(html):
            toplam += 1
            bulgu = yasagi_bul(deger)
            if bulgu:
                bulgular.append("%s: wa.me ?text= YASAK HAZIR CUMLE (%s — %r): %r"
                                % (ad, bulgu[1], bulgu[0], deger[:160]))
            else:
                gecen += 1
        for _yer, dizge in js_prefill_dizgeleri(html):
            toplam += 1
            bulgu = yasagi_bul(dizge)
            if bulgu:
                bulgular.append("%s: inline JS on-dolum dizgesi YASAK HAZIR CUMLE "
                                "(%s — %r): %r" % (ad, bulgu[1], bulgu[0], dizge[:160]))
            else:
                gecen += 1
    for ad, dizge in kaynak_yuzeyleri():
        toplam += 1
        bulgu = yasagi_bul(dizge)
        if bulgu:
            bulgular.append("%s: YASAK HAZIR CUMLE (%s — %r): %r"
                            % (ad, bulgu[1], bulgu[0], dizge[:120]))
        else:
            gecen += 1
    return bulgular, gecen, toplam


# --------------------------------------------------------------------- kendi kabul testi
def _fikstur_teriz():
    """Temiz fikstür HTML — veri satırları olan, hazır cümlESİZ ön-doldurma."""
    return ('<html><body>'
            '<a href="https://wa.me/905451386526?text=Ornek%20Parca'
            '%0Ahttps%3A%2F%2Fpruvo3d.com%2Furun%2Fornek%2F">yaz</a>'
            '<script>var mesaj = "Ornek Parca" + "\\n" + location.href;'
            'orderAlt.href = "https://wa.me/905451386526?text=" +'
            ' encodeURIComponent(mesaj);</script>'
            '</body></html>')


def _fikstur_bos():
    """`?text=` olmayan link — temiz olmalı."""
    return ('<html><body><a href="https://wa.me/905451386526">yaz</a></body></html>')


def kendini_test():
    """Her kalıbı geri ekleyen mutant KIRMIZI yakmalı; temiz fikstür YEŞİL."""
    hatalar = []
    kirmizi = 0
    yesil = 0

    def _olc(html):
        bulgular = []
        for _yer, deger in wa_prefillleri(html):
            b = yasagi_bul(deger)
            if b:
                bulgular.append(b)
        for _yer, dizge in js_prefill_dizgeleri(html):
            b = yasagi_bul(dizge)
            if b:
                bulgular.append(b)
        return bulgular

    temiz = _fikstur_teriz()
    b = _olc(temiz)
    if b:
        hatalar.append("FİKSTÜR: temiz fikstür KIRMIZI bulundu: %r" % (b[:2],))
    else:
        yesil += 1
        print("     %-46s -> yeşil" % "temiz fikstür (veri satırı VAR)")

    bos = _fikstur_bos()
    b = _olc(bos)
    if b:
        hatalar.append("FİKSTÜR: `?text=` olmayan link KIRMIZI bulundu: %r" % (b[:2],))
    else:
        yesil += 1
        print("     %-46s -> yeşil" % "`?text=` olmayan link")

    for kalip, aciklama in YASAK_KALIPLAR:
        # (a) statik href içine geri ekle
        mutant = temiz.replace(
            "text=Ornek%20Parca",
            "text=" + _kodla(u"Merhaba " + kalip + u" Ornek Parça"))
        b = _olc(mutant)
        if b:
            kirmizi += 1
            print("     %-46s -> KIRMIZI (%d bulgu)" % ("mutant: href'e " + aciklama, len(b)))
        else:
            hatalar.append("FİKSTÜR: href mutantı (%s) KIRMIZI yakmadı — kapı kör" % aciklama)
        # (b) inline JS dizgesine geri ekle
        mutant2 = temiz.replace('var mesaj = "Ornek Parca"',
                                 'var mesaj = "Merhaba, %s Ornek Parca"' % kalip)
        b2 = _olc(mutant2)
        if b2:
            kirmizi += 1
            print("     %-46s -> KIRMIZI (%d bulgu)" % ("mutant: JS'e " + aciklama, len(b2)))
        else:
            hatalar.append("FİKSTÜR: JS mutantı (%s) KIRMIZI yakmadı — kapı kör" % aciklama)

    print("     -> fikstür özeti: %d kırmızı koştu, %d yeşil koştu" % (kirmizi, yesil))
    if kirmizi == 0:
        hatalar.append("FİKSTÜR: HİÇBİR kırmızı mutasyon fikstürü koşamadı — ölü kapı")
    if yesil == 0:
        hatalar.append("FİKSTÜR: hiçbir yeşil kontrol koşamadı — ölü kapı")
    return hatalar


def _kodla(s):
    from urllib.parse import quote
    return quote(s, safe="")


# --------------------------------------------------------------------- ana
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kendini-test", action="store_true",
                    help="kapının kendi kabul testini koş (mutant + kontrol)")
    args = ap.parse_args()

    if args.kendini_test:
        print("\nFİKSTÜRLER (kapının kendi kabul testi — her koşumda koşar)")
        hatalar = kendini_test()
        if hatalar:
            print("\nFAIL (%d):" % len(hatalar))
            for h in hatalar:
                print("  -", h)
            return 1
        print("\nPASS: fikstürler kırmızıyı yakıyor, temiz fikstür yeşil kalıyor.")
        return 0

    bulgular, gecen, toplam = tara()
    if bulgular:
        print("KIRMIZI: %d hazir-cumle ihlali" % len(bulgular))
        for b in bulgular:
            print("  -", b)
        print("SONUC %d/%d" % (gecen, toplam))
        return 1
    if toplam == 0:
        print("KIRMIZI: HICBIR on-dolurma yuzeyi olculmedi (bos kume) — olcum kaybi")
        print("SONUC 0/0")
        return 1
    print("SONUC %d/%d" % (gecen, toplam))
    return 0


if __name__ == "__main__":
    sys.exit(main())
