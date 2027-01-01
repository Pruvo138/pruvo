# -*- coding: utf-8 -*-
"""Arama metni uretimi — index.html'deki norm() + haystack()'in BIREBIR karsiligi.

Neden ayri dosya: ayni mantik uc yerde lazim (d1-sync.py yazarken, parite testi
dogrularken, Worker /ara sorgularken). Tek kaynak olmazsa uc kopya sessizce
birbirinden ayrilir ve arama sonuclari site ile D1 arasinda ayrisir.

DIKKAT — Turkce buyuk/kucuk harf tuzagi:
  JS  "İ".toLocaleLowerCase("tr") -> "i"
  PY  "İ".lower()                 -> "i" + U+0307 (birlesik nokta) — FARKLI!
  JS  "I".toLocaleLowerCase("tr") -> "ı" (sonra norm onu "i" yapar)
  PY  "I".lower()                 -> "i"
Bu yuzden lower()'dan ONCE I/İ elle cevrilir. Dogrulugu varsayima birakilmadi:
tools/parite-test.js (referansi index.html'in GERCEK kodu olan test) bu ciktiyla
uretilmis D1 indeksini sitenin sonucuyla karsilastirir — burada bir harf kaysa
test kirmizi yanar.
"""

import copy
import hashlib
import json
import os
import re
import unicodedata

_INDEX_YOLU = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "index.html")


ARAC_ES_ANLAMLI = None
ARAC_ES_ANLAMLI_SINIR = None
_ARAC_ES_ANLAMLI_TAM_JETON = None
# None=henüz denenmedi, True=yüklendi, False=fail-closed. Bu bayrak yükleme
# arızasını görünür kılar; False olduktan sonra aynı koşumda tekrar denenmez.
_ARAC_ES_ANLAMLI_YUKLENDI = None


def _arac_es_anlamli_hazirla():
    """Kanonik araç eş anlamlılarını ilk kullanımda bir kez, fail-closed yükle."""
    global ARAC_ES_ANLAMLI, ARAC_ES_ANLAMLI_SINIR
    global _ARAC_ES_ANLAMLI_TAM_JETON, _ARAC_ES_ANLAMLI_YUKLENDI
    if _ARAC_ES_ANLAMLI_YUKLENDI is not None:
        return _ARAC_ES_ANLAMLI_YUKLENDI

    # Yeniden girişte ya da aşağıdaki herhangi bir arızada genişleme kapalı kalsın.
    _ARAC_ES_ANLAMLI_YUKLENDI = False
    try:
        with open(_INDEX_YOLU, encoding="utf-8") as f:
            kaynak = f.read()
        es = re.findall(r'^\s*var ARAC_ES_ANLAMLI = (\[[^\n]+\]);$', kaynak, re.MULTILINE)
        if len(es) != 1:
            raise RuntimeError("ARAC_ES_ANLAMLI tek kanonik literal olmali")
        deger = json.loads(es[0])
        if deger != ["oto", "otomobil", "araba", "arac"]:
            raise RuntimeError("ARAC_ES_ANLAMLI dar sinifi degisti")
        sinirlar = re.findall(
            r'^\s*var ARAC_ES_ANLAMLI_SINIR = "([^"\n]+)";$', kaynak, re.MULTILINE)
        if len(sinirlar) != 1 or not re.fullmatch(r"\[\^[a-z0-9-]+\]", sinirlar[0]):
            raise RuntimeError("ARAC_ES_ANLAMLI_SINIR turetilemez")
        araclar = tuple(deger)
        sinir = sinirlar[0]
        tam_jeton = re.compile(
            r"(^|%s)(?:%s)(?=$|%s)" % (
                sinir, "|".join(re.escape(t) for t in araclar), sinir))
    except (OSError, UnicodeError, ValueError, RuntimeError, re.error):
        return False

    ARAC_ES_ANLAMLI = araclar
    ARAC_ES_ANLAMLI_SINIR = sinir
    _ARAC_ES_ANLAMLI_TAM_JETON = tam_jeton
    _ARAC_ES_ANLAMLI_YUKLENDI = True
    return True

_HARF = str.maketrans({
    "ı": "i", "ç": "c", "ğ": "g", "ö": "o", "ş": "s", "ü": "u", "â": "a", "î": "i",
})


def norm(s):
    """index.html norm() ile birebir ayni ciktiyi verir."""
    if not s:
        return ""
    # toLocaleLowerCase("tr") taklidi: I -> ı, İ -> i (lower()'dan ONCE)
    s = s.replace("İ", "i").replace("I", "ı")
    return s.lower().translate(_HARF)


def haystack(u):
    """Urunun aranabilir metni — index.html haystack() ile birebir ayni."""
    return norm(" ".join([
        u.get("baslik") or "",
        u.get("aciklama") or "",
        " ".join(u.get("marka") or []),
        u.get("kategori") or "",
        (u.get("id") or "").replace("-", " "),
    ]))


def tokenlar(q):
    """Sorguyu index.html ile ayni sekilde parcalara ayirir + Turkce ek kirpma.

    index.html filtered(): norm(query).split().map(aramaKok) ile BIREBIR. arama_kok
    asagida (L88) tanimli; modul seviyesi ad, cagri aninda cozulur (forward-ref sorun degil).
    DIKKAT: haystack()/urun_hash() DEGISMEZ — sadece SORGU tarafi kok alir, D1 kolonu ayni.
    """
    _arac_es_anlamli_hazirla()
    return [ARAC_ES_ANLAMLI if (ARAC_ES_ANLAMLI and t in ARAC_ES_ANLAMLI) else arama_kok(t)
            for t in norm(q).split() if t]


def esles(hs, tokens):
    """Siteyle ayni: arac sinifi tam jeton, diger tokenlar alt-dize eslesir."""
    return all(bool(_ARAC_ES_ANLAMLI_TAM_JETON.search(hs))
               if isinstance(t, tuple) else t in hs for t in tokens)


# SITE /ara D1 SERBEST-METIN SOZLESMESI — TEK KAYNAK.
#
# `tokenlar()` her zaman bir LISTE dondurur. Listenin her elemani normal bir sorgu
# jetonunda DIZE, dar arac es-anlamli sinifinda ise sinifin TAMAMINI tasiyan TUPLE'dir.
# Ornek: `kapilar` -> ["kapi"], `arac` -> [("oto", "otomobil", "araba", "arac")],
# `arabalar` -> ["araba"] (uyelik kok almadan ONCE sinandigi icin tuple degildir).
#
# D1 sorgusunu olcen araclar SQL/tokenizasyon govdesini yeniden yazmaz; asagidaki iki
# fonksiyonu kosar. Boylece token tipi ya da es-anlamli dali degisirse olcum de ayni
# kanonik kaynaktan degisir. `token_sozlesmesi_dogrula()` ayrica donus sekli bozuldugunda
# iki tarafin birlikte sessizce yesil kalmasini engeller.
D1_KART_ALANLARI = (
    "u.id, u.baslik, u.kategori, u.marka, u.fiyat, u.taban_fiyat, u.gorsel,"
    " u.parametrik, substr(u.aciklama, 1, 160) AS aciklama"
)


def token_sozlesmesi_dogrula(q, tokens):
    """`tokenlar(q)` donusunun kanonik dize/tuple sozlesmesini dogrular.

    Donus tipi ya da es-anlamli yuklemesi bozulursa sessiz dar aramaya donmek yerine
    ValueError uretir. Uretim aramasinin fail-open davranisini degistirmez; bu fonksiyon
    yalniz sozlesmeyi olcen kapilar tarafindan cagrilir.
    """
    if not _arac_es_anlamli_hazirla():
        raise ValueError("arac es-anlamli kanonik kaynaktan yuklenemedi")
    if not isinstance(tokens, list):
        raise ValueError("tokenlar(q) liste dondurmeli: %r" % (type(tokens).__name__,))
    hamlar = [t for t in norm(q).split() if t]
    if len(tokens) != len(hamlar):
        raise ValueError("token adedi ayrismasi: ham=%d donen=%d" % (len(hamlar), len(tokens)))
    for ham, gercek in zip(hamlar, tokens):
        beklenen = ARAC_ES_ANLAMLI if ham in ARAC_ES_ANLAMLI else arama_kok(ham)
        if type(gercek) is not type(beklenen) or gercek != beklenen:
            raise ValueError(
                "token sozlesmesi ayrismasi: ham=%r beklenen=%r (%s) donen=%r (%s)" % (
                    ham, beklenen, type(beklenen).__name__, gercek, type(gercek).__name__))
    return True


def _arac_es_anlamli_glob(uye):
    """Padlenmis D1 hs alaninda siteyle ayni tam-jeton sinirini kurar."""
    return "*" + ARAC_ES_ANLAMLI_SINIR + uye + ARAC_ES_ANLAMLI_SINIR + "*"


def d1_site_sql_kur(tokens, limit, birlesim="cross"):
    """Site-modu D1 serbest-metin SQL'ini ve baglarini kanonik tokenlardan kurar.

    `birlesim`: `cross` canli plan civisi, `join` olay/semantik karsilastirmasi,
    `duz` ise pahali JOIN planini kosmadan ayni kosullari `urunler u` uzerinde olcer.
    Uc sekilde de kosul ve bag uretimi TEK govdedir; yalniz FROM sekli degisir.
    """
    if birlesim not in ("cross", "join", "duz"):
        raise ValueError("bilinmeyen D1 birlesim sekli: %r" % birlesim)
    _arac_es_anlamli_hazirla()
    if tokens and not _ARAC_ES_ANLAMLI_YUKLENDI:
        raise ValueError("arac es-anlamli kanonik kaynaktan yuklenemedi")

    if not tokens or birlesim == "duz":
        kaynak = "urunler u"
    elif birlesim == "cross":
        kaynak = "urunler_fts f CROSS JOIN urunler u ON u.rid = f.rowid"
    else:
        kaynak = "urunler_fts f JOIN urunler u ON u.rid = f.rowid"
    f_hs = "u.hs" if birlesim == "duz" else "f.hs"

    kosul, bag = [], []
    for t in tokens:
        if isinstance(t, tuple):
            if t != ARAC_ES_ANLAMLI:
                raise ValueError("bilinmeyen tuple token sinifi: %r" % (t,))
            kosul.append("(" + " OR ".join(f_hs + " LIKE ?" for _ in t) + ")")
            bag.extend("%" + uye + "%" for uye in t)
            kosul.append("(" + " OR ".join(
                "(' ' || u.hs || ' ') GLOB ?" for _ in t) + ")")
            bag.extend(_arac_es_anlamli_glob(uye) for uye in t)
        elif isinstance(t, str):
            kosul.append(f_hs + " LIKE ?")
            bag.append("%" + t + "%")
            if "%" in t or "_" in t:
                kosul.append("instr(u.hs, ?) > 0")
                bag.append(t)
        else:
            raise ValueError("token dize ya da tuple olmali: %r" % (t,))
    kosul.append("u.yayinda = 1")
    nere = " WHERE " + " AND ".join(kosul)
    return (("SELECT " + D1_KART_ALANLARI + " FROM " + kaynak + nere +
             " ORDER BY u.seq DESC LIMIT ?", bag + [limit]),
            ("SELECT COUNT(*) AS n FROM " + kaynak + nere, list(bag)))


# ─────────────────────────────────────────────────────────────────────────────
# MARKA SORGUSU — marka ADIYLA yapilan sorgu SERBEST METNE degil UYELIK yuklemine baglanir.
#
# OKAN HUKMU: "TUM markalarda sayfa ve arama urun adetlerinin ayni olmasi."
# OLCULEN SESSIZ HATA (4 Agu 2026, katalog 18.312 / 128 kanonik marka): `?q=<marka>` kolu
# alt-DIZE aramasi oldugu icin 79 markada sayfadan FAZLA urun gosteriyordu (6.503 kalem):
#   Havalandirma -> "Haval" (575) · Mandali/manuel -> "MAN" (3.531) · 33mm -> "3M" ·
#   iPad mini -> "Mini" · Land Rover -> "Rover" (91).
# Musteri "MAN" yazip 3.520 sonuc goruyordu; MAN marka SAYFASINDA 4 urun var. Iki yuzey de
# kendi icinde tutarli gorunur, kimse hata BILDIRMEZ = sessiz hata.
#
# 🔴 GECIS KURALI (secim (a), OLCUMLE): UYELIK ∪ BASLIKTA TAM KELIME.
#   Saf uyelik (secim (b)) farki 79 marka/6.507 kalem -> 0/0 yapar AMA baslikta markayi TAM
#   KELIME tasiyip `marka[]` uyeligi OLMAYAN 469 urunu (505 kalem) marka sorgusundan DUSURUR:
#   "Sierra 18-7713 Yamaha/Mercury Deniz Motoru Yakit Filtresi" (marka=['Sierra']),
#   "Suzuki TL1000R Telefon/GoPro Tutucu Adaptoru", "BMW uyumlu TomTom Rider Adaptoru".
#   Bunlar GERCEK uyum ve 125'inin HICBIR marka uyeligi YOK — yani saf uyelikte HICBIR marka
#   sorgusuyla bulunamaz olurlardi: "sayilar esitlendi" derken gercek eslesme kaybedilirdi.
#   Bu yuzden baslik kolu geciste ACIK kalir. Olculen kalan fark: 38 marka / 504 kalem
#   (kalem ekseninde %92,3 dusus). Veri tarafi (marka[] tamamlanmasi) ilerledikce erir.
#
# 🔴 KATLAMA GOVDESI BURADA YAZILMAZ: "bu dizge bir MARKA ADI mi" yargisi `kanon` geri
# cagrisiyla DISARIDAN gelir (tek kaynak: marka_model_build.marka_adi_kanonu -> index.html
# markaKatla portu + cip evreni). Ikinci bir katlama tablosu dogsaydi sessizce ayrisirdi
# ([[ikiz-tanim-sessiz-ayrisma]]).
#
# 🔴 ONEK KATLAMASI YOK (uyelik yukleminin AKSINE): `marka[]` alaninda "Volvo Penta" -> Volvo
# katlanir, ama METINDE "Yamaha Mercury" bir marka adi DEGILDIR — onek katlamasi burada
# calissaydi bigram "yamaha mercury" tek basina "Yamaha"ya katlanir ve "Mercury" jetonu
# YUTULURDU. `kanon` bu yuzden TAM AD eslesmesi yapar.

# Kelime siniri: harf/rakam/`+` DISI her sey ayirac. `+` KORUNUR ("Black+Decker" tek jeton
# kalsin); `À-ɏ` Latin aksanlari icindir ("Citroen" yazimi bolunmesin). Ayni sinif
# index.html MARKA SORGUSU blogunda BIREBIR yazilidir (JS `\w` ASCII-only oldugu icin
# `\w` KULLANILMAZ — kullanilsaydi iki taraf aksanli baslikta sessizce ayrisirdi).
_MARKA_KELIME_BOL = re.compile(r"[^a-z0-9+À-ɏ]+")
# Kac kelimelik marka adi taranir: "Alfa Romeo" (2), "Land Rover" (2), "Raspberry Pi" (2).
# Uc, bugunku en uzun kanonik ada gore SECILDI; buyutmek gurultuyu artirir, kucultmek
# cok kelimeli markayi TEK KELIMEYE bolerdi ("Land Rover" -> "Rover" = baska bir marque).
MARKA_BASLIK_AZAMI_KELIME = 3

# HOMONIM MARKALAR — BASLIK KOLU KAPALI (26 Eki 2026, BaBa tik 188). TEK KAYNAK index.html
# `var BASLIK_KOLU_KAPALI = [...]` satiri; Python IKINCI LISTE YAZMAZ, o satiri okur. Bu
# markalarda baslik jetonu yine TUKETILIR (uzun-once sirasi degismez), yalniz sonuca
# EKLENMEZ: uyelik yalniz marka[]/uyum'dan gelir.
_BASLIK_KOLU_KAPALI_RE = re.compile(r'^\s*var BASLIK_KOLU_KAPALI = (\[[^\n]*\]);$', re.MULTILINE)
_BASLIK_KOLU_KAPALI = None


def baslik_kolu_kapali_ayikla(index_metni):
    """index.html METNINDEN kapali listeyi ayikla -> frozenset. Bozuksa RuntimeError.

    Tek ayristirici: marka_model_build.MarkaEvreni de (kendi okudugu index.html metniyle)
    bunu cagirir — iki govde ayni literali iki ayri regex'le okumaz."""
    bul = _BASLIK_KOLU_KAPALI_RE.findall(index_metni or "")
    if len(bul) != 1:
        raise RuntimeError("index.html BASLIK_KOLU_KAPALI tek kanonik literal olmali (%d bulundu)"
                           % len(bul))
    deger = json.loads(bul[0])
    if not isinstance(deger, list) or not all(isinstance(x, str) and x for x in deger):
        raise RuntimeError("index.html BASLIK_KOLU_KAPALI bos olmayan dizge listesi olmali")
    return frozenset(deger)


def baslik_kolu_kapali():
    """Varsayilan index.html'den (bu modulun deposu) bir kez yukle. FAIL-CLOSED YUKSEK SESLE:
    okunamazsa SystemExit — sessizce bos kume donseydi Python ikizi homonim markalari
    basliktan yeniden uretir, JS ile AYRISIRDI ([[ikiz-tanim-sessiz-ayrisma]])."""
    global _BASLIK_KOLU_KAPALI
    if _BASLIK_KOLU_KAPALI is None:
        try:
            with open(_INDEX_YOLU, encoding="utf-8") as f:
                _BASLIK_KOLU_KAPALI = baslik_kolu_kapali_ayikla(f.read())
        except (OSError, UnicodeError, ValueError, RuntimeError) as e:
            raise SystemExit("HATA: BASLIK_KOLU_KAPALI okunamadi (%s): %s" % (_INDEX_YOLU, e))
    return _BASLIK_KOLU_KAPALI


def marka_sorgu_kanonu(q, kanon):
    """Sorgunun TAMAMI bir markanin adi mi? -> kanonik ad | None.

    `kanon(dizge) -> kanonik ad | None` disaridan gelir (bkz. blok basi).
    "toyota jant kapagi" -> None (karma sorgu SERBEST METIN kalir; mimar siniri).
    """
    return kanon(" ".join((q or "").split()))


def baslik_marka_uyumlari(baslik, kanon):
    """Baslikta TAM KELIME gecen kanonik markalar. EN UZUN ESLESME ONCE, sonra ilerle.

    Uzun-once SART: "Land Rover" basliginda once bigram denenir; bigram tutunca tekil
    "Rover" URETILMEZ. Olculdu (5 Agu, 18.312 urun): uzun-once kurali olmadan 80 kalem daha
    dogardi ve HEPSI "Rover" idi — yani Land Rover urunleri "Rover" sorgusuna sizardi
    (mimarin "farkli marque ayni ad" sinifi). Donen dizide SIRA baslik sirasidir,
    tekrar tekilleslir.
    """
    kel = [w for w in _MARKA_KELIME_BOL.split(norm(baslik or "")) if w]
    kapali = baslik_kolu_kapali()
    uyumlar = []
    i, n = 0, len(kel)
    while i < n:
        vuruldu = 0
        for k in range(min(MARKA_BASLIK_AZAMI_KELIME, n - i), 0, -1):
            kan = kanon(" ".join(kel[i:i + k]))
            if kan:
                if kan not in uyumlar and kan not in kapali:
                    uyumlar.append(kan)
                vuruldu = k
                break
        i += vuruldu or 1
    return uyumlar


def marka_sorgusu_esler(kanon_marka, uyeler, baslik_uyumlari):
    """GECIS KURALI — TEK GOVDE: urun, marka sorgusuna UYELIK'ten ya da BASLIKTAKI TAM
    KELIME uyumundan eslesir. Iki girdi de kendi TEK KAYNAGINDAN gelir:
      `uyeler`          = marka_model_build.marka_uyelikleri()  (sayfa/cip ile AYNI yuklem)
      `baslik_uyumlari` = baslik_marka_uyumlari()               (yukarida)
    Bilerek AYRI iki kaynak: ikisi de ayni fonksiyondan turetilseydi olcum totoloji olurdu.
    """
    return kanon_marka in (uyeler or ()) or kanon_marka in (baslik_uyumlari or ())


# ─────────────────────────────────────────────────────────────────────────────
# EGE TARAFI (FAZ 2) — bot'un urunAra()'si sitenin filtered()'indan BASKA bir arama.
# Site: kati AND + alt-dize + katalog sirasi. Ege: es anlamli gruplar + Turkce ek
# kirpma + cift yonlu onek + baslik/govde SKORU. Ikisi ayri normalizasyon kullanir
# (asagidaki nrm alfanumerik olmayani BOSLUGA cevirir, yukaridaki norm cevirmez) —
# bu yuzden ayri kolonlar; tek kolona bindirmek iki aramayi da sessizce bozardi.
#
# Kaynak: pruvo-bot/worker/src/index.js -> nrm(), aramaKok(), ARAMA_EKLER.
# (Bu ikiligi olcen Ege paritesi, bot emekli oldugu icin 6 Eki 2026'da kaldirildi.)

_NRM_HARF = str.maketrans({"ç": "c", "ğ": "g", "ı": "i", "ö": "o", "ş": "s", "ü": "u"})
_NRM_TEMIZ = re.compile(r"[^a-z0-9]+")


def nrm(s):
    """index.js nrm() ile birebir. DIKKAT: â/î burada BILEREK cevrilmez —
    JS de cevirmiyor, [^a-z0-9] onlari bosluga atiyor. Sadik taklit sart."""
    s = (s or "").replace("İ", "i").replace("I", "i").lower()
    return _NRM_TEMIZ.sub(" ", s.translate(_NRM_HARF)).strip()


def marka_kimlikleri(katalog):
    """`urunler.json`'daki `marka` dizilerinden marka/firma KIMLIGI tasima
    OLASILIGI olan degerleri turet — `Ayna`/`Sehpa` gibi bir urunun
    yaninda TEK BASINA tasinan parca-turu etiketlerini elemek, AMA tekil
    ASIL markayi (`Tekil Firma` gibi tekrarsiz) ve tekrarlanan IKINCIL
    firma adini (`Tekrarlanan Firma` gibi >=2 urunde) korumak icin.

    Kural:
      * bir deger marka/firma kimligi sayilir — ya (a) tek basina marka ise
        (`marka` dizisinde TE deger o urune ait) ya da (b) >=2 urunde gecerse;
      * geri kalan (yalnizca ikincil genel ad olarak 1 urunde gecen) elenir.

    Kullanan:
      * tools/altkategori-kapisi.py::B3  (katalog marka x altkategori jetonu)
      * tools/altkategori-sinifla-test.py::T10a  (izinli kume x katalog marka)
    """
    adet = {}
    tek_basina = set()
    for u in katalog or []:
        if not isinstance(u, dict):
            continue
        degerler = {
            m.strip().lower() for m in (u.get("marka") or [])
            if isinstance(m, str) and m.strip()
        }
        for m in degerler:
            adet[m] = adet.get(m, 0) + 1
        if len(degerler) == 1:
            tek_basina.update(degerler)
    return {m for m, n in adet.items() if n >= 2 or m in tek_basina}


# index.js ARAMA_EKLER — SIRA ONEMLI (uzundan kisaya; ilk eslesen ek kirpilir).
ARAMA_EKLER = [
    "lerimiz", "larimiz", "lerim", "larim", "lerin", "larin", "imiz", "iniz", "umuz", "unuz",
    "leri", "lari", "nin", "nun", "den", "dan", "tan", "ten", "ler", "lar", "yle", "yla",
    "si", "su", "yi", "yu", "ye", "ya", "na", "ne", "de", "da", "te", "ta",
    "in", "im", "un", "um", "i", "u", "e", "a", "m", "n",
]


def arama_kok(w):
    """index.js aramaKok() — kalan kok >= 4 harfse tek geciste ek kirpar."""
    for ek in ARAMA_EKLER:
        if len(w) - len(ek) >= 4 and w.endswith(ek):
            return w[:len(w) - len(ek)]
    return w


def koke_cevir(metin):
    """Metnin HER kelimesini kokune cevirip birlestir.

    Neden: urunAra'da "kok esitligi" (mentesem <-> mentesesi) kelime bazli bir kural.
    Kokleri onceden yazmasak, SQL'de her sorgu icin ~50 aday ek denemek gerekirdi
    (kk+ek kombinasyonlari). Kokler kolonda hazir olunca kural TEK bir tam-kelime
    aramasina iner: instr(' '||hs_x_kok||' ', ' '||kk||' ').
    """
    return " ".join(arama_kok(w) for w in metin.split(" ") if w)


def ege_baslik(u):
    """urunAra titlePost kaynagi: aramaTokenlar(u.baslik)."""
    return nrm(u.get("baslik") or "")


def ege_govde(u):
    """urunAra bodyPost kaynagi — index.js'teki dizi SIRASIYLA ayni."""
    return nrm(" ".join([
        u.get("id") or "",
        u.get("baslik") or "",
        u.get("kategori") or "",
        " ".join(u.get("marka") or []),
        u.get("aciklama") or "",
    ]))


# ─────────────────────────────────────────────────────────────────────────────
# TICARI HAL (tur / stokta) — D1'e giden KANONIK degerler.
#
# NEDEN BURADA (arama.py'de) VE NEDEN KANONIK: bu iki alan hem urun_hash'e girer hem
# D1 kolonuna yazilir. Iki yerde AYRI turetilseydi (biri ham deger, digeri normalize)
# hash "degismedi" derken kolon degisir ya da tersi olur -> satir yeniden yazilmaz ve D1
# SESSIZCE eski hali servis eder. Tek fonksiyon = tek kaynak.
#
# 🔴 FAIL-CLOSED YONU — build.py render_product ile AYNI kural:
#   `tur`: SADECE tam "fiziksel" dizesi HAZIR TICARI MAL demektir. Alan YOK ya da
#   taninmayan bir deger ("3d", "Fiziksel", "", None, 0, dizi...) -> "" = OZEL URETIM
#   (katalogun varsayilani, 15.930 baski urunu). Kural "fiziksel ISE isaretle"dir,
#   "3D ISE isaretle" DEGIL -> `tur`suz urunde regresyon 0.
#
#   `stokta`: UC DEGERLI tam sayi. Ikili (0/1) yapilsaydi "alan hic yok" ile "acikca
#   tukendi" AYNI hucreye duserdi ve iki taraflı zarar verirdi: 0'i "tukendi" okuyan uc
#   15.930 ozel-uretim urununu "STOKTA DEGIL" ilan eder (kataloğun tamami olur),
#   0'i "bilinmiyor" okuyan uc ise GERCEKTEN tukenmis fiziksel urunu satar.
#     -1 STOK_BILINMIYOR  alan YOK. Ozel uretim urunlerin normal hali (stok kavrami
#                         UYGULANMAZ; urun siparis uzerine uretilir). Fiziksel bir urunde
#                         gorulurse VERI EKSIKTIR -> uc taraf STOK VAAT ETMEZ.
#      0 STOK_YOK         alan VAR ama true DEGIL (false ya da TANINMAYAN deger).
#                         "STOKTA DEGIL" olarak sunulur.
#      1 STOK_VAR         alan tam olarak boolean true. Tek "stokta" diyebilen deger.
#   Yani "STOKTA" iddiasi YALNIZ 1'den dogar; taninmayan/eksik hicbir sey 1 uretemez
#   (Okan kurali: siparis kaybetmek yanlis vaatten iyidir).
#
# TIP TUZAGI (bilerek `is True` / `isinstance(bool)`): Python'da `True == 1` ve
# `isinstance(True, int)` -> True. `u.get("stokta") == 1` yazsaydik JSON'daki sayi 1 de
# stokta sayilirdi; asagidaki kimlik testi yalniz GERCEK boolean'i gecirir.
_TUR_FIZIKSEL = "fiziksel"
STOK_BILINMIYOR = -1
STOK_YOK = 0
STOK_VAR = 1
# Uc tarafin "STOKTA" diyebilecegi TEK deger kumesi (kabul testi bunu capa alir).
STOK_VAAT_EDILEBILIR = frozenset({STOK_VAR})


def tur_kanonik(u):
    """D1'e yazilan `tur` degeri: "fiziksel" ya da "" (ozel uretim). Fail-closed."""
    return _TUR_FIZIKSEL if u.get("tur") == _TUR_FIZIKSEL else ""


def gizli_sebebi(u):
    """Katalog SINIF KURALI (tip kontrolu degil — o KATALOG_ALAN_TIPLERI'nde):
    tur='fiziksel' (hazir ticari mal) kayit KATALOGA GIRMEZ (Okan emri 6 Eki 2026:
    "fiziksel urunleri silin"; 31 Agu "gizli dogar, katalogda durur" kurali bununla
    KALKTI — sinifin 940 uyesi arsiv/urunler-arsiv.json'a tasindi). `gizli` bayragi
    bu sinifi ARTIK aklamaz: gizli olsun olmasin fiziksel kayit RED. Kural commit
    aninda zorlanir ki hangi yazim yolu kullanilirsa kullanilsin (duzelt.py
    `--alan tur`, toplu ekleme, gelecekteki bir arac) sinif bir daha DOGMAZ — geri
    acma karari bu kuralin kendisini degistiren ACIK bir Okan karari olmak zorundadir.
    Ad (`gizli_sebebi`) cagiran kablolar icin korunur. `gizli` ALANININ kendisi de
    YASAKTIR (Okan kurali 6 Eki) — o kural `gizli_alani_sebebi`nde.
    Doner: None = temiz, metin = ihlal sebebi."""
    if tur_kanonik(u) != _TUR_FIZIKSEL:
        return None
    return ("tur='fiziksel' kayit KATALOGA GIRMEZ (Okan emri 6 Eki 2026: fiziksel "
            "urunler silindi; `gizli: true` bu sinifi aklamaz — geri acma alan "
            "degistirmekle degil KURAL degisikligiyle olur)")


GIZLI_ALAN_ADI = "gizli"


def gizli_alani_sebebi(u):
    """🔴🔴🔴 OKAN KURALI (6 Eki 2026, TUM KURALLARIN USTUNDE — aynen: "eklenen urunleri
    gizlemeyin, gizlenecek urunu eklemeyin, sil dedigim urunleri tamamen silin"):
    `gizli` alanini tasiyan HER kayit RED — degeri ne olursa olsun (true/false/dize).
    Kayit ya ACIK durur ya (Okan "sil" dediyse) TAMAMEN silinir; ucuncu hal YOK.
    Sorunlu aday (logo, olcu belirsiz, lisans celiskisi, yasak tur) EKLEME ONCESI elenir.
    Kural commit/yayin aninda zorlanir ki hangi yazim yolu kullanilirsa kullanilsin
    (duzelt.py, toplu ekleme, ham JSON) gizli kayit bir daha DOGMAZ.
    Doner: None = temiz, metin = ihlal sebebi."""
    if GIZLI_ALAN_ADI not in u:
        return None
    return ("`gizli` alani YASAK (Okan kurali 6 Eki 2026: urun GIZLENMEZ, gizlenecek "
            "urun EKLENMEZ, 'sil' denen urun TAMAMEN silinir) — alani kaldir "
            "(`duzelt.py <id> --alan-sil gizli`) ya da adayi EKLEME ONCESI ele")


def stokta_kanonik(u):
    """D1'e yazilan `stokta` degeri: -1 bilinmiyor / 0 stokta degil / 1 stokta."""
    if "stokta" not in u:
        return STOK_BILINMIYOR
    return STOK_VAR if u.get("stokta") is True else STOK_YOK


# ─────────────────────────────────────────────────────────────────────────────
# ALT KATEGORI (`altkategori`) — kategori ICINDEKI daraltma etiketi.
#
# NEDEN BURADA (tur/stokta ile AYNI gerekce): bu alan hem urun_hash'e girer hem D1
# kolonuna yazilir. Iki yerde AYRI turetilseydi hash "degismedi" derken kolon degisir
# (ya da tersi) ve D1 SESSIZCE eski degeri servis ederdi. Tek fonksiyon = tek kaynak.
#
# 🔴 IZINLI KUME DONDURULMUS BIR LISTEDIR, urunler.json'dan HER KOSUMDA YENIDEN
# HESAPLANMAZ. Hesaplansaydi kapi TAUTOLOJIYE duserdi: kataloga giren her yeni deger
# kendini otomatik "izinli" yapardi ve kapi hicbir seyi olcmezdi. Liste ASAGIDAKI
# olcumden dondu ve yalnizca bir mimar ELLE genisletir (genisletme de imza nobetinden
# gecmek ZORUNDA — bkz. altkategori_imza_sebebi).
#
# OLCUM (2026-08-01, 16.067 kayitlik katalog): `altkategori` 134 kayitta dolu, hepsi
# kategori "Marin"; 3 tekil deger; hicbir deger birden fazla kategoride gecmiyor;
# hicbiri katalogun tekil marka adlariyla carpismiyor; ucu de imza nobetinden geciyor.
#
# ⚠️ GENISLETME YOLU (kardes mimar icin): duzelt.py bu kumenin DISINDAKI her degeri
# FAIL-CLOSED reddeder — yani yeni bir altkategori once BURAYA eklenir, sonra kataloga
# yazilir. Toplu ekleme yolu (urun-ekle.py) duzelt.py'den GECMEZ: oradan giren yeni bir
# deger tools/altkategori-kapisi.py A ekseninde CI'yi KIRMIZI yakar (olculdu 1 Agu:
# "Pervaneler" tam olarak boyle geldi, 34 kayit).
#
# GENISLETME (2026-08-01, MIMAR KARARI): kume 3 -> 11 degere cikti. Ilk uc deger
# yukaridaki olcumden geldi; kalan sekizi kardes mimarin bekleyen partileri icin ELLE
# eklendi ve yazimlari mimar tarafindan kanoniklestirildi (dogru Turkce, cogul bicim).
# Bunlar HENUZ katalogda kullanilmiyor (olculdu: 134 dolu kayit, 3 tekil deger) — yani
# izinli kume katalogun ONUNDE gidiyor; bu KASITLI, cunku deger once burada olmadan
# kataloga yazilamiyor. Yeni sekiz degerin hicbiri mevcut kayitlarla carpismiyor
# (olculdu: 0) ve on birinin de imza nobetinden gectigi tek tek dogrulandi.
#
# GENISLETME (2026-08-01, MIMAR KARARI, ikinci tur): kume 11 -> 12; "Elektrik" eklendi.
# SEBEP olculdu: kardes mimarin altkategori backfill'i 636 kayit yazdi ama 30 urun
# KARSILIKSIZ kaldi (atesleme bobini, mars motoru/solenoid, distributor rotoru/kapagi,
# kontak anahtari, role, sensor, silecek motoru) — kumede elektrik grubu YOKTU. Eksik
# olan izinli DEGERDI, kapi degil: ayni deger `--toplu` ile denendiginde duzelt.py
# rc=RC_ALTKATEGORI ile REDDETMIS ve urunler.json BYTE-ESIT kalmisti (fail-closed
# dogru calisiyor). Deger olculdu: imza nobeti temiz (sebep None), katalogun 1.678
# tekil marka adiyla carpisma 0. Katalogta HENUZ kullanilmiyor — deger once burada
# olmadan kataloga yazilamadigi icin bu KASITLI (yukaridaki desen).
#
# GENISLETME (2026-08-02, MIMAR KARARI, ucuncu tur): kume 12 -> 60; 1 kategori -> 6.
# SEBEP olculdu: alt kategori tanimli TEK kategori `Marin`di ve katalogun %94'unde alan
# BOSTU — kategori sayfalari yiginla urunle aciliyor, daraltma yuzeyi YOKTU.
#
# EKSEN (K1, mimar karari): grup adi YER / SISTEM / KULLANIM ALANI adlandirir, SEKIL
# DEGIL. OLCULDU (12.481 Otomobil urunu): sekil ekseni (`Kapaklar`, `Klipsler`,
# `Tutucular`) 60 grup uretiyor, urunlerin %88,99'u BIRDEN FAZLA gruba dusuyor, en buyuk
# grup katalogun %37,37'si — yigilmayi cozmuyor, adini degistiriyor. Yer/sistem ekseni:
# 16 grup, cakisma %24,89, en buyuk grup %13,80. Bu yuzden `Kapaklar ve Tapalar` (Marin,
# 240 ham eslesme), `Kablo ve Klipsler` (188), `Standlar` (Ev, 50), `Telefon Tutucuları`
# (Motosiklet, 85) gibi BICIM adlari — kac urun tasirsa tasisin — kumeye ALINMADI.
# Reddedilen adlarin tamami gerekcesiyle tools/altkategori-sinifla.py ADAYLAR tablosunda
# `SEKIL_RED`/`ELENEN` sinifiyla KAYITLIDIR (bir sonraki tur yeniden tartismasin).
#
# ESIKLER (K4): kategori >=100 urun tasimazsa alt kategori ALMAZ. Grup >=15 urun
# tasimazsa kumeye GIRMEZ (olculdu ve elendi: Elektronik `Mutfak Cihazları` 14 ->
# `Ev ve Mutfak Cihazları` icinde eritildi; Dekorasyon `Bardak Altlıkları` 10,
# `Kitap Destekleri` 5; Ev `Huniler` 11).
#
# 🔴 ESIK SAYILARI KATALOGLA BIRLIKTE KAYAR — YENIDEN OLC, KOPYALAMA (5 Eyl dersi):
# bu blok 2 Agu'da `Bisiklet` icin **31** yaziyordu ve bir sonraki tur bunu "karar boyle"
# diye okudu. Sayi BAYATTI: Thingiverse dilimleriyle Bisiklet 2 Agu'daki 31'den **2.618**
# kayda cikti (>=100 esigi COKTAN gecilmis). Yani K4 DELINMEDI, kendi sarti gerceklesti.
# 5 Eyl'de yeniden olculen kategori dagilimi (kaynak: urunler.json, 34.292 kayit):
#   ALAN: Otomobil 22.548 · Motosiklet 4.855 · Marin 2.855 · Bisiklet 2.618 ·
#         Elektronik 487 · Dekorasyon 376 · Ev 214
#   ALMAYAN (<100, KARARDIR): Oyun/Hobi 85 · Bahçe 72 · Ofis 71 · Jeneratör 40 ·
#         Tamirat 31 · Kamera 24 · Skan Art 16
# 🔴 YUKARIDAKI 5 EYL SATIRI DA BAYATLADI — AYNI DERS IKINCI KEZ: `Kamera` o gun 24
# kayitti, 21 Eyl 2026'da Nikon/Canon/Panasonic dilimleriyle **1.334** oldu ve >=100
# esigini kendi kendine gecti; asagiya KAMERA blogu eklendi. 21 Eyl olcumu (38.616
# kayit) — ALAN: Otomobil 22.548+ · Motosiklet · Marin · Bisiklet · Kamera 1.334 ·
# Elektronik · Dekorasyon · Ev · ALMAYAN (<100): Oyun/Hobi 85 · Bahçe 73 · Ofis 71 ·
# Jeneratör 41 · Tamirat 35 · Skan Art 16. Esik alti liste tools/altkategori-sinifla-
# test.py'de KATALOGTAN olculur (elle yazilmaz), bu satirlar yalniz INSAN NOTUDUR.
# Bu satirlari guncellemeden esige dayanip hukum verme; sayi olcumden gelir, yorumdan degil.
#
# 🔴 MARIN'IN MEVCUT 12 DEGERI BAYT OLARAK KORUNDU (K3): 935 kayit onlari kullaniyor,
# ad degistirmek/silmek veriyi bozar ve kapiyi kirar. Uzerine 5 yeni deger EKLENDI.
# Kume ile tools/altkategori-sinifla.py'nin grup tablosu IKIZDIR ve ayrisirsa
# tools/altkategori-sinifla-test.py KIRMIZI yanar (S ekseni) — kume BURADA tek kaynaktir,
# siniflandirici onun ONUNE GECEMEZ (fail-closed: kume disi ad "" olur).
ALTKATEGORI_IZINLI = {
    "Marin": (
        "Boya - Bakım",
        "Bujiler",
        "Dümen ve Kumanda",
        "Elektrik",
        "Filtreler",
        "Motor Parçaları",
        "Motor Yağları",
        "Pervaneler",
        "Sintine ve Ekipmanları",
        "Soğutma",
        "Tutyalar ve Anotlar",
        "Yakıt Sistemi",
        # ── 2 Agu eki (yukaridaki 12 MIRAS deger AYNEN durur) ──
        "Bağlama Ekipmanları",
        "Güverte ve Donanım",
        "Kano ve Kayak",
        "Montaj Ekipmanları",
        "Olta Ekipmanları",
    ),
    "Otomobil": (
        "Aydınlatma",
        "Ayna ve Silecek",
        "Bagaj ve Taşıma",
        # ── 2 Agu (2. tur) eki: TIP ekseni — bkz. altkategori-sinifla.py K5 ──
        "Bardaklık",
        "Dış Aksam",
        "Kapı ve Cam",
        "Klima ve Havalandırma",
        "Koltuk ve Kemer",
        "Konsol ve Torpido",
        # `Montaj ve Bağlantı` -> ADI DEGISTI (K6): "baglanti" tarafina tabloda tek terim
        # dusmuyordu; olculen icerik montaj/kapak/tutucu/klips/tapa/braket.
        "Montaj Parçaları ve Klipsler",
        "Motor Bölümü",
        # `Multimedya ve Elektronik` -> IKIYE BOLUNDU (K7): iki ayri merkez olculdu.
        "Ses ve Multimedya",
        "Sürüş Kumandaları",
        "Tavan ve Güneşlik",
        "Tekerlek ve Jant",
        "Telefon ve Şarj",
        "Yakıt ve Egzoz",
        "İç Aksam",
    ),
    "Motosiklet": (
        "Aydınlatma",
        "Depo ve Yakıt",
        "Elektrik",
        "Fren ve Süspansiyon",
        "Gidon ve Kumandalar",
        "Grenaj ve Kaporta",
        "Gösterge ve Kokpit",
        # Otomobil ile AYNI ad (ortak etiket ilkesi): rename + bolme burada da uygulandi.
        "Montaj Parçaları ve Klipsler",
        "Motor Bölümü",
        "Sele ve Sehpa",
        "Ses ve Multimedya",
        "Tekerlek ve Aktarma",
        "Telefon ve Şarj",
        "Çanta ve Bagaj",
    ),
    # ── BISIKLET (5 Eyl eki, Okan emri: "urun gruplarina gore 10+ alt kategori") ──
    # 2.618 urun; K4'un >=100 sarti gerceklesmis durumda (yukaridaki bayatlik notu).
    # 16 grup, HEPSI >=15 urun tasiyor, kapsama %100 (3. gecis artik kovasiyla).
    # Adlar K1'e uyar: YER (`Gidon ve Kokpit`, `Sele ve Sele Borusu`) / SISTEM
    # (`Fren ve Vites`, `Zincir ve Aktarma`) / KULLANIM ALANI (`Telefon ve Navigasyon`,
    # `Kamera ve Aksiyon`, `Bakım ve Alet`). Baslik ekseninin EN BUYUK jetonu `tutucusu`
    # (933 urun) ve `klipsi` (94) BILEREK grup adi YAPILMADI — tam olarak K1'in
    # reddettigi sekil ekseni odur; o icerik ARTIK kovasina (`Montaj Parçaları ve
    # Klipsler`, Otomobil/Motosiklet ile AYNI ad) gider ve oncelikte EN SONDADIR.
    "Bisiklet": (
        "Aydınlatma",
        "Bakım ve Alet",
        "Elektrikli Bisiklet",
        "Fren ve Vites",
        "Gidon ve Kokpit",
        "Kamera ve Aksiyon",
        "Kilit ve Güvenlik",
        "Matara ve Kafes",
        "Montaj Parçaları ve Klipsler",
        "Park ve Duvar Askısı",
        "Sele ve Sele Borusu",
        "Tekerlek ve Lastik",
        "Telefon ve Navigasyon",
        "Zincir ve Aktarma",
        "Çamurluk ve Bagaj",
        "Çocuk ve Römork",
    ),
    "Dekorasyon": (
        "Bitki ve Saksı",
        "Dekoratif Objeler",
        "Duvar ve Raf",
        "Heykel ve Figür",
        "Mum ve Aydınlatma",
        "Servis ve Sunum",
        "Vazo ve Çiçeklik",
    ),
    "Ev": (
        "Banyo",
        "Duvar ve Askı",
        "Mutfak",
        "Saklama ve Düzen",
    ),
    "Elektronik": (
        "Cihaz Parçaları",
        "Ev ve Mutfak Cihazları",
        "Ses ve Müzik",
    ),
    # ── KAMERA (21 Eyl eki, Okan emri: "kamera kategorisini alt kategori ve markalara
    # bolerek ana sayfaya al") ────────────────────────────────────────────────────────
    # OLCULDU (21 Eyl, urunler.json 38.616 kayit): Kamera 1.334 urun — K4'un >=100 sarti
    # COKTAN gerceklesti (5 Eyl notu "Kamera 24" diyordu ve BAYATLADI; Nikon/Canon/
    # Panasonic dilimleriyle kategori 55 KAT buyudu). Alani DOLU kayit 0'di: kategori
    # sayfasi 1.334 urunle aciliyor, daraltma yuzeyi YOKTU. Ana sayfa panelinde de
    # KAMERA en zayif paneldi (cip=3; marka 3 + grup 0) — eksik olan GRUP EKSENIYDI.
    #
    # 11 grup adi OKAN tarafindan secildi ve onaylandi; adlar BAYT OLARAK korunur.
    # Hepsi imza nobetinden GECIYOR (11/11 sebep None), en uzunu 19 karakter / 3 kelime,
    # katalogun 3.337 tekil marka-model adiyla carpisma 0, baska kategoride ayni ad 0.
    #
    # EKSEN (K1): adlar YER (`Gövde ve Kafes`), SISTEM (`Lens Adaptörleri`,
    # `Flaş ve Işık`, `Pil ve Şarj`) ya da KULLANIM ALANI (`Teleskop ve Astro`,
    # `Araç Kamera Montajı`, `Kayış ve Taşıma`) adlandirir. `Montaj ve Tripod` ARTIK
    # kovasidir (oncelikte EN SONDA) ve K6 geregi tasidigi icerigi DURUSTCE adlandirir.
    #
    # 🔴 ESIK ALTI TEK GRUP — `Araç Kamera Montajı` 1. geciste 5 urun tasiyor (<15).
    # Kumeye YINE DE alindi: ad kumesi OKAN KARARIDIR (11/11), ve K4'un grup esigi
    # kapi kurali DEGIL mimar kararidir (tools/altkategori-sinifla-test.py T4c bunu
    # RAPORLAR, kirmizi YAKMAZ). Sayi OLCULDU ve KAYITLI ki bir sonraki tur "bu grup
    # neden bu kadar kucuk" diye yeniden olcmesin: katalogda araca ozel kamera braketi
    # (Mitsubishi/Mercedes geri gorus kamerasi) FIILEN bu kadar.
    "Kamera": (
        "Araç Kamera Montajı",
        "Filtre ve Parasoley",
        "Flaş ve Işık",
        "Gövde ve Kafes",
        "Kayış ve Taşıma",
        "Lens Adaptörleri",
        "Lens Kapakları",
        "Montaj ve Tripod",
        "Pil ve Şarj",
        "Teleskop ve Astro",
        "Uzaktan Kumanda",
    ),
}

# ── IMZA NOBETI (depo PUBLIC) ────────────────────────────────────────────────
# Bu degerler bir TEDARIKCI VITRININDEN OLCULEREK turetiliyor. Deger GENEL bir Turkce
# kategori adi olmali ("astar", "yapistirici" gibi); bir satici katalogundan kopyalandigi
# belli olan etiket — marka/firma adi, alan adi, vitrin adi, urun kodu/SKU oneki —
# tedarikci iliskisini ELE VERIR ve public repoya/siteye/D1'e girmemelidir.
#
# KURAL BEYAZ LISTEDIR (kara liste DEGIL): "sunlar yasak" demek, gorulmemis bir imza
# turunu SESSIZCE gecirirdi. Yalnizca su BICIM kabul edilir; disindaki HER SEY supheli:
#   * yalnizca TURK ALFABESI harfleri + bosluk + '-' + '/'  (q/w/x DAHIL DEGIL: Turkce
#     alfabede yok, yabanci marka adlarinin en ucuz sinyali)
#   * RAKAM YOK (urun kodu / SKU / '2K' tipi satici etiketi)
#   * '.' ':' '&' '@' '_' '®' '™' '©' tirnak/parantez YOK (alan adi, ticari isaret, referans)
#   * en fazla 4 kelime, en fazla 40 karakter (vitrin nav etiketi kisadir; uzun dize
#     kopyalanmis satici basligi sinyalidir)
#   * 2+ harfli TAMAMI BUYUK jeton YOK (SKU oneki / kisaltilmis firma adi sinyali)
# Katalog MARKA listesiyle carpisma ekseni burada DEGIL kapida olculur (bu modul
# urunler.json okumaz) — tools/altkategori-kapisi.py B ekseni.
_ALTKAT_HARF = set("abcçdefgğhıijklmnoöprsştuüvyzABCÇDEFGĞHIİJKLMNOÖPRSŞTUÜVYZ")
_ALTKAT_AYIRAC = set(" -/")
ALTKATEGORI_AZAMI_UZUNLUK = 40
ALTKATEGORI_AZAMI_KELIME = 4


def altkategori_imza_sebebi(deger):
    """Deger tedarikci kimligi ele verebilecek bir IMZA tasiyor mu?

    Dondurur: sebep metni (SUPHELI) ya da None (jenerik/temiz). Fail-closed —
    taninmayan her sey supheli sayilir.
    """
    if not isinstance(deger, str):
        return "metin degil (%s)" % type(deger).__name__
    d = deger.strip()
    if not d:
        return "bos"
    if len(d) > ALTKATEGORI_AZAMI_UZUNLUK:
        return "cok uzun (%d > %d karakter) — kopyalanmis satici basligi sinyali" % (
            len(d), ALTKATEGORI_AZAMI_UZUNLUK)
    kelimeler = d.split()
    if len(kelimeler) > ALTKATEGORI_AZAMI_KELIME:
        return "cok fazla kelime (%d > %d)" % (len(kelimeler), ALTKATEGORI_AZAMI_KELIME)
    for c in d:
        if c in _ALTKAT_HARF or c in _ALTKAT_AYIRAC:
            continue
        if c.isdigit():
            return "rakam iceriyor (%r) — urun kodu/SKU sinyali" % c
        return "izinsiz karakter (%r) — alan adi/ticari isaret/yabanci harf sinyali" % c
    for k in kelimeler:
        harfli = [c for c in k if c in _ALTKAT_HARF]
        if len(harfli) >= 2 and all(c.isupper() for c in harfli):
            return "TAMAMI BUYUK jeton (%r) — SKU oneki/kisaltilmis firma adi sinyali" % k
    return None


def altkategori_metin(deger):
    """`altkategori` alaninin KANONIK metin bicimi — TEK KAYNAK.

    🔴 BU FONKSIYON ILE altkategori_sebebi ARASINDAKI SOZLESME (olculdu 2026-08-01):
    sebebi() KANONIK OLMAYAN her degeri REDDEDER (asagidaki `d != deger` dali), kanonik()
    ise kabul edilen degeri BU fonksiyondan gecirir. Yani "kataloga yazilan metin" ile
    "D1'e giden metin" ayni fonksiyondan turer ve AYRISAMAZ.

    NEDEN SART (olculen kusur): once `strip()` uyelik testinin ICINDE yapiliyordu, bu
    yuzden ' Elektrik' (bastaki bosluk) KABUL EDILIYORDU (rc=0). duzelt.py kataloga HAM
    degeri (' Elektrik') yazarken altkategori_kanonik D1'e KIRPILMIS degeri ('Elektrik')
    gonderiyordu: urunler.json ile D1 arasinda SESSIZ bir metin farki — site ile Ege ayni
    urunu farkli yazimla gorurdu, hicbir hash/senkron ekseni bunu yakalamazdi.
    """
    if not isinstance(deger, str):
        return ""
    return deger.strip()


def altkategori_sebebi(kategori, deger):
    """(kategori, altkategori) ikilisi gecerli mi? Sebep metni ya da None (gecerli).

    BOS/eksik deger GECERLIDIR: alan opsiyoneldir (katalogun ~%99'unda yok).
    """
    if deger is None:
        return None
    if not isinstance(deger, str):
        return "altkategori metin olmali, %s degil" % type(deger).__name__
    d = altkategori_metin(deger)
    # 🔴 FAIL-CLOSED, SESSIZ DUZELTME DEGIL: bosluklu deger kirpilip kabul EDILMEZ,
    # cagirana REDDEDILDIGI soylenir. Alternatifi (kataloga da kirpilmis degeri yazmak)
    # ayni ayrismayi kapatirdi ama kullanicinin YAZDIGINI sessizce degistirirdi; bu evin
    # cizgisi "sessizce duzeltme, soyle". '   ' (yalniz bosluk) da buraya duser: alani
    # bosaltmak icin '' ya da --alan-sil altkategori kullanilir.
    if d != deger:
        return ("KANONIK DEGIL: %r — bas/son bosluk tasiyor; kanonik bicim %r "
                "(alani bosaltmak icin '' ya da --alan-sil altkategori)" % (deger, d))
    if not d:
        return None
    imza = altkategori_imza_sebebi(d)
    if imza:
        return "IMZA NOBETI: %r — %s" % (d, imza)
    izinli = ALTKATEGORI_IZINLI.get(kategori)
    if not izinli:
        return ("kategori %r icin TANIMLI altkategori YOK — izinli kume: %s"
                % (kategori, ", ".join(sorted(ALTKATEGORI_IZINLI)) or "(bos)"))
    if d not in izinli:
        return ("%r kategori %r icin izinli DEGIL — izinli: %s"
                % (d, kategori, ", ".join(izinli)))
    return None


def altkategori_kanonik(u):
    """D1'e yazilan `altkategori` degeri. FAIL-CLOSED: izinli kumede olmayan /
    imza tasiyan / tipi yanlis her deger "" olur.

    Neden fail-closed (tur_kanonik deseni): .git/hooks/pre-push d1-sync'i push'tan
    ONCE kosar, CI kapisi ise push'tan SONRA. Yani bozuk/sizdiran bir deger kapi
    kirmizi yanmadan ONCE D1'e — oradan da Ege'ye ve musteriye — ulasabilirdi.
    "" yazmak urunu KAYBETTIRMEZ (urun kendi kategorisi altinda bulunur), yalnizca
    alt-filtre etiketini dusurur. Sessiz KALMAZ: tools/altkategori-kapisi.py A/B
    eksenleri ayni degeri KIRMIZI yakar.

    KABUL EDILEN deger icin BU FONKSIYON GIRDIYI AYNEN DONDURUR (altkategori_metin ile
    sebebi() ayni kanonik bicimde anlasir) -> katalog metni ile D1 metni BIREBIR AYNI.
    """
    deger = u.get("altkategori")
    if altkategori_sebebi(u.get("kategori"), deger) is not None:
        return ""
    return altkategori_metin(deger)


# ─────────────────────────────────────────────────────────────────────────────
# UYUM EKSENI (`uyum`) — urunun NEYE UYDUGU. Kategori "urun NE" der, uyum "neye takilir".
#
# NEDEN BURADA (altkategori/tur/stokta ile AYNI gerekce): bu alan ileride hem urun_hash'e
# hem D1 kolonuna girecek. Iki yerde AYRI turetilseydi hash "degismedi" derken kolon
# degisir (ya da tersi) ve D1 SESSIZCE eski degeri servis ederdi. Tek fonksiyon = tek kaynak.
#
# 🔴 BU TURDA TUKETICI YOK — bilerek: urun_hash'e KATILMADI, d1-sema/d1-sync'e kolon
# EKLENMEDI, index.html/build.py'ye DOKUNULMADI. Sozluk once main'e iner, parti SONRA
# yazilir; ters sira fail-closed reddedilir (`Elektrik` kaleminde olculdu).
#
# SEMA (tools/paket-uyum-ekseni.md §2): dizi; her oge
#   {"marka": <KAPALI kumeden, ZORUNLU>, "model": <opsiyonel>, "motor": <opsiyonel>,
#    "yil": [bas, son] ya da [], "oem": <opsiyonel>}
# Alan YOKSA / bos dizi ise kayit UYUMSUZDUR — bu GECERLIDIR, hata degil (16.874 kaydin
# tamami bugun boyle; olculdu: `uyum` dolu kayit = 0).
#
# 🔴 K2 — SUPHE DAIMA "MARKA DEGIL" YONUNE DUSER. Modeli yanlislikla marka saymak
# musteriye SAHTE MARKA SAYFASI uretir (geri alinamaz itibar zarari); markayi yanlislikla
# model saymak yalnizca o sayfayi acmaz (gorunmez, geri alinabilir).
#
# ── K3 BUDAMA (olculdu 2026-08-02, 16.874 kayit / 1.704 tekil `marka` jetonu) ─────────
# Girdi bir ONERIDIR: sinyal tabanli siniflandirma 169 marka / 806 model / 729 belirsiz
# verdi. Uc kume asagida TEK TEK yargilanarak ayrildi ve UCU BIRDEN saklanir; birlesimleri
# ONERININ TAMAMINA esittir (kapi bu aritmetigi CALISTIRARAK dogrular) — boylece budama
# karari denetlenebilir ve elenen bir jeton sessizce geri sizamaz.
#
# OLCULEN DUZELTME: mimarin "169'un icinde Focus/F-150/Fiesta/Golf/E46/Mustang gibi acik
# modeller var" beklentisi ADRESINDE DEGILDI — olculdu, o jetonlarin HICBIRI marka
# onerisinde degil (Focus/F-150/Fiesta/Golf/E46/Mustang/Corsa/Mondeo/Transit/Ranger/
# Maverick = `model`, Tacoma/Sierra = `belirsiz`). 169'daki gercek kirlilik baska tipte:
# jenerik kelimeler, standart kodlari, ikiz yazimlar ve PARCA URETICILERI.
#
# AYIRMA OLCUTU (uygulanabilir, tek cumle): jeton bir EV SAHIBI mi adlandiriyor —
# uretilen parcanin TAKILDIGI arac/tekne/motor/makine/cihaz — yoksa TAKILAN sarf/parcanin
# ureticisi mi? "Bu urun <X> ...'a takilir" anlamli ise UYUM; urunun KENDISI o markanin
# malı ise (buji, tutya, yapistirici, temizleyici, zimpara) URETICI.
UYUM_MARKA_IZINLI = frozenset({
    "Abus", "Alfa Romeo", "Anet", "Apple", "Aprilia", "Arora", "Attwood", "Audi",
    "Aukey", "BMW", "BYD", "Bafang", "Baier", "Bajaj", "Baofeng", "Beneteau", "Bentley",
    "Black and Decker", "Borbet", "Briggs & Stratton", "CFMoto", "Cadillac", "Canon",
    "Chrysler", "Citroen", "Cupra", "DJI", "Dacia", "Daewoo", "Datsun", "Dimplex",
    "Ducati", "Dürkopp Adler", "Einhell", "Fiamma", "Flashforge", "Ford", "GMC",
    "Geely", "Grunhelm", "Haval", "Honda", "Hummer", "Husqvarna", "Huter", "Hyundai",
    "IKEA", "Isuzu", "Itiwit", "Iveco", "Jabsco", "Jaguar", "Jawa", "Jeep",
    "John Deere", "KTM", "Kanuni", "Kayo", "Kazuma", "Kuba", "Kärcher", "Lalizas",
    "Lancia", "Land Rover", "Lifetime", "Line 6", "MAN", "Magic Bullet", "Mahindra",
    "Mariner", "Massey Ferguson", "Mazda", "Mercedes", "Mercury", "Miele", "Mini",
    "Minn Kota", "Mitsubishi", "Mondial", "Motoran", "Motorola", "Moulinex", "NODET",
    "Nikon", "Nissan", "OMC", "ObdEleven", "Old Town", "Opel", "Pelican", "Peugeot",
    "Philips", "Porsche", "Prusa", "Puch", "Pössl", "Quechua", "Quicksilver", "Renault",
    "Rial", "Rover", "Rule", "Ryobi", "Saab", "Saeco", "Scania", "Scarlett", "Seaflo",
    "Seat", "Segway", "Sherwood", "Shimano", "Sigma", "Skoda", "Skyteam", "Sodastream",
    "Speeduino", "SsangYong", "Stihl", "Suzuki", "TMC", "Tesla", "Thermomix", "Tofaş",
    "Tohatsu", "Toyota", "Twin Disc", "Vespa", "Vetus", "Volkswagen", "Volvo",
    "Weinsberg", "Xbox", "Xiaomi", "Yamaha", "Yunteng", "Zelmer", "Zodiac", "Zontes",
    # ── MIMAR ELIYLE EKLENEN (asagidaki UYUM_MARKA_MIMAR_EKI ile AYNI 126 jeton) ──
    # 28. tur (1 Oca 2027, TeKiN Logitech): `len(UYUM_MARKA_MIMAR_EKI)` 125 -> 126,
    # `len(UYUM_MARKA_IZINLI)` 264 -> 265, FARK 139 SABIT.
    # 27. tur (22 Ara 2026, MaCiT Ferrari): `len(UYUM_MARKA_MIMAR_EKI)` 124 -> 125,
    # `len(UYUM_MARKA_IZINLI)` 263 -> 264, FARK 139 SABIT.
    # 26. tur (9 Ara 2026, TeKiN Wacaco): baslik BAYATTI (metin 66 diyordu; 20.-25. tur
    # govdeye yazdi, bu basligi guncellemedi). `len(UYUM_MARKA_MIMAR_EKI)` ile OLCULEREK
    # duzeltildi: once 123 -> sonra 124. `len(UYUM_MARKA_IZINLI)` 262 -> 263, FARK 139 SABIT.
    # 🔴 BU SAYIYI HICBIR KAPI OLCMUYOR (olculdu 31 Agu): Raymarine ONCESINDE burada
    # "34" yaziyordu ama kumenin GERCEK boyu 41'di — 3./4./5. tur eklerinde
    # guncellenmemis, uc tur boyunca kirmizi yakmadan yasamis BAYAT bir sayi.
    # `len(UYUM_MARKA_MIMAR_EKI)` ile karsilastiran bir iddia YOK; kalem ACIK.
    # 7. tur (2 Eyl 2026, KraL-SYMMarka-2Eyl): sayi 42 -> 43 ELLE guncellendi ve o turda
    # `len(UYUM_MARKA_MIMAR_EKI)` ile OLCULEREK dogrulandi (42 -> 43, esitlik TUTTU).
    # 8. tur (4 Eyl 2026, KraL-ZeroMarka-4Eyl): sayi 43 -> 44 ELLE guncellendi ve YINE
    # `len(UYUM_MARKA_MIMAR_EKI)` ile OLCULEREK dogrulandi (43 -> 44, esitlik TUTTU).
    # Ayni turda `len(UYUM_MARKA_IZINLI)` 182 -> 183 ve FARK (izinli − eki) 139 SABIT
    # kaldi -> jeton IKI kumeye de girdi, yargilanmis bolumleme kirilmadi.
    # 9. tur (4 Eyl 2026, KraL-HarleyMarka-4Eyl): sayi 44 -> 45 ELLE guncellendi ve YINE
    # `len(UYUM_MARKA_MIMAR_EKI)` ile OLCULEREK dogrulandi (44 -> 45, esitlik TUTTU).
    # Ayni turda `len(UYUM_MARKA_IZINLI)` 183 -> 184 ve FARK (izinli − eki) 139 SABIT
    # kaldi -> jeton IKI kumeye de girdi, yargilanmis bolumleme kirilmadi.
    # 10. tur (5 Eyl 2026, KraL-Whitelist3Marka-05Eyl): UC jeton birden girdi, sayi
    # 45 -> 48 ELLE guncellendi ve YINE `len(UYUM_MARKA_MIMAR_EKI)` ile OLCULEREK
    # dogrulandi (45 -> 48, esitlik TUTTU). Ayni turda `len(UYUM_MARKA_IZINLI)`
    # 184 -> 187 ve FARK (izinli − eki) 139 SABIT kaldi -> ucu de IKI kumeye girdi.
    # 11. tur (5 Eyl 2026, KraL-WhitelistTriumph-05Eyl): sayi 48 -> 49 ELLE guncellendi
    # ve YINE `len(UYUM_MARKA_MIMAR_EKI)` ile OLCULEREK dogrulandi (48 -> 49, esitlik
    # TUTTU). Ayni turda `len(UYUM_MARKA_IZINLI)` 187 -> 188 ve FARK (izinli − eki) 139
    # SABIT kaldi -> jeton IKI kumeye de girdi, yargilanmis bolumleme kirilmadi.
    # 12. tur (19 Eyl 2026, KraL-Whitelist-HPF): IKI jeton girdi (`Hero`, `Panasonic`),
    # sayi 49 -> 51 ELLE guncellendi ve YINE `len(UYUM_MARKA_MIMAR_EKI)` ile OLCULEREK
    # dogrulandi (49 -> 51, esitlik TUTTU). Ayni turda `len(UYUM_MARKA_IZINLI)`
    # 188 -> 190 ve FARK (izinli − eki) 139 SABIT kaldi -> ikisi de IKI kumeye girdi.
    # 13. tur (21 Eyl 2026, KraL-Whitelist-Fujifilm): TEK jeton girdi (`Fujifilm`),
    # 12. turun ACIK biraktigi VERI kalemi giderildikten sonra. Basliktaki sayi BAYATTI
    # (metin 49 diyordu, kumenin GERCEK boyu 51'di — 10./11./12. tur govdede sayiyi
    # guncelledi ama BU BASLIGI unuttu, tam da yukarida uyarilan tuzak). Bu turda
    # baslik 49 -> 52 ELLE duzeltildi ve `len(UYUM_MARKA_MIMAR_EKI)` ile OLCULEREK
    # dogrulandi (51 -> 52, esitlik TUTTU). Ayni turda `len(UYUM_MARKA_IZINLI)`
    # 190 -> 191 ve FARK (izinli − eki) 139 SABIT kaldi -> jeton IKI kumeye de girdi.
    # 🔴 12. TURUN UCUNCU TALEBI BUYDU — o turda GIRMEDI, gerekce C grubunun 12. tur
    # basliginda, ADIYLA ve olcumle yazili (uyum-kapisi A1/V16 kirmizisi, VERI kalemi).
    # 14. tur (26 Eyl 2026, KraL-Whitelist-Kamera5-26Eyl): BES jeton girdi (`Pentax`,
    # `Olympus`, `Leica`, `Blackmagic`, `Insta360`), sayi 52 -> 57 ELLE guncellendi ve
    # `len(UYUM_MARKA_MIMAR_EKI)` ile OLCULEREK dogrulandi (52 -> 57, esitlik TUTTU).
    # Ayni turda `len(UYUM_MARKA_IZINLI)` 191 -> 196 ve FARK (izinli − eki) 139 SABIT
    # kaldi -> besi de IKI kumeye girdi.
    # 15. tur (22 Eki 2026, KraL halef-53, BaBa 20:5x): TEK jeton girdi (`MG`), sayi
    # 57 -> 58 ELLE guncellendi ve `len(UYUM_MARKA_MIMAR_EKI)` ile OLCULEREK dogrulandi
    # (57 -> 58, esitlik TUTTU). Ayni turda `len(UYUM_MARKA_IZINLI)` 196 -> 197 ve FARK
    # (izinli − eki) 139 SABIT kaldi -> jeton IKI kumeye de girdi.
    # 16. tur (22 Eki 2026, KraL halef-53): TEK jeton girdi (`DS`), sayi 58 -> 59 ELLE
    # guncellendi ve `len(UYUM_MARKA_MIMAR_EKI)` ile OLCULEREK dogrulandi (58 -> 59,
    # esitlik TUTTU). `len(UYUM_MARKA_IZINLI)` 197 -> 198, FARK 139 SABIT.
    # 17. tur (23 Eki 2026, KraL halef-54, BaBa 11:1x): IKI jeton girdi (`Kymco`, `RKS`),
    # sayi 59 -> 61 ELLE guncellendi ve `len(UYUM_MARKA_MIMAR_EKI)` ile OLCULEREK
    # dogrulandi (59 -> 61, esitlik TUTTU). `len(UYUM_MARKA_IZINLI)` 198 -> 200, FARK
    # 139 SABIT kaldi -> ikisi de IKI kumeye girdi, yargilanmis bolumleme kirilmadi.
    # 18. tur (25 Eki 2026, KraL halef-59, BaBa tik 126/129): DORT jeton girdi (`Voge`,
    # `Keeway`, `Benelli`, `TVS`), sayi 61 -> 65 ELLE guncellendi ve
    # `len(UYUM_MARKA_MIMAR_EKI)` ile OLCULEREK dogrulandi (61 -> 65, esitlik TUTTU).
    # `len(UYUM_MARKA_IZINLI)` 200 -> 204, FARK 139 SABIT.
    # 19. tur (25 Eki 2026, KraL halef-59, BaBa tik 143/144): TEK jeton girdi (`MV Agusta`,
    # index.html BILESIK_MARKA aynasiyla AYNI dalda), sayi 65 -> 66 ELLE guncellendi ve
    # `len(UYUM_MARKA_MIMAR_EKI)` ile OLCULEREK dogrulandi. `len(UYUM_MARKA_IZINLI)` 204 -> 205.
    # 🔴 KALEM HALA ACIK: bu bir MAKINE iddiasi degil, tek seferlik bir olcumdur —
    # bir sonraki tur yine guncellemeyi UNUTABILIR. Kalici cozum bu sayiyi `len()`ten
    # TURETMEK ya da bir kapiya iddia olarak KOYMAKTIR; ikisi de mimar hukmunu bekliyor
    # (import aninda `assert` tum evi fail-closed kilitleyebilecegi icin cip ELI SURMEDI).
    # 1. tur: paket §2'nin ornek degerleri.
    "Volvo Penta", "Yanmar",
    # 2. tur, A grubu (17) — arac / tekne / deniz motoru markasi. Heuristik bunlari
    # KACIRMISTI; kok sebep olculdu: ev sahibini "baskin tek partneri var" diye model
    # saniyor (`Vauxhall` 71 kaydin 68'inde `Opel` ile geciyor).
    "Chery", "Chevrolet", "Dodge", "Fiat", "Infiniti", "Jeanneau", "Johnson Pump",
    "Kawasaki", "Kia", "Lamborghini", "Lexus", "Maserati", "Mercruiser", "Scion",
    "Smart", "Subaru", "Vauxhall",
    # 2. tur, B grubu (11) — ev sahibi CIHAZ/EKIPMAN ureticisi (kumedeki DJI/Canon/Prusa
    # ile ayni sinif): bir GoPro aparati GoPro'ya TAKILIR. Adetlerin dusuk olmasi (1-12)
    # olcut DEGIL: sozluk "gecerli mi"yi belirler, "sayfasi acilir mi"yi degil — ikincisi
    # paket §4'teki sayfa acma esigi N'in isidir.
    "Anker", "Garmin", "GoPro", "Kenwood", "Krups", "Pioneer", "Raspberry Pi", "Remis",
    "Rode", "Samsung", "Sony",
    # 3. tur, C grubu (4) — mimar karari 5 Agu 2026. Ayni B grubu sinifi: hepsi bir EV
    # SAHIBI cihaz/ekipman ureticisi, parca ONLARA takilir. Katalogdaki agirlik OLCULDU
    # (18.362 urun; `marka` dizisinde TAM yazimla gecen urun / `uyum[].model` alaninda
    # gecen urun) ve her ad TEK TEK gerekcelendirildi — gerekcesiz giris YOK:
    #   `TomTom`  (marka[] 2 · uyum[].model 2 · baslikta 7) GPS/navigasyon cihazi; aparat
    #             TomTom cihazina TAKILIR (sinif: Garmin ile BIREBIR ayni, o zaten kumede).
    #   `Huawei`  (marka[] 1 · uyum[].model 1 · baslikta 2) telefon/tablet ureticisi; kilif
    #             ve tutucu Huawei cihazina TAKILIR (sinif: Apple/Samsung/Xiaomi ile ayni).
    #   `Stanley` (marka[] 2 · uyum[].model 2 · baslikta 3) el aleti/depolama ureticisi;
    #             adaptor Stanley kutusuna/aletine TAKILIR (sinif: Black and Decker,
    #             Einhell, Ryobi, Husqvarna ile ayni — dordu de zaten kumede).
    #   `Webasto` (marka[] 2 · uyum[].model 2 · baslikta 3) park isiticisi/klima ureticisi;
    #             kumanda-braketi ve kanal parcasi Webasto cihazina TAKILIR (sinif: Dimplex,
    #             Truma-benzeri karavan ekipmani; Remis/Fiamma ile ayni raf).
    # 🔴 KUME KAPALI KALIR: dordu de yalnizca BU kumeye ve UYUM_MARKA_MIMAR_EKI'ne girer,
    # yargilanmis bolumleme (izinli−eki / uretici−eki / elenen) DEGISMEZ -> S2 aritmetigi
    # (UYUM_MARKA_ONERI_SAYISI=169) ve UYUM_MARKA_YARGI_IMZA AYNEN korunur. Dordu de bugun
    # UYUM_MARKA_ELENEN'de DEGIL (olculdu) — yani elenmis bir jeton geri SIZMIYOR.
    "Huawei", "Stanley", "TomTom", "Webasto",
    # 4. tur, C grubu (1) — mimar karari 25 Agu 2026. `Lowrance` marin GPS / balik bulucu /
    #   sonar cihazi ureticisidir; uretilen parca (ekran braketi, montaj aparati) Lowrance
    #   cihazina TAKILIR. Sinif: `Garmin` ve `TomTom` ile BIREBIR ayni ev-sahibi cihaz
    #   ureticisi (ikisi de zaten kumede). Olculen katalog agirligi (30.286 urun):
    #     marka[] tam yazimla: 1 · uyum[].marka: 0 · baslikta (buyuk-kucuk duyarsiz): 35
    #   Kume KAPALI kalir; yargilanmis bolumleme (izinli−eki / uretici−eki / elenen)
    #   degismez, elenmis bir jeton geri sizmaz.
    "Lowrance",
    # 5. tur, C grubu (6) — mimar karari 26 Agu 2026, kahve sektoru. Sinif emsali
    # ELDE MEVCUT: kume ZATEN `Krups`, `Moulinex`, `Saeco` tasiyor ve UCU DE kahve
    # makinesi EV-SAHIBI markasi. Yani bu ek YENI BIR SINIF ACMAZ, yarim kalmis bir
    # sinifi TAMAMLAR — `Krups` iceride `Lavazza` disarida olmasi kumenin KENDI
    # tutarsizligiydi. Olcut ayrica `Garmin/TomTom/Stanley/Webasto` ile birebir ayni:
    # ev sahibi cihaz ureticisi, uretilen parca ONA TAKILIR.
    #   `AeroPress` el tipi espresso/demleme cihazi; filtre-tutucu ve kapak ONA takilir.
    #   `Bialetti`  moka pot ureticisi; conta-tutucu / kulp ONA takilir.
    #   `DeLonghi`  espresso makinesi ureticisi; damlalik ve tamper yuvasi ONA takilir.
    #   `Jura`      tam otomatik kahve makinesi ureticisi; atik kabi / kanal ONA takilir.
    #   `Lavazza`   kapsul kahve makinesi ureticisi (A Modo Mio); fincan alti ONA takilir.
    #   `Mazzer`    kahve degirmeni ureticisi; cekirdek haznesi kapagi ONA takilir.
    # 🔴 KUME KAPALI KALIR: altisi da yalnizca BU kumeye ve UYUM_MARKA_MIMAR_EKI'ne girer,
    # yargilanmis bolumleme (izinli−eki / uretici−eki / elenen) DEGISMEZ -> S2 aritmetigi
    # (UYUM_MARKA_ONERI_SAYISI=169) ve UYUM_MARKA_YARGI_IMZA AYNEN korunur.
    # 🔴 YAZIM: `uyum_marka_kanonik()` HAM string uyelik testi yapar (normalize KULLANMAZ)
    # ve `_MODEL_AYIRAC_RE` kesme isaretini KIRPMAZ -> `De'Longhi` != `DeLonghi`.
    # `AeroPress` KANONIKTIR (mimar olcumu 26 Agu): gercek ticari marka bu yazimdir VE
    # katalog cogunlugu da boyle (`"AeroPress"` 3 kayit / `"Aeropress"` 1 kayit). Kalan
    # 1 varyant kayit B4 capasinda ADIYLA durur; veri normalizasyonu MaCiT duzlemindedir.
    "AeroPress", "Bialetti", "DeLonghi", "Jura", "Lavazza", "Mazzer",
    # 6. tur, C grubu (1) — mimar karari 31 Agu 2026. `Raymarine` deniz elektronigi
    #   (GPS / sonar / radar / otopilot) ureticisidir; uretilen parca (ekran braketi,
    #   montaj aparati, kapak) Raymarine cihazina TAKILIR. Sinif: `Lowrance` (4. tur),
    #   `Garmin` ve `TomTom` ile BIREBIR ayni ev-sahibi cihaz ureticisi (ucu de zaten
    #   kumede); pazar agirligiyla sinifin en buyuk uyesi. Olculen katalog agirligi
    #   (31.923 urun):
    #     marka[] tam yazimla: 32 · uyum[].marka: 0 · baslikta (buyuk-kucuk duyarsiz): 41
    #   (32 kayit eski koddan `uyum` DOLDURULMADAN girmis; jeton kumede olmadigi icin
    #   MaCiT Raymarine dilim-1'i K302'de fail-closed durdu — bu girisin tetigi o.)
    #   Kume KAPALI kalir; yargilanmis bolumleme (izinli−eki / uretici−eki / elenen)
    #   degismez, `Raymarine` ELENEN'de DEGIL (olculdu) — elenmis bir jeton geri sizmaz.
    # 🔴 IKINCI ROL OLCULDU — K220 NEGATIFI (cip KraL-Raymarine-31Agu, 31 Agu 2026).
    #   Bu kume `marka_varyanti_sebebi()` uzerinden AYNI ZAMANDA bir "MODEL OLAMAZ"
    #   jetonu uretir; K220'nin olculmus emsalinde (`Range Rover`) tam bu ikinci rol
    #   CANLI bir sayfayi (`/marka/land-rover/range-rover/`, 6 urun) OLDURMUSTU.
    #   `Raymarine` icin o kol OLCULDU ve YOK:
    #     `uyum[].model` = 0 kayit · `uyum[].motor` = 0 kayit (katalog 31.923,
    #     `model_normalize` ile tarandi) -> jeton HICBIR mevcut kaydi gecersiz kilmaz.
    #   Uretilen sayfa/URL kumesi ekleme ONCESI ve SONRASI TAM kosuldu (jenerator
    #   izole temp ROOT'a): 1757 = 1757, KAYBOLAN URL = 0, dogan = 0. Kume IKI
    #   BAGIMSIZ eksenden toplandi — sitemap `loc` (jeneratorun BEYANI) ve diskteki
    #   fiziksel `index.html` yollari (beyandan bagimsiz) — ikisi birebir esitti.
    # 🔴 KIYAS KUME FARKIYLA YAPILIR, SAYIYLA DEGIL: bir sayfa olup yerine baskasi
    #   dogsaydi TOPLAM SABIT kalirdi. Mutantla kanitlandi — gercek bir sayfa
    #   oldurulup bir dogumla takas edildiginde sayi-only kiyas 0 dedi (KOR),
    #   kume farki YAKALADI. Yeni bir jeton eklenirken bu iki olcum ONCEDEN kosulur.
    "Raymarine",
    # 7. tur, C grubu (1) — mimar karari 2 Eyl 2026. `SYM` (Sanyang Motor Co., Tayvan)
    #   motosiklet / skuter URETICISIDIR = EV SAHIBI arac markasi; uretilen parca ONA
    #   TAKILIR ("bu urun SYM Fiddle III'e takilir" anlamli). Bu ek YENI BIR SINIF ACMAZ:
    #   sinif emsali kumede ZATEN VAR ve ucu de motosiklet/skuter ureticisidir —
    #   `Kymco`, `Zontes`, `Mondial`. Olculen katalog agirligi (32.944 urun,
    #   `model_normalize` ile tarandi):
    #     marka[] tam yazimla: 0 · uyum[].marka: 0 · uyum[].model: 0 · uyum[].motor: 0 ·
    #     uyum[].oem: 0
    #   Sifir olmasi olcut DEGIL (2. tur B grubu hukmu: sozluk "gecerli mi"yi belirler,
    #   "sayfasi acilir mi"yi degil). Giris MaCiT'in hazir 9 SYM x Thingiverse urununun
    #   `hasat_ekle.py`de fail-closed durmasindan dogdu — tetik `Raymarine`inkiyle AYNI.
    #   Kume KAPALI kalir; yargilanmis bolumleme (izinli−eki / uretici−eki / elenen)
    #   degismez, `SYM` ELENEN'de DEGIL ve URETICI_MARKA'da DEGIL (ikisi de olculdu) —
    #   elenmis bir jeton geri sizmaz.
    # 🔴 IKINCI ROL OLCULDU — K220 NEGATIFI (cip KraL-SYMMarka-2Eyl, 2 Eyl 2026).
    #   `marka_varyanti_sebebi()` bu kumeden AYNI ZAMANDA bir "MODEL OLAMAZ" jetonu uretir;
    #   K220'nin emsalinde (`Range Rover`) tam bu ikinci rol CANLI bir sayfayi oldurmustu.
    #   `SYM` icin o kol OLCULDU ve YOK: normalize'i TAM `sym` olan `uyum[].model` = 0 ·
    #   `uyum[].motor` = 0 kayit -> jeton hicbir mevcut kaydi gecersiz kilmaz.
    #   YAPISAL alanlarda (`marka[]` + `uyum.*`) `sym`i ALT DIZGE olarak tasiyan ayrik
    #   deger de 0'dir. SERBEST METINDE (baslik/slug/aciklama) `sym` gecen 33 kayit VAR
    #   (`Clio Symbol`, `Sound Symposer`) — bunlar sozluk yoluna GIRMEZ ve normalize'leri
    #   `sym`e DUSMEZ (`symbol` != `sym`), yani K220 kolu icin zararsizdir. ⚠️ Mimarin
    #   on-olcumu bu ekseni "0" saymisti; SAPMA raporlandi, dogru sayi 33 ve HUKMU
    #   DEGISTIRMEZ (iki eksen ayri: yapisal alan 0, serbest metin 33).
    #   Uretilen sayfa/URL kumesi ekleme ONCESI ve SONRASI TAM kosuldu: 34599 = 34599,
    #   KAYBOLAN URL = 0, dogan = 0. Kume IKI BAGIMSIZ eksenden toplandi — sitemap `loc`
    #   (jeneratorun BEYANI) ve diskteki fiziksel `index.html` yollari (beyandan bagimsiz)
    #   — ikisi birebir esitti.
    # 🔴 IZOLASYON TUZAGI (olculdu, bu tur — 6. turda GORULMEMISTI): `build.py
    #   --cikti-kok <temp>` TAM IZOLE DEGILDIR. `marka_model_build`/`landing_hub_build`/
    #   `kategori_hub_build` `ctx["ROOT"]`e yazar (build.py:5059), yani `/marka`,
    #   `/kategori` ve landing sayfalari CIKTI_KOK'e DEGIL KAYNAK AGACA duser — ve hepsi
    #   gitignore'da oldugu icin `git status` TEMIZ kalir, sizinti GORUNMEZ. O kosumda iki
    #   eksen 34599 (sitemap) vs 32414 (disk) ile AYRISTI; fark 2185 = tam da /marka +
    #   /kategori + landing. Dogru izolasyon: `git archive HEAD` ile AYRI bir ROOT kopyasi
    #   kur, build.py'yi ORADAN kos. Iki eksenin ESITLIGI bu izolasyonun kendisinin de
    #   olcusudur — ayrisiyorlarsa once izolasyondan supheleneceksin.
    # 🔴 KIYAS KUME FARKIYLA YAPILIR, SAYIYLA DEGIL: bir sayfa olup yerine baskasi dogsaydi
    #   TOPLAM SABIT kalirdi (mutantla kanitli, 6. tur). Kaybolan ve dogan AYRI AYRI basilir.
    "SYM",
    # 8. tur, C grubu (1) — mimar karari 4 Eyl 2026. `Zero` (Zero Motorcycles, ABD)
    #   ELEKTRIKLI MOTOSIKLET URETICISIDIR = EV SAHIBI arac markasi; uretilen parca ONA
    #   TAKILIR ("bu urun Zero SR/F'e takilir" anlamli). Bu ek YENI BIR SINIF ACMAZ:
    #   sinif emsali kumede ZATEN VAR ve dordu de motosiklet/skuter ureticisidir —
    #   `Zontes`, `Mondial`, `CFMoto`, `SYM` (sonuncusu 7. turun kendi girisi).
    #   Olculen katalog agirligi (33688 urun, `model_normalize` ile tarandi):
    #     marka[] tam yazimla: 0 · uyum[].marka: 0 · uyum[].model: 0 · uyum[].motor: 0 ·
    #     uyum[].oem: 0  — ve bes alanin BESINDE de ALT-DIZGE taramasi da 0.
    #   Sifir olmasi olcut DEGIL (2. tur B grubu hukmu: sozluk "gecerli mi"yi belirler,
    #   "sayfasi acilir mi"yi degil). Giris MaCiT'in hazir 26 Zero x Thingiverse urununun
    #   `hasat_ekle.py`de fail-closed durmasindan dogdu (cip `suspicious-chatelet-65f719`)
    #   — tetik `Raymarine` (6. tur) ve `SYM` (7. tur) ile BIREBIR AYNI.
    #   Kume KAPALI kalir; yargilanmis bolumleme (izinli−eki / uretici−eki / elenen)
    #   degismez, `Zero` ELENEN'de DEGIL ve URETICI_MARKA'da DEGIL (ikisi de olculdu) —
    #   elenmis bir jeton geri sizmaz.
    # 🔴 IKINCI ROL OLCULDU — K220 NEGATIFI (cip KraL-ZeroMarka-4Eyl, 4 Eyl 2026).
    #   `marka_varyanti_sebebi()` bu kumeden AYNI ZAMANDA bir "MODEL OLAMAZ" jetonu uretir;
    #   K220'nin emsalinde (`Range Rover`) tam bu ikinci rol CANLI bir sayfayi oldurmustu.
    #   `Zero` icin o kol OLCULDU ve YOK: normalize'i TAM `zero` olan `uyum[].model` = 0 ·
    #   `uyum[].motor` = 0 kayit -> jeton hicbir mevcut kaydi gecersiz kilmaz.
    #   SERBEST METINDE (baslik/id/aciklama, kucuk-harf alt dizge) `zero` gecen 2 kayit VAR
    #   ve ADIYLA kayda geciyor:
    #     `bisiklet-speedplay-pedal-platform-adaptoru`  (ingilizce metinde "zero" sozcugu)
    #     `peugeot-ion-citroen-c-zero-mitsubishi-i-miev-saat-tutucu-apa`  (Citroen C-Zero)
    #   Ikisi de sozluk yoluna GIRMEZ ve normalize'leri `zero`ya DUSMEZ (`czero` != `zero`)
    #   — AYRI EKSEN, hukmu DEGISTIRMEZ.
    #   Uretilen sayfa/URL kumesi ekleme ONCESI ve SONRASI TAM kosuldu: 35356 = 35356,
    #   KAYBOLAN URL = 0, DOGAN = 0. Kume IKI BAGIMSIZ eksenden toplandi — sitemap `loc`
    #   (jeneratorun BEYANI) 35356 ve diskteki fiziksel `index.html` yollari (beyandan
    #   bagimsiz) 35356 — ikisi birebir esitti; DORT kumenin (once-A/once-B/sonra-A/
    #   sonra-B) DORDU DE ayni.
    # 🔴 ESLESME TAM/EXACT'tir — ALT DIZGE/ONEK YOK: `uyum_marka_kanonik()` HAM string
    #   uyelik testi yapar (`deger not in UYUM_MARKA_IZINLI`, strip() YOK) ve ikinci rol
    #   `n not in _UYUM_MARKA_ANAHTARLARI` ile calisir. Bu tur VARSAYILMADI, IDDIAYLA
    #   DOGRULANDI: `"zero"` · `"ZERO"` · `" Zero"` · `"Zero "` · `"Zero Waste"` ·
    #   `"zero clearance"` · `"Zeross"` · `"C-Zero"` sekizi de REDDEDILDI; yalniz `"Zero"`
    #   kabul edildi ve AYNEN dondu. Jenerik "zero" kullanimi sozluge DEGMEZ.
    # 🔴 IZOLASYON: `build.py --cikti-kok <temp>` KULLANILMADI (7. turda olculen sizinti —
    #   marka_model/landing/kategori_hub `ctx["ROOT"]`e yazar, build.py:5059, ve gitignore
    #   yuzunden `git status` TEMIZ kalir, sizinti GORUNMEZ). Izolasyon `git archive` ile
    #   AYRI bir ROOT kopyasi kurularak saglandi, build.py ORADAN kosuldu (log `CIKTI_KOK=
    #   <izole ROOT> (varsayilan)` diyor — yonlendirme YOK). Iki eksenin ESITLIGI
    #   izolasyonun KENDISININ de olcusudur; ayrisirlarsa once izolasyondan suphelenilir.
    # 🔴 KIYAS KUME FARKIYLA YAPILIR, SAYIYLA DEGIL: bir sayfa olup yerine baskasi dogsaydi
    #   TOPLAM SABIT kalirdi (mutantla kanitli, 6. tur). Kaybolan ve dogan AYRI AYRI basilir.
    # 🔴 MUTANT HEDEF KOLU ADIYLA OLDURULDU (K182: "kirmizi geldi" tek basina kanit DEGIL):
    #   `Zero` kumeden CIKARILINCA `{"marka":"Zero","model":"SR/F"}` fiksturu
    #   `uyum_ogesi_sebebi()`de RED aldi VE red metni HEDEF koldan geldi ("marka ZORUNLU ve
    #   KAPALI kumeden olmali"); geri konunca YESIL. Ilgisiz bir KONTROL mutanti da kosuldu.
    "Zero",
    # 9. tur, C grubu (1) — mimar karari 4 Eyl 2026. `Harley-Davidson` (ABD) MOTOSIKLET
    #   URETICISIDIR = EV SAHIBI arac markasi; uretilen parca ONA TAKILIR ("bu urun
    #   Harley-Davidson Sportster'a takilir" anlamli). Bu ek YENI BIR SINIF ACMAZ: sinif
    #   emsali kumede ZATEN VAR ve besi de motosiklet/skuter ureticisidir — `Zontes`,
    #   `Mondial`, `CFMoto`, `SYM` (7. tur), `Zero` (8. tur).
    #   Olculen katalog agirligi (33860 urun, `model_normalize` ile tarandi):
    #     marka[] tam yazimla: 83 · uyum[].marka: 0 · uyum[].model: 0 · uyum[].motor: 0 ·
    #     uyum[].oem: 0  — YAPISAL alanlarda ALT-DIZGE taramasi da `marka[]` 83 / `uyum.*` 0.
    #   🔴 AGIRLIK ONCEKI IKI TURDAN FARKLI: `SYM`(0) ve `Zero`(0) SIFIR agirlikla girmisti;
    #   burada 83 CANLI kayit jetonu `marka[]`de ZATEN tasiyor (eski koddan `uyum`
    #   DOLDURULMADAN girmis — `Raymarine`(32) desenin ayni buyugu). Giris MaCiT'in hazir
    #   39 Harley-Davidson urununun `hasat_ekle.py`de fail-closed durmasindan dogdu; tetik
    #   `Raymarine`/`SYM`/`Zero` ile BIREBIR AYNI.
    #   Kume KAPALI kalir; yargilanmis bolumleme (izinli−eki / uretici−eki / elenen)
    #   degismez, `Harley-Davidson` ELENEN'de DEGIL ve URETICI_MARKA'da DEGIL (ikisi de
    #   olculdu) — elenmis bir jeton geri sizmaz.
    # 🔴 IKINCI ROL OLCULDU — ve BU TUR K220 NEGATIFI **DEGILDIR**. Onceki uc turdan
    #   AYRILAN NOKTA BUDUR, adiyla yazilir: `Raymarine`/`SYM`/`Zero` girerken jetonun
    #   adlandirdigi HICBIR `/marka/` sayfasi YOKTU; `Harley-Davidson` girerken **VAR —
    #   dordu de CANLI** (canli `sitemap.xml`, 35356 URL):
    #     /marka/harley-davidson/ · /marka/harley-davidson/sayfa/2/ ·
    #     /marka/harley-davidson/sportster/ · /marka/harley-davidson/electra-glide/
    #   Son ikisi MODEL sayfasidir ve K220'nin `Range Rover` emsalinde OLEN sayfa TAM bu
    #   sinifti -> bu turda mekanizmanin HEDEFI MEVCUTTUR, risk soyut DEGILDIR.
    #   ⚠️ Mimarin on-olcumu bu ekseni "`/marka/` yolu 0, oldurebilecegi sayfa YOK" diye
    #   raporlamisti; SAPMA cip elinde AYNI canli sitemap uzerinde olculup DUZELTILDI —
    #   dogru sayi 4. Hukum degismedi ama GEREKCESI degisti: risk "hedef yok" diye degil,
    #   ONCE/SONRA KUME FARKI OLCULDUGU icin kapandi.
    #   Mekanizma ADIYLA: `marka_model_build.py:471` kapali kumeyi (UYUM_MARKA_IZINLI ∪
    #   URETICI_MARKA ∪ MODEL_OLMAYAN_JETON) NORMALIZE edip MODEL jetonunu REDDEDER. Yeni
    #   jetonun normali `harleydavidson`; iki canli model jetonu `sportster` ve
    #   `electraglide` ona ESIT DEGIL -> sayfalar dusmez. Bu VARSAYILMADI: uretilen URL
    #   kumesi ONCE ve SONRA TAM kosuldu, dort sayfanin DORDU DE SONRA kumesinde ADIYLA
    #   duruyor. Yapisal ikinci rol kolu ayrica bos: normalize'i TAM `harleydavidson` olan
    #   `uyum[].model` = 0 · `uyum[].motor` = 0 kayit.
    #   SERBEST METINDE (baslik/id/aciklama, kucuk-harf alt dizge) `harley` gecen 83 kayit
    #   VAR; bu kume `marka[]` kumesiyle 82 uyeyi PAYLASIR ve ikisi ADIYLA ayrisir:
    #     `honda-magna-far-ara-parcasi`  (serbest metinde gecer, `marka[]`de YOK)
    #     `th3982597-cafe-racer-ayna`    (`marka[]`de var, serbest metinde YOK)
    #   Serbest metin sozluk yoluna GIRMEZ — AYRI EKSEN, hukmu DEGISTIRMEZ.
    # 🔴 ESLESME TAM/EXACT'tir — ALT DIZGE/ONEK YOK: `uyum_marka_kanonik()` HAM string
    #   uyelik testi yapar (`deger not in UYUM_MARKA_IZINLI`, strip() YOK) ve ikinci rol
    #   `n not in _UYUM_MARKA_ANAHTARLARI` ile calisir. Bu tur VARSAYILMADI, IDDIAYLA
    #   DOGRULANDI: `"harley-davidson"` · `"HARLEY-DAVIDSON"` · `"Harley Davidson"` ·
    #   `"Harley"` · `"HarleyDavidson"` · `"HD"` · `" Harley-Davidson"` ·
    #   `"Harley-Davidson "` · `"Harley-Davidson Sportster"` dokuzu da REDDEDILDI; yalniz
    #   `"Harley-Davidson"` kabul edildi ve AYNEN dondu.
    # 🔴 IZOLASYON: `build.py --cikti-kok` KULLANILMADI (7. turda olculen sizinti —
    #   marka_model/landing/kategori_hub `ctx["ROOT"]`e yazar, build.py:5059, ve gitignore
    #   yuzunden `git status` TEMIZ kalir, sizinti GORUNMEZ). Izolasyon `git archive HEAD`
    #   ile AYRI bir ROOT kopyasi kurularak saglandi, build.py ORADAN kosuldu — ROOT da
    #   CIKTI_KOK da temp. Iki eksenin ESITLIGI izolasyonun KENDISININ de olcusudur.
    #   Uretilen sayfa/URL kumesi ONCE ve SONRA TAM kosuldu: 35536 = 35536, KAYBOLAN
    #   URL = 0, DOGAN = 0. Kume IKI BAGIMSIZ eksenden toplandi — sitemap `loc`
    #   (jeneratorun BEYANI) ve diskteki fiziksel `index.html` yollari (beyandan bagimsiz)
    #   — DORT kumenin (once-A / once-B / sonra-A / sonra-B) DORDU DE 35536 ve BIREBIR ayni.
    # 🔴 KIYAS KUME FARKIYLA YAPILIR, SAYIYLA DEGIL: bir sayfa olup yerine baskasi dogsaydi
    #   TOPLAM SABIT kalirdi (mutantla kanitli, 6. tur). Kaybolan ve dogan AYRI AYRI basilir.
    # 🔴 MUTANT HEDEF KOLU ADIYLA OLDURULDU (K182: "kirmizi geldi" tek basina kanit DEGIL);
    #   mutantlar CANLI govdeye DEGIL gecici KOPYAYA uygulandi ve kosum sonunda canli
    #   dosyanin sha256'si DEGISMEDI (olculdu).
    "Harley-Davidson",
    # 10. tur, C grubu (3) — mimar karari 5 Eyl 2026. `Royal Enfield` (Hindistan),
    #   `Moto Guzzi` (Italya) ve `Indian` (Indian Motorcycle, ABD) UCU DE MOTOSIKLET
    #   URETICISIDIR = EV SAHIBI arac markasi; uretilen parca ONA TAKILIR ("bu urun Royal
    #   Enfield Interceptor'a / Moto Guzzi V7'ye / Indian Scout'a takilir" anlamli). Bu ek
    #   YENI BIR SINIF ACMAZ: sinif emsali kumede ZATEN VAR ve on birinin hepsi motosiklet/
    #   skuter ureticisidir — `Aprilia`, `Ducati`, `KTM`, `Husqvarna`, `Vespa`, `Zontes`,
    #   `Mondial`, `CFMoto`, `Kawasaki` ve 7-9. turun kendi girisleri `SYM`/`Zero`/
    #   `Harley-Davidson`. Tetik ucunde de AYNI: MaCiT'in hazir kurtarma partileri
    #   `hasat_ekle.py` K302 marka-ayristirma kapisinda fail-closed durdu.
    #   Olculen katalog agirligi (34141 urun, `model_normalize` ile tarandi):
    #     `Royal Enfield`  marka[] TAM yazimla 95 · uyum[].marka 0 · uyum[].model 0 ·
    #        uyum[].motor 0 · uyum[].oem 0  — ALT-DIZGE marka[] 95 / uyum.* 0
    #     `Moto Guzzi`     marka[] TAM yazimla 80 · uyum[].* 0 (bes alanin BESI) —
    #        ALT-DIZGE marka[] 80 / uyum.* 0
    #     `Indian`         marka[] TAM yazimla 0 · uyum[].* 0 (bes alanin BESI)
    #   🔴 AGIRLIK KARISIK: RE(95) ve MG(80) `Raymarine`(32)/`Harley-Davidson`(83) desenidir
    #   — kayitlar `marka[]`yi ZATEN tasiyor, eski koddan `uyum` DOLDURULMADAN girmis
    #   (CGTrader `c3dre-*` serisi); `Indian` ise `SYM`(0)/`Zero`(0) sifir-agirlik sinifi.
    #   Sifir olmasi olcut DEGIL (2. tur B grubu hukmu: sozluk "gecerli mi"yi belirler,
    #   "sayfasi acilir mi"yi degil).
    #   🔴 `Indian`in ALT-DIZGE agirligi 0 DEGIL, **12** ve ADIYLA kayda geciyor: o 12 kayit
    #   `marka[0]="Indian Motorcycle"` tasiyor (`mw192961`, `pr668999-*`, `pr34200-*`,
    #   `pr129716-*`, `pr1699453-*`, `pr1332733-*`, `th7317536-*`, `th7297150-*`,
    #   `th4823719-*`, `th7361128-*`, `th6464921-*`, `th5867208-*`). Bu AYRI bir jetondur
    #   (`indianmotorcycle` != `indian`), kumeye GIRMIYOR, bu ekleme onu ne acar ne kapatir
    #   ve `/marka/indian-motorcycle/` sayfasi ne ONCE ne SONRA kumesinde VAR (esik alti).
    #   ⚠️ Mimarin on-olcumu bu ekseni "0 / baslik 0" diye raporlamisti; SAPMA cip elinde
    #   olculup DUZELTILDI — dogru sayi 12 (MaCiT'in kendi talep notundaki "baslikta 12"
    #   sayisiyla ORTUSUYOR). Hukum degismedi.
    #   Kume KAPALI kalir; yargilanmis bolumleme (izinli−eki / uretici−eki / elenen)
    #   degismez, UCU DE `UYUM_MARKA_ELENEN`de DEGIL ve `URETICI_MARKA`da DEGIL (alti da
    #   olculdu) — elenmis bir jeton geri sizmaz.
    # 🔴 IKINCI ROL OLCULDU — ve BU TUR K220 NEGATIFI **DEGILDIR**, hem de 9. turdan DAHA
    #   AGIR: `Harley-Davidson`da menzilde 2 MODEL sayfasi vardi, burada **8**. Canli
    #   `sitemap.xml` (35824 loc) ve izole ONCE kosumu BIREBIR ayni 11 sayfayi veriyor:
    #     /marka/royal-enfield/ · /marka/royal-enfield/sayfa/2/ · .../650/ ·
    #     .../classic-500/ · .../himalayan/ · .../himalayan-450/ · .../interceptor/ ·
    #     .../meteor-350/ · /marka/moto-guzzi/ · .../stelvio/ · .../v85tt/
    #   K220'nin `Range Rover` emsalinde OLEN sayfa TAM bu MODEL sinifiydi -> mekanizmanin
    #   HEDEFI MEVCUTTUR, risk soyut DEGILDIR.
    #   ⚠️ Mimarin on-olcumu menzili "2 canli sayfa" diye raporlamisti; SAPMA cip elinde
    #   AYNI canli sitemap uzerinde olculup DUZELTILDI — dogru sayi 11 (8'i MODEL).
    #   Mekanizma ADIYLA: `marka_model_build.py:471` kapali kumeyi (UYUM_MARKA_IZINLI ∪
    #   URETICI_MARKA ∪ MODEL_OLMAYAN_JETON) NORMALIZE edip MODEL jetonunu REDDEDER. Yeni
    #   jetonlarin normalleri `royalenfield` · `motoguzzi` · `indian`; sekiz canli model
    #   jetonunun normalleri `650` `classic500` `himalayan` `himalayan450` `interceptor`
    #   `meteor350` `stelvio` `v85tt` — HICBIRI esit DEGIL, sayfalar dusmez. Bu
    #   VARSAYILMADI: uretilen URL kumesi ONCE ve SONRA TAM kosuldu, 11 sayfanin ON BIRI DE
    #   SONRA kumesinde ADIYLA duruyor. Yapisal ikinci rol kolu ayrica bos: normalize'i TAM
    #   `royalenfield`/`motoguzzi`/`indian` olan `uyum[].model` = 0 · `uyum[].motor` = 0.
    #   SERBEST METINDE (ad/id/aciklama, kucuk-harf alt dizge) RE 95 · MG 79 · Indian 12
    #   kayit gecer; serbest metin sozluk yoluna GIRMEZ — AYRI EKSEN, hukmu DEGISTIRMEZ.
    #   Iki eksenin ADIYLA ayristigi kayitlar: `th7180470-moto-guzzi-...-aku-yatagi-
    #   adaptoru` metninde "Royal Enfield" gecer ama `marka[]`de YOK; buna karsilik RE'de 1
    #   ve MG'de 1 kayit `marka[]`de VAR ama serbest metinde YOK.
    # 🔴 ESLESME TAM/EXACT'tir — ALT DIZGE/ONEK YOK: `uyum_marka_kanonik()` HAM string
    #   uyelik testi yapar (`deger not in UYUM_MARKA_IZINLI`, strip() YOK) ve ikinci rol
    #   `n not in _UYUM_MARKA_ANAHTARLARI` ile calisir. Bu tur VARSAYILMADI, IDDIAYLA
    #   DOGRULANDI (27 varyant ONCE ve SONRA olculdu): `"royal enfield"` · `"ROYAL ENFIELD"`
    #   · `"Royal-Enfield"` · `"RoyalEnfield"` · `"Royal  Enfield"` · `" Royal Enfield"` ·
    #   `"Royal Enfield "` · `"Enfield"` · `"Royal Enfield Himalayan"` · `"moto guzzi"` ·
    #   `"MOTO GUZZI"` · `"Moto-Guzzi"` · `"MotoGuzzi"` · `" Moto Guzzi"` · `"Moto Guzzi "` ·
    #   `"Guzzi"` · `"Moto Guzzi V7"` · `"indian"` · `"INDIAN"` · `" Indian"` · `"Indian "` ·
    #   `"Indians"` · `"Indian Scout"` · `"Indian-Motorcycle"` — YIRMI DORDU DE REDDEDILDI;
    #   yalniz `"Royal Enfield"` · `"Moto Guzzi"` · `"Indian"` kabul edildi ve AYNEN dondu.
    #   🔴 `"Enfield"` TEK BASINA BILEREK EKLENMEDI: MaCiT'in ayni partide olctugu homonim
    #   (tarihi Enfield P1853 tufegi, Royal Small Arms Factory) gevsek eslesmenin kirli
    #   sizinti uretecegini gosteriyor — "Bicycle" oyun kagidi markasi dersiyle ayni sinif.
    # 🔴 IZOLASYON: `build.py --cikti-kok` KULLANILMADI (7. turda olculen sizinti —
    #   marka_model/landing/kategori_hub `ctx["ROOT"]`e yazar, build.py:5059, ve gitignore
    #   yuzunden `git status` TEMIZ kalir, sizinti GORUNMEZ). Izolasyon `git archive HEAD`
    #   ile AYRI IKI ROOT kopyasi kurularak saglandi, build.py ORADAN kosuldu — ROOT da
    #   CIKTI_KOK da temp (log `CIKTI_KOK=<izole ROOT> (varsayilan)`, yonlendirme YOK).
    #   Iki eksenin ESITLIGI izolasyonun KENDISININ de olcusudur.
    #   Uretilen sayfa/URL kumesi ONCE ve SONRA TAM kosuldu: 35824 = 35824, KAYBOLAN
    #   URL = 0, DOGAN = 0. DORT kumenin (once-A / once-B / sonra-A / sonra-B) DORDU DE
    #   35824 ve BIREBIR ayni; ayrica canli `sitemap.xml`in 35824 loc'uyla da esit —
    #   yani izole kosum canliyi YENIDEN URETIYOR, bu izolasyonun UCUNCU olcusudur.
    #   🔴 URL KUMESI TEK BASINA YETMEZ (bu tur EKLENDI): menzildeki 11 sayfanin ICERIGI
    #   de ONCE/SONRA olculdu — ON BIRININ DE sha256'si BIREBIR AYNI, urun sayilari
    #   DUSMEDI: royal-enfield hub 95 = 95 (sayfa-1 80 + sayfa-2 15), moto-guzzi hub
    #   80 = 80, model sayfalari 650=4 · classic-500=4 · himalayan=34 · himalayan-450=7 ·
    #   interceptor=6 · meteor-350=4 · stelvio=6 · v85tt=14 (hepsi ONCE=SONRA).
    # 🔴 KIYAS KUME FARKIYLA YAPILIR, SAYIYLA DEGIL: bir sayfa olup yerine baskasi dogsaydi
    #   TOPLAM SABIT kalirdi (mutantla kanitli, 6. tur). Kaybolan ve dogan AYRI AYRI basilir.
    # 🔴 MUTANT HEDEF KOLU ADIYLA OLDURULDU (K182: "kirmizi geldi" tek basina kanit DEGIL);
    #   mutantlar CANLI govdeye DEGIL gecici KOPYAYA uygulandi ve kosum sonunda canli
    #   dosyanin sha256'si DEGISMEDI (olculdu). Fikstur: `{"marka":"Royal Enfield",
    #   "model":"Interceptor"}` · `{"marka":"Moto Guzzi","model":"V7"}` ·
    #   `{"marka":"Indian","model":"Scout"}`.
    #     A  TABAN — ucu de `uyum_ogesi_sebebi()`den GECTI ve `marka_uyumdan_turet()`
    #        ['Royal Enfield','Interceptor'] / ['Moto Guzzi','V7'] / ['Indian','Scout']
    #        turetti (MaCiT'in K302'de fail-closed durdugu yol ARTIK ACIK).
    #     M1 uc jeton kumeden CIKARILINCA ucu de RED aldi VE red metni HEDEF koldan geldi
    #        ("marka ZORUNLU ve KAPALI kumeden olmali", kume 184); geri konunca YESIL.
    #     M2 YALNIZ `Indian` cikarilinca YALNIZ Indian fiksturu dustu, RE/MG GECTI —
    #        capa SECICI, uc jetonu tek bir kol olarak olcmuyor.
    #     K  KONTROL-MUTANT (ilgisiz: UYUM_YIL_EN_ERKEN 1900->1899) ucunu de YESIL birakti.
    # 🔴 OLCULEN YAN ETKI — KALEM ACIK, kirmizi DEGIL: `uyum-kapisi.py` YESIL kaldi ve
    #   hukmu (gecen 39 · kalan 0 · iddia 39, taban 39) DEGISMEDI, ama iki OLCUM satiri
    #   kaydi: "bilesen tasiyan tekil jeton" 32 -> 33 ve `siniflandirilmamis` listesine
    #   `Indian Motorcycle` GIRDI (7 -> 8). Sebep mekanik: `Indian` artik kumede oldugu
    #   icin `Indian Motorcycle` bir "bilesik ad" adayi olarak GORUNUR HALE geldi — o 12
    #   kaydin marka jetonu. Bugun zararsiz (tablo degismedi, 0 kaydin `marka`si degisti),
    #   ama kalici cozum MaCiT duzlemindedir: ya 12 kayit `Indian`a normalize edilir ya da
    #   `Indian Motorcycle` ayrica yargilanir. Bu turda BILINCLI olarak ACIK BIRAKILDI.
    "Indian", "Moto Guzzi", "Royal Enfield",
    # 11. tur, C grubu (1) — mimar karari 5 Eyl 2026. `Triumph` (Triumph Motorcycles,
    #   Ingiltere) MOTOSIKLET URETICISIDIR = EV SAHIBI arac markasi; uretilen parca ONA
    #   TAKILIR ("bu urun Triumph Bonneville'e / Tiger 900'e takilir" anlamli). YENI BIR
    #   SINIF ACMAZ: sinif emsali kumede ZATEN VAR ve on besinin hepsi motosiklet/skuter
    #   ureticisidir — `Aprilia`, `Ducati`, `KTM`, `Husqvarna`, `Vespa`, `Zontes`,
    #   `Mondial`, `CFMoto`, `Kawasaki` ve 7-10. turun kendi girisleri `SYM`/`Zero`/
    #   `Harley-Davidson`/`Royal Enfield`/`Moto Guzzi`/`Indian`.
    #   🔴 TALEBIN ASLI DORT MARKAYDI: 10. tur (`confident-nobel-0a470b`) ucunu acti,
    #   `Triumph` GOZDEN KACTI. MaCiT olctu (`grep -c "Triumph" tools/arama.py` -> 0) ve
    #   kutuya yazdi; `clever-lederberg-2c5ed2` cipinin Triumph partisi (6 urun, huni +
    #   gorsel-gate bitmis) bu jetonu bekliyor. Tetik ucunde 10. turla AYNI: hazir parti
    #   `hasat_ekle.py` K302 marka-ayristirma kapisinda fail-closed duruyor.
    #   Olculen katalog agirligi (34141 urun, `model_normalize` ile tarandi):
    #     `Triumph`  marka[] TAM yazimla 149 (149'un 148'i `marka[0]`) · uyum[].marka 0 ·
    #        uyum[].model 0 · uyum[].motor 0 · uyum[].oem 0 (bes alanin BESI) —
    #        ALT-DIZGE marka[] 149 / uyum.* 0
    #   🔴 ALT-DIZGE == TAM (149 = 149) ve tek yazim var (`{"Triumph": 149}`): `Indian`in
    #   `Indian Motorcycle` bileseni gibi bir IKINCI jeton BURADA YOK — yani 10. turda
    #   `uyum-kapisi` OLCUM satirina dusen "siniflandirilmamis bilesik ad" yan etkisi bu
    #   turda BEKLENMIYOR (varsayilmadi, ONCE/SONRA olculdu: tekil jeton 33 -> 33,
    #   siniflandirilmamis 8 -> 8, liste BIREBIR ayni).
    #   Agirlik `Harley-Davidson`(83) / RE(95) / MG(80) desenidir, hatta ONLARDAN AGIR:
    #   kayitlar `marka[]`yi ZATEN tasiyor, eski koddan `uyum` DOLDURULMADAN girmis.
    #   Kume KAPALI kalir; yargilanmis bolumleme (izinli−eki / uretici−eki / elenen)
    #   degismez, `UYUM_MARKA_ELENEN`de DEGIL ve `URETICI_MARKA`da DEGIL (ikisi de
    #   olculdu) — elenmis bir jeton geri sizmaz.
    #   ⚠️ `Triumph` HEM motosiklet (Triumph Motorcycles) HEM klasik Ingiliz OTOMOBILI
    #   (Triumph Motor Company: Spitfire/GT6/TR6/TR7) markasidir. Hukmu DEGISTIRMEZ —
    #   ikisi de EV SAHIBI aractir, jeton her iki okumada da ayni kovaya duser. Katalogda
    #   otomobil tarafi da mevcut (`triumph-2000-2500-mk2-1969-1977-model-kasa-seti`),
    #   ayri bir jeton GEREKTIRMEZ.
    #   🔴 HOMONIM RISKI SOZLUK YOLUNDA DEGIL, HUNI YOLUNDADIR: "triumph" = zafer kelimesi
    #   (Arch of Triumph), Oral-B `Triumph` dis fircasi, TBS `Triumph` FPV drone anteni.
    #   Bunlarin HICBIRI bu ekleme ile acilmaz: `uyum_marka_kanonik()` HAM string uyelik
    #   testidir, serbest metne BAKMAZ. MaCiT'in kendi gorsel-gate'i o kolu zaten olcuyor
    #   (arsiv: Triumph×TV partisinde 40 RED-kapsam-disi-otomobil + 4 Oral-B/Arch).
    # 🔴 IKINCI ROL OLCULDU — BU TUR K220 NEGATIFI **DEGILDIR** ve simdiye kadarki EN AGIR
    #   vakadir: 9. turda menzilde 2, 10. turda 8 MODEL sayfasi vardi; burada **9**.
    #   Canli `sitemap.xml` (35824 loc) ve izole ONCE kosumu BIREBIR ayni 11 sayfayi verdi:
    #     /marka/triumph/ (81) · /marka/triumph/sayfa/2/ (69) · .../bonneville/ (9) ·
    #     .../daytona-675/ (5) · .../diger/ (1) · .../speed-triple/ (10) ·
    #     .../street-triple/ (17) · .../street-triple-675/ (3) · .../tiger/ (30) ·
    #     .../tiger-800/ (9) · .../tiger-900/ (4)
    #   K220'nin `Range Rover` emsalinde OLEN sayfa TAM bu MODEL sinifiydi -> mekanizmanin
    #   HEDEFI MEVCUTTUR, risk soyut DEGILDIR.
    #   Mekanizma ADIYLA: `marka_model_build.py:471` kapali kumeyi (UYUM_MARKA_IZINLI ∪
    #   URETICI_MARKA ∪ MODEL_OLMAYAN_JETON) NORMALIZE edip MODEL jetonunu REDDEDER. Yeni
    #   jetonun normali `triumph`; dokuz canli model jetonunun normalleri `bonneville`
    #   `daytona675` `diger` `speedtriple` `streettriple` `streettriple675` `tiger`
    #   `tiger800` `tiger900` — HICBIRI esit DEGIL, sayfalar dusmez. Bu VARSAYILMADI:
    #   uretilen URL kumesi ONCE ve SONRA TAM kosuldu, 11 sayfanin ON BIRI DE SONRA
    #   kumesinde ADIYLA duruyor. Yapisal ikinci rol kolu ayrica bos: normalize'i TAM
    #   `triumph` olan `uyum[].model` = 0 · `uyum[].motor` = 0.
    #   SERBEST METINDE (ad/id/aciklama, kucuk-harf alt dizge) 150 kayit gecer — `marka[]`
    #   TAM sayisindan 1 FAZLA; serbest metin sozluk yoluna GIRMEZ, AYRI EKSEN, hukmu
    #   DEGISTIRMEZ.
    # 🔴 8. OLCUT — BILESIK MARKA AYNASI (10. turun kirmizisi buradan dogdu, `serit-a3`/K8):
    #   `Triumph` TEK KELIMEDIR -> `model-uyelik-kapisi.py:739`in `cok_kelimeli` kolunu
    #   TETIKLEMEZ. VARSAYILMADI, OLCULDU: otorite (`UYUM_MARKA_IZINLI ∪ URETICI_MARKA`
    #   cok-kelimelileri) ONCE 19 SONRA 19, `index.html::BILESIK_MARKA` aynasi ONCE 17
    #   SONRA 17, iki liste de BIREBIR ayni. Aynadaki EKSIK 2 (`Moto Guzzi`,
    #   `Royal Enfield`) 10. turun acik kalemidir, onarimi `upbeat-diffie-ee0a52` dalinda —
    #   BU TUR ONU NE BUYUTUR NE KUCULTUR ve `index.html`e EL SURULMEDI.
    #   ⚠️ Otoritenin tanimi `IZINLI ∪ URETICI_MARKA`dir, `IZINLI ∪ MIMAR_EKI` DEGIL:
    #   ikincisiyle olculurse `Star Brite`/`Teak Wonder` "aynada FAZLA" gibi gorunur —
    #   FAZLA = 0'dir (kapinin kendi tanimiyla olculdu).
    # 🔴 ESLESME TAM/EXACT'tir — ALT DIZGE/ONEK YOK: `uyum_marka_kanonik()` HAM string
    #   uyelik testi yapar (`deger not in UYUM_MARKA_IZINLI`, strip() YOK) ve ikinci rol
    #   `n not in _UYUM_MARKA_ANAHTARLARI` ile calisir. Bu tur VARSAYILMADI, IDDIAYLA
    #   DOGRULANDI (14 varyant ONCE ve SONRA olculdu): `"triumph"` · `"TRIUMPH"` ·
    #   `"Triumph Motorcycles"` · `"Triumph-"` · `" Triumph"` · `"Triumph "` ·
    #   `"Triumph  Bonneville"` · `"TriumphMotorcycles"` · `"Triumph-Motorcycles"` ·
    #   `"Triumph Bonneville"` · `"Triumph Tiger"` · `"triumph motorcycles"` ·
    #   `"Trıumph"` (noktasiz Turkce 'i' homoglifi) — ON UCU DE REDDEDILDI; yalniz TAM
    #   form `"Triumph"` kabul edildi ve AYNEN dondu.
    # 🔴 IZOLASYON: `build.py --cikti-kok` KULLANILMADI (7. turda olculen sizinti —
    #   marka_model/landing/kategori_hub `ctx["ROOT"]`e yazar, build.py:5059, ve gitignore
    #   yuzunden `git status` TEMIZ kalir, sizinti GORUNMEZ). Izolasyon `git archive <ref>`
    #   ile AYRI IKI ROOT kopyasi kurularak saglandi, build.py ORADAN kosuldu — ROOT da
    #   CIKTI_KOK da temp (log `CIKTI_KOK=<izole ROOT> (varsayilan)`, yonlendirme YOK).
    #   Iki eksenin ESITLIGI izolasyonun KENDISININ de olcusudur.
    #   Uretilen sayfa/URL kumesi ONCE ve SONRA TAM kosuldu: 35824 = 35824, KAYBOLAN
    #   URL = 0, DOGAN = 0. DORT kumenin (once-A / once-B / sonra-A / sonra-B) DORDU DE
    #   35824 ve BIREBIR ayni; ayrica canli `sitemap.xml`in 35824 loc'uyla da esit —
    #   yani izole kosum canliyi YENIDEN URETIYOR, bu izolasyonun UCUNCU olcusudur.
    #   🔴 URL KUMESI TEK BASINA YETMEZ: menzildeki 11 sayfanin ICERIGI de ONCE/SONRA
    #   olculdu — ON BIRININ DE sha256'si BIREBIR AYNI, urun sayilari DUSMEDI (yukaridaki
    #   parantezli sayilar ONCE=SONRA; toplam urun baglantisi 238 = 238).
    #   ⚠️ URUN SAYACI ONCE KORDU: ilk desen goreli (`href="/urun/..."`) yazilmisti ve
    #   ON BIR sayfanin ON BIRINE de 0 dondurdu; baglantilar MUTLAK URL cikti. Sayac
    #   duzeltildi ve FAIL-LOUD pozitif kontrol eklendi (toplam 0 ise olcum GECERSIZ).
    # 🔴 KIYAS KUME FARKIYLA YAPILIR, SAYIYLA DEGIL: bir sayfa olup yerine baskasi dogsaydi
    #   TOPLAM SABIT kalirdi (mutantla kanitli, 6. tur). Kaybolan ve dogan AYRI AYRI basilir.
    # 🔴 MUTANT HEDEF KOLU ADIYLA OLDURULDU (K182: "kirmizi geldi" tek basina kanit DEGIL);
    #   mutantlar CANLI govdeye DEGIL gecici KOPYAYA uygulandi ve kosum sonunda canli
    #   dosyanin sha256'si DEGISMEDI (olculdu). Fikstur: `{"marka":"Triumph",
    #   "model":"Bonneville"}`.
    #     A  TABAN — fikstur `uyum_ogesi_sebebi()`den GECTI (sebep None) ve
    #        `marka_uyumdan_turet()` ['Triumph','Bonneville'] turetti; MaCiT'in K302'de
    #        fail-closed durdugu yol ARTIK ACIK.
    #     M1 `Triumph` kumeden CIKARILINCA fikstur RED aldi VE red metni HEDEF koldan
    #        geldi ("marka ZORUNLU ve KAPALI kumeden olmali", kume 187); geri konunca YESIL.
    #     M2 YALNIZ `Indian` cikarilinca Triumph fiksturu GECTI ve Indian fiksturu DUSTU —
    #        capa SECICI, kume tek bir kol olarak olculmuyor.
    #     K  KONTROL-MUTANT (ilgisiz: UYUM_YIL_EN_ERKEN 1900->1899) fiksturu YESIL birakti.
    # 🔴 K220 DUYARLILIK MUTANTI — BU TURDA EKLENDI (onceki turlarda YOKTU): "KAYBOLAN=0"
    #   bir NULL sonuctur ve TEK BASINA eksenin CALISTIGINI kanitlamaz. Ucuncu bir izole
    #   ROOT kuruldu ve kapali kumeye `Tiger` jetonu yazildi — `Range Rover` emsalinin
    #   BIREBIR mekanizmasi. Sonuc: mutant kosumda sitemap 35824 -> **35823**,
    #   **KAYBOLAN = 1 ve tam olarak `https://pruvo3d.com/marka/triumph/tiger/`**
    #   (30 urunluk CANLI MODEL sayfasi), DOGAN = 0. Yani eksen bu markada, bu mekanizmayla,
    #   bir model sayfasinin olumunu GERCEKTEN goruyor -> asil kosumun "KAYBOLAN = 0"
    #   hukmu ANLAMLIDIR, kor bir yesil DEGILDIR.
    "Triumph",
    # 12. tur, C grubu (2) — mimar karari 19 Eyl 2026 (cip KraL-Whitelist-HPF). Talep
    #   KUTUDAN geldi: MaCiT'in Panasonic×Thingiverse (217 aday) ve Fujifilm×Thingiverse
    #   (261 aday) partileri `hasat_ekle.py::_marka_ayristir()` -> `marka_uyumdan_turet()`
    #   yolunda fail-closed duruyordu; `Hero` ise Tamirci'nin 19 Eyl kapanisinda olcutu
    #   civilenmis 1 urunluk dusuk hacimli partisidir.
    #   SINIF: `Hero` (Hero MotoCorp, Hindistan) MOTOSIKLET URETICISIDIR, `Panasonic`
    #   (Japonya) TUKETICI ELEKTRONIGI/KAMERA ureticisidir — ikisi de EV SAHIBI marka,
    #   parca ONLARA takilir. YENI SINIF ACMAZ: motosiklet tarafinda `Aprilia`, `Ducati`,
    #   `KTM`, `Royal Enfield`, `Triumph`; elektronik tarafinda `Sony`, `Samsung`,
    #   `Kenwood`, `Pioneer`, `Anker`, `GoPro`, `Huawei` ZATEN kumede.
    #   Olculen katalog agirligi (38389 urun, tam tarama):
    #     `Hero`       marka[] TAM 0 · marka[] ALT-DIZGE 3 · uyum[].marka 0 ·
    #        uyum[].model 0 TAM (ALT-DIZGE 1) · uyum[].motor 0 · uyum[].oem 0 ·
    #        serbest metin 9
    #     `Panasonic`  BES ALANIN BESI DE 0 (TAM ve ALT-DIZGE) · serbest metin 1
    #   🔴 `Hero`da ALT-DIZGE != TAM ve AYRISMA ADIYLA kayda gecer: uc alt-dizge kaydinin
    #   UCU DE ESADDIR, hicbiri Hero markasi DEGIL — `Grand Cherokee` ×2 (Jeep) ve
    #   `Ranchero` ×1 (Ford; ayni kayit `uyum[0].model="Ranchero"` tasir, tek uyum
    #   alt-dizgesi odur). Eslesme TAM oldugu icin ucu de sozluk yoluna GIRMEZ; ayrica
    #   `model_normalize` ile de carpismazlar (`hero` != `grandcherokee` != `ranchero`).
    #   Serbest metindeki 9 kaydin tamami GoPro HERO baglanti parcasidir — serbest metin
    #   sozluk yoluna GIRMEZ, AYRI EKSEN, hukmu DEGISTIRMEZ.
    #   Kume KAPALI kalir; `UYUM_MARKA_ELENEN`de DEGIL, `URETICI_MARKA`da DEGIL,
    #   `MODEL_OLMAYAN_JETON`da DEGIL (ucu de olculdu) — elenmis jeton geri sizmaz.
    # 🔴 JETON VARYANTI OLCUMLE SECILDI — `Hero MotoCorp` DEGIL, CIPLAK `Hero`:
    #   Tamirci'nin 19 Eyl onerisi cok-kelimeli `Hero MotoCorp` idi (gerekce: ciplak
    #   `Hero` GoPro HERO basliklarina ve Cherokee/Ranchero alt-dizgesine K220 riski).
    #   IKI VARYANT DA IZOLE ROOT'ta TAM KOSULDU ve oneri OLCUMLE DUSTU:
    #     (a) K220 riski GERCEKLESMEDI — ciplak `Hero` varyantinda uretilen URL kumesi
    #         40373 = 40373, KAYBOLAN 0, DOGAN 0; menzildeki 9 canli sayfanin (GoPro ×4,
    #         Fujifilm, Jeep, Jeep/Grand Cherokee, Ford, Honda) DOKUZUNUN DA sha256'si
    #         BIREBIR ayni ve urun sayilari ONCE=SONRA (GoPro 80/99/80/19 · Jeep 15 ·
    #         Jeep/Grand Cherokee 3 · Ford 80 · Honda 80 · Fujifilm 3).
    #     (b) `Hero MotoCorp` varyanti ise 8. OLCUTTEN (BILESIK MARKA AYNASI) DUSTU:
    #         cok-kelimeli oldugu icin otorite (`UYUM_MARKA_IZINLI ∪ URETICI_MARKA`
    #         cok-kelimelileri) 19 -> 20 olur, `index.html::BILESIK_MARKA` aynasi 19'da
    #         kalir ve `model-uyelik-kapisi.py` K8 KIRMIZI yanar. OLCULDU (borusuz rc):
    #         ayni izole ROOT'ta `model-uyelik-kapisi.py` ONCE rc=0, `Hero MotoCorp`
    #         varyantinda rc=1 ("1/30 iddia KALDI"), ciplak `Hero` varyantinda rc=0.
    #         Aynayi esitlemek `index.html` yazmayi gerektirir; bu cipin menzili DISI.
    #   Yani secim gerekcesi "risk soyut" DEGIL, iki varyantin da TAM kosulmus olmasidir.
    # 🔴 UCUNCU TALEP `Fujifilm` BU TURDA GIRMEDI — SOZLUK sorunu DEGIL, VERI sorunu
    #   (`Sierra` emsali). Jeton eklenince `uyum-kapisi.py` A1 KIRMIZI yaniyor; sebep
    #   ADIYLA: `canon-ef-tilt-adaptor-eosm-fuji` kaydi `marka=["Canon","Fujifilm"]`
    #   tasirken AYNI zamanda `uyum[0].model="Fujifilm"` tasiyor — V16 sinir kurali
    #   (kapali kumedeki bir markanin yazim varyanti model/motor alanina yazilamaz)
    #   tam da bunu reddeder. OLCULDU (borusuz rc, izole ROOT): `uyum-kapisi.py` ONCE
    #   rc=0 (39/39 yesil), `Fujifilm` eklenince rc=1 (gecen 38 · kalan 1) ve KALAN
    #   iddia A1'in TEK bulgusu bu kayittir. Onarim `urunler.json` duzlemindedir
    #   (`tools/duzelt.py` ile `uyum[0].model` bosaltilir/dogru modele cevrilir) ve BU
    #   CIPIN MENZILI DISIDIR (YAPMA listesi). Kayit duzelince jeton TEK BASINA eklenebilir.
    #   Not: `/marka/fujifilm/` sayfasi CANLIDIR (3 urun) ve o sayfa bu jetona BAGLI
    #   DEGIL — `marka[]` alanindan dogar, kume degisimi onu ne dogurur ne oldurur.
    # 🔴 ESLESME TAM/EXACT'tir — ALT DIZGE/ONEK YOK: `uyum_marka_kanonik()` HAM string
    #   uyelik testi yapar (`deger not in UYUM_MARKA_IZINLI`, strip() YOK). VARSAYILMADI:
    #   34 varyant ONCE ve SONRA olculdu. ONCE hepsi RED (''); SONRA yalniz TAM formlar
    #   `"Hero"` ve `"Panasonic"` kabul edildi ve AYNEN dondu, geri kalan 32 varyant —
    #   `"hero"` · `"HERO"` · `"Hero MotoCorp"` · `"HeroMotoCorp"` · `"Hero-MotoCorp"` ·
    #   `" Hero MotoCorp"` · `"Hero MotoCorp "` · `"Hero  MotoCorp"` ·
    #   `"Hero MotoCorp Splendor"` · Kiril homoglifli `"Hero MotoCorp"` ·
    #   `"panasonic"` · `"PANASONIC"` · `"Panasonic Lumix"` · `"PanasonicLumix"` ·
    #   `"Panasonic-"` · `" Panasonic"` · `"Panasonic "` · homoglifli `"Panasonic"` ve
    #   Fujifilm ailesinin 14 formu — REDDEDILDI.
    # 🔴 IZOLASYON: `build.py --cikti-kok` KULLANILMADI (7. turda olculen sizinti —
    #   marka_model/landing/kategori_hub `ctx["ROOT"]`e yazar ve gitignore yuzunden
    #   `git status` TEMIZ kalir, sizinti GORUNMEZ). Izolasyon `git archive HEAD` ile
    #   AYRI ROOT kopyalari kurularak saglandi, build.py ORADAN kosuldu (log
    #   `CIKTI_KOK=<izole ROOT> (varsayilan)`, yonlendirme YOK). Izolasyonun UC olcusu de
    #   TUTTU: (1) sitemap `loc` 40373 ile fiziksel `index.html` dizini 40378 arasindaki
    #   fark 5'tir ve BESI DE sitemap'e bilerek girmeyen landing sayfasidir
    #   (`loc − fiziksel = 0`, yani her URL'in fiziksel karsiligi VAR); (2) izole ONCE
    #   kosumu CANLI `sitemap.xml`in loc sayisini (40373) BIREBIR yeniden uretti;
    #   (3) kaynak agacta `/marka/` dizini HIC OLUSMADI (olculdu: dizin YOK).
    # 🔴 KIYAS KUME FARKIYLA YAPILIR, SAYIYLA DEGIL: kaybolan ve dogan AYRI basilir
    #   (sayi-only kiyas bir sayfanin olup yerine baskasinin dogmasini GORMEZ).
    # 🔴 K220 DUYARLILIK MUTANTI — "KAYBOLAN = 0" bir NULL sonuctur, TEK BASINA eksenin
    #   CALISTIGINI kanitlamaz. Dorduncu bir izole ROOT kuruldu ve kapali kumeye
    #   `Grand Cherokee` jetonu yazildi (`Range Rover`/`Tiger` emsalinin BIREBIR
    #   mekanizmasi: `marka_model_build.py:471` kapali kumeyi normalize edip MODEL
    #   jetonunu REDDEDER). Sonuc: sitemap 40373 -> **40372**, **KAYBOLAN = 1 ve tam
    #   olarak `https://pruvo3d.com/marka/jeep/grand-cherokee/`** (3 urunluk CANLI MODEL
    #   sayfasi), DOGAN = 0. Yani eksen bu katalogda, bu mekanizmayla bir model
    #   sayfasinin olumunu GERCEKTEN goruyor -> asil kosumun "KAYBOLAN = 0" hukmu
    #   ANLAMLIDIR, kor bir yesil DEGILDIR. Mutant CANLI govdeye DEGIL izole kopyaya
    #   uygulandi; canli `tools/arama.py` mutant kosumlarindan ETKILENMEDI.
    "Hero", "Panasonic",
    # 13. tur, C grubu (1) — mimar karari 21 Eyl 2026 (cip KraL-Whitelist-Fujifilm).
    #   Bu jeton 12. turun UCUNCU talebiydi ve o turda SOZLUK gerekcesiyle DEGIL, VERI
    #   kusuru yuzunden GIRMEDI (yukarida ADIYLA yazili). Kusur giderildi: 19 Eyl
    #   `16a4489f5` commit'i `canon-ef-tilt-adaptor-eosm-fuji` kaydini duzeltti.
    #   SINIF: `Fujifilm` (Japonya) FOTOGRAF MAKINESI/OPTIK ureticisidir — EV SAHIBI
    #   marka, uretilen parca (lens adaptoru, kapak, braket) ONA takilir. YENI SINIF
    #   ACMAZ: `Canon`, `Nikon`, `Sony`, `Panasonic`, `GoPro`, `Yunteng` ZATEN kumede.
    #   Olculen katalog agirligi (38609 urun, tam tarama):
    #     `Fujifilm`  marka[] TAM 0 · uyum[].marka TAM 0 · uyum[].model TAM 0 ·
    #        baslik TAM-YAZIM alt-dizge 3 · aciklama TAM-YAZIM alt-dizge 4
    #   🔴 SPEC'TEKI "baslik 6 · aciklama 8" SAYILARI BUYUK-KUCUK DUYARSIZ `fuji`
    #   olcumudur (KOMSU jetonlari da sayar), TAM-YAZIM `Fujifilm` olcumu DEGIL. Iki
    #   olcum de bu turda yeniden kosuldu ve IKISI DE birebir dogrulandi (3/4 ve 6/8);
    #   eksen ADIYLA ayrildi ki bir sonraki tur ayni sayiyi yanlis eksene BAGLAMASIN.
    #   Kume KAPALI kalir; `UYUM_MARKA_ELENEN`de DEGIL, `URETICI_MARKA`da DEGIL,
    #   `MODEL_OLMAYAN_JETON`da DEGIL (ucu de olculdu) — elenmis jeton geri sizmaz.
    # 🔴 KOMSU JETONLAR YUTULMADI — BU TURUN ASIL RISKI, OLCULDU: katalogda `Fujinon`
    #   (4 jeton / 2 kayit), `Fujica` (2 jeton / 1 kayit), `Fujitsu` (1 jeton / 1 kayit)
    #   GECER ve UCU DE AYRI markadir. Eslesme TAM/EXACT'tir, alt dizge/onek YOK:
    #   `uyum_marka_kanonik()` HAM string uyelik testi yapar, `marka_jetonu_mu()`
    #   normalize edip TAM uyelik bakar, `altkategori-sinifla.py::_MARKA_RE` ise
    #   `(?<![a-z0-9])fujifilm(?![a-z0-9])` ile IKI YANDAN capalidir — `fujinon` /
    #   `fujica` / `fujitsu` dizgeleri `fujifilm`i ICERMEZ, yutulma YOLU YOK.
    #   VARSAYILMADI: dort kaydin DORDU DE ONCE/SONRA kosuldu, `marka` ciktisi ve
    #   arama sonucu BIREBIR ayni kaldi.
    # 🔴 YAZIM VARYANTI REDDI OLCULDU: `FujiFilm` · `FUJIFILM` · `fujifilm` · `Fuji` ·
    #   `Fujinon` · `Fujica` · `Fujitsu` · `Fujifilm X` · `FujifilmX` · `Fujifilm-` ·
    #   ` Fujifilm` · `Fujifilm ` · Kiril homoglifli `Fujifilm` — ONCE hepsi RED,
    #   SONRA da hepsi RED; yalniz KANONIK `Fujifilm` kabul edildi ve AYNEN dondu.
    # 🔴 8. OLCUT (BILESIK MARKA AYNASI): `Fujifilm` TEK KELIMEDIR -> otoritenin
    #   cok-kelimeli uye sayisi DEGISMEZ, `index.html::BILESIK_MARKA` aynasi
    #   TETIKLENMEZ. VARSAYILMADI, OLCULDU: `model-uyelik-kapisi.py` ONCE rc=0,
    #   SONRA rc=0 ve cok-kelimeli uye sayisi 19 = 19.
    # 🔴 K220 MENZILI CANLI SITEMAP'TEN OLCULDU (varsayilmadi): 21 Eyl canli
    #   `sitemap.xml` (40592 loc) cekildi; `fuji` gecen TEK URL sinifi 5 adet `/urun/`
    #   sayfasidir, `/marka/fujifilm/` hub'i ve HICBIR model alt yolu CANLIDA YOKTUR.
    # 🔴 ONEMLI AYRIM — 12. TURUN "`/marka/fujifilm/` CANLIDIR (3 urun)" NOTU ARTIK
    #   GECERSIZDIR ve sebebi BU CIP DEGILDIR: o sayfa `marka[]` alanindan doguyordu;
    #   19 Eyl `16a4489f5` commit'i (mesaji YALNIZ `uyum[0].model temizlendi` der)
    #   AYNI kayittan `marka` dizisindeki `"Fujifilm"`i DE dusurdu
    #   (`['Canon','Fujifilm']` -> `['Canon']`), boylece katalogda `marka[]` TAM
    #   `Fujifilm` 1 -> 0 oldu ve hub SONDU. Bu bir VERI kalemidir (MaCiT duzlemi),
    #   sozluk kalemi DEGIL; jeton eklemek onu ne geri getirir ne daha da bozar.
    # 🔴 IZOLASYON: `build.py --cikti-kok` KULLANILMADI (7. turda olculen sizinti).
    #   Izolasyon `git archive HEAD` ile AYRI ROOT kopyalari kurularak saglandi, build.py
    #   ORADAN kosuldu (log `CIKTI_KOK=<izole ROOT> (varsayilan)`, yonlendirme YOK).
    #   UC olcu de TUTTU: (1) kaynak agacta `/marka` `/kategori` `/urun` `sitemap.xml`
    #   `index.built.html` HIC OLUSMADI; (2) `git status` ONCE ve SONRA TEMIZ;
    #   (3) 🔴 izole ONCE kosumu CANLI sitemap'i SAYIYLA DEGIL KUME OLARAK yeniden
    #   uretti: canli 40592 loc vs izole-ONCE 40592 loc, KAYBOLAN 0 ve DOGAN 0 —
    #   yani olcum duzenegi uretimi BIREBIR modelliyor (bu tur EKLENEN olcu).
    # 🔴 5. OLCUT — URL KUMESI (kume farkiyla, sayi kiyasi DEGIL): izole ONCE 40592 =
    #   izole SONRA 40592, **KAYBOLAN 0 · DOGAN 0**.
    # 🔴 6. OLCUT — ICERIK sha256. Menzil HIPOTEZINE GUVENILMEDI: "menzil" diye bir
    #   alt kume secilmedi, URETILEN TUM YUZEY tarandi (41822 dosya = 41822 dosya,
    #   kaybolan 0 / dogan 0). Icerigi farkli dosya SADECE 13'tur ve 13'u de YAYIN
    #   DISIDIR: `tools/arama.py` (bu turun kendi edit'i) + 12 adet
    #   `tools/__pycache__/*.pyc` (yorumlayici onbellegi; kaynak mtime'i gomer).
    #   **YAYINLANAN SAYFA ICERIGI DEGISIMI = 0** — `sitemap.xml`, `index.html`,
    #   `index.built.html`, merchant feed ve 40592 URL'in HEPSI BIREBIR ayni.
    #   Menzildeki 10 sayfa AYRICA ADIYLA sha'landi (5 fuji `/urun/` + 3 komsu kayit
    #   `/urun/` + `/marka/canon/` + `/marka/subaru/`): ONUNUN DE sha256'si BIREBIR.
    # 🔴 K220 DUYARLILIK MUTANTI — "KAYBOLAN = 0" bir NULL sonuctur, TEK BASINA eksenin
    #   CALISTIGINI kanitlamaz (bu turda menzil ZATEN bostu, o yuzden mutant SART).
    #   Ucuncu bir izole ROOT kuruldu ve kapali kumeye `Grand Cherokee` yazildi
    #   (`Range Rover` emsalinin BIREBIR mekanizmasi). Sonuc: 40592 -> **40591**,
    #   **KAYBOLAN = 1 ve tam olarak `https://pruvo3d.com/marka/jeep/grand-cherokee/`**,
    #   DOGAN = 0. Yani eksen bu katalogda bir model sayfasinin olumunu GERCEKTEN
    #   goruyor -> asil kosumun "KAYBOLAN 0" hukmu ANLAMLIDIR, kor bir yesil DEGILDIR.
    #   Mutant CANLI govdeye DEGIL izole kopyaya uygulandi.
    # 🔴 3. OLCUT — KAPILAR ONCE=SONRA (borusuz rc): `uyum-kapisi.py` ONCE rc=0
    #   (YESIL, gecen 39 · kalan 0) = SONRA rc=0 (YESIL, gecen 39 · kalan 0);
    #   `k302-marka-kabul-kapisi.py` ONCE rc=0 = SONRA rc=0 (A1-A5+KONTROL+M1+M2 ve
    #   KONTROL-MUTANT=YESIL, ikisinde de AYNI); `model-uyelik-kapisi.py` ONCE rc=0
    #   (30/30) = SONRA rc=0 (30/30). Gecen sayisi HICBIRINDE DUSMEDI.
    "Fujifilm",
    # 14. tur, C grubu (5) — MaCiT istegi 26 Eyl 2026 (kamera hatti verimi dustu; cip
    #   KraL-Whitelist-Kamera5-26Eyl). Oncelik sirasi Pentax -> Olympus -> Leica ->
    #   Blackmagic -> Insta360; BESI DE olcumden gecti, hicbiri ELENMEDI.
    #   SINIF: besi de FOTOGRAF/VIDEO KAMERASI ureticisidir — EV SAHIBI marka, uretilen
    #   parca (lens adaptoru, govde kapagi, kafes, montaj) ONA takilir. YENI SINIF ACMAZ:
    #   `Canon`, `Nikon`, `Sony`, `Panasonic`, `Fujifilm`, `GoPro` ZATEN kumede.
    #   KANONIK YAZIM: `Blackmagic` (sirketin tam adi `Blackmagic Design`, cok-kelimeli
    #   varyant BILESIK_MARKA aynasini tetiklerdi -> ciplak tek kelime secildi, 12. tur
    #   `Hero` emsali); `Insta360` rakamla biter, TEK jetondur (`Insta 360` DEGIL).
    #   Olculen katalog agirligi (38829 urun, tam tarama; TAM-YAZIM, buyuk-kucuk DUYARLI):
    #     `Pentax`     marka[] 0 · uyum[].marka 0 · uyum[].model 0 · baslik 4 · aciklama 7
    #     `Olympus`    marka[] 0 · uyum[].marka 0 · uyum[].model 0 · baslik 7 · aciklama 13
    #     `Leica`      marka[] 0 · uyum[].marka 0 · uyum[].model 0 · baslik 10 · aciklama 13
    #     `Blackmagic` marka[] 0 · uyum[].marka 0 · uyum[].model 0 · baslik 0 · aciklama 0
    #                  (katalogdaki TEK gecis `BlackMagic` yazimidir: 1 kayit, baslik+aciklama)
    #     `Insta360`   marka[] 0 · uyum[].marka 0 · uyum[].model 0 · baslik 10 · aciklama 10
    #   uyum[].model/motor/oem icinde BES jetonun ve komsularinin ci alt-dizgesi: 0 kayit.
    #   Kume KAPALI kalir; besi de `UYUM_MARKA_ELENEN`de, `URETICI_MARKA`da ve
    #   `MODEL_OLMAYAN_JETON`da DEGIL (uc kume, tam ve buyuk-kucuk duyarsiz, OLCULDU).
    # 🔴 KOMSU JETONLAR YUTULMADI — OLCULDU (tam-yazim katalog agirligi, baslik/aciklama):
    #   `Olympia` 0/0 · `Leitz` 1/2 · `Pentacon` 3/4 · `Insta` (tam kelime) 1/1 ·
    #   `Instax` marka[] 18 + uyum[].model 18 (Fujifilm modelleri: `Instax`, `Instax Mini`,
    #   `Instax Square` ... — CANLI `/marka/fujifilm/instax*/` sayfalari bunlardan doger).
    #   Eslesme TAM/EXACT: `uyum_marka_kanonik()` HAM uyelik, `marka_varyanti_sebebi()`
    #   normalize TAM uyelik (`instax` != `insta360`), `altkategori-sinifla.py::_MARKA_RE`
    #   iki yandan capali. `markasiz()` ONCE=SONRA: `Olympia typewriter`, `Leitz focotar`,
    #   `Pentacon six`, `Insta story`, `Instax Mini 12` cumlelerinin ciktisi BIREBIR ayni;
    #   yalniz bes kanonik jeton silinmeye BASLADI (beklenen).
    # 🔴 YAZIM VARYANTI REDDI OLCULDU (jeton basina 11-14 form, toplam 64): buyuk/kucuk
    #   (`PENTAX`/`pentax`/`PenTax`, `BlackMagic`, `INSTA360` ...), bas/son bosluk, `-`
    #   soneki, bosluklu (`Black Magic`, `Insta 360`), komsu (`Olympia`, `Leitz`,
    #   `Pentacon`, `Insta`, `Instax`), ek-kelime (`Leica M`, `Olympus OM`, `Pentax K`,
    #   `Blackmagic Design`, `Insta360 X3`) ve Kiril homoglifli yazimlar (jeton basina
    #   2, P/O/e/a/I harfi Kiril) — ONCE hepsi RED; SONRA yalniz KANONIK bes
    #   form KABUL ve AYNEN dondu, geri kalan 59 form RED.
    # 🔴 8. OLCUT (BILESIK MARKA AYNASI): besi de TEK KELIME -> `model-uyelik-kapisi.py`
    #   K8 ONCE ayna=19 otorite=19 = SONRA 19=19; kapi ciktisi ONCE/SONRA BAYT BAYT ayni.
    # 🔴 K220 MENZILI CANLI SITEMAP'TEN OLCULDU: 26 Eyl canli `sitemap.xml` 40845 loc;
    #   bes jeton + `leitz`/`pentacon` gecen 29 URL'in 29'u da `/urun/` sayfasidir; komsu
    #   `instax` ayrica 3 CANLI model sayfasi dogurur (`/marka/fujifilm/instax*/`, jetonla
    #   bagi yok, SONRA'da da DURUYOR). `/marka/<x>/pentax|olympus|leica|blackmagic|insta360/`
    #   model yolu ve bu adlarla hub CANLIDA YOK -> menzil BOS. Bos cikmasina RAGMEN 5+6
    #   kosuldu ve duyarlilik mutanti SART sayildi.
    # 🔴 IZOLASYON: `build.py --cikti-kok` KULLANILMADI; `git archive HEAD` ile uc AYRI
    #   ROOT (scratchpad) kuruldu, build.py ORADAN kosuldu (log `CIKTI_KOK=<ROOT>
    #   (varsayilan)`); kaynak agacta uretim dizini OLUSMADI, `git status` yalniz bu
    #   dosya. Izole ONCE, CANLI sitemap'i KUME olarak yeniden uretti: 40845 = 40845,
    #   KAYBOLAN 0 · DOGAN 0.
    # 🔴 5. OLCUT — URL KUMESI: izole ONCE 40845 = izole SONRA 40845, KAYBOLAN 0 · DOGAN 0.
    # 🔴 6. OLCUT — ICERIK sha256, TUM uretilen yuzey: 42089 = 42089 dosya, icerigi farkli
    #   13 dosyanin 13'u YAYIN DISI (`tools/arama.py` + 12 `tools/__pycache__/*.pyc`).
    #   **YAYINLANAN SAYFA ICERIGI DEGISIMI = 0** (menzildeki 29 canli URL dahil).
    #   Bu yorum blogu SONRA kosumundan sonra yazildi; kosulan dosya ile commit'lenen
    #   dosyanin `ast.dump`'i BIREBIR ayni (yorum disi degisim 0, OLCULDU).
    # 🔴 K220 DUYARLILIK MUTANTI (ayri izole ROOT, kapali kumeye `Grand Cherokee`):
    #   40845 -> 40844, KAYBOLAN = 1 = `/marka/jeep/grand-cherokee/`, DOGAN 0 -> eksen
    #   bu katalogda model sayfasi olumunu GORUYOR; asil "KAYBOLAN 0" kor yesil DEGIL.
    # 🔴 3. OLCUT — KAPILAR ONCE=SONRA (borusuz rc): `uyum-kapisi.py` rc=0 39/0 = rc=0
    #   39/0 (fark YALNIZ kume boyu metni 191->196, 52->57); `k302-marka-kabul-kapisi.py`
    #   rc=0 = rc=0 (A1-A5+KONTROL+M1+M2+KONTROL-MUTANT, cikti BAYT BAYT ayni);
    #   `model-uyelik-kapisi.py` rc=0 30/30 = rc=0 30/30. Ek: `altkategori-sinifla-test`
    #   rc=0 145/0 · `marka-uyelik-test` rc=0 · `marka-arama-d1-test` rc=0 56/0.
    "Pentax", "Olympus", "Leica", "Blackmagic", "Insta360",
    # 15. tur, A grubu (1) — BaBa hukmu 22 Eki 2026 20:5x (MaCiT MG dilim M1, thingiverse
    #   25, bu jetonu bekliyordu). SINIF: OTOMOBIL marque'i (MGB/Midget/MGF/ZS/HS/MG4) —
    #   EV SAHIBI, parca ONA takilir; `Rover`, `Mini`, `Vauxhall` ile ayni sinif.
    #   KANONIK YAZIM `MG`; `MG Motor`/`MG Rover`/`mg`/`Mg`/`M.G.`/Kiril `МG` RED (takma ad
    #   BILESIK_MARKA_KANONIK'e GIRMEDI: katalogda `MG Motor` 0 kayit -> buyume kuralinin
    #   FAYDA ekseni 0, tablo TEK TOHUM kalir).
    #   🔴 `DS` AYNI HUKUMDE ISTENDI, BU TURDA GIRMEDI — OLCULDU: `DS` kumeye girince
    #   `marka_varyanti_sebebi("model", "DS")` klasik Citroen DS (1955–75, gercek Citroen
    #   modeli) kayitlarini REDDEDIYOR -> uyum-kapisi A1 7 ihlal + model-uyelik K19
    #   "envanterde var uretimde yok=['Citroen|ds']" = CANLI `/marka/citroen/ds/` OLUR.
    #   Cozum (kapali `("Citroen","DS")` cift istisnasi) bes cagri noktasina yayiliyor
    #   (uyum_ogesi_sebebi + marka_model_build x2 + cip-indeks x2 + model-uyelik ekseni);
    #   AYRI dalda gelir.
    #   Olculen katalog agirligi (41379 urun; TAM yazim, kelime sinirli): marka[] 1 ·
    #   uyum[].marka 0 -> 1 · uyum[].model 1 -> 0 · baslik 1 · aciklama 3.
    #   VERI DUZELTMESI (ayni commit, `duzelt.py`): `opel-c20ne-rover-mg-gaz-kelebe-i-
    #   adapt-r-55mm` uyum `{"marka":"Rover","model":"MG"}` -> `{"marka":"Rover"},
    #   {"marka":"MG"}` (MG Rover'in modeli DEGIL, marque'tir); `marka` turetimi AYNI
    #   (`["Opel","Rover","MG"]`). Duzeltilmeseydi bu kayit V16 sinirinda RED olurdu.
    #   `markasiz()` iki harfli jeton: `nrm` kucuk harfe indirdigi icin `5 mg` birimi de
    #   silinir — OLCULDU: tum katalogda metni degisen 3 urun, ALT KATEGORI SINIFI DEGISEN
    #   0/41379 (`siniflandir_toplu` ONCE/SONRA). `MGB`/`MG4`/`SMG`/`IMG` capali, YUTULMAZ.
    #   Kabul: `tools/mg-marka-kabul-kapisi.py` (A1-A4 + KONTROL + M1/M2/KONTROL-MUTANT,
    #   kirmizi kume beyana ESIT); uyum-kapisi 39/39 · k302 rc=0 · model-uyelik 30/30
    #   (cikti ONCE=SONRA bayt bayt) · cip-indeks 129/129 · altkategori 145/0.
    "MG",
    # 16. tur, A grubu (1) — ayni BaBa hukmunun (22 Eki 20:5x) ikinci yarisi: `DS` (DS
    #   Automobiles, 2014'ten beri ayri marque; DS3/DS4/DS7/DS9). 15. turda OLCULEN engel
    #   (klasik Citroen DS'nin V16 + model ureteci yolundan olmesi) KAPALI cift istisnasiyla
    #   kaldirildi: `MARKA_ADLI_MODEL_IZINLI = {("Citroen", "DS")}`, tek okuyucu
    #   `marka_adli_model_mi()` (uyum_ogesi_sebebi) + `marka_model_build.MARKA_ADLI_MODEL`
    #   (marka_jetonu_mu'ya `marka` baglami: uretec x2 + cip-indeks x2 + cip-indeks-test);
    #   model-uyelik (a) ekseni tabloyu BAGIMSIZ okur. CANLI `/marka/citroen/ds/` 12 urunle
    #   ONCE=SONRA ayni.
    #   KANONIK YAZIM `DS`; `ds`/`Ds`/`D.S.`/`DS Automobiles`/Kiril `DЅ` RED (takma ad
    #   BILESIK tabloya GIRMEDI: `DS Automobiles` 0 kayit, FAYDA ekseni 0).
    #   VERI DUZELTMESI (ayni commit, `duzelt.py`): DS'yi MARKA olarak anan 2 kayit —
    #   `peugeot-citroen-ds-uyumlu-n-cam-vin-numaras-kapat-c` ("Peugeot, Citroen ve DS
    #   modelleri") `Citroen|DS` -> `{"marka":"DS"}`; `citroen-peugeot-ds-uyumlu-silecek-
    #   klipsi` `Peugeot|DS` (zaten MODEL_OLMAYAN cift) -> `{"marka":"DS"}`; `marka`
    #   turetimi AYNI. Sonuc: `Peugeot|DS` deny kovasi (3 urun, yayimsizdi) ERIDI, urunleri
    #   Peugeot marka listesinde (kaybolan 0) -> `Citroen|ds` artik CAPRAZ cift degil ve
    #   ROZET_CAPRAZ_IZINLI'den CIKTI (69 -> 68, iki imza kapinin hesabiyla).
    #   Olculen katalog agirligi (41379; TAM yazim, kelime sinirli): marka[] 12 ·
    #   uyum[].marka 0 -> 2 · uyum[].model 6 -> 4 (klasik Citroen DS) · baslik 15 ·
    #   aciklama 18. `markasiz()`: metni degisen 18 urun, ALT KATEGORI SINIFI DEGISEN
    #   0/41379; `DS3`/`3DS`/`DS18B20` capali, YUTULMAZ; `Nintendo DS` metni katalogda 0.
    #   Kabul: `tools/ds-marka-kabul-kapisi.py` (A1-A5 + KONTROL + M1/M2/M3/KONTROL-MUTANT,
    #   kirmizi kume beyana ESIT; M3 sayfa uretecini mutant arama ile YENIDEN yukler).
    "DS",
    # 17. tur (23 Eki 2026) — BaBa hukmu (23 Eki 11:1x), MaCiT KY1 sikinti. Iki jeton:
    #   `Kymco` (motosiklet/scooter/ATV URETICISI: skuteri, jant, kontak anahtari kapağı,
    #   hava emiş manifoldu ONA takilir — sinif emsali kumede ZATEN var: `Honda` (876),
    #   `Yamaha` (888), `Piaggio` (888), `SYM` (14. tur), `Triumph` (11. tur), `Hero` (12.
    #   tur). Bu ek YENI BIR SINIF ACMAZ, yarim kalmis sinifi TAMAMLAR — `Kymco` motorda
    #   ureticidir, parca ONUN aracina gider.)
    #   `RKS` (motosiklet/scooter markasi; ayni sinif). OLCULDU: katalogda 0 kayit — yani
    #   bu jeton **sifir agirlikla** girdi (11. tur `SYM`/`Zero` ile ayni olcut, bkz. 1129).
    #   Yine de kumeye alinir: kural, agirligi degil EV SAHIBI olup olmadigi.
    #   Olcut ayrica 8. olcut (bilesik marka aynasi): `Kym`/`Kymco Motor`/`RKS` onekleri
    #   KATALOGDA YOK (olculdu, kelime sinirli: 0) — hicbir jeton yutulmuyor.
    #   OLCULEN katalog agirligi (41.472 urun; TAM yazim, kelime sinirli):
    #     `Kymco` — marka[] 24 · uyum[].marka 0 · uyum[].model 0 · baslik 24 · aciklama 24.
    #       marka[] ornek: `kymco-agility-50-2t-hava-emi-manifoldu-tuning`,
    #       `kymco-atv-jant-g-bek-kapa-hubcap`, `kymco-scooter-kontak-anahtarl-kapa-2004`
    #       (marka[] TAM yazimla `Kymco`; `uyum` bu 24 kayitta NULL — veri KATEGORISI degil,
    #       uyum tablosu zaten bos).
    #     `RKS` — marka[] 0 · uyum[].marka 0 · uyum[].model 0 · baslik 0 · aciklama 0.
    #   YAZIM varyantlari OLCULDU (kelime sinirli, butun alanlar): `kymco` 24 (AYNI 24
    #   kayit — buyuk/kucuk duyarsiz ayni kume degil, hepsi `Kymco` yazimiyla duruyor) ·
    #   `KYMCO` 0 · `Kymco Motor` 0 · `KYM` 0 · `Kym` 0 · `RKS` 0. KANONIK YAZIM `Kymco` /
    #   `RKS`; takma ad BILESIK tabloya GIRMEDI (`Kymco Motor` 0 kayit, FAYDA ekseni 0).
    #   CAPRAZ: `Honda|Kymco` **katalogda YOK** (olculdu, uyum[].model == "Kymco" 0 kayit)
    #   -> kapatilan istisna tablosu BOS kalir, `Honda` alttan gelen marka olarak degil,
    #   `Kymco` model olarak REDDEDILIR (marka/model siniri).
    #   KUME KAPALI KALIR: ikisi de yalnizca BU kumeye ve UYUM_MARKA_MIMAR_EKI'ne girer,
    #   yargilanmis bolumleme (izinli−eki / uretici−eki / elenen) DEGISMEZ -> S2 aritmetigi
    #   (UYUM_MARKA_ONERI_SAYISI=169) ve UYUM_MARKA_YARGI_IMZA AYNEN korunur.
    #   Kabul: `tools/moto-marka-kabul-kapisi.py` (A1-A4 + KONTROL + M1/M2/KONTROL-MUTANT,
    #   kirmizi kume beyana ESIT).
    "Kymco", "RKS",
    # 18. tur (25 Eki 2026) — BaBa hukmu (24 Eki 22:1x tik 126 + 23:4x tik 129), MaCiT
    #   22:04 talebi (Voge ekle `marka ayristirma kusuru ... top-level marka BOS (K302)`).
    #   Dort jeton, hepsi motosiklet URETICISI (17. turun `Kymco`/`RKS` sinifi; yeni sinif
    #   ACILMAZ): `Voge` · `Keeway` · `Benelli` · `TVS`.
    #   OLCULEN katalog agirligi (41.227 urun; TAM yazim):
    #     `Benelli` — marka[] 13 · uyum[].marka 0 · uyum[].model 0 · baslik 13
    #       (ornek `benelli-trk-502-givi-depo-kilit-sistemi-halkas`, `benelli-tnt-135-plaka-
    #       braketi`; `uyum` bu 13 kayitta NULL).
    #     `Voge` · `Keeway` · `TVS` — her alanda 0 (sifir agirlikla girer; 11. tur `SYM`/
    #       `Zero` olcutu: kural agirlik degil EV SAHIBI olup olmamak).
    #   Dort jetonun hicbiri arama.py'nin baska bir kumesinde, BILESIK tablosunda ya da
    #   UYUM_MARKA_ELENEN'de YOK (olculdu, buyuk/kucuk duyarsiz).
    #   🔴 TALEPTEKI BESINCI JETON `MV Agusta` BU TURDA GIRMEDI (olculdu): cok kelimeli
    #   uye index.html `BILESIK_MARKA` aynasina da yazilmak ZORUNDA (model-uyelik-kapisi
    #   K8: "aynada eksik=['MV Agusta']"); o yuzey ayri kalem, ayna ile BIRLIKTE girer -> 19. turda girdi.
    #   KUME KAPALI KALIR: dordu de yalnizca BU kumeye ve UYUM_MARKA_MIMAR_EKI'ne girer;
    #   FARK (izinli − eki) 139 SABIT, S2 aritmetigi ve UYUM_MARKA_YARGI_IMZA AYNEN.
    #   Kabul: `tools/moto-marka5-kabul-kapisi.py` (A1-A4 + KONTROL + M1/M2/KONTROL-MUTANT).
    "Voge", "Keeway", "Benelli", "TVS",
    # 19. tur (25 Eki 2026) — BaBa tik 143/144: 18. turda ayna yuzunden GIRMEYEN `MV Agusta`
    #   (motosiklet URETICISI, ayni sinif). Cok kelimeli uye -> index.html `BILESIK_MARKA`
    #   aynasina AYNI dalda girdi (model-uyelik-kapisi K8: ayna 20 = otorite 20).
    #   OLCULEN katalog agirligi (40.903 urun): marka[] 0 · uyum 0 · baslik 1; `MV`/`Agusta`
    #   tek basina marka[]'da 0 -> hicbir jeton yutulmuyor. FARK 139 SABIT.
    #   Kabul: `tools/moto-marka5-kabul-kapisi.py` (A1 + A3 + M3).
    "MV Agusta",
    # 20. tur, C grubu (2) — BaBa tik 170/172 (25 Eki 2026): MaCiT FAZ A hasadi (`hasat_ekle`
    #   uyum fail-closed takildi). Ikisi de TANINMIS_MARKALAR'da ZATEN var (index.html beyaz
    #   esya / tasima satirlari); kume yalniz `uyum` evrenini acar. SINIF: EV SAHIBI —
    #   `Beko` beyaz esya/kahve makinesi ureticisi (parca makineye TAKILIR; `Krups`/`DeLonghi`
    #   C grubu emsali) · `Thule` tavan/bisiklet tasiyici sistemi ureticisi (adaptor, takoz,
    #   uc kapagi TASIYICIYA takilir; `GoPro` aparat emsali).
    #   OLCULEN katalog agirligi (40.919 urun; TAM yazim):
    #     `Beko`  — marka[] 2 · uyum[].marka 0 · baslik 1 (`kahve-beko-espresso-makinesi-ek-su-
    #       haznesi-6545293`, `kahve-makinesi-disli-seti`).
    #     `Thule` — marka[] 3 · uyum[].marka 0 · baslik 16 (`thule-ve-citroen-uyumlu-portbagaj-
    #       anahtar`, `bisiklet-thule-squarebar-uc-kapagi` ...).
    #   Yazim varyanti (BEKO/THULE/...) katalogda 0 -> uyum B4 capasi KAYMAZ (olculdu, jq).
    #   Iki jeton arama.py'nin baska hicbir kumesinde YOK (buyuk/kucuk duyarsiz). FARK 139 SABIT.
    #   Kabul: `tools/ev-marka-kabul-kapisi.py` (A1-A4 + KONTROL + M1/M2/KONTROL-MUTANT).
    "Beko", "Thule",
    # 21. tur (2) — BaBa tik 201 (C) / 201b (26 Eki 2026): MaCiT hasadi (Lada 7 urun + NIU 12
    #   urun bekliyor; `hasat_ekle` uyum fail-closed takildi). SINIF: ARAC URETICISI — `Lada`
    #   otomobil markasi (TANINMIS_MARKALAR'da ZATEN var, sayfa evreninde) · `NIU` elektrikli
    #   scooter/motosiklet ureticisi (TANINMIS'te YOK; veri inince sayfa/taban yargisi ayrica).
    #   OLCULEN katalog agirligi (40.925 urun; TAM yazim):
    #     `Lada` — marka[] 1 · uyum[].marka 0 · baslik 1 (`lada-largus-dacia-ve-renault-...`).
    #     `NIU`  — marka[] 0 · uyum[].marka 0 · baslik 0 (veri MaCiT'te, sozluk inince gelir).
    #   Yazim varyanti (LADA/lada/Niu/niu) katalogda 0 -> uyum B4 capasi KAYMAZ (olculdu, jq).
    #   Iki jeton arama.py'nin baska hicbir kumesinde YOK (buyuk/kucuk duyarsiz). FARK 139 SABIT.
    #   Kabul: `tools/sozluk21-marka-kabul-kapisi.py` (A1-A4 + KONTROL + M1/M2/KONTROL-MUTANT).
    "Lada", "NIU",
    # 22. tur — BaBa tik 258 (C) (27 Eki 2026): MaCiT esik-alti dalgalari (Geo 3 urun hazir,
    #   `hasat_ekle` uyum fail-closed takildi = K302 sozluk boslugu, politika DEGIL; 7 marka
    #   2→3 dalgasi icin). SINIF: `Geo` GM marque'i (Tracker/Metro; MODEL_OLMAYAN_JETON'da
    #   yalniz SAYFA ekseninde, uyuma dokunmaz) · `Ducabike` motosiklet aksesuar ureticisi ·
    #   `Ronal` jant ureticisi · `Tekonsha` romork fren kontrol ureticisi · `Bayliner` tekne
    #   ureticisi · `CTEK` aku sarj cihazi ureticisi · `Cuisinart` mutfak aleti ureticisi ·
    #   `OutIn` tasinabilir espresso makinesi ureticisi.
    #   OLCULEN katalog agirligi (40.957 urun, ES3 ucu; TAM yazim, jq):
    #     `Geo` marka[] 5 · `Ducabike` 2 · `Ronal` 2 · `Tekonsha` 2 · `Bayliner` 2 · `CTEK` 2 ·
    #     `Cuisinart` 2 · `OutIn` 2 — uyum[].marka HEPSINDE 0 (fail-closed tam bu yuzden).
    #   Sekiz jeton bu kumede ve UYUM_MARKA_MIMAR_EKI'de YOKTU; `Geo` disinda arama.py'nin
    #   baska hicbir kumesinde YOK (buyuk/kucuk duyarsiz). FARK 139 SABIT.
    #   Kabul: `tools/sozluk22-marka-kabul-kapisi.py` (A1-A4 + KONTROL + M1/M2/KONTROL-MUTANT).
    "Geo", "Ducabike", "Ronal", "Tekonsha", "Bayliner", "CTEK", "Cuisinart", "OutIn",
    # 23. tur — BaBa tik 275 (28 Eki 2026): MaCiT jetonsuz havuzu (`sozluk23-jetonsuz-markalar`
    #   60 tek urunlu marka; `hasat_ekle` uyum fail-closed = K302 sozluk boslugu). SINIF: hepsi
    #   katalogda `marka[]`de 1 kayitla duran URUN/AKSESUAR markasi (kahve/mutfak aleti, jant,
    #   motosiklet aksesuari, kamera, marin, elektronik); uyum[].marka hepsinde 0.
    #   OLCULDU (41.057 urun): asagidaki 38 jetondan HICBIRI katalogda `uyum[].model` olarak
    #   gecmiyor, yazim varyanti yok (B4 capasi KAYMAZ), arama.py'nin baska kumesinde yok.
    #   DISARIDA 22 (yargi KraL, 28 Eki): COK KELIMELI 4 (`La Scala` · `Mr. Coffee` ·
    #   `Peak Design` · `Proctor Silex` — index.html BILESIK_MARKA aynasi ayni turda
    #   guncellenmezse model-uyelik K8 KIRMIZI; ayna ile birlikte ayri tur) · `MINI` (blokta `Mini`, K4 ikiz yazim) · `Alpine`
    #   (tek kayit Renault|Alpine A310; homonim) · `TRD` (Toyota rozeti, MODEL_OLMAYAN_CIFT) ·
    #   `Denso`/`Nordlinger` (URETICI_MARKA) · MODEL ALANINDA gecenler (eklenirse o kayitlar
    #   RED): `Acura` (Honda| x5) · `Avanza` (Toyota modeli) · `Corsair` (Ford modeli) ·
    #   `Pontiac` (Toyota|) · `Brodit` (Opel|) · `Givi` (Suzuki|) · `Gurtner` (Peugeot|) ·
    #   `Haibike` (Yamaha|) · `Mennekes` (Volvo|) · `OOONO` (Renault|) · `Trail Tech` (Suzuki|) ·
    #   YAZIM VARYANTLI: `SMEG` (katalogda `Smeg` 1 + `SMEG` 1) · `Quad Lock` (`QuadLock`,
    #   `Quadlock`). Bunlar veri duzeltmesi turunda ayrica ele alinir. FARK 139 SABIT.
    #   Kabul: `tools/sozluk23-marka-kabul-kapisi.py` (A1-A4 + KONTROL + M1/M2/KONTROL-MUTANT).
    "ASA", "ATOTO", "Anycubic", "AutoVox", "B&G", "Bella", "Bellman",
    "Bezzera", "Bunn", "Dellorto", "Gaggia", "HEKO", "Hario", "Hobie",
    "Makita", "Meraki", "Mikuni", "Mosconi", "Napoli", "Oster", "Oxo",
    "Polaris", "Primula", "Pruveeo", "Puig", "Starlane", "Starseeker", "Tastyle",
    "Tchibo", "Valeo", "Velbon", "Velocitek", "Vollrath", "WPL", "Wyze",
    "Yaesu", "Zhiyun", "Zinik",
    # 24. tur (29 Eki 2026) — MaCiT ES20 blokaji: 7 urun (Keurig 4 · Moccamaster 2 · Roland 1)
    #   `hasat_ekle` K302 fail-closed (top-level marka BOS; Geo emsali). SINIF: URUN markasi
    #   (kahve makinesi x2, elektronik davul); ucu de TABAN'da (PARTI 2) zaten. OLCULDU
    #   (41.109): `uyum[].model` 0, yazim varyanti 0. `Roland` MODEL_OLMAYAN_JETON'da da
    #   durur (Yamaha|Roland model sayfasi olmasin) — ikisi celismez: marka ≠ model. FARK 139.
    #   Kabul: `tools/sozluk24-marka-kabul-kapisi.py`.
    "Keurig", "Moccamaster", "Roland",
    # 25. tur (7 Kas 2026) — MaCiT yta4ka partisi (Okan "hepsini ekle", 38 aday) MARKA KAPISI
    #   4 urun: `hasat_ekle` K302 fail-closed = sozluk boslugu (Geo emsali). SINIF:
    #   `Great Wall` otomobil ureticisi (Hover kaput cubugu burcu; COK KELIMELI -> index.html
    #   BILESIK_MARKA aynasi AYNI dalda, model-uyelik K8) · `Oral-B` dis fircasi ureticisi
    #   (tutucu) · `Kyocera` yazici ureticisi (M2040 mandal disli) · `Sterwins` el aleti
    #   ureticisi (PBC43R mars gobegi). OLCULDU (main 41.655): dordu de `marka[]`/`uyum[]`'da 0,
    #   `uyum[].model` 0, arama.py'nin baska kumesinde yok (`Oral-B` yalniz Triumph yorumunda).
    #   Veri (4 urun) AYNI dalda iner — ayri inerse A4 kirmizi. FARK 139 SABIT.
    #   Kabul: `tools/sozluk25-marka-kabul-kapisi.py`.
    "Great Wall", "Oral-B", "Kyocera", "Sterwins",
    # 26. tur (9 Ara 2026) — TeKiN 20:20 talebi: tekil urun `kahve-picopresso-stand-398837`
    #   (Okan emri) `uyum[]` BOS kaldi, cunku sozluk `Wacaco`yu kabul etmiyordu. SINIF:
    #   `Wacaco` tasinabilir espresso CIHAZI ureticisi; urun Picopresso cihazini TUTAN
    #   stand + damlama tepsisi = "bu urun Wacaco Picopresso'ya takilir" -> EV SAHIBI = UYUM
    #   (urunun kendisi Wacaco mali DEGIL -> URETICI degil). Kumedeki Keurig/Moccamaster/
    #   Saeco ile ayni sinif. OLCULDU (main 42.307): `marka[]`'da 1 (bu urun), `uyum[]`'da 0,
    #   arama.py ve index.html'de 0. TEK KELIME -> index.html BILESIK_MARKA aynasi GEREKMEZ.
    #   `uyum[]` verisi bu dalda YAZILMAZ: dal main'e inince `tools/duzelt.py` ile
    #   (`[{"marka":"Wacaco","model":"Picopresso"}]`); main'deki duzelt.py uyum kapisi bu
    #   jetonsuz yazimi REDDEDER (TeKiN 20:20 olcumu). FARK 139 SABIT. Kabul: `tools/sozluk26-marka-kabul-kapisi.py`.
    "Wacaco",
    # 27. tur (22 Ara 2026) — MaCiT 02:0x talebi: bir arac parcasi (karburator ara
    #   parcasi, 365 BB) `uyum[]` yazilamadigi icin eklenemedi, cunku sozluk `Ferrari`yi
    #   kabul etmiyordu. SINIF: `Ferrari` OTOMOBIL ureticisi = EV SAHIBI marka, parca ONA
    #   takilir -> UYUM. YENI SINIF ACMAZ: `Lamborghini`, `Maserati`, `Porsche` ZATEN kumede.
    #   OLCULDU (main 42.404): `marka[]` TAM 0 · `uyum[].marka` TAM 0 · baslik TAM-YAZIM 0 ·
    #   arama.py ve index.html'de 0. TEK KELIME -> index.html BILESIK_MARKA aynasi GEREKMEZ.
    #   Katalogda kayit YOK -> bu ekleme HICBIR sayfa/cip/URL DOGURMAZ; urun (varsa) MaCiT
    #   veri dalinda AYRI iner. Logo/amblem/duvar susu urunu bu jetonla ACILMAZ (yasak sinif,
    #   hasat filtresi ayri). FARK 139 SABIT. Kabul: `tools/sozluk27-marka-kabul-kapisi.py`.
    "Ferrari",
    # 28. tur (1 Oca 2027) — TeKiN 17:42 talebi: Logitech C270 web kamerasini teleskoba
    #   baglayan adaptorun `uyum[]`'u yazilamiyordu, cunku sozluk `Logitech`i kabul etmiyordu.
    #   SINIF: `Logitech` web kamerasi / direksiyon seti CIHAZI ureticisi = EV SAHIBI, parca
    #   ONA takilir -> UYUM (`GoPro`, `Insta360`, `Xbox` ile ayni sinif; urun Logitech mali
    #   DEGIL -> URETICI degil). OLCULDU (main 42.465): `marka[]`'da 1 kayit
    #   (`logitech-g29-suzuki-direksiyon-adaptoru`, [Suzuki, Logitech], `uyum[]` YOK),
    #   `uyum[].marka`'da 0. TEK KELIME -> index.html BILESIK_MARKA aynasi GEREKMEZ.
    #   FARK 139 SABIT. Kabul: `tools/sozluk28-marka-kabul-kapisi.py`.
    "Logitech",
})

# 🔴 ONERI DISINDAN, MIMAR ONAYIYLA eklenen jetonlar. AYRI tutulmalari SART: budama
# aritmetigi (S2) "sozluk = yargilanmis oneri" der; onaysiz bir jeton o esitligi kirar.
# Bu kume, esitligi kiran TEK mesru yoldur ve her uyesi ADIYLA kayda gecer.
#
# K2 NETLESTIRILDI (mimar, 2 Agu): "belirsiz jeton VARSAYILAN olarak modeldir; mimar
# ACIK gerekceyle ev-sahibi marka olarak kabul edebilir." Mutlak degil, VARSAYILAN.
#   `Volvo Penta` (51 kayit, emekli motor `belirsiz`) — deniz motoru markasi. Okan'in talebindeki
#     iki ornekten biri BIREBIR bu; paket §2 ornegi de buna dayaniyor. Kumede olmamasi
#     amiral kullanim durumunun calismamasi demekti.
#   `Yanmar` (7 kayit, emekli motor `model`) — deniz motoru markasi, paket §2'nin ikinci ornegi.
# Ikisi de bu turun kendi olcutuyle TARTISMASIZ EV SAHIBI: parca onlara TAKILIR.
#
# ⚠️ `Volvo` ile `Volvo Penta` AYRI EV SAHIPLERIDIR (otomobil ile deniz motoru). Tek jetona
# indirilmezler ve model_normalize onlari CAKISTIRMAZ (`volvo` != `volvopenta`) — kapi bunu
# AYRI bir iddia olarak olcer (V13), cunku "Penta" ekini kirpan bir normalizasyon iki farkli
# uyum evrenini sessizce tek sayfaya yigardi.
UYUM_MARKA_MIMAR_EKI = frozenset({
    "Volvo Penta", "Yanmar",
    "Chery", "Chevrolet", "Dodge", "Fiat", "Infiniti", "Jeanneau", "Johnson Pump",
    "Kawasaki", "Kia", "Lamborghini", "Lexus", "Maserati", "Mercruiser", "Scion",
    "Smart", "Subaru", "Vauxhall",
    "Anker", "Garmin", "GoPro", "Kenwood", "Krups", "Pioneer", "Raspberry Pi", "Remis",
    "Rode", "Samsung", "Sony",
    # 3. tur (5 Agu 2026) — gerekce + olculen katalog agirligi UYUM_MARKA_IZINLI'nin
    # "C grubu" blogunda, ad ad yazili. Burada TEKRAR EDILMEZ (ikiz metin yasagi).
    "Huawei", "Stanley", "TomTom", "Webasto",
    # 4. tur (25 Agu 2026) — gerekce + olculen katalog agirligi UYUM_MARKA_IZINLI'nin
    # "C grubu" 4. tur basliginda yazili. Burada TEKRAR EDILMEZ.
    "Lowrance",
    # 5. tur (26 Agu 2026) — gerekce + sinif emsali UYUM_MARKA_IZINLI'nin "C grubu"
    # 5. tur basliginda yazili. Burada TEKRAR EDILMEZ (ikiz metin yasagi).
    "AeroPress", "Bialetti", "DeLonghi", "Jura", "Lavazza", "Mazzer",
    # 6. tur (31 Agu 2026) — gerekce + olculen katalog agirligi UYUM_MARKA_IZINLI'nin
    # "C grubu" 6. tur basliginda yazili. Burada TEKRAR EDILMEZ (ikiz metin yasagi).
    "Raymarine",
    # 7. tur (2 Eyl 2026) — gerekce + olculen katalog agirligi + K220 ikinci-rol olcumu
    # UYUM_MARKA_IZINLI'nin "C grubu" 7. tur basliginda yazili. Burada TEKRAR EDILMEZ.
    "SYM",
    # 8. tur (4 Eyl 2026) — gerekce + olculen katalog agirligi + K220 ikinci-rol olcumu
    # UYUM_MARKA_IZINLI'nin "C grubu" 8. tur basliginda yazili. Burada TEKRAR EDILMEZ.
    "Zero",
    # 9. tur (4 Eyl 2026) — gerekce + olculen katalog agirligi + K220 ikinci-rol olcumu
    # (bu turda K220 NEGATIFI DEGIL: dort CANLI `/marka/harley-davidson/` sayfasi VAR)
    # UYUM_MARKA_IZINLI'nin "C grubu" 9. tur basliginda yazili. Burada TEKRAR EDILMEZ.
    "Harley-Davidson",
    # 10. tur (5 Eyl 2026) — gerekce + olculen katalog agirligi + K220 ikinci-rol olcumu
    # (bu turda da K220 NEGATIFI DEGIL: 11 CANLI sayfa menzilde, 8'i MODEL sayfasi)
    # UYUM_MARKA_IZINLI'nin "C grubu" 10. tur basliginda yazili. Burada TEKRAR EDILMEZ.
    "Indian", "Moto Guzzi", "Royal Enfield",
    # 11. tur (5 Eyl 2026) — gerekce + olculen katalog agirligi + K220 ikinci-rol olcumu
    # (simdiye kadarki EN AGIR K220 menzili: 11 CANLI sayfa, 9'u MODEL sayfasi) + 8. olcut
    # (bilesik marka aynasi; `Triumph` TEK KELIME, aynayi tetiklemedi — OLCULDU)
    # UYUM_MARKA_IZINLI'nin "C grubu" 11. tur basliginda yazili. Burada TEKRAR EDILMEZ.
    "Triumph",
    # 12. tur (19 Eyl 2026) — gerekce + olculen katalog agirligi + K220 ikinci-rol olcumu
    # (bu turda K220 menzili BOS DEGIL ama OLUM YOK: 9 canli sayfa olculdu, KAYBOLAN 0) +
    # 8. olcut (bilesik marka aynasi; `Hero MotoCorp` varyanti aynayi TETIKLEDI ve
    # OLCUMLE DUSTU, ciplak `Hero` TEK KELIME -> aynayi tetiklemedi) + K220 DUYARLILIK
    # mutanti (`Grand Cherokee`, KAYBOLAN 1). `Fujifilm` BU TURDA GIRMEDI (VERI kalemi).
    # UYUM_MARKA_IZINLI'nin "C grubu" 12. tur basliginda yazili. Burada TEKRAR EDILMEZ.
    "Hero", "Panasonic",
    # 13. tur (21 Eyl 2026) — gerekce + olculen katalog agirligi + komsu-jeton (Fujinon/
    # Fujica/Fujitsu) yutulmama olcumu + K220 menzil olcumu (canli sitemap'ten; menzil
    # BOS: `/marka/fujifilm/` hub'i 19 Eyl VERI commit'iyle zaten SONMUS) + 8. olcut
    # (bilesik marka aynasi; `Fujifilm` TEK KELIME -> aynayi tetiklemedi, OLCULDU) +
    # K220 DUYARLILIK mutanti. UYUM_MARKA_IZINLI'nin "C grubu" 13. tur basliginda
    # yazili. Burada TEKRAR EDILMEZ (ikiz metin yasagi).
    "Fujifilm",
    # 14. tur (26 Eyl 2026) — MaCiT kamera hatti istegi, BES jeton. Gerekce + olculen
    # katalog agirligi + komsu-jeton (Olympia/Leitz/Pentacon/Insta/Instax) yutulmama
    # olcumu + 64 formluk yazim varyanti reddi + K220 menzil olcumu (canli sitemap'ten;
    # menzil BOS) + 8. olcut (besi de TEK KELIME, ayna 19=19) + K220 DUYARLILIK mutanti.
    # UYUM_MARKA_IZINLI'nin "C grubu" 14. tur basliginda yazili. Burada TEKRAR EDILMEZ.
    "Pentax", "Olympus", "Leica", "Blackmagic", "Insta360",
    # 15. tur (22 Eki 2026) — BaBa hukmu, MaCiT MG M1. Gerekce + olcum + DS'nin neden
    # girmedigi UYUM_MARKA_IZINLI'nin "A grubu" 15. tur basliginda yazili. TEKRAR EDILMEZ.
    "MG",
    # 16. tur (22 Eki 2026) — ayni hukmun ikinci yarisi. Gerekce + Citroen|DS istisnasi +
    # olcum UYUM_MARKA_IZINLI'nin "A grubu" 16. tur basliginda yazili. TEKRAR EDILMEZ.
    "DS",
    # 17. tur (23 Eki 2026) — BaBa hukmu, MaCiT KY1 sikinti. Gerekce + olculen katalog
    # agirligi + varyant/ayna olcumleri UYUM_MARKA_IZINLI'nin "A grubu" 17. tur basliginda
    # yazili. Burada TEKRAR EDILMEZ (ikiz metin yasagi).
    "Kymco", "RKS",
    # 18. tur (25 Eki 2026) — BaBa hukmu, MaCiT Voge talebi. Gerekce + olculen katalog
    # agirligi UYUM_MARKA_IZINLI'nin "A grubu" 18. tur basliginda yazili. TEKRAR EDILMEZ.
    "Voge", "Keeway", "Benelli", "TVS",
    # 19. tur (25 Eki 2026) — 18. turun ayna bekleyen besinci jetonu. Gerekce UYUM_MARKA_IZINLI'nin
    # "A grubu" 19. tur basliginda yazili. TEKRAR EDILMEZ.
    "MV Agusta",
    # 20. tur (25 Eki 2026) — BaBa tik 170/172, MaCiT FAZ A. Gerekce + olculen katalog agirligi
    # UYUM_MARKA_IZINLI'nin "C grubu" 20. tur basliginda yazili. TEKRAR EDILMEZ.
    "Beko", "Thule",
    # 21. tur (26 Eki 2026) — BaBa tik 201 (C), MaCiT hasadi. Gerekce + olculen katalog agirligi
    # UYUM_MARKA_IZINLI'nin 21. tur basliginda yazili. TEKRAR EDILMEZ.
    "Lada", "NIU",
    # 22. tur (27 Eki 2026) — BaBa tik 258 (C), MaCiT esik-alti dalgalari. Gerekce + olculen
    # katalog agirligi UYUM_MARKA_IZINLI'nin 22. tur basliginda yazili. TEKRAR EDILMEZ.
    "Geo", "Ducabike", "Ronal", "Tekonsha", "Bayliner", "CTEK", "Cuisinart", "OutIn",
    # 23. tur (28 Eki 2026) — BaBa tik 275, MaCiT jetonsuz havuzu. Gerekce + disarida birakilan
    # 22 jeton UYUM_MARKA_IZINLI'nin 23. tur basliginda yazili. TEKRAR EDILMEZ.
    "ASA", "ATOTO", "Anycubic", "AutoVox", "B&G", "Bella", "Bellman",
    "Bezzera", "Bunn", "Dellorto", "Gaggia", "HEKO", "Hario", "Hobie",
    "Makita", "Meraki", "Mikuni", "Mosconi", "Napoli", "Oster", "Oxo",
    "Polaris", "Primula", "Pruveeo", "Puig", "Starlane", "Starseeker", "Tastyle",
    "Tchibo", "Valeo", "Velbon", "Velocitek", "Vollrath", "WPL", "Wyze",
    "Yaesu", "Zhiyun", "Zinik",
    # 24. tur (29 Eki 2026) — MaCiT ES20 blokaji. Gerekce UYUM_MARKA_IZINLI'nin 24. tur
    # basliginda yazili. TEKRAR EDILMEZ.
    "Keurig", "Moccamaster", "Roland",
    # 25. tur (7 Kas 2026) — MaCiT yta4ka marka kapisi. Gerekce UYUM_MARKA_IZINLI'nin
    # 25. tur basliginda yazili. TEKRAR EDILMEZ.
    "Great Wall", "Oral-B", "Kyocera", "Sterwins",
    # 26. tur (9 Ara 2026) — TeKiN Wacaco talebi. Gerekce UYUM_MARKA_IZINLI'nin 26. tur
    # basliginda yazili. TEKRAR EDILMEZ.
    "Wacaco",
    # 27. tur (22 Ara 2026) — MaCiT Ferrari talebi. Gerekce UYUM_MARKA_IZINLI'nin 27. tur
    # basliginda yazili. TEKRAR EDILMEZ.
    "Ferrari",
    # 28. tur (1 Oca 2027) — TeKiN Logitech talebi. Gerekce UYUM_MARKA_IZINLI'nin 28. tur
    # basliginda yazili. TEKRAR EDILMEZ.
    "Logitech",
})

# 🔴 REDDEDILEN ADAYLAR (2 Agu, mimar karari) — kayda geciyor ki bir sonraki tur ayni
# jetonlari yeniden "kesfetmesin" ve karar yeniden tartisilmasin:
#   `PSA` (15) · `VAG` (13)  grup kisaltmasi, marque DEGIL — musteri "VAG parcasi" aramaz
#   `Alpine` (5)             cift anlam: Renault Alpine (marque) / Alpine oto ses (cihaz)
#   `Brodit` (2)             telefon tutucu ureticisi, sinirda
#   `Gurtner` (2)            karburator ureticisi -> URETICI tarafi, uyum ekseni degil
#   `Sierra` (149)           🔴 SOZLUK sorunu DEGIL, VERI sorunu — asagida.
# `Sierra` jetonu IKI FARKLI seyi adlandiriyor ve dogru cozum KAYIT BASINA ayrismadir.
# OLCULDU: 149 kaydin 141'i kategori `Marin`, 8'i `Otomobil`; otomobil tarafindaki
# partnerler `Ford`(4), `Suzuki`(4), `Samurai`(3), `Jimny`(3), `SJ413`(3) — yani orada
# `Sierra` bir MODEL (Ford/GMC/Suzuki Sierra). Marin tarafindaki 141 kayit ise deniz
# yedek parca markasidir. Karar BACKFILL ANINDA verilecek (MaCiT duzlemi), sozlukte degil.
URETICI_MARKA_MIMAR_EKI = frozenset({"Bosch"})

# ─────────────────────────────────────────────────────────────────────────────
# MODEL OLMAYAN JETONLAR — /marka/<marka>/<model>/ SAYFA EVRENI icin (3 Agu, KraL denetimi)
#
# 🔴 NE ICIN: `marka` dizisindeki her jeton model adayidir; bu tablo "bu jeton bir MODEL
# DEGILDIR" yargisini tasir ve tools/marka_model_build.py o kovaya SAYFA ACMAZ. Uyum
# eslemesine, aramaya, D1'e ve `marka` alanina DOKUNMAZ (kayit AYNEN durur; yalnizca o
# jetondan model SAYFASI dogmaz) -> yukaridaki donmus kumelerin aritmetigini KIRMAZ.
#
# 🔴 NEDEN AYRI TABLO, URETICI_MARKA'ya EKLENMEDI: `URETICI_MARKA` uyeligi jetonu
# `uyum[].marka` alaninda GECERSIZ kilar (fail-closed) ve `UYUM_MARKA_ONERI_SAYISI`
# aritmetigine girer; oradaki her ekleme MaCiT'in uyum duzlemini degistirir. Buradaki yargi
# yalnizca SEO sayfa evrenine dairdir. Iliski belgelidir: URETICI_MARKA'nin "ileride
# uretici/parca markasi filtresi gerekirse kaynak burasidir" notunun MODEL ekseni karsiligi.
#
# OLCUM (3 Agu, 17032 urun): ESIK=3'u gecen 70 YENI kovanin 10'u bu jetonlardan doguyordu.
# Her satir DENETIMDE tek tek bakilarak yazildi (urun basliklari okundu), sinifiyla birlikte:
MODEL_OLMAYAN_JETON = {
    # GRUP KISALTMASI — marque DEGIL (yukaridaki "REDDEDILEN ADAYLAR" notunda zaten
    # yargilanmisti; orada YORUM, burada MAKINE OKUR hale geldi).
    "PSA": "grup kisaltmasi (Peugeot-Citroen); musteri 'PSA parcasi' aramaz",
    "VAG": "grup kisaltmasi (VW Audi Group); musteri 'VAG parcasi' aramaz",
    # PARCA/DONANIM URETICISI — parca ONA takilir ama arac MODELI degildir. Kayitlarda
    # gercek model AYRI jeton olarak zaten duruyor (Tundra/Defender/Supra/Tacoma).
    "Carling": "anahtar (switch) ureticisi — Land Rover/Toyota konsol panellerinde gecer",
    "AEM": "gosterge/performans parcasi ureticisi — kayitlarda model 'Supra'",
    "Sprint Booster": "gaz tepki modulu urun markasi — kayitlarda model 'Tacoma'",
    "Roland": "elektronik davul markasi — Yamaha/Alesis ile birlikte gecer, model degil",
    # MARQUE — baska bir markanin ADI, dolayisiyla o markanin MODELI olamaz.
    "Geo": "GM marque'i (Geo Tracker/Metro); Suzuki'nin modeli degil, kardes marka",
    "Mk1": "nesil işareti, rozet değil; <Model> Mk1 biçiminde geçer; hiçbir markada tekil rozet olarak satılmadı (K172, 18 Ağu, KraL hükmü)",
}

MODEL_OLMAYAN_SAYISI = 8
MODEL_OLMAYAN_IMZA = "5cd49e343cc7852b"

# ─────────────────────────────────────────────────────────────────────────────
# ROZET DISI (marka, model) CIFTLERI — /marka/X/M/ sayfasi ACILMAZ (4 Agu, KraL hukmu)
#
# HUKUM: "bir /marka/X/M/ sayfasi ancak M modeli GERCEKTEN X rozetiyle satilmissa acilir."
# Golf hicbir zaman Audi, Octavia hicbir zaman Volkswagen rozetiyle satilmadi; bu kayitlar
# platform/parca uyumudur, ROZET degil.
#
# 🔴 NEDEN YAPISAL KURAL DEGIL DE KURATORLU CIFT TABLOSU (olculdu, 4 Agu — uydurma degil):
# Mimarin onerdigi yazilabilir kural "(a) uyum[].marka==X && uyum[].model==M  YA DA
# (b) marka[0]==X" gercek katalogda TAM 0 cift eliyor: `/marka/audi/golf/` kayitlarinda
# marka[0] ZATEN 'Audi' ve bir kayitta `uyum` fiilen {marka:Audi, model:Golf} DIYOR.
# Yalniz (a)'ya inmek ise 46 cift eliyor ve mimarin ACIKCA korunmasini istedigi sayfalari
# olduruyor (`/marka/toyota/brz/`, `/marka/subaru/gt86/`, `/marka/peugeot/jumper/`,
# `/marka/toyota/107/`, hatta `/marka/ford/f-150/`) — cunku katalogun buyuk kismi `uyum`
# TASIMIYOR. Veri, "Audi+Golf" ile "Subaru+BRZ"yi AYIRT EDEN yapisal bir sinyal ICERMIYOR:
# ikisi de "cok markali uyumluluk listesi"dir; fark otomotiv ROZET bilgisidir.
# Bu yuzden yargi, deponun mevcut deseniyle (MODEL_OLMAYAN_JETON / BILESIK_MARKA_REDDEDILEN)
# KAPALI, GEREKCELI ve KIMLIGI DONMUS bir tabloya yazilir. Genel bir normalizasyon/heuristik
# YAZILMAZ: yazilsaydi mesru rozet ikizlerini (Berlingo/Partner, GT86/BRZ, 107/C1/Aygo,
# Ducato/Jumper/Boxer) sessizce oldururdu.
#
# ⚠️ BUYUME GORUNUR KARARDIR: kimlik donmus (ROZET_DISI_IMZA), sessiz genisleme
# tools/model-uyelik-kapisi.py'de KIRMIZI yakar. Yeni giris = mimar hukmu.
# Eleme URUN KAYBETTIRMEZ: sayfasi acilmayan kovanin urunleri marka sayfasinda ve kendi
# GERCEK model sayfasinda (Golf -> /marka/volkswagen/golf/) durmaya devam eder (kapi olcer).
ROZET_DISI_CIFT = {
    ("Audi", "Golf"): "Golf VW rozetidir; Audi Golf diye bir arac satilmadi (VAG platform "
                      "ortakligi) — gercek sayfa /marka/volkswagen/golf/",
    ("Volkswagen", "Octavia"): "Octavia Skoda rozetidir; VW Octavia diye bir arac satilmadi "
                               "— gercek sayfa /marka/skoda/octavia/",
    # 4 Agu: KUSAK KATLAMASI paketinde ortaya CIKTI (katlamanin URETTIGI bir sayfa degil,
    # katlamanin GORUNUR kildigi mevcut bir bosluk): `Skoda` kovasindaki `Golf` grubunda 4
    # urun ZATEN vardi ama hicbirinin BIRINCIL markasi Skoda olmadigi icin sayfa (sansa
    # bagli olarak) acilmiyordu. `Golf IV` jetonu katlaninca birincili Skoda olan bir urun
    # geldi ve /marka/skoda/golf/ dogdu. Yargi YENI DEGIL, mimarin (Audi, Golf) satirinda
    # yazdigi kuralin AYNISININ kardes marqueye uygulanmasidir: Golf VW rozetidir, VAG
    # platform ortakligi rozet DEGILDIR. Bes urunun tamami /marka/volkswagen/golf/ ve
    # Skoda marka sayfasinda durmaya devam eder (kapi K11 kaybolan=0 olcer).
    ("Skoda", "Golf"): "Golf VW rozetidir; Skoda Golf diye bir arac satilmadi (VAG platform "
                       "ortakligi) — gercek sayfa /marka/volkswagen/golf/",
    # 4 Agu, KraL hukmu (capraz-marka taramasi): CANLIDA duran sayfalar. Berlingo bir
    # CITROEN rozetidir; ayni arac Peugeot'ta `Partner`, Opel'de `Combo` adiyla satilir —
    # "Peugeot Berlingo" / "Opel Berlingo" diye bir arac HIC satilmadi. Emsal birebir
    # (Audi, Golf) satiridir. Urun KAYBOLMAZ: /marka/citroen/berlingo/ ve ilgili marka
    # sayfasinda durmaya devam eder (K11 kaybolan=0 olcer).
    # 🔴 ROZET IKIZI KATLAMASI ACILMADI (Okan/KraL hukmu, olculdu): Berlingo<->Partner<->
    # Rifter ayni arac AMA Opel Combo'nun urunlerinin cogunlugu Berlingo DEGIL (Combo C
    # Corsa tabanli, Combo D Fiat Doblo tabanli); blanket katlama YANLIS PARCA sattirir.
    # Bu tablo yalnizca YANLIS SAYFA dogmasini engeller, ikiz uyumu URETMEZ.
    ("Peugeot", "Berlingo"): "Berlingo Citroen rozetidir; Peugeot'daki karsiligi Partner/"
                             "Rifter — gercek sayfa /marka/citroen/berlingo/",
    # Opel|Berlingo bugun sayfa ACMIYOR (3 urun var ama hicbirinin BIRINCIL markasi Opel
    # degil). ILERIYE DONUK yazildi: envanterdeki veri yazildigi an ESIK'i gecip sessizce
    # dogacakti. Kapi (K19) ayni sinifin YENI uyelerini de KIRMIZI yakar.
    ("Opel", "Berlingo"): "Berlingo Citroen rozetidir; Opel'deki karsiligi Combo — gercek "
                          "sayfa /marka/citroen/berlingo/",
    # DS bagimsiz bir MARQUE'dir (DS Automobiles, 2014'te Citroen'den ayrildi); klasik DS
    # de Citroen rozetidir. "Peugeot DS" diye bir arac HIC satilmadi. CANLIDA duruyordu
    # (/marka/peugeot/ds/, 3 urun) — Okan'in ana sayfa Peugeot cip satirinda GORDUGU jeton.
    ("Peugeot", "DS"): "DS bagimsiz marque (DS Automobiles) / klasik DS Citroen rozetidir; "
                       "Peugeot DS diye bir arac satilmadi — gercek sayfa /marka/citroen/ds/",
    # ─────────────────────────────────────────────────────────────────────────
    # 4 Agu, KraL hukmu — KURAL (tek tek liste DEGIL): "bir /marka/X/M/ sayfasi ancak M
    # modeli GERCEKTEN X rozetiyle satilmissa dogar. Ayni fiziksel arac baska marque'ta
    # BASKA ADLA satiliyorsa, o marque'in sayfasi KENDI adiyla acilir; ikizin adiyla ACILMAZ."
    # Kural K19'un olctugu 41 capraz ciftin 14 "BEKLER" uyesine uygulandi; 14'u de DENY.
    # URUN KAYBOLMAZ (olculdu, kapi K11 ile teyitli): her cift icin urunlerin TAMAMI ayni
    # markanin BASKA bir yayimlanan kovasinda ZATEN duruyor + gercek rozet sayfasinda +
    # marka sayfasinda + aramada. Deny yalnizca "o ad, o markanin altinda SAYFA olmasin".
    # SEVEL hafif ticari ucuzu (Ducato/Jumper/Boxer) — her marque KENDI adiyla acilir:
    ("Fiat", "Boxer"): "Fiat'in rozeti Ducato; Boxer Peugeot'nun — /marka/peugeot/boxer/",
    ("Citroen", "Ducato"): "Citroen'in rozeti Jumper; Ducato Fiat'in — /marka/fiat/ducato/",
    ("Fiat", "Jumper"): "Fiat'in rozeti Ducato; Jumper Citroen'in — /marka/citroen/jumper/",
    ("Peugeot", "Jumper"): "Peugeot'nun rozeti Boxer; Jumper Citroen'in — "
                           "/marka/citroen/jumper/",
    # Hafif ticari ikizler (Berlingo/Partner · Trafic/Vivaro · Expert/Jumpy/Proace):
    ("Citroen", "Partner"): "Citroen'in rozeti Berlingo; Partner Peugeot'nun — "
                            "/marka/peugeot/partner/",
    ("Opel", "Trafic"): "Opel'in rozeti Vivaro; Trafic Renault'nun — /marka/renault/trafic/",
    ("Renault", "Vivaro"): "Renault'nun rozeti Trafic; Vivaro Opel'in — /marka/opel/vivaro/",
    ("Citroen", "Proace"): "Citroen'in rozeti Jumpy/Dispatch; Proace Toyota'nin — "
                           "/marka/toyota/proace/",
    ("Peugeot", "Proace"): "Peugeot'nun rozeti Expert; Proace Toyota'nin — "
                           "/marka/toyota/proace/",
    # Toyota/Subaru ortak kupesi (GT86 · BRZ · Scion FR-S):
    ("Toyota", "BRZ"): "Toyota'nin rozeti GT86/GR86; BRZ Subaru'nun — /marka/subaru/brz/",
    ("Subaru", "GT86"): "Subaru'nun rozeti BRZ; GT86 Toyota'nin — /marka/toyota/gt86/",
    # 🔴 FR-S SAPMASI (mimara raporlandi): FR-S bir SCION rozetidir — katalogda marque olarak
    # YOK. Kural iki ciftin de deny'ini gerektiriyor ve sonucta `frs` canon'u SAHIPSIZ kaliyor
    # (hicbir markada sayfa dogmuyor). OLCULDU: bu 6 tekil urunun TAMAMI zaten `brz` ve/veya
    # `gt86` yayimlanan kovalarinda -> kaybolan 0. Ad kayboluyor, URUN kaybolmuyor.
    ("Toyota", "FR-S"): "FR-S Scion rozetidir; Toyota'nin rozeti GT86 — /marka/toyota/gt86/",
    ("Subaru", "FR-S"): "FR-S Scion rozetidir; Subaru'nun rozeti BRZ — /marka/subaru/brz/",
    # A-segment ucuzu (107 · C1 · Aygo):
    ("Toyota", "C1"): "Toyota'nin rozeti Aygo; C1 Citroen'in — /marka/citroen/c1/",
    # ─────────────────────────────────────────────────────────────────────────
    # 6 Agu, mimar hukmu (ADIM 3 / hukum A — "capraz marka rozeti", 17 cift).
    # Kural AYNEN yukaridaki satirlarin kurali: "/marka/X/M/ sayfasi ancak M modeli
    # GERCEKTEN X rozetiyle satilmissa acilir." Bu 17 cift BASLIK KOLUYLA esigi geciyordu
    # ve yargisiz bekliyordu; hicbiri o markanin KENDI rozeti degil. URUN KAYBOLMAZ:
    # her cift icin urunler marka sayfasinda ve gercek rozet sayfasinda durur (kapi olcer).
    # A-segment ucuzu (107 · C1 · Aygo) — Aygo TOYOTA rozeti:
    ("Citroen", "Aygo"): "Citroen'in rozeti C1; Aygo Toyota'nin — /marka/citroen/c1/",
    ("Peugeot", "Aygo"): "Peugeot'nun rozeti 107; Aygo Toyota'nin — /marka/peugeot/107/",
    # SEVEL hafif ticari ucuzu — her marque KENDI adiyla (Ducato/Jumper/Boxer):
    ("Citroen", "Boxer"): "Citroen'in rozeti Jumper; Boxer Peugeot'nun — "
                          "/marka/peugeot/boxer/",
    ("Peugeot", "Ducato"): "Peugeot'nun rozeti Boxer; Ducato Fiat'in — /marka/fiat/ducato/",
    # Hafif ticari ikizler (Berlingo/Partner/Combo/Rifter · Expert/Jumpy/Scudo/Proace):
    ("Citroen", "Combo"): "Citroen'in rozeti Berlingo; Combo Opel'in — "
                          "/marka/citroen/berlingo/",
    ("Peugeot", "Combo"): "Peugeot'nun rozeti Partner/Rifter; Combo Opel'in — "
                          "/marka/peugeot/partner/",
    ("Citroen", "Rifter"): "Citroen'in rozeti Berlingo; Rifter Peugeot'nun — "
                           "/marka/citroen/berlingo/",
    ("Citroen", "Expert"): "Citroen'in rozeti Jumpy/Dispatch; Expert Peugeot'nun — "
                           "/marka/peugeot/expert/",
    ("Citroen", "Scudo"): "Citroen'in rozeti Jumpy; Scudo Fiat'in — /marka/citroen/jumpy/",
    ("Peugeot", "Scudo"): "Scudo Fiat'in rozetidir; Peugeot'nun karsiligi Expert — "
                          "/marka/peugeot/expert/",
    # Renault/Opel/Nissan hafif ticari (Trafic/Vivaro/Primastar):
    ("Opel", "Primastar"): "Opel'in rozeti Vivaro; Primastar Nissan'in — /marka/opel/vivaro/",
    ("Renault", "Primastar"): "Renault'nun rozeti Trafic; Primastar Nissan'in — "
                              "/marka/renault/trafic/",
    # GM menzil-genisletmeli elektrikli ikizi (Volt/Ampera):
    ("Opel", "Volt"): "Opel'in rozeti Ampera; Volt Chevrolet'nin",
    ("Chevrolet", "Ampera"): "Chevrolet'nin rozeti Volt; Ampera Opel'in",
    # VAG ic ikizler (Golf/Sharan/Alhambra/Citigo/Up):
    ("Seat", "Golf"): "Golf VW rozetidir; Seat Golf diye bir arac satilmadi (VAG platform "
                      "ortakligi) — gercek sayfa /marka/volkswagen/golf/",
    ("Seat", "Sharan"): "Seat'in rozeti Alhambra; Sharan VW'nin — "
                        "/marka/volkswagen/sharan/",
    ("Volkswagen", "Alhambra"): "VW'nin rozeti Sharan; Alhambra Seat'in — "
                                "/marka/seat/alhambra/",
    ("Volkswagen", "CITIGO"): "VW'nin rozeti Up; Citigo Skoda'nin — /marka/skoda/citigo/",
    # 15 Agu, KraL hukmu (K19 capraz-marka): BMW'nin motosiklet aile rozeti GS'tir; `Adventure`
    # GS'in varyant ekidir (R 1250 GS Adventure), BAGIMSIZ bir BMW rozeti DEGIL. `Adventure`
    # ciplak adiyla KTM'nin model ailesidir. Urun KAYBOLMAZ: BMW urunleri /marka/bmw/gs/ ve
    # BMW marka sayfasinda durur (kapi K11 kaybolan=0 olcer). Emsal birebir ("Peugeot","Scudo").
    ("BMW", "Adventure"): "BMW'nin aile rozeti GS; `Adventure` GS'in varyant eki, KTM'nin ise "
                          "model ailesi adi — gercek sayfa /marka/bmw/gs/",
    # ─────────────────────────────────────────────────────────────────────────
    # 18 Agu, K170 (KraL hukmu): 17 YARGISIZ ciftin 7'sini DENY'e aliyor. Kural
    # AYNI: bir /marka/X/M/ sayfasi ancak M modeli GERCEKTEN X rozetiyle satilmissa
    # acar. Bu 7 ciftin hicbirinde o kosul yok. URUN KAYBOLMAZ (K11 kaybolan=0).
    # Alfa Romeo'nun `916` tip/sasi kodu (GTV/Spider 1995-2006) Ducati'nin 916 superbike
    # rozetiyle AD CAKISMASI — gercek 916 sayfasi Ducati'nindir.
    ("Alfa Romeo", "916"): "Alfa Romeo `916` rozetiyle arac SATMADI (tip/sasi kodu); "
                           "urunler Alfa Romeo agacinda durur. `916` model sayfasi Ducati'nindir",
    # PSA C5 Peugeot rozeti degil (eksik kalmis Citroen C5 deny'i — yeni).
    ("Peugeot", "C5"): "C5 Citroen rozetidir; Peugeot C5 diye bir arac satilmadi (PSA "
                       "platform ortakligi) — gercek sayfa /marka/citroen/c5/. Emsal birebir "
                       "(Audi,Golf) satiri. Urunler Peugeot agacinda durur; urun KAYBOLMAZ",
    # C1 Peugeot rozeti degil (eksik kalmis A-segment uclusu deny'i).
    ("Peugeot", "C1"): "Peugeot'nun A-segment rozeti 107/108; C1 Citroen'in — gercek sayfa "
                       "/marka/citroen/c1/. Emsal birebir mevcut (Toyota,C1) satiri. Urunler "
                       "Peugeot agacinda durur; urun KAYBOLMAZ",
    # Piaggio ana marque, GTS/Primavera/PX/Largeframe VESPA rozetleri (4 eksik aile).
    ("Piaggio", "GTS"): "GTS bir VESPA rozetidir; Piaggio ana marque'tir, `Piaggio GTS` diye "
                         "arac satilmadi — gercek sayfa /marka/vespa/gts/. Urunler Piaggio "
                         "agacinda durur; urun KAYBOLMAZ",
    ("Piaggio", "Primavera"): "Primavera VESPA rozetidir — gercek sayfa /marka/vespa/primavera/. "
                               "Urunler Piaggio agacinda durur; urun KAYBOLMAZ",
    ("Piaggio", "PX"): "PX VESPA rozetidir — gercek sayfa /marka/vespa/px/. Urunler Piaggio "
                       "agacinda durur; urun KAYBOLMAZ",
    ("Piaggio", "Largeframe"): "Largeframe VESPA govde aile adidir (Smallframe'in karsiligi), "
                                "Piaggio rozeti DEGIL — gercek sayfa /marka/vespa/largeframe/. "
                                "Urunler Piaggio agacinda durur; urun KAYBOLMAZ",
    # ─────────────────────────────────────────────────────────────────────────
    # 19 Agu, K188: K170 kapandiktan SONRA ortaya cikan 6 yargisiz ciftten Piaggio
    # kolu (CI kirmizisi — K19 KALDI). AYNI kural: bir /marka/X/M/ sayfasi ancak M
    # modeli GERCEKTEN X rozetiyle satilmissa dogar. 50 / 50 Special / Smallframe
    # VESPA scooter rozetleri (Piaggio ana marque bu isimlerle arac SATMADI). Emsal
    # birebir yukaridaki K170 Piaggio|GTS / Piaggio|Primavera / Piaggio|PX deny satirlari.
    # Urun KAYBOLMAZ: Piaggio urunleri /marka/vespa/<gercek-rozet>/ ve Piaggio marka
    # sayfasinda durmaya devam eder (K11 kaybolan=0 olcer).
    ("Piaggio", "50"): "50 bir VESPA scooter rozetidir (LX 50 / Primavera 50 / S 50 / "
                      "PK 50); Piaggio ana marque bu isimle arac SATMADI — gercek sayfa "
                      "/marka/vespa/50/. Urunler Piaggio agacinda durur; urun KAYBOLMAZ",
    ("Piaggio", "50special"): "50 Special VESPA'nin kendi rozetidir (50 ailesinin yenileme "
                               "versiyonu); Piaggio 50 Special diye arac satilmadi — gercek "
                               "sayfa /marka/vespa/50special/. Urunler Piaggio agacinda durur; "
                               "urun KAYBOLMAZ",
    ("Piaggio", "Smallframe"): "Smallframe VESPA govde aile adidir (50-125 cc motor ailesi); "
                                "Piaggio Smallframe diye arac satilmadi — gercek sayfa "
                                "/marka/vespa/smallframe/. Urunler Piaggio agacinda durur; "
                                "urun KAYBOLMAZ",
    # 8 Eyl, KraL hukmu (K19 sizintisi: capraz cift `Saab|900` / `Yamaha|900`
    # YARGISIZ dogmustu, serit-a3 fail-closed). "900" Yamaha'da bir ARAC ADI DEGIL,
    # motor hacmidir: katalogdaki 25 urunun tamami XJ900 / XSR900 / Tracer 900 /
    # XJS Diversion 900 adini tasir ve ayni jetonu ARAC DISI urunler de tasir
    # (DTX900 davul modulu, PSR-SX900 klavye). Emsal birebir ("Yamaha", "660").
    ("Yamaha", "900"): "ciplak hacim sayisi — hangi araci adlandirdigi belirsiz "
                       "(XJ900/XSR900/Tracer 900/XJS Diversion 900; ayni jetonu ARAC "
                       "DISI DTX900 davul modulu ve PSR-SX900 klavye de tasiyor); "
                       "emsal (Yamaha, 660). Urunler Yamaha agacinda ve kendi gercek "
                       "kovalarinda durur; urun KAYBOLMAZ",
}

ROZET_DISI_SAYISI = 50
ROZET_DISI_IMZA = "08c0e124aa53c64d"  # K188 sonrasi: kapinin hesabiyla


def rozet_disi_imzasi():
    """Cift kumesinin ANAHTAR kimligi (S2 dersi: SAYI degil KIMLIK)."""
    return hashlib.sha256(
        json.dumps(sorted("%s|%s" % (a, b) for a, b in ROZET_DISI_CIFT), ensure_ascii=False)
        .encode("utf-8")).hexdigest()[:16]


# ─────────────────────────────────────────────────────────────────────────────
# CAPRAZ-MARKA (ROZET) IZIN ENVANTERI — ROZET_DISI_CIFT'in ALLOW tarafi (4 Agu, mimar hukmu)
#
# OLCULEN SINIF: `ROZET_DISI_CIFT` bugune kadar ELLE bulunmus ornekleri tutuyordu; yeni bir
# rozet ihlali ancak biri CANLIDA gorunce yakalanabiliyordu. Olculdu (4 Agu, 17914 urun):
# `(Peugeot, Berlingo)` 9 urunle YAYINDA, `(Peugeot, DS)` 3 urunle YAYINDA, `(Opel, Berlingo)`
# 3 urunle ESIK'in DIBINDE bekliyordu — ucu de sessizce dogmustu.
#
# ILERIYE DONUK YUKLEM (kapi: tools/model-uyelik-kapisi.py K19): ayni KANONIK model anahtari
# IKI ya da DAHA COK markada sayfa esigini geciyorsa, o (marka, canon) cifti ya ROZET_DISI_CIFT'te
# (deny) ya BU envanterde (allow) olmak ZORUNDADIR. Ikisinde de yoksa kapi KIRMIZI yanar ve
# karar ister — sessiz sayfa DOGMAZ.
#
# 🔴 KARSILASTIRMA BIRIMI KUME'dir, SAYI DEGIL (DEGISTIRICI_SAYFA_IZNI ile ayni disiplin):
# bir cift olup biri dogunca sayi sabit kalir ve sapma gizlenirdi ([[hukum-yanlis-birimde]]).
#
# 🔴 NEDEN "IKIZI KATLA" DIYE BIR KURAL YAZILMADI (olculdu ve curutuldu): Berlingo/Partner/
# Rifter/Proace City ayni aractir AMA Opel Combo'nun urunlerinin cogunlugu Berlingo DEGIL
# (Combo C Corsa tabanli, Combo D Fiat Doblo tabanli, Combo E gercek ikiz). Blanket katlama
# YANLIS PARCA sattirir. Bu envanter yalnizca YANLIS SAYFA dogmasini engeller; ikiz uyumu
# URETMEZ.
#
# DEGER SINIFI: yalnizca "ROZET" — model o markanin KENDI rozetiyle GERCEKTEN satildi.
# 🔴 "BEKLER" SINIFI KALDIRILDI (4 Agu, KraL hukmu): 14 uyenin tamami mimar kuralina gore
# YARGILANDI ve 14'u de ROZET_DISI_CIFT'e (deny) tasindi. Gecici bir "karar bekliyor" sinifi
# tabloda KALMAZ — yargisiz giris, yargisiz sayfa demektir; kural artik tek ve nettir.
# Yeni bir capraz cift dogarsa K19 KIRMIZI yakar ve kural o cifte de UYGULANIR.
ROZET_CAPRAZ_IZINLI = {
    "Citroen|berlingo": ("ROZET", "Berlingo Citroen'in kendi rozeti"),
    "Peugeot|boxer": ("ROZET", "Peugeot Boxer gercek rozet (SEVEL ucuzu; her marka KENDI adiyla)"),
    "Subaru|brz": ("ROZET", "Subaru BRZ gercek rozet"),
    "Citroen|c1": ("ROZET", "Citroen C1 gercek rozet"),
    "Fiat|ducato": ("ROZET", "Fiat Ducato gercek rozet"),
    "Dacia|duster": ("ROZET", "Dacia Duster gercek rozet"),
    "Renault|duster": ("ROZET", "Renault Duster bazi pazarlarda gercek rozet (Rusya/Hindistan/"
                                "Brezilya) — ikizin adi DEGIL, KENDI adi"),
    "Volkswagen|golf": ("ROZET", "Golf VW'nin kendi rozeti"),
    "Toyota|gt86": ("ROZET", "Toyota GT86 gercek rozet"),
    "Citroen|jumper": ("ROZET", "Citroen Jumper gercek rozet"),
    "Dacia|logan": ("ROZET", "Dacia Logan gercek rozet"),
    "Renault|logan": ("ROZET", "Renault Logan bazi pazarlarda gercek rozet — KENDI adi"),
    "Skoda|octavia": ("ROZET", "Octavia Skoda'nin kendi rozeti"),
    "Peugeot|partner": ("ROZET", "Peugeot Partner gercek rozet"),
    "Peugeot|expert": ("ROZET", "Peugeot Expert Peugeot'nun kendi rozeti (Jumpy/Proace kardesi)"),
    "Toyota|proace": ("ROZET", "Toyota Proace gercek rozet"),
    "Dacia|sandero": ("ROZET", "Dacia Sandero gercek rozet"),
    "Renault|sandero": ("ROZET", "Renault Sandero bazi pazarlarda gercek rozet — KENDI adi"),
    # Ayni ADI tasiyan AYRI araclar (ikiz DEGIL, ad cakismasi): Ford Sierra (1982 sedan) ile
    # Suzuki Jimny Sierra ayni arac degildir; ikisi de KENDI rozetiyle satildi.
    "Ford|sierra": ("ROZET", "Ford Sierra gercek model (Suzuki Sierra ile IKIZ DEGIL, ad cakismasi)"),
    "Suzuki|sierra": ("ROZET", "Suzuki (Jimny) Sierra gercek model"),
    # 5 Agu, ayni AD CAKISMASI sinifi (emsal birebir Ford|sierra / Suzuki|sierra satiridir).
    # Ford Raptor = F-150/Ranger/Bronco Raptor (kamyonet performans rozeti, 2010->);
    # Yamaha Raptor = YFM660R/YFM700R Raptor (ATV rozeti, 2001->). Ayni fiziksel arac DEGIL,
    # rozet muhendisligi DEGIL, ortak platform DEGIL — sadece ayni ad. Iki sayfa da KENDI
    # rozetiyle dogar. Cift `ecc01a25` veri partisiyle capraz oldu: Ford|raptor kovasi
    # 5 urunle ZATEN yayindaydi, Yamaha|raptor 2 -> 6 urune cikip ESIK'i gecti.
    "Ford|raptor": ("ROZET", "Ford Raptor gercek rozet (F-150/Ranger/Bronco Raptor; Yamaha "
                             "Raptor ATV ile IKIZ DEGIL, ad cakismasi)"),
    "Yamaha|raptor": ("ROZET", "Yamaha Raptor gercek rozet (YFM660R/YFM700R ATV; Ford Raptor "
                               "kamyonetiyle IKIZ DEGIL, ad cakismasi)"),
    "Renault|trafic": ("ROZET", "Renault Trafic gercek rozet"),
    "Opel|vivaro": ("ROZET", "Opel Vivaro gercek rozet"),
    # 5 Agu — BASLIK KOLU acilinca capraz olan cift (Peugeot|107 kovasi ESIK'i gecti).
    # PSA/Toyota ortak platformu: ayni arac UC rozetle satildi (107 / C1 / Aygo).
    "Peugeot|107": ("ROZET", "Peugeot 107 Peugeot'nun KENDI rozeti (C1 ve Aygo kardesleri)"),
    "Toyota|107": ("BEKLER", "Toyota'nin rozeti AYGO'dur; `107` Peugeot rozetidir. Kova "
                             "katalogda ESIK ustunde — ROZET_DISI'ye alinsin mi, mimar hukmu "
                             "bekliyor (deny yazilirsa urunler Toyota agacinda kalir)"),
    # 7 Agu — Nissan/Datsun veri partisiyle capraz olan cift (K19 KIRMIZI yakti).
    # S30 (1969-1978) ihracat pazarlarinda DATSUN 240Z rozetiyle satildi; ureticisi
    # Nissan'dir ve marka bugun ayni araci NISSAN 240Z diye anar. Emsal birebir
    # `Dacia|duster`/`Renault|duster` satirlaridir: ayni arac, IKI GERCEK rozet, iki
    # sayfa. Katalogda iki yazim da GERCEK urun basliklarinda geciyor (ornek:
    # `datsun-240z-...` ve `nissan-240z-alternator-braketi-kapagi`). Nissan kolu ayrica
    # BASLIK_DOGAN_ALLOW'da ZATEN yargilanmisti — bu satir o hukmun capraz eksendeki
    # karsiligidir, YENI bir sayfa acmaz.
    "Datsun|240z": ("ROZET", "Datsun 240Z (S30) ihracat pazarlarinin ORIJINAL rozeti"),
    "Nissan|240z": ("ROZET", "Nissan 240Z ayni S30'un uretici rozeti (Datsun Nissan'in "
                             "ihracat markasidir; ikizin adi DEGIL, KENDI adi)"),
    # ─────────────────────────────────────────────────────────────────────────
    # 7 Agu — K19'un IKIZ TANIMI duzeltilince GORUNUR olan 12 cift.
    # 🔴 BU SATIRLAR HICBIR SAYFA ACMAZ: ROZET_CAPRAZ_IZINLI'yi YALNIZ kapi okur (uretim
    # `yayimlanir_mi` ROZET_DISI deny'ine bakar). Asagidaki kovalarin 12'si de BUGUN ZATEN
    # YAYINDA. Neden simdi gorunuyorlar: K19'un capraz-aday filtresi "baslik-dogan kova
    # BASLIK_DOGAN_ALLOW'da mi" diye soruyordu; 6 Agu'da yargiya H1/H3 KURAL kollari eklendi
    # ama o filtre GUNCELLENMEDI ([[ikiz-tanim-sessiz-ayrisma]]) ve kuralla yargilanan
    # capraz kovalar K19'un olcum yuzeyinden SESSIZCE dusmustu. Filtre 7 Agu'da uc kaynakli
    # hale getirildi; aday kume 45 -> 59 cifte cikti ve bu 12'si yargisiz kaldi.
    # SINIFLAR: emsali BIREBIR olan cift ROZET, gercek hukum gerektiren cift BEKLER.
    "Datsun|260z": ("ROZET", "Datsun 260Z ayni Z ailesi (S30) — emsal birebir `Datsun|240z`"),
    "Nissan|260z": ("ROZET", "Nissan 260Z ureticinin rozeti — emsal birebir `Nissan|240z`"),
    "Datsun|280z": ("ROZET", "Datsun 280Z (S30/S130) — emsal birebir `Datsun|240z`"),
    "Nissan|280z": ("ROZET", "Nissan 280Z ureticinin rozeti — emsal birebir `Nissan|240z`"),
    "Toyota|gr86": ("ROZET", "Toyota GR86 Toyota'nin KENDI rozeti — emsal `Toyota|gt86`"),
    "Ford|fserisi": ("ROZET", "Ford F-Serisi Ford'un KENDI rozeti (BMW F-Serisi ile IKIZ "
                              "DEGIL, ad cakismasi — emsal `Ford|sierra`)"),
    "Mercedes|t1": ("ROZET", "Mercedes T1 gercek tip adi (VW T1 ile IKIZ DEGIL, ad "
                             "cakismasi — emsal `Ford|sierra`/`Suzuki|sierra`)"),
    "Volkswagen|t1": ("ROZET", "VW T1 (Transporter/Type 1 nesli) gercek tip adi — ayni "
                               "ad cakismasi ekseni"),
    "BMW|fserisi": ("BEKLER", "BMW F-Serisi bir SASI NESLI ailesidir (F30/F32...), Ford "
                              "F-Serisi ise kamyonet rozeti. Aile sayfasi mesru mu (emsal "
                              "`BMW|K Serisi`) yoksa ROZET_DISI mi — mimar hukmu bekliyor"),
    "Subaru|gr86": ("BEKLER", "Subaru'nun rozeti BRZ'dir; `GR86` Toyota rozetidir (emsal "
                             "birebir `Toyota|107`). ROZET_DISI'ye alinsin mi — mimar "
                             "hukmu bekliyor (deny yazilirsa urunler Subaru agacinda kalir)"),
    # ─────────────────────────────────────────────────────────────────────────
    # 8 Agu — Lexus veri partisiyle capraz olan cift (K19 KIRMIZI yakti). Emsal birebir
    # `Ford|sierra`/`Suzuki|sierra` ve `Ford|raptor`/`Yamaha|raptor` satirlaridir: AYNI ADI
    # tasiyan AYRI araclar, ikiz DEGIL, rozet muhendisligi DEGIL — sadece AD CAKISMASI.
    # OLCULDU (8 Agu): BMW `GS` kovasi 26 urun, Lexus `GS` kovasi 7 urun (ikisi de ESIK=3
    # ustunde ve BIRINCIL); Citroen `GS` 2 urunle ESIK ALTINDA, sayfa adayi DEGIL.
    # 🔴 TARIHSEL NOT: 4 Agu'da `gs` capraz DEGILDI (BMW 13 / Citroen 1) ve o gun bu satiri
    # yazmak OLU giristi — K19 ileriye donuk bekci olarak tam da bu dogumu yakaladi.
    "BMW|gs": ("ROZET", "BMW GS BMW'nin kendi motosiklet serisi rozeti (R/F/G GS, GS "
                        "Adventure); Lexus GS ile yalniz AD cakismasi var, ayri rozet"),
    "Lexus|gs": ("ROZET", "Lexus GS Lexus'un kendi sedan rozeti (GS300/GS350/GS450h, JDM "
                          "Toyota Aristo); BMW GS ile yalniz AD cakismasi var, ayri rozet"),
    # 10 Agu — Mazda veri partisiyle capraz olan cift (K19 KIRMIZI yakti). `5` iki
    # markanin da kendi model adidir: Mazda 5 kompakt MPV, Renault 5 hatchback. Ayni
    # fiziksel arac, ikiz ya da rozet muhendisligi DEGIL; yalniz AD cakismasidir.
    # OLCULDU: Mazda `5` kovasi 3 urun, Renault `5` kovasi 11 urun; ikisi de ESIK=3
    # ustunde ve BIRINCIL. Emsal birebir BMW|gs / Lexus|gs ciftidir.
    "Mazda|5": ("ROZET", "Mazda 5 Mazda'nin kendi kompakt MPV modelidir; Renault 5 ile "
                         "yalniz AD cakismasi var, ayri model"),
    "Renault|5": ("ROZET", "Renault 5 Renault'nun kendi hatchback modelidir; Mazda 5 ile "
                           "yalniz AD cakismasi var, ayri model"),
    # 10 Agu — Jaguar veri partisiyle capraz olan cift (K19 KIRMIZI yakti, serit-a2 FAILURE,
    # `deploy` SKIPPED). Emsal BIREBIR `Ford|sierra`/`Suzuki|sierra`, `Ford|raptor`/
    # `Yamaha|raptor`, `BMW|gs`/`Lexus|gs` ve `Mazda|5`/`Renault|5` satirlaridir: AYNI ADI
    # tasiyan AYRI araclar — ikiz DEGIL, rozet muhendisligi DEGIL, ortak platform DEGIL;
    # yalniz AD CAKISMASI. Jaguar XJ6 (1968-1997 XJ serisi sedan) ile Yamaha XJ6 (2009->
    # XJ6/Diversion motosikleti) arasinda hicbir teknik iliski yoktur.
    # OLCULDU (10 Agu): Jaguar `XJ6` kovasi 6 urun, Yamaha `XJ6` kovasi 4 urun; ikisi de
    # ESIK=3 ustunde ve BIRINCIL, ikisi de BUGUN ZATEN YAYINDA (bu satirlar YENI SAYFA
    # ACMAZ — envanteri YALNIZ kapi okur, uretim ROZET_DISI deny'ine bakar).
    "Jaguar|xj6": ("ROZET", "Jaguar XJ6 Jaguar'in kendi sedan rozeti (XJ Series 1-3, X300/"
                            "X308); Yamaha XJ6 motosikletiyle yalniz AD cakismasi var"),
    "Yamaha|xj6": ("ROZET", "Yamaha XJ6 Yamaha'nin kendi motosiklet rozeti (XJ6 N/S "
                            "Diversion); Jaguar XJ6 sedaniyla yalniz AD cakismasi var"),
    # ─────────────────────────────────────────────────────────────────────────
    # 14 Agu — marka[] jeton duzeltmesi (Fiat|Scudo + Nissan|Primastar) ile capraz olan
    # ciftler (K19 KIRMIZI yakti, serit-a2 FAILURE, deploy SKIPPED). Scudo FIAT'in kendi
    # hafif ticari rozetidir (Citroen Jumpy / Peugeot Expert / Toyota ProAce kardesleri);
    # Primastar NISSAN'in kendi rozetidir (Renault Trafic / Opel Vivaro kardesi). Iki kol
    # da KENDI adidir -> ROZET (kendi sayfasi dogar). Yanlis-rebadge kolu `Peugeot|scudo`
    # ROZET_DISI_CIFT'e (deny) alindi.
    "Fiat|scudo": ("ROZET", "Fiat Scudo Fiat'in kendi hafif ticari rozeti (Jumpy/Expert/ProAce kardesi)"),
    "Nissan|primastar": ("ROZET", "Nissan Primastar Nissan'in kendi hafif ticari rozeti (Trafic/Vivaro kardesi)"),
    # ─────────────────────────────────────────────────────────────────────────
    # 14 Agu — H2 (jeton sahipligi COK-SAHiPLI, pay >= 1/3) ile capraz olan ciftler. (d)
    # kolundaki capraz-marka susmasi kaldirilinca ayni kanonun iki markadaki sayfa adayligi
    # gorunur oldu. Uc cift de "ad cakismasi" sinifidir (emsal Mazda|5/Renault|5): ikiz ya
    # da rozet muhendisligi DEGIL, AYNI ADI tasiyan AYRI araclar.
    "Mazda|bserisi": ("ROZET", "Mazda B-Serisi Mazda'nin kendi kompakt kamyoneti; Honda B "
                              "Serisi motor ailesiyle yalniz AD cakismasi var, ayri arac"),
    "Honda|bserisi": ("ROZET", "Honda B Serisi Honda'nin kendi motor ailesi (B16/B18/B20); "
                              "Mazda B-Serisi kamyonetiyle yalniz AD cakismasi var"),
    "Hyundai|coupe": ("ROZET", "Hyundai Coupe Hyundai'nin kendi modeli (Tiburon'un Avrupa "
                               "adi); Audi'de 'coupe' gövde tipi kelimesiyle AD cakismasi"),
    # 25 Agu — K19 bayat temizligi: Seat Alhambra VW'nin rozeti DEGIL (VW=Sharan; VW|alhambra
    # ROZET_DISI). Canon 'alhambra' Seat kolunda TEK — VW kolu deny oldugu icin capraz degil.
    # Onceki izin 'Seat|alhambra' kapiyi kirmizi yakti (capraz_bayat envanterde var uretimde yok);
    # VW|alhambra allow'a eklemek celiski (deny ∩ allow) dogurur. Tek dogru yol: izin kaldir.
    # 25 Eki — GERI DONDU: hijyen 51 (`7d6d7277`) `seat-alhambra-vw-sharan-bagaj-kapagi-kilit-
    # parcasi` kaydina uyum'dan Seat+Alhambra ekledi -> canon 'alhambra' ve 'sharan' yeniden
    # IKI markada (deny kollari VW|alhambra + Seat|sharan duruyor). Karsi taraflar markanin
    # KENDI rozetidir; K19 bunlari YARGISIZ yakti (model-uyelik 29/30, serit-a3 yayini durdurur).
    "Seat|alhambra": ("ROZET", "Alhambra Seat'in kendi rozeti (VW Sharan ikizi; VW kolu "
                               "ROZET_DISI_CIFT'te)"),
    "Volkswagen|sharan": ("ROZET", "Sharan VW'nin kendi rozeti (Seat Alhambra ikizi; Seat "
                                   "kolu ROZET_DISI_CIFT'te)"),
    # 25 Eki — TANINMIS PARTI 1 (Leica, Pentax sayfa kazandi) kamera modellerini otomobil
    # modelleriyle AYNI canon'a dusurdu. Ikiz/rozet DEGIL, saf AD cakismasi (emsal Ducati|996 ↔
    # Porsche|996): her iki sayfa da MESRU. Olculdu: Leica M2/M3 el tutamagi seti; Pentax K5
    # pil grip / objektif dugmesi / kopya sehpasi plakasi (3 kayit).
    "BMW|m3": ("ROZET", "BMW M3 BMW'nin kendi modeli; Leica M3 kamerasiyla yalniz AD cakismasi"),
    "Leica|m3": ("ROZET", "Leica M3 Leica'nin kendi telemetre kamerasi (1954); BMW M3 ile "
                          "yalniz AD cakismasi"),
    "Kia|k5": ("ROZET", "Kia K5 Kia'nin kendi modeli (Optima'nin ic pazar adi); Pentax K-5 "
                        "ile yalniz AD cakismasi"),
    "Pentax|k5": ("ROZET", "Pentax K-5 Pentax'in kendi DSLR govdesi (2010); Kia K5 ile yalniz "
                           "AD cakismasi"),
    "Audi|coupe": ("BEKLER", "Audi 'Coupe' bir GOVDE TIPI kelimesidir (Audi 80 B3/B4 coupe); "
                             "ayri bir Audi Coupe (B2/B3) modeli de vardi. ROZET mi MODEL_"
                             "OLMAYAN mi — mimar hukmu bekliyor (Hyundai|Coupe ROZET'tir)"),
    # ───────────────────────────────────────────────────────────────────────────────
    # 15 Agu — KTM x Thingiverse partisiyle capraz olan cift (K19 KIRMIZI yakti, serit-a2 +
    # serit-a3 FAILURE). `Adventure` KTM'nin KENDI model ailesi adidir (KTM serileri: DUKE,
    # RC, ADVENTURE, ENDURO, SUPERMOTO; 390/790/890 Adventure, 1290 Super Adventure, klasik
    # 950/990 Adventure) -> KTM kolu ROZET, kendi sayfasi dogar. BMW'de aile adi GS'tir ve
    # `Adventure` GS'in VARYANT ekidir (R 1250 GS Adventure); BMW yalnizca "Adventure" adiyla
    # rozetlenmis bir motosiklet SATMADI -> BMW kolu ROZET_DISI_CIFT'e (deny) alindi, urunler
    # /marka/bmw/gs/ ve BMW marka sayfasinda durur. Emsal birebir `Fiat|scudo`/`Peugeot|Scudo`.
    "KTM|adventure": ("ROZET", "KTM Adventure KTM'nin kendi model ailesi rozeti (390/790/890 "
                               "Adventure, 1290 Super Adventure, 950/990 Adventure); BMW'de "
                               "'Adventure' GS ailesinin VARYANT ekidir, ayri sinif"),
    # ─────────────────────────────────────────────────────────────────────────
    # 18 Agu, K170 (KraL hukmu): K166'nin kusuru URUN URETMEDI; 17 capraz-marka cifti
    # bugune kadar YARGISIZ bekliyordu (K19 KIRMIZI) — 10 satirla ALLOW (1'i BEKLER).
    # AD CAKISMASI emsalleri: Ford|sierra/Suzuki|sierra, BMW|gs/Lexus·gs, Mazda|5/Renault|5.
    # ETKILENEN_URUN = 0 (K11 kaybolan=0 olcer): sayfasi acilmayan kovanin urunleri ayni
    # markanin gercek rozet sayfasinda / aramada / marka kovasinda durur.
    "Ducati|916": ("ROZET", "Ducati 916 gercek superbike rozeti (1994-1998); Alfa Romeo'nun "
                            "`916` tip/sasi koduyla yalniz AD cakismasi var (emsal Ford|sierra / "
                            "Suzuki|sierra, BMW|gs / Lexus|gs)"),
    "Alfa Romeo|stelvio": ("ROZET", "Alfa Romeo Stelvio gercek SUV rozeti (2016->); Moto Guzzi "
                                    "Stelvio 1200 ile yalniz AD cakismasi (Stelvio Gecidi) — "
                                    "rozet muhendisligi DEGIL"),
    "Moto Guzzi|stelvio": ("ROZET", "Moto Guzzi Stelvio 1200 gercek motosiklet rozeti (2008->); "
                                      "Alfa Romeo Stelvio SUV ile yalniz AD cakismasi, ayri "
                                      "rozet — emsal BMW|gs / Lexus|gs"),
    "Citroen|c5": ("ROZET", "Citroen C5 gercek rozet; Peugeot C5 diye bir arac satilmadi (PSA "
                            "platform ortakligi) — emsal birebir (Audi,Golf) deny satiri"),
    "Toyota|aygo": ("ROZET", "Toyota Aygo gercek rozet (A-segment uclusu 107/C1/Aygo); emsal "
                              "birebir mevcut Peugeot|107 / Citroen|c1 satirlari"),
    "Vespa|gts": ("ROZET", "Vespa GTS gercek rozet"),
    "Vespa|primavera": ("ROZET", "Vespa Primavera gercek rozet"),
    "Vespa|px": ("ROZET", "Vespa PX gercek rozet"),
    "Vespa|largeframe": ("ROZET", "Vespa Largeframe govde AILE adi; emsal birebir mevcut "
                                  "(\"Vespa\",\"Smallframe\")"),
    # Volvomk1 (K170) BEKLER: Ford|mk1 / Volkswagen|mk1 ile AYNI bekleyen hukum uyesi;
    # Mk1 bir NESIL isareti, rozet degil. Uc kol TEK turda, TEK hukumle kapanir -> K172.
    # ─────────────────────────────────────────────────────────────────────────
    # 19 Agu, K188 (K173k devami): 18 Agu K170 kapandiktan SONRA ortaya cikan 6 yargisiz
    # cift (CI kirmizisi — K19 KALDI). AYNI kural: bir /marka/X/M/ sayfasi ancak M modeli
    # GERCEKTEN X rozetiyle satilmissa dogar. Vespa, Piaggio'nun scooter alt markasidir;
    # 50 / 50 Special / Smallframe VESPA scooter rozetleri (Piaggio ana marque bu isimlerle
    # arac SATMADI). Emsal birebir K170'in Piaggio|GTS / Piaggio|PX / Piaggio|Primavera
    # / Piaggio|Largeframe deny satirlari.
    "Vespa|50": ("ROZET", "Vespa 50 Vespa'nin kendi scooter rozeti (LX 50 / Primavera 50 / "
                         "S 50 / PK 50); Piaggio 50 ile IKIZ DEGIL, rozet muhendisligi DEGIL "
                         "— yalniz AD cakismasi"),
    "Vespa|50special": ("ROZET", "Vespa 50 Special Vespa'nin kendi rozeti (Vespa 50 Special, "
                                "ayni 50 ailesinin yenileme versiyonu); Piaggio 50 Special "
                                "ile yalniz AD cakismasi var"),
    "Vespa|smallframe": ("ROZET", "Vespa Smallframe Vespa'nin govde aile adi (Smallframe "
                                  "motor ailesi, 50-125 cc araligi); Piaggio Smallframe ile "
                                  "yalniz AD cakismasi var — emsal birebir Vespa|largeframe"),
    # 8 Eyl, KraL hukmu — `900` capraz ciftinin ALLOW tarafi (deny tarafi
    # ("Yamaha", "900") ROZET_DISI_CIFT'te). Saab 900 marque'in kendi rozetidir.
    "Saab|900": ("ROZET", "Saab 900 Saab'in kendi rozeti (1978-1998 klasik 900 / C900, "
                          "ardilinda NG900); Yamaha'daki 900 bir ARAC ADI degil motor "
                          "hacmidir (deny) — yalniz AD cakismasi"),
    # 12 Eyl, KraL hukmu — `996` capraz cifti. MaCiT'in dilim-2 push'unda K19 KIRMIZI
    # yandi (`YARGISIZ (sizinti)=['Ducati|996', 'Porsche|996']`) ve `deploy`+`yayin`
    # SKIPPED oldu; kapi DOGRU davrandi (yargisiz cift = yargisiz sayfa). Karar KATALOG
    # OLCULEREK verildi, tahminle DEGIL — iki tarafin da GORUNUR urunu var ve ikisi de
    # markanin KENDI rozeti, yani bu bir ikiz/rozet-muhendisligi vakasi DEGIL, saf AD
    # cakismasidir: her iki sayfa da MESRU. Emsal birebir `Ducati|916` (ayni superbike
    # ailesi, ayni tabloda ROZET) ve `Mazda|5` / `Renault|5` cifti (iki tarafi da allow).
    "Ducati|996": ("ROZET", "Ducati 996 gercek superbike rozeti (1999-2002, 916/748/998 "
                            "ailesi); olculdu: 5 gorunur kayit (yakit seviye sensor somunu, "
                            "role tutucusu, depo destek lastigi vb.). Porsche'deki 996 ile "
                            "IKIZ DEGIL — yalniz AD cakismasi"),
    "Porsche|996": ("ROZET", "Porsche 996 Porsche'nin kendi 911 kusak kodudur (1998-2005) ve "
                             "pazarda model adi gibi kullanilir; olculdu: 6 gorunur kayit "
                             "(bardak tutucu, on panel trim klipsi, hoparlor adaptoru vb., "
                             "cogu Boxster 986 ile ortak). Ducati'deki 996 ile IKIZ DEGIL "
                             "— yalniz AD cakismasi"),
    # 3 Ara 2026 (KraL hukmu, Okan 3 Ara geri yukleme emri): geri yuklenen hafif ticari
    # urunleri (Berlingo/Rifter/Combo ortak aksesuarlari) `Opel|combo` + `Peugeot|rifter`
    # ciftini esigin ustune cikardi -> K19 YARGISIZ. Ikisi de markanin KENDI rozetidir
    # (Opel Combo; Peugeot Rifter = Partner'in 2018 sonrasi binek adi). Deny tarafindaki
    # `Citroen|Combo` / `Citroen|Rifter` / `Peugeot|Combo` satirlari ZATEN bu iki sayfayi
    # gercek adres diye gosteriyor; katlama ACILMADI (Combo C/D Berlingo ikizi degil).
    "Opel|combo": ("ROZET", "Opel Combo Opel'in kendi rozeti (Combo E kusagi Berlingo/Rifter "
                            "ikizi; Combo C/D degil) — katlama YOK"),
    "Peugeot|rifter": ("ROZET", "Peugeot Rifter Peugeot'nun kendi rozeti (Partner'in binek "
                                "surumu, Berlingo/Combo E ikizi) — katlama YOK"),
}

ROZET_CAPRAZ_IZINLI_SAYISI = 74
ROZET_CAPRAZ_IZINLI_IMZA = "8c1bb57c2736a2cc"  # 3 Ara 2026: + Opel|combo Peugeot|rifter (72->74), kapinin hesabiyla (Okan 3 Ara geri yukleme)


def rozet_capraz_imzasi():
    """Envanterin ANAHTAR kimligi — sessiz genisleme/daralma kapida KIRMIZI yakar.
    YALNIZ anahtarlar imzalanir: sinif alani ("ROZET"/"BEKLER") AYRI bir eksende raporlanir;
    tek imzaya baglansaydi sinifi kaydiran mutant bu imzaya sirtini dayardi."""
    return hashlib.sha256(
        json.dumps(sorted(ROZET_CAPRAZ_IZINLI), ensure_ascii=False)
        .encode("utf-8")).hexdigest()[:16]


# 🔴 SINIF EKSENI KENDI IMZASINI TASIR (19 Agu, K202 kabul olcutu 4 — kontrol mutanti).
# OLCULDU: `rozet_capraz_imzasi()` YALNIZ anahtarlari imzaliyor ve "BEKLER" sinifi K19'da
# yalnizca BILGI satiri basiyor (KIRMIZI YAKMIYOR). Dolayisiyla bir satirin sinifini
# ROZET -> BEKLER kaydiran mutant HICBIR kapiyi yakmadan gecerdi: hukum sessizce
# "askida"ya duser, sayfa ise dogmaya devam ederdi. Anahtar ekseni yargisiz cifti
# (yargisiz cift) olcer, bu eksen HUKMUN KENDISINI olcer; ikisi AYRI kalir cunku tek
# imzaya baglansaydi sinif mutanti anahtar imzasina sirtini dayardi (yukaridaki not).
# GEREKCE METNI IMZAYA GIRMEZ: yazim duzeltmesi kapiyi yakmasin, HUKUM degisimi yaksin.
ROZET_CAPRAZ_SINIF_IMZA = "a60cad3aacf08565"  # 3 Ara 2026: + Opel|combo Peugeot|rifter ROZET, kapinin hesabiyla


def rozet_capraz_sinif_imzasi():
    """Envanterin SINIF kimligi: "<anahtar>|<SINIF>" cifti imzalanir (gerekce HARIC)."""
    return hashlib.sha256(
        json.dumps(sorted("%s|%s" % (k, v[0]) for k, v in ROZET_CAPRAZ_IZINLI.items()),
                   ensure_ascii=False).encode("utf-8")).hexdigest()[:16]


# ─────────────────────────────────────────────────────────────────────────────
# KUSAK DISI JETONLAR — gramere UYAN ama AYNI ARAC AILESI OLMAYAN (marka, jeton)
# ciftleri (4 Agu, KraL hukmu; katlama paketinin istisna tablosu)
#
# BAGLAM: index.html KANONIK MODEL ESLEMESI blogundaki `kusakTabanlari()` bir jetonu
# "<taban> <kusak>" diye okur ve KELIME SINIRINDA katlar ("Golf 4" -> Golf, "Astra H" ->
# Astra). Gramer YAPISAL bir kuraldir; kusak sozcugunun ARACIN AYNI AILEDEN olup olmadigini
# bilemez. Bu tablo tam olarak o yargiyi tasir: gramere uysa bile katlanmayacak ciftler.
#
# 🔴 SINIR (Okan hukmu, `Zafira Life` dersi): kusak/donanim varyanti (ayni arac ailesi)
# KATLANIR; farkli arac (ayri platform/rozet) KATLANMAZ. `Zafira Life` bu tabloya
# GIRMEZ — gramer onu ZATEN katlamiyor ("Life" kapali gramerde yok) ve tabloya yazilsaydi
# grameri gevseten bir mutant (donanim listesine "life" eklemek) istisna tarafindan
# ORTULUR, kapi kirmizi YANMAZDI. Iki koruma ayri eksende olcusun diye ayri tutulur.
#
# OLCULDU (4 Agu, 17591 urun): gramer 74 jetonu katliyor; denetimde TEK YANLIS aile bulundu.
KUSAK_DISI_JETON = {
    ("Citroen", "Ami 6"): "Ami 6 (1961) klasik otomobil; `Ami` kovasindaki 15 urun 2020 "
                          "elektrikli dortteker Ami'ye ait — ayni ad, FARKLI arac",
    # 16 Agu, mimar hukumu (K117-B Toyota model kanonu): `AE86` 1983 Corolla Levin/Trueno'dur;
    # modern `86`/`GT86`/`GR86` ailesiyle AYNI ARAC DEGILDIR. Bugun bir katlama YOK, ama
    # yarin bir kural sessizce katlamasin diye kalici deny. (`86`/`GT86`/`GR86` birlestirmesi
    # BU SPEC'IN DISINDA — mimar ayri hukum yazacak.)
    ("Toyota", "AE86"): "AE86 = 1983 Corolla Levin/Trueno (Corolla 4. kusak AE86 sasi kodu); "
                        "modern `86`/`GT86`/`GR86` ailesiyle AYNI ARAC DEGIL — kalici deny",
}

KUSAK_DISI_SAYISI = 2
KUSAK_DISI_IMZA = "e7e4a44338472984"  # arama.kusak_disi_imzasi() ile hesaplandi


def kusak_disi_imzasi():
    """Tablonun ANAHTAR kimligi — sessiz genisleme/daralma kapida KIRMIZI yakar."""
    return hashlib.sha256(
        json.dumps(sorted("%s|%s" % (a, b) for a, b in KUSAK_DISI_JETON), ensure_ascii=False)
        .encode("utf-8")).hexdigest()[:16]


# ─────────────────────────────────────────────────────────────────────────────
# MODEL OLMAYAN (marka, jeton) CIFTLERI — /marka/X/M/ sayfasi ACILMAZ (4 Agu, mimar hukmu)
#
# OLCULEN SIZINTI (canlida duruyordu): /marka/ford/focus-st/ (8 urun) ·
# /marka/ford/fiesta-st/ (3) · /marka/ford/ecoboost/ (3). `ST` bir DONANIM PAKETI,
# `EcoBoost` bir MOTOR AILESI — ikisi de MODEL degil; Focus ve Fiesta'yi BOLEREK kendi
# sayfalarini acmislardi.
#
# 🔴 NEDEN DUZ `MODEL_OLMAYAN_JETON`A EKLENMEDI: o kume MARKA-KORDUR. Oraya `GS` yazilsa
# /marka/bmw/gs/ ile /marka/citroen/gs/ BIRLIKTE olurdu, oysa ikisi ayri siniftir. Yargi
# marka-ozeldir -> ROZET_DISI_CIFT deseninde (marka, jeton) cifti tutulur.
#
# 🔴 YUKLEM BILESIK YAZIMI DA KAPSAR: `marka_jetonu_mu("Focus ST")` bugun False donuyordu
# (bilesik yazim hic yakalanmiyordu). Tuketici yuklem hem CIPLAK jetona ("ST", "EcoBoost")
# hem de SON KELIMEYE bakar ("Focus ST" -> "ST").
#
# URUN KAYBOLMAZ: sayfasi kapanan kovanin urunleri (a) kusak katlamasiyla ana modelin
# VARYANT ALT BOLUMUNDE (Focus ST -> /marka/ford/focus/), (b) her halukarda marka
# sayfasinda durur. Kapi bunu OLCER (kaybolan=0).
MODEL_OLMAYAN_CIFT = {
    ("Ford", "ST"): "donanim/performans paketi (Focus ST, Fiesta ST) — model degil; "
                    "urunler ana modelin varyant bolumunde",
    ("Ford", "ST Line"): "gorunum paketi — ST ile ayni sinif, ayri yazim",
    ("Ford", "EcoBoost"): "motor ailesi (1.0/1.5/2.3 EcoBoost) — arac modeli degil",
    # 4 Agu, mimar hukmu (cip satiri taramasi; CANLIDA duran sayfalar):
    # 🔴 IKISI DE MARKA-OZEL yazildi, MODEL_OLMAYAN_JETON'a (marka-KOR) EKLENMEDI:
    #   "iPhone" Apple'in GERCEK model adidir — marka-kor kumeye yazilsaydi ileride
    #   /marka/apple/iphone/ sayfasini da oldururdu; "Electric" ise baska bir markanin
    #   mesru model jetonu olabilir. Yargi yalnizca ARAC markasi altinda gecerlidir.
    ("Peugeot", "iPhone"): "Apple telefon modeli — arac modeli degil; kayitlarda jeton "
                           "telefon tutucusu uyumundan geliyor (CANLIDA /marka/peugeot/iphone/)",
    ("Mitsubishi", "Electric"): "'Mitsubishi Electric' SIRKET adinin ikinci kelimesi (beyaz "
                                "esya/klima kolu) — arac modeli degil; urunler Ev kategorisinde",
    # --- 5 Agu, mimar hukmu: BASLIK KOLU acilinca dogacak olan ve ACIKCA MODEL
    # OLMAYAN kovalar (cihaz/infotainment/aksesuar/govde-tipi/grup adi). Kalici deny:
    # allow envanterine hic girmedikleri icin zaten dogmazlar, buradaki kayit YARGININ
    # kendisidir (yarin baska bir kol ayni jetonu yeniden onerirse sessizce acilmasin).
    ("Audi", "AdBlue"): "dizel egzoz katki sivisi (AdBlue) — arac modeli degil",
    ("Audi", "Coupe"): "govde tipi sozcugu (Audi 80/B2 Coupe) — bagimsiz model adi degil",
    ("BMW", "Adventure"): "GS Adventure donanim/varyant soneki — bagimsiz model degil",
    ("BMW", "Cabrio"): "govde tipi sozcugu (1 Serisi Cabrio) — model degil",
    ("BMW", "Compact"): "govde tipi sozcugu (3 Serisi Compact) — model degil",
    ("BMW", "Connected Ride"): "BMW telefon kizagi AKSESUAR sistemi — arac modeli degil",
    ("Ford", "MK1"): "ciplak kusak degistiricisi (Mk1 Escort/Capri/Transit) — model degil",
    ("Ford", "Sync"): "Ford SYNC infotainment sistemi — arac modeli degil",
    ("Ford", "Truck"): "arac sinifi sozcugu (Ford Truck 1973-1979) — model adi degil",
    ("Opel", "MagSafe"): "Apple manyetik tutucu standardi — arac modeli degil",
    ("Peugeot", "Stellantis"): "sirket/grup adi — arac modeli degil",
    # 6 Agu, mimar hukmu H2: `E-Tech` Renault'nun ELEKTRIFIKASYON/guc aktarma ROZETIDIR
    # (Megane E-Tech, Scenic E-Tech, 5 E-Tech), bagimsiz bir arac modeli DEGIL -> CIPLAK
    # `E-Tech` kovasi (10 urun) SAYFA ACMAZ.
    # 🔴 BILESIK YAZIMLAR KAPANMAZ: `model_olmayan_cift_mi` son-kelime kolu artik YALNIZ
    # KUSAK/DONANIM DEGISTIRICILERINE isler (`ST`, `Mk1`); `E-Tech` degistirici GRAMERINDE
    # DEGIL, bu yuzden `/marka/renault/5-e-tech/` (4 urun) ve `/marka/renault/megane-e-tech/`
    # sayfalari ACIK KALIR. Rozeti tasiyan urunler ayrica taban modele KATLANIR: "Renault 5
    # E-Tech ..." baslikli urunler `/marka/renault/5/` sayfasinda DURUR (turnusol: deny
    # oncesi 14, sonrasi 14 — DUSMEZ).
    ("Renault", "E-Tech"): "elektrifikasyon/guc aktarma rozeti (5 E-Tech, Megane E-Tech) — "
                           "bagimsiz arac modeli degil; urunler taban model sayfasinda kalir",
    ("Skoda", "MagSafe"): "Apple manyetik tutucu standardi — arac modeli degil",
    ("Toyota", "MagSafe"): "Apple manyetik tutucu standardi — arac modeli degil",
    ("Volkswagen", "Cabriolet"): "govde tipi sozcugu — model degil",
    ("Volkswagen", "MK2"): "ciplak kusak degistiricisi — model degil",
    ("Volkswagen", "Mk4"): "ciplak kusak degistiricisi — model degil",
    ("Volkswagen", "iPhone"): "Apple telefon modeli — arac modeli degil (Peugeot emsali)",
    ("Volvo", "MagSafe"): "Apple manyetik tutucu standardi — arac modeli degil",
    ("Volvo", "Sierra"): "deniz yedek parca URETICI markasi (Volvo Penta kayitlarindan) — Volvo'nun modeli degil",
    ("Yamaha", "Quad Lock"): "ucuncu taraf telefon tutucu markasi — Yamaha modeli degil",
    ("Yamaha", "Stage"): "'Stage 2' tuning asamasi ifadesi — model degil",
    # 6 Agu, mimar hukmu (ADIM 3 / hukum B + D — yargisiz kovalarin DENY tarafi):
    # 🔴 `Yamaha|660` CIPLAK SAYIDIR: hangi araci adlandirdigi BELIRSIZ (XT660, MT-660,
    # Raptor 660 …). H1 zaten ciplak sayiyi disarida tutuyor; bu satir hukmu KALICI kilar
    # (yarin bir kol ayni jetonu yeniden onerirse sessizce acilmasin). Tekil giris
    # ACILMADI: 3 urun icin ayri sayfa yargisi verilmedi.
    ("Yamaha", "660"): "ciplak sayi — hangi araci adlandirdigi belirsiz (XT660/Raptor 660); "
                       "arac modeli adi degil, urunler marka sayfasinda kalir",
    # `Westfalia` bir KAMPER DONUSTURUCUSUDUR (Westfalia-Werke); VW Transporter/T3'u
    # donusturur ama VW'nin bir MODELI degildir. Urunler taban model sayfasinda kalir.
    ("Volkswagen", "Westfalia"): "kamper donusturucusu (Westfalia-Werke) — VW'nin arac "
                                 "modeli degil; urunler taban model sayfasinda kalir",
    # 16 Agu, mimar hukumu (K117-B Toyota model kanonu): 6 jeton MODEL DEGIL — sayfalari
    # KAPANIR, urunler taban modelde kalir. Emsaller Ford ST / ST Line / EcoBoost,
    # Yamaha Quad Lock, Volvo Sierra. Yargi marka-ozel.
    ("Toyota", "TRD"): "Toyota Racing Development donanim/performans rozeti — arac modeli "
                       "degil; urunler taban model sayfasinda kalir (Ford ST emsali)",
    ("Toyota", "TRD Pro"): "TRD ile ayni sinif, ayri yazim — arac modeli degil (Ford ST "
                           "Line emsali)",
    ("Toyota", "22RE"): "motor kodu (22R-E) — arac modeli degil (Ford EcoBoost emsali)",
    ("Toyota", "4AGE"): "motor kodu (4A-GE) — arac modeli degil (Ford EcoBoost emsali)",
    ("Toyota", "Scan Gauge"): "ucuncu taraf OBD gosterge markasi (ScanGauge) — Toyota "
                              "modeli degil (Yamaha Quad Lock emsali)",
    ("Toyota", "107"): "`107` Peugeot'nun modelidir (Aygo/C1/107 uclusu ayni araci "
                      "paylasir) — Toyota'nin modeli degil (Volvo Sierra emsali)",
    # 16 Agu, mimar hukumu (K117-C model kanonu — siniflandirmanin MODEL onerilerinin
    # mimar tarafindan REDDEDILEN 5 hatali jetonu, kalici deny):
    ("Toyota", "BRZ"): "BRZ Subaru'nun modeli (Subaru BRZ / Toyota 86 ikizi) — "
                       "Toyota'nin modeli degil",
    ("Subaru", "FR-S"): "FR-S Scion'un modeli (Toyota GT86 / Scion FR-S / Subaru "
                        "BRZ uclusu) — Subaru'nun modeli degil",
    ("Citroen", "107"): "`107` Peugeot'nun modelidir (Aygo/C1/107 uclusu ayni "
                       "araci paylasir) — Citroen'in modeli degil (Toyota|107 emsali)",
    ("Peugeot", "DS"): "DS Automobiles Peugeot'dan AYRI bir markadir — Peugeot'nun "
                      "modeli degil",
    # 29 Eki 2026, KraL (MaCiT ES16+ES17 iki Dellorto kaydi `dellorto` jetonunun sahiplik
    # dagilimini degistirdi -> baslik kolundan yargisiz `Piaggio|dell'orto` dogdu, K21 SIZINTI).
    # 🔴 Hyundai|Coupe'nin USTUNE yazildi: model-uyelik-kapisi M21 mutanti tablonun SON
    # satirina capalanir; yeni giris sona eklenirse capa 0 eslesmeye duser (4. kez olmasin).
    ("Piaggio", "Dell'Orto"): "Dell'Orto karburator URETICISIDIR (ayri marka, katalogda "
                              "`Dellorto`) — Piaggio'nun modeli degil; basliktaki "
                              "'Piaggio Ciao Dell'Orto 13.13' karburator uyumu",
    ("Hyundai", "Coupe"): "govde tipi sozcugu (Audi|Coupe emsali) — bagimsiz model "
                          "adi degil",
}

MODEL_OLMAYAN_CIFT_SAYISI = 41
MODEL_OLMAYAN_CIFT_IMZA = "f9eacb5329f7c9bd"  # arama.model_olmayan_cift_imzasi() ile hesaplandi


def model_olmayan_cift_imzasi():
    """Cift kumesinin ANAHTAR kimligi (S2 dersi: SAYI degil KIMLIK)."""
    return hashlib.sha256(
        json.dumps(sorted("%s|%s" % (a, b) for a, b in MODEL_OLMAYAN_CIFT), ensure_ascii=False)
        .encode("utf-8")).hexdigest()[:16]


# ─────────────────────────────────────────────────────────────────────────────
# DEGISTIRICI SEKILLI SAYFA IZNI — "<taban> <degistirici>" adli YAYIMLANAN kovalarin
# DONMUS envanteri (4 Agu, mimar hukmu; sizinti ekseninin ALLOW tarafi)
#
# NE ICIN: kusak/donanim SEKILLI bir kova sayfa aciyorsa bu bir KARARDIR — ya mesru bir
# kusak sayfasidir (Astra H, Golf 4: kapanmaz hukmu) ya da bir sizintidir (Focus ST).
# Kapi jeneratoru KOSTURUP yayimlanan (marka, canon) KUMESINI cikarir ve bu envanterle
# BIREBIR karsilastirir. Karsilastirma birimi KUME'dir, SAYI degil: bir sayfa olup biri
# dogunca sayi sabit kalir ve sapma gizlenirdi ([[hukum-yanlis-birimde]]).
#
# YENI GIRIS = MIMAR HUKMU: katalog buyudukce yeni bir degistirici-sekilli kova ESIK'i
# gecerse kapi KIRMIZI yanar ve karar ister (allow'a mi deny'a mi). Sessiz sayfa dogmaz.
DEGISTIRICI_SAYFA_IZNI = {
    "Ford|modelt": "Ford Model T — gercek model adi (T harfi degistirici DEGIL)",
    "Opel|asconac": "Ascona C — mesru kusak sayfasi",
    "Opel|astraf": "Astra F — mesru kusak sayfasi",
    "Opel|astrag": "Astra G — mesru kusak sayfasi",
    "Opel|astrah": "Astra H — mesru kusak sayfasi",
    "Opel|astraj": "Astra J — mesru kusak sayfasi",
    "Opel|astrak": "Astra K — mesru kusak sayfasi",
    "Opel|corsac": "Corsa C — mesru kusak sayfasi",
    "Opel|mantab": "Manta B — mesru kusak sayfasi",
    "Opel|tigraa": "Tigra A — mesru kusak sayfasi",
    "Opel|vectrac": "Vectra C — mesru kusak sayfasi",
    "Renault|megane2": "Megane 2 — mesru kusak sayfasi",
    "Renault|megane3": "Megane 3 — mesru kusak sayfasi",
    "Volkswagen|golf4": "Golf 4 — mesru kusak sayfasi",
    "Volkswagen|golfr": "Golf R — mesru donanim/kusak sayfasi (VW'nin R serisi)",
    "Volkswagen|type2": "VW Type 2 (Bulli) — gercek model adi, Type 1'den AYRI arac",
    "Yamaha|tracer7": "Tracer 7 — gercek model adi (motosiklet hacim kirilimi)",
    # 5 Agu — BASLIK KOLU ile ESIK'i gecen, DEGISTIRICI SEKILLI ama GERCEK model adlari
    # (bu envanter SIZINTI eksenidir; ucunun BASLIK-DOGAN yargisi 7 Agu'dan beri H1/H3
    # KURAL KOLUNDAN gelir — anahtarlari kural seklinde oldugu icin BASLIK_DOGAN_ALLOW'da
    # YAZILI DEGIL, bkz. o tablonun TURETME KURALI).
    "Opel|grandlandx": "Opel Grandland X — gercek model adi (X harfi degistirici DEGIL)",
    "Suzuki|wagonr": "Suzuki Wagon R — gercek model adi (R harfi degistirici DEGIL)",
    "Volkswagen|type1": "VW Type 1 (Beetle) — gercek model adi, Type 2'den AYRI arac",
}

DEGISTIRICI_SAYFA_IZNI_SAYISI = 20
DEGISTIRICI_SAYFA_IZNI_IMZA = "62cb38aacebbaa5f"


def degistirici_izni_imzasi():
    return hashlib.sha256(
        json.dumps(sorted(DEGISTIRICI_SAYFA_IZNI), ensure_ascii=False)
        .encode("utf-8")).hexdigest()[:16]


# ─────────────────────────────────────────────────────────────────────────────
# BASLIK KOLUNDAN DOGAN SAYFA IZNI — KURALIN YARGILAYAMADIGI **KALINTI** ENVANTERI
# (5 Agu mimar hukmu: "yargisiz sayfa DOGMAZ" · 7 Agu TURETME HUKMU: kuralin yargiladigi
#  cift BURAYA YAZILMAZ · 7 Agu UYKUDA HUKMU: is yapmayan giris BAYAT DEGILDIR)
#
# NE ICIN: model uyelik yuklemine BASLIKTA TAM KELIME kolu eklendi. Bu kol MEVCUT
# kovalari buyutur (olculdu: 455 sayfa buyudu, 0 kucuLdu) ama bir kismini da ESIK'in
# uzerine tasiyarak YENI SAYFA dogurur. Yeni dogan her kova bir KARARDIR: kimi gercek
# arac modelidir, kimi bir CIHAZ/INFOTAINMENT adidir (`Sync`, `iPhone`, `MagSafe`),
# kimi bir MOTOR AILESI ya da SASI KODUDUR (`M54`, `N47`, `E92`).
#
# 🔴 KURAL FAIL-CLOSED: yargisiz kova SESSIZCE dogmaz. Yargi UC KAYNAKLIDIR ve ikisi
# KURALDIR (marka_model_build.baslik_yargisi_var_mi):
#     (a) BU ENVANTER          — tekil, elle yargilanmis ciftler,
#     (b) H1 sasi/motor kodu   — TEK jeton + en az bir HARF ve en az bir RAKAM,
#     (c) H3 ayri arac adi     — `<taban> <degistirici>`, kuyrugu DONANIM degil.
# Envanterde/kuralda OLMAYAN kova dogmaz — urunu KAYBOLMAZ (marka sayfasinda ve kendi
# gercek model sayfasinda durur; kapi kaybolan=0 olcer).
#
# 🔴 TURETME KURALI (7 Agu, mimar hukmu — 6. tekrari SINIF olarak kapatir):
#   GIRISIN ANAHTARI (b) ya da (c) SEKLINDEYSE O GIRIS BURAYA HIC YAZILMAZ: kural onu
#   ZATEN yargiliyor ve KURAL KOLU KATALOG BUYUDUKCE BAYATLAMAZ. Bu envanter yalnizca
#   kuralin SEKIL OLARAK goremedigi KALINTIYI tasir — uc sinif, hepsi gerekceli:
#     · CIPLAK SAYI          (`86`, `107`, `300`, `340`, `924`; H1'in HARF sartinin disi)
#     · TEK JETON + RAKAMSIZ (`Katana`, `Bora`, `CBR`, `C-Class`; ne H1 ne H3 gorur)
#     · ARAC DISI MUAF       (`Yamaha|P-45`, `Yamaha|Recording Custom`; SEKIL_KURALI_MUAF
#                             kurali o ciftte SUSTURUR, sayfayi yalniz bu giris tasir)
#   OLCULDU (7 Agu, 22.376 urun): 185 kayittan 84'unun ANAHTARI H1/H3 seklindeydi ve giris
#   ISLEVSIZDI -> silindi; asagida 101 kalinti + 1 geri konan (`Mitsubishi|Galant`) = 102.
#   Yayimlanan baslik-dogan sayfa kumesi DEGISMEDI (327 -> 327).
#   Kapi bu borcu K21b ekseninde olcer: anahtari H1/H3 seklinde bir giris KIRMIZI yakar.
#   🔴 OLCUT GIRISIN ANAHTARIDIR, KATALOGTAKI YAZIM DEGIL -> yeni bir urun partisi bu
#   ekseni ASLA kirmizi yakamaz (yasak kume tabana gore turemez).
#
# 🔴 UYKUDA ≠ BAYAT (7 Agu, mimar hukmu — YAYINI 6 PARTI BOYUNCA DURDURAN SINIF):
#   Bir kova jeton yolundan (marka[]/uyum[]) ESIK'i TEK BASINA gecince artik yargiya
#   IHTIYAC DUYMAZ (`baslik_dogan=False`) ve girisi o gun is yapmaz. ESKI olcut
#   (`envanter - yayimlanan_baslik_dogan`) bunu "BAYAT" ilan edip kapiyi KIRMIZI
#   yakiyordu; yani ENVANTERI KATALOG HACMININ FONKSIYONU yapmisti ve her urun partisinde
#   yayini durduruyordu ([[envanter-drift-parti-basina]] · [[tekil-yama-sinifi-kapatmaz]]).
#   HUKUM: giris bir HUKUMDUR, bir SAYAC DEGIL — kova yargiyi sormuyorsa hukum UYKUDADIR
#   (kapi BILGI olarak sayar, KIRMIZI YAKMAZ) ve kova yeniden baslik-dogan olursa sayfayi
#   YINE o hukum tasir. Kirmizi kalan TEK bayatlik: kovanin KENDISI katalogda YOK (OLU) ya
#   da iki giris AYNI kanona cakisiyor — ikisi de katalog hacmine duyarsizdir.
#   ⚠️ 6 Agu ve 7 Agu'da bu yuzden ELLE SILINEN dokuz giris (`Datsun|280Z`, `Honda|VFR 800`,
#   `Nissan|240SX`, `Suzuki|GSF 650`, `Yamaha|FZ1`, `Yamaha|Tracer 900`, `Yamaha|XSR 700`,
#   `Yamaha|XJ 600` H1/H3 kuralindadir — dogru yer kural kolu; `Mitsubishi|Galant` ise
#   TEK JETON RAKAMSIZDIR, yani kural onu GORMEZ: o hukum GEREKSIZ kaybedilmisti ve
#   asagida GERI KONDU (UYKUDA olarak durur, hicbir sayfayi degistirmez).
#
# 🔴 DENY AYRI TUTULUR: "acikca model DEGIL" hukmu MODEL_OLMAYAN_CIFT'e yazilir (kalici,
# marka-ozel); buraya yazilmayan her sey "HENUZ YARGILANMADI" demektir, "reddedildi" degil.
# 🔴 KARSILASTIRMA BIRIMI KUME'dir, SAYI degil (DEGISTIRICI_SAYFA_IZNI ile ayni disiplin).
BASLIK_DOGAN_ALLOW = {
    ("Alfa Romeo", "Alfetta"): "arac/motosiklet model adi",
    ("Alfa Romeo", "Giulietta"): "arac/motosiklet model adi",
    ("Alfa Romeo", "GTV"): "arac/motosiklet model adi",
    ("Alfa Romeo", "Nord"): "arac/motosiklet motor ailesi adi",
    ("Audi", "TT"): "arac/motosiklet model adi",
    ("Chrysler", "300"): "arac/motosiklet model adi",
    ("Chrysler", "Voyager"): "arac/motosiklet model adi",
    ("Citroen", "AX"): "arac/motosiklet model adi",
    ("Citroen", "BX"): "arac/motosiklet model adi",
    # 6 Agu, mimar hukmu (ADIM 3 / hukum A — capraz marka rozetinin TEK ALLOW'u):
    # `Relay` Jumper'in GERCEK Ingiltere rozetidir (ikizin adi degil, KENDI adi) —
    # emsal birebir `Renault|Duster`/`Renault|Logan` satirlaridir.
    ("Citroen", "Relay"): "Citroen Relay = Jumper'in GERCEK Ingiltere rozeti",
    ("Citroen", "XM"): "arac/motosiklet model adi",
    # 13 Agu DS-4: ZX gercek Citroen modeli (1991-1998); H1/H3 sekil yuklemi rakamsiz tek
    # jetonu tanimiyor, sayfa yayinda ve 3 urun tasiyor — tekil envanter girisi.
    ("Citroen", "ZX"): "arac/motosiklet model adi (tek jeton rakamsiz — kural GORMEZ)",
    ("Fiat", "Doblo"): "arac/motosiklet model adi",
    ("Fiat", "Fiorino"): "arac/motosiklet model adi",
    ("Fiat", "Qubo"): "arac/motosiklet model adi",
    ("Ford", "Connect"): "arac/motosiklet model adi",
    ("Ford", "Contour"): "arac/motosiklet model adi",
    ("Ford", "Cortina"): "arac/motosiklet model adi",
    # 6 Agu, mimar hukmu (ADIM 3 / hukum D — TEKIL GERCEK MODEL ADI):
    # Transit/Tourneo **Custom** gercek bir model adidir (govde tipi/donanim sozcugu degil).
    ("Ford", "Custom"): "arac/motosiklet model adi (Transit/Tourneo Custom)",
    ("Ford", "Everest"): "arac/motosiklet model adi",
    ("Ford", "Fairlane"): "arac/motosiklet model adi",
    ("Ford", "Galaxy"): "arac/motosiklet model adi",
    ("Ford", "Territory"): "arac/motosiklet model adi",
    # 6 Agu, mimar hukmu (ADIM 3 / hukum B — CIPLAK AILE ONEKI SAYFA ALIR):
    # `CBR`/`CRF`/`GX` tek bir arac degil bir AILE adidir; musteri parcayi aile adiyla
    # ariyor. Emsal, H3 KURAL KOLUNUN yargiladigi `BMW|K Serisi` ve `2/3/5/6 Serisi`
    # sayfalaridir (aile sayfasi mesru; o ciftler kuralda oldugu icin BURADA YAZILI DEGIL).
    # 🔴 KURAL DEGIL TEKIL GIRIS: sekil kurali (H1/H3) bu jetonlari GORMEZ (tek jeton,
    # rakamsiz) — envanter yalnizca yargilanmis cifti tasir, kural gevsemez.
    ("Honda", "CBR"): "arac/motosiklet AILE adi (CBR serisi)",
    ("Honda", "CR-Z"): "arac/motosiklet model adi",
    ("Honda", "CRF"): "arac/motosiklet AILE adi (CRF serisi)",
    ("Honda", "Dominator"): "arac/motosiklet model adi",
    ("Honda", "Forza"): "arac/motosiklet model adi",
    ("Honda", "GX"): "arac/motosiklet AILE adi (GX motor serisi)",
    ("Honda", "HR-V"): "arac/motosiklet model adi",
    ("Honda", "Hornet"): "arac/motosiklet model adi",
    ("Honda", "Clarity"): "arac/motosiklet model adi",
    # 6 Agu, mimar hukmu (ADIM 3 / hukum D — TEKIL GERCEK MODEL ADI, rakamsiz tek jeton):
    ("Honda", "Legend"): "arac/motosiklet model adi",
    ("Honda", "Magna"): "arac/motosiklet model adi",
    ("Honda", "PCX"): "arac/motosiklet model adi",
    ("Honda", "Prologue"): "arac/motosiklet model adi",
    ("Honda", "Recon"): "arac/motosiklet model adi",
    ("Honda", "Sabre"): "arac/motosiklet model adi",
    ("Honda", "Stepwgn"): "arac/motosiklet model adi",
    ("Honda", "Talon"): "arac/motosiklet model adi",
    ("Honda", "Zoomer"): "arac/motosiklet model adi",
    ("Hyundai", "Accent"): "arac/motosiklet model adi",
    ("Hyundai", "Elantra"): "arac/motosiklet model adi",
    ("Hyundai", "Kona"): "arac/motosiklet model adi",
    ("Hyundai", "Veloster"): "arac/motosiklet model adi",
    ("Jaguar", "S-Type"): "arac/motosiklet model adi",
    ("Kia", "Carnival"): "arac/motosiklet model adi",
    ("Kia", "e-Niro"): "arac/motosiklet model adi",
    ("Kia", "Picanto"): "arac/motosiklet model adi",
    ("Kia", "ProCeed"): "arac/motosiklet model adi",
    ("Kia", "Sedona"): "arac/motosiklet model adi",
    ("Kia", "Spectra"): "arac/motosiklet model adi",
    ("Kia", "Stinger"): "arac/motosiklet model adi",
    ("Mazda", "Demio"): "arac/motosiklet model adi",
    ("Mercedes", "Actros"): "arac/motosiklet model adi",
    # 6 Agu, mimar hukmu (ADIM 3 / hukum C — MERCEDES SINIF ADLARI):
    # `C-Class` ve `E-Klasse` GERCEK Mercedes sinif adlaridir; birlesecek ikizleri YOK
    # (katalogda `Mercedes|C` ya da `Mercedes|E` kovasi bulunmuyor), o yuzden MODEL_ALIAS
    # degil TEKIL GIRIS ile yargilandilar. `A-Class` ve `V-Class` aileleri MODEL_ALIAS ile
    # birlestigi icin resmi uyelikten (baslik kolu OLMADAN) esigi geciyor ve buraya
    # YAZILMAZ — yazilsaydi envanter BAYAT olurdu (kapi K21 kirmizi yakar).
    ("Mercedes", "C-Class"): "arac/motosiklet model adi (Mercedes C sinifi)",
    ("Mercedes", "CLA"): "arac/motosiklet model adi",
    ("Mercedes", "E-Klasse"): "arac/motosiklet model adi (Mercedes E sinifi)",
    ("Mercedes", "GLK"): "arac/motosiklet model adi",
    ("Mercedes", "GLS"): "arac/motosiklet model adi",
    ("Mercedes", "SLK"): "arac/motosiklet model adi",
    ("Mitsubishi", "ASX"): "arac/motosiklet model adi",
    ("Mitsubishi", "Carisma"): "arac/motosiklet model adi",
    # 6 Agu, mimar hukmu (ADIM 3 / hukum B): `Evolution` Lancer Evolution AILESIDIR
    # (`Mitsubishi|Lancer Evolution` cifti H3 KURAL KOLUNDA yargilanir, envanterde YAZILI
    # DEGIL) — ciplak aile adi da sayfa alir.
    ("Mitsubishi", "Evolution"): "arac/motosiklet AILE adi (Lancer Evolution)",
    # 🔴 7 Agu GERI KONDU (UYKUDA hukmu): `Galant` TEK JETON + RAKAMSIZDIR, yani H1/H3
    # kurali onu GORMEZ. Giris 7 Agu'da yalnizca "bugun is yapmiyor" diye silinmisti —
    # bayat degil UYKUDA idi. Kova bir gun yeniden baslik-dogan olursa sayfayi bu hukum
    # tasir; bugun hicbir sayfayi degistirmez (olculdu: sayfa kumesi AYNI).
    ("Mitsubishi", "Galant"): "arac/motosiklet model adi (tek jeton rakamsiz — kural GORMEZ)",
    ("Mitsubishi", "Minicab"): "arac/motosiklet model adi",
    ("Mitsubishi", "i-MiEV"): "arac/motosiklet model adi",
    ("Nissan", "Armada"): "arac/motosiklet model adi",
    ("Nissan", "Juke"): "arac/motosiklet model adi",
    ("Nissan", "Maxima"): "arac/motosiklet model adi",
    ("Nissan", "Murano"): "arac/motosiklet model adi",
    ("Nissan", "Rogue"): "arac/motosiklet model adi",
    ("Nissan", "Stagea"): "arac/motosiklet model adi",
    ("Nissan", "Sunny"): "arac/motosiklet model adi",
    ("Nissan", "Terrano"): "arac/motosiklet model adi",
    ("Nissan", "Tsuru"): "arac/motosiklet model adi",
    ("Nissan", "Versa"): "arac/motosiklet model adi",
    ("Peugeot", "1007"): "arac/motosiklet model adi",
    ("Peugeot", "107"): "arac/motosiklet model adi",
    ("Peugeot", "2008"): "arac/motosiklet model adi",
    ("Peugeot", "206+"): "arac/motosiklet model adi",
    ("Peugeot", "405"): "arac/motosiklet model adi",
    ("Peugeot", "407"): "arac/motosiklet model adi",
    ("Peugeot", "508"): "arac/motosiklet model adi",
    ("Peugeot", "Expert"): "arac/motosiklet model adi",
    ("Peugeot", "Traveller"): "arac/motosiklet model adi",
    ("Porsche", "924"): "arac/motosiklet model adi",
    ("Porsche", "964"): "arac/motosiklet model adi",
    ("Porsche", "986"): "arac/motosiklet model adi",
    ("Porsche", "993"): "arac/motosiklet model adi",
    ("Porsche", "Cayenne"): "arac/motosiklet model adi",
    ("Renault", "Arkana"): "arac/motosiklet model adi",
    ("Seat", "Alhambra"): "arac/motosiklet model adi",
    ("Seat", "Altea"): "arac/motosiklet model adi",
    ("Seat", "Cordoba"): "arac/motosiklet model adi",
    ("Skoda", "Rapid"): "arac/motosiklet model adi",
    ("Suzuki", "Boulevard"): "arac/motosiklet model adi",
    # 6 Agu, mimar hukmu (ADIM 3 / hukum B — CIPLAK AILE ONEKI):
    ("Suzuki", "DR"): "arac/motosiklet AILE adi (DR serisi)",
    ("Suzuki", "Escudo"): "arac/motosiklet model adi",
    ("Suzuki", "Freewind"): "arac/motosiklet model adi",
    ("Suzuki", "GSF"): "arac/motosiklet AILE adi (GSF serisi)",
    ("Suzuki", "GSX"): "arac/motosiklet AILE adi (GSX serisi)",
    ("Suzuki", "Hayabusa"): "arac/motosiklet model adi",
    ("Suzuki", "Katana"): "arac/motosiklet model adi",
    ("Suzuki", "Maruti"): "arac/motosiklet AILE adi",
    ("Suzuki", "RM"): "arac/motosiklet AILE adi (RM/RM-Z kros serisi)",
    ("Subaru", "Sambar"): "arac/motosiklet model adi",
    ("Subaru", "STI"): "arac/motosiklet AILE adi",
    ("Subaru", "XV"): "arac/motosiklet model adi",
    # 🔴 6 Agu, mimar hukmu (ADIM 3 / hukum A — TEKIL GIRIS, KURAL DEGISMEDI):
    # `86` Toyota'nin GERCEK rozetidir (GT86/GR86 kardesleri zaten yayinda) AMA CIPLAK
    # SAYIDIR: H1 sekil kurali ciplak sayiyi DISARIDA tutar ve TUTMAYA DEVAM EDER.
    # Bu satir yalnizca BU cifti acar; `Yamaha|660` gibi diger ciplak sayilar kapali kalir
    # (emsal: `Ford|raptor`/`Yamaha|raptor` ad-cakismasi satirlari — tekil vaka yargisi).
    # Jeton TEHLIKE sinifinda kalir: yalniz marka+model BITISIK ifadeyle eslesir.
    ("Toyota", "86"): "Toyota 86 GERCEK rozet (ciplak sayi — TEKIL giris, H1 kurali disi)",
    ("Toyota", "Matrix"): "arac/motosiklet model adi",
    ("Toyota", "Raize"): "arac/motosiklet model adi",
    ("Toyota", "Starlet"): "arac/motosiklet model adi",
    ("Toyota", "Tercel"): "arac/motosiklet model adi",
    # 16 Agu, mimar hukumu (K117-B Toyota model kanonu): `TRD` Toyota Racing Development
    # donanim/performans ROZETIDIR, bagimsiz arac modeli DEGIL — MODEL_OLMAYAN_CIFT'te deny.
    ("Toyota", "Vitz"): "arac/motosiklet model adi",
    ("Volkswagen", "Bora"): "arac/motosiklet model adi",
    ("Volkswagen", "CC"): "arac/motosiklet model adi",
    ("Volkswagen", "Caravelle"): "arac/motosiklet model adi",
    ("Volkswagen", "Crafter"): "arac/motosiklet model adi",
    ("Volkswagen", "Eos"): "arac/motosiklet model adi",
    ("Volkswagen", "Käfer"): "arac/motosiklet model adi",
    ("Volkswagen", "Multivan"): "arac/motosiklet model adi",
    ("Volkswagen", "Pointer"): "arac/motosiklet model adi",
    ("Volkswagen", "Taos"): "arac/motosiklet model adi",
    ("Volkswagen", "Vento"): "arac/motosiklet model adi",
    # 6 Agu, mimar hukmu (ADIM 3 / hukum D): `Vocho` Beetle'in MEKSIKA lakabidir —
    # gercek bir arac adlandirmasi (emsal `Volkswagen|Käfer` satiri, Almanca lakap).
    ("Volkswagen", "Vocho"): "arac/motosiklet model adi (Beetle'in Meksika adi)",
    ("Volvo", "340"): "arac/motosiklet model adi",
    ("Volvo", "480"): "arac/motosiklet model adi",
    ("Volvo", "Amazon"): "arac/motosiklet model adi",
    ("Yamaha", "Grizzly"): "arac/motosiklet model adi",
    ("Yamaha", "DragStar"): "arac/motosiklet model adi",
    # 🔴 6 Agu, mimar hukmu (ADIM 3 / hukum E — ARAC DISI, TEKIL GIRISLE DOGAR):
    # Yamaha cok-dikey bir markadir; bu iki sayfa GERCEK Yamaha urun modelidir ama ARAC
    # DEGILDIR (P-45 dijital piyano, Recording Custom davul kiti). Sayfalar KALIR — bu
    # katalog arac disi kategorileri de satiyor — ama SEKIL KURALIYLA degil BURADAN dogar:
    # ciftler ayrica SEKIL_KURALI_MUAF'ta ve H1/H3 onlara yargi VERMEZ, boylece kural
    # arka planda rastgele arac disi jetonlara acik kalmaz.
    ("Yamaha", "P-45"): "ARAC DISI urun modeli (dijital piyano) — tekil giris",
    ("Yamaha", "Recording Custom"): "ARAC DISI urun modeli (davul kiti) — tekil giris",
    ("Yamaha", "Seca"): "arac/motosiklet model adi",
    ("Yamaha", "TDM"): "arac/motosiklet AILE adi (TDM serisi)",
    ("Yamaha", "TMAX"): "arac/motosiklet model adi",
    ("Yamaha", "YBR"): "arac/motosiklet model adi",
    ("Yamaha", "XSR"): "arac/motosiklet AILE adi (XSR serisi)",
    ("Yamaha", "XVS"): "arac/motosiklet AILE adi (XVS serisi)",
    # 16 Agu, mimar hukumu (K117-C model kanonu): BASLIK KOLUYLA dogan, >= ESIK(3) urunlu
    # ama yargisiz oldugu icin model listesine hic girmeyen 250 kovadan siniflandirma ile
    # ayiklanan 17 GERCEK MODEL — model listesine girer.
    ("Vespa", "Ciao"): "arac/motosiklet model adi (Piaggio Ciao — Vespa ailesi)",
    ("Vespa", "PX"): "arac/motosiklet model adi",
    ("Vespa", "GTS"): "arac/motosiklet model adi",
    ("Vespa", "Smallframe"): "arac/motosiklet govde AILE adi (Vespa Smallframe)",
    ("Vespa", "Cosa"): "arac/motosiklet model adi",
    ("Vespa", "Bravo"): "arac/motosiklet model adi (Piaggio Bravo — Vespa ailesi)",
    ("Vespa", "Fly"): "arac/motosiklet model adi (Piaggio Fly — Vespa ailesi)",
    ("Vespa", "50"): "arac/motosiklet model adi (Vespa 50 — ikonik tek arac, ciplak "
                    "sayi ama Vespa altinda TEKIL)",
    ("Lexus", "GS"): "arac/motosiklet model adi",
    # `Sierra` Ford'un gercek modelidir; deniz yedek parca ureticisi olarak BASKA
    # markalarda deny (Volvo Sierra emsali) — yargi marka-ozeldir.
    ("Ford", "Sierra"): "arac/motosiklet model adi (Volvo Sierra emsali — yargi "
                        "marka-ozel)",
    ("Mazda", "5"): "arac/motosiklet model adi (Mazda 2/3/6 emsali)",
    # `Duster` Dacia Duster'in Renault yazimidir (ikiz model); tekil girisle dogar.
    ("Renault", "Duster"): "arac/motosiklet model adi (Dacia Duster'in Renault yazimi)",
    ("Renault", "Sandero"): "arac/motosiklet model adi",
    ("Nissan", "Primastar"): "arac/motosiklet model adi",
    # `Genesis` Hyundai'nin 2008-2016 doneminde ayri marka OLMA DAN ONCEki model adidir.
    ("Hyundai", "Genesis"): "arac/motosiklet model adi (marka olmadan onceki adi)",
    ("Peugeot", "203"): "arac/motosiklet model adi",
    ("Yamaha", "Raptor"): "arac/motosiklet model adi (ATV serisi)",
}

BASLIK_DOGAN_ALLOW_SAYISI = 156
BASLIK_DOGAN_ALLOW_IMZA = "ef8e271d4c70109a"  # arama.baslik_dogan_allow_imzasi() ile hesaplandi


def baslik_dogan_allow_imzasi():
    """Envanterin ANAHTAR kimligi (S2 dersi: SAYI degil KIMLIK)."""
    return hashlib.sha256(
        json.dumps(sorted("%s|%s" % (a, b) for a, b in BASLIK_DOGAN_ALLOW),
                   ensure_ascii=False).encode("utf-8")).hexdigest()[:16]


# ─────────────────────────────────────────────────────────────────────────────
# SEKIL KURALI MUAFIYETI — H1/H3 KURALININ YARGI VERMEDIGI (marka, jeton) ciftleri
# (6 Agu, mimar hukmu — ADIM 3 / hukum E)
#
# NE ICIN: H1 (`sasi_motor_kodu_mu`) ve H3 (`ayri_arac_adi_mi`) ARAC TANIMLAYICISI
# hukmudur ve YAZILABILIR bir kuraldir — ama kural jetonun SEKLINE bakar, "bu bir ARAC
# mi" sorusunu bilemez. Olculdu (6 Agu, 19.999 urun): kural 113 sayfa doguruyor ve
# bunlarin 111'i Otomobil/Motosiklet; IKISI ARAC DISI (Yamaha cok-dikey bir marka):
#   /marka/yamaha/p-45/            (4 urun, Elektronik — dijital piyano; H1 sekli)
#   /marka/yamaha/recording-custom/ (3 urun, Oyun/Hobi — davul kiti; H3 sekli)
#
# 🔴 HUKUM: SAYFALAR KALIR (gercek model, gercek parca, bu katalog arac disi kategorileri
# de satiyor) AMA SEKIL KURALIYLA DEGIL, BASLIK_DOGAN_ALLOW'daki TEKIL GIRISLE dogarlar.
# Bu tablo kuralin yargisini o ciftlerde KAPATIR; boylece kural arka planda rastgele
# arac disi jetonlara acik kalmaz ve her yeni arac disi sayfa MIMAR ONUNE gelir.
#
# 🔴 TEK BASINA SAYFA KAPATMAZ / ACMAZ: muaf bir cift envanterde DE varsa dogar, yoksa
# dogmaz. Ikisi AYRI eksendir ve kapi ikisini AYRI olcer (K22).
# 🔴 KARSILASTIRMA BIRIMI KUME'dir, SAYI degil (ROZET_DISI_CIFT ile ayni disiplin).
SEKIL_KURALI_MUAF = {
    ("Yamaha", "P-45"): "dijital piyano (Elektronik) — H1 sekline uyuyor ama ARAC DEGIL",
    ("Yamaha", "Recording Custom"): "davul kiti (Oyun/Hobi) — H3 sekline uyuyor ama "
                                    "ARAC DEGIL",
}

SEKIL_KURALI_MUAF_SAYISI = 2
SEKIL_KURALI_MUAF_IMZA = "03460dcdcdea42c0"


def sekil_kurali_muaf_imzasi():
    """Muafiyet kumesinin ANAHTAR kimligi (S2 dersi: SAYI degil KIMLIK)."""
    return hashlib.sha256(
        json.dumps(sorted("%s|%s" % (a, b) for a, b in SEKIL_KURALI_MUAF),
                   ensure_ascii=False).encode("utf-8")).hexdigest()[:16]


# ─────────────────────────────────────────────────────────────────────────────
# KURATORLU KUSAK ESLEMESI — gramerin GOREMEDIGI kusak/taban baglari (4 Agu, mimar hukmu)
#
# OLCULEN PARCALANMA: /marka/volkswagen/transporter/ 44 urunle yayindayken /t3/ /t4/ /t5/
# /t6/ sayfalari 97 urunle ONDAN AYRI duruyordu. Ayni arac: "T4 parcasi" arayan musteri
# Transporter sayfasindaki 44 urunu GORMUYOR, tersi de dogru.
#
# 🔴 GRAMER BUNU YAKALAYAMAZ: `T4` jetonu `Transporter` tabanini ICERMIYOR — kelime
# sinirindan turetilebilecek bir bag YOK. Bu yuzden KURATORLU esleme sart; kural
# ROZET_DISI_CIFT / KUSAK_DISI_JETON ile AYNI disiplinde: kapali, gerekceli, kimligi donmus.
#
# 🔴 MARKA-OZEL: Mercedes `T1` (Bremer transporter, ayri arac) VW T1'e KATLANMAZ — tablo
# (marka, jeton) ciftiyle anahtarlandigi icin yapisal olarak imkansiz; kapi ayrica bunu
# oldurucu mutantla olcer.
#
# KANONIK AD CIPLAK JETONDUR (mimar karari, olculdu): `?ara=T4` 74 vs `?ara=Transporter T4`
# 15 (~5:1) — T5 97/15, T6 68/8, T3 64/5. Musteri ciplak kusak jetonunu ariyor; sayfa adi
# ve alt bolum basligi `T4`'tur, `Transporter T4` DEGIL.
KUSAK_ESLEME = {
    ("Volkswagen", "T1"): "Transporter",
    ("Volkswagen", "T2"): "Transporter",
    ("Volkswagen", "T3"): "Transporter",
    ("Volkswagen", "T4"): "Transporter",
    ("Volkswagen", "T5"): "Transporter",
    ("Volkswagen", "T6"): "Transporter",
    # T6.1 = T6 makyajı (ayni arac kusagi); disarida birakilsaydi kendi basina duran
    # ucuncu bir sayfa olurdu. MIMAR ONAYI BEKLIYOR (raporda isaretli).
    ("Volkswagen", "T6.1"): "Transporter",
    # Ayni aracin BILESIK yazimlari — yoksa tek urunluk oksuz kovalar olarak kalirlar.
    ("Volkswagen", "Transporter T5"): "Transporter",
    ("Volkswagen", "T4 Transporter"): "Transporter",
    # 16 Agu, mimar hukumu (K117-B Toyota model kanonu): ayni arac birden cok kovaya
    # bolunmus — taban olculen en buyuk/canli kovadir. Kucuk/kod/spyder jetonlari gramer
    # katlamaz, kuratorlu esleme sart.
    ("Toyota", "SW20"): "MR2",                # MR2 ikinci kusak sasi kodu (W20 = SW20)
    ("Toyota", "MR2 SW20"): "MR2",            # bilesik yazim — yoksa oksuz kova
    ("Toyota", "MR2 Spyder"): "MR2",          # ABD pazar adi (roofless roadster)
    ("Toyota", "Prado"): "Land Cruiser",      # Land Cruiser Prado — ayni arac, kisa adi
    ("Toyota", "Land Cruiser Prado"): "Land Cruiser",  # tam yazim
    ("Toyota", "Land Cruiser 200"): "Land Cruiser",    # J200 kusak sasi kodu
    ("Toyota", "FJ40"): "Land Cruiser",       # klasik Land Cruiser ailesi
    ("Toyota", "Land Cruiser FJ40"): "Land Cruiser",   # tam yazim
    ("Toyota", "T25"): "Avensis",             # Avensis 2. kusak (T250) sasi kodu
    ("Toyota", "T27"): "Avensis",             # Avensis 3. kusak (T270) sasi kodu
}

KUSAK_ESLEME_SAYISI = 19
KUSAK_ESLEME_IMZA = "674916073b452620"  # arama.kusak_esleme_imzasi() ile hesaplandi


def kusak_esleme_imzasi():
    return hashlib.sha256(
        json.dumps(sorted("%s|%s|%s" % (a, b, t) for (a, b), t in KUSAK_ESLEME.items()),
                   ensure_ascii=False).encode("utf-8")).hexdigest()[:16]


def model_olmayan_imzasi():
    """Tablonun ANAHTAR kimligi — sessiz buyume/daralma kapida KIRMIZI yakar (S2 dersi:
    SAYI degil KIMLIK; sayiyi sabit tutup uyeyi degistirmek gorunmez kalirdi)."""
    return hashlib.sha256(
        json.dumps(sorted(MODEL_OLMAYAN_JETON), ensure_ascii=False)
        .encode("utf-8")).hexdigest()[:16]

# URETICI EKSENI — GERCEK markalardir ama UYUM ekseni DEGILDIR: bunlar takilan sarf/parcanin
# ureticisidir (buji, tutya, dolgu/yapistirici, tekne boyasi, temizleyici, zimpara, direksiyon
# kablosu). "Bu urun NGK'ya takilir" cumlesi anlamsizdir; "bu urun bir NGK bujisidir" anlamlidir.
# AYRI kume tutulmasinin sebebi: (1) uyum[].marka'da GECERSIZ olmalari fail-closed sart —
# aksi halde "NGK" diye SAHTE bir uyum sayfasi acilir; (2) tek kumede eritilselerdi bu yargi
# kaybolur ve bir sonraki tur onlari yeniden "marka" diye geri koyardi. Bu turda TUKETICISI
# YOKTUR; ileride "uretici/parca markasi" filtresi gerekirse kaynak burasidir.
URETICI_MARKA = frozenset({
    "Bosch",         # 🔴 MIMAR EKI (oneri disi): el aleti = ev sahibi, oto elektrik
                     # parcasi = uretici. Bu CIFT SINIF tam olarak bu kumenin tanimidir;
                     # supheli jeton uyum ekseninde GECERSIZ olur (fail-closed yon).
    "3M",            # zimpara / bant / yapistirici
    "Champion",      # buji (ayrica jeneratör — belirsiz, fail-closed yonu URETICI)
    "Denso",         # buji / elektrik parcasi
    "International", # yat boyasi (AkzoNobel) — ayrica jenerik Ingilizce kelime, capraz-anlamli
    "Martyr",        # tutya / anot
    "NGK",           # buji
    "Nordlinger",    # dolgu / yapistirici
    "Seafirst",      # tekne boyasi
    "Sika",          # dolgu / yapistirici
    "Star Brite",    # tekne bakim kimyasali
    "Teak Wonder",   # tik bakim kimyasali
    "Tecnoseal",     # tutya / anot
    "Teleflex",      # direksiyon/kumanda kablosu (mimarin ornegi)
})

# ELENEN — "marka" onerildi ama MARKA DEGIL (ya da kanonik yazim DEGIL). Kume SAKLANIR ki
# elenmis bir jeton bir sonraki turda sessizce geri sizmasin ve budama aritmetigi
# CALISTIRILABILIR kalsin (kapi: uc kume ayrik + birlesim = 169).
#   jenerik kelime / urun tipi : Generic, Turbo, Motorhome, Android, Victoria
#   motor / donanim adi        : Coyote (Ford 5.0 motoru)
#   standart / kod             : DIN1, CTC
#   tanimsiz tekil jeton       : Canora, DiveTalk, RocketStart, STORM Racing, Toplife
#   jeneriklesmis tur adi      : Mobylette (moped tur adi; Motobecane model hatti)
#   IKIZ YAZIM (K4 kaybeden)   : MINI (Mini=24 > MINI=1) · Mercedes-Benz (Mercedes=1011 >
#                                Mercedes-Benz=21) · Ssangyong (SsangYong=6 > Ssangyong=3)
UYUM_MARKA_ELENEN = frozenset({
    "Android", "CTC", "Canora", "Coyote", "DIN1", "DiveTalk", "Generic", "MINI",
    "Mercedes-Benz", "Mobylette", "Motorhome", "RocketStart", "STORM Racing",
    "Ssangyong", "Toplife", "Turbo", "Victoria",
})

# emekli motor'in URETTIGI oneri kumesinin buyuklugu. Uc kumenin birlesimi buna ESIT olmali —
# esit degilse ya bir jeton sessizce dusmus ya da sozluge oneride OLMAYAN bir deger
# elle eklenmistir. Ikisi de denetimsiz genisleme, kapi KIRMIZI yakar.
UYUM_MARKA_ONERI_SAYISI = 169

# 🔴 SAYI KORUMASI YETMEZ, KIMLIK KORUMASI SART (bagimsiz curutucu olctu, 2 Agu).
# Onceki hal yalnizca BIRLESIMIN BUYUKLUGUNU sabitliyordu. Bu, bir jetonu ELENEN'den
# cikarip IZINLI'ye TASIMAYI gormuyordu: birlesim sabit kaliyor (200), S1 ayrikligi
# bozulmuyor (jeton TASINDI, kopyalanmadi), S4 ikiz uretmiyor. Curutucu tam olarak bunu
# yapti — `Turbo` ELENEN'den IZINLI'ye tasindi ve kapi YESIL kaldi. Yani "elenen jeton
# sessizce geri sizamaz" iddiasi FIILEN YANLISTI: `Generic`/`Motorhome`/`Coyote` gibi
# bilerek elenmis bir jeton denetimsiz sekilde geri donup SAHTE MARKA SAYFASI acabilirdi
# — K2'nin onlemek icin var oldugu seyin ta kendisi.
#
# Cozum: YARGILANMIS BOLUMLEMENIN kimligi donduruluyor. Imza uc bolumun HER BIRI icin
# AYRI hesaplanir; boylece degisim oldugunda HANGI kovanin oynadigi da gorunur (tek
# birlesik hash "bir sey degisti" der, hangisi oldugunu SOYLEMEZ).
#
# ⚠️ BU IMZA DEGISMEMELI. Yargilanmis bolumleme KAPANMIS bir karardir; sozlugu genisletme
# yolu MIMAR EKI kumeleridir ve onlar imzaya GIRMEZ (yani mesru genisleme imzayi
# BOZMAZ). Imza kirmizi yaniyorsa ya kapanmis bir karar yeniden acilmistir — ki bu
# BILEREK ve GORUNUR yapilmali, imza da elle guncellenmeli — ya da jeton kaymasi vardir.
UYUM_MARKA_YARGI_IMZA = ("8d0bdf607d0079f9", "e6c2f91212ba9f04", "cec09f9fee6f6211")
# Bolum buyuklukleri: imza kirmizi yandiginda okunabilir bir ilk teshis verir.
UYUM_MARKA_YARGI_SAYILARI = (139, 13, 17)


def uyum_yargi_bolumleri():
    """YARGILANMIS bolumleme: (izinli−eki, uretici−eki, elenen). Mimar eki DISARIDA."""
    return (sorted(UYUM_MARKA_IZINLI - UYUM_MARKA_MIMAR_EKI),
            sorted(URETICI_MARKA - URETICI_MARKA_MIMAR_EKI),
            sorted(UYUM_MARKA_ELENEN))


def uyum_yargi_imzasi():
    """Yargilanmis bolumlemenin KIMLIK imzasi — bolum basina bir ozet."""
    return tuple(
        hashlib.sha256(json.dumps(b, ensure_ascii=False).encode("utf-8")).hexdigest()[:16]
        for b in uyum_yargi_bolumleri())

# `uyum` ogesinde TANINAN alanlar. Kume KAPALI: taninmayan anahtar REDDEDILIR (sessizce
# YUTULMAZ). Yutulsaydi yazim hatasi (`yıl`, `oem_no`) veri kaybi olarak sessizce gecerdi.
UYUM_ALANLARI = ("marka", "model", "motor", "yil", "oem")

# Serbest metin alanlari (model/motor/oem) icin BEYAZ LISTE — kara liste DEGIL:
# gorulmemis bir enjeksiyon bicimi sessizce gecmesin. Olculdu (1.704 jeton): gecen
# ozel karakterler '-' 82, '.' 8, '&' 3, '/' 2, '+' 1; harflerin TAMAMI Latin; en uzun
# jeton 18 karakter, en cok kelime 3.
#
# AYIRAC ile EK ayrimi KASITLI: ayiraca KONUM kurali uygulanir (asagida), eke uygulanmaz.
#   AYIRAC " -./"  yol/slug anlami tasir -> yalniz IKI alfanumerigin ARASINDA durabilir.
#   EK     "+"     yol anlami YOK, mesru model sonekidir (olculdu: `206+` Peugeot modeli).
# '&' BILEREK HICBIRINDE DEGIL (HTML varlik isareti). OLCULEN BEDEL: bu kural katalogun
# 1.704 jetonundan 3'unu reddeder — 'Briggs & Stratton' (zaten KAPALI marka kumesinde,
# serbest metin kuralindan gecmesi GEREKMEZ), 'K&N' (filtre ureticisi, uyum ekseni degil),
# 'Town & Country' (Chrysler modeli — backfill'de ELE kalir, sayiyla raporlanir).
UYUM_SERBEST_AYIRAC = frozenset(" -./")
UYUM_SERBEST_EK = frozenset("+")
UYUM_SERBEST_AZAMI_UZUNLUK = 40
UYUM_SERBEST_AZAMI_KELIME = 5

# `yil` araligi. 0 = ACIK UC ve YALNIZ son elemanda gecerlidir ([2015, 0] = "2015'ten beri").
# [0, 2015] REDDEDILIR: acik BAS diye bir sey yok, 0 orada veri hatasidir.
UYUM_YIL_ACIK_UC = 0
UYUM_YIL_EN_ERKEN = 1900
UYUM_YIL_EN_GEC = 2100

_MODEL_AYIRAC_RE = re.compile(r"[.\-\s]")


def _latin_harf(c):
    """Harf VE Latin yazisinda mi? Kiril/Yunan homoglifi ('А', 'Ѕ') buradan GECMEZ —
    gorunuste ayni, normalize sonucu FARKLI bir jeton uretir (sessiz ikiz uretici)."""
    return c.isalpha() and unicodedata.name(c, "").startswith("LATIN")


def uyum_marka_kanonik(deger):
    """Ham jetonu KANONIK markaya indirir ya da "" (kume disi / bicimsiz).

    🔴 SESSIZ KIRPMA YOK — uyelik testi HAM deger uzerinde yapilir. ' Ford' KABUL EDILMEZ;
    kabul edilseydi (strip() uyelik testinin ICINE alinsaydi) kataloga ' Ford', D1'e 'Ford'
    giderdi: site ile Ege ayni urunu FARKLI yazimla gorurdu ve hicbir hash/senkron ekseni
    bunu yakalamazdi. Bu tam olarak `altkategori`de OLCULEN kusurdur (1 Agu, ' Elektrik').

    KABUL EDILEN deger AYNEN doner -> "kataloga yazilan metin" ile "D1'e giden metin"
    ayrisamaz (ucuncu bir hal yoktur).
    """
    if not isinstance(deger, str):
        return ""
    if deger not in UYUM_MARKA_IZINLI:
        return ""
    return deger


def model_metin(deger):
    """`model`/`motor`/`oem` alanlarinin KANONIK metin bicimi — TEK KAYNAK.

    altkategori_metin ile AYNI SOZLESME: sebebi() kanonik OLMAYAN her degeri REDDEDER,
    kanonik() ise kabul edilen degeri BU fonksiyondan gecirir. Yani katalog metni ile D1
    metni ayni fonksiyondan turer ve AYRISAMAZ.
    """
    if not isinstance(deger, str):
        return ""
    return deger.strip()


def model_normalize(deger):
    """Model IKIZ tespiti icin katlama anahtari — kataloga/D1'e ASLA YAZILMAZ.

    K4: ayni araci anlatan farkli ham yazimlar TEK anahtara duser
    (`F-150` == `F150`, `XSR 700` == `XSR700`, `ID.Buzz` == `ID Buzz`, `Zoé` == `Zoe`),
    ama FARKLI araclar ayrik kalir (`Focus` != `Focuss`).

    Model kumesi ACIK oldugu icin onceden sayilamaz; ikiz ancak KATLAMA ile gorulur.
    Katlama norm()'dan (sitenin TEK kaynagi) turer -> ikinci bir Turkce kucultme kopyasi
    dogmaz. Uzerine NFKD aksan soyme + [.-bosluk] silme gelir.
    """
    m = model_metin(deger)
    if not m:
        return ""
    m = norm(m)
    m = "".join(c for c in unicodedata.normalize("NFKD", m)
                if not unicodedata.combining(c))
    return _MODEL_AYIRAC_RE.sub("", m)


# Kapali kumenin NORMALIZE anahtarlari. Modul yuklenirken BIR KEZ turetilir — kumenin
# KENDISINDEN, ikinci bir liste tutulmaz (ikiz tanim yasagi).
_UYUM_MARKA_ANAHTARLARI = frozenset(model_normalize(m) for m in UYUM_MARKA_IZINLI)


def marka_varyanti_sebebi(ad, deger):
    """model/motor degeri KAPALI kumedeki bir markanin YAZIM VARYANTI mi? Sebep ya da None.

    🔴 NEDEN SART (bu tur olculdu): kumeye `Kia` ve `Smart` girdi; katalogda `KIA` (1) ve
    `SMART` (1) yazimlari da var. Kural olmasaydi backfill `marka: "Kia"` ile `model: "KIA"`
    yazabilir, AYNI gercek iki ayri alanda iki ayri sayfa uretirdi — S4'un sozluk ICINDE
    yasakladigi ikizin marka/model SINIRINDAN sizan hali. Sinir da kapatiliyor.

    OLCUM (16.874 kayit, 1.704 jeton): kumeye duson AMA kanonik olmayan yazim TAM 7 tane —
    `BaoFeng`(1), `Citroën`(4), `Ikea`(2), `KIA`(1), `MINI`(1), `SMART`(1), `Ssangyong`(3).
    Yedisi de gercekten MARKA yazimidir, yani kuralin YANLIS-POZITIFI OLCULEN VERIDE 0.
    """
    n = model_normalize(deger)
    if not n or n not in _UYUM_MARKA_ANAHTARLARI:
        return None
    return ("%s KAPALI marka kumesindeki bir markanin YAZIM VARYANTI (%r -> %r) — marka "
            "`marka` alanina yazilir, model/motor alanina DEGIL" % (ad, deger, n))


# 🔴 MARKA ADINI TASIYAN GERCEK MODEL — KAPALI CIFT TABLOSU (22 Eki 2026, 16. tur DS).
# `DS` kumeye girince klasik Citroen DS (1955–75, Citroen rozetiyle satildi; DS Automobiles
# 2014'te ayrildi) iki yoldan OLUYORDU (OLCULDU): `uyum_ogesi_sebebi` model "DS"yi marka
# varyanti diye REDDETTI (uyum-kapisi A1 7 ihlal) ve model sayfa ureteci "DS" jetonunu
# MARKA saydi -> CANLI `/marka/citroen/ds/` dogmadi (model-uyelik K19 "envanterde var
# uretimde yok"). Istisna CIFT bazinda ve TAM yazimladir: `(marka, model)` tabloda AYNEN
# yoksa kural aynen isler — baska marka (`Peugeot|DS`), varyant yazim (`Citroen|ds`,
# `Citroen|D.S.`) ve `motor` alani bundan YARARLANAMAZ. Tablo ELLE ve KAPALIDIR; okuyucular:
# `marka_adli_model_mi()` (uyum_ogesi_sebebi), `marka_model_build.MARKA_ADLI_MODEL`
# (marka_jetonu_mu -> sayfa ureteci + cip indeksi) ve model-uyelik (a) ekseni (BAGIMSIZ).
# Icerigi `tools/ds-marka-kabul-kapisi.py` KONTROL'u dondurur: sessiz buyume KIRMIZI.
MARKA_ADLI_MODEL_IZINLI = frozenset({
    ("Citroen", "DS"),
})


def marka_adli_model_mi(marka, model):
    """(marka, model) KAPALI tabloda TAM yazimla var mi? Var ise model, ADI kapali kumedeki
    bir markayla ayni olsa da o markanin GERCEK modelidir (marka jetonu sayilmaz)."""
    return (marka, model) in MARKA_ADLI_MODEL_IZINLI


# ─────────────────────────────────────────────────────────────────────────────
# BILESIK MARKA ADI — `Mercedes-Benz` -> `Mercedes` (Okan hukmu, tools/paket-bilesik-marka.md)
#
# 🔴 NEDEN AYRI FONKSIYON, `marka_varyanti_sebebi()`'ye EKLENMEDI: yukaridaki 7'li kume
# olculmus bir YAZIM VARYANTI listesidir (`KIA`/`Kia`, `MINI`/`Mini` — ayni adin farkli
# YAZIMI). `Mercedes-Benz` yazim varyanti DEGILDIR: kanonik markayi ICEREN, kendi basina
# dogru yazilmis bir BILESIK ADDIR. Iki kural sinifini tek fonksiyonda eritmek 7'li capayi
# anlamsiz kilardi (MaCiT'in kova ayrimi o capaya dayaniyor). Ayri sinif -> ayri tablo,
# ayri fonksiyon, ayri iddia. Bu blok `marka_varyanti_*`nin BAYRAGINI OKUMAZ ve tersi de
# dogrudur -> iki BAGIMSIZ kod yolu, iki AYRI iddia ([[beyan-edilmis-survivor]]).
#
# 🔴 GENEL NORMALIZASYON YASAK. "Tire/bosluk kirp, iceriyorsa esle" turu bir kural
# YAZILMAZ: mesru jetonlari yer (OLCULEN katalog verisi — `F-150`, `Rolls-Royce`,
# `D2-55`, `206+`, `K5`). Tablo KAPALI ve ELLE yazilmistir; tabloda OLMAYAN bir bilesik ad
# sessizce eslenmez, OLDUGU GIBI kalir (fail-closed = uydurma esleme YOK).
#
# ⚠️ TEK TOHUM. Okan yalnizca bu esitligi verdi. Tablonun buyumesi GORUNUR bir karardir;
# kabul testi tablonun ICERIGINI dondurur, yani sessiz genisleme kapi KIRMIZI yakar.
BILESIK_MARKA_KANONIK = {
    "Mercedes-Benz": "Mercedes",
}


def bilesik_marka_kanonik(deger):
    """Bilesik marka adini KAPALI tablodan kanonik markaya indirir.

    Tabloda YOKSA deger AYNEN doner (uyum_marka_kanonik gibi "" DONDURMEZ: burasi bir
    UYELIK testi degil, bir ESLEME'dir; eslemesi olmayan deger gecerli olabilir).
    Metin olmayan deger de aynen doner -> cagiran taraf tip kontrolunu kaybetmez.
    """
    if not isinstance(deger, str):
        return deger
    return BILESIK_MARKA_KANONIK.get(deger, deger)


def bilesik_marka_sebebi(deger):
    """Deger KANONIKLESTIRILMESI GEREKEN bir bilesik marka adi mi? Sebep ya da None.

    UYELIK testidir (tablonun ANAHTARI mi), esleme sonucuna BAKMAZ: tablonun degeri
    yanlis yazilsa bile "bu deger tabloya tabidir" yargisi ayakta kalir -> iki eksen
    (esleme dogru mu / hangi kayitlar tabloya tabi) ayri ayri olculebilir.
    """
    if not isinstance(deger, str) or deger not in BILESIK_MARKA_KANONIK:
        return None
    return ("%r BILESIK marka adidir ve kanonik markaya indirilir (%r) — kapali tablo, "
            "genel normalizasyon YOK" % (deger, BILESIK_MARKA_KANONIK[deger]))


# ── TABLONUN BUYUME KURALI (2 Agu, ikinci tur — OLCULDU, uydurulmadi) ────────────────
# Birinci tur tabloyu TEK TOHUMLA acti ve "buyume GORUNUR bir karardir" dedi ama buyumenin
# OLCUTUNU yazmadi. Olcut yoksa bir sonraki tur "bu da bilesik ad" diye herhangi bir jetonu
# koyar; kapi yalnizca "tablo degisti" der, DOGRU MU diye SORMAZ.
#
# 🔴 IKI EKSENLI OLCUT (ikisi de gercek katalogda olculur, ikisi de kapida CALISIR):
#   (1) SITE UYUMU — index.html'in KENDI kuratorlu katlamasi (markaKatla / TANINMIS_MARKALAR;
#       Python portu tools/marka_katla.py) jetonu ZATEN ayni kanonik markaya katliyor mu?
#       Katliyorsa tablo yalnizca D1/Ege tarafini siteyle AYNI hale getirir (ayrisma 0).
#       KATLAMIYORSA tablo, katalogu ve D1'i sitenin hukmuyle CELISKIYE sokar — musteri
#       sitede bir sey, Ege'de baskasini gorur ve hicbir alarm calmaz.
#   (2) FAYDA — esleme, kaydin `marka` dizisine kanonik markayi GERCEKTEN kazandiriyor mu?
#       Kazandirmiyorsa (marka zaten ayni kayitta duruyorsa) esleme hicbir sey kazandirmadan
#       yalnizca MODEL belirtecini yok eder.
#
# OLCUM (16.874 kayit, 2 Agu): "kanonik markayi BILESEN olarak iceren" 25 tekil jeton var.
# Biri tabloda (`Mercedes-Benz`: site katliyor ✓, fayda 21 kayit ✓). Kalan 24'un HICBIRI
# olcutu gecmiyor ve asagida SINIFIYLA kayda geciyor — bir sonraki tur ayni jetonlari
# yeniden "kesfetmesin" ve karar yeniden tartisilmasin (UYUM_MARKA_ELENEN deseni).
#
#   AYRISMA (4 jeton / 5 kayit): site KATLAMIYOR -> yazilirsa katalog+D1 site ile ayrisir.
#     `Pajero Mini` (2)  Mitsubishi MODELI; `Mini` marka sayfasina yazilsaydi bir Mitsubishi
#                        parcasi SAHTE bir MINI marka sayfasi acardi (K2'nin onlemek icin
#                        var oldugu sey). Olculdu: markaKatla -> 'Pajero Mini'.
#     `iPad Mini 4` (1)  Apple urunu; ayni sahte-MINI hatasi, daha da acik.
#     `Range Rover` (1)  Land Rover MODELI; `Rover` AYRI bir marque'dir — esleme yanlis
#                        ureticiye baglardi. Kayit zaten `Land Rover` tasiyor.
#     `Formula Renault` (1) Tek koltuklu YARIS SERISI; marque `Renault` ile ayni sey DEGIL.
#                        Site de katlamiyor -> yazim katalogu siteden ayirirdi.
#
#   FAYDASIZ (20 jeton / 40 kayit): site KATLIYOR (olcut 1 ✓) ama kanonik marka ZATEN ayni
#     kaydin `marka` dizisinde -> D1 kazanci OLCULDU ve 0. Bunlar bilesik MARKA ADI degil,
#     "<marka> <model>" bicimindeki MODEL jetonlaridir (`Peugeot 205`, `Volvo 240`,
#     `Renault 5 E-Tech`, `Citroën C1`, `Toyota 86`, `Porsche 944` ...). Eslenselerdi tek
#     etkileri model belirtecini `marka` dizisinden dusurmek olurdu: kazanc 0, kayip gercek.
BILESIK_RED_SINIFLARI = ("AYRISMA", "FAYDASIZ")

BILESIK_MARKA_REDDEDILEN = {
    "Formula Renault": ("Renault", "AYRISMA"),
    "Pajero Mini": ("Mini", "AYRISMA"),
    "Range Rover": ("Rover", "AYRISMA"),
    "iPad Mini 4": ("Mini", "AYRISMA"),
    "Citroen C1": ("Citroen", "FAYDASIZ"),
    "Citroën BX": ("Citroen", "FAYDASIZ"),
    "Citroën C1": ("Citroen", "FAYDASIZ"),
    "Citroën C5": ("Citroen", "FAYDASIZ"),
    "Peugeot 203": ("Peugeot", "FAYDASIZ"),
    "Peugeot 205": ("Peugeot", "FAYDASIZ"),
    "Peugeot 206": ("Peugeot", "FAYDASIZ"),
    "Peugeot 207": ("Peugeot", "FAYDASIZ"),
    "Peugeot 208": ("Peugeot", "FAYDASIZ"),
    "Peugeot 306": ("Peugeot", "FAYDASIZ"),
    "Peugeot 307": ("Peugeot", "FAYDASIZ"),
    "Peugeot 308": ("Peugeot", "FAYDASIZ"),
    "Peugeot 5008": ("Peugeot", "FAYDASIZ"),
    "Porsche 911": ("Porsche", "FAYDASIZ"),
    "Porsche 944": ("Porsche", "FAYDASIZ"),
    "Renault 17": ("Renault", "FAYDASIZ"),
    "Renault 5": ("Renault", "FAYDASIZ"),
    "Renault 5 E-Tech": ("Renault", "FAYDASIZ"),
    "Toyota 86": ("Toyota", "FAYDASIZ"),
    "Volvo 240": ("Volvo", "FAYDASIZ"),
}

# Reddedilen KUMENIN kimligi (S2 dersi: sayiyi sabit tutup uyeyi degistirmek gorunmez
# kalirdi). Yalniz ANAHTARLAR imzalanir — hedef/sinif alanlari AYRI eksenlerde olculur,
# tek imzaya baglansalardi o eksenleri kiran mutant bu imzaya sirtini dayar ve ayirt
# edici olmaktan cikardi ([[beyan-edilmis-survivor]]).
BILESIK_RED_IMZA = "916a9f4285eae12e"
BILESIK_RED_SAYISI = 24

_BILESIK_BILESEN_RE = re.compile(r"[ \-/_.]+")


def bilesik_red_imzasi():
    """Reddedilen aday kumesinin ANAHTAR kimligi — tek satir teshis verir."""
    return hashlib.sha256(
        json.dumps(sorted(BILESIK_MARKA_REDDEDILEN), ensure_ascii=False)
        .encode("utf-8")).hexdigest()[:16]


def bilesik_ad_bileseni(deger):
    """DENETIM EKSENI — jeton, KAPALI marka kumesindeki bir markayi BILESEN olarak mi tasiyor?

    Dondurur: bulunan ham bilesenlerin sirali demeti (bos demet = bilesik aday DEGIL).

    🔴 BU BIR ESLEME KURALI DEGILDIR, BIR TARAMA EKSENIDIR. `bilesik_marka_kanonik()` bu
    fonksiyonu CAGIRMAZ ve cagirmayacak: cagirsaydi paketin acikca YASAKLADIGI genel
    normalizasyonun ta kendisi olurdu ve olculen sahte esleseler dogardi (`Pajero Mini` ->
    `Mini`, `Range Rover` -> `Rover`, `iPad Mini 4` -> `Mini`). Islevi yalnizca kapinin
    gercek katalogda ADAY jetonlari GORUNUR kilmasi ve tablo/red kayitlarinin gercekten bu
    sinifa ait oldugunu dogrulamasidir.

    Anahtarlar `_UYUM_MARKA_ANAHTARLARI`DAN turer (ikinci liste tutulmaz) — kume buyurse
    tarama da buyur, ikiz tanim dogmaz. Jetonun KENDISI kanonik bir markaysa bilesen
    aranmaz (o zaten bilesik ad degil, markanin kendisidir).
    """
    if not isinstance(deger, str) or not deger.strip():
        return ()
    # Jetonun KENDISI kanonik markaysa aday DEGILDIR (`Volvo Penta`, `Land Rover`,
    # `Alfa Romeo`) — bunlar kumenin KENDI uyeleridir. Bu dal olmasaydi `Volvo Penta`
    # "Volvo iceren bilesik ad" diye taranirdi ve tam da `[[uyum-marka-mimar-eki]]`
    # notunun AYRI ev sahibi ilan ettigi jetonu geri katlamaya davet ederdi.
    if model_normalize(deger) in _UYUM_MARKA_ANAHTARLARI:
        return ()
    parcalar = [p for p in _BILESIK_BILESEN_RE.split(deger) if p]
    if len(parcalar) < 2:
        return ()
    bulunan = []
    for i in range(len(parcalar)):
        for j in range(i + 1, len(parcalar) + 1):
            # TUM jetonu kapsayan dilim ATLANIR: o zaman deger bilesik ad degil, markanin
            # KENDISIDIR (`Alfa Romeo`, `Volvo Penta`) — bileseni olmaz.
            if i == 0 and j == len(parcalar):
                continue
            ham = " ".join(parcalar[i:j])
            if model_normalize(ham) in _UYUM_MARKA_ANAHTARLARI and ham not in bulunan:
                bulunan.append(ham)
    return tuple(sorted(bulunan))


def bilesik_marka_fayda_kazanci(katalog, jeton, hedef):
    """Esleme yazilsaydi KAC kaydin `marka` dizisi `hedef` markayi YENI kazanirdi?

    FAYDA ekseninin olculebilir birimi. 0 ise esleme hicbir sey kazandirmaz — yalnizca
    jetonun kendisini (cogunlukla bir MODEL belirtecini) dizi disina iter.
    """
    n = 0
    for u in katalog:
        if not isinstance(u, dict):
            continue
        marka = u.get("marka")
        if isinstance(marka, list) and jeton in marka and hedef not in marka:
            n += 1
    return n


def arama_jetonu_korunuyor(u, jeton):
    """`jeton` sorgusu bu kaydi HALA buluyor mu? (sitenin KENDI ucluşu ile olculur)

    haystack() + tokenlar() + esles() = index.html'in arama yolunun birebir karsiligi.
    Ikinci bir arama kopyasi YAZILMAZ: kopya yazilsaydi "kapida yesil, sitede kayip"
    ayrismasi dogar ve tam da onlemek istedigimiz sessiz kayip olculemez hale gelirdi.
    """
    return esles(haystack(u), tokenlar(jeton))


def bilesik_marka_kanoniklestir(u):
    """Kaydin `marka` dizisinin BILESIK-AD kanoniklestirilmis hali — ARAMA JETONU KAYIPSIZ.

    🔴 BU PAKETIN VARLIK SEBEBI. `marka` yalnizca bir etiket degil, ARAMA METNIDIR
    (haystack() ve ege_govde() onu okur). `Mercedes-Benz` -> `Mercedes` yazildiginda
    "Mercedes-Benz" sorgusu tek bir jetona ayrisir (`mercedes-benz`) ve ALT-DIZE olarak
    aranir; ham yazim kaydin arama metninden tamamen dustuyse urun o sorguyla BULUNAMAZ.
    Hicbir alarm calmaz — sessiz kayip sinifi.

    OLCULDU (16.874 kayit): `marka` alaninda `Mercedes-Benz` tasiyan 21 kayit var; duz
    kanoniklestirme bunlarin 5'inde sorgu jetonunu DUSURUYOR (kalan 16'sinda ham yazim
    baslik/aciklamada oldugu icin ayakta kaliyor).

    KURAL: kanoniklestirme once yapilir, SONRA sonuc kaydin arama metninde OLCULUR. Jeton
    dustuyse ham yazim dizinin SONUNA ARAMA TAKMASI olarak korunur.
      - Kayip YOKSA takma EKLENMEZ -> arama yuzeyi GENISLEMEZ (gereksiz genisleme de bir
        davranis degisikligidir; `Mercedes` tasiyan 1.011 kayit bundan ETKILENMEZ).
      - `marka` cipleri/sayfalari zaten katliyor (index.html markaKatla: `Mercedes-Benz`
        -> `Mercedes`, ayni urunde baz+varyant cifti TEK sayilir) -> takma SAHTE marka
        sayfasi ACMAZ, yalnizca arama metnini korur.
    Bilesik ad TASIMAYAN kayitta cikti girdiyle BIREBIR aynidir (regresyon 0).
    """
    marka = list(u.get("marka") or [])
    yeni, dusen = [], []
    for m in marka:
        k = bilesik_marka_kanonik(m)
        if k != m:
            dusen.append(m)
        if k not in yeni:
            yeni.append(k)
    if not dusen:
        return yeni
    aday = dict(u, marka=yeni)
    for ham in dusen:
        if not arama_jetonu_korunuyor(aday, ham) and ham not in yeni:
            yeni.append(ham)
    return yeni


def _serbest_sebebi(ad, deger):
    """model/motor/oem gibi ACIK metin alani gecerli mi? Sebep metni ya da None.

    BOS/eksik GECERLIDIR (alanlar opsiyonel). Kural BEYAZ LISTEDIR: yalniz Latin harf,
    rakam ve UYUM_SERBEST_AYIRAC gecer -> HTML/SQL benzeri her deger ('<b>', "' OR 1=1--",
    '${x}', ';DROP') ve Latin disi homoglif REDDEDILIR.
    """
    if deger is None:
        return None
    if not isinstance(deger, str):
        return "%s metin olmali, %s degil" % (ad, type(deger).__name__)
    d = model_metin(deger)
    # 🔴 FAIL-CLOSED, SESSIZ DUZELTME DEGIL (altkategori_sebebi ile ayni cizgi).
    if d != deger:
        return ("%s KANONIK DEGIL: %r — bas/son bosluk tasiyor; kanonik bicim %r"
                % (ad, deger, d))
    if not d:
        return None
    if len(d) > UYUM_SERBEST_AZAMI_UZUNLUK:
        return "%s cok uzun (%d > %d karakter)" % (ad, len(d), UYUM_SERBEST_AZAMI_UZUNLUK)
    if len(d.split()) > UYUM_SERBEST_AZAMI_KELIME:
        return "%s cok fazla kelime (%d > %d)" % (ad, len(d.split()),
                                                  UYUM_SERBEST_AZAMI_KELIME)
    govde = False
    for c in d:
        if c.isdigit() or _latin_harf(c):
            govde = True
            continue
        if c in UYUM_SERBEST_AYIRAC or c in UYUM_SERBEST_EK:
            continue
        return ("%s izinsiz karakter (%r) — beyaz liste: Latin harf, rakam, %r"
                % (ad, c, "".join(sorted(UYUM_SERBEST_AYIRAC | UYUM_SERBEST_EK))))
    if not govde:
        return "%s alfanumerik govde tasimiyor (%r)" % (ad, d)
    # 🔴 AYIRAC KONUMU DA KURALDIR — karakter beyaz listesi TEK BASINA YETMEZ (OLCULDU:
    # '../../etc/passwd' yalniz '.', '/' ve harf tasidigi icin karakter suzgecinden GECTI
    # ve V10 ekseni bu turda KIRMIZI yandi). Ayirac ancak IKI alfanumerigin ARASINDA
    # durabilir: bas/son ayirac ve ARDISIK ayirac reddedilir -> '..', '//', './' ve
    # bas/son nokta bicimleri kapanir. Mesru veriyi kesmez (olculdu): 'F-150', '5.0',
    # 'ID.Buzz', '85.12.345/A', 'Quad Lock', '206+' gecer.
    if d[0] in UYUM_SERBEST_AYIRAC or d[-1] in UYUM_SERBEST_AYIRAC:
        return "%s ayirac ile basliyor/bitiyor (%r)" % (ad, d)
    for onceki, simdiki in zip(d, d[1:]):
        if onceki in UYUM_SERBEST_AYIRAC and simdiki in UYUM_SERBEST_AYIRAC:
            return ("%s ARDISIK ayirac (%r) — yol gecisi/bicim bozuklugu sinyali"
                    % (ad, onceki + simdiki))
    return None


def uyum_yil_sebebi(deger):
    """`yil` gecerli mi? Sebep metni ya da None.

    GECERLI: [] (bilinmiyor — UYDURMA YOK) · [bas, son] · [bas, 0] (acik uc).
    GECERSIZ: tek elemanli, ikiden fazla, metin ("2015"), bool (True), ters aralik,
    acik BAS ([0, 2015]), aralik disi yil.
    """
    if deger is None:
        return None
    if not isinstance(deger, list):
        return "yil dizi olmali, %s degil" % type(deger).__name__
    if not deger:
        return None
    if len(deger) != 2:
        return "yil [bas, son] olmali (%d elemanli) — acik uc icin [bas, 0]" % len(deger)
    bas, son = deger
    for ad, v in (("bas", bas), ("son", son)):
        # 🔴 bool BILEREK ELENIR: Python'da isinstance(True, int) -> True. Kontrol
        # olmasaydi [True, False] "[1, 0]" diye GECERDI (stokta_kanonik'teki tuzagin aynisi).
        if isinstance(v, bool) or not isinstance(v, int):
            return "yil %s tam sayi olmali, %r degil" % (ad, v)
    if not (UYUM_YIL_EN_ERKEN <= bas <= UYUM_YIL_EN_GEC):
        return ("yil bas %d araligin disinda (%d–%d) — 0 yalniz SON elemanda acik uctur"
                % (bas, UYUM_YIL_EN_ERKEN, UYUM_YIL_EN_GEC))
    if son == UYUM_YIL_ACIK_UC:
        return None
    if not (UYUM_YIL_EN_ERKEN <= son <= UYUM_YIL_EN_GEC):
        return "yil son %d araligin disinda (%d–%d)" % (son, UYUM_YIL_EN_ERKEN,
                                                        UYUM_YIL_EN_GEC)
    if son < bas:
        return "yil araligi TERS: [%d, %d]" % (bas, son)
    return None


def uyum_ogesi_sebebi(oge):
    """Tek bir `uyum` ogesi gecerli mi? Sebep metni ya da None."""
    if not isinstance(oge, dict):
        return "uyum ogesi sozluk olmali, %s degil" % type(oge).__name__
    fazla = sorted(k for k in oge if k not in UYUM_ALANLARI)
    if fazla:
        return ("taninmayan alan %s — izinli: %s (yazim hatasi sessizce YUTULMAZ)"
                % (fazla, ", ".join(UYUM_ALANLARI)))
    ham = oge.get("marka")
    if uyum_marka_kanonik(ham) == "":
        return ("marka ZORUNLU ve KAPALI kumeden olmali — %r kumede YOK "
                "(kume %d deger; bosluklu/kucuk-buyuk harf farkli yazim da REDDEDILIR)"
                % (ham, len(UYUM_MARKA_IZINLI)))
    for ad in ("model", "motor", "oem"):
        sebep = _serbest_sebebi(ad, oge.get(ad))
        if sebep:
            return sebep
    for ad in ("model", "motor"):
        if ad == "model" and marka_adli_model_mi(ham, oge.get(ad)):
            continue
        sebep = marka_varyanti_sebebi(ad, oge.get(ad))
        if sebep:
            return sebep
    return uyum_yil_sebebi(oge.get("yil"))


def marka_uyumdan_turet(u):
    """K5 — `marka` alaninin `uyum`dan TURETILMIS hali (tekil, ilk gorulme sirasinda).

        marka = tekillestir( uyum[].marka + uyum[].model )

    IKIZ TANIM YASAGI: `marka` ile `uyum` ayni gercegi iki yerde tutar ve SESSIZCE
    ayrisir. Kural: `uyum` varsa `marka` ondan TURETILIR, elle yazilmaz.

    🔴 MODEL DE GIRER — KURAL 2 AGU'DA DEGISTI, SEBEBI OLCULDU. Once yalniz
    `uyum[].marka` turetiliyordu. Ama bugunku `marka` alani marka VE model karisimidir
    (olculdu: 6.918 kayit tam 2 elemanli, `["Ford","Focus"]` bicimi) ve `marka`
    haystack()/ege_govde() araciligiyla ARAMA metnine giriyor. Yalniz markadan
    turetseydik backfill iner inmez `Focus` haystack'ten DUSER ve "focus" aramasi
    yalnizca baslik/aciklamadan eslesirdi: SESSIZ bir arama kaybi, hicbir alarm calmaz.
    Model de girince `marka` bugunku anlamini BIREBIR korur -> arama yuzeyi degismez,
    parite riski sifir ve haystack genisletmesi backfill'i BLOKLAMAZ (paket §5'teki
    sira bagimliligi kalkti).

    SIRA KASITLI: her oge icin ONCE marka SONRA model -> bugunku `["marka", "model"]`
    dizilimi korunur. `motor`/`oem` GIRMEZ: bunlar bugun `marka` alaninda yok, eklemek
    arama metnini GENISLETIR ve pariteyi bu sefer TERS yonde kaydirirdi.
    """
    turetilen = []
    for oge in (u.get("uyum") or []):
        if not isinstance(oge, dict):
            continue
        jetonlar = (uyum_marka_kanonik(oge.get("marka")),
                    model_metin(oge.get("model")))
        for deger in jetonlar:
            if deger and deger not in turetilen:
                turetilen.append(deger)
    return turetilen


def uyum_sebebi(u):
    """Kaydin `uyum` alani gecerli mi? Sebep metni ya da None (gecerli).

    ALAN YOK / None / [] -> GECERLI (opsiyonel; bugun 16.874 kaydin TAMAMI boyle).
    """
    deger = u.get("uyum")
    if deger is None:
        return None
    if not isinstance(deger, list):
        return "uyum dizi olmali, %s degil" % type(deger).__name__
    if not deger:
        return None
    for i, oge in enumerate(deger):
        sebep = uyum_ogesi_sebebi(oge)
        if sebep:
            return "uyum[%d]: %s" % (i, sebep)
    imzalar = [json.dumps([o.get(k) for k in UYUM_ALANLARI], ensure_ascii=False,
                          sort_keys=True) for o in deger]
    if len(set(imzalar)) != len(imzalar):
        return "uyum MUKERRER oge tasiyor (%d oge, %d tekil)" % (len(imzalar),
                                                                 len(set(imzalar)))
    # 🔴 K5 IKIZ KAPISI — `uyum` DOLU iken `marka` ondan TURETILMIS olmak ZORUNDA.
    # Siralama da olculur: `marka` bir DIZIDIR, uc onu SIRAYLA gosterir; sira kaymasi
    # da bir ayrismadir. `uyum` bos olan ESKI kayitlarda bu dal HIC calismaz (regresyon 0).
    turetilen = marka_uyumdan_turet(u)
    mevcut = u.get("marka")
    if mevcut != turetilen:
        return ("IKIZ TANIM: `marka` %r, `uyum`dan turetilen %r — `uyum` doluyken "
                "`marka` elle yazilmaz, TURETILIR" % (mevcut, turetilen))
    return None


def uyum_kanonik(u):
    """D1/edge'e gidecek kanonik `uyum` degeri. FAIL-CLOSED: gecersiz her deger [].

    Neden fail-closed (altkategori_kanonik deseni): .git/hooks/pre-push d1-sync'i push'tan
    ONCE kosar, CI kapisi push'tan SONRA — yani bozuk bir deger kapi kirmizi yanmadan once
    D1'e, oradan Ege'ye ve musteriye ulasabilirdi. [] yazmak urunu KAYBETTIRMEZ (urun kendi
    kategorisi altinda bulunur), yalnizca uyum yuzeyini dusurur; tools/uyum-kapisi.py ayni
    degeri KIRMIZI yakar, yani sessiz KALMAZ.

    KABUL EDILEN kayitta girdi AYNEN (derin kopya) doner -> katalog metni ile D1 metni
    BIREBIR AYNI. Derin kopya sart: cagiran donen listeyi degistirirse katalog bozulmamali.
    """
    if uyum_sebebi(u) is not None:
        return []
    return copy.deepcopy(u.get("uyum") or [])


# ─────────────────────────────────────────────────────────────────────────────
# TAVSIYE FILAMENT (`tavsiyeFilament`) — urunun KENDI malzeme onerisi (override).
#
# NE ISE YARAR: filament_ortak.tavsiyeler()/on_secim() bu alani gorurse KATEGORI
# haritasini EZER ve urunun ON-SECILI malzemesi buradan gelir. On-secilen malzeme
# sepet CARPANINI ve ilan edilen TUTARI surer (secenekler.js onSecimMalzeme) — yani
# bu alan bir FIYAT girdisidir, kozmetik bir etiket degil.
#
# NEDEN BURADA (tur/stokta/altkategori/uyum ile AYNI gerekce): alan hem urun_hash'e
# hem D1 kolonuna girer. Iki yerde AYRI turetilseydi hash "degismedi" derken kolon
# degisir (ya da tersi) ve D1 SESSIZCE eski oneriyi servis ederdi. Tek fonksiyon = tek
# kaynak.
#
# 🔴 SIRA YUK TASIR — LISTE SIRALANMAZ: on_secim() KALAN ILK adi secer. Kanoniklestirme
# adina siralamak, "PETG, ASA" yazan bir urunu sessizce ASA'ya cevirirdi (baska carpan,
# baska tutar). Bu yuzden deger AYNEN (derin kopya) tasinir; yalnizca TIP dogrulanir.
#
# 🔴 FAIL-CLOSED YONU BU ALANDA "BOSALT" DEGIL "DUR" — tur/altkategori/uyum'un AKSINE,
# ve bu BILEREK boyle (mimar karari): oradaki alanlarda bozuk deger yalnizca bir KESIF
# yuzeyini dusururdu; burada bozuk deger bir TIP KUSURUDUR ve iki yonu de zararlidir:
#   * sessizce [] yapmak  -> urunun kendi onerisi DUSER, kategori haritasi devreye girer,
#                            baska malzeme on-secilir = ilan edilen tutar sessizce kayar;
#   * sessizce ["PETG"]'e -> yani dizeyi tek elemanli diziye cevirmek, VERI KUSURUNU
#     NORMALIZE etmek         GIZLER ve kusur katalogda kalicilasir.
# Dogru davranis: ISTISNA. Cagiran (d1-sync) bunu KAC KAYITTA HANGI TIP sayisiyla
# raporlayip DURUR; boylece sira kendini dayatir — veri sahibi kaydi duzeltmeden dolum
# tamamlanmaz. Katalog verisinin tek yazari bu ev DEGILDIR; bu yuzden burasi kusuru
# ONARMAZ, GORUNUR KILAR.
class TavsiyeFilamentTipHatasi(ValueError):
    """`tavsiyeFilament` BEKLENEN tipte degil (sessiz normalizasyon YERINE atilir)."""


TAVSIYE_FILAMENT_ALAN = "tavsiyeFilament"
# Tip dokumunde kullanilan ETIKETLER (sayim anahtarlari). "YOK" = alan hic yazilmamis
# (katalogun buyuk cogunlugu; override YOK demektir, kusur DEGIL).
TAVSIYE_FILAMENT_YOK = "YOK"
TAVSIYE_FILAMENT_DIZI = "dizi"

# KATALOG KAYIT SEMASI — alan adlari ve JSON tipleri icin TEK KAYNAK.
#
# Kapi kapsamini bu sozlugun anahtarlarindan TURETIR; alanlari ikinci kez saymaz.
# Alanlar opsiyoneldir: katalogun tarihsel ve urun-sinifi farklari nedeniyle `marka`,
# `lisans`, `parametrik` gibi alanlar her kayitta bulunmaz. Ancak bir alan VARSA tipi
# burada yazan tip olmak zorundadir. Semada olmayan alan sessizce kabul edilmez.
# `video` alan adi (bicim kurali asagida: VIDEO ALANI SOZLESMESI).
VIDEO_ALAN = "video"
# `belgeler` alan adi (bicim kurali asagida: BELGELER ALANI SOZLESMESI).
BELGELER_ALAN = "belgeler"
# `boy_etiketi` alan adi (bicim kurali asagida: BOY ETIKETI SOZLESMESI).
BOY_ETIKETI_ALAN = "boy_etiketi"

KATALOG_ALAN_TIPLERI = {
    "aciklama": str,
    "altkategori": str,
    "baslik": str,
    "boy_secenekleri": list,
    "fiyat": str,
    # 🔴 Okan kurali 6 Eki 2026: alan YASAK (`gizli_alani_sebebi` her kaydi reddeder);
    # tip girdisi yalniz eski okuyucularin (build/index filtresi) sozlesmesi icin durur.
    "gizli": bool,
    "gorseller": list,
    "id": str,
    "kategori": str,
    "konfigur": dict,
    "lisans": dict,
    "marka": list,
    "parametrik": bool,
    "stokta": bool,
    TAVSIYE_FILAMENT_ALAN: list,
    "tur": str,
    "uyum": list,
    # 15 Ara 2026 (urun videosu standardi): urun
    # sayfasinda aciklamanin icinde tiklayinca oynayan YouTube kutusu. Deger bir
    # YouTube adresidir; bicim kurali VIDEO ALANI SOZLESMESI / video_sebebi().
    VIDEO_ALAN: str,
    # 16 Ara 2026 (urun belgesi standardi): urun sayfasinda aciklamanin icinde PDF
    # butonlari (montaj kilavuzu vb.); bicim kurali BELGELER ALANI SOZLESMESI.
    BELGELER_ALAN: list,
    # 20 Ara 2026 (siparis reel'i): urun sayfasinda aciklamanin icinde dikey 9:16 mp4
    # oynaticisi (bizim medya kovamiz); bicim kurali REEL ALANI SOZLESMESI / reel_sebebi().
    "reel": dict,
    # 17 Ara 2026 (varyant satir etiketi): boy_secenekleri seciminin satir adi
    # ("Taraf", "Olcu"...). Yoksa "Boy". Bicim kurali BOY ETIKETI SOZLESMESI.
    BOY_ETIKETI_ALAN: str,
}


# ------------------------------------------------------- VIDEO ALANI SOZLESMESI
# `video` = tek YouTube adresi. Kabul edilen bicimler (www./m. onekli ya da onieksiz):
#   https://www.youtube.com/watch?v=<ID>[&...]   https://youtu.be/<ID>[?...]
#   https://www.youtube.com/shorts/<ID>          https://www.youtube.com/embed/<ID>
# <ID> = tam 11 karakter [A-Za-z0-9_-]. Kimlik bu kapali kumeye uymazsa alan GECERSIZ:
# katalog tip kapisi KIRMIZI yanar, build sayfa uretmeden durur (fail-loud, sessiz atlama yok).
# Sayfaya yalniz dogrulanmis <ID> girer — adresin kendisi HTML'e tasinmaz (enjeksiyon yok).
# Adres kalibi kimligi UZUNLUKSUZ yakalar; 11 karakter kurali TEK yerde (_YT_KIMLIK_RE).
_YT_KIMLIK_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
_YT_ADRES_RE = re.compile(
    r"^https://(?:(?:www\.|m\.)?youtube\.com/(?:watch\?(?:[^#]*&)?v=|shorts/|embed/)"
    r"|youtu\.be/)([A-Za-z0-9_-]+)(?=$|[?&#/])")


def youtube_kimligi(deger):
    """YouTube adresinden 11 karakterlik video kimligi; gecersizse None."""
    if not isinstance(deger, str):
        return None
    m = _YT_ADRES_RE.match(deger.strip())
    if not m or not _YT_KIMLIK_RE.match(m.group(1)):
        return None
    return m.group(1)


def video_sebebi(deger):
    """`video` alaninin bicim ihlali ya da None (gecerli)."""
    if not isinstance(deger, str):
        return "video alani str olmali; gorulen tip=%s" % type(deger).__name__
    if youtube_kimligi(deger) is None:
        return ("video alani gecerli bir YouTube adresi olmali "
                "(https://www.youtube.com/watch?v=<11 karakter> ya da https://youtu.be/<11>); "
                "gorulen=%r" % deger[:120])
    return None


# ---------------------------------------------------- BELGELER ALANI SOZLESMESI
# `belgeler` = [{"ad": "<buton metni>", "url": "<bizim medya kovamizdaki PDF>"}, ...]
#   * 1..BELGE_TAVANI oge; her oge TAM bu iki anahtarli nesne (fazla/eksik anahtar GECERSIZ).
#   * ad: bosluksuz-bas/son, 1..60 karakter, < > " ` karakterlerini tasimaz.
#   * url: yalniz https://media.pruvo3d.com/belgeler/<dosya>.pdf (yabanci alan, http,
#     alt klasor, sorgu dizgesi GECERSIZ) — sayfa yalniz bizim kovamizdaki PDF'e baglanir.
# Ihlal: katalog tip kapisi KIRMIZI, build sayfa uretmeden durur (fail-loud).
BELGE_TAVANI = 5
_BELGE_URL_RE = re.compile(
    r"^https://media\.pruvo3d\.com/belgeler/[A-Za-z0-9][A-Za-z0-9._-]{0,120}\.pdf$")
_BELGE_AD_YASAK_RE = re.compile(r'[<>"`]')


def belgeler_sebebi(deger):
    """`belgeler` alaninin bicim ihlali ya da None (gecerli)."""
    if not isinstance(deger, list):
        return "belgeler alani dizi olmali; gorulen tip=%s" % type(deger).__name__
    if not 1 <= len(deger) <= BELGE_TAVANI:
        return "belgeler alani 1..%d oge olmali; gorulen=%d" % (BELGE_TAVANI, len(deger))
    for i, oge in enumerate(deger):
        if not isinstance(oge, dict) or set(oge) != {"ad", "url"}:
            return ("belgeler[%d] tam {\"ad\",\"url\"} anahtarli nesne olmali; gorulen=%r"
                    % (i, oge if not isinstance(oge, dict) else sorted(oge)))
        ad, url = oge["ad"], oge["url"]
        if (not isinstance(ad, str) or not ad or ad != ad.strip() or len(ad) > 60
                or _BELGE_AD_YASAK_RE.search(ad)):
            return "belgeler[%d].ad 1..60 karakter duz metin olmali; gorulen=%r" % (i, ad)
        if not isinstance(url, str) or not _BELGE_URL_RE.match(url):
            return ("belgeler[%d].url https://media.pruvo3d.com/belgeler/<dosya>.pdf olmali; "
                    "gorulen=%r" % (i, url if not isinstance(url, str) else url[:120]))
    return None


# -------------------------------------------------------- REEL ALANI SOZLESMESI
# 20 Ara 2026 (Okan: "reelsleri video olarak urun sayfasinda goster").
# `reel` = {"mp4": "<medya>/videolar/<ad>.mp4", "poster": "<medya>/videolar/<ad>.jpg"}
#   * TAM bu iki anahtarli nesne (fazla/eksik anahtar GECERSIZ).
#   * mp4: yalniz https://media.pruvo3d.com/videolar/<ad>.mp4
#   * poster: yalniz https://media.pruvo3d.com/videolar/<ad>.jpg — poster ZORUNLU: oynatici
#     preload="none" ile acilir, posterli kutu sayfa hizini (LCP) bozmaz; postersiz kutu
#     ilk kareye kadar SIYAH gorunurdu.
#   * yabanci alan, http, alt klasor, sorgu dizgesi GECERSIZ — sayfa yalniz bizim
#     kovamizdaki videoya baglanir (YouTube `video` alanindan AYRI; ikisi birlikte olabilir).
# Dosyalar `tools/r2-video-yukle.py` ile yuklenir (gorsel yukleyicisi mp4'u BILEREK reddeder).
# Ihlal: katalog tip kapisi KIRMIZI, build sayfa uretmeden durur (fail-loud).
REEL_ALAN = "reel"
_REEL_MP4_RE = re.compile(
    r"^https://media\.pruvo3d\.com/videolar/[a-z0-9][a-z0-9-]{0,150}\.mp4$")
_REEL_POSTER_RE = re.compile(
    r"^https://media\.pruvo3d\.com/videolar/[a-z0-9][a-z0-9-]{0,150}\.jpg$")


def reel_sebebi(deger):
    """`reel` alaninin bicim ihlali ya da None (gecerli)."""
    if not isinstance(deger, dict) or set(deger) != {"mp4", "poster"}:
        return ("reel alani tam {\"mp4\",\"poster\"} anahtarli nesne olmali; gorulen=%r"
                % (deger if not isinstance(deger, dict) else sorted(deger)))
    mp4, poster = deger["mp4"], deger["poster"]
    if not isinstance(mp4, str) or not _REEL_MP4_RE.match(mp4):
        return ("reel.mp4 https://media.pruvo3d.com/videolar/<ad>.mp4 olmali; gorulen=%r"
                % (mp4 if not isinstance(mp4, str) else mp4[:120]))
    if not isinstance(poster, str) or not _REEL_POSTER_RE.match(poster):
        return ("reel.poster https://media.pruvo3d.com/videolar/<ad>.jpg olmali; gorulen=%r"
                % (poster if not isinstance(poster, str) else poster[:120]))
    return None


# ------------------------------------------------------- FIYAT BICIM SOZLESMESI
# `fiyat` alaninin KANONIK BICIMI ve TEK ayristirma noktasi.
#
# NEDEN VAR (6 Eyl 2026, Okan emri) — HATA SINIFI SESSIZ VE PARALI:
#   Katalogda 616 kayit "250.0 TL" bicimindeydi. Noktayi TURKCE BINLIK AYRACI sanan
#   UC AYRI okuyucu ("250.0" -> "2500") tutari ON KAT buyuttu:
#       build.price_number  -> JSON-LD/markup      250 TL yerine 2500 TL
#       build.feed_price    -> feed/urun sayfasi/D1 250 TL yerine 2500 TL
#       secenekler.js       -> SEPET/ODEME          250 TL yerine 2500 TL
#   Tip sozlesmesi o gun yalnizca JSON tipini (str) olctugu icin bozuk deger HIC
#   yakalanmadi: "250.0 TL" bir str oldugu icin gecerli sayildi. Bu yuzden bicim
#   kurali TIP sozlesmesinin ICINE alindi — tek kapi, tum okuyucular.
#
# KURAL: nokta YALNIZ tam binlik grubu ayirir ("1.250"). Kesirli hane (ondalik) para
#   alaninda KABUL EDILMEZ; kurus tasiyan deger GIRISTE yukari yuvarlanip tam TL olur
#   (fiyat_yukari_yuvarla). Bos dize parametrik (sari) seri sozlesmesidir, gecerlidir.
FIYAT_SAYI_RE = r"(?:\d{1,3}(?:\.\d{3})+|\d+)"
FIYAT_BIRIMI_RE = r"(?:TL|TRY|₺)"
# Para biriminden SONRA gelebilen betimleyici kuyruk ("350 TL (12 cm)", "300 TL/adet").
# Tutari DEGISTIRMEZ; ayristirma kuyrugu okumaz. Kapsam bilerek dar: parantezli tek
# oberk ya da tek bosluksuz sozcuk — serbest metin degil.
FIYAT_EK_RE = r"(?:\s*\([^()]{1,40}\)|/[^\s/]{1,20})?"
_FIYAT_BICIM_RE = re.compile(
    r"^\s*(" + FIYAT_SAYI_RE + r")\s*" + FIYAT_BIRIMI_RE + FIYAT_EK_RE + r"\s*$", re.I)
# Ondalik hane TASIYAN degeri ADIYLA taniyan kalip — red sebebini "bicim bozuk" diye
# genellemek yerine musteriye para maliyeti olan sinifi ISIMLENDIRIR.
_FIYAT_ONDALIK_RE = re.compile(
    r"^\s*\d+[.,]\d{1,2}\s*" + FIYAT_BIRIMI_RE, re.I)


def fiyat_bicim_sebebi(deger):
    """`fiyat` alaninin KANONIK BICIME uymama sebebi ya da None.

    Bos dize GECERLIDIR (parametrik/sari seri: taban fiyat semadan basilir).
    Sifir/negatif tutar REDDEDILIR — para alaninda "0 TL" sessiz varsayilandir.
    """
    if type(deger) is not str:
        return "fiyat metin olmali, %s degil" % type(deger).__name__
    if deger.strip() == "":
        return None
    if _FIYAT_ONDALIK_RE.match(deger):
        return ("fiyat ONDALIK hane tasiyor (%r) — nokta/virgul kurus demektir ve "
                "okuyucular onu BINLIK AYRACI sanip tutari on kat buyutur; tam TL yaz "
                "(kurus YUKARI yuvarlanir)" % deger)
    m = _FIYAT_BICIM_RE.match(deger)
    if not m:
        return ("fiyat kanonik bicimde degil (%r); beklenen \"<tamsayi> TL\" "
                "(binlik ayraci yalniz tam gruplu: \"1.250 TL\")" % deger)
    if int(m.group(1).replace(".", "")) <= 0:
        return "fiyat sifir ya da negatif olamaz (%r)" % deger
    return None


def fiyat_tam_tl(deger):
    """Kanonik TL TAMSAYISI ya da None — katalog fiyatinin TEK ayristirma noktasi.

    Bicim sozlesmesini gecmeyen her deger None doner (FAIL-CLOSED): sessiz bir
    varsayilana dusmez, ikinci ve daha genis bir kabul sinifi ACMAZ. Cagiran taraf
    (feed/JSON-LD/sepet) fiyatsiz urun kolunu zaten tasiyor; yanlis tutar basmaktansa
    tutar HIC basilmaz.
    """
    if fiyat_bicim_sebebi(deger) is not None:
        return None
    if deger.strip() == "":
        return None
    return int(_FIYAT_BICIM_RE.match(deger).group(1).replace(".", ""))


def fiyat_yukari_yuvarla(deger):
    """Serbest fiyat GIRDISINI kanonik "<tamsayi> TL"ye normalize et; kurus YUKARI.

    Okan emri (6 Eyl): "noktalamaya izin verme, kurus miktari yukari yuvarlansin
    (200.1 -> 201 TL)". GIRIS kapisi icindir (panel/uygulayici) — katalog OKUMA yolu
    bunu CAGIRMAZ: okuma tarafi yuvarlarsa bozuk deger sessizce yasar ve hangi tutarin
    ilan edildigi kaydin kendisinden okunamaz olur. Cozulemeyen girdide None.
    """
    if type(deger) is not str:
        return None
    ham = deger.strip()
    if ham == "":
        return None
    # 🔴 MENZIL BILEREK DAR: panel kalibinin (panel-uygulayici.FIYAT_BICIMI /
    # yonet.js FIYAT_BICIM_RX) AYNISI + YALNIZCA opsiyonel kesirli hane. Yuvarlayici
    # SADECE Okan'in emrettigi sinifi (kurus) cozer; baska hicbir reddi GEVSETMEZ —
    # "500" (TL'siz), "500 tl" (kucuk harf), "1.250 TL" (binlik ayracli) panelde
    # REDDEDILMEYE DEVAM EDER (shop/test/urunler-panel.mjs B4a/B4b bunu olcer).
    # Genis bir normalize edici burada mevcut RED'leri sessizce kabule cevirirdi.
    # JS ikizi: shop/src/yonet.js FIYAT_GIRDI_RX (fiyat-bicim-test.py A12 kilitler).
    m = re.match(r"^([1-9]\d{0,5})(?:[.,](\d{1,2}))? TL$", ham)
    if not m:
        return None
    tam = int(m.group(1).replace(".", ""))
    if m.group(2) and int(m.group(2).ljust(2, "0")) > 0:
        tam += 1                                    # kurus varsa YUKARI yuvarla
    return "%d TL" % tam if tam > 0 else None


def boy_secenekleri_sebebi(deger):
    """Boy varyantlarini fiyat yoluna girebilecek tek kanonik bicimde dogrula."""
    if type(deger) is not list:
        return "boy_secenekleri dizi olmali, %s degil" % type(deger).__name__
    gorulen = set()
    for i, secenek in enumerate(deger):
        if type(secenek) is not dict:
            return "boy_secenekleri[%d] nesne olmali" % i
        fazla = sorted(set(secenek) - {"etiket", "fark_tl"})
        if fazla:
            return "boy_secenekleri[%d] bilinmeyen alan: %s" % (i, ", ".join(fazla))
        etiket = secenek.get("etiket")
        if type(etiket) is not str or not etiket.strip() or etiket != etiket.strip():
            return "boy_secenekleri[%d].etiket bosluksuz, bos-olmayan metin olmali" % i
        if len(etiket) > 60:
            return "boy_secenekleri[%d].etiket 60 karakteri gecemez" % i
        if etiket in gorulen:
            return "boy_secenekleri etiketleri benzersiz olmali: %r" % etiket
        gorulen.add(etiket)
        fark = secenek.get("fark_tl", 0)
        if type(fark) is not int or fark < 0:
            return "boy_secenekleri[%d].fark_tl negatif-olmayan tam sayi olmali" % i
    return None


# ------------------------------------------------------- BOY ETIKETI SOZLESMESI
# `boy_etiketi` = boy_secenekleri seciminin SATIR ADI. Urun sayfasindaki secici, sepet
# ozeti, siparis paneli, e-posta, dekont ve uretim notu AYNI metni gosterir. Alan yoksa
# varsayilan "Boy" (BOY_ETIKETI_VARSAYILAN, tek kaynak). Metin: basta/sonda bosluksuz,
# bos-olmayan, en cok 30 karakter, harf/rakamla baslayip biten; icinde yalniz harf, rakam,
# bosluk, "/", "-", "." olur. Neden kapali kume: deger katalog metnidir ve siparis aracinin
# KANAL KAPISINDAN muaf basilir (serbest metin degil).
# Anlami yalniz boy_secenekleri dolu urunde vardir: secenegi olmayan urunde alan GECERSIZ
# (boy_etiketi_baglam_sebebi) — hicbir yerde gorunmeyen veri katalogda durmaz.
BOY_ETIKETI_VARSAYILAN = "Boy"
BOY_ETIKETI_EN_COK = 30
_BOY_ETIKETI_RE = re.compile(r"^[^\W_](?:[^\W_]|[ /.\-])*$")


def boy_etiketi_sebebi(deger):
    """`boy_etiketi` alaninin bicim ihlali ya da None (gecerli)."""
    if type(deger) is not str:
        return "boy_etiketi str olmali; gorulen tip=%s" % type(deger).__name__
    if not deger or deger != deger.strip():
        return "boy_etiketi bosluksuz, bos-olmayan metin olmali; gorulen=%r" % deger[:60]
    if len(deger) > BOY_ETIKETI_EN_COK:
        return "boy_etiketi %d karakteri gecemez; gorulen=%d" % (BOY_ETIKETI_EN_COK, len(deger))
    if not _BOY_ETIKETI_RE.match(deger) or not (deger[-1].isalnum()):
        return ("boy_etiketi yalniz harf, rakam, bosluk, '/', '-', '.' tasir "
                "(harf/rakamla baslar ve biter); gorulen=%r" % deger)
    return None


def boy_etiketi_baglam_sebebi(u):
    """Kayit duzeyi: boy_etiketi VAR ama boy_secenekleri bos -> ihlal; yoksa None."""
    if BOY_ETIKETI_ALAN in u and not u.get("boy_secenekleri"):
        return ("boy_etiketi yalniz boy_secenekleri dolu urunde anlamlidir; "
                "secenek listesi bos (id=%s)" % u.get("id"))
    return None


def boy_etiketi_kanonik(u):
    """Gorunen satir adi: gecerli boy_etiketi ya da "Boy". Kusurda ISTISNA (fail-closed)."""
    if BOY_ETIKETI_ALAN not in u:
        return BOY_ETIKETI_VARSAYILAN
    sebep = boy_etiketi_sebebi(u[BOY_ETIKETI_ALAN]) or boy_etiketi_baglam_sebebi(u)
    if sebep:
        raise ValueError(sebep)
    return u[BOY_ETIKETI_ALAN]


def boy_secenekleri_kanonik(u):
    """D1/hash/istemci icin ayni boy secenekleri; kusurda sessizce bosaltma YOK."""
    deger = u.get("boy_secenekleri") or []
    sebep = boy_secenekleri_sebebi(deger)
    if sebep:
        raise ValueError(sebep)
    return [{"etiket": s["etiket"], "fark_tl": s.get("fark_tl", 0)} for s in deger]


def katalog_alan_tip_sebebi(alan, deger):
    """Bir katalog alaninin kanonik JSON tipine uyumsuzluk sebebi ya da None.

    `type(...) is ...` bilerek kullanilir: Python'da bool, int'in alt sinifidir; JSON
    semasinda boolean ile number ayni tip degildir. Bos string ve bos dizi, kendi
    tipleri dogru oldugu icin gecerlidir.
    """
    beklenen = KATALOG_ALAN_TIPLERI.get(alan)
    if beklenen is None:
        return "TIP TANIMI YOK: %s" % alan
    if type(deger) is beklenen:
        if alan == "boy_secenekleri":
            return boy_secenekleri_sebebi(deger)
        if alan == "fiyat":
            # PARA ALANI: dogru JSON tipi (str) tek basina YETMEZ — "250.0 TL" de bir
            # str'dir ve okuyucularda 2500 TL olur. Bicim kurali bu yuzden tipin ICINDE.
            return fiyat_bicim_sebebi(deger)
        if alan == VIDEO_ALAN:
            return video_sebebi(deger)
        if alan == BELGELER_ALAN:
            return belgeler_sebebi(deger)
        if alan == REEL_ALAN:
            return reel_sebebi(deger)
        if alan == BOY_ETIKETI_ALAN:
            return boy_etiketi_sebebi(deger)
        return None
    return ("%s alani %s olmali; gorulen tip=%s, gorulen deger=%r"
            % (alan, beklenen.__name__, type(deger).__name__, deger))


def katalog_tip_ihlalleri(kayitlar):
    """Semadan tureyen tum alan-tip ihlalleri; bilinmeyen alan fail-loud'dur."""
    ihlaller = []
    for u in kayitlar:
        if not isinstance(u, dict):
            ihlaller.append((None, "kayit", u,
                             "kayit bir JSON OBJESI degil (%s)" % type(u).__name__))
            continue
        uid = u.get("id")
        for alan, deger in u.items():
            sebep = katalog_alan_tip_sebebi(alan, deger)
            if sebep is None and alan == TAVSIYE_FILAMENT_ALAN:
                for i, oge in enumerate(deger):
                    if not isinstance(oge, str):
                        sebep = "%s[%d] metin olmali, %s degil (deger: %r)" % (
                            alan, i, type(oge).__name__, oge)
                        break
                    if not oge.strip():
                        sebep = "%s[%d] BOS metin — malzeme adi tasimayan oge yazilmaz" % (
                            alan, i)
                        break
            if sebep is None and alan == BOY_ETIKETI_ALAN:
                sebep = boy_etiketi_baglam_sebebi(u)
            if sebep is not None:
                ihlaller.append((uid, alan, deger, sebep))
    return ihlaller


def tavsiye_filament_tip_etiketi(u):
    """Kaydin `tavsiyeFilament` TIP etiketi — dokum/sayim icin.

    "YOK"  alan hic yazilmamis · "dizi" BEKLENEN tip · aksi halde Python tip adi
    ("str", "dict", "NoneType"...). Bu fonksiyon YARGI VERMEZ, yalnizca SINIFLAR;
    yargi tavsiye_filament_tip_sebebi()'nde.
    """
    if TAVSIYE_FILAMENT_ALAN not in u:
        return TAVSIYE_FILAMENT_YOK
    deger = u[TAVSIYE_FILAMENT_ALAN]
    return TAVSIYE_FILAMENT_DIZI if isinstance(deger, list) else type(deger).__name__


def tavsiye_filament_tip_sebebi(u):
    """Kaydin `tavsiyeFilament` alani BEKLENEN tipte mi? Sebep metni ya da None.

    GECERLI: alan YOK · [] (override yok) · bos olmayan METIN ogelerinden olusan dizi.
    GECERSIZ: dize ("PETG") · None (acikca yazilmis bos deger) · sozluk · sayi ·
              dizi icinde metin OLMAYAN ya da bos/bosluk oge.
    🔴 `None` BILEREK GECERSIZ: "alan yok" ile "alan var ama bos yazilmis" AYNI SEY
    DEGILDIR; ikincisini sessizce birinciye indirmek tam da yasakladigimiz normalizasyon
    olurdu. Olculdu (11 Agu 2026, 25.605 kayit): None yazan kayit 0 -> regresyon riski yok.
    """
    if TAVSIYE_FILAMENT_ALAN not in u:
        return None
    deger = u[TAVSIYE_FILAMENT_ALAN]
    sebep = katalog_alan_tip_sebebi(TAVSIYE_FILAMENT_ALAN, deger)
    if sebep is not None:
        return ("%s — tek elemanli diziye SESSIZCE CEVRILMEZ: kusur katalogda "
                "kalicilasirdi" % sebep)
    for i, oge in enumerate(deger):
        if not isinstance(oge, str):
            return ("%s[%d] metin olmali, %s degil (deger: %r)"
                    % (TAVSIYE_FILAMENT_ALAN, i, type(oge).__name__, oge))
        if not oge.strip():
            return "%s[%d] BOS metin — malzeme adi tasimayan oge yazilmaz" % (
                TAVSIYE_FILAMENT_ALAN, i)
    return None


def tavsiye_filament_kanonik(u):
    """D1'e/hash'e giden `tavsiyeFilament` degeri: dizinin DERIN KOPYASI.

    🔴 FAIL-CLOSED = ISTISNA (yukaridaki blok): tip beklenenden farkliysa
    TavsiyeFilamentTipHatasi atilir. NE bosaltilir NE normalize edilir — cagiran
    (d1-sync.tavsiye_filament_tip_kapisi) sayiyla raporlayip DURUR.

    Derin kopya sart: cagiran donen listeyi degistirirse katalog bozulmamali.
    SIRA KORUNUR (siralanmaz) — ilk oge ON-SECILEN malzemedir, yani bir FIYAT girdisi.
    """
    sebep = tavsiye_filament_tip_sebebi(u)
    if sebep is not None:
        raise TavsiyeFilamentTipHatasi(
            "%s (id=%r)" % (sebep, u.get("id")))
    return copy.deepcopy(u.get(TAVSIYE_FILAMENT_ALAN) or [])


# D1'e yazilan alanlar — biri degisirse satir yeniden yazilir, degismezse yazilmaz.
# (D1 gunluk 100.000 yazma limiti: tam rebuild yerine sadece degiseni yazmak sart.)
def urun_hash(u):
    ozet = json.dumps([
        u.get("id") or "",
        u.get("baslik") or "",
        u.get("kategori") or "",
        u.get("marka") or [],
        u.get("fiyat") or "",
        (u.get("gorseller") or [None])[0],
        bool(u.get("parametrik")),
        haystack(u),
        # FAZ 2: Ege kolonlari. aciklama/ege hash'te YOKTU — "ege" alani degisince
        # satir yeniden yazilmazdi (sessiz eskime). Ikisi de eklendi.
        u.get("aciklama") or "",
        u.get("ege") or "",
        ege_baslik(u),
        ege_govde(u),
        # TICARI HAL: `tur` + `stokta`. HASH'E GIRMESI SART — bu ikisi PUBLIC urunler.json'da
        # yasar (baski'nin aksine CI de gorur) ve D1'e ICERIK UPSERT'i ile yazilir. Hash
        # kapsamasaydi bir urun "tukendi" (stokta true -> false) olarak isaretlendiginde
        # hash AYNI kalir, diff_plan satiri "degismemis" sayar ve D1'e HIC YAZMAZDI:
        # Ege tukenmis urunu STOKTA diye satmaya devam ederdi (sessiz yanlis vaat).
        # KANONIK degerler yazilir (ham degil): D1 kolonuna giden deger ile hash'in gordugu
        # deger AYNI fonksiyondan gelir -> "hash degisti ama kolon degismedi" ayrismasi
        # INSAATAN imkansiz.
        tur_kanonik(u),
        stokta_kanonik(u),
        # ALT KATEGORI: HASH'E GIRMESI SART — alan D1'de bir KESIF yuzeyini besler
        # (kategori icinde daraltma). Hash kapsamasaydi bir urunun altkategorisi
        # degistiginde hash AYNI kalir, diff_plan satiri "degismemis" sayar ve D1'e HIC
        # YAZMAZDI: alt-filtre sessizce bayat kalir, musteri urune ULASAMAZ ve hicbir
        # alarm calmaz. KANONIK deger yazilir (ham degil) -> hash'in gordugu deger ile
        # kolona giden deger AYNI fonksiyondan gelir, ayrisma INSAATAN imkansiz.
        altkategori_kanonik(u),
        # UYUM (arac uyumlulugu): HASH'E GIRMESI SART — alan D1'de Ege'nin cevaplayabildigi
        # bir SORUYU besler ("bu parca Passat B8 2.0 TDI'ye uyar mi"). Hash kapsamasaydi bir
        # urunun uyum listesi degistiginde hash AYNI kalir, diff_plan satiri "degismemis"
        # sayar ve D1'e HIC YAZMAZDI: Ege bayat uyum servis eder, musteriye YANLIS uyum
        # vaadi gider ve hicbir alarm calmaz. tur/stokta/altkategori ile AYNI sinif — alan
        # PUBLIC urunler.json'da yasar, CI de yerel de AYNI degeri gorur ([[d1-baski-hash-
        # thrash]]'in gizli-kayit sorunu burada YOK). KANONIK deger yazilir (ham degil) ->
        # hash'in gordugu deger ile D1 kolonuna giden deger (d1-sync.uyum_metin) AYNI
        # fonksiyondan besleniyor, ayrisma INSAATAN imkansiz.
        uyum_kanonik(u),
        # TAVSIYE FILAMENT: HASH'E GIRMESI SART (MIMAR KARARI, 11 Agu 2026). Alan bir
        # ICERIK alanidir — urunun KENDI malzeme onerisi — ve TURETILMIS DEGILDIR: degeri
        # baska hicbir kurataryadan degil, kaydin kendisinden gelir. Hash disinda
        # birakilsaydi "alan degisti ama urun_hash AYNI" hali dogar, diff_plan satiri
        # "degismemis" sayar ve kolon HICBIR ZAMAN senkronlanmazdi (bu deponun olculmus
        # sessiz-ayrisma sinifi). Bedeli tek seferlik tam-katalog yeniden yazimidir ve o
        # bedel KABUL EDILMISTIR; hedefli-UPDATE (taban_fiyat/konfigur) deseni bu alanda
        # BILEREK KURULMADI. tur/stokta/altkategori/uyum ile AYNI sinif: alan PUBLIC
        # urunler.json'da yasar, CI de yerel de AYNI degeri gorur. KANONIK deger yazilir ->
        # hash'in gordugu deger ile D1 kolonuna giden deger (d1-sync.tavsiye_filament_metin)
        # AYNI fonksiyondan besleniyor, ayrisma INSAATAN imkansiz.
        # 🔴 BU CAGRI TIP KUSURUNDA ISTISNA ATAR (fail-closed): bozuk kayitli bir katalogda
        # hash URETILMEZ, yani bozuk veri D1'e sessizce akamaz.
        tavsiye_filament_kanonik(u),
        # BOY SECENEKLERI: fiyat girdisi D1'e icerik upsert'iyle gider. Hash kapsaminda
        # olmazsa fark/etiket degisimi D1'e yazilmaz ve edge/odeme eski tutari kullanir.
        boy_secenekleri_kanonik(u),
    ] + (
        # BOY ETIKETI (17 Ara 2026): D1 `boy_etiketi` kolonu icerik upsert'iyle yazilir ->
        # HASH'E GIRMESI SART (girmezse etiket degisimi D1'e hic yazilmaz, siparis paneli ve
        # e-posta eski etiketi basar). YALNIZ alani TASIYAN kayitta listeye eklenir: alansiz
        # kayitlarin hash'i BIREBIR korunur (tum katalogun yeniden yazimi gerekmez). Kanonik
        # deger kusurda istisna atar (fail-closed) -> bozuk etiket D1'e akamaz.
        [boy_etiketi_kanonik(u)] if BOY_ETIKETI_ALAN in u else []
    ), ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(ozet.encode("utf-8")).hexdigest()[:16]
