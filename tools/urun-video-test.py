#!/usr/bin/env python3
"""URUN VIDEOSU + URUN BELGELERI — kabul + mutant (15 Ara 2026 video standardi;
16 Ara 2026 Okan: "pdf yi de sayfada buton olarak goster. videoyu pencere icinde").

STANDART:
  `video`    = tek YouTube adresi -> aciklamanin SONUNA sayfada oynayan GOMULU 16:9
               oynatici (iframe youtube-nocookie.com/embed); YouTube'a atan baglanti/kucuk
               resim vitrini YOK.
  `belgeler` = [{"ad","url"}] -> videonun altinda "<ad> (PDF)" butonlari; url yalniz
               https://media.pruvo3d.com/belgeler/<dosya>.pdf.
Sema tek kaynak `arama.py` (video_sebebi / youtube_kimligi / belgeler_sebebi); sayfa
`build.video_kutusu_html` + `build.belgeler_html`.

VAKALAR
  S1 kabul edilen 6 adres bicimi -> dogru 11 karakterlik kimlik
  S2 reddedilen 9 deger (http, yabanci alan, alt-alan kandirmacasi, 10/12 karakter,
     javascript:, tirnak enjeksiyonu, bos, str olmayan) -> kimlik None
  S3 katalog tip kapisi: gecerli adres None; gecersiz adres ve str-olmayan deger SEBEP
  S4 duzelt.py: `video` DEGISTIRILEBILIR kumede ve _alan_tip_hatasi gecersizi REDDEDER
  P1 videolu sentetik urun sayfasi: AÇIKLAMANIN ICINDE (.desc) iframe.yt-cerceve,
     src youtube-nocookie.com/embed/<kimlik>, loading=lazy, allowfullscreen; youtube.com/watch
     baglantisi, i.ytimg kucuk resmi ve tikla-script YOK
  P2 videosuz + belgesiz urun sayfasi: oynatici YOK, buton YOK (bos kutu basilmaz)
  P3 gecersiz video alanli urun: render FAIL-LOUD (SystemExit), sessiz atlama YOK
  P4 enjeksiyon: adres yerine `"><script>` tasiyan deger sayfaya GIRMEZ (P3 ile reddedilir)
  B1 belgeler semasi: gecerli liste None; 12 gecersiz bicim SEBEP; tip kapisi + duzelt ayni
  B2 belgeli sayfa: .desc icinde .belge-satir, href tam url, target=_blank, metin "<ad> (PDF)"
  B4 gecersiz belgeler: render FAIL-LOUD (SystemExit)
MUTANTLAR (izole modul kopyasi; OLMELI = ilgili vaka KIRMIZI)
  M1 kimlik regex'i 10-12 karaktere gevsetilir -> S2 KIRMIZI
  M2 build'de video oynaticisi aciklamaya eklenmez -> P1 KIRMIZI
  M3 oynatici youtube.com/embed'e (cerezli) cevrilir -> P1 KIRMIZI
  M4 build gecersiz videoyu sessizce atlar -> P3 KIRMIZI
  M5 belge url kalibi her alana gevsetilir -> B1 KIRMIZI
  M6 build'de belge butonlari aciklamaya eklenmez -> B2 KIRMIZI
  M7 build gecersiz belgeleri sessizce atlar -> B4 KIRMIZI
REEL (20 Ara 2026, Okan: "reelsleri video olarak urun sayfasinda goster")
  `reel` = {"mp4","poster"} -> YouTube oynaticisinin altinda, belgelerin ustunde dikey 9:16
           <video> (controls muted playsinline preload=none poster); yukleyici
           tools/r2-video-yukle.py (gorsel yukleyicisi mp4'u BILEREK reddeder).
  R1 reel semasi: gecerli nesne None; 12 gecersiz bicim SEBEP; tip kapisi + duzelt ayni
  R2 reelli sayfa: .desc icinde oynatici, ses kapali, autoplay YOK, preload=none, poster,
     src tam url, sira YouTube < reel < belgeler; reelsiz sayfada oynatici YOK
  R3 gecersiz reel: render FAIL-LOUD (SystemExit)
  V1 yukleyici: mp4 (isom) + jpg poster kabul; avif/mov/jpeg-govde/kisa/20MB+/yanlis
     klasor/buyuk harf RED; var olan anahtar EZILMEZ ve PUT cagrilmaz
  M8 reel mp4 kalibi her alana gevsetilir -> R1 · M9 oynatici eklenmez -> R2
  M10 preload=auto (sayfa hizi) -> R2 · M11 gecersiz reel sessizce atlanir -> R3
  M12 yukleyicide marka kontrolu kalkar (ftyp tek basina) -> V1

KOSUM: python3 tools/urun-video-test.py   (rc 0 yalniz tum vakalar + tum mutantlar)
"""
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

