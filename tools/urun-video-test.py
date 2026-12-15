#!/usr/bin/env python3
"""URUN VIDEOSU — kabul + mutant (15 Ara 2026, urun sayfasinda YouTube
videosu standardi).

STANDART: urun kaydinda `video` = tek YouTube adresi. Sema tek kaynak
`arama.VIDEO_ALAN` / `arama.video_sebebi` / `arama.youtube_kimligi`; urun sayfasi
`build.video_kutusu_html` ile aciklamanin SONUNA tiklayinca yerinde oynayan 16:9 kutu basar.

VAKALAR
  S1 kabul edilen 6 adres bicimi -> dogru 11 karakterlik kimlik
  S2 reddedilen 9 deger (http, yabanci alan, alt-alan kandirmacasi, 10/12 karakter,
     javascript:, tirnak enjeksiyonu, bos, str olmayan) -> kimlik None
  S3 katalog tip kapisi: gecerli adres None; gecersiz adres ve str-olmayan deger SEBEP
  S4 duzelt.py: `video` DEGISTIRILEBILIR kumede ve _alan_tip_hatasi gecersizi REDDEDER
  P1 videolu sentetik urun sayfasi: kutu AÇIKLAMANIN ICINDE (.desc), data-yt=<kimlik>,
     kucuk resim i.ytimg.com lazy, oynatici youtube-nocookie.com, JS'siz baglanti
     youtube.com/watch, script TAM 1 kez
  P2 videosuz urun sayfasi: kutu/script YOK (bos kutu basilmaz)
  P3 gecersiz video alanli urun: render FAIL-LOUD (SystemExit), sessiz atlama YOK
  P4 enjeksiyon: adres yerine `"><script>` tasiyan deger sayfaya GIRMEZ (P3 ile reddedilir)
MUTANTLAR (izole modul kopyasi; OLMELI = ilgili vaka KIRMIZI)
  M1 kimlik regex'i 10-12 karaktere gevsetilir -> S2 KIRMIZI
  M2 build'de video kutusu aciklamaya eklenmez -> P1 KIRMIZI
  M3 oynatici youtube.com/embed'e (cerezli) cevrilir -> P1 KIRMIZI
  M4 build gecersiz videoyu sessizce atlar -> P3 KIRMIZI

KOSUM: python3 tools/urun-video-test.py   (rc 0 yalniz tum vakalar + tum mutantlar)
"""
import importlib.util
import os
import re
import sys
import types

TOOLS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TOOLS)

KIMLIK = "d-5poqJMQYw"
KABUL = [
    "https://www.youtube.com/watch?v=" + KIMLIK,
    "https://youtube.com/watch?v=" + KIMLIK + "&t=30s",
    "https://m.youtube.com/watch?feature=share&v=" + KIMLIK,
    "https://youtu.be/" + KIMLIK + "?si=abc",
    "https://www.youtube.com/shorts/" + KIMLIK,
    "https://www.youtube.com/embed/" + KIMLIK,
]
RED = [
    "http://www.youtube.com/watch?v=" + KIMLIK,
    "https://www.youtube.com.kotu.example/watch?v=" + KIMLIK,
    "https://kotu.example/watch?v=" + KIMLIK,
    "https://www.youtube.com/watch?v=d-5poqJMQY",
    "https://www.youtube.com/watch?v=d-5poqJMQYwX",
    "javascript:alert(1)//youtu.be/" + KIMLIK,
    'https://youtu.be/' + KIMLIK[:10] + '"',
    "",
    12345,
]


def _yukle(ad, yol, degistir=None):
    """Modulu (istege bagli metin degisikligiyle) izole yukler."""
    with open(yol, encoding="utf-8") as f:
        kaynak = f.read()
    if degistir:
        eski, yeni = degistir
        if kaynak.count(eski) != 1:
            return None
        kaynak = kaynak.replace(eski, yeni)
    mod = types.ModuleType(ad)
    mod.__file__ = yol
    sys.modules[ad] = mod
    exec(compile(kaynak, yol, "exec"), mod.__dict__)
    return mod


def _urun(**ek):
    p = {"id": "sentetik-video-test", "kategori": "Tamirat",
         "baslik": "Sentetik Video Test Urunu", "aciklama": "Satir bir.\nSatir iki.",
         "fiyat": "850 TL", "gorseller": ["https://media.pruvo3d.com/urunler/sentetik-1.jpg"],
         "marka": []}
    p.update(ek)
    return p


def _desc(sayfa):
    m = re.search(r'<div class="desc">(.*?)</div>\s*\n', sayfa, re.S)
    return m.group(1) if m else ""


