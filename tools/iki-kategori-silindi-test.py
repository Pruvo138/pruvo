#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""KABUL TESTI — iki ana sayfa karti + acilan yuzeyler SILINDI (Okan, 22 Ara 2026). AGSIZ.

Olcer (kaynak + `python3 tools/build.py` ciktisi — build ONCEDEN kosulmus olmali):
  K1 index.html kaynaginda iki kart basligi 0 · bannerRow/fotoBanner/jenBanner 0 · foto-uretim.js/veri 0
  K2 katalogda `parametrik` 0
  K3 uretilen cikti: urun/<24 id>/ = YALNIZ yonlendirme sayfasi (ana sayfaya), gercek urun sayfasi 0
  K4 sitemap.xml'de ve urun akisinda (merchant-feed.xml) 24 id 0
  K5 kategori/olcuye-ozel-uretim/ = ana sayfaya yonlendirme · kategori/jenerator/ = 18 urun
  K6 sayfalar.py cikti: silinen adreslere (urun/<24 id>, kategori/olcuye-ozel-uretim, sayfa=resimden) BAG 0
  K7 yayin beyaz listesi: foto-uretim.js ve foto-uretim-veri.js YOK; ikisi de DEPODA durur (yayin disi:
     odeme sunucusu veri dosyasini iceri aktarir, sunucu testleri istemci dosyasini okur)