BELGE_URL = "https://media.pruvo3d.com/belgeler/sentetik-montaj.pdf"
BELGE_OK = [{"ad": "Montaj kılavuzu", "url": BELGE_URL}]
BELGE_RED = [
    "tek-dizge",
    [],
    [{"ad": "K%d" % i, "url": BELGE_URL} for i in range(6)],
    [{"ad": "Kilavuz", "url": BELGE_URL, "ek": 1}],
    [{"ad": "Kilavuz"}],
    [{"ad": "Kilavuz", "url": "https://kotu.example/belgeler/x.pdf"}],
    [{"ad": "Kilavuz", "url": "http://media.pruvo3d.com/belgeler/x.pdf"}],
    [{"ad": "Kilavuz", "url": "https://media.pruvo3d.com/belgeler/alt/x.pdf"}],
    [{"ad": "Kilavuz", "url": "https://media.pruvo3d.com/belgeler/x.pdf?y=1"}],
    [{"ad": "Kilavuz", "url": "https://media.pruvo3d.com/urunler/x.jpg"}],
    [{"ad": "<b>K</b>", "url": BELGE_URL}],
    [{"ad": "", "url": BELGE_URL}],
]


# Yukleyici mutanti (M12) eksenler() icinde yuklenen r2-video-yukle kopyasina uygulanir.
_VIDEO_MUTANT = [None]

REEL_OK = {"mp4": "https://media.pruvo3d.com/videolar/sentetik-reel.mp4",
           "poster": "https://media.pruvo3d.com/videolar/sentetik-reel.jpg"}