def eksenler(arama, build, duzelt):
    k = {}
    k["S1"] = [u for u in KABUL if arama.youtube_kimligi(u) != KIMLIK]
    k["S2"] = [u for u in RED if arama.youtube_kimligi(u) is not None]
    s3 = []
    if arama.katalog_alan_tip_sebebi("video", KABUL[0]) is not None:
        s3.append("gecerli adres reddedildi")
    if arama.katalog_alan_tip_sebebi("video", RED[2]) is None:
        s3.append("yabanci alan kabul edildi")
    if arama.katalog_alan_tip_sebebi("video", ["x"]) is None:
        s3.append("liste kabul edildi")
    k["S3"] = s3
    s4 = []
    if "video" not in duzelt.DEGISTIRILEBILIR:
        s4.append("video DEGISTIRILEBILIR degil")
    if duzelt._alan_tip_hatasi("video", RED[1]) is None:
        s4.append("duzelt gecersizi kabul etti")
    if duzelt._alan_tip_hatasi("video", KABUL[3]) is not None:
        s4.append("duzelt gecerliyi reddetti")
    k["S4"] = s4

    p1 = []
    try:
        sayfa = build.render_product(_urun(video=KABUL[0]), [_urun(video=KABUL[0])])
        desc = _desc(sayfa)
        for parca, ad in (
                ('class="yt-sarmal"', "kutu aciklamada"),
                ('data-yt="%s"' % KIMLIK, "data-yt"),
                ("https://i.ytimg.com/vi/%s/hqdefault.jpg" % KIMLIK, "kucuk resim"),
                ('loading="lazy"', "lazy"),
                ('href="https://www.youtube.com/watch?v=%s"' % KIMLIK, "JS'siz baglanti")):
            if parca not in desc:
                p1.append(ad + " YOK")
        if "https://www.youtube-nocookie.com/embed/" not in sayfa:
            p1.append("nocookie oynatici YOK")
        if "www.youtube.com/embed" in sayfa:
            p1.append("cerezli embed VAR")
        if sayfa.count("a.yt-kutu[data-yt]") != 1:
            p1.append("script sayisi=%d" % sayfa.count("a.yt-kutu[data-yt]"))
    except BaseException as h:  # noqa: BLE001
        p1.append("render hatasi %r" % (h,))
    k["P1"] = p1

    p2 = []
    try:
        sayfa = build.render_product(_urun(), [_urun()])
        if "yt-sarmal" in _desc(sayfa) or "a.yt-kutu[data-yt]" in sayfa:
            p2.append("videosuz sayfada kutu/script VAR")
    except BaseException as h:  # noqa: BLE001
        p2.append("render hatasi %r" % (h,))
    k["P2"] = p2

    for ad, deger in (("P3", RED[1]), ("P4", '"><script>alert(1)</script>')):
        try:
            sayfa = build.render_product(_urun(video=deger), [_urun(video=deger)])
            k[ad] = ["gecersiz video SESSIZCE gecti"
                     + (" + enjeksiyon sayfada" if "<script>alert(1)" in sayfa else "")]
        except SystemExit:
            k[ad] = []
        except BaseException as h:  # noqa: BLE001
            k[ad] = ["beklenmeyen hata %r" % (h,)]
    return k


def main():
    arama_yol = os.path.join(TOOLS, "arama.py")
    build_yol = os.path.join(TOOLS, "build.py")
    duzelt_yol = os.path.join(TOOLS, "duzelt.py")
    import arama  # noqa: E402
    import build  # noqa: E402
    duzelt = _yukle("duzelt_video_test", duzelt_yol)

    if len(sys.argv) == 3 and sys.argv[1] == "--onizleme":
        # Gorsel kontrol icin videolu sentetik sayfayi yazar (yazma YALNIZ bu bayrakla).
        with open(sys.argv[2], "w", encoding="utf-8") as f:
            f.write(build.render_product(_urun(video=KABUL[0]), [_urun(video=KABUL[0])]))
        print("ONIZLEME=%s" % sys.argv[2])
        return 0

    gecen = 0
    temel = eksenler(arama, build, duzelt)
    for ad, hata in temel.items():
        print("VAKA=%s OLCULEN=%s SONUC=%s" % (ad, "; ".join(map(str, hata)) or "beklenen",
                                              "KALDI" if hata else "GECTI"))
        gecen += not hata

    mutantlar = (
        ("M1", "arama", ('_YT_KIMLIK_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")',
                         '_YT_KIMLIK_RE = re.compile(r"^[A-Za-z0-9_-]{10,12}$")'), "S2"),
        ("M2", "build", ("        aciklama_html += video_kutusu_html(",
                         "        _ = video_kutusu_html("), "P1"),
        ("M3", "build", ('"f.src=\'https://www.youtube-nocookie.com/embed/\'+k',
                         '"f.src=\'https://www.youtube.com/embed/\'+k'), "P1"),
        ("M4", "build", ('            raise SystemExit("HATA: %s urununde gecersiz video alani',
                         '            return ""\n            raise SystemExit("HATA: %s urununde '
                         'gecersiz video alani'), "P3"),
    )
    olen = 0
    for ad, hangi, degistir, vaka in mutantlar:
        if hangi == "arama":
            m_arama = _yukle("arama", arama_yol, degistir)
            m_build = _yukle("build", build_yol) if m_arama is not None else None
        else:
            m_arama = _yukle("arama", arama_yol)
            m_build = _yukle("build", build_yol, degistir)
        if m_arama is None or m_build is None:
            print("MUTANT=%s OLCULEN=CAPA_TUTMADI SONUC=YASADI" % ad)
            continue
        sonuc = eksenler(m_arama, m_build, duzelt)
        oldu = bool(sonuc[vaka])
        print("MUTANT=%s VAKA=%s OLCULEN=%s SONUC=%s" % (
            ad, vaka, "; ".join(map(str, sonuc[vaka])) or "vaka-yesil",
            "OLDU" if oldu else "YASADI"))
        olen += oldu
    # gercek modulleri geri yukle (ayni surecte baska kullanim icin)
    _yukle("arama", arama_yol)

    print("URUN-VIDEO VAKA=%d/%d MUTANT=%d/%d" % (gecen, len(temel), olen, len(mutantlar)))
    return 0 if gecen == len(temel) and olen == len(mutantlar) else 1


if __name__ == "__main__":
    sys.exit(main())