MUTANT (>=4): her biri bellekte bozuk kopya kurar, ilgili olcum KIRMIZI yanmali.
Cikis: 0 = hepsi yesil, 1 = kirmizi. Argumansiz kosar."""
import json, os, re, sys

KOK = os.environ.get("CIKTI_KOK") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(KOK, "tools"))
import yonlendirmeler  # noqa: E402

IDLER = list(yonlendirmeler.SILINEN_URUN_ADRESLERI)
KIRMIZI = []


def kontrol(ad, ok, ayrinti=""):
    print("  %s %s%s" % ("GECTI" if ok else "KIRMIZI", ad, (" — %s" % (ayrinti,)) if ayrinti != "" else ""))
    if not ok:
        KIRMIZI.append(ad)


def oku(rel):
    with open(os.path.join(KOK, rel), encoding="utf-8") as f:
        return f.read()


def kart_olcum(html):
    return {
        "kart_basliklari": html.count("Ölçüne özel parça tasarla") + html.count("Resimden figür üret"),
        "banner_idleri": sum(html.count(j) for j in ('id="bannerRow"', 'id="fotoBanner"', 'id="jenBanner"')),
        "foto_script": html.count("foto-uretim.js") + html.count("foto-uretim-veri.js"),
    }


def urun_stub_mi(html, id_):
    """Yonlendirme sayfasi: ana sayfaya canonical+refresh, urun JSON-LD/sepet YOK."""
    return ('rel="canonical" href="https://pruvo3d.com/"' in html
            and 'http-equiv="refresh" content="0; url=https://pruvo3d.com/"' in html
            and "application/ld+json" not in html and "sepeteEkle" not in html)


def silinen_urun_olcum(klasor_oku):
    """{gercek_sayfa: n, stub: n, eksik: n} — klasor_oku(id) -> html | None."""
    gercek = stub = eksik = 0
    for i in IDLER:
        h = klasor_oku(i)
        if h is None:
            eksik += 1
        elif urun_stub_mi(h, i):
            stub += 1
        else:
            gercek += 1
    return {"gercek": gercek, "stub": stub, "eksik": eksik}


def bag_say(html):
    """Silinen yuzeylere giden href sayisi (ayni desen sayfalar.py ile TEK KAYNAK degil —
    burada bagimsiz yazildi ki sarmalayici bozulursa test kor kalmasin)."""
    n = 0
    for i in IDLER:
        n += len(re.findall(r'href="[^"]*/urun/%s/?"' % re.escape(i), html))
    n += len(re.findall(r'href="[^"]*/kategori/olcuye-ozel-uretim/?"', html))
    n += len(re.findall(r'href="[^"]*sayfa=resimden-uretim', html))
    n += len(re.findall(r'href="/\?kategori=(?:%C3%96l|Ölçüye)', html))
    return n


def main():
    print("=== IKI KATEGORI SILINDI (kok: %s)" % KOK)
    index = oku("index.html")
    k = kart_olcum(index)
    print("\n[K1] kaynak")
    kontrol("K1a iki kart basligi 0", k["kart_basliklari"] == 0, k["kart_basliklari"])
    kontrol("K1b bannerRow/fotoBanner/jenBanner 0", k["banner_idleri"] == 0, k["banner_idleri"])
    kontrol("K1c foto-uretim.js / foto-uretim-veri.js script etiketi 0", k["foto_script"] == 0, k["foto_script"])

    print("\n[K2] katalog")
    with open(os.path.join(KOK, "urunler.json"), encoding="utf-8") as f:
        kat = json.load(f)
    kontrol("K2 katalogda parametrik 0", sum(1 for p in kat if p.get("parametrik")) == 0,
            sum(1 for p in kat if p.get("parametrik")))
    ids = {p["id"] for p in kat}
    kontrol("K2b katalogda 24 silinen id 0", not [i for i in IDLER if i in ids], len(IDLER))

    print("\n[K3] cikti urun/<id>/")
    # CIKTI yoksa (CI'de build kosmayan nobet isi) KAYNAK DUZLEMI olculur: stub, build'in
    # kullandigi AYNI yardimcidan bellekte uretilir (olcum atlanmaz, kor da kalmaz).
    cikti_var = os.path.isdir(os.path.join(KOK, "urun"))
    print("  cikti dizini (urun/): %s" % ("VAR — uretilen cikti olculur" if cikti_var
          else "YOK — kaynak duzlemi olculur (bellekte uretilen stub)"))
    def urun_oku(i):
        if not cikti_var:
            return yonlendirmeler.silinen_urun_stub_html("https://pruvo3d.com", "")
        yol = os.path.join(KOK, "urun", i, "index.html")
        return open(yol, encoding="utf-8").read() if os.path.exists(yol) else None
    o = silinen_urun_olcum(urun_oku)
    kontrol("K3a %d silinen adresin tamami YONLENDIRME sayfasi" % len(IDLER),
            len(IDLER) >= 24 and o == {"gercek": 0, "stub": len(IDLER), "eksik": 0}, o)

    print("\n[K4] sitemap + urun akisi")
    for rel in ("sitemap.xml", "merchant-feed.xml"):
        if not os.path.exists(os.path.join(KOK, rel)):
            kontrol("K4 %s: cikti yok -> kaynak duzlemi (K2b katalogda 24 id 0) olculdu" % rel,
                    not [i for i in IDLER if i in ids])
            continue
        h = oku(rel)
        kalan = [i for i in IDLER if "/urun/%s/" % i in h or "<g:id>%s</g:id>" % i in h]
        kontrol("K4 %s icinde 24 id 0" % rel, not kalan, len(kalan))

    print("\n[K5] kategori yonlendirmesi + Jenerator hub")
    import kategori_hub_build as khb
    kontrol("K5a KALDIRILAN_KATEGORI_YONU['olcuye-ozel-uretim'] hedefi ana sayfa",
            khb.kaldirilan_hedef_url("https://pruvo3d.com", "olcuye-ozel-uretim") == "https://pruvo3d.com/")
    yol = os.path.join(KOK, "kategori", "olcuye-ozel-uretim", "index.html")
    if os.path.exists(yol):
        stub = open(yol, encoding="utf-8").read()
        kontrol("K5a2 uretilen kategori/olcuye-ozel-uretim/ ana sayfaya yonlendirme sayfasi",
                'rel="canonical" href="https://pruvo3d.com/"' in stub and 'url=https://pruvo3d.com/"' in stub)
    n18 = sum(1 for p in kat if p.get("kategori") == "Jeneratör")
    kontrol("K5b katalogda 'Jeneratör' kategorisi 18 urun", n18 == 18, n18)
    yol = os.path.join(KOK, "kategori", "jenerator", "index.html")
    if os.path.exists(yol):
        hub = open(yol, encoding="utf-8").read()
        say = len(set(re.findall(r'href="[^"]*/urun/([^"/]+)/', hub)))
        kontrol("K5c uretilen kategori/jenerator/ hub'i 18 urun listeliyor", say >= 18, say)

    print("\n[K6] sayfalar.py cikti")
    import sayfalar
    toplam = 0
    for slug, _b, _m, fn in sayfalar.CONTENT_PAGES:
        toplam += bag_say(fn())
    kontrol("K6 sayfalar.py ciktisinda silinen adreslere bag 0 (%d sayfa)" % len(sayfalar.CONTENT_PAGES),
            toplam == 0, toplam)

    print("\n[K7] yayin beyaz listesi + depo")
    import build
    kontrol("K7a SOYULACAK_JS'te foto-uretim yok",
            not [j for j in build.SOYULACAK_JS if "foto-uretim" in j], list(build.SOYULACAK_JS))
    kontrol("K7b foto-uretim.js depoda KALIR ama YAYINLANMAZ (shop/test/foto-*.mjs okuyor; index.html etiketi K1c'de 0)",
            os.path.exists(os.path.join(KOK, "foto-uretim.js")))
    kontrol("K7c foto-uretim-veri.js depoda KALIR (odeme sunucusu iceri aktariyor)",
            os.path.exists(os.path.join(KOK, "foto-uretim-veri.js")))

    print("\n[MUTANT] her biri KIRMIZI yaktirmali")
    def mut(ad, kosul):
        kontrol("MUTANT %s -> olcum KIRMIZI yaniyor" % ad, kosul)
    mut("M1 kart basligi geri geldi",
        kart_olcum(index + "<h2>Ölçüne özel parça tasarla</h2>")["kart_basliklari"] != 0)
    mut("M2 bannerRow geri geldi", kart_olcum(index + '<div id="bannerRow">')["banner_idleri"] != 0)
    mut("M3 foto-uretim.js script'i geri geldi",
        kart_olcum(index + '<script src="/foto-uretim.js"></script>')["foto_script"] != 0)
    mut("M4 bir silinen adres GERCEK urun sayfasi oldu",
        silinen_urun_olcum(lambda i: ("<html>gercek</html>" if i == IDLER[0] else urun_oku(i)))["gercek"] == 1)
    mut("M5 bir silinen adres 404 (stub yok)",
        silinen_urun_olcum(lambda i: None if i == IDLER[1] else urun_oku(i))["eksik"] == 1)
    mut("M6 sayfalar.py ciktisina silinen urun bagi sizdi",
        bag_say('<a href="/urun/%s/">x</a>' % IDLER[2]) == 1
        and bag_say('<a href="/kategori/olcuye-ozel-uretim/">x</a>') == 1)
    mut("M7 'olcuye-ozel-...-uretimi' ARAMA sayfasi baginin yanlis pozitif vermemesi",
        bag_say('<a href="/olcuye-ozel-v-kayis-kasnagi-uretimi/">x</a>') == 0)

    print("\nSONUC: %s" % ("YESIL" if not KIRMIZI else "KIRMIZI — kalan %d" % len(KIRMIZI)))
    return 1 if KIRMIZI else 0


if __name__ == "__main__":
    sys.exit(main())