REEL_RED = [
    "https://media.pruvo3d.com/videolar/sentetik-reel.mp4",
    {"mp4": REEL_OK["mp4"]},
    dict(REEL_OK, ek=1),
    {"mp4": "https://kotu.example/videolar/x.mp4", "poster": REEL_OK["poster"]},
    {"mp4": "http://media.pruvo3d.com/videolar/x.mp4", "poster": REEL_OK["poster"]},
    {"mp4": "https://media.pruvo3d.com/videolar/alt/x.mp4", "poster": REEL_OK["poster"]},
    {"mp4": "https://media.pruvo3d.com/videolar/x.mp4?y=1", "poster": REEL_OK["poster"]},
    {"mp4": "https://media.pruvo3d.com/urunler/x.mp4", "poster": REEL_OK["poster"]},
    {"mp4": REEL_OK["mp4"], "poster": "https://media.pruvo3d.com/videolar/x.png"},
    {"mp4": REEL_OK["mp4"], "poster": "https://kotu.example/videolar/x.jpg"},
    {"mp4": 'https://media.pruvo3d.com/videolar/x".mp4', "poster": REEL_OK["poster"]},
    {"mp4": REEL_OK["mp4"], "poster": None},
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


def _fail_loud(build, **ek):
    try:
        sayfa = build.render_product(_urun(**ek), [_urun(**ek)])
        return ["gecersiz deger SESSIZCE gecti"
                + (" + enjeksiyon sayfada" if "<script>alert(1)" in sayfa else "")]
    except SystemExit:
        return []
    except BaseException as h:  # noqa: BLE001
        return ["beklenmeyen hata %r" % (h,)]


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
        m = re.search(r'<iframe class="yt-cerceve"[^>]*>', desc)
        if not m:
            p1.append("oynatici aciklamada YOK")
        else:
            ifr = m.group(0)
            for parca, ad in (
                    ('src="https://www.youtube-nocookie.com/embed/%s?' % KIMLIK, "nocookie src"),
                    ('loading="lazy"', "lazy"),
                    ("allowfullscreen", "tam ekran")):
                if parca not in ifr:
                    p1.append(ad + " YOK")
        if 'class="yt-sarmal"' not in desc:
            p1.append("16:9 sarmal YOK")
        if "www.youtube.com/embed" in sayfa:
            p1.append("cerezli embed VAR")
        for parca, ad in (("youtube.com/watch", "YouTube'a atan baglanti"),
                          ("i.ytimg.com", "kucuk resim vitrini"),
                          ("a.yt-kutu", "tikla-script")):
            if parca in sayfa:
                p1.append(ad + " VAR")
    except BaseException as h:  # noqa: BLE001
        p1.append("render hatasi %r" % (h,))
    k["P1"] = p1

    p2 = []
    try:
        sayfa = build.render_product(_urun(), [_urun()])
        if "yt-sarmal" in _desc(sayfa) or "youtube-nocookie" in sayfa:
            p2.append("videosuz sayfada oynatici VAR")
        if "belge-satir" in _desc(sayfa):
            p2.append("belgesiz sayfada buton VAR")
    except BaseException as h:  # noqa: BLE001
        p2.append("render hatasi %r" % (h,))
    k["P2"] = p2

    k["P3"] = _fail_loud(build, video=RED[1])
    k["P4"] = _fail_loud(build, video='"><script>alert(1)</script>')

    b1 = []
    if arama.belgeler_sebebi(BELGE_OK) is not None:
        b1.append("gecerli belgeler reddedildi: %s" % arama.belgeler_sebebi(BELGE_OK))
    for i, d in enumerate(BELGE_RED):
        if arama.belgeler_sebebi(d) is None:
            b1.append("gecersiz #%d kabul edildi" % i)
    if arama.katalog_alan_tip_sebebi("belgeler", BELGE_OK) is not None:
        b1.append("tip kapisi gecerliyi reddetti")
    if arama.katalog_alan_tip_sebebi("belgeler", BELGE_RED[5]) is None:
        b1.append("tip kapisi yabanci alani kabul etti")
    if "belgeler" not in duzelt.DEGISTIRILEBILIR:
        b1.append("belgeler DEGISTIRILEBILIR degil")
    if duzelt._alan_tip_hatasi("belgeler", BELGE_RED[5]) is None:
        b1.append("duzelt gecersizi kabul etti")
    if duzelt._alan_tip_hatasi("belgeler", BELGE_OK) is not None:
        b1.append("duzelt gecerliyi reddetti")
    k["B1"] = b1

    b2 = []
    try:
        sayfa = build.render_product(_urun(video=KABUL[0], belgeler=BELGE_OK),
                                     [_urun(video=KABUL[0], belgeler=BELGE_OK)])
        desc = _desc(sayfa)
        m = re.search(r'<div class="belge-satir">(.*?)</div>', desc, re.S)
        if not m:
            b2.append("belge satiri aciklamada YOK")
        else:
            satir = m.group(1)
            for parca, ad in (('href="%s"' % BELGE_URL, "href"),
                              ('target="_blank"', "yeni sekme"),
                              ("Montaj kılavuzu (PDF)</a>", "buton metni")):
                if parca not in satir:
                    b2.append(ad + " YOK")
            if desc.find("yt-sarmal") > desc.find("belge-satir"):
                b2.append("buton videonun USTUNDE")
    except BaseException as h:  # noqa: BLE001
        b2.append("render hatasi %r" % (h,))
    k["B2"] = b2
    k["B4"] = _fail_loud(build, belgeler=BELGE_RED[5])

    r1 = []
    if arama.reel_sebebi(REEL_OK) is not None:
        r1.append("gecerli reel reddedildi: %s" % arama.reel_sebebi(REEL_OK))
    for i, d in enumerate(REEL_RED):
        if arama.reel_sebebi(d) is None:
            r1.append("gecersiz #%d kabul edildi" % i)
    if arama.katalog_alan_tip_sebebi("reel", REEL_OK) is not None:
        r1.append("tip kapisi gecerliyi reddetti")
    if arama.katalog_alan_tip_sebebi("reel", REEL_RED[3]) is None:
        r1.append("tip kapisi yabanci alani kabul etti")
    if "reel" not in duzelt.DEGISTIRILEBILIR:
        r1.append("reel DEGISTIRILEBILIR degil")
    if duzelt._alan_tip_hatasi("reel", REEL_RED[3]) is None:
        r1.append("duzelt gecersizi kabul etti")
    if duzelt._alan_tip_hatasi("reel", REEL_OK) is not None:
        r1.append("duzelt gecerliyi reddetti")
    k["R1"] = r1

    r2 = []
    try:
        ek = dict(video=KABUL[0], reel=REEL_OK, belgeler=BELGE_OK)
        sayfa = build.render_product(_urun(**ek), [_urun(**ek)])
        desc = _desc(sayfa)
        m = re.search(r'<div class="reel-sarmal"><video class="reel-oynatici"([^>]*)>'
                      r'<source src="([^"]*)" type="video/mp4"></video></div>', desc)
        if not m:
            r2.append("reel oynaticisi aciklamada YOK")
        else:
            oz = m.group(1)
            for parca, ad in ((" controls", "controls"), (" muted", "ses kapali"),
                              (" playsinline", "playsinline"), ('preload="none"', "preload none"),
                              ('poster="%s"' % REEL_OK["poster"], "poster"),
                              ('width="1080" height="1920"', "boyut")):
                if parca not in oz:
                    r2.append(ad + " YOK")
            if "autoplay" in oz:
                r2.append("autoplay VAR")
            if m.group(2) != REEL_OK["mp4"]:
                r2.append("src yanlis %r" % m.group(2))
            if not desc.find("yt-sarmal") < desc.find("reel-sarmal") < desc.find("belge-satir"):
                r2.append("sira yanlis (YouTube < reel < belgeler olmali)")
    except BaseException as h:  # noqa: BLE001
        r2.append("render hatasi %r" % (h,))
    try:
        if "reel-sarmal" in _desc(build.render_product(_urun(), [_urun()])):
            r2.append("reelsiz sayfada oynatici VAR")
    except BaseException as h:  # noqa: BLE001
        r2.append("render hatasi (reelsiz) %r" % (h,))
    k["R2"] = r2
    k["R3"] = _fail_loud(build, reel=REEL_RED[3])

    v = []
    vy = _yukle("r2_video_yukle_test", os.path.join(TOOLS, "r2-video-yukle.py"),
                _VIDEO_MUTANT[0])
    if vy is None:
        v.append("yukleyici mutant capasi tutmadi")
        k["V1"] = v
        return k
    mp4 = b"\x00\x00\x00\x20ftypisom" + b"\x00" * 2048
    jpg = b"\xff\xd8\xff\xe0" + b"\x00" * 2048
    kabul = (("videolar/ornek-reel.mp4", mp4, "video/mp4"),
             ("videolar/ornek-reel.jpg", jpg, "image/jpeg"))
    for key, data, tip in kabul:
        try:
            if vy.on_dogrula(data, key) != tip:
                v.append("%s yanlis tip" % key)
        except BaseException as h:  # noqa: BLE001
            v.append("%s reddedildi %r" % (key, h))
    red = (("videolar/ornek.mp4", b"\x00\x00\x00\x20ftypavif" + b"\x00" * 2048),
           ("videolar/ornek.mp4", b"\x00\x00\x00\x20ftypqt  " + b"\x00" * 2048),
           ("videolar/ornek.mp4", jpg),
           ("videolar/ornek.mp4", b"\x00\x00\x00\x20ftypisom"),
           ("videolar/ornek.mp4", b"\x00\x00\x00\x20ftypisom" + b"\x00" * (21 * 1024 * 1024)),
           ("videolar/ornek.jpg", mp4),
           ("urunler/ornek.mp4", mp4),
           ("videolar/alt/ornek.mp4", mp4),
           ("videolar/Ornek.mp4", mp4))
    for i, (key, data) in enumerate(red):
        try:
            vy.on_dogrula(data, key)
            v.append("red #%d (%s) KABUL edildi" % (i, key))
        except vy.VideoReddi:
            pass
        except BaseException as h:  # noqa: BLE001
            v.append("red #%d beklenmeyen %r" % (i, h))
    yazilan = []

    class _S3:
        def put_object(self, **kw):
            yazilan.append(kw["Key"])
    try:
        vy.dogrula_ve_yukle(_S3(), "kova", "videolar/var-olan.mp4", mp4, lambda k: True)
        v.append("var olan anahtar EZILDI")
    except vy._r2u.EzmeReddi:
        pass
    if yazilan:
        v.append("ezme reddinde PUT cagrildi")
    k["V1"] = v
    return k


def main():
    arama_yol = os.path.join(TOOLS, "arama.py")
    build_yol = os.path.join(TOOLS, "build.py")
    duzelt_yol = os.path.join(TOOLS, "duzelt.py")
    import arama  # noqa: E402
    import build  # noqa: E402
    duzelt = _yukle("duzelt_video_test", duzelt_yol)

    if len(sys.argv) == 3 and sys.argv[1] == "--onizleme":
        # Gorsel kontrol icin videolu+belgeli sentetik sayfayi yazar (yazma YALNIZ bu bayrakla).
        with open(sys.argv[2], "w", encoding="utf-8") as f:
            f.write(build.render_product(_urun(video=KABUL[0], belgeler=BELGE_OK),
                                         [_urun(video=KABUL[0], belgeler=BELGE_OK)]))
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
        ("M3", "build", ("src=\"https://www.youtube-nocookie.com/embed/%(k)s'",
                         "src=\"https://www.youtube.com/embed/%(k)s'"), "P1"),
        ("M4", "build", ('            raise SystemExit("HATA: %s urununde gecersiz video alani',
                         '            return ""\n            raise SystemExit("HATA: %s urununde '
                         'gecersiz video alani'), "P3"),
        ("M5", "arama", ('    r"^https://media\\.pruvo3d\\.com/belgeler/',
                         '    r"^https://[^/]+/(?:[^/]+/)*'), "B1"),
        ("M6", "build", ("        aciklama_html += belgeler_html(",
                         "        _ = belgeler_html("), "B2"),
        ("M7", "build", ('            raise SystemExit("HATA: %s urununde gecersiz belgeler alani',
                         '            return ""\n            raise SystemExit("HATA: %s urununde '
                         'gecersiz belgeler alani'), "B4"),
        ("M8", "arama", ('    r"^https://media\\.pruvo3d\\.com/videolar/[a-z0-9][a-z0-9-]{0,150}\\.mp4$")',
                         '    r"^https://[^?]+\\.mp4")'), "R1"),
        ("M9", "build", ("        aciklama_html += reel_kutusu_html(",
                         "        _ = reel_kutusu_html("), "R2"),
        ("M10", "build", ("'preload=\"none\" width=\"1080\"", "'preload=\"auto\" width=\"1080\""),
         "R2"),
        ("M11", "build", ('            raise SystemExit("HATA: %s urununde gecersiz reel alani',
                          '            return ""\n            raise SystemExit("HATA: %s urununde '
                          'gecersiz reel alani'), "R3"),
        ("M12", "video", ('return len(data) >= 12 and data[4:8] == b"ftyp" and data[8:12] in '
                          'MP4_MARKALARI', 'return len(data) >= 12 and data[4:8] == b"ftyp"'),
         "V1"),
    )
    olen = 0
    for ad, hangi, degistir, vaka in mutantlar:
        _VIDEO_MUTANT[0] = degistir if hangi == "video" else None
        if hangi == "video":
            m_arama = _yukle("arama", arama_yol)
            m_build = _yukle("build", build_yol)
        elif hangi == "arama":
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
    _VIDEO_MUTANT[0] = None
    # gercek modulleri geri yukle (ayni surecte baska kullanim icin)
    _yukle("arama", arama_yol)

    print("URUN-VIDEO VAKA=%d/%d MUTANT=%d/%d" % (gecen, len(temel), olen, len(mutantlar)))
    return 0 if gecen == len(temel) and olen == len(mutantlar) else 1


if __name__ == "__main__":
    sys.exit(main())
