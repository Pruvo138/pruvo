#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""urunler.json -> Cloudflare D1 (katalog + arama indeksi). FAZ 1.

  python3 tools/d1-sync.py --sema     # semayi kur (bir kez / degisince)
  python3 tools/d1-sync.py            # DIFF-UPSERT: sadece degisen/yeni/silinen
  python3 tools/d1-sync.py --kuru     # hicbir sey yazma, ne yapacagini soyle
  python3 tools/d1-sync.py --durum    # SAYI + SEMA + ICERIK (urun_hash) + TURETILMIS KOLON
  python3 tools/d1-sync.py --durum --hizli   # yalniz SAYI + SEMA (icerik + turetilmis ATLANIR)
  python3 tools/d1-sync.py --kendini-test    # OFFLINE kabul testi (sqlite; D1'e dokunmaz)

*** NEDEN GERI-OKUMA (write-verify) VAR — 31 Tem, OLCULMUS OLAY ***
Tek alan degisimi (bir urunun kategori'si) push edildi; pre-push hook d1-sync'i kosturdu,
arac "degisen: 1 / 5 satir yazildi" BASTI ve exit 0 dondu — ama canli D1'deki deger ESKI
KALDI. Hemen ardindan --kuru yine "degisen: 1" diyordu: arac kendi yazmadigini goruyor ama
BASARI raporlamisti. Ayni komut elle tekrarlaninca yazma tuttu (ARALIKLI ariza).
  🔴 Hatanin sinifi SESSIZ: site urunu dogru gosterir (urunler.json'dan okur), Ege (WhatsApp
  botu) D1'den okudugu icin BAYAT veri gorur -> musteri urun varken kaybedilir, hicbir yerde
  alarm calmaz.
  🔴 --durum'un SAYI ekseni bunu GOREMEZ: toplam satir sayisi silme/eklemede degisir, ALAN
  GUNCELLEMESINDE DEGISMEZ. merge-kapisi'nin zorunlu "D1 teyidi" adimi bu vakada YESIL yaniyordu.
Bu yuzden iki eksen eklendi:
  (1) YAZMA SONRASI GERI-OKUMA — yazilan her satir KENDI anahtariyla geri okunur ve YAZILAN
      ALAN DEGERLERI karsilastirilir; tutmazsa BIR KEZ yeniden denenir, yine tutmazsa arac
      SIFIR-DISI cikar ve NE'nin yazilmadigini (id + alan + beklenen/bulunan) basar.
      Wrangler'in "N satir yazildi" ciktisi artik IDDIA'dir, dogrulanmadan basari sayilmaz.
  (2) --durum ICERIK EKSENI — sayi degil, urun_hash duzeyinde D1 ↔ urunler.json karsilastirmasi.
  (3) --durum TURETILMIS KOLON EKSENI (6 Agu) — urun_hash'in KAPSAMADIGI kolonlar
      (konfigur/taban_fiyat/marka_kanon/model_kanon/marka_arama) hedefli UPDATE ile
      senkronlanir; hash onlari OZETLEMEDIGI icin ICERIK ekseni de KORDUR. Olculen vaka:
      canli `marka_arama`da Honda 1898 iken olmasi gereken 1979 idi ve UC EKSEN DE YESIL
      yaniyordu. Eksen, kolonu URETEN govdeyi calistirir (ikinci yuklem YOK) ve fail-closed
      calisir: uretilemezse OLCULEMEDI, asla yesil. Ayrintili gerekce: turetilmis_eksen().

*** NEDEN DIFF-UPSERT SART ***
D1 ucretsiz katmanda GUNDE 100.000 SATIR YAZMA siniri var (okuma 100M, depolama 5 GB
— onlar bol). Her push'ta tam rebuild yazilirsa 50k urunde 2 rebuild limiti bitirir,
D1 hata dondurmeye baslar ve ARAMA COKER. Bu yuzden ürünün icerik ozeti (hash)
tutulur; ozeti degismeyen urune DOKUNULMAZ. Gunde ~600 yeni urun = ~600 yazma.

*** SIRA (seq) TUZAGI ***
`seq` yalniz urunler.json'daki kanonik sirayi temsil eden TAM SAYIDIR. Normalizasyon
siraya genis tam-sayi araliklari verir; yeni urun bu araliga tam sayiyla girer. Aralik
tukenirse kesir uretmek yerine fail-loud durur ve `--seq-normalize` ister.
"""

import argparse
import atexit
from datetime import datetime, timedelta, timezone
import fcntl
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
from git_ortami import git_ortami, sentetik_git
import tempfile
import time
import uuid

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import arama
# SILME KARANTINASI (11 Agu 2026 vakasi). BAYRAKSIZ DAVRANIS DEGISMEZ: modul yalniz
# `--karantina-damgasi` verildiginde devreye girer (uzlastirici kolu). Pre-push kancasi
# ve CI senkron adimi bayraksiz kosar -> bugunku davranis BAYT AYNI.
import uzlastirici_karantina

# KONFIGUR dogrulama + sayi normalizasyonu TEK KAYNAK: konfigur-bundle-kapisi.py. Ayni
# fonksiyonlar hem Worker bundle artefaktini (shop/src/konfigurlar.js) hem D1 kolonunu
# uretir -> iki ayna INSAATAN ayrisamaz. Modul adi tire icerdigi icin duz `import` ile
# yuklenemez; importlib gerekir.
_KBK_YOL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "konfigur-bundle-kapisi.py")
_kbk_spec = importlib.util.spec_from_file_location("konfigur_bundle_kapisi", _KBK_YOL)
kbk = importlib.util.module_from_spec(_kbk_spec)
_kbk_spec.loader.exec_module(kbk)

# VERI KOKU DAIMA ANA KOPYA (bkz veri_kok.py) — worktree'den kosulunca KOD kokune
# degil ana depoya bakilmali, yoksa --durum worktree'nin kendi eski urunler.json
# kopyasini D1'e kiyaslar ve sapma tamamen yanlis olcumlenir.
_vk_spec = importlib.util.spec_from_file_location(
    "veri_kok", os.path.join(os.path.dirname(os.path.abspath(__file__)), "veri_kok.py"))
_vk = importlib.util.module_from_spec(_vk_spec)
_vk_spec.loader.exec_module(_vk)
_KOD_KOK, KOK, _KOK_UYARI = _vk.cozumle(__file__)
if _KOK_UYARI:
    sys.stderr.write(_KOK_UYARI)
# K420 SINIFLAMA: KOD (_KOD_KOK) = d1-sema.sql, kendi kaynagi/deploy.yml capasi, --adim'in
# alt surec d1-sync.py'si. VERI (KOK) = urunler.json, jenerator/urunler, kaynaklar, git
# HEAD/merge-base, yazici kilidi, index.html (D1'e giden marka evreni senkronlanan katalogla
# AYNI agactan; bellek anahtari KOK'a bagli, kendini_test KOK'u oynatarak olcer).
URUNLER = os.path.join(KOK, "urunler.json")
SEMA = os.path.join(_KOD_KOK, "tools", "d1-sema.sql")          # KOD (K420)
# PARAMETRIK TABAN FIYAT kaynagi = jenerator/urunler/<id>.json "tabanFiyatTL" (tam sayi TL).
# TEK KAYNAK, build.py uret_taban_fiyatlar() ile AYNI dosyalari okur. Bu dizin GIT'TE
# (izlenir) -> hem yerelde hem GitHub Actions'ta erisilir. taban-fiyatlar.js DEGIL: o
# build.py ciktisi + gitignore -> CI'da/temiz checkout'ta olmayabilir (bayat/eksik).
JEN_URUN_DIR = os.path.join(KOK, "jenerator", "urunler")
# GIZLI kaynak kaydi (gitignore). "baski" alani (uretim ayar onerisi) buradan D1'e
# tasinir — PUBLIC urunler.json'a YAZILMAZ. Dosya yoksa (baska makine/CI) baski bos kalir.
KAYNAKLAR = os.path.join(KOK, ".urun-kaynaklari.json")

# DB'yi ADIYLA cagiriyoruz (UUID DEGIL). NEDEN (olculdu 2026-07-22, T5): `npx wrangler@4`
# YUZER pin -> CI o an 4.86.0'a cozuyordu; 4.86.0'da `d1 execute <arg>` argumani AD olarak
# aranir, UUID verilince "Couldn't find DB with name '<uuid>'" -> exit 1: senkron ADIMI olu
# kaldi (Ege bayat katalog goruyordu). Yerelde wrangler 4.112.0+'ta UUID de calistigi icin
# ayrisma gizli kaldi. AD "pruvo-katalog" ise 4.86.0 VE 4.112.0'da (+ bos dizinde, wrangler.toml
# YOK iken) exit 0 -> surumden BAGIMSIZ. Bu yuzden execute yolu ADI kullanir; surum pini GEREKMEZ.
# wrangler.toml zaten gerekmiyordu (ad da UUID de hesap-duzeyinde --remote cozulur); asil sebep
# surum ayrismasiydi. Actions kimligi: CLOUDFLARE_API_TOKEN + CLOUDFLARE_ACCOUNT_ID; yerelde
# wrangler'in kendi oturumu (npx wrangler login).
# UUID sabiti (DB) YALNIZ BELGE/REFERANS — hicbir kod yolu kullanmaz (olculdu, T8):
# execute yolu DB_AD kullanir; eski atif olan ci-d1-teshis.py sondasi T6'da sokuldu;
# d1-sync-durum-test.py DB'ye dokunmaz; olculmemis-siparis.py KENDI sabitini tanimlar;
# shop/wrangler.toml database_id ayri bir literal. Panel/CLI teshisinde ise yaradigi
# icin belge olarak KALIR (supheden kaldirilmadi).
DB = "3d99d15e-2342-4c23-9c2d-cb266f19c1ee"  # pruvo-katalog (UUID — yalniz belge)
DB_AD = "pruvo-katalog"  # execute yolunda KULLANILAN tanimlayici (surumden bagimsiz)

# Tek wrangler cagrisina konacak azami ifade sayisi (istek boyutu makul kalsin).
PARCA = 400
SEQ_ADIM = 1000000

# D1 TAM-KATALOG YAZICI KILIDI. Bayatlik kapisi yalniz agacin origin/main ucunda olup
# olmadigini olcer; AYNI uctan ayni anda baslayan iki yaziciyi ayiramaz. Ikisi de D1'i
# okuyup kendi planini kurarsa once bitenin yazdiklarini ikinci (bayat plan) silebilir
# veya geri alabilir. Yazici yollarini tum okuma-planlama-yazma-dogrulama boyunca TEK
# surece indiriyoruz. Git common-dir/config tum worktree'lerde AYNI, zaten-var olan bir
# inode'dur; yeni lock/cache dosyasi birakmaz. LOCK_NB bekletmez: ikinci yazici hemen ve
# gurultulu bicimde fail-closed cikar.
def yazici_yolu_mu(a):
    """Argparse sonucu FIILEN D1 yazabilecek kola mi gider? main() onceligiyle ayni."""
    if a.kendini or a.bayatlik:
        return False
    if a.seq_normalize or a.sema:
        return True
    if a.durum or a.kuru:
        return False
    return True


# Kilit yolu bir kosum boyunca DEGISMEZ; onbellege alinir. IKI SEBEP:
#   (1) `wrangler()` artik HER cagrida kilit aliyor — yol her seferinde bir alt surec
#       acsaydi sicak yola gereksiz bir surec eklerdik.
#   (2) Yolu bir kez cozup onbellege almak, cozum kolu ile npx kolunu birbirine
#       karistirmadan olcmeyi de mumkun kilar.
_KILIT_YOLU_ONBELLEK = [None]


# 🔴 NEDEN ALT SUREC YOK — OLCULEN ARIZA (4 Eyl 2026, K361'in ARDIL KUSURU):
# Bu fonksiyon eskiden `subprocess.run(["git", ..., "--git-common-dir"])` cagiriyordu.
# K361 ile `wrangler()` HER cagrida kilit almaya baslayinca, kilit yolunun cozumu de
# `wrangler()`in ICINE dustu. Kabul fiksturleri wrangler sonucunu enjekte etmek icin
# `subprocess.run`u SAHTELIYOR; sahte, kilit yolu sorgusunu da YUTTU. Sonuc: `git`
# yerine wrangler yuku dondu, yol sacmaladi (or. `<kok>/[{"results":...}]/config`) ve
# vaka KENDI IDDIASINA GELMEDEN `sys.exit` ile oldu. `--kendini-test` 137/5 kirmiziya
# dustu -> CI `serit-a2` failure -> `deploy`+`yayin` SKIP -> site iki tur yayinlanmadi.
#   SINIF: KILIT YOLU BIR KOSUM SABITIDIR; olculen davranisin (npx) sahtesinin
#   MENZILINDE OLMAMALIDIR. Menzil ayrimini "once cozup onbellege al" gibi bir
#   DISIPLIN kuraliyla tutmak, her yeni fikstur yazarinin unutmaya aday oldugu ikiz
#   bir kuraldir ([[kural-gövdede]] sinifi); bu yuzden ayrim MEKANIZMAYA tasindi:
#   yol artik DOSYA SISTEMINDEN turer, hicbir alt surec acilmaz.
# TURETIM GIT'IN KENDI ALGORITMASIDIR (kabul: V85 ikisini KIYASLAR, sentetik ana
# checkout + GERCEK `git worktree add` duzleminde):
#   `.git` DIZIN ise      -> ortak dizin odur (normal checkout);
#   `.git` DOSYA ise      -> "gitdir: <yol>" okunur (linked worktree / submodule);
#   gitdir/commondir VARSA-> ortak dizin oradaki (goreli ise gitdir'e gore) yoldur.
# YAN KAZANC: eski cagri `git_ortami()` scrub'indan GECMIYORDU; bir kanca duzleminde
# miras alinan `GIT_DIR` acik `-C` hedefini sessizce ezebilirdi ([[git_ortami]] 6 Agu
# olcumu). Dosya sistemi turetimi ortam degiskenlerinden TAMAMEN bagimsizdir.
# FAIL-CLOSED KORUNDU: turetilemeyen ya da var olmayan config -> yine `sys.exit`.
def _ortak_git_dizini(kok):
    """`git rev-parse --git-common-dir` ile AYNI degeri ALT SUREC ACMADAN turet.

    Doner: mutlak ortak `.git` dizini, ya da None (git agaci degil / bozuk isaretci).
    """
    nokta = os.path.join(kok, ".git")
    if os.path.isdir(nokta):
        gitdir = nokta
    elif os.path.isfile(nokta):
        with open(nokta, "r", encoding="utf-8", errors="replace") as f:
            ham = f.read().strip()
        if not ham.startswith("gitdir:"):
            return None
        hedef = ham.split(":", 1)[1].strip()
        if not hedef:
            return None
        gitdir = os.path.normpath(
            hedef if os.path.isabs(hedef) else os.path.join(kok, hedef))
        if not os.path.isdir(gitdir):
            return None
    else:
        return None
    ortak_dosya = os.path.join(gitdir, "commondir")
    if os.path.isfile(ortak_dosya):
        with open(ortak_dosya, "r", encoding="utf-8", errors="replace") as f:
            ic = f.read().strip()
        if ic:
            gitdir = os.path.normpath(
                ic if os.path.isabs(ic) else os.path.join(gitdir, ic))
    return gitdir


def yazici_kilit_yolu():
    """Tum worktree'lerin paylastigi, mevcut ve kalici Git config inode'unu dondur."""
    if _KILIT_YOLU_ONBELLEK[0]:
        return _KILIT_YOLU_ONBELLEK[0]
    try:
        ortak = _ortak_git_dizini(KOK)
    except OSError as e:
        sys.exit("!! D1 YAZICI KILIDI OLCULEMEDI (%s) — yazma fail-closed DURDU."
                 % type(e).__name__)
    if not ortak:
        sys.exit("!! D1 YAZICI KILIDI OLCULEMEDI (git common-dir bulunamadi) — "
                 "yazma fail-closed DURDU.\n   kok=%s" % KOK)
    yol = os.path.join(ortak, "config")
    if not os.path.isfile(yol):
        sys.exit("!! D1 YAZICI KILIDI OLCULEMEDI (Git config yok: %s) — "
                 "yazma fail-closed DURDU." % yol)
    _KILIT_YOLU_ONBELLEK[0] = yol
    return yol


# ── AYNI KILIT, ALT KATMANDA: TEK UCUS (4 Eyl 2026, K361) ──────────────────────────
# IKINCI BIR KILIT KAVRAMI KURULMADI. Yukaridaki flock (ortak Git config inode'u)
# neyi koruyorsa onu korumaya devam eder; eklenen tek sey, AYNI kilidin `npx wrangler`
# ALT SURECI duzeyinde de tutulmasi — cunku olculen sessiz asilma tam orada dogdu:
#   OLCULEN (4 Eyl): `npx --yes wrangler@4` paylasilan npm cache uzerinde SERI HALE
#   GELIYOR. Bir wrangler kosarken ikinci cagiran SESSIZCE bekler; `timeout` da
#   olmadigi icin yigilir. Makinede ayni anda 6-7 `npm exec wrangler@4` %0 CPU'da
#   uyurken hicbiri cikti vermedi, yayin 38 dk tikali kaldi ve HICBIR YERDE KIRMIZI
#   YANMADI. Kuyrugu bosaltmak zemini degistirmedi: yetki/D1 GEREKTIRMEYEN
#   `npx --yes wrangler@4 --version` bile MESRU bir yazici kosarken 120 sn tavanda asildi.
# MENZIL NEDEN CAGRI DUZEYINDE (kosum duzeyinde DEGIL): kilidi `--durum`un TUM kosumu
# boyunca tutmak, dakikalarca suren bir OKUYUCUNUN mesru bir YAZICIYI (pre-push) ac
# birakmasi demekti. Cagri duzeyinde tutulunca cakisma yalnizca gercek npx saniyeleri
# kadar surer. Ayni surec kilidi zaten tutuyorsa (yazici kolu, `main()`) YENIDEN ALINMAZ
# — ayni dosyaya ikinci bir flock ayni surecte KENDINI kilitlerdi.
# IKI DAVRANIS, TEK MEKANIZMA (parametre — ikiz kod DEGIL):
#   * YAZAN kol (`main()`) -> bekleme_sn=0. ESKI DAVRANIS BAYT AYNI: LOCK_NB, aninda
#     gurultulu fail-closed. O kol BUGUN DOGRU CALISIYOR (pre-push'ta ADIYLA basti);
#     bozulmadi.
#   * ARAC kolu (`wrangler()`) -> once BEKLER, sonra MESGUL deyip SESLI doner.
#     🔴 SINIF AYRIMI: "kendi isinin suresi" ZAMAN ASIMINA, "baskasini bekleme suresi"
#     MESGUL koluna gider. Ikisi ayni sayaca yazilsaydi mesru bir onculu bekleyen kosum
#     zaman asimina dusup KESILIRDI ([[koruma-kurali-korudugunu-durdurur]]).
# BEKLEME TAVANI OLCUMDEN (TAHMIN DEGIL): olculen en yavas *BASARILI* wrangler kosumu
# 364,0 sn (paylasilan npm cache; ayrintili dokum asagida, zaman asimi blogunda).
# Bekleme, MESRU bir onculun BITMESINE yetmeli; yoksa mesru oncul MESGUL diye yanlis
# reddedilir. 480 sn = 364,0'in ~1,32 kati. Daha kisasi (or. 360) BUGUN OLCULEN 364 sn'lik
# mesru kosumu yanlis reddederdi — sabit, olcum GELDIKCE yukari cekildi.
# Daha uzunu ASILI bir onculun arkasinda kuyruk kurar — tam da onlemek istedigimiz sey.
# 🔴 BEKLEME SESSIZ DEGILDIR: beklemeye girildigi anda stderr'e ADIYLA yazilir. Bugunku
# arizanin can alici yani "ikinci cagiran birinciyi beklerken hicbir yerde kirmizi
# yanmamasi"ydi; bekleme gorunur olmadan bu sinif kapanmaz.
OKUYUCU_BEKLEME_SN = 480.0
_KILIT_YOKLAMA_SN = 0.5
# Bu SURECIN kilidi halihazirda tutup tutmadigi. `main()` yazici kolunda True yapar;
# `wrangler()` True gorurse kilidi YENIDEN ALMAZ (kendi kendini kilitleme onlenir).
_YEREL_KILIT_SAHIBI = False


# ── YEREL YAZICI YARISI (26 Eyl 2026, KraL-PrePushD1-26Eyl) ────────────────────────
# OLCULEN SAHTE RED (25 Eyl gecesi 2. kez + MaCiT 26 Eyl uc dilim): ayni makinede iki
# push AYNI ANDA urunler.json degistirdi. Birincinin pre-push senkronu yerel flock'u
# tutarken ikincinin YAZICI kolu LOCK_NB ile ANINDA `sys.exit` etti -> rc=1 -> kanca
# "D1 SENKRONU BASARISIZ" diyip push'u durdurdu. Hemen ardindan `--durum` 38829=38829 /
# uyusmaz 0 verdi: paylasilan checkout'ta ikinci push'un commit'i birincinin push'u
# icinde origin'e gitmis, D1'i de birincinin senkronu yazmisti. Kilidi tutan bir
# `--durum` OKUYUCUSU da (cagri duzeyinde flock) ayni rc=1'i uretiyordu.
# Yani GERCEK HATA (rc=1: sema/ag/SQL) ile YARIS AYNI rc'yi tasiyordu; kanca ayiramazdi.
# ONARIM (gevsetme DEGIL, AYIRIM):
#   * YARIS kendi rc'sini ve jetonunu tasir: rc=5 + `D1_SENKRON=YARIS SEBEP=YEREL_YARIS`.
#     Kanca rc=5'i BLOKLAMAYA devam eder (yazma OLMADI), ama gerekcesi artik ADIYLA.
#   * Kanca `PRUVO_D1_YARIS_BEKLE_SN` verirse YAZICI kolu kilidi o kadar BEKLER (sesli).
#     Kilidi aldiktan sonra uzak main YENIDEN olculur (`yaris_karari`), cunku bekleme
#     sirasinda komsu push'un ref'i origin'e inmis olabilir:
#       uzak == push edilen sha / uzak onun atasi -> YAZ (idempotent diff-upsert)
#       push edilen sha uzagin KATI atasi          -> KAPSANDI: yazma YOK, rc=0.
#           Daha yeni bir push (kendi senkronuyla) bizi ICERIYOR; ESKI katalogu simdi
#           yazmak onun yazdigini GERI ALIRDI.
#       ayrismis / olculemedi                      -> YARIS rc=5 (fail-closed).
#   * Ortam degiskeni YOKSA (elle kosum, CI) davranis eskisi gibi ANINDA durur; yalniz
#     rc 1 yerine 5 + jeton. Eski kanca rc=5'i "BASARISIZ" sayar = eski davranis.
YARIS_RC = 5
YARIS_BEKLE_ENV = "PRUVO_D1_YARIS_BEKLE_SN"
YARIS_PUSH_SHA_ENV = "PRUVO_D1_PUSH_SHA"
YARIS_JETONU = "D1_SENKRON=YARIS SEBEP=YEREL_YARIS"
KAPSANDI_JETONU = "D1_SENKRON=KAPSANDI"
# Son `yazici_kilidi_al` cagrisi kilidi BEKLEYEREK mi aldi (main() yeniden olcum icin okur).
_SON_KILIT_BEKLEDI = [False]


class YerelYaziciUcusta(SystemExit):
    """Ayni makinede kilit baskasinda — yazma YAPILMADI (main() -> rc=5).

    SystemExit'ten turer ve `e.code` eski `sys.exit(mesaj)` ile AYNI metindir: bu sinifi
    tanimayan cagiran (eski testler, `alt()`) davranis farki GORMEZ."""

    def __init__(self, mesaj):
        super().__init__(mesaj)
        self.mesaj = mesaj


def yaris_bekleme_sn(ortam=None):
    """Ortamdan bekleme tavani. Yok/gecersiz/negatif -> 0 (eski davranis, beklemez)."""
    ham = (os.environ if ortam is None else ortam).get(YARIS_BEKLE_ENV, "")
    try:
        deger = float(ham)
    except (TypeError, ValueError):
        return 0.0
    return deger if deger > 0 else 0.0


def yaris_karari(push_sha, uzak_sha, uzak_push_atasi_mi, push_uzak_atasi_mi):
    """Bekleme SONRASI hukum (saf fonksiyon). Doner: (karar, sebep).

    karar: "YAZ" | "KAPSANDI" | "YARIS". `*_atasi_mi` True/False ya da None (olculemedi)."""
    if not push_sha:
        return "YARIS", "push edilen sha bilinmiyor (%s yok) — OLCULEMEDI" % YARIS_PUSH_SHA_ENV
    if uzak_sha is None:
        return "YARIS", "uzak main OLCULEMEDI"
    if uzak_sha == "" or uzak_sha == push_sha:
        return "YAZ", "uzak main %s (push edilen commit ile ayni/yok) — idempotent yaz" \
            % (uzak_sha[:12] or "YOK")
    if uzak_push_atasi_mi:
        return "YAZ", "uzak main %s push edilen commit'in atasi" % uzak_sha[:12]
    if push_uzak_atasi_mi:
        return "KAPSANDI", ("push edilen %s uzak main %s'in KATI atasi — daha yeni push "
                            "kendi senkronuyla KAPSADI; eski katalog YAZILMAZ"
                            % (push_sha[:12], uzak_sha[:12]))
    if uzak_push_atasi_mi is None or push_uzak_atasi_mi is None:
        return "YARIS", "ata iliskisi OLCULEMEDI (uzak %s)" % uzak_sha[:12]
    return "YARIS", "uzak main %s push edilen commit'ten AYRISMIS" % uzak_sha[:12]


def _git_ata_mi(kok, ata, torun):
    """`git merge-base --is-ancestor`: True/False; nesne yok/hata -> None."""
    try:
        p = subprocess.run(["git", "-C", kok, "merge-base", "--is-ancestor", ata, torun],
                           capture_output=True, text=True, timeout=60, env=git_ortami())
    except (OSError, subprocess.SubprocessError):
        return None
    if p.returncode == 0:
        return True
    if p.returncode == 1:
        return False
    return None


def yaris_olc(push_sha, kok=None, uzak="origin", dal="main"):
    """Uzak main'i YENIDEN olcer ve `yaris_karari` hukmunu dondurur: (karar, sebep).

    Yalniz OKUR (`ls-remote` + `merge-base`); fetch YAPMAZ, ref DEGISTIRMEZ."""
    kok = kok or KOK
    try:
        # Miras GIT_* baglami (kanca icinden GIT_DIR) suzulur: kok ACIKCA -C ile verildi.
        p = subprocess.run(["git", "-C", kok, "ls-remote", uzak, "refs/heads/" + dal],
                           capture_output=True, text=True, timeout=120, env=git_ortami())
    except (OSError, subprocess.SubprocessError) as e:
        return "YARIS", "uzak main OLCULEMEDI (%s)" % type(e).__name__
    if p.returncode != 0:
        return "YARIS", "uzak main OLCULEMEDI (ls-remote rc=%d)" % p.returncode
    satir = (p.stdout or "").strip().split()
    uzak_sha = satir[0] if satir else ""
    if not push_sha or not uzak_sha or uzak_sha == push_sha:
        return yaris_karari(push_sha, uzak_sha, None, None)
    return yaris_karari(push_sha, uzak_sha,
                        _git_ata_mi(kok, uzak_sha, push_sha),
                        _git_ata_mi(kok, push_sha, uzak_sha))


def yazici_kilidi_al(yol=None, bekleme_sn=0.0, kol="YAZICI"):
    """flock al; donen fd acik kaldigi surece sahiplik surer.

    bekleme_sn=0 -> ESKI DAVRANIS: tek deneme, LOCK_NB, aninda fail-closed.
    bekleme_sn>0 -> en cok o kadar BEKLER; sure dolarsa MESGUL deyip SESLI cikar.
    """
    kilit_yolu = yol or yazici_kilit_yolu()
    basla = time.monotonic()
    duyuruldu = False
    _SON_KILIT_BEKLEDI[0] = False
    try:
        fd = open(kilit_yolu, "r+")
    except OSError as e:
        sys.exit("!! D1 %s KILIDI OLCULEMEDI (%s: %s) — fail-closed DURDU."
                 % (kol, type(e).__name__, e))
    while True:
        try:
            fcntl.flock(fd.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            break
        except BlockingIOError:
            gecen = time.monotonic() - basla
            if gecen < bekleme_sn:
                if not duyuruldu:
                    # BEKLEME SESSIZ OLAMAZ (4 Eyl dersi): bugun yayin 38 dk boyunca
                    # "biri otekini bekliyor" halinde tikali kaldi ve hicbir yerde
                    # kirmizi yanmadi. Bekleme ANINDA ve ADIYLA duyurulur.
                    duyuruldu = True
                    _SON_KILIT_BEKLEDI[0] = True
                    # 🔴 PID ETIKETI (6 Eyl onarimi): burada basilan PID BEKLEYEN
                    #   surecin (yani BIZIM) PID'imizdir, kilidi TUTANIN degil.
                    #   Eski metin `PID=` deyip "onculu kosum UCUSTA" cumlesinin
                    #   yanina koyuyordu; okuyan bunu ASILI kosumun PID'i sanip
                    #   olmus bir surece bakiyordu. Kilit `.git/config` inode'u
                    #   uzerinde flock'tur ve flock SAHIBINI ACIGA VURMAZ; sahibin
                    #   PID'i buradan TURETILEMEZ (turetmek icin kilit yolunda alt
                    #   surec acmak gerekirdi — K361'in tam olarak yasakladigi sey).
                    #   Bu yuzden tutanak DOGRU etiketlenir ve sahibi bulmanin YOLU
                    #   ("NE YAPILMALI" satirindaki `ps`) gosterilir; uydurulmaz.
                    print("D1 ARACI MESGUL — onculu `npx wrangler` kosumu UCUSTA; "
                          "BEKLENIYOR (tavan=%.0f sn, bekleyen PID=%d, kilit=%s). "
                          "Yigina EKLENMEDI. Kilidi TUTANIN PID'i buradan "
                          "olculemez; su komut gosterir:\n"
                          "     ps -Ao pid,etime,command | grep 'npm exec wrangler'"
                          % (bekleme_sn, os.getpid(), kilit_yolu),
                          file=sys.stderr)
                time.sleep(_KILIT_YOKLAMA_SN)
                continue
            fd.close()
            if bekleme_sn > 0 and kol != "YAZICI":
                sys.exit(
                    "!! D1 ARACI MESGUL — bu makinede baska bir `npx wrangler` kosumu "
                    "UCUSTA; ikinci cagri YIGINA EKLENMEDI (bekleyen PID=%d, "
                    "beklendi=%.1f sn, tavan=%.0f sn, kilit=%s).\n"
                    "   NE YAPILMALI: once koseni bitir ya da asili kosumu bul "
                    "(kilidi TUTANIN PID'i yukarida DEGIL — flock sahibini aciga "
                    "vurmaz; su komut gosterir):\n"
                    "     ps -Ao pid,etime,command | grep 'npm exec wrangler'\n"
                    "   (4 Eyl 2026: kilitsiz okuyan kollar 7 asili npx biriktirdi ve "
                    "yayin durdu — bu kol tam onu onler.)"
                    % (os.getpid(), gecen, bekleme_sn, kilit_yolu))
            # YARIS kendi sinifini tasir (main() -> rc=5); metin eskisiyle AYNI kalir.
            if kol == "YAZICI":
                _IZ["kilit_bekleme_sn"] = time.monotonic() - basla   # K434 izi
            raise YerelYaziciUcusta(
                "!! D1 YAZICI UCUSTA — ikinci tam-katalog yazicisi fail-closed DURDU "
                "(bekleyen PID=%d, kilit=%s%s)."
                % (os.getpid(), kilit_yolu,
                   (", beklendi=%.1f sn, tavan=%.0f sn" % (gecen, bekleme_sn))
                   if bekleme_sn > 0 else ""))
        except OSError as e:
            try:
                fd.close()
            except (NameError, OSError):
                pass
            sys.exit("!! D1 %s KILIDI OLCULEMEDI (%s: %s) — fail-closed DURDU."
                     % (kol, type(e).__name__, e))
    # YAZICI kolu eski satirini AYNEN basar (komsu batarya onu ariyor). ARAC kolu her
    # wrangler cagrisinda kilit aldigi icin SESSIZDIR — ama BEKLEDIYSE (`duyuruldu`)
    # kimin ne kadar bekledigi de basilir: sessiz bekleme bu turun kapattigi arizadir.
    if kol == "YAZICI":
        _IZ["kilit_bekleme_sn"] = time.monotonic() - basla           # K434 izi
    if kol == "YAZICI" or duyuruldu:
        print("D1 yazici kilidi ALINDI (PID=%d, ortak-kilit=%s, kol=%s%s)"
              % (os.getpid(), kilit_yolu, kol,
                 (", beklendi=%.1f sn" % (time.monotonic() - basla)) if duyuruldu else ""))
    return fd


def yazici_kilidi_birak(fd):
    if fd is None:
        return
    fcntl.flock(fd.fileno(), fcntl.LOCK_UN)
    fd.close()


# D1 DAGITIK YAZICI KILIDI. flock yalniz ayni cekirdekteki surecleri dislar; GitHub
# kosucusu x GitHub kosucusu ve kosucu x yerel yarisinda ortak olan tek yer D1'dir.
# Lease alma tek bir kosullu UPSERT'tir: D1 yazmalari siraladigi icin iki ayri makine
# ayni anda bos/sona ermis kilidi sahiplenemez. Sahiplik hemen geri okunur; "wrangler
# rc=0" tek basina kanit sayilmaz. Crash halinde satir kalabilir ama lease suresi dolar.
# Normal cikista yalniz kendi token'imizi sileriz; baskasinin kilidi ezilemez.
DAGITIK_KILIT_ADI = "tam-katalog"
DAGITIK_KILIT_SURESI = 600


# CANLI lease (baska makine aktif yaziyor) SENARYOSUNUN OZEL CIKISI (16 Agu 2026).
# SQL'in ON CONFLICT WHERE kosulu suresi dolmus lease'i devralir; bu noktaya geldiysek
# lease baska bir sahipte ve CANLI — yazma YAPILMAZ, main() bu istisnayi yakalar ve
# rc=4 doner (CI adimi bunu 0 sayar, emniyet agi zaten var: ucta kosan is + pre-push
# hook + d1-uzlastirici.yml). SystemExit'ten turer: eski alt() testi (d1-dagitik-
# kilit-test.py) bunu `except SystemExit` ile yakalar, yeni testler (V1) ozellikle
# bu sinifi ayirt eder.
class DagitikYaziciCanliLease(SystemExit):
    """Baska makine canli D1 lease tutuyor — yazma ATLANMALI (main() -> rc=4).

    SystemExit'ten turer; `e.code` istisnanin mesajidir (eski `sys.exit(mesaj)` ile
    ayni davranis — d1-dagitik-kilit-test.py eski `alt()` bunu yakalar, `e.code`'u
    basar ve "MAKINELER-ARASI" arayan test kendiliginden yesil kalir). main() bu
    istisnayi ozellikle yakalar ve rc=4 ile cikar; geri-okuma YAPILMAZ."""

    def __init__(self, mesaj, lease_sonu=None):
        super().__init__(mesaj)
        self.lease_sonu = lease_sonu
        self.mesaj = mesaj


def dagitik_kilit_al(sahip=None):
    """D1 uzerinde non-blocking lease al; baska makine uctaysa DurumAck'i OLUSTUR.

    CANLI lease (farkli sahip, suresi dolmamis) -> DagitikYaziciCanliLease raise;
        main() bunu yakalar ve rc=4 ile cikar; yazma YAPILMAZ (CI adimi 0 sayar).
    STALE lease (sona_erme <= simdi) -> SQL'in WHERE kosulu zaten devralir;
        token varsayilan olarak doner, yazma SOPAYA benzer (mevcut davranis).
    Diger hata (ag, sema, yetki) -> sys.exit (fail-closed)."""
    token = sahip or uuid.uuid4().hex
    sql = (
        "CREATE TABLE IF NOT EXISTS senkron_kilit ("
        "ad TEXT PRIMARY KEY, sahip TEXT NOT NULL, sona_erme INTEGER NOT NULL);\n"
        "INSERT INTO senkron_kilit (ad,sahip,sona_erme) VALUES (%s,%s,unixepoch()+%d) "
        "ON CONFLICT(ad) DO UPDATE SET sahip=excluded.sahip, sona_erme=excluded.sona_erme "
        "WHERE senkron_kilit.sona_erme <= unixepoch() "
        "OR senkron_kilit.sahip=excluded.sahip;"
        % (q(DAGITIK_KILIT_ADI), q(token), DAGITIK_KILIT_SURESI))
    try:
        dosya_calistir(sql)
        r = sorgu("SELECT sahip, sona_erme FROM senkron_kilit WHERE ad=%s"
                  % q(DAGITIK_KILIT_ADI))
        satirlar = (r[0].get("results") or []) if r else []
    except SystemExit:
        raise
    except Exception as e:                                        # noqa: BLE001
        sys.exit("!! D1 DAGITIK YAZICI KILIDI OLCULEMEDI (%s: %s) — yazma "
                 "fail-closed DURDU." % (type(e).__name__, e))
    bulunan = satirlar[0] if len(satirlar) == 1 else {}
    if bulunan.get("sahip") != token:
        # CANLI lease; SQL'in WHERE kosulu "sona_erme <= simdi" dedigi icin bu noktaya
        # geldiysek ya suresi dolmamis lease ya da farkli sahip. Iki durum da AYNI:
        # yazma YAPILMAZ (16 Agu 2026 — mergelenmemis publish'i tek baska yazici dolduruyor).
        raise DagitikYaziciCanliLease(
            "D1 YAZICI UCUSTA (MAKINELER-ARASI) — ikinci tam-katalog yazicisi "
            "lease'i CANLI; yazma ATLANDI (rc=4). (lease-sonu=%s)"
            % bulunan.get("sona_erme", "?"),
            lease_sonu=bulunan.get("sona_erme"))
    print("D1 dagitik yazici kilidi ALINDI (lease=%s...)" % token[:8])
    return token


def dagitik_kilit_yenile(token):
    """Uzun yazmada lease'i uzat; sahiplik kaymissa tek satir bile daha yazma."""
    dosya_calistir(
        "UPDATE senkron_kilit SET sona_erme=unixepoch()+%d WHERE ad=%s AND sahip=%s;"
        % (DAGITIK_KILIT_SURESI, q(DAGITIK_KILIT_ADI), q(token)))
    r = sorgu("SELECT sahip FROM senkron_kilit WHERE ad=%s" % q(DAGITIK_KILIT_ADI))
    satirlar = (r[0].get("results") or []) if r else []
    if len(satirlar) != 1 or satirlar[0].get("sahip") != token:
        sys.exit("!! D1 DAGITIK YAZICI LEASE'I KAYBEDILDI — yazma fail-closed DURDU.")


def dagitik_kilit_birak(token):
    """Yalniz bu kosumun lease'ini birak; hata cikista asil hatayi golgeleme."""
    if not token:
        return
    try:
        dosya_calistir("DELETE FROM senkron_kilit WHERE ad=%s AND sahip=%s;"
                       % (q(DAGITIK_KILIT_ADI), q(token)))
    except BaseException as e:                                    # noqa: BLE001
        print("!! D1 DAGITIK YAZICI KILIDI BIRAKILAMADI (%s) — lease en gec %d sn "
              "sonra sona erer." % (type(e).__name__, DAGITIK_KILIT_SURESI),
              file=sys.stderr)


# ── HATA KODU TESPITI — BICIMDEN BAGIMSIZ (31 Tem, run 30646713630'da OLCULDU) ───────
# Wrangler AYNI kodu en az UC ayri bicimde basar:
#     JSON govdesi   ->  "code": 7429          (TIRNAKLI — gercek --json yuku)
#     duz metin      ->  code: 7429
#     not/aciklama   ->  [code: 7429]          (KOSELI, tirnaksiz)
# Eski kural bir ALT-DIZE listesiydi ("code: 429", "status: 500", ...) ve yalniz duz-metin
# bicimini yakaliyordu. Gercek wrangler yuku JSON oldugu icin OLCULEN SONUC: 429/500/502/
# 503/504 kollarinin HEPSI OLUYDU (tirnak araya girdigi icin alt-dize tutmuyordu), 7429
# ise listede HIC yoktu; hatta `"code": 10000` bile auth koluna girmiyordu. Sonuc: D1'in
# CPU butcesi tukenip RESET edildigi GECICI ariza KALICI sanildi, tek bir yeniden deneme
# yapilmadan yayin dustu ve 25 urun TASLAK kaldi.
# Tek regex tum bicimleri ayni kola toplar; `code`/`status` ANAHTAR KELIMESI ZORUNLUDUR ->
# metinde gecen ciplak sayi ("7429 rows written", bir urun id'si) YANLISLIKLA hata sayilmaz.
_KOD_RE = re.compile(r'"?\b(?:code|status)"?\s*:\s*"?(\d{3,5})\b')
# GECICI = yeniden denemeye deger. 7429 = "D1 DB exceeded its CPU time limit and was reset"
# (baska bir push'un buyuk yazmasi butceyi harcar; DB reset olur, saniyeler icinde toparlar).
# 🔴 10043 EKLENDI (4 Eyl 2026, CANLI OLCUM): tam senkron kosumu
#   `get: Please look at https://www.cloudflarestatus.com for issues or contact customer
#   support. (10043)` ile rc=1 dustu. Kod HICBIR kovada olmadigi icin tani None dondu ->
#   YENIDEN DENEME YAPILMADI ve 51 urunluk yazma bosa gitti. AYNI komut, DEGISIKLIK
#   OLMADAN hemen ardindan kosturuldu: rc=0, 51 satir yazildi, geri-okuma 51/51 ✅.
#   Yani ariza GECICIYDI ve tek bir retry onu kendiliginden kapatirdi.
#   SINIF: Cloudflare'in "servis tarafina bak / destege yaz" metni SERVIS hatasidir,
#   bizim girdimizin kalici reddi DEGIL — 429/5xx ailesiyle ayni kovaya girer.
GECICI_KODLAR = frozenset({429, 500, 502, 503, 504, 7429, 10043})
# KALICI: kimlik dogrulama. Mevcut davranis KORUNUR (uc deneme sonrasi auth tanisi).
AUTH_KODLAR = frozenset({10000})


def hata_kodlari(ham):
    """Metindeki TUM wrangler/Cloudflare hata kodlarini (int kumesi) topla."""
    return {int(k) for k in _KOD_RE.findall(ham or "")}


def wrangler_hata_tanisi(ham):
    """Wrangler hata metnini siniflandir: auth, gecici veya bilinmeyen.

    code 10000 Wrangler/Cloudflare ciktisindan gelir; d1-sync bu kodu uretmez. Ancak
    tek bir 10000 cevabi gecici olabildigi icin wrangler() auth sonucunu da yeniden
    dener. Yalniz tum denemeler ayni sinifta basarisizsa kalici auth tanisi konur.
    """
    kucuk = (ham or "").lower()
    gecici_isaretler = (
        "timed out", "timeout", "etimedout", "econnreset", "econnrefused",
        "enotfound", "getaddrinfo", "socket hang up", "network error",
        "network connectivity", "fetch failed", "service unavailable",
        "bad gateway", "gateway timeout", "too many requests", "rate limit",
    )
    if any(isaret in kucuk for isaret in gecici_isaretler):
        return "gecici"
    kodlar = hata_kodlari(kucuk)
    if kodlar & GECICI_KODLAR:
        return "gecici"
    if kodlar & AUTH_KODLAR or "authentication error" in kucuk:
        return "auth"
    return None


# GECICI hatada denemeler ARASI bekleme (saniye). Deneme sayisi 3 -> en cok 2 bekleme.
# GEREKCE (olculdu 31 Tem): eski deger 0,25 s idi. CPU butcesi tukenip RESET edilen bir D1
# 250 ms'de toparlanmaz -> "yeniden deneme" KOZMETIK olur (uc deneme de ayni saniyeye duser
# ve hepsi ayni hatayi alir). 2 s ilk toparlanma penceresini, 8 s ise ayni anda kosan buyuk
# bir yazmanin (ornegin 1761 satirlik parti) bitmesini bekler. TAVAN 10 s: senkron adimi
# CI'da dakikalar suruyor, 10 s ne is akisini ne de pre-push hook'unu hissedilir yavaslatir;
# daha uzun bekleme (or. 30 s+) hook'u insanin iptal edecegi kadar uzatirdi.
GECICI_BEKLEME = (2.0, 8.0)


def hata_zarfi_metni(zarf):
    """Wrangler HATA zarfini insan/CI icin ADIYLA yaz (kod + ad + notlar)."""
    e = zarf.get("error") or {}
    satirlar = ["!! WRANGLER HATA CEVABI (basarili cikti DEGIL) — kod: %s · %s"
                % (e.get("code"), e.get("name") or "?")]
    if e.get("text"):
        satirlar.append("   " + str(e["text"]))
    for n in (e.get("notes") or []):
        if isinstance(n, dict) and n.get("text"):
            satirlar.append("   - " + str(n["text"]))
    kod = e.get("code")
    if kod in GECICI_KODLAR:
        satirlar.append("   (GECICI sinif — yeniden kosmak genelde yeter.)")
    return "\n".join(satirlar)


# ── PARSE KURALLARI — HEPSI FAIL-LOUD (supheliyi BASARI sayma) ───────────────────────
# 🔴 CURUTME DERSI (31 Tem, ilk onarim MERGE EDILMEDI): "ilk cozulebilen JSON on-ekini al"
# kurali eski `json.loads(stdout[i:])`nin BUTUNLUK sartini dusurmustu. Olculen sonuc:
#   rc=1 + KESIK yuk `[{"results":[{"id":"a"}],"success":tr`  -> `[{'id':'a'}]` DONUYORDU
#   rc=2 + `... d1_databases[0] field / npx: command failed`   -> `[0]` DONUYORDU
#   rc=0 + uyari satiri + GERCEK yuk                           -> `[0]` DONUYOR, yuk GORULMUYOR
# Asagi akista `dosya_calistir` bu ciktidan SESSIZCE "0 satir yazildi" uretir — wrangler
# rc=1 ile dusmusken. Tam da bu degisikligin gerekcesi olan "D1 reset ortasinda yazma"
# senaryosunda cikti KESIK gelmesi BEKLENIR: duzeltme arizayi gurultuluden SESSIZE cevirmis
# olurdu. Bu yuzden uc ayri kural birlikte kosar (her biri TEK BASINA no-op edilebilir ki
# kabul testi mutasyonla oldurulebilsin):
#   (1) _rc_hatali      — rc != 0 ise cikti ASLA basari sayilmaz.
#   (2) _basari_sekli_mi— cozulen deger wrangler BASARI SEKLI olmali: BOS OLMAYAN liste +
#                         her elemani results/success/meta tasiyan SOZLUK. `[0]` REDDEDILIR.
#   (3) _artik_gurultu_mu — cozulen yukten SONRA kalan artik yalniz bosluk/log satiri
#                         olabilir; JSON'un DEVAMI gibi duruyorsa (`,"success":tr`) yuk
#                         KESIKTIR -> FAIL-LOUD.
# On-ek taramasi KALIR: wrangler gercekten JSON'dan ONCE `▲ [WARNING] ... d1_databases[0]`
# gibi satirlar basar ve eski `find("[")` bunlari tolere ediyordu.
_SONUC_ANAHTARLARI = frozenset({"results", "success", "meta"})
# Artigin ILK anlamli karakteri bunlardan biriyse cozulen deger bir BUTUNUN PARCASIDIR
# (kesik/ic ice yuk), bagimsiz bir cikti degil.
_ARTIK_DEVAM_RE = re.compile(r'^[,:}\]"]')


def _rc_hatali(returncode):
    """wrangler SIFIR-DISI mi dondu? (rc != 0 -> cikti basari sayilamaz)"""
    return returncode != 0


def _basari_sekli_mi(deger):
    """wrangler --json BASARI sekli mi: bos olmayan liste + SONUC sozlukleri."""
    return (isinstance(deger, list) and len(deger) > 0
            and all(isinstance(e, dict) and (_SONUC_ANAHTARLARI & set(e)) for e in deger))


def _artik_gurultu_mu(artik):
    """Cozulen yukten sonraki artik zararsiz mi (bosluk / log satiri)?"""
    for satir in (artik or "").splitlines():
        s = satir.strip()
        if s and _ARTIK_DEVAM_RE.match(s):
            return False
    return True


def _json_tara(metin):
    """Metni soldan saga tara. Doner: (basari_yuku, hata_zarfi, json_adayi_var_mi)."""
    coz = json.JSONDecoder()
    metin = metin or ""
    aday, zarf, i, n = False, None, 0, len(metin)
    while i < n:
        if metin[i] not in "[{":
            i += 1
            continue
        aday = True
        try:
            deger, son = coz.raw_decode(metin, i)
        except ValueError:
            i += 1
            continue
        # 🔴 COZULEN DEGERIN ICINE GIRME: hata zarfinin ICINDEKI `"notes": [` dizisi de
        # gecerli JSON'dur; oradan devam edilirse zarf "basarili cikti" sanilir.
        i = max(son, i + 1)
        if _basari_sekli_mi(deger) and _artik_gurultu_mu(metin[son:]):
            return deger, None, True              # BASARILI cikti (sekil DEGISMEZ)
        if isinstance(deger, dict) and isinstance(deger.get("error"), dict):
            zarf = zarf or deger
    return None, zarf, aday


def wrangler_cikti_coz(stdout, ham="", returncode=0):
    """wrangler --json ciktisini coz — SUPHELIYI BASARI SAYMA.

    Doner: BASARILI cikti = LISTE (sekil DEGISMEZ: cagiranlar `r[0]["results"]` bekler).
    HATA zarfi ({"error": {...}}) gorulurse sys.exit ile ADIYLA raporlanir; her diger
    supheli hal FAIL-LOUD (sys.exit) — hicbir yolda "sanki bos sonuc" donmez.

    NEDEN ZARF ARANIYOR (31 Tem, run 30646713630): eski kod `stdout.find("[")` ile ILK
    koseli paranteze atliyordu. HATA yukunde bu, zarfin ICINDEKI `"notes": [` dizisidir ->
    json.loads "Extra data" ile duser ve arac elindeki `7429 / CPU time limit` mesajini
    YUTUP "wrangler ciktisi cozulemedi" der. Teshisi saatlerce geciktiren sey budur.
    """
    zarf = _json_tara(stdout)[1] or _json_tara(ham)[1]

    # (1) SIFIR-DISI CIKIS: komut DUSTU. Cikti ne kadar "cozulebilir" gorunse de basari
    # DEGILDIR (kesik yuk tam da burada beklenir). Zarf varsa ADIYLA bas, yoksa yuksek ses.
    if _rc_hatali(returncode):
        if zarf is not None:
            sys.exit(hata_zarfi_metni(zarf) + "\n" + ham[-2000:])
        sys.exit("wrangler SIFIR-DISI cikti (rc=%s) — cikti BASARI sayilmaz "
                 "(kesik/bozuk yuk olabilir):\n%s" % (returncode, ham[-2000:]))

    yuk, _, aday = _json_tara(stdout)
    if yuk is not None:
        return yuk
    if zarf is not None:
        sys.exit(hata_zarfi_metni(zarf) + "\n" + ham[-2000:])
    if not aday:
        sys.exit("wrangler cikti vermedi:\n" + ham[-2000:])
    sys.exit("wrangler ciktisi cozulemedi (BASARI sekli bulunamadi — liste-of-sonuc "
             "bekleniyordu):\n" + ham[-2000:])


# ── WRANGLER ZAMAN ASIMI — SESSIZ ASILMAYI SESE CEVIRIR (4 Eyl 2026, K361) ─────────
# 🔴 OLCULEN ARIZA: `subprocess.run(..., capture_output=True)` cagrisinda `timeout` YOKTU.
# capture_output her seyi tamponladigi icin asilan bir kosum SIFIR CIKTIYLA SONSUZA KADAR
# bekliyordu. 4 Eyl 2026'da makinede 7 asili `npm exec wrangler@4` olculdu (yaslari 9-26 dk),
# baska oturumlarin `--durum` cagrilari 38 ve 26 dakikadir cikti vermiyordu ve `origin/main`'e
# 3 commit itilemedi. Kanca yolunda oldugu icin sinif SESSIZ HATA'dir:
# [[yavas-kanca-kapiyi-atlattirir-yayini-durdurur]] ailesi — yayin durur, kirmizi YANMAZ.
#
# 🔴 TAVAN TAHMINLE DEGIL OLCUMLE SECILDI (ham dokum asagida ve commit mesajinda):
# 4 Eyl 2026, bu makine, GERCEK D1 ucu, 9 kosum:
#   * OZEL npm cache (paylasilan kilitten bagimsiz): 4/4 rc=0 → 307,1 · 140,0 · 79,6 · 11,1 sn
#   * PAYLASILAN npm cache: 5 kosum → 2/5 rc=0 (**364,0** ve 56,6 sn); 3/5 sonda tavaninda
#     (420 sn) KESILDI ve TEK SATIR bile basmadi.
#   * Mimar olcumu (ozel cache, 405 MB soguk indirme): 173,7 sn · rc=0
#   OLCULEN EN YAVAS *BASARILI* KOSUM = 364,0 sn — tavan bunun UZERINDE olmak ZORUNDA.
#   * TAVAN 900 sn = 364,0'in ~2,47 kati.
# 🔴 NEDEN BU KADAR GENIS: 420 sn'de kesilen 3 kosumun GERCEKTEN asili mi yoksa birkac
# saniye sonra bitecek mi oldugu OLCULEMEDI (sondanin kendi tavani kesti). Bilinmezlik,
# tavani DAR degil GENIS tutmayi gerektirir: dar tavan MESRU kosumu keser, D1 bayat kalir
# ve Ege urunu goremez ([[d1-bayat-yazici-silme]] · [[koruma-kurali-korudugunu-durdurur]]);
# genis tavan yalnizca teshisi geciktirir ama SONSUZ asilmayi SONLU ve SESLI kilar — asil
# kazanc budur. TABAN 450 sn de olcumden: 364,0'in UZERINDE. Ortam degiskeni tavani TABANIN
# ALTINA INDIREMEZ; yanlis ayarlanmis bir env mesru kosumu kesen bir kapiya donusemesin.
# 🔴 "BASKASINI BEKLEME" SURESI BU SAYACA GIRMEZ: onculu bekleme TEK UCUS kilidinde ve
# MESGUL kolunda olculur (yukari bak). Zaman asimi YALNIZ kendi isini yapamayan bir alt
# sureci keser.
# ZAMAN ASIMI YENIDEN DENENMEZ: olculen ariza sinifi (paylasilan npm cache uzerinde
# serilesme) ayni surecte tekrar denemekle gecmez; asilan bir cagriyi yeniden denemek tam
# da birikmenin mekanizmasidir.
# ── KALICI OZEL npm CACHE (BaBa emri, 4 Eyl 2026) ─────────────────────────────────
# 🔴 OLCULEN KOK NEDEN: `npx --yes wrangler@4` her cagride paketi PAYLASILAN npm cache
# uzerinden cozuyordu; o cache'in kendi kilidi var ve makinede ayni anda kosan 6-7 ev
# SERILESIYORDU (4 Eyl: 7 asili `npm exec wrangler@4`, yaslari 9-26 dk; `--version` bile
# 120 sn tavanda asildi). Ozel cache o kilitten TAMAMEN bagimsizdir.
# OLCULDU (4 Eyl 23:5x, bu makine): paylasilan cache (cekismesiz an) 1,5 sn · OZEL cache
# SOGUK 27,9 sn · OZEL cache ISINMIS 1,5 sn. Yani maliyet TEK SEFERLIK doldurmadir.
# 🔴 EPERM kolu KALDI (asagida): ozel cache'in KENDISI yazilamazsa gecici cache'e duser.
# 🟠 ONERI/DISK: bu dizin KALICIDIR ve "makinede iz birakma" kuralinin cache maddesiyle
#   gerilimlidir; BaBa emri acikca `~/.cache/pruvo-npm` dedigi icin uygulandi. Depo
#   DISINDA, urun/sir tasimaz, tek islevi npm paket onbellegidir.
NPM_CACHE_DIZINI = os.path.join(os.path.expanduser("~"), ".cache", "pruvo-npm")


def npm_cache_isinmis():
    """Ozel cache DOLU mu? (soguk/isinmis kolu AYIRAN tek olcut — tavan buna bagli.)

    'Var mi' YETMEZ: bos bir dizin de vardir ama indirme yine yapilir. Dolulugu
    `_cacache` altinda EN AZ BIR girdi olmasi belirler.
    """
    ic = os.path.join(NPM_CACHE_DIZINI, "_cacache")
    try:
        return os.path.isdir(ic) and bool(os.listdir(ic))
    except OSError:
        return False


# 🔴 WRANGLER DISK LOGU KAPALI (9 Eki 2026, KraL-WranglerLog). OLCULEN: `~/.wrangler/logs`
# 2,5 gunde 3,1 GB / 11.427 dosya; baytin %99'u (2015 dosya, 3,28 GB) bu aracin tam-katalog
# SELECT'inin (`d1 execute --command --json --remote`, cwd=repo koku) `log` seviyesinde
# diske yazilan JSON cevabiydi — dosya basi 13,7 MB. Wrangler 4.149.0 kaynagi
# (`wrangler-dist/cli.js::shouldLogToDisk`): `WRANGLER_WRITE_LOGS` "false"/"0" ise
# `appendToDebugLogFile` HIC cagrilmaz; kendi temizligi yalniz 30 gunden eski dosyayi siler.
# stdout/stderr ETKILENMEZ (konsol kolu ayri). Kalan cagiranlarin birikimini
# `tools/wrangler-log-nobetcisi.py --budama` (crontab) sinirlar.
WRANGLER_LOG_KAPALI = {"WRANGLER_WRITE_LOGS": "false"}


def wrangler_ortami():
    """Alt surece verilecek ortam — npm cache'i OZEL dizine cevirir, disk logunu kapatir."""
    try:
        os.makedirs(NPM_CACHE_DIZINI, exist_ok=True)
    except OSError:
        return dict(os.environ, **WRANGLER_LOG_KAPALI)  # yazilamiyorsa EPERM kolu devralir
    return dict(os.environ, npm_config_cache=NPM_CACHE_DIZINI, **WRANGLER_LOG_KAPALI)


# 🔴 TAVAN IKI KOLLUDUR — CUNKU OLCULEN IKI AYRI POPULASYON VAR:
#   ISINMIS (ozel cache dolu): olculen mesru kosumlar 11,1 · 1,5 · 1,5 sn -> en yavas 11,1.
#     TAVAN 120 sn = 11,1'in ~10,8 kati. BaBa'nin emrettigi deger budur ve ISINMIS koldur.
#   SOGUK (cache doldurulurken, indirme yapiliyor): 307,1 · 173,7 · 140,0 · 79,6 · 27,9 sn
#     -> en yavas 307,1. Bu kola 120 sn UYGULANAMAZ: MESRU doldurma kosumunu keser, D1
#     bayat kalir ([[koruma-kurali-korudugunu-durdurur]] · [[d1-bayat-yazici-silme]]).
#     TAVAN 450 sn = 307,1'in ~1,47 kati.
# Soguk kol OMURDE EN COK BIR KEZ kosar (ilk doldurmadan sonra cache isinir).
# 🔴 PAYLASILAN cache'in 364,0 sn'lik olcumu artik TAVANI BAGLAMAZ: o populasyon
#   TERK EDILDI (her cagri artik ozel cache kullanir). Sayi tarihsel kayit olarak
#   `d1-sync-tani-test.py`'de DURUR — silinmedi, yalnizca hangi kolu bagladigi degisti.
WRANGLER_TAVAN_TABANI = 120           # ISINMIS kol tabani (env bunun ALTINA inemez)
WRANGLER_TAVAN_SN = 120               # ISINMIS kol varsayilani (BaBa emri)
WRANGLER_SOGUK_TAVAN_SN = 450         # SOGUK kol (cache doldurma) — olcumden
# `npx` bulunamazsa denenecek ADAY TAM YOLLAR — cron'un PATH'i
# `/usr/bin:/bin:/usr/sbin:/sbin`tir ve homebrew ikilisi ORADA YOKTUR
# ([[patha-sorulan-ikili-cron-da-yok]]). Burada davranis DEGISTIRILMEZ (calistirilan
# komut yine `npx`tir); adaylar YALNIZ hata metninde, "hangi tam yolu kullan" diye
# ADIYLA gosterilir — sessiz FileNotFoundError yerine cozumu soyleyen bir red.
NPX_ADAY_YOLLAR = ("/opt/homebrew/bin/npx", "/usr/local/bin/npx",
                   "/opt/local/bin/npx", "/usr/bin/npx")


def wrangler_tavani():
    """Alt surec zaman asimi (sn). Env ile YUKARI cekilebilir, TABANIN ALTINA INMEZ.

    🔴 SOGUK KOL: ozel npm cache HENUZ DOLU DEGILSE bu cagri paketi indirecektir;
    olculen mesru doldurma kosumu 307,1 sn'ye kadar cikti. ISINMIS kolun 120 sn'lik
    tavani o kosumu KESERDI. Bu yuzden soguk kolda tavan SOGUK degerdir; env yine
    YUKARI cekebilir, asagi INDIREMEZ.
    """
    soguk = not npm_cache_isinmis()
    taban = WRANGLER_SOGUK_TAVAN_SN if soguk else WRANGLER_TAVAN_TABANI
    varsayilan = WRANGLER_SOGUK_TAVAN_SN if soguk else WRANGLER_TAVAN_SN
    ham = os.environ.get("PRUVO_WRANGLER_TAVAN_SN")
    if not ham:
        return varsayilan
    try:
        istek = int(float(ham))
    except (TypeError, ValueError):
        print("!! PRUVO_WRANGLER_TAVAN_SN cozulemedi (%r) — varsayilan %d sn kullaniliyor."
              % (ham, varsayilan), file=sys.stderr)
        return varsayilan
    # 🔴 TABAN O KOLUN KENDI TABANIDIR (6 Eyl onarimi). Eskiden bu kol `taban` ile
    #   KIYASLIYOR ama HER ZAMAN ISINMIS sabitini (120) DONDURUYORDU: SOGUK kolda
    #   `PRUVO_WRANGLER_TAVAN_SN=5` -> 120 sn, yani olculen mesru soguk doldurma
    #   kosumunun (307,1 sn) ALTI. Korumanin kendisi korudugu kosumu KESIYORDU
    #   ([[koruma-kurali-korudugunu-durdurur]]) ve red metni de yanlis sayiyi basiyordu.
    if istek < taban:
        print("!! PRUVO_WRANGLER_TAVAN_SN=%d TABANIN (%d sn) ALTINDA — olculen en yavas "
              "MESRU kosum (%s kol) kesilmesin diye TABAN uygulandi."
              % (istek, taban, "SOGUK" if soguk else "ISINMIS"), file=sys.stderr)
        return taban
    return istek


def zaman_asimi_metni(komut, tavan, gecen):
    """Zaman asimi RED metni — komut, sure ve NE YAPILMALI hepsi ADIYLA."""
    return (
        "!! WRANGLER ZAMAN ASIMI — alt surec %.0f sn boyunca CIKTI VERMEDI ve OLDURULDU "
        "(tavan=%d sn, PID sahibi=%d).\n"
        "   KOMUT: %s\n"
        "   SINIF: SESSIZ ASILMA. Eskiden bu cagrida `timeout` YOKTU; asilan kosum sifir "
        "ciktiyla SONSUZA kadar beklerdi ve yayin hicbir kirmizi yanmadan dururdu.\n"
        "   NE YAPILMALI (sirayla):\n"
        "     1) Asili npx sureclerini SAY:\n"
        "        ps -Ao pid,etime,command | grep 'npm exec wrangler'\n"
        "     2) Kendi oturumuna ait olanlari oldur; YABANCI surece DOKUNMA.\n"
        "     3) Kuyruk bosaldiktan sonra TEK kosum dene:\n"
        "        python3 tools/d1-sync.py --durum\n"
        "     4) Yine asiliyorsa paylasilan npm cache uzerinde serilesme suphelidir; "
        "ozel bir npm cache ile dogrula (dizin sonra SILINIR).\n"
        "   BU KOSUMDA D1'E YAZILMADI — katalog DEGISMEDI, veri kaybi YOK."
        % (gecen, tavan, os.getpid(), " ".join(komut)))


def npx_yok_metni(komut):
    """`npx` calistirilamadi — SESLI red + kullanilabilir TAM YOLLARI ADIYLA bas.

    Cron duzleminde PATH `/usr/bin:/bin:/usr/sbin:/sbin`tir; etkilesimli kabukta yesil
    goren bir arac cron'da FileNotFoundError ile SESSIZ duser
    ([[patha-sorulan-ikili-cron-da-yok]]).
    """
    varolan = [y for y in NPX_ADAY_YOLLAR if os.path.exists(y)]
    return (
        "!! `npx` CALISTIRILAMADI (FileNotFoundError) — D1 senkronu YAPILMADI.\n"
        "   KOMUT: %s\n"
        "   PATH=%s\n"
        "   BU MAKINEDE VAR OLAN ADAY TAM YOLLAR: %s\n"
        "   NE YAPILMALI: cron/systemd gibi dar PATH'li bir duzlemde kosuyorsan cagriyi "
        "TAM YOLLA ver ya da o duzlemin PATH'ine yukaridaki dizini ekle.\n"
        "   BU KOSUMDA D1'E YAZILMADI — katalog DEGISMEDI."
        % (" ".join(komut), os.environ.get("PATH", "(bos)"),
           ", ".join(varolan) if varolan else "YOK (npx bu makinede bulunamadi)"))


def _wrangler_alt_surec(komut, ort=None):
    """Tek `npx wrangler` alt sureci — ZAMAN ASIMLI. Doner: (sonuc, gecen_sn).

    Zaman asiminda alt surec OLDURULUR ve sys.exit ile SESLI cikilir. `subprocess.run`
    TEK CAGRI NOKTASI olarak korunur (kabul bataryasi onu sahteleyerek olcer).
    """
    tavan = wrangler_tavani()
    # 🔴 HER cagri OZEL npm cache ile kosar (BaBa emri 4 Eyl): paylasilan cache'in
    # kilidi evleri SERILESTIRIYORDU. `ort` verilmisse (EPERM kolu) O kullanilir.
    if ort is None:
        ort = wrangler_ortami()
    t0 = time.monotonic()
    try:
        p = subprocess.run(komut, cwd=KOK, capture_output=True, text=True,
                           timeout=tavan, env=ort)
    except subprocess.TimeoutExpired:
        sys.exit(zaman_asimi_metni(komut, tavan, time.monotonic() - t0))
    except FileNotFoundError:
        sys.exit(npx_yok_metni(komut))
    return p, time.monotonic() - t0


def wrangler(args, girdi_dosya=None):
    """wrangler d1 execute calistir, JSON sonucu dondur."""
    komut = ["npx", "--yes", "wrangler@4", "d1", "execute", DB_AD, "--remote", "--json"] + args
    # TEK UCUS: bu surec kilidi zaten tutmuyorsa (okuyucu kollar) AYNI flock burada
    # alinir. Ikinci bir es zamanli cagri yigina EKLENMEZ; bekler, olmazsa MESGUL der.
    kilit = None
    gecici_cacheler = []
    if not _YEREL_KILIT_SAHIBI:
        kilit = yazici_kilidi_al(bekleme_sn=OKUYUCU_BEKLEME_SN, kol="ARAC")
    try:
        return _wrangler_govde(komut, gecici_cacheler)
    finally:
        yazici_kilidi_birak(kilit)
        # "Ureten temizler": EPERM kolunun actigi gecici npm cache'i BU kosum siler.
        for _gecici in gecici_cacheler:
            shutil.rmtree(_gecici, ignore_errors=True)


def _wrangler_govde(komut, gecici_cacheler):
    p = None
    ham = ""
    tani = None
    for deneme in range(3):
        p, _sure = _wrangler_alt_surec(komut)
        ham = (p.stdout or "") + (p.stderr or "")

        # Sandbox'li oturumlarda (Claude/CI) ~/.npm/_cacache yazilamayabilir (EPERM) ve
        # npx daha baslamadan duser (denetim 2026-07-15). Gecici bir npm cache ile TEK
        # SEFER yeniden dene — pre-push senkronunun sessizce kacmasini onler.
        # 🔴 DISK: bu gecici cache SILINIR (eskiden birakiliyordu; olculen bir ornegi
        # 405 MB idi) — [[diskte-iz-birakma-yasagi]], "ureten temizler".
        if p.returncode != 0 and "EPERM" in ham and "_cacache" in ham:
            gecici = tempfile.mkdtemp(prefix="pruvo-npm-")
            gecici_cacheler.append(gecici)
            ort = dict(os.environ, npm_config_cache=gecici)
            p, _sure = _wrangler_alt_surec(komut, ort=ort)
            ham = (p.stdout or "") + (p.stderr or "")

        # TANI YALNIZ SIFIR-DISI CIKISTA UYGULANIR. Kod tespiti artik tirnakli JSON'u da
        # gordugu icin, BASARILI bir cevabin ICINDEKI veri ("code":503 tasiyan bir satir)
        # yuzey olusturuyordu: rc=0 iken bile "D1 GECICI HATA" ile cikilabilirdi (fail-wrong).
        # Basarili kosum hata olarak siniflandirilamaz.
        tani = wrangler_hata_tanisi(ham) if p.returncode != 0 else None
        if p.returncode == 0 or tani not in ("auth", "gecici") or deneme == 2:
            break
        # ARTAN bekleme (bkz. GECICI_BEKLEME gerekcesi). time.sleep MODUL uzerinden
        # cagrilir ki kabul testi onu degistirip GERCEKTEN beklemesin.
        time.sleep(GECICI_BEKLEME[min(deneme, len(GECICI_BEKLEME) - 1)])

    if tani == "gecici":
        sys.exit(
            "D1 GECICI HATA, yeniden dene — ag/rate-limit/Cloudflare 5xx.\n"
            + ham[-2000:]
        )

    # 10000 tek basina kalici yetki kaniti degildir; iki retry da basarisiz olduktan
    # sonra auth olarak raporlanir. Token/oturum/config otomatik degistirilmez.
    if tani == "auth":
        sys.exit(
            "D1 GERCEK 10000 - auth — uc denemede de kimlik dogrulama basarisiz.\n"
            "  Token/oturum/config otomatik degistirilmedi.\n"
            + ham[-2000:]
        )

    return wrangler_cikti_coz(p.stdout or "", ham, p.returncode)


def sorgu(sql):
    return wrangler(["--command", sql])


def dosya_calistir(sql_metin):
    """Uzun SQL'i gecici dosyaya yazip calistir; (rows_written, rows_read) dondur."""
    with tempfile.NamedTemporaryFile("w", suffix=".sql", delete=False, encoding="utf-8") as f:
        f.write(sql_metin)
        yol = f.name
    try:
        sonuc = wrangler(["--file", yol])
        yaz = oku = 0
        for r in sonuc:
            m = r.get("meta") or {}
            yaz += m.get("rows_written") or 0
            oku += m.get("rows_read") or 0
        _IZ["yazilan"] += yaz                                     # K434 izi (YAZDI/BOS)
        return yaz, oku
    finally:
        os.unlink(yol)


def q(s):
    """SQL metin sabiti — tek tirnak kacisi."""
    if s is None:
        return "NULL"
    return "'" + str(s).replace("'", "''") + "'"


# ══════════════════════════════════════════════════════════════════════════════
# TAVSIYE FILAMENT TIP KAPISI — dolumdan ONCE, FAIL-CLOSED, SAYIYLA
# ══════════════════════════════════════════════════════════════════════════════
# NEDEN VAR: `tavsiyeFilament` bir FIYAT girdisidir (on-secilen malzeme sepet carpanini
# surer) ve urun_hash'e girer. Beklenen tipte olmayan bir kayit gorulurse iki "kolay"
# yolun IKISI DE zararlidir:
#   * sessizce [] yapmak       -> urunun kendi onerisi duser, baska malzeme on-secilir,
#                                 ilan edilen tutar SESSIZCE kayar;
#   * dizeyi ["PETG"]'e cevirmek -> veri kusurunu GIZLER ve katalogda kalicilastirir.
# Dogru davranis DURMAK ve SAYIYI basmaktir: boylece sira kendini dayatir — katalog
# verisinin sahibi kaydi duzeltmeden dolum tamamlanmaz. Bu ev katalog verisinin yazari
# DEGILDIR; burasi kusuru ONARMAZ, GORUNUR KILAR.
#
# 🔴 KAPI `urunleri_oku()` ICINDE: senkron · --durum · --seq-normalize · --geriye-doldur
# yollarinin UCU DE katalogu BURADAN okur. Cagri yerlerine tek tek serpistirilseydi bir
# sonraki yol sessizce kapisiz kalirdi ([[nobetci-cagri-satiri-nobetsiz]]).
#
# 🔴 JETONLAR AYRIK (biri otekinin ALT DIZESI DEGIL): kirmizi kolun capasi
# TAVSIYE_FILAMENT_TIP_BOZUK, temiz kolunki TAVSIYE_FILAMENT_TIP_GECERLI.
JETON_TF_BOZUK = "TAVSIYE_FILAMENT_TIP_BOZUK"
JETON_TF_GECERLI = "TAVSIYE_FILAMENT_TIP_GECERLI"


def tavsiye_filament_tip_dokumu(urunler):
    """SAF — (dokum, bozuklar). Dosyaya/aga/D1'e DOKUNMAZ, birim testi burayi cagirir.

    dokum   {tip_etiketi: sayi} — or. {"YOK": 25312, "dizi": 293, "str": 10}
    bozuklar [(id, tip_etiketi, sebep), ...] — BEKLENEN tipte OLMAYAN her kayit.
    """
    dokum = {}
    bozuklar = []
    for u in urunler:
        if not isinstance(u, dict):
            dokum["kayit-sozluk-degil"] = dokum.get("kayit-sozluk-degil", 0) + 1
            bozuklar.append((None, type(u).__name__, "katalog ogesi sozluk degil"))
            continue
        etiket = arama.tavsiye_filament_tip_etiketi(u)
        dokum[etiket] = dokum.get(etiket, 0) + 1
        sebep = arama.tavsiye_filament_tip_sebebi(u)
        if sebep is not None:
            bozuklar.append((u.get("id"), etiket, sebep))
    return dokum, bozuklar


def tavsiye_filament_tip_raporu(dokum):
    """Dokumun tek satirlik insan-okur hali (sayi SIRALI, kararli)."""
    return " · ".join("%s=%d" % (k, dokum[k]) for k in sorted(dokum))


def tavsiye_filament_tip_kapisi(urunler):
    """FAIL-CLOSED: BEKLENEN tipte olmayan kayit varsa SAYIYLA basip sys.exit eder.

    Temiz katalogta tek satirlik GURULTULU teyit basar (sessiz yesil YOK: kapinin
    kostugu, ciktidan okunabilir olmali)."""
    dokum, bozuklar = tavsiye_filament_tip_dokumu(urunler)
    if not bozuklar:
        print("%s: %s (%d kayit)" % (JETON_TF_GECERLI, tavsiye_filament_tip_raporu(dokum),
                                     len(urunler)))
        return
    satirlar = ["!! %s — `tavsiyeFilament` alani BEKLENEN tipte olmayan %d kayit VAR."
                % (JETON_TF_BOZUK, len(bozuklar)),
                "   TIP DOKUMU: %s" % tavsiye_filament_tip_raporu(dokum),
                "   Bu kayitlar SESSIZCE NORMALIZE EDILMEZ (dizeyi tek elemanli diziye",
                "   cevirmek kusuru gizler; [] yapmak urunun kendi onerisini dusurup ilan",
                "   edilen tutari kaydirir). Senkron/dolum DURDU — kolon YARIM DOLMAZ."]
    for uid, etiket, sebep in bozuklar[:10]:
        satirlar.append("   - %s (tip: %s) : %s" % (uid, etiket, sebep))
    if len(bozuklar) > 10:
        satirlar.append("   ... +%d kayit daha" % (len(bozuklar) - 10))
    satirlar.append("   Coz: urunler.json'daki bu kayitlarda `tavsiyeFilament` DIZI olmali "
                    "(or. \"PETG\" -> [\"PETG\"]).")
    satirlar.append("   🔴 urunler.json'un tek yazari KATALOG EVIDIR; duzeltme oradan gelir.")
    sys.exit("\n".join(satirlar))


def urunleri_oku():
    with open(URUNLER, encoding="utf-8") as f:
        d = json.load(f)
    if not isinstance(d, list):
        sys.exit("urunler.json dizi degil")
    # TIP KAPISI HER YOLDA: senkron da --durum da katalogu buradan okur. Bozuk kayitta
    # SAYIYLA durur; temizde tek satirlik teyit basar.
    tavsiye_filament_tip_kapisi(d)
    return d


# ══════════════════════════════════════════════════════════════════════════════
# KATALOG KAYNAGI — VARSAYILAN CALISMA AGACI, ISTENIRSE COMMIT'LI HEAD
# ══════════════════════════════════════════════════════════════════════════════
# 🔴 OLCULEN TUZAK (5 Agu 2026, iki kez ayni gun): d1-sync katalogu DAIMA calisma
# agacindaki urunler.json'dan okur (`URUNLER` modul sabiti). Yani agacta baska bir
# oturumun COMMIT'LENMEMIS urunleri varsa senkron onlari CANLIYA yazar — ve bunu hicbir
# sey kirmizi yakmaz: bayatlik kapisi COMMIT GRAFIGINI olcer (HEAD uzak ucu biliyor mu),
# calisma agacinin o commit'ten SAPIP SAPMADIGINI olcmez. O gun model_kanon geriye
# doldurmasi tam bu yuzden ERTELENDI (agacta 105 commit'lenmemis urun vardi).
#
# COZUM: kaynak ACIKCA secilebilir olsun.
#   (bayraksiz)      CALISMA AGACI — bugunku davranis, BAYT AYNI. Kancalar buna bagli;
#                    varsayilani degistirmek 5 evin push yolunu tek hamlede degistirirdi.
#   --kaynak <yol>   verilen dosya (baska bir checkout, gecici cikarim, fikstur...).
#   --head           COMMIT'LI HEAD (`git show HEAD:urunler.json`) — agactaki
#                    commit'lenmemis urunler senkrona GIRMEZ.
#
# FAIL-CLOSED: secilen kaynak okunamaz / JSON dizi degilse ARAC DURUR. Sessizce calisma
# agacina DUSMEK, bayragin var olma sebebini yok ederdi (operator "HEAD'den kostum"
# sanirken agactan kosardi — tam da kapatmaya calistigimiz sessiz hata).
def head_katalogu():
    """`git show HEAD:urunler.json` icerigini GECICI bir dosyaya yazar.
    Doner: (yol, HEAD sha). FAIL-CLOSED: git okunamazsa sys.exit.

    🔴 2 Ara 2026 (MaCiT 30 Kas notu ③): HEAD, KODUN kostugu checkout'tan (_KOD_KOK)
    okunur, VERI kokunden (KOK = daima ana kopya) DEGIL. pre-push kancasi worktree'den
    `--head` secince (push sha == worktree HEAD) eskiden ana kopyanin ESKI HEAD'i D1'e
    gidiyordu ("0 yeni satir", push yesil). Ana kopyada ikisi ayni kok -> davranis AYNI.
    PRUVO_D1_PUSH_SHA (kanca verir) HEAD'den farkliysa DURUR: yanlis commit D1'e gitmez."""
    try:
        p = subprocess.run(["git", "rev-parse", "HEAD"], cwd=_KOD_KOK,
                           capture_output=True, text=True, timeout=60, env=git_ortami())
        rc, sha = p.returncode, (p.stdout or "").strip()
    except Exception:                                             # noqa: BLE001
        rc, sha = -1, ""
    beklenen = (os.environ.get("PRUVO_D1_PUSH_SHA") or "").strip()
    if rc == 0 and sha and beklenen and beklenen != sha:
        sys.exit("!! --head REDDEDILDI: HEAD (%s, %s) push edilen commit DEGIL "
                 "(PRUVO_D1_PUSH_SHA=%s). Yanlis katalog D1'e yazilmaz."
                 % (sha[:12], _KOD_KOK, beklenen[:12]))
    if rc != 0 or not sha:
        sys.exit("!! --head COZULEMEDI: `git rev-parse HEAD` basarisiz (rc=%s).\n"
                 "   Sessizce calisma agacina DUSULMEZ — bayrak tam olarak bunu "
                 "onlemek icin var." % rc)
    try:
        p = subprocess.run(["git", "show", "%s:urunler.json" % sha], cwd=_KOD_KOK,
                           capture_output=True, text=True, timeout=120,
                           env=git_ortami())
    except Exception as e:                                        # noqa: BLE001
        sys.exit("!! --head COZULEMEDI: git show calistirilamadi (%s)." % (e,))
    if p.returncode != 0:
        sys.exit("!! --head COZULEMEDI: `git show HEAD:urunler.json` rc=%d\n   %s"
                 % (p.returncode, (p.stderr or "").strip()[:300]))
    fd, yol = tempfile.mkstemp(prefix="d1-sync-head-", suffix=".json")
    # 🔴 DISK ("ureten temizler", 12 Ara 2026): bu kopya ~37 MB; eskiden HIC silinmiyordu
    # (sistem gecici klasorunde 2 gunde 8 dosya / ~296 MB olculdu). Surec cikisinda silinir.
    GECICI_KAYNAKLAR.append(yol)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(p.stdout)
    return yol, sha


GECICI_KAYNAKLAR = []


def gecici_kaynaklari_sil():
    """`--head` kopyalarini siler (atexit; sys.exit yolunda da kosar). Yoksa sessiz gecer."""
    while GECICI_KAYNAKLAR:
        yol = GECICI_KAYNAKLAR.pop()
        try:
            os.unlink(yol)
        except FileNotFoundError:
            pass


atexit.register(gecici_kaynaklari_sil)


def kaynak_coz(kaynak=None, head=False):
    """Katalog kaynagini SEC. Doner: (yol, beyan, gecici_mi).
    yol None = bayrak VERILMEDI -> cagiran modul sabitine DOKUNMAZ (bayt-ayni davranis)."""
    global KAYNAK_SHA
    if kaynak and head:
        sys.exit("!! --kaynak ve --head BIRLIKTE verilemez (hangi kaynak? belirsizlik "
                 "fail-closed reddedilir).")
    if head:
        yol, sha = head_katalogu()
        KAYNAK_SHA = sha
        return yol, "COMMIT'LI HEAD (%s)" % sha[:12], True
    if kaynak:
        yol = os.path.abspath(kaynak)
        if not os.path.exists(yol):
            sys.exit("!! --kaynak dosyasi YOK: %s" % yol)
        KAYNAK_SHA = kaynak_commit_sha(yol)
        return yol, "--kaynak %s" % yol, False
    return None, "calisma agaci (%s)" % URUNLER, False


def kaynak_dogrula(yol):
    """Secilen kaynagin SEKLINI fail-closed dogrula. Doner: benzersiz id sayisi."""
    try:
        with open(yol, encoding="utf-8") as f:
            d = json.load(f)
    except Exception as e:                                        # noqa: BLE001
        sys.exit("!! KAYNAK OKUNAMADI (%s): %s\n   Calisma agacina SESSIZCE dusulmez."
                 % (yol, e))
    if not isinstance(d, list) or not d:
        sys.exit("!! KAYNAK gecerli bir urun DIZISI degil: %s" % yol)
    return len({u.get("id") for u in d if isinstance(u, dict) and u.get("id")})


def kaynak_sapmasi(secilen_yol):
    """Secilen kaynak ile CALISMA AGACI arasindaki id/hash farki (yalniz OLCUM, yazmaz).
    Doner: (yalniz_kaynakta, yalniz_agacta, hash_farki). Operatorun kaniti budur:
    "commit'lenmemis urun canliya yazilmadi" iddiasi BU sayilarla olculur."""
    def _oku(yol):
        with open(yol, encoding="utf-8") as f:
            return json.load(f)
    try:
        a = {u["id"]: arama.urun_hash(u) for u in _oku(secilen_yol)
             if isinstance(u, dict) and u.get("id")}
        b = {u["id"]: arama.urun_hash(u) for u in _oku(URUNLER)
             if isinstance(u, dict) and u.get("id")}
    except Exception as e:                                        # noqa: BLE001
        sys.exit("!! KAYNAK SAPMASI OLCULEMEDI (%s) — 'olcemedim' YESIL DEGILDIR." % (e,))
    return (sorted(set(a) - set(b)), sorted(set(b) - set(a)),
            sorted(i for i in set(a) & set(b) if a[i] != b[i]))


# ══════════════════════════════════════════════════════════════════════════════
# BAYATLIK KAPISI — "eski agac yeni partiyi D1'den SILMESIN" (31 Tem, adli olcum)
# ══════════════════════════════════════════════════════════════════════════════
# OLCULEN OLAY: CI'daki "Katalogu D1'e senkronla" adimi KENDI (eski) checkout'undan
# d1-sync kosar. O sirada daha yeni bir push, pre-push hook'uyla D1'i ZATEN
# guncellemistir. diff-upsert "yerelde olmayan id"yi D1'den DELETE ettigi icin ESKI
# kosum YENI partiyi SILER. Bir gunde 9 olay / 367 id sessizce silindi ve 9 olayin
# 9'unda CI sonucu `success` gorundu. Ikinci yuzey: pre-push hook push edilen commit'i
# degil CALISMA AGACINI yazar -> bayat bir worktree'den main'e push 3.498 id silerdi.
#
# KAPI: DELETE uygulanmadan once "bu agac yayindaki UCU biliyor mu" OLCULUR.
#   UC        = uzak main'in ucu HEAD'in ATASI (ya da HEAD'in kendisi) -> silme SERBEST
#   BAYAT     = uzak uc HEAD'in atasi DEGIL (ya da yerelde hic yok) -> silme YAPILMAZ
#   OLCULEMEDI= git yok / uzak okunamadi -> FAIL-CLOSED, silme YAPILMAZ
# UPSERT engellenmez (asil yikici islem DELETE'tir; bayat icerik yazimini P3
# uzlastiricisi kapatir). Engel olursa arac SIFIR-DISI cikar ve NE'yi silmedigini basar.
#
# NEDEN "ATA" (ancestor) VE "ESIT" DEGIL: pre-push hook'u push TAMAMLANMADAN once
# kosar -> o an uzak uc HENUZ eski commit'tir ve HEAD onun UZERINDEDIR. "Esit" sarti
# butun mesru push'lari kirardi. "Uzak uc benim atam" sarti tam olarak "yayinda olan
# her seyi biliyorum" demektir -> MESRU SILME (duzelt.py --toplu ile kaldirilan urun,
# commit'lenip push edilirken) GECER; BAYAT AGAC (CI'nin eski checkout'u, eski worktree)
# GECMEZ.
#
# NEDEN `ls-remote` (fetch DEGIL): nesne indirmez, yalniz ucun SHA'sini okur (~0,5-1 s).
# Uc SHA yerelde YOKSA zaten bizde olmayan bir sey yayindadir -> BAYAT (fail-closed).
#
# MALIYET: yalnizca SILINECEK id VARKEN olculur. Tipik urun partisinde silme 0'dir ->
# kapi hic calismaz, yayin yoluna maliyeti 0 sn.
UZAK = "origin"
UZAK_DAL = "refs/heads/main"
# 23 Ara 2026: katalog bir COMMIT'ten secildiyse (`--head` ya da kancanin `--kaynak`i) o
# commit'in sha'si. Bayatlik sorusu VERININ geldigi commit icin sorulur, ana kopyanin HEAD'i
# icin DEGIL. Olculen vaka: worktree'den main'e itiste ana kopya geride -> "BAYAT", D1'e hicbir
# sey yazilmadi, rc 0, push yesil, 759 urun bayat kaldi. None = bayraksiz kosum (davranis ayni).
KAYNAK_SHA = None


def kaynak_commit_sha(yol):
    """`--kaynak` dosyasi PRUVO_D1_PUSH_SHA commit'inin katalogu mu? Doner: sha ya da None.
    Ortamin BEYANI yetmez: icerik git nesnesiyle BIREBIR eslesmeli (hash-object)."""
    sha = (os.environ.get("PRUVO_D1_PUSH_SHA") or "").strip()
    if not sha:
        return None
    rc1, beklenen = _git(["rev-parse", "%s:urunler.json" % sha])
    rc2, olculen = _git(["hash-object", "--no-filters", os.path.abspath(yol)])
    return sha if rc1 == 0 and rc2 == 0 and beklenen and beklenen == olculen else None


def _git(args, zaman_asimi=60):
    """git calistir. Doner: (rc, stdout.strip()). Calistirilamazsa (None, "")."""
    try:
        p = subprocess.run(["git"] + list(args), cwd=KOK, capture_output=True,
                           text=True, timeout=zaman_asimi, env=git_ortami())
    except Exception:                                             # noqa: BLE001
        return None, ""
    return p.returncode, (p.stdout or "").strip()


def bayatlik_olc():
    """Yazan agac yayindaki UCU biliyor mu? Doner: dict(durum, sebep, head, uzak).

    durum: "UC" (silme guvenli) | "BAYAT" (silme YASAK) | "OLCULEMEDI" (silme YASAK).
    HICBIR halde istisna sizdirmez: olculemeyen her sey FAIL-CLOSED sayilir.
    """
    def _sonuc(durum, sebep, head="?", uzak="?"):
        return {"durum": durum, "sebep": sebep, "head": head, "uzak": uzak}

    rc, _ = _git(["rev-parse", "--git-dir"])
    if rc != 0:
        return _sonuc("OLCULEMEDI", "git deposu okunamadi (git yok / depo degil)")
    rc, head = _git(["rev-parse", KAYNAK_SHA or "HEAD"])
    if rc != 0 or not head:
        return _sonuc("OLCULEMEDI", "HEAD okunamadi (commit'siz depo?)")
    rc, cikti = _git(["ls-remote", UZAK, UZAK_DAL])
    if rc != 0 or not cikti:
        return _sonuc("OLCULEMEDI",
                      "uzak uc okunamadi: git ls-remote %s %s (ag/kimlik/uzak yok)"
                      % (UZAK, UZAK_DAL), head)
    uzak = cikti.split()[0].strip()
    if len(uzak) < 7:
        return _sonuc("OLCULEMEDI", "uzak uc SHA ayristirilamadi: %r" % cikti[:80], head)
    if uzak == head:
        return _sonuc("UC", "HEAD == uzak main ucu", head, uzak)
    rc, _ = _git(["cat-file", "-e", uzak + "^{commit}"])
    if rc != 0:
        return _sonuc("BAYAT", "uzak main ucu bu agacta YOK (yayinda bizde olmayan commit var)",
                      head, uzak)
    rc, _ = _git(["merge-base", "--is-ancestor", uzak, head])
    if rc == 0:
        return _sonuc("UC", "uzak main ucu HEAD'in atasi (agac uctan GERI DEGIL)", head, uzak)
    if rc == 1:
        return _sonuc("BAYAT", "uzak main ucu HEAD'in atasi DEGIL (agac uctan GERIDE/ayrik)",
                      head, uzak)
    return _sonuc("OLCULEMEDI", "merge-base olculemedi (rc=%s)" % rc, head, uzak)


def bayatlik_engel_metni(b, sayilar, silinen_ornek):
    """Yazma engellendiginde basilan YUKSEK SESLI metin (liste halinde satirlar).

    sayilar: {"yeni","degisen","silinen","baski","taban","konfigur","marka_kanon",
    "model_kanon", "marka_arama"} -> engellenen is.
    silinen_ornek: engellenen DELETE id'leri (en yikici kalem; ornekleri basilir).
    """
    toplam = sum(sayilar.values())
    satirlar = [
        "!! BAYATLIK KAPISI: BU AGACTAN D1'e HICBIR SEY YAZILMADI (durum: %s)." % b["durum"],
        "   Sebep: %s" % b["sebep"],
        "   HEAD=%s · uzak %s ucu=%s"
        % (str(b["head"])[:12], UZAK_DAL, str(b["uzak"])[:12]),
        "   Engellenen is (toplam %d): yeni %d | degisen %d | silinen %d | baski %d | "
        "taban %d | konfigur %d | marka_kanon %d | model_kanon %d | marka_arama %d"
        % (toplam, sayilar.get("yeni", 0), sayilar.get("degisen", 0),
           sayilar.get("silinen", 0), sayilar.get("baski", 0),
           sayilar.get("taban", 0), sayilar.get("konfigur", 0),
           sayilar.get("marka_kanon", 0), sayilar.get("model_kanon", 0),
           sayilar.get("marka_arama", 0)),
        "   NEDEN: bu agac yayindaki ucu bilmiyor. Yazma UYGULANSAYDI baska bir push'un",
        "   D1'e yeni yazdigi urunler SILINIR ya da alanlari ESKI degerlere GERI ALINIRDI",
        "   (site dogru gosterir, Ege bayat gorur = sessiz satis kaybi).",
    ]
    if silinen_ornek:
        satirlar.append(
            "   Silinmeyen id ornekleri: " + ", ".join(silinen_ornek[:10])
            + (" ... (+%d)" % (len(silinen_ornek) - 10) if len(silinen_ornek) > 10 else ""))
    satirlar += [
        "   Coz: agaci uca getir (git pull --ff-only / taze checkout) ve tekrar kos.",
        "   Emniyet agi: uctan kosan CI adimi + .github/workflows/d1-uzlastirici.yml (15 dk).",
        "   NOT: yayin DURMAZ — pre-push hook exit 0 doner, CI adimi continue-on-error.",
    ]
    return satirlar


def kolonlari_oku(tablo):
    """Canli tablonun KOLON ADLARI (kume). Tek PRAGMA — satir YAZMAZ."""
    r = sorgu("PRAGMA table_info(%s)" % tablo)
    return {s["name"] for s in ((r[0].get("results") or []) if r else [])}


def kolon_var_mi(tablo, kolon):
    """Canli tabloda kolon VAR mi? (PRAGMA — satir YAZMAZ, tek ucuz sorgu.)

    NEDEN GEREKLI: yeni kolon canli D1'e ancak `--sema` (ALTER) kosuldugunda girer. Kolonu
    kosulsuz SELECT'e koyarsak, --sema HENUZ kosmadan calisan bir senkron (or. pre-push
    hook'u) "no such column" ile duser ve TUM katalog senkronu olur -> Ege bayat katalog
    okur (sessiz satis kaybi). Kolon yoksa yalniz KONFIGUR senkronu atlanir, katalog akmaya
    devam eder; atlama GURULTULU basilir (asagida)."""
    r = sorgu("PRAGMA table_info(%s)" % tablo)
    return kolon in {s["name"] for s in (r[0].get("results") or [])}


def d1_mevcut(konfigur_kolonu=True, marka_kanon_kolonu=False, model_kanon_kolonu=False,
              marka_arama_kolonu=False):
    """D1'deki {id: (hash, baski)} + {id: taban_fiyat} + {id: seq} + en buyuk seq.
    baski da OKUNUR: baski senkronu (main) onu D1'dekiyle KIYASLAR — degismemisse yazmaz
    (yoksa her yerel kosum tum baski'lari yeniden yazardi).
    taban_fiyat da OKUNUR: taban senkronu (main) onu semadakiyle KIYASLAR — ayni mantik.
    seq de OKUNUR (mevcut_seq): diff_plan'in SEQ SANDVIC mantigi (asagida) icin GEREKLI —
    bkz. diff_plan docstring'i, "yeni" id dizide GERCEKTEN tepede mi yoksa mid-array mi
    ayirt edebilsin diye D1'deki HER satirin KENDI seq'i lazim (eskiden yalniz MAX(seq)
    okunuyordu, tek-tek satir seq'leri KAYIPTI).
    konfigur da OKUNUR (konfigur_kolonu=True ise): konfigur senkronu (main) onu urunler.json'dan
    turetilenle KIYASLAR — degismemisse yazmaz (taban_fiyat/baski ile AYNI desen).
    NOT: taban_fiyat kolonu --sema (GOC_KOLON ALTER) ile eklenir; bu SELECT'ten ONCE
    --sema kosmus olmali (canli uygulama sirasi muhendis raporunda). konfigur kolonu icin bu
    sart YUMUSATILDI: kolon yoksa cagiran konfigur_kolonu=False verir ve SELECT onu istemez
    (bkz. kolon_var_mi) -> --sema unutulsa bile katalog senkronu AKMAYA DEVAM EDER.
    marka_kanon da OKUNUR (marka_kanon_kolonu=True ise): AYNI kosullu desen — kolon canliya
    ALTER ile girmeden once bu kodu push'lamak GUVENLIDIR (SELECT'e KONMAZ, senkron akar).
    🔴 Bu sart, "kolonu SELECT eden kod once push'lanirsa HERKESIN push'u 'no such column'
    ile kirilir" tuzagini yapisal olarak kapatir (merge-kapisi §6.2 sema sirasi).
    model_kanon da OKUNUR (model_kanon_kolonu=True ise): marka_kanon ile BIREBIR ayni
    kosullu desen ve AYNI gerekce.
    marka_arama da OKUNUR (marka_arama_kolonu=True ise): UCUNCU kolon, AYNI kosullu desen.
    🔴 UC JSON-DIZI KOLONUNUN UCU DE KOSULLU: hicbiri ZORUNLU_KOLONLAR'da degil, uculu
    birlikte eksik olsa bile katalog senkronu AKAR."""
    kolonlar = ("id, hash, baski, taban_fiyat, seq"
                + (", konfigur" if konfigur_kolonu else "")
                + (", marka_kanon" if marka_kanon_kolonu else "")
                + (", model_kanon" if model_kanon_kolonu else "")
                + (", marka_arama" if marka_arama_kolonu else ""))
    r = sorgu("SELECT %s FROM urunler" % kolonlar)
    satirlar = (r[0].get("results") or []) if r else []
    mevcut = {s["id"]: (s["hash"], s.get("baski") or "") for s in satirlar}
    mevcut_taban = {s["id"]: int(s.get("taban_fiyat") or 0) for s in satirlar}
    mevcut_seq = {s["id"]: s["seq"] for s in satirlar if s.get("seq") is not None}
    mevcut_konfigur = ({s["id"]: (s.get("konfigur") or "") for s in satirlar}
                       if konfigur_kolonu else {})
    mevcut_marka_kanon = ({s["id"]: (s.get("marka_kanon") or "") for s in satirlar}
                          if marka_kanon_kolonu else {})
    mevcut_model_kanon = ({s["id"]: (s.get("model_kanon") or "") for s in satirlar}
                          if model_kanon_kolonu else {})
    mevcut_marka_arama = ({s["id"]: (s.get("marka_arama") or "") for s in satirlar}
                          if marka_arama_kolonu else {})
    r2 = sorgu("SELECT COALESCE(MAX(seq), 0) AS m FROM urunler")
    mseq = ((r2[0].get("results") or [{}])[0] or {}).get("m") or 0
    return (mevcut, mevcut_taban, mevcut_seq, int(mseq), mevcut_konfigur,
            mevcut_marka_kanon, mevcut_model_kanon, mevcut_marka_arama)


# Sonradan eklenen kolonlar. Mevcut D1 tablosunda CREATE TABLE IF NOT EXISTS bunlari
# EKLEMEZ (tablo zaten var) -> --sema calistiginda eksikler ALTER ile tamamlanir.
GOC_KOLON = [
    ("aciklama", "TEXT NOT NULL DEFAULT ''"),
    ("ege", "TEXT NOT NULL DEFAULT ''"),
    ("hs_baslik", "TEXT NOT NULL DEFAULT ''"),
    ("hs_baslik_kok", "TEXT NOT NULL DEFAULT ''"),
    ("hs_govde", "TEXT NOT NULL DEFAULT ''"),
    ("hs_govde_kok", "TEXT NOT NULL DEFAULT ''"),
    # BASKI onerisi (siparis yonetimi paketi) — gizli kayittan doldurulur (asagida).
    ("baski", "TEXT NOT NULL DEFAULT ''"),
    # PARAMETRIK TABAN FIYAT (TL, tam sayi) — jenerator/urunler/<id>.json tabanFiyatTL'den
    # doldurulur. Mevcut canli tabloda CREATE atlanir -> --sema ALTER ile ekler. HASH'e
    # KARISMAZ; hedefli UPDATE (taban_senkron_sql) ile senkronlanir (baski deseni).
    ("taban_fiyat", "INTEGER NOT NULL DEFAULT 0"),
    # KONFIGUR SEMASI (kanonik JSON metin) — urunler.json "konfigur" alanindan doldurulur.
    # Worker bundle'inin (shop/src/konfigurlar.js) D1 ikizi; HASH'e KARISMAZ, hedefli UPDATE
    # (konfigur_senkron_sql) ile senkronlanir. Gerekce -> d1-sema.sql konfigur kolonu yorumu.
    ("konfigur", "TEXT NOT NULL DEFAULT ''"),
    # ATOMIK YAYIN (31 Tem) — TASLAK/YAYINDA ayrimi. Yeni satir DAIMA yayinda=0 girer
    # (satir_sql INSERT VALUES); yayina alma AYRI ve ATOMIK bir adimdir
    # (tools/yayin-kapisi.py --yayinla: /urun/<id>/ CANLIDA 200 dondugu dogrulanmadan
    # UPDATE yapilmaz). KOLONLAR'da BILEREK YOK -> icerik upsert'i mevcut satirin
    # yayinda degerine DOKUNMAZ. Gerekce + olculen pencere -> d1-sema.sql yorumu.
    ("yayinda", "INTEGER NOT NULL DEFAULT 0"),
    ("release_id", "TEXT NOT NULL DEFAULT ''"),
    # TICARI HAL (31 Tem) — Ege fiziksel urunu ALGILASIN. Gerekce + uc-degerli `stokta`
    # semantigi d1-sema.sql'in "TICARI HAL" blogunda; kanonik degerler arama.tur_kanonik /
    # arama.stokta_kanonik. Bu ikisi taban_fiyat/konfigur'un AKSINE HASH'E GIRER ve icerik
    # upsert'i ile yazilir (KOLONLAR + satir_sql) — alanlar PUBLIC urunler.json'da oldugu
    # icin CI ve yerel AYNI degeri gorur, baski'daki "yetki" sorunu YOKTUR.
    # 🔴 ALTER DEFAULT'u -1 (BILINMIYOR), 0 DEGIL: goc anindan senkron bitene kadarki
    # pencerede mevcut 15.975 satir "stokta degil" DEGIL "bilinmiyor" olur (fail-closed
    # ama katalogu topluca TUKENMIS ilan etmez).
    ("tur", "TEXT NOT NULL DEFAULT ''"),
    ("stokta", "INTEGER NOT NULL DEFAULT -1"),
    # ALT KATEGORI (1 Agu) — kategori ICINDEKI daraltma etiketi. tur/stokta ile AYNI
    # sinif: PUBLIC urunler.json alani, icerik upsert'i ile yazilir, HASH'E GIRER
    # (KOLONLAR'da da VAR). Gerekce + fail-closed kural: d1-sema.sql altkategori yorumu
    # ve arama.altkategori_kanonik.
    ("altkategori", "TEXT NOT NULL DEFAULT ''"),
    # UYUM (2 Agu) — arac uyumlulugu (JSON dizi). altkategori/tur/stokta ile AYNI sinif:
    # PUBLIC urunler.json alani, icerik upsert'i ile yazilir, HASH'E GIRER (KOLONLAR'da da
    # VAR). Gerekce + fail-closed kural: d1-sema.sql uyum yorumu ve arama.uyum_kanonik.
    # ALTER DEFAULT'u '[]' ('' DEGIL): kolon JSON DIZI tasir, okuma ucu JSON.parse'i
    # kosulsuz uygulayabilsin (marka kolonunun deseni). Goc anindan senkron bitene kadarki
    # pencerede mevcut satirlar "uyum bilgisi yok" der — yanlis uyum VAAT ETMEZ.
    ("uyum", "TEXT NOT NULL DEFAULT '[]'"),
    # KANONIK MARKA UYELIGI (4 Agu) — urunun uye oldugu /marka/ sayfalarinin kanonik adlari
    # (JSON dizi). konfigur/taban_fiyat SINIFINDA: HASH'e KARISMAZ, HEDEFLI UPDATE ile
    # senkronlanir (marka_kanon_plan). Gerekce + olculen sessiz hata (9 markada 120 kalem
    # cip-sayfa ayrismasi): d1-sema.sql marka_kanon yorumu.
    # ALTER DEFAULT'u '[]' ('' DEGIL): kolon JSON DIZI tasir, okuma ucu JSON.parse'i
    # kosulsuz uygulayabilsin (marka/uyum kolonlarinin deseni). Goc anindan senkron bitene
    # kadarki pencerede mevcut satirlar "kanonik uyelik bilinmiyor" der — YANLIS uyelik
    # VAAT ETMEZ (uc bu kolona ancak dolduktan sonra gecirilir; bkz. muhendis raporu).
    ("marka_kanon", "TEXT NOT NULL DEFAULT '[]'"),
    # KANONIK MODEL UYELIGI (5 Agu) — urunun uye oldugu YAYIMLANAN /marka/<m>/<model>/
    # sayfalarinin kanonik etiketleri (JSON dizi). marka_kanon ile AYNI SINIF: HASH'e
    # KARISMAZ, HEDEFLI UPDATE ile senkronlanir (model_kanon_plan). Gerekce + olculen
    # sessiz hata (96 kovada 390 kalem sayfa-suzgec ayrismasi) ve "uc bunu HAM `model`in
    # YERINE degil BIRLESIM olarak okur" olcumu: d1-sema.sql model_kanon yorumu.
    # ALTER DEFAULT'u '[]' ('' DEGIL): kolon JSON DIZI tasir (marka/uyum/marka_kanon deseni);
    # goc anindan senkron bitene kadarki pencerede satirlar "kanonik model uyeligi bilinmiyor"
    # der — YANLIS uyelik VAAT ETMEZ.
    ("model_kanon", "TEXT NOT NULL DEFAULT '[]'"),
    # MARKA ARAMA UYELIGI (5 Agu) — `?q=<marka>` kolunun UCTA cozulmesi icin. marka_kanon /
    # model_kanon ile AYNI SINIF (hash'e karismaz, hedefli UPDATE, DEFAULT '[]') ama AYRI
    # kolon: marka_kanon cipi besler ve UYELIK tanimini tasimalidir; baslik uyumu ona
    # eklenseydi cip sayfadan fazla sayar ve marka-invaryant-kapisi.py FILTRE ekseni
    # bozulurdu. Gerekce + olculen sessiz hata (canli `?q=MAN` = 3539) ve "uc bunu ham
    # `marka` ile BIRLESIM DEGIL TEK BASINA okur" olcumu: d1-sema.sql marka_arama yorumu.
    ("marka_arama", "TEXT NOT NULL DEFAULT '[]'"),
    # TAVSIYE FILAMENT (11 Agu) — urunun KENDI malzeme onerisi (JSON dizi). tur/stokta/
    # altkategori/uyum ile AYNI SINIF: PUBLIC urunler.json alani, icerik upsert'i ile
    # yazilir, HASH'E GIRER (KOLONLAR'da da VAR). Gerekce + "liste SIRALANMAZ" kurali +
    # fail-closed yonu ("DUR", "BOSALT" degil): d1-sema.sql tavsiye_filament yorumu ve
    # arama.tavsiye_filament_kanonik.
    # ALTER DEFAULT'u '[]' ('' DEGIL): kolon JSON DIZI tasir, okuma ucu JSON.parse'i
    # kosulsuz uygulayabilir (marka/uyum/marka_kanon deseni). Goc anindan senkron bitene
    # kadarki pencerede mevcut satirlar "override YOK" der -> okuyan uc bugunku davranisi
    # (kategori haritasi) uygular; YANLIS bir malzeme ON-SECILMEZ.
    ("tavsiye_filament", "TEXT NOT NULL DEFAULT '[]'"),
    # BOY SECENEKLERI — PUBLIC fiyat girdisi; icerik upsert'i + hash kapsaminda.
    ("boy_secenekleri", "TEXT NOT NULL DEFAULT '[]'"),
    # BOY ETIKETI (17 Ara 2026) — boy seciminin satir adi; '' = varsayilan ("Boy").
    # PUBLIC katalog metni; icerik upsert'i + hash kapsaminda (arama.urun_hash).
    # Worker siparis kalemine buradan yazar (istemciden gelen etiket KULLANILMAZ).
    ("boy_etiketi", "TEXT NOT NULL DEFAULT ''"),
]

# siparisler icin ayni mekanizma (shop kargo + siparis yonetimi paketleri): DEFAULT'lu
# ekleme -> eski siparis satirlari bozulmaz (kargo/KDV tahsil edilmedi, onay kutusu yoktu).
GOC_KOLON_SIPARIS = [
    ("kargo_kurus", "INTEGER NOT NULL DEFAULT 0"),
    ("kdv_kurus", "INTEGER NOT NULL DEFAULT 0"),
    ("odeme_yontemi", "TEXT NOT NULL DEFAULT 'kart'"),
    ("sozlesme_onay", "TEXT NOT NULL DEFAULT ''"),
    # Siparis yonetimi paketi: kargo firma+kodu + durum gecmisi (same-row, ek satir yazmaz).
    ("kargo_firma", "TEXT NOT NULL DEFAULT ''"),
    ("kargo_kodu", "TEXT NOT NULL DEFAULT ''"),
    ("durum_gecmisi", "TEXT NOT NULL DEFAULT ''"),
    # Reklam ROI olcumu (reklam-roi-sistemi.md Faz 0): atif kimlikleri (GA client_id + Meta
    # fbp/fbc + UTM) kompakt JSON. Purchase event (shop donus) bunlari kullanir; PII yok.
    ("atif", "TEXT NOT NULL DEFAULT ''"),
    # KANAL AYRACI (1 Agu 2026, WhatsApp siparis ucu — shop/src/yonet.js /wa-siparis):
    # 'site' | 'whatsapp'. DEFAULT 'site' -> ALTER anindan itibaren MEVCUT TUM satirlar
    # DOGRU degeri alir (hepsi site siparisiydi): geriye doldurma GEREKMEZ, `yayinda`
    # kolonundaki gibi bir sira tuzagi YOKTUR. Gerekce: tools/d1-sema.sql kanal yorumu.
    ("kanal", "TEXT NOT NULL DEFAULT 'site'"),
    # Dis sistemin KENDI siparis numarasi (Ege: PR-yyMMdd-HHmmss, sonek YOK). Mutabakat +
    # /wa-siparis idempotens anahtari. Site siparislerinde '' kalir.
    ("dis_no", "TEXT NOT NULL DEFAULT ''"),
    ("musteri_notu", "TEXT NOT NULL DEFAULT ''"),
    # HAVALE DEKONT REFERANSI (K284, 24 Agu 2026): /yonet/havale-onay ucu
    # 'havale-bekliyor' -> 'odendi' geciste ZORUNLU delil olarak yazar. DEFAULT '' ->
    # eski satirlar bozulmaz ('' = bu uctan onaylanmadi). Gerekce + gizlilik kurali:
    # tools/d1-sema.sql havale_dekont_ref yorumu.
    # 🔴 SIRA: kolon CANLIYA bu goc ile iner ve worker deploy'undan ONCE inmelidir —
    # kolon yokken uc fail-closed 503 doner (referanssiz 'odendi' YAZILMAZ).
    ("havale_dekont_ref", "TEXT NOT NULL DEFAULT ''"),
]

# 🔴 dis_no TEKILLIGI ICIN AYRI BIR LISTE YOKTUR: kismi UNIQUE indeks asagidaki GOC_INDEKS
# KAYIT DEFTERINDE (`siparisler_kanal_dis_no`) tanimlidir. Ayri bir SIPARIS_INDEKS listesi
# tutulsaydi indeks kurulurdu ama KURULDUGU DOGRULANMAZDI (fail-closed hal makinesinin
# disinda kalirdi) — tek-yonlu kapi tam da orada acilir. Bkz. GOC_INDEKS yorumu.

# ON CONFLICT (UPDATE) sirasinda GUNCELLENEN kolonlar.
# "baski" BILEREK YOK: baski yalnizca gizli .urun-kaynaklari.json'da (CI'da yok).
# Content upsert'i baski'yi da yazsaydi CI HER kosumda baski'yi '' YAPARDI (D1'den
# SILERDI — 2026-07-18: canlida 7381 satirin hepsinde baski='' bulundu, sebep buydu).
# baski AYRI senkronla yonetilir (baski_senkron_sql + main) ve SADECE dosyasi olan
# ortam (yerel) yazar. INSERT VALUES'ta baski VAR (yeni satir onu alir); sadece
# CONFLICT/UPDATE yolu baski'ya dokunmaz.
#
# 🔴 KOLONLAR ile satir_sql'in INSERT listesi AYRISAMAZ: aradaki fark TAM OLARAK
# KASITLI_DISARIDA olmalidir (invaryant; tools/stok-d1-kapisi.py C ekseni bunu olcer).
# Yeni bir icerik kolonu INSERT'e eklenip KOLONLAR'a eklenmezse satir ILK yazimda dogru,
# sonraki her guncellemede ESKI deger ile kalir — sessiz bayatlik. Kapi bunu kirmizi yakar.
KOLONLAR = [
    "hash", "baslik", "kategori", "marka", "fiyat", "gorsel", "parametrik", "hs",
    "aciklama", "ege", "hs_baslik", "hs_baslik_kok", "hs_govde", "hs_govde_kok",
    # TICARI HAL — hash'e girdikleri icin ON CONFLICT yolunda da GUNCELLENMELIDIR:
    # "tukendi" isareti mevcut bir satirda degistiginde upsert calisir ve stokta'yi
    # yazar. KOLONLAR'da olmasalardi hash yeni degerle yazilir ama stokta ESKI kalirdi
    # (hash "senkron" der, veri bayat = en kotu tur sessiz hata).
    "tur", "stokta",
    # ALT KATEGORI — hash'e girdigi icin ON CONFLICT yolunda da GUNCELLENMELIDIR:
    # mevcut bir urunun altkategorisi degistiginde upsert calisir ve kolonu yazar.
    # KOLONLAR'da olmasaydi hash yeni degerle yazilir ama altkategori ESKI kalirdi
    # (hash "senkron" der, alt-filtre bayat = sessiz hata).
    "altkategori",
    # UYUM — hash'e girdigi icin ON CONFLICT yolunda da GUNCELLENMELIDIR: mevcut bir urunun
    # uyum listesi degistiginde upsert calisir ve kolonu yazar. KOLONLAR'da olmasaydi hash
    # yeni degerle yazilir ama uyum ESKI kalirdi (hash "senkron" der, Ege bayat uyum
    # servis eder = musteriye yanlis uyum vaadi, sessiz).
    "uyum",
    # TAVSIYE FILAMENT — hash'e girdigi icin ON CONFLICT yolunda da GUNCELLENMELIDIR:
    # mevcut bir urunun malzeme onerisi degistiginde upsert calisir ve kolonu yazar.
    # KOLONLAR'da olmasaydi satir ILK yazimda dogru, sonraki her guncellemede ESKI oneri
    # ile kalirdi — ve oneri bir FIYAT girdisi oldugu icin (on-secilen malzeme sepet
    # carpanini surer) edge modunda panel sunucudan FARKLI tutar gosterirdi: hash
    # "senkron" der, tutar ayrisir = sessiz fiyat sapmasi.
    "tavsiye_filament",
    "boy_secenekleri",
    "boy_etiketi",
]

# satir_sql INSERT'inde YAZILAN ama ON CONFLICT/UPDATE yolunda BILEREK guncellenmeyen
# kolonlar — her biri icin GEREKCE (kapi gerekcesiz giris kabul etmez):
KASITLI_DISARIDA = {
    "id": "catisma anahtari — zaten esit, UPDATE'i anlamsiz",
    "seq": "katalog sirasi ILK eklemede sabitlenir; upsert'te korunur (rid/FTS rowid sabit)",
    "baski": "gizli .urun-kaynaklari.json'dan gelir; CI o dosyayi GORMEZ -> upsert yazsaydi "
             "her CI kosumu baski'yi '' yapip D1'den SILERDI (2026-07-18 olculdu)",
    "yayinda": "atomik yayin: 0 -> 1 gecisini YALNIZ yayin-kapisi yazar; icerik degisimi "
               "yayindaki urunu TASLAGA dusurmemeli",
}


def baski_haritasi():
    """Gizli .urun-kaynaklari.json'dan id -> baski onerisi. "-"/bos placeholder atlanir.
    Dosya yoksa (CI/baska makine) BOS harita — baski kolonu '' kalir, worker fallback'e duser.
    PUBLIC repoya sizmaz: yalnizca D1'e (ozel) yazilir, urunler.json'a DEGIL."""
    if not os.path.exists(KAYNAKLAR):
        return {}
    try:
        with open(KAYNAKLAR, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, json.JSONDecodeError):
        return {}
    harita = {}
    if isinstance(d, dict):
        for uid, kayit in d.items():
            if not isinstance(kayit, dict):
                continue
            b = (kayit.get("baski") or "").strip()
            if b and b != "-":
                harita[uid] = b
    return harita


# ─── BASKI ve DIFF-HASH AYRIMI (thrash onarimi, 2026-07-18) ───────────────────
# diff-upsert'in "hash" alani = SADECE arama.urun_hash(u) (PUBLIC icerik). baski ASLA
# hash'e KARISMAZ.
#   NEDEN (olculmus hata): eski etkin_hash() baski'yi hash'e katiyordu. Ama baski yalnizca
#   gizli .urun-kaynaklari.json'da; YEREL onu gorur, GitHub Actions (gitignore) GORMEZ.
#   Sonuc: yerel "baski'li hash", CI "baski'siz hash" yazip birbirini EZDI. Her push'ta
#   ~3.700 baski'li urun "degismis" gorunup yeniden yaziliyordu (12 urunluk batch'te
#   ~7.400 yazma = neredeyse tam rebuild; D1 gunluk 100.000 yazma limitine dogru kosuyordu).
#   Ustelik baski KOLONLAR'daydi -> CI content-upsert'i baski'yi '' yapip D1'den SILIYORDU.
# COZUM:
#   (1) hash iki ortamda AYNI (baski'siz) -> content thrash BITER.
#   (2) baski AYRI senkronlanir (baski_senkron_sql), yalnizca dosyasi olan ortam (yerel)
#       ve SADECE D1'dekinden farkliysa yazar -> degismeyen baski'ye dokunulmaz, CI silmez.
def baski_senkron_sql(uid, baski):
    """Tek urun icin SADECE baski kolonunu gunceller (content'e/hs'e dokunmaz -> hash ayni,
    FTS tetigi calismaz, ek satir yazmaz). Yalnizca baski FIILEN degistiyse cagrilir (main)."""
    return "UPDATE urunler SET baski=%s WHERE id=%s;" % (q(baski), q(uid))


# ─── PARAMETRIK TABAN FIYAT (D1 feed'i) ──────────────────────────────────────
# Parametrik urunun public fiyat'i BOS; taban fiyat jenerator/urunler/<id>.json
# tabanFiyatTL'de yasar. Bu bilgi D1'e HIC gitmiyordu -> Ege (bot) parametrik urunde
# fiyat goremiyor, siparisi insana devrediyor (sessiz satis kaybi). Cozum: taban_fiyat
# kolonu + HEDEFLI UPDATE (baski deseni). HASH'e KATILMAZ -> content thrash yok.
def taban_fiyat_haritasi():
    """jenerator/urunler/<id>.json -> {id: tabanFiyatTL(int)} (tabanFiyatTL None/eksik
    ATLANIR). build.py uret_taban_fiyatlar() ile AYNI dosya + AYNI kural (tek kaynak).
    Dizin yoksa (beklenmez; git'te izlenir) BOS harita -> taban_fiyat 0 kalir, Ege
    fallback'e duser (mevcut davranis, regresyon degil)."""
    harita = {}
    if not os.path.isdir(JEN_URUN_DIR):
        return harita
    for ad in sorted(os.listdir(JEN_URUN_DIR)):
        if not ad.endswith(".json"):
            continue
        try:
            with open(os.path.join(JEN_URUN_DIR, ad), encoding="utf-8") as f:
                sema = json.load(f)
        except (OSError, json.JSONDecodeError):
            continue
        taban = sema.get("tabanFiyatTL")
        if taban is None:
            continue
        try:
            harita[sema.get("id") or ad[:-5]] = int(taban)
        except (TypeError, ValueError):
            continue
    return harita


def taban_senkron_sql(uid, taban):
    """Tek urun icin SADECE taban_fiyat kolonunu gunceller (content'e/hs'e DOKUNMAZ ->
    hash ayni, FTS tetigi (WHEN old.hs<>new.hs) CALISMAZ, ek FTS satiri yazmaz).
    Yalnizca taban FIILEN degistiyse cagrilir (taban_plan)."""
    return "UPDATE urunler SET taban_fiyat=%d WHERE id=%s;" % (int(taban), q(uid))


def izle(izleme, uid, sql, alanlar):
    """GERI-OKUMA IZI: bir SQL ifadesinin HANGI satirin HANGI alanlarini hangi degere
    getirmesi gerektigini kaydeder. `izleme` None ise (eski cagri yerleri / birim testler)
    NO-OP -> plan fonksiyonlarinin donus imzasi ve davranisi DEGISMEZ.

    🔴 NEDEN AYRI BIR AYNA DEGIL: beklenen deger, SQL'in URETILDIGI YERDE kaydedilir.
    Beklentiyi ikinci bir fonksiyonda yeniden turetmek [[ayna-kapi-kesif-ekseni]] sinifi
    bir drift acardi (plan degisir, ayna eskir, geri-okuma yanlis seyi dogrular)."""
    if izleme is not None:
        izleme.append({"id": uid, "sql": sql, "alanlar": alanlar})


def taban_plan(urunler, tabanlar, mevcut_taban, izleme=None):
    """SAF plan (canli D1'e DOKUNMAZ -> birim testi burayi cagirir). Doner: hedefli
    taban_fiyat UPDATE'leri listesi.
    - tabanlar   = {id: int}  jenerator semasindaki tabanFiyatTL (istenen deger)
    - mevcut_taban = {id: int} D1'deki mevcut taban_fiyat (yeni urun icin yok -> 0)
    KURAL: yalnizca semada taban VAR (parametrik) VE D1'deki degerden FARKLIYSA 1 UPDATE.
    Yeni urunde mevcut_taban 0 doner -> INSERT'ten SONRA (main ifade sirasi) UPDATE eder.
    Boylece 21 parametrik urun D1'de fiyati gorunur; hash'e dokunmadigi icin no-op tuzagina
    dusmez (diff_plan hash degismedi der ama taban_plan yine de senkronlar)."""
    if not tabanlar:
        return []
    out = []
    gorulen = set()
    for u in urunler:
        uid = u.get("id")
        if not uid or uid in gorulen:
            continue
        gorulen.add(uid)
        hedef = tabanlar.get(uid)
        if hedef is None:
            continue  # taban yok (normal urun / tabanFiyatTL null) -> taban_fiyat 0 kalir
        if int(hedef) != int(mevcut_taban.get(uid, 0)):
            sql = taban_senkron_sql(uid, hedef)
            out.append(sql)
            izle(izleme, uid, sql, {"taban_fiyat": int(hedef)})
    return out


# ─── KONFIGUR SEMASI (D1 feed'i — Worker bundle'inin ikizi) ──────────────────
# NEDEN: "olcuye ozel dekor" urununun fiyat semasi (boy araligi + capalar + malzeme
# katsayilari) IKI yerde yasiyordu: urun VERISI D1'de (otomatik, pre-push hook), SEMA
# Worker bundle'inda (shop/src/konfigurlar.js — ELLE uretilen artefakt + ELLE deploy).
# Iki kaynak = urun eklerken iki elle adim; 30 Tem'de ikisi de atlandi. Kolon o semayi
# D1'e tasir; urun eklenince hook zaten senkronlar.
#
# 🔴 NEDEN ICERIK-UPSERT'E KONMAZ (bu paketin EN KRITIK bulgusu, olculdu):
#   arama.urun_hash() konfigur alanini KAPSAMIYOR — yalnizca id/baslik/kategori/marka/
#   fiyat/gorsel/parametrik/haystack/aciklama/ege alanlarini ozetler. Yani BIR URUNUN
#   konfigur'u degisse (or. fiyat capasi 500 -> 700 TL) hash AYNI KALIR, diff_plan o urunu
#   "degismemis" sayar ve satiri yeniden YAZMAZ. konfigur KOLONLAR listesine (ON CONFLICT
#   UPDATE) konsaydi bu SESSIZ HATA uretirdi: D1'deki sema eskimis kalir, F4'te (Worker
#   D1'den okumaya cevrildiginde) musteriye ESKI fiyat cikardi ve hicbir uyari olmazdi.
#   Cozum taban_fiyat deseninin AYNISI: hash'e KARISMAZ + HEDEFLI UPDATE.
def konfigur_haritasi_d1(urunler):
    """urunler listesinden {id: kanonik-JSON-metin} + atlanan (bozuk) kayitlarin listesi.

    Doner: (harita, atlanan)  — atlanan = [(id, sebep), ...]

    DOGRULAMA TEK KAYNAK: konfigur-bundle-kapisi.py'nin _sema_dogrula + _sayi_normalize
    fonksiyonlari. Worker bundle'i ile D1 kolonu AYNI dogrulamadan ve AYNI sayi
    normalizasyonundan gecer -> ikisi insaatan ayrisamaz (1.0 vs 1 gibi yazim farki iki
    tarafta da ayni sekilde silinir).

    FAIL-CLOSED (bundle kapisiyla AYNI ilke, ama BLAST RADIUS'u dar): kapi (CI'da bloklayici)
    bozuk konfigur gorunce TUM artefakti uretmeyi reddeder. Burada ayni davranis TUM katalog
    senkronunu durdururdu — pre-push hook'u fail-open oldugu icin push yine gecer, ama D1
    bayat kalir ve Ege urunleri goremez (sessiz satis kaybi). Bu yuzden burada fail-closed
    SATIR DUZEYINDE uygulanir: bozuk kayit haritaya GIRMEZ -> konfigur_plan onu '' YAPAR ->
    Worker fail-closed 400 uretir (kalem WhatsApp'a duser). Okan kurali: "siparis kaybetmek
    yanlis tahsilattan iyidir". Atlanan kayitlar main'de GURULTULU basilir; CI'daki bundle
    kapisi zaten ayni veriyi kirmizi yakar."""
    harita = {}
    atlanan = []
    for u in urunler:
        if not isinstance(u, dict) or "konfigur" not in u:
            continue          # katalogun ~%99,9'u: konfigurlu DEGIL -> '' (sessiz, normal hal)
        uid = u.get("id")
        if not isinstance(uid, str) or not uid:
            atlanan.append(("<id YOK>", "id'siz konfigurlu urun kaydi"))
            continue
        if not u["konfigur"]:
            atlanan.append((uid, "konfigur alani VAR ama BOS/NULL"))
            continue
        sema_hata = kbk._sema_dogrula(uid, u["konfigur"])
        if sema_hata:
            atlanan.append((uid, sema_hata))
            continue
        harita[uid] = konfigur_kanonik(u["konfigur"])
    return harita, atlanan


def konfigur_kanonik(konf):
    """Konfigur objesini KANONIK JSON metne cevirir (D1'de saklanan bicim).
    sort_keys -> anahtar sirasi degisimi sahte UPDATE uretmez; kompakt ayirac -> D1'de
    gereksiz bayt yok; _sayi_normalize -> 1.0/1 yazim farki sahte UPDATE uretmez."""
    return json.dumps(kbk._sayi_normalize(konf), ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"))


# ─── GENEL "METIN SEMA KOLONU" SENKRONU (konfigur bugun; sari seri YARIN) ────
# 🟡 NEDEN GENEL: konfigur TEK ornek DEGIL — parametrik ("olcuye ozel", sari seri) urunlerin
# semalari da AYNI ikiligi tasiyor: veri jenerator/urunler/<id>.json'da, Worker ise onlari
# shop/src/semalar.js'teki ELLE YAZILMIS statik import listesinden gorur (23 import satiri;
# konfigurlar.js'in aksine bir kapi tarafindan URETILMEZ bile). Bu yuzden "hash'e karismayan
# JSON sema kolonunu hedefli UPDATE ile senkronla" MAKINESI kolon-adindan bagimsiz yazildi;
# sari seri sirasi geldiginde yeni bir plan/SQL fonksiyonu DEGIL, yalnizca yeni bir kolon adi
# + kendi haritasi gerekir.
#
# NEDEN TEK JSON "zarf" KOLONU DEGIL (or. sema='{"konfigur":...,"parametrik":...}'):
#   1. ALTER TABLE ADD COLUMN bu semada O(1) ve deponun KANITLI deseni (GOC_KOLON ile bugune
#      dek 8 kolon boyle eklendi) -> "genisletilebilirlik" icin zarf sarti YOK.
#   2. AYRI kolon = AYRI sorgulanabilirlik: rapor/fail-closed kapisi `WHERE konfigur <> ''`
#      diyebilir; zarfta her satirin JSON'unu acmak gerekirdi.
#   3. IZOLASYON: sari seri semasindaki bir hata konfigur baytlarina DOKUNAMAZ (ayni satirin
#      ayni hucresini paylasmazlar).
#   4. Zarf, surum/goc alani (schemaVersion) ve zarf-ici birlestirme mantigi gerektirirdi =
#      bugun bedeli olan, karsiligi olmayan genellestirme.
def marka_kaynaklari(urunler):
    """MARKA TEK KAYNAKLARINI bir kez kurar: (mmb, evren, ek, sebep).

    sebep None = kuruldu; DOLU ise KURULAMADI (cagiran senkronu ATLAR).

    🔴 NEDEN ORTAK + BELLEKLI: marka_kanon ile marka_arama AYNI evreni kullanir ve
    `cip_evreni_markalari` katalogun TAMAMI uzerinde cip indeksini yeniden uretir. Iki ayri
    kurulum, pre-push kancasinda kosan bu araca bedava bir ikinci tam tarama eklerdi.
    (`model_kanon_haritasi` BILEREK KENDI kurulumunu yapar: o ayrica `gruplandir` da
    ister ve govdesi komsu bir kolonun isidir — buraya cekmek onun kabul testini bu dalin
    kapsamina sokardi. Yani kosum basina IKI kurulum var, UC degil.)
    🔴 BELLEK ANAHTARINDA `KOK` VAR: fail-closed dali (KOK bozuk -> sebep) bellek yuzunden
    SESSIZCE gecemesin — kok degisirse yeniden kurulur ve HATA yeniden olculur."""
    anahtar = (id(urunler), KOK)
    onceki = _MARKA_KAYNAK_BELLEK.get("anahtar")
    if onceki == anahtar:
        return _MARKA_KAYNAK_BELLEK["deger"]
    try:
        import marka_model_build as mmb                            # noqa: PLC0415
        with open(os.path.join(KOK, "index.html"), encoding="utf-8") as f:
            index_html = f.read()
        evren = mmb.MarkaEvreni(index_html)
        ek = mmb.cip_evreni_markalari(urunler, index_html)
        sonuc = (mmb, evren, ek, None)
        if not evren.taninmis:
            sonuc = (None, None, None,
                     "marka evreni BOS (index.html TANINMIS_MARKALAR okunamamis)")
    except SystemExit as e:            # tek kaynak modulleri fail-closed sys.exit eder
        sonuc = (None, None, None, "SystemExit: %s" % (e.code,))
    except Exception as e:                                         # noqa: BLE001
        sonuc = (None, None, None, "%s: %s" % (type(e).__name__, e))
    # `urunler` referansi TUTULUR: yoksa liste cop toplanip id() baska bir nesneye
    # yeniden atanabilir ve bellek YANLIS katalogun evrenini dondurebilirdi.
    _MARKA_KAYNAK_BELLEK.update({"anahtar": anahtar, "deger": sonuc, "ref": urunler})
    return sonuc


_MARKA_KAYNAK_BELLEK = {}


def marka_kanon_haritasi(urunler):
    """{id: kanonik JSON dizi metni} — urunun UYE OLDUGU /marka/<slug>/ sayfalarinin
    kanonik adlari. Doner: (harita, sebep). sebep None = turetildi; DOLU ise TURETILEMEDI.

    🔴 KAYNAK (K133, SPEC ADIM-2): FILTRE/uyelik kumesi, marka SAYFASI kovasiyla AYNI
    kanonik yuklemden turetilir. Sayfa kovasi FAZ 1B ile `marka_model_build.baslik_uyelikleri`
    cagirarak kanonik marka ekler; bu fonksiyon da AYNI cagriyi yapar (`mmb.baslik_uyelikleri`).
    Ikinci bir govde / ikinci bir ucun-yuklemi YAZILMAZ — ikiz tanimin sessiz ayrismasi
    ([[ikiz-tanim-sessiz-ayrisma]]) burada kapinin olcudugu sorun: 45 GERCEK marka sayfada
    var, filtrede yok (musteri cipe basincav urunu KAYBEDER).

    🔴 IKINCI KATLAMA TABLOSU YOK: deger deponun TEK KAYNAGINDAN — ana sayfa marka
    filtresinin ta kendisi olan marka_model_build.marka_uyelikleri() VE sayfa kovasinin
    FAZ 1B kolu `baslik_uyelikleri` — turetilir. Yeni bir liste ya da ikinci bir tablo
    ACILMAZ.

    🔴 23 MODEL JETONU HARIC (K133, SPEC ADIM-1; K126 subsumption sonrasi): spec'in
    `_hedef_markalar` filtresi YALNIZ `marka_only>0` (gercek marka) olan markalari
    icerir. Model jetonlari (EXC, Duke, 690, 1290, Huawei, TomTom …) bu koldan
    etkilenmez — kendi marka sayfasi ayri bir yapisal soru olarak kalir
    (`marka_kanon` kolonunda bu turda DOKUNULMAZ davranisi).

    🔴 KAYNAK YINE `index.html`: client-side `markaSorgusuEsler` zaten
    `markaUyeMi || baslikMarkalari` (marka[] ∪ baslikta TAM KELIME) kuralini calistirir.
    D1 marka_kanon bunu KANONIK URETIMIYLE yapar; uc yalnizca hazir degeri okur.

    🔴 FAIL-CLOSED YONU "ATLA", "BOSALT" DEGIL: tek kaynak okunamazsa (index.html bozuk,
    cip indeksi yuklenemedi...) BOS harita DONMEZ — sebep dondurulur ve cagiran senkronu
    ATLAR. Bos harita donseydi sema_plan her satiri '[]' YAPARDI: tek bir okuma hatasi
    TUM katalogu marka cipinden dusururdu. Bayat deger, bos degerden iyidir."""
    mmb, evren, ek, sebep = marka_kaynaklari(urunler)
    if sebep:
        return {}, sebep
    # Sayfa kovasinin AYNI yukleminden turetilir (K133, SPEC ADIM-2). `gruplandir` zaten
    # `marka_uyelikleri` + FAZ 1B `baslik_uyelikleri` cagirarak kovayi kurar; biz burada
    # yalnizca _hedef_markalar setini DARALTMADAN (sadece marka_only>0) ayni fonksiyonlari
    # yeniden isletiriz. Maliyet: bir ek `gruplandir` tarama; UCUNCU tarama (d1-sync
    # basina model_kanon_haritasi zaten kendi `gruplandir`ini cagirir), fail-closed sinirlarda
    # ekstra fayda/yuk degil — kosum basina tarama 2 -> 3 olur, UCTAN ucuz.
    try:
        veri = mmb.gruplandir(urunler, evren, ek)
    except SystemExit as e:
        return {}, "SystemExit: %s" % (e.code,)
    except Exception as e:                                         # noqa: BLE001
        return {}, "gruplandir: %s: %s" % (type(e).__name__, e)
    # 🔴 23 MODEL JETONU HARIC tutulur: yalniz marka_only>0 (gercek marka) olan markalar
    # _hedef_markalar'a girer. Model jetonlari (marka_only==0) bu koldan ETKILENMEZ —
    # spec K133 adim-1'in "23 model jetonunun uyelik/sayfa davranisi DEGISMEYECEK" hükmu.
    _hedef_markalar = sorted(m for m, d in veri.items() if d.get("marka_only"))
    _ad_kanonu, _azami_ad = mmb.baslik_uyelik_hazirlik(_hedef_markalar, evren)
    harita = {}
    for u in urunler:
        if not isinstance(u, dict):
            continue
        uid = u.get("id")
        if not uid:
            continue
        uyeler = mmb.marka_uyelikleri(u.get("marka") or [], evren, ek)
        if not uyeler:
            continue
        # SIRA urunun kendi `marka` dizisinden gelir (marka_uyelikleri onu korur);
        # UYELIK anlami siradan BAGIMSIZDIR. Uyesiz urun haritaya GIRMEZ -> hedef
        # '[]' = D1 varsayilani -> UPDATE URETILMEZ (olcek kapisi; konfigur deseni).
        # FAZ 1B — baslik_uyelikleri ayni yukleminden turetilir; bu ekler marka_kanon
        # kolonunu sayfa kovasiyla BIREBIR esitler (45 gercek marka eksik kalmaz).
        baslik_uyeler = mmb.baslik_uyelikleri(u, evren, _ad_kanonu, _azami_ad, ek)
        uyeler = list(uyeler)
        for kan in baslik_uyeler:
            if kan not in uyeler:
                uyeler.append(kan)
        harita[uid] = json.dumps(uyeler, ensure_ascii=False, separators=(",", ":"))
    return harita, None


def model_kanon_haritasi(urunler):
    """{id: kanonik JSON dizi metni} — urunun UYE OLDUGU YAYIMLANAN /marka/<m>/<model>/
    sayfalarinin kanonik ETIKETLERI. Doner: (harita, sebep). sebep None = turetildi.

    🔴 IKINCI KATLAMA TABLOSU YOK (marka_kanon ile birebir ayni ilke): deger SAYFA
    URETICISININ KENDI YUKLEMINDEN — marka_model_build.gruplandir()'in kurdugu kovalardan —
    okunur. Kova["urunler"] TAM eslesmeyle giren urunlerin YANI SIRA kusak/varyant
    katlamasiyla giren urunleri de tasir ("Fiesta ST" -> Fiesta, "T4"/"T5" -> Transporter);
    yani ucun TAM ESITLIKLE kacirdigi tam da bu kalemler kolona yazilir.

    🔴 YALNIZ YAYIMLANAN KOVA (yayimlanir_mi): yayimlanmayan kovanin etiketi mimarin
    KAPATTIGI bir sayfanin adidir (rozet disi cift, model-olmayan cift, esik alti). Kanonik
    deger diye yazilsaydi kapali sayfa uc tarafindan geri acilirdi. Urun KAYBOLMAZ: kusak
    katlamasi onu ANA kovaya zaten koyar (olculdu). Cip evreni de bu kumenin ALTINDADIR.

    🔴 SIRA ALFABETIK: marka_kanon'un aksine urunun kendi dizisinden gelen dogal bir sira
    YOK. Sirasiz birakilsaydi kova yineleme sirasi degistiginde metin degisir ve HER senkron
    sahte UPDATE uretirdi (olcek kapisi).

    🔴 FAIL-CLOSED YONU "ATLA", "BOSALT" DEGIL: tek kaynak okunamazsa BOS harita DONMEZ —
    sebep dondurulur ve cagiran senkronu ATLAR. Bos harita sema_plan'a girseydi TUM katalog
    '[]' olurdu: tek okuma hatasi katalog capinda sessiz kayip. Bayat deger, bos degerden iyi.
    """
    try:
        import marka_model_build as mmb                            # noqa: PLC0415
        with open(os.path.join(KOK, "index.html"), encoding="utf-8") as f:
            index_html = f.read()
        evren = mmb.MarkaEvreni(index_html)
        ek = mmb.cip_evreni_markalari(urunler, index_html)
        veri = mmb.gruplandir(urunler, evren, ek)
    except SystemExit as e:            # tek kaynak modulleri fail-closed sys.exit eder
        return {}, "SystemExit: %s" % (e.code,)
    except Exception as e:                                         # noqa: BLE001
        return {}, "%s: %s" % (type(e).__name__, e)
    if not evren.taninmis:
        return {}, "marka evreni BOS (index.html TANINMIS_MARKALAR okunamamis)"
    if not veri:
        return {}, "model kova evreni BOS (gruplandir hicbir marka dondurmedi)"
    toplam = {}
    for _marka, d in veri.items():
        for _canon, g in d["gruplar"].items():
            if not mmb.yayimlanir_mi(g):
                continue
            ad = g.get("display")
            if not ad:
                continue
            for p in g["urunler"]:
                uid = p.get("id") if isinstance(p, dict) else None
                if uid:
                    toplam.setdefault(uid, set()).add(ad)
    if not toplam:
        return {}, "yayimlanan model kovasi YOK (katlama/kuratorluk tek kaynagi bos okundu)"
    return ({uid: json.dumps(sorted(adlar), ensure_ascii=False, separators=(",", ":"))
             for uid, adlar in toplam.items()}, None)


def marka_alias_tersi(mmb, evren, ek_normlu):
    """{kanonik ad: [alias yazimi, ...]} — SAF, katalogdan BAGIMSIZ (birim testi burayi cagirir).

    🔴 IKINCI LISTE ACILMAZ: alias adlari index.html MARKA_ALIAS'tan (evren.marka_alias)
    gelir, kanonik karsilik ise `mmb.marka_adi_kanonu` — yani SORGU YOLUNUN KULLANDIGI
    YARGININ TA KENDISI — ile hesaplanir. Tabloya bakip degeri OKUMAK yerine yargiyi
    CALISTIRMAK sart: katlama kurali bir gun degisirse alias kolu kendiliginden izler.
    Kendine katlanan (k == alias) ya da taninmayan (k None) giris ATLANIR.
    Sira DETERMINISTIK (alfabetik) -> bayt-ayni kolon degeri, sahte UPDATE yok."""
    ters = {}
    for alias in sorted(getattr(evren, "marka_alias", None) or ()):
        k = mmb.marka_adi_kanonu(alias, evren, ek_normlu)
        if k and k != alias:
            ters.setdefault(k, []).append(alias)
    return ters


def marka_arama_haritasi(urunler):
    """{id: kanonik JSON dizi metni} — urunun MARKA SORGUSUYLA (`?q=<marka>`) eslesecegi
    marka adlari. Doner: (harita, sebep); marka_kanon_haritasi ile AYNI sozlesme.

    🔴 `model_kanon` ILE KARISTIRMA — AYRI EKSEN, AYRI HUKUM: model_kanon MODEL ekseninde
    ham `uyum[].model` ile BIRLESIM olarak okunur (kanon, hamin ust kumesi DEGIL). Bu kolon
    MARKA eksenindedir ve ham `marka` esitligini KAPSAR (olculdu: birlesim 0 kalem ekler),
    yani TEK BASINA okunur. Iki kolonun uctaki okuma kurali FARKLIDIR.

    🔴 KATLAMA/JETONLAMA GOVDESI BURADA YAZILMAZ. Deger DORT tek kaynaktan turer:
      1. `mmb.marka_uyelikleri`      -> UYELIK kolu   (sayfa/cip ile AYNI yuklem)
      2. `arama.baslik_marka_uyumlari` -> BASLIK kolu (baslikta TAM KELIME, uzun-once)
      3. `arama.marka_sorgusu_esler` -> GECIS YUKLEMININ TA KENDISI (suzgec)
      4. `marka_alias_tersi`         -> ALIAS kolu    (index.html MARKA_ALIAS + ayni yargi)
    Adaylar 1 ve 2'den toplanir, 3'ten GECIRILIR, sonra 4 ile GENISLETILIR. Yani kolon
    "birlesim" formulunu KOPYALAMAZ, uretim yuklemini CALISTIRIR: yuklem bir gun daralirsa
    (or. saf uyelige donulurse) kolon KENDILIGINDEN izler ([[ikiz-tanim-sessiz-ayrisma]]).

    🔴 "MARKA ADI MI" YARGISI DA TEK KAYNAKTAN: `mmb.marka_adi_kanonu` (index.html
    markaKatla portu + cip evreni). Baslik jetonlamasi VE alias kolu bu geri cagriyi
    kullanir; ikinci bir marka listesi ACILMAZ.

    🔴 ALIAS KOLU NEDEN VAR (5 Agu, MIMAR HUKMU): kolon "bu urun hangi marka SORGULARIYLA
    eslesir" degerini tasir. Site `?q=Vauxhall` sorgusunu `Opel`e KATLAR ve Opel'in TAM
    kumesini dondurur; kolon alias yazimini tasimasaydi uc o sorguyu HIC cozemez, musteri
    493 urunluk bir markayi canli aramada BULAMAZDI. Alternatif — uca alias tablosunu
    kopyalamak — IKIZ TANIM olurdu. Bu yuzden alias, KANONIGIN TASIYICI HER SATIRINA
    eklenir (yalniz `marka[]` alaninda 'Vauxhall' YAZAN satirlara DEGIL): site kumesi
    Opel'in TAMAMIDIR, alt kume yazmak yeni bir ayrisma acardi.
    🔴 `marka_kanon` BUNDAN ETKILENMEZ: alias YALNIZ bu kolona girer. Cip/sayfa evreni
    kanonik kalir, marka-invaryant-kapisi.py FILTRE ekseni bozulmaz.

    SIRA: UYELIK kolu (urunun `marka` dizisi sirasi) -> BASLIK kolunun ekledikleri (baslik
    sirasi) -> ALIAS kolu (alfabetik). Deterministik -> bayt-ayni deger, sahte UPDATE yok.

    FAIL-CLOSED YONU "ATLA", "BOSALT" DEGIL (marka_kanon ile ayni gerekce)."""
    mmb, evren, ek, sebep = marka_kaynaklari(urunler)
    if sebep:
        return {}, sebep
    ek_normlu = mmb.ek_marka_normlu(ek)
    # BELLEK: ayni jeton katalog boyunca on binlerce kez sorulur (18.533 urun x ~3 pencere).
    _bellek = {}

    def kanon(dizge):
        if dizge not in _bellek:
            _bellek[dizge] = mmb.marka_adi_kanonu(dizge, evren, ek_normlu)
        return _bellek[dizge]

    alias_ters = marka_alias_tersi(mmb, evren, ek_normlu)
    harita = {}
    for u in urunler:
        if not isinstance(u, dict):
            continue
        uid = u.get("id")
        if not uid:
            continue
        uyeler = mmb.marka_uyelikleri(u.get("marka") or [], evren, ek)
        baslik_uyum = arama.baslik_marka_uyumlari(u.get("baslik"), kanon)
        adaylar = list(uyeler) + [m for m in baslik_uyum if m not in uyeler]
        # 🔴 SUZGEC = URETIM YUKLEMI. `set(uyeler) | set(baslik_uyum)` yazmak AYNI sonucu
        # verirdi ama YUKLEMIN KOPYASI olurdu; boyle yazildiginda kolon yuklemi TASIR.
        deger = [m for m in adaylar
                 if arama.marka_sorgusu_esler(m, uyeler, baslik_uyum)]
        # ALIAS KOLU: kanonik ad kolona girdiyse onun alias yazimlari da girer (bkz. docstring).
        for m in list(deger):
            for a in alias_ters.get(m, ()):
                if a not in deger:
                    deger.append(a)
        if deger:
            # Eslesmesi olmayan urun haritaya GIRMEZ -> hedef '[]' = D1 varsayilani ->
            # UPDATE URETILMEZ (olcek kapisi; marka_kanon/konfigur deseni).
            harita[uid] = json.dumps(deger, ensure_ascii=False, separators=(",", ":"))
    return harita, None


def sema_senkron_sql(kolon, uid, deger):
    """Tek urun icin SADECE verilen METIN SEMA kolonunu gunceller (content'e/hs'e DOKUNMAZ ->
    hash ayni, FTS tetigi (WHEN old.hs<>new.hs) CALISMAZ, ek FTS satiri yazmaz).
    `kolon` SABIT bir tanimlayicidir (cagiran kod verir, kullanici girdisi DEGIL)."""
    return "UPDATE urunler SET %s=%s WHERE id=%s;" % (kolon, q(deger), q(uid))


def seq_hedefleri(urunler):
    """Kanonik katalog sirasini genis aralikli TAM SAYI seq haritasina cevir."""
    idler, gorulen = [], set()
    for u in urunler:
        uid = u.get("id") if isinstance(u, dict) else None
        if uid and uid not in gorulen:
            gorulen.add(uid)
            idler.append(uid)
    toplam = len(idler)
    return {uid: (toplam - i) * SEQ_ADIM for i, uid in enumerate(idler)}


def seq_sira_hali(urunler, mevcut_seq):
    """Doner: (kesirli id'ler, kanonik pozisyondan sapan id'ler, ornekler)."""
    beklenen = [u.get("id") for u in urunler if isinstance(u, dict) and u.get("id")]
    beklenen = list(dict.fromkeys(beklenen))
    def sira_anahtari(uid):
        try:
            return (0, -float(mevcut_seq[uid]), uid)
        except (TypeError, ValueError):
            return (1, 0, uid)
    canli = sorted(mevcut_seq, key=sira_anahtari)
    kesirli = [uid for uid, deger in mevcut_seq.items()
                if isinstance(deger, bool) or not isinstance(deger, int)]
    # D1'de eksik bir BAS blok, geri kalan her dogru urunun indeksini kaydirir. Pozisyonu
    # ham indeksle kiyaslamak o durumda 92 eksigi 23.795 sapma diye sisirir. Once ortak
    # kumenin goreli sirasini kiyasla; eksikleri ayrica sapma say.
    beklenen_kume = set(beklenen)
    eksik = [uid for uid in beklenen if uid not in mevcut_seq]
    beklenen_ortak = [uid for uid in beklenen if uid in mevcut_seq]
    canli_ortak = [uid for uid in canli if uid in beklenen_kume]
    ters = [uid for i, uid in enumerate(beklenen_ortak)
            if i >= len(canli_ortak) or canli_ortak[i] != uid]
    sapma = eksik + [uid for uid in ters if uid not in set(eksik)]
    ornek = []
    for uid in sapma[:10]:
        i = beklenen.index(uid)
        ornek.append((uid, mevcut_seq.get(uid), i + 1,
                      canli[i] if i < len(canli) else None))
    return kesirli, sapma, ornek


def seq_normalize_plan(urunler, mevcut):
    """SAF plan (canli D1'e DOKUNMAZ -> kabul testi burayi cagirir).
    Doner: (ifadeler, hata). `hata` None degilse `ifadeler` None'dir ve cagiran fail-loud durur.

    🔴 ON-KOSUL EKSENI (13 Agu 2026, DAIRESEL KILIT onarimi — GEVSEME DEGIL SIVRILME).
    Eski sart "D1 id kumesi == kanonik katalog id kumesi" idi; bu sart EKSIK (katalogda var,
    D1'de YOK) halinde de duruyordu ve kilit dairesel oluyordu: mid-array yeni id'nin
    INSERT'i `diff_plan`'da tam sayi araligi bulamayip `--seq-normalize` istiyor, normalize
    ise "once katalog senkronunu duzelt" deyip o INSERT'i bekliyordu. Kimse ilerlemiyordu
    (olculdu: 136 urun D1'de YOK -> site gosteriyor, Ege ONEREMIYOR = sessiz satis kaybi).
    Eksen ARTIK FAZLA uzerinde:
      - FAZLA>0 (D1'de VAR, kanonik katalogda YOK) -> AYNEN fail-loud DUR. Bayat-yazici /
        silme korumasi GEVSEMEZ: tanimadigimiz satirin seq'ini yeniden yazmak, eszamanli
        baska bir yazarin canli isini ezmek demektir.
      - FAZLA=0 ve EKSIK>0 -> KOSAR, ama UPDATE'i YALNIZ D1'de FIILEN MEVCUT id'ler icin
        uretir. Eksik id icin UPDATE URETILMEZ; bu arac hicbir kosulda satir EKLEMEZ/SILMEZ.
    NEDEN BU YETIYOR: `seq_hedefleri` hedefi ZATEN SEYREK uretir ((toplam-i) * SEQ_ADIM) ->
    normalize bir kez kosabildiginde komsular arasi bosluklar acilir ve `diff_plan`'in
    sandvici KENDILIGINDEN cozulur. `diff_plan` DEGISMEZ (kesirli seq yasagi + fail-loud durur).
    """
    hedef = seq_hedefleri(urunler)
    fazla = [uid for uid in mevcut if uid not in hedef]
    if fazla:
        return None, ("!! SEQ NORMALIZASYONU DURDU: D1'de kanonik katalogda OLMAYAN %d id VAR "
                      "(ornek: %s). Satir ekleme/silme YASAK; bu satirlarin seq'i yeniden "
                      "yazilmaz. Once katalog senkronunu/karantinayi duzelt."
                      % (len(fazla), ", ".join(sorted(fazla)[:5])))
    ifadeler = ["UPDATE urunler SET seq=%d WHERE id=%s;" % (hedef[uid], q(uid))
                for uid in hedef if uid in mevcut and mevcut[uid] != hedef[uid]]
    return ifadeler, None


def seq_geri_alma_gerek(urunler, hedef, son, once, sonra):
    """SAF karar (D1'e DOKUNMAZ): normalize sonrasi geri-alma kolu tetiklensin mi?
    Doner: (geri_al, fark, ortak_sapma).

    🔴 ORTAK KUME EKSENI: yargi YALNIZ "D1'de VAR + katalogda VAR" kesisiminde verilir.
    - satir sayisi degistiyse (sonra != once) -> GERI AL (eszamanli yazar araya girdi).
    - ortak kumede deger farki ya da GORELI SIRA sapmasi varsa -> GERI AL.
    - D1'de EKSIK olan id'lerin varligi TEK BASINA geri alma sebebi DEGILDIR; aksi halde
      seq_normalize_plan'in FAZLA eksenine cekilmesi anlamsiz olurdu (normalize kosar,
      dogrulama onu her seferinde geri alirdi = ayni dairesel kilit, bir adim sonra).
    """
    fark = [uid for uid in hedef if uid in son and son.get(uid) != hedef[uid]]
    _kesirli, sapma, _ = seq_sira_hali(urunler, son)
    ortak_sapma = [uid for uid in sapma if uid in son]
    return (sonra != once or bool(fark) or bool(ortak_sapma)), fark, ortak_sapma


def seq_normalize(urunler):
    """Canli D1'de YALNIZ seq kolonunu kanonik siradan yeniden yazar ve dogrular."""
    yerel_id = len(seq_hedefleri(urunler))
    r = sorgu("SELECT id, seq FROM urunler")
    satirlar = (r[0].get("results") or []) if r else []
    once = len(satirlar)
    mevcut = {s["id"]: s.get("seq") for s in satirlar}
    kesirli, sapma, ornek = seq_sira_hali(urunler, mevcut)
    print("KESIRLI_SEQ_ONCE=%d" % len(kesirli))
    print("SAPAN_SEQ_ONCE=%d" % len(sapma))
    print("ORNEK_10=" + json.dumps(ornek, ensure_ascii=False, separators=(",", ":")))
    print("D1_SATIR_ONCE=%d" % once)
    print("YEREL_ID=%d" % yerel_id)
    hedef = seq_hedefleri(urunler)
    print("EKSIK_D1=%d" % len([uid for uid in hedef if uid not in mevcut]))
    print("FAZLA_D1=%d" % len([uid for uid in mevcut if uid not in hedef]))
    ifadeler, hata = seq_normalize_plan(urunler, mevcut)
    if hata:
        sys.exit(hata)
    print("SEQ_UPDATE=%d" % len(ifadeler))
    for i in range(0, len(ifadeler), PARCA):
        if _dagitik_kilit_token:
            dagitik_kilit_yenile(_dagitik_kilit_token)
        yaz, _ = dosya_calistir("\n".join(ifadeler[i:i + PARCA]))
        print("  seq parca %d/%d — yazilan satir: %d"
              % (i // PARCA + 1, (len(ifadeler) + PARCA - 1) // PARCA, yaz))
    r2 = sorgu("SELECT id, seq FROM urunler")
    son_satirlar = (r2[0].get("results") or []) if r2 else []
    sonra = len(son_satirlar)
    son = {s["id"]: s.get("seq") for s in son_satirlar}
    son_kesirli, son_sapma, _ = seq_sira_hali(urunler, son)
    print("D1_SATIR_SONRA=%d" % sonra)
    print("SEQ_TAM_SAYI_SONRA=%s" % ("EVET" if not son_kesirli else "HAYIR"))
    print("SAPAN_SEQ_SONRA=%d (eksik dahil)" % len(son_sapma))
    geri_al, fark, ortak_sapma = seq_geri_alma_gerek(urunler, hedef, son, once, sonra)
    if geri_al:
        # GERI ALMA da yalniz seq kolonuna dokunur. Eszamanli baska bir yazar satir
        # ekledi/sildiyse o satiri uydurmayiz; bu arac kendi seq yazisini geri cevirir.
        geri = ["UPDATE urunler SET seq=%s WHERE id=%s;" % (str(mevcut[uid]), q(uid))
                for uid in mevcut]
        for i in range(0, len(geri), PARCA):
            if _dagitik_kilit_token:
                dagitik_kilit_yenile(_dagitik_kilit_token)
            dosya_calistir("\n".join(geri[i:i + PARCA]))
        # HUKMU URETEN EKSENLERI BAS (ozet != hukum olmasin): sira farki ORTAK kumede olculur.
        sys.exit("!! SEQ NORMALIZASYONU GERI ALINDI: satir %d->%d · deger farki=%d · "
                 "ortak kumede sira farki=%d. DUR." % (once, sonra, len(fark), len(ortak_sapma)))
    print("SEQ NORMALIZASYONU DOGRULANDI: %d satir, yalniz seq, ortak kumede kanonik sira ✅"
          % sonra)


def sema_plan(kolon, urunler, hedefler, mevcut, izleme=None, varsayilan=""):
    """SAF plan (canli D1'e DOKUNMAZ -> birim testi burayi cagirir). Doner: hedefli UPDATE'ler.
    - hedefler = {id: kanonik JSON}  urunler.json'dan turetilen ISTENEN deger
    - mevcut   = {id: metin}         D1'deki mevcut deger (yeni urun icin yok -> varsayilan)
    - varsayilan                     KOLONUN D1 DEFAULT'u. konfigur icin '' , marka_kanon
                                     icin '[]'. 🔴 SABIT '' VARSAYMAK OLCEK KAPISINI KIRARDI:
                                     JSON-dizi kolonlarda hedefsiz urunun hedefi '[]'dir ve
                                     D1'deki deger de '[]'; '' ile karsilastirilsaydi HER
                                     senkron 15.000+ gereksiz UPDATE uretirdi.

    KURAL: her urun icin HEDEF = hedefler.get(id, varsayilan); hedef D1'dekinden FARKLIYSA 1 UPDATE.
    - Semali urun: kanonik JSON yazilir.
    - Semasiz urun (~15.000): hedef '' = D1'deki varsayilan -> UPDATE URETILMEZ. (Bu sart
      olmasa her senkron 15.000 gereksiz yazma uretirdi — olcek kapisi burasi.)
    - Semasi KALDIRILAN / BOZULAN urun: hedef '' , D1'de dolu -> TEMIZLEYEN 1 UPDATE.
      taban_fiyat plani bu dalda "dokunma" der (stale birakir); sema'da stale deger =
      YANLIS FIYAT oldugu icin bilerek TEMIZLENIR (Worker fail-closed 400 -> WhatsApp).
    - Yeni urunde mevcut '' doner -> INSERT'ten SONRA (main ifade sirasi) UPDATE eder."""
    out = []
    gorulen = set()
    for u in urunler:
        if not isinstance(u, dict):
            continue
        uid = u.get("id")
        if not uid or uid in gorulen:
            continue
        gorulen.add(uid)
        hedef = hedefler.get(uid, varsayilan)
        if hedef != (mevcut.get(uid, varsayilan) or varsayilan):
            sql = sema_senkron_sql(kolon, uid, hedef)
            out.append(sql)
            izle(izleme, uid, sql, {kolon: hedef})
    return out


def konfigur_senkron_sql(uid, konfigur):
    """konfigur kolonu icin sema_senkron_sql (ince sarmalayici — cagri yerleri okunur kalsin)."""
    return sema_senkron_sql("konfigur", uid, konfigur)


def konfigur_plan(urunler, konfigurlar, mevcut_konfigur, izleme=None):
    """konfigur kolonu icin sema_plan (ince sarmalayici). Kurallar sema_plan docstring'inde."""
    return sema_plan("konfigur", urunler, konfigurlar, mevcut_konfigur, izleme)


def marka_kanon_plan(urunler, kanonlar, mevcut_kanon, izleme=None):
    """marka_kanon kolonu icin sema_plan (ince sarmalayici). VARSAYILAN '[]' — kolonun D1
    DEFAULT'u odur; uyesiz urun icin UPDATE URETILMEZ (olcek kapisi)."""
    return sema_plan("marka_kanon", urunler, kanonlar, mevcut_kanon, izleme,
                     varsayilan="[]")


def model_kanon_plan(urunler, kanonlar, mevcut_kanon, izleme=None):
    """model_kanon kolonu icin sema_plan (ince sarmalayici). VARSAYILAN '[]' — kolonun D1
    DEFAULT'u odur; hicbir yayimlanan model kovasina uye olmayan urun icin UPDATE URETILMEZ
    (olcek kapisi: katalogun ~%52'si model kovasi disinda)."""
    return sema_plan("model_kanon", urunler, kanonlar, mevcut_kanon, izleme,
                     varsayilan="[]")


def marka_arama_plan(urunler, aramalar, mevcut_arama, izleme=None):
    """marka_arama kolonu icin sema_plan (ince sarmalayici). VARSAYILAN '[]' — kolonun D1
    DEFAULT'u odur; eslesmesi olmayan urun icin UPDATE URETILMEZ (olcek kapisi)."""
    return sema_plan("marka_arama", urunler, aramalar, mevcut_arama, izleme,
                     varsayilan="[]")


def _seq_fail_loud(uid, alt, ust, k, urunler, mevcut_seq):
    """Ardisik ekleme tukendiginde normalize planina gore mesaj sec.

    - Normalize gercekten bir sey duzeltecekse mevcut oneri korunur.
    - Normalize plani bossa (NO-OP olacaksa) kullaniciyi sonsuz donguye sokmamak
      icin yeni mesaj basilir: bu bir ARDISIK EKLEME tukenmesidir.
    """
    ifadeler, hata = seq_normalize_plan(urunler, mevcut_seq)
    if hata or ifadeler:
        sys.exit("!! SEQ TAM SAYI ARALIGI TUKENDI: %s (alt=%s ust=%s k=%s). "
                 "Kesirli seq yazilmaz; once python3 tools/d1-sync.py "
                 "--seq-normalize kos." % (uid, alt, ust, k))
    sys.exit("!! SEQ TAM SAYI ARALIGI TUKENDI: %s (alt=%s ust=%s k=%s). "
             "bosluk zaten kanonik; bu bir ARDISIK EKLEME tukenmesidir" % (uid, alt, ust, k))


def diff_plan(urunler, mevcut, baskilar, baski_yetki, mseq, mevcut_seq=None, izleme=None):
    """SAF diff (canli D1'e DOKUNMAZ -> birim testi burayi cagirir).
    mevcut = {id: (hash, baski)}. mevcut_seq = {id: seq} (OPSIYONEL; verilmezse legacy
    davranis birebir korunur -> eski birim testleri IMZA DEGISMEDEN gecer).
    Doner: (yeni, degisen, baski_guncelle, silinen, gorulen).
    - yeni/degisen: content upsert SQL'leri (baski INSERT VALUES'ta, CONFLICT'te DEGIL).
    - baski_guncelle: SADECE baski FIILEN degistiginde 1 UPDATE (yalniz baski_yetki=EVET).

    🔴 SEQ SANDVIC ONARIMI (30 Tem, olculdu — parite-test.js + o gunku Ege paritesi SIRA farki,
    26/1199 + 13/845 sorgu, anka-kusu-serit-dekoratif-figur / yarasa-serit-dekoratif-figur):
    Eski kod "yeni" (D1'de id'si bulunamayan) urunun dizide HER ZAMAN BASTA (gercekten en
    yeni) oldugunu VARSAYIYORDU -> sonraki=mseq+1 (katalogun TEPESI) verirdi. Bu varsayim
    NORMAL akista (yeni urun hep dizinin BASINA eklenir) dogrudur, ama bir urunun id'si
    AYNI dizi pozisyonunda DEGISTIRILDIGINDE (Okan'in "X = Y yeniden markalandi" gibi
    rename commit'leri: ayni urun, yeni id/baslik/gorsel) kirilir — eski id SILINIR, yeni
    id BRAND-NEW sanilir ve dizideki GERCEK (mid-array) konumu yok sayilarak katalogun
    TEPESINE atanir. KANIT (canli D1, olculdu): anka-kusu-serit-dekoratif-figur (dizi
    indeks 582, hemen ONCESI yarasa-serit-dekoratif-figur indeks 581) seq=14853 aldi —
    yarasa'nin seq'i olan 14852'den BUYUK -> ORDER BY seq DESC yarasa'yi anka-kusu'nun
    ONUNE koymasi gerekirken TERSINE cevirdi.
    COZUM: mevcut_seq verilmisse, her "yeni" id icin dizide ondan ONCE (HEAD tarafinda)
    duran, D1'de HALA BILINEN (mevcut_seq'te olan) bir komsu var mi diye PASS A ile
    bakilir. Yoksa (gercekten tepede) tepe kolu (K434: sonraki=mseq+SEQ_ADIM, ...) kosar.
    Varsa, bu "yeni" id GERCEKTE mid-array'dir -> iki komsu arasindaki TAM SAYI orta
    nokta kullanilir. Tam sayi araligi kalmadiysa kesir uretmek YASAKTIR; arac fail-loud
    durur ve `--seq-normalize` ister.

    🔴 KUYRUK BLOGU (13 Agu, H5): dizinin SONUNA dayanan "yeni" id blogu ALT komsusuz
    oldugu icin mid-array kolundan AYRI ele alinir — PASS A blok uzunlugunu (k) ve her
    uyenin sondan sirasini (i) cikarir, kol `adim = yuksek // (k + 1)` ile bloga ORANLI
    yer ayirir (`atanan = i * adim`). `adim < 1` ise yer gercekten yoktur -> fail-loud."""
    mevcut_seq = mevcut_seq or {}
    yeni, degisen, baski_guncelle = [], [], []
    gorulen = set()
    sonraki = mseq

    # PASS A (dizi BASI -> SONU, tek gecis, mevcut_seq bossa NO-OP): her "olasi yeni" id
    # icin en yakin HEAD-tarafi (dizide ONCESINDE duran) D1'de HALA BILINEN komsunun seq'i.
    # None = bu id ile dizinin BASI arasinda D1'de bilinen hicbir komsu yok -> GERCEKTEN
    # tepede -> asagida legacy/sinirsiz havuz (sonraki) GECERLI kalir.
    ust_sinir = {}
    # MID-ARRAY + KUYRUK BLOGU (K153): ardisik "yeni" id'leri blok olarak ele al;
    # her bloga oranli adim tuketir, ikili bolmenin ustel tuketimini engeller.
    mid_blok = {}               # {uid: (i, k, grup_id)} — mid-array ardisik yeni id blogu
    kuyruk_blok = {}            # {uid: (i, k)} — dizinin SONUNA dayanan yeni id blogu
    if mevcut_seq:
        son_bilinen = None
        gorulen_a = set()
        bloklar = []            # [(ust_deger, [uid, ...]), ...] — bilinen komsu KIRAR
        mevcut_blok = []
        for u in urunler:
            uid = u.get("id")
            if not uid or uid in gorulen_a:
                continue
            gorulen_a.add(uid)
            if uid in mevcut_seq:
                if mevcut_blok:
                    bloklar.append((son_bilinen, mevcut_blok))
                    mevcut_blok = []
                son_bilinen = mevcut_seq[uid]
            else:
                ust_sinir[uid] = son_bilinen
                mevcut_blok.append(uid)
        son_blok_kuyruk = bool(mevcut_blok)
        if mevcut_blok:
            bloklar.append((son_bilinen, mevcut_blok))
        # Son blok gercek kuyruk YALNIZCA dizinin sonuna dayaniyorsa; aksi halde
        # (dizinin sonu bilinen id ile bittiyse) tum bloklar mid-array'dir.
        for grup_id, (ust_deger, uyeler) in enumerate(bloklar):
            k = len(uyeler)
            if grup_id == len(bloklar) - 1 and son_blok_kuyruk:
                hedef_blok = kuyruk_blok
            else:
                hedef_blok = mid_blok
            for sira, uid in enumerate(uyeler):
                # sira=0 dizide en BASTA, sira=k-1 dizide en SONDA.
                # ters geciste en SONDAKI (sira=k-1) ilk islenir -> i=1.
                i = k - sira
                if hedef_blok is mid_blok:
                    hedef_blok[uid] = (i, k, grup_id)
                else:
                    hedef_blok[uid] = (i, k)

    # ANA GECIS — TERS: dizinin BASI en yeni -> en yuksek seq alsin (eski davranisla
    # AYNI sira/anlam). `taban` = su ana dek (TAIL'den buraya) gezilen en yakin BILINEN
    # (D1'de mevcut) komsunun seq'i — mid-array "yeni" id'ler icin ALT sinir.
    taban = 0.0
    aktif_mid_grup = None       # (grup_id, alt) — islenen mid-blokun sabit alt siniri
    for u in reversed(urunler):
        uid = u.get("id")
        if not uid or uid in gorulen:
            continue
        gorulen.add(uid)
        h = arama.urun_hash(u)          # baski'SIZ — yerel ve CI AYNI degeri uretir
        kayit = mevcut.get(uid)         # (hash, baski) veya None
        eski_h = kayit[0] if kayit else None
        eski_baski = kayit[1] if kayit else ""
        baski = baskilar.get(uid, "")
        if eski_h is None:
            ust = ust_sinir.get(uid)
            if ust is None:
                # Gercekten tepede (D1'de bilinen hicbir HEAD-tarafi komsu yok) -> katalogun
                # ustune bas, ama SEYREK: sonraki = mseq + SEQ_ADIM, +2*SEQ_ADIM, ...
                # 🔴 K434 (4 Eki gecesi, olculdu): eski kol `sonraki += 1` idi -> tepe
                # partileri ARDISIK tam sayi aliyordu (canli D1 5 Eki: tepe 50 urun
                # 39152000001..050, aralarinda bosluk 1). Dosya sirasi != D1 yazim sirasi
                # oldugunda (eszamanli >=3 parti: ustteki parti ONCE senkronlanir) alttaki
                # parti iki ardisik komsu arasinda mid-array'e duser -> `SEQ TAM SAYI
                # ARALIGI TUKENDI` -> push ~40 dk kilitlendi. Kilit-ici `--seq-normalize`
                # SECILMEDI: her olayda tum katalogu (~39K satir = gunluk 100K D1 yazma
                # kotasinin ~%39'u, PARCA=400 ile ~99 wrangler cagrisi) push kancasi ICINDE
                # yeniden yazardi. Seyrek tepe 0 ek yazim ister, kilit duzlemine dokunmaz;
                # tepe tukenmesi normalize'in urettigi bosluk (SEQ_ADIM) kadar genistir.
                # Tavan: JS guvenli tam sayi 2**53 ~ 9e15 -> ~9e9 tepe eklemesi (pratikte sinirsiz).
                sonraki += SEQ_ADIM
                atanan = sonraki
            else:
                # MID-ARRAY yeni id (rename / araya sikisma): yalniz TAM SAYI.
                alt = int(taban)
                yuksek = int(ust)
                blok = kuyruk_blok.get(uid)
                mid = mid_blok.get(uid)
                if blok is not None:
                    # KUYRUK BLOGU (H5, 13 Agu — olculdu): katalogun en SONUNA ekleme; alt
                    # komsu YOKTUR. Eski kod bosluktan yalniz 1 tam sayi alirdi
                    # (`atanan = yuksek - 1`) -> ayni kuyrukta IKINCI yeni id `yuksek - alt
                    # <= 1` gorup DURURDU; ariza yogunluga degil blok UZUNLUGUNA bagliydi
                    # (ust=45.000.000 ile de duruyordu). Cozum: blok tek tam sayi degil,
                    # bloga ORANLI adim tuketir — (0, yuksek) araligi k+1 esit dilime
                    # bolunur, sondaki kayit (i=1) en KUCUK dilimi alir. Boylece atamalar
                    # TAM SAYI, birbirinden farkli, monoton ve hepsi 0 < atanan < yuksek;
                    # aralarinda bir sonraki senkronun mid-array'ine yer de KALIR.
                    blok_i, blok_k = blok
                    adim = yuksek // (blok_k + 1)
                    if adim < 1:
                        _seq_fail_loud(uid, taban, ust, blok_k, urunler, mevcut_seq)
                    atanan = blok_i * adim
                elif mid is not None:
                    # MID-ARRAY BLOGU (K153): ayni bosluga dusen ardisik yeni id'ler
                    # bloga ORANLI yer tuketir. ALT sinir blogun ILK islenen uyesinde
                    # SABITLENIR ve blok boyunca degismez; aksi halde ikili bolmeye geri
                    # donulur ve ~20 ardisik eklemede bosluk tukenir.
                    blok_i, blok_k, grup_id = mid
                    if blok_i == 1:
                        mid_alt = int(taban)
                        aktif_mid_grup = (grup_id, mid_alt)
                    else:
                        if aktif_mid_grup is None or aktif_mid_grup[0] != grup_id:
                            sys.exit("!! SEQ mid_blok tutarsizligi: %s" % uid)
                        mid_alt = aktif_mid_grup[1]
                    adim = (yuksek - mid_alt) // (blok_k + 1)
                    if adim < 1:
                        _seq_fail_loud(uid, mid_alt, yuksek, blok_k, urunler, mevcut_seq)
                    atanan = mid_alt + blok_i * adim
                    if blok_i == blok_k:
                        aktif_mid_grup = None
                elif yuksek - alt <= 1:
                    _seq_fail_loud(uid, taban, ust, 1, urunler, mevcut_seq)
                else:
                    atanan = alt + (yuksek - alt) // 2
            taban = atanan
            sql = satir_sql(u, atanan, arama.haystack(u), h, baski)  # INSERT baski'yi da yazar
            yeni.append(sql)
            _IZ["atanan_seq"][uid] = atanan                           # K434 izi
            # YENI satir: INSERT VALUES baski'yi DA yazar -> beklentiye baski GIRER.
            izle(izleme, uid, sql, {"hash": h, "baslik": u.get("baslik") or "",
                                    "kategori": u.get("kategori") or "", "baski": baski,
                                    "tur": arama.tur_kanonik(u),
                                    "stokta": arama.stokta_kanonik(u)})
        else:
            if eski_h != h:
                sql = satir_sql(u, 0, arama.haystack(u), h, baski)  # seq ON CONFLICT'te korunur
                degisen.append(sql)
                # DEGISEN satir: ON CONFLICT yolu KOLONLAR'i gunceller, baski BILEREK DISARIDA
                # (bkz. KOLONLAR yorumu) -> beklentiye baski GIRMEZ, yoksa CI'da her degisen
                # urun sahte "baski uyusmazligi" verirdi (YANLIS-POZITIF = herkesin push'u kirilir).
                izle(izleme, uid, sql, {"hash": h, "baslik": u.get("baslik") or "",
                                        "kategori": u.get("kategori") or "",
                                        # tur/stokta KOLONLAR'da -> ON CONFLICT yolu da yazar
                                        # (baski'nin aksine; bkz. KOLONLAR yorumu).
                                        "tur": arama.tur_kanonik(u),
                                        "stokta": arama.stokta_kanonik(u)})
            # ICERIK degismis de degismemis de olsa: bu id D1'de zaten VAR, seq'i korunuyor
            # -> bir SONRAKI (daha HEAD tarafindaki) mid-array yeni id icin dogru ALT sinir.
            if uid in mevcut_seq:
                taban = mevcut_seq[uid]
        # baski senkronu: YALNIZ yetki varsa (CI atlar -> baski'yi silmez/ezmez),
        # MEVCUT satir icin (yeni urun baski'yi INSERT'te aldi), ve FIILEN degistiyse.
        if baski_yetki and eski_h is not None and baski != eski_baski:
            sql = baski_senkron_sql(uid, baski)
            baski_guncelle.append(sql)
            izle(izleme, uid, sql, {"baski": baski})
    silinen = [i for i in mevcut if i not in gorulen]
    return yeni, degisen, baski_guncelle, silinen, gorulen


# ══════════════════════════════════════════════════════════════════════════════
# GOC INDEKSLERI — ALTER'lardan SONRA kosan DDL'ler + hallerinin TEK KAYNAGI
# ══════════════════════════════════════════════════════════════════════════════
# Indeksler ALTER'lardan SONRA kosmak ZORUNDA (yoksa "no such column: yayinda"; olculdu
# 31 Tem canli D1'de: d1-sema.sql icine konunca --sema TAMAMEN dustu, cunku o dosya kolon
# gocunden ONCE uygulanir ve tablo zaten var oldugu icin CREATE TABLE IF NOT EXISTS
# atlanir). IF NOT EXISTS -> idempotent.
#
# 🔴 NEDEN KAYIT DEFTERI (sadece SQL listesi DEGIL) — TEK-YONLU KAPI PENCERESI:
# Bir goc "ALTER'lar + kismi UNIQUE indeks" seklindeyse, ALTER'lar GECIP indeks DUSERSE
# kolonlar VAR olur ama benzersizlik korumasi YOKTUR. Yazma tarafi genelde yalniz KOLON
# yoklugunu yakalar -> INSERT'ler gecer, yaris KORUMASIZ kalir. O pencerede tek bir ikiz
# satir olusursa `CREATE UNIQUE INDEX` BIR DAHA ASLA kurulamaz: `--sema` o noktadan sonra
# HER kosumda duser ve geri donus 3 adimli ELLE temizlik ister (kismi indeks dururken
# `DROP COLUMN` engellidir -> once DROP INDEX). Yani "sessiz basari" burada onarilabilir
# bir hata degil, KAPIYI KILITLEYEN bir hatadir.
# Bu yuzden her indeks BEYAN EDILIR (ad + gerekli kolonlar + benzersizlik + ikiz sorgusu)
# ve `--sema` kurulum IDDIASINI geri-okumayla KANITA cevirir; `--durum` "kolon VAR ama
# indeks YOK" halini AYRI ve GORUNUR bir hal olarak raporlar (eskiden YESIL goruyordu).
#
# gerekli: indeksin ihtiyac duydugu KOLONLAR. Hepsi yoksa indeks "UYGULANMAZ"dir (o goc
#   bu tabloya henuz gelmedi) — kirmizi DEGIL. BIR KISMI varsa "KOLON-YARIM" = KIRMIZI
#   (ALTER'lar yarida kalmis).
GOC_INDEKS = [
    {"ad": "urunler_yayin", "tablo": "urunler", "yayin": True,
     "gerekli": ("yayinda", "seq"), "benzersiz": False,
     "sql": "CREATE INDEX IF NOT EXISTS urunler_yayin     ON urunler(yayinda, seq DESC);"},
    {"ad": "urunler_yayin_kat", "tablo": "urunler", "yayin": True,
     "gerekli": ("yayinda", "kategori", "seq"), "benzersiz": False,
     "sql": "CREATE INDEX IF NOT EXISTS urunler_yayin_kat ON urunler(yayinda, kategori, seq DESC);"},
    # SIPARIS KANALI — site DISI uclarin (or. WhatsApp siparis ucu) dis referansi.
    # KISMI benzersizlik: dis_no BOS olan satirlar (site siparisleri) indekse GIRMEZ, yoksa
    # tum eski satirlar tek bir ('site','') anahtarinda cakisirdi.
    # ✅ KOLONLAR ARTIK BU DOSYADA (1 Agu 2026, siparis ucu dali birlestirildi):
    # GOC_KOLON_SIPARIS icinde kanal + dis_no var. Kayit onlardan ONCE yazilmisti; artik
    # ayni kosumda kolonlar ALTER ile gelir ve indeks HEMEN kurulup DOGRULANIR. Goc
    # kosmamis bir veritabaninda hal yine "UYGULANMAZ"dir (gurultu YOK).
    # 🔴 INDEKS ADI `siparisler_kanal_dis_no` — dal `siparisler_dis_no` diyordu; kayit
    # defterindeki ad KAZANDI (hal makinesi indeksi ADIYLA arar, iki ad ayrisirsa hal
    # sonsuza dek "INDEKS-YOK" kalirdi). d1-sema.sql da bu ada hizalandi.
    {"ad": "siparisler_kanal_dis_no", "tablo": "siparisler", "yayin": False,
     "gerekli": ("kanal", "dis_no"), "benzersiz": True,
     "sql": "CREATE UNIQUE INDEX IF NOT EXISTS siparisler_kanal_dis_no "
            "ON siparisler(kanal, dis_no) WHERE dis_no <> '';",
     # IKIZ SORGUSU — indeksi ENGELLEYEN satirlari SAYAR. 🔴 SILMEZ/TEMIZLEMEZ: veri silme
     # mimar/Okan karari; arac yalniz KAC TANE oldugunu ve elle temizlik gerektigini soyler.
     "ikiz_sql": "SELECT kanal, dis_no, COUNT(*) AS n FROM siparisler WHERE dis_no <> '' "
                 "GROUP BY kanal, dis_no HAVING COUNT(*) > 1"},
    # REKLAM ATIF HALKASI (K99, 25 Agu 2026) — `reklam_ref_gclid` tablosu kanonik semaya
    # ALINDI (tools/d1-sema.sql). Indeksi buraya yazilir, oraya DEGIL: bu dosya kolon
    # gocunden ONCE kosar ve indeks DDL'ini oraya koymak 1 Agu'da `siparisler`de olculmus
    # bir tikanma sinifidir (yukaridaki gerekce). Kayit defterinde durunca hali AYRICA
    # `--durum` SEMA ekseninde CANLI olculur — defterde olmayan indeks olculemez ve
    # sessizce kaybolabilir; tablo zaten tam da bu yuzden (defter disi oldugu icin)
    # aylarca hicbir kapinin gormedigi bir yerde durmustu.
    # 🔴 CANLI HAL: tablo ve indeks canliya 30 Tem'de ELLE uygulanmisti (artik silinen
    # tools/d1-reklam-ref-gclid.sql) -> beklenen hal KURULU. Indeks canlida yoksa hal
    # INDEKS-YOK der ve `--sema` onu kurar; kolonlar zaten VAR oldugu icin "no such column"
    # tikanma yolu bu kayitta YOKTUR (goc kolonu kullanmaz).
    {"ad": "idx_reklam_ref_gclid_created", "tablo": "reklam_ref_gclid", "yayin": False,
     "gerekli": ("ref", "created_at"), "benzersiz": False,
     "sql": "CREATE INDEX IF NOT EXISTS idx_reklam_ref_gclid_created "
            "ON reklam_ref_gclid(created_at);"},
    # REKLAM OCI YUKLEME KUYRUGU (21 Eyl 2026) — `reklam_oci_kuyruk` tablosu kanonik
    # semada (tools/d1-sema.sql); indeksi K99'un gerekcesiyle BURADA durur (bu kayit
    # defteri kolon gocunden SONRA kosar; ayrica defterde duran indeksin hali `--durum`
    # SEMA ekseninde CANLI olculur — defter disi indeks olculemez ve sessizce kaybolur).
    # SORGU EKSENI: yukleyicinin sicak yolu `WHERE yuklendi_mi = 0 ORDER BY olusturuldu`
    # (tools/reklam-oci-yukleyici.py::BEKLEYEN_SQL) — indeks TAM bu erisimi karsilar.
    # 24 Eki 2026 K443: yukleyici + is akisi SILINDI (117 kosumda basarili yukleme 0);
    # tablo ve indeks canli D1'de VERI olarak kalir — sema/indeks dusurmek ayri karar.
    # BENZERSIZ DEGIL: tekillik `siparis_no` PRIMARY KEY'inden gelir, bu indeks yalniz
    # BEKLEYEN taramasini ucuzlatir -> "ikiz satir indeksi kalici kurulamaz yapar"
    # tek-yonlu kapi sinifi bu kayitta YOKTUR (ikiz_sql gereksiz).
    # `gerekli` ucu de tablonun KENDI kolonlari: tablo henuz yoksa (eski ortam) hal
    # UYGULANMAZ olur ve `--sema` gurultu yapmadan once tabloyu kurar.
    {"ad": "idx_reklam_oci_bekleyen", "tablo": "reklam_oci_kuyruk", "yayin": False,
     "gerekli": ("siparis_no", "yuklendi_mi", "olusturuldu"), "benzersiz": False,
     "sql": "CREATE INDEX IF NOT EXISTS idx_reklam_oci_bekleyen "
            "ON reklam_oci_kuyruk(yuklendi_mi, olusturuldu);"},
]

# SOZLESME SEMBOLU (tools/ara-maliyet-kapisi.py bunu ADIYLA import eder): atomik yayin
# DDL'leri. Kayit defterinden TURETILIR — ikinci bir elle liste tutulsaydi ikisi sessizce
# ayrisirdi (bir indeks eklenir, digeri kurulmaz; kimse gormez).
YAYIN_INDEKS = [ix["sql"] for ix in GOC_INDEKS if ix.get("yayin")]

# Hal adlari (tek kaynak — hem --sema hem --durum ayni kelimeleri kullansin).
IX_UYGULANMAZ = "UYGULANMAZ"    # gerekli kolonlarin HICBIRI yok -> bu goc henuz gelmedi
IX_KURULU = "KURULU"            # kolonlar VAR + indeks VAR
IX_INDEKS_YOK = "INDEKS-YOK"    # 🔴 kolonlar VAR ama indeks YOK = YARIDA KALMIS GOC
IX_KOLON_YARIM = "KOLON-YARIM"  # 🔴 kolonlarin BIR KISMI var = ALTER'lar yarida kalmis


def canli_indeks_adlari():
    """Canli veritabanindaki indeks adlari (kume). Tek SELECT — satir YAZMAZ."""
    r = sorgu("SELECT name FROM sqlite_master WHERE type='index'")
    return {s["name"] for s in ((r[0].get("results") or []) if r else [])}


def sema_hali(kayit=None):
    """Her goc indeksinin CANLI hali. Doner: [{ad, tablo, hal, eksik_kolon, benzersiz}].

    OKUMA MALIYETI: her TABLO icin 1 PRAGMA + TOPLAM 1 sqlite_master SELECT'i.
    """
    kayit = GOC_INDEKS if kayit is None else kayit
    indeksler = canli_indeks_adlari()
    kolonlar = {t: kolonlari_oku(t) for t in sorted({ix["tablo"] for ix in kayit})}
    hal = []
    for ix in kayit:
        var = kolonlar.get(ix["tablo"], set())
        eksik = [k for k in ix["gerekli"] if k not in var]
        if len(eksik) == len(ix["gerekli"]):
            h = IX_UYGULANMAZ
        elif eksik:
            h = IX_KOLON_YARIM
        elif ix["ad"] in indeksler:
            h = IX_KURULU
        else:
            h = IX_INDEKS_YOK
        hal.append({"ad": ix["ad"], "tablo": ix["tablo"], "hal": h,
                    "eksik_kolon": eksik, "benzersiz": ix.get("benzersiz", False),
                    "ikiz_sql": ix.get("ikiz_sql")})
    return hal


def ikiz_say(ikiz_sql):
    """Kismi UNIQUE indeksi ENGELLEYEN ikiz satirlari SAY.

    Doner: (grup_sayisi, fazla_satir, ornekler) · olculemezse None.
    🔴 SILME/TEMIZLEME YOK — bu fonksiyon yalnizca SELECT kosar. Hangi satirin silinecegi
    TICARI bir karardir (siparis kaydi!), araca birakilmaz.
    """
    if not ikiz_sql:
        return None
    try:
        r = sorgu(ikiz_sql)
    except SystemExit:
        return None
    satirlar = (r[0].get("results") or []) if r else []
    fazla = sum(int(s.get("n") or 0) - 1 for s in satirlar)
    ornek = [", ".join("%s=%r" % (k, v) for k, v in s.items()) for s in satirlar[:5]]
    return len(satirlar), fazla, ornek


def sema_sorunlari(hal):
    """Halden INSAN OKUR sorun satirlari uret (bos liste = temiz). Ikiz SAYIMI dahil."""
    satirlar = []
    for h in hal:
        if h["hal"] == IX_KOLON_YARIM:
            satirlar.append(
                "YARIDA KALMIS GOC (%s.%s): kolonlarin bir kismi EKSIK: %s — ALTER'lar "
                "tamamlanmadan indeks KURULAMAZ." % (h["tablo"], h["ad"],
                                                     ", ".join(h["eksik_kolon"])))
        elif h["hal"] == IX_INDEKS_YOK:
            s = ("YARIDA KALMIS GOC (%s.%s): KOLONLAR VAR ama INDEKS YOK." %
                 (h["tablo"], h["ad"]))
            if h["benzersiz"]:
                s += (" Bu KISMI UNIQUE indeks bir YARIS KORUMASIDIR: kurulmadigi surece "
                      "ikiz satir olusabilir ve olustugu anda indeks BIR DAHA KURULAMAZ "
                      "(tek-yonlu kapi).")
            satirlar.append(s)
            sayim = ikiz_say(h.get("ikiz_sql")) if h["benzersiz"] else None
            if sayim is None:
                if h["benzersiz"]:
                    satirlar.append("   ikiz satir sayimi OLCULEMEDI — 'ikiz yok' SAYILMAZ.")
            elif sayim[0]:
                satirlar.append(
                    "   🔴 IKIZ SATIR ZATEN VAR: %d anahtar · %d FAZLA satir. Indeks bu "
                    "haliyle KURULAMAZ; ELLE TEMIZLIK sart (arac SILMEZ — siparis kaydi "
                    "silmek mimar/Okan karari)." % (sayim[0], sayim[1]))
                for o in sayim[2]:
                    satirlar.append("     - %s" % o)
                satirlar.append(
                    "   Geri alma 3 ADIMLI ve SIRALI: (1) ikizleri ticari kararla temizle, "
                    "(2) CREATE UNIQUE INDEX'i kur, (3) teyit: d1-sync.py --durum. "
                    "Kismi indeks DURURKEN `DROP COLUMN` ENGELLIDIR -> once DROP INDEX.")
            else:
                satirlar.append(
                    "   ikiz satir: 0 — indeks SIMDI kurulabilir: "
                    "python3 tools/d1-sync.py --sema")
    return satirlar


def kolon_goc():
    """Eksik kolonlari ekle, ardindan goc indekslerini kur ve KURULDUGUNU DOGRULA.

    Doner: True = goc TAM (kolon + indeks DOGRULANDI) · False = YARIDA KALDI.
    🔴 Cagiran False'u SIFIR-DISI cikisa cevirmek ZORUNDA: "sessiz basari" bu gocte
    tek-yonlu kapi acar (bkz. GOC_INDEKS yorumu).
    Idempotent: SQLite'ta 'ADD COLUMN IF NOT EXISTS' yok, o yuzden once table_info'ya
    bakilir (kor ALTER ikinci calismada patlardi).
    """
    for tablo, kolonlar in (("urunler", GOC_KOLON), ("siparisler", GOC_KOLON_SIPARIS)):
        r = sorgu("PRAGMA table_info(%s)" % tablo)
        var = {s["name"] for s in (r[0].get("results") or [])}
        eksik = [(ad, tip) for ad, tip in kolonlar if ad not in var]
        if not eksik:
            print("%s kolonlari tam — goc gerekmedi" % tablo)
            continue
        if _dagitik_kilit_token:
            dagitik_kilit_yenile(_dagitik_kilit_token)
        dosya_calistir("\n".join(
            "ALTER TABLE %s ADD COLUMN %s %s;" % (tablo, ad, tip) for ad, tip in eksik))
        print("%s eklenen kolon: %s" % (tablo, ", ".join(ad for ad, _ in eksik)))
        # 🔴 SIRA UYARISI (sessiz-hata nobeti): `yayinda` DEFAULT 0 ile eklenir -> ALTER
        # anindan itibaren MEVCUT TUM satirlar TASLAK olur. Okuma tarafi (worker'daki
        # `yayinda=1` sarti) bu andan sonra ve GERIYE DOLDURMADAN once yayina alinirsa
        # TUM KATALOG bir anda gizlenir. Dogru sira: --sema -> --geriye-doldur -> (dogrula)
        # -> worker deploy. Uyari GURULTULU basilir; kimse "gormedim" diyemesin.
        if tablo == "urunler" and any(ad == "yayinda" for ad, _ in eksik):
            print("!! ATOMIK YAYIN: `yayinda` kolonu DEFAULT 0 ile eklendi — MEVCUT TUM "
                  "SATIRLAR TASLAK durumda.")
            print("!! Worker'daki `yayinda=1` sartini YAYINA ALMADAN ONCE sunu kos:")
            print("!!   python3 tools/yayin-kapisi.py --geriye-doldur")
            print("!! Teyit: python3 tools/yayin-kapisi.py --durum  (taslak sayisi ~0 olmali)")

    # ── INDEKSLER: kolonlar TAMAMLANDIKTAN sonra (kolon yokken CREATE INDEX tum --sema
    # kosumunu dusururdu — olculdu, bkz. GOC_INDEKS yorumu). Kurulum DENENIR; DUSERSE
    # yutulmaz ama kosum burada BITMEZ: asagidaki DOGRULAMA hukmu bassin diye hata
    # metni saklanir (yoksa "wrangler dustu" der, TEK-YONLU KAPI'yi kimse anlamazdi).
    kurulum_hatasi = {}
    once = {h["ad"]: h for h in sema_hali()}        # TEK olcum, sonra bellekten okunur
    for ix in GOC_INDEKS:
        h = once.get(ix["ad"]) or {"hal": IX_UYGULANMAZ}
        if h["hal"] in (IX_UYGULANMAZ, IX_KOLON_YARIM):
            continue                      # kolonlar hazir degil -> DDL denenmez
        if h["hal"] == IX_KURULU:
            continue                      # idempotent: zaten kurulu
        try:
            if _dagitik_kilit_token:
                dagitik_kilit_yenile(_dagitik_kilit_token)
            dosya_calistir(ix["sql"])
            print("indeks kuruldu (IDDIA): %s" % ix["ad"])
        except SystemExit as e:           # wrangler SIFIR-DISI (or. UNIQUE ihlali)
            kurulum_hatasi[ix["ad"]] = str(e.code)
            print("!! indeks KURULAMADI: %s" % ix["ad"])

    # ── DOGRULAMA — "kuruldu" IDDIASI burada KANITA cevrilir (geri-okuma deseni) ──────
    hal = sema_hali()
    sorunlar = sema_sorunlari(hal)
    print("goc indeks hali: " + " · ".join("%s=%s" % (h["ad"], h["hal"]) for h in hal))
    for ad, mesaj in sorted(kurulum_hatasi.items()):
        print("!! %s DDL hatasi: %s" % (ad, (mesaj or "")[:400]))
    if sorunlar:
        print("!! YARIDA KALMIS GOC — asagidaki hal(ler) FAIL-CLOSED:")
        for s in sorunlar:
            print("   " + s)
        return False
    return True


def uyum_metin(u):
    """`uyum` alaninin D1'de SAKLANAN bicimi: kanonik JSON DIZI metni.

    KAYNAK arama.uyum_kanonik(u) — urun_hash'i besleyen AYNI fonksiyon. Ikinci bir
    turetme yolu ACILMAZ: acilsaydi hash bir degeri, kolon baskasini gorurdu ve
    "hash senkron der, kolon bayat" ayrismasi dogardi ([[ikiz-tanim-sessiz-ayrisma]]).

    BICIM (yeni bir bicim ICAT EDILMEDI, mevcut karmasik alanlardan alindi):
      * JSON dizi metni + ensure_ascii=False -> `marka` kolonunun deseni (o da JSON dizi;
        Turkce karakterler kacissiz, D1'de okunur kalir).
      * sort_keys=True + kompakt ayirac -> `konfigur_kanonik` deseni: oge icindeki anahtar
        SIRASI degisimi (ayni veri, baska yazim) sahte bir UPDATE uretmesin, D1'de
        gereksiz bayt durmasin. urun_hash'in dis json.dumps'i da sort_keys=True kullanir
        -> hash'in gordugu normalizasyon ile kolonunki AYNI.
    BOS hal '[]' (kolon DEFAULT'u ile ayni) -> okuma ucu JSON.parse'i kosulsuz uygulayabilir.
    """
    return json.dumps(arama.uyum_kanonik(u), ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"))


def tavsiye_filament_metin(u):
    """`tavsiyeFilament` alaninin D1'de SAKLANAN bicimi: kanonik JSON DIZI metni.

    KAYNAK arama.tavsiye_filament_kanonik(u) — urun_hash'i besleyen AYNI fonksiyon
    (uyum_metin deseni). Ikinci bir turetme yolu ACILMAZ: acilsaydi hash bir degeri,
    kolon baskasini gorurdu ([[ikiz-tanim-sessiz-ayrisma]]).

    🔴 LISTE SIRALANMAZ: `sort_keys` yalniz SOZLUK anahtarlarini etkiler; dizi SIRASI
    girdideki gibi kalir ve kalmalidir — filament_ortak.on_secim() KALAN ILK adi
    on-secer, yani sira bir FIYAT girdisidir.
    🔴 TIP KUSURUNDA ISTISNA ATAR (fail-closed): bozuk kayit sessizce '[]' ya da
    tek elemanli diziye CEVRILMEZ; cagiran urunleri_oku()'daki tip kapisi zaten
    SAYIYLA durdurmus olur.
    BOS hal '[]' (kolon DEFAULT'u ile ayni) -> okuma ucu JSON.parse'i kosulsuz uygular.
    """
    return json.dumps(arama.tavsiye_filament_kanonik(u), ensure_ascii=False,
                      sort_keys=True, separators=(",", ":"))


def boy_secenekleri_metin(u):
    """Boy seceneklerini arama.py tek kaynagindan kanonik JSON'a cevirir."""
    return json.dumps(arama.boy_secenekleri_kanonik(u), ensure_ascii=False,
                      sort_keys=True, separators=(",", ":"))


def boy_etiketi_metin(u):
    """D1 kolon degeri: alan YOKSA '' (varsayilan "Boy" okuyucuda), varsa kanonik etiket.
    Kusurlu etiket arama.boy_etiketi_kanonik'te istisna atar (fail-closed)."""
    if arama.BOY_ETIKETI_ALAN not in u:
        return ""
    return arama.boy_etiketi_kanonik(u)


def satir_sql(u, seq, hs, h, baski=""):
    """Tek urun icin upsert. ON CONFLICT -> rid/seq korunur (FTS rowid'i sabit kalir)."""
    g = (u.get("gorseller") or [None])[0]
    e_bas = arama.ege_baslik(u)
    e_gov = arama.ege_govde(u)
    degerler = [
        q(u["id"]), q(h), str(seq), q(u.get("baslik") or ""), q(u.get("kategori") or ""),
        q(json.dumps(u.get("marka") or [], ensure_ascii=False)), q(u.get("fiyat") or ""),
        q(g), "1" if u.get("parametrik") else "0", q(hs),
        q(u.get("aciklama") or ""), q(u.get("ege") or ""),
        q(e_bas), q(arama.koke_cevir(e_bas)), q(e_gov), q(arama.koke_cevir(e_gov)),
        q(baski),
        # TICARI HAL — KANONIK degerler (arama.py tek kaynak). stokta TIRNAKSIZ yazilir:
        # q() ile yazilsaydi INTEGER kolona '0' METNI girer, uc taraftaki JS'te
        # Boolean('0') === true olur ve TUKENMIS urun STOKTA gorunurdu.
        q(arama.tur_kanonik(u)), str(arama.stokta_kanonik(u)),
        # ALT KATEGORI — KANONIK deger (arama.py tek kaynak; hash de AYNI fonksiyondan
        # besleniyor -> "hash degisti ama kolon degismedi" ayrismasi imkansiz).
        q(arama.altkategori_kanonik(u)),
        # UYUM — KANONIK JSON dizi metni (uyum_metin; arama.uyum_kanonik tek kaynak, hash de
        # AYNI fonksiyondan besleniyor -> "hash degisti ama kolon degismedi" ayrismasi imkansiz).
        q(uyum_metin(u)),
        # TAVSIYE FILAMENT — KANONIK JSON dizi metni (tavsiye_filament_metin;
        # arama.tavsiye_filament_kanonik tek kaynak, hash de AYNI fonksiyondan besleniyor
        # -> "hash degisti ama kolon degismedi" ayrismasi imkansiz).
        q(tavsiye_filament_metin(u)),
        q(boy_secenekleri_metin(u)),
        q(boy_etiketi_metin(u)),
    ]
    # ATOMIK YAYIN: YENI satir DAIMA taslak (yayinda=0) girer. Kolon SQL'de ACIKCA
    # yazilir (DEFAULT'a guvenilmez): DEFAULT sonradan degistirilirse ya da tablo baska
    # bir yolla kurulursa yeni urun SESSIZCE yayinda dogar ve pencere geri gelirdi.
    # ON CONFLICT/UPDATE yolunda yayinda YOKTUR (KOLONLAR listesi) -> mevcut yayinda=1
    # satirin icerigi degisse de urun Ege'den KAYBOLMAZ.
    return (
        "INSERT INTO urunler (id,hash,seq,baslik,kategori,marka,fiyat,gorsel,parametrik,hs,"
        "aciklama,ege,hs_baslik,hs_baslik_kok,hs_govde,hs_govde_kok,baski,tur,stokta,"
        "altkategori,uyum,tavsiye_filament,boy_secenekleri,boy_etiketi,yayinda) VALUES ("
        + ",".join(degerler) + ",0"
        + ") ON CONFLICT(id) DO UPDATE SET "
        + ", ".join("%s=excluded.%s" % (k, k) for k in KOLONLAR) + ";"
    )


# ─── YAZMA SONRASI GERI-OKUMA (write-verify) ─────────────────────────────────
# Tasarim kararlari (31 Tem, olculdu):
#  * NE OKUNUR: yalnizca YAZILAN satirlar, KENDI anahtarlariyla (id). Tam tablo taramasi
#    her yazmada pahali olurdu.
#  * NE KARSILASTIRILIR: satirin VARLIGI DEGIL, YAZILAN ALAN DEGERLERI. Varlik kontrolu
#    31 Tem vakasini YAKALAMAZDI: satir zaten VARDI, sadece kategori'si eskiydi.
#  * hash NEDEN YETERLI (content upsert icin): satir_sql hash'i icerikle AYNI ifadede yazar
#    ve hash = arama.urun_hash(u) (id/baslik/kategori/marka/fiyat/gorsel/parametrik/haystack/
#    aciklama/ege). Yani hash D1'de dogruysa o upsert FIILEN uygulanmistir. baslik+kategori
#    AYRICA okunur: hata mesaji insan tarafindan okunabilir olsun (31 Tem vakasi bir kategori
#    vakasiydi ve mesaj "beklenen Tamirat · bulunan Oyun/Hobi" demeli).
#  * HASH'E KARISMAYAN kolonlar (baski / taban_fiyat / konfigur) hedefli UPDATE ile yazilir;
#    onlar KENDI adlariyla dogrulanir (hash onlari GORMEZ — bu tam da sema kolonlarinin
#    var olma sebebi).
#  * ORNEKLEME YOK: yazilan id kumesinin TAMAMI dogrulanir. Sinir asagida BEYAN edilir.
# tur/stokta AYRICA okunur (hash onlari GORDUGU halde): bu ikisi bir VAAT tasiyor
# ("stokta var") ve tip hatasi sessiz — '0' METNI uc taraftaki JS'te true okunur. Ayni
# SELECT'e iki kolon eklemek bedava; karsiligi, yanlis tipin/degerin canliya yerlesemedigi.
GERI_OKUMA_KOLONLARI = ["hash", "baslik", "kategori", "baski", "taban_fiyat",
                        "tur", "stokta"]

# ICERIK UPSERT'inin CALISABILMESI icin canli tabloda BULUNMASI ZORUNLU kolonlar.
# konfigur'un aksine bunlar atlanabilir DEGIL: satir_sql'in INSERT listesindedirler,
# yoksa HER upsert "no such column" ile duser. Bu yuzden main() basinda GURULTULU
# olculur — kriptik yarim yazma yerine tek satirlik "kos: --sema" tanisi.
ZORUNLU_KOLONLAR = ["tur", "stokta", "uyum", "tavsiye_filament", "boy_secenekleri", "boy_etiketi"]

# NEDEN `uyum` GERI_OKUMA_KOLONLARI'nda DEGIL (bilincli, gerekceli): uyum icerik upsert'i ile
# hash ile AYNI ifadede yazilir -> hash D1'de dogruysa o upsert FIILEN uygulanmistir (baslik/
# marka/fiyat/aciklama gibi diger icerik kolonlariyla ayni garanti). tur/stokta'nin AYRICA
# okunmasinin sebebi TIP ekseniydi ('0' METNI JS'te true okunur); uyum TEXT kolonudur, o sinif
# hata YOK. Ustelik tam-tablo geri-okuma yolunda (>800 id) uyum'u SELECT'e koymak her senkronda
# 16.874 satirlik JSON govdesini bosuna cekerdi.
# `tavsiye_filament` de AYNI GEREKCEYLE GERI_OKUMA_KOLONLARI'nda DEGIL: TEXT kolonudur (tip
# ekseni yok), icerik upsert'i ile hash ile AYNI ifadede yazilir ve tip kusuru zaten
# urunleri_oku()'daki FAIL-CLOSED kapida — yani D1'e ULASMADAN — durdurulur.

# BEYAN EDILEN OLCEK SINIRI: yazilan id sayisi bu esigi asarsa hedefli `IN (...)` parcalari
# yerine TEK tam-tablo SELECT'i kullanilir. 🔴 ORNEKLEME DEGIL — iki yol da yazilan id'lerin
# TAMAMINI dogrular, yalnizca sorgu BICIMI degisir (sessiz ornekleme YASAK; --kendini-test
# V34/V35 tam bunu olcer: 30 urunun 1'i kacinca KIRMIZI yanmali).
# OLCUM (31 Tem, canli D1, 15.163 satir; 7 kolon geri-okuma):
#     1 id -> 1 sorgu 2,6 s · 30 id -> 1 sorgu 2,8 s · 400 id -> 1 sorgu 2,9 s
#   1.200 id -> 3 sorgu 9,0 s · 2.500 id -> tam-tablo 1 sorgu 3,8 s · 15.188 id -> 4,0 s
# Yani: tam-tablo ~3,9 s SABIT; hedefli ~2,9 s/parca (PARCA=400). Kesisim ~2 parca (800 id).
TAM_OKUMA_ESIGI = 800


def geri_okuma_norm(kolon, deger):
    """Karsilastirma normalizasyonu. D1 (JSON) tarafi ile plan tarafi ayni TIPTE olmali,
    yoksa '700' != 700 gibi SAHTE uyusmazlik cikar = yanlis-pozitif = herkesin push'u kirilir."""
    if kolon == "taban_fiyat":
        try:
            return int(deger or 0)
        except (TypeError, ValueError):
            return -1
    if kolon == "stokta":
        # TIP EKSENI: D1'den '0' METNI donerse (kolon yanlislikla TEXT olarak kurulmus)
        # int('0') == 0 ile SESSIZCE esitlenirdi. Bu yuzden tip GEVSETILMEZ: bool/int
        # DISINDAKI her sey uyusmazlik olarak raporlanir (-9 hicbir mesru degerle esit degil).
        if isinstance(deger, bool) or not isinstance(deger, int):
            return -9
        return int(deger)
    return "" if deger is None else str(deger)


def beklenti_kur(izleme, silinen):
    """izleme kayitlari + silinen id'lerden {id: {"alanlar": {...}|None, "sql": [...]}}.
    alanlar None = satir D1'de HIC OLMAMALI (silme dogrulamasi).
    sql listesi YENIDEN DENEME icin saklanir (ayni ifadeler tekrar uygulanir)."""
    beklenti = {}
    for kayit in izleme:
        g = beklenti.setdefault(kayit["id"], {"alanlar": {}, "sql": []})
        g["alanlar"].update(kayit["alanlar"])
        g["sql"].append(kayit["sql"])
    for uid in silinen:
        beklenti[uid] = {"alanlar": None,
                         "sql": ["DELETE FROM urunler WHERE id=%s;" % q(uid)]}
    return beklenti


def beklenti_karsilastir(beklenti, bulunan):
    """SAF (D1'e/dosyaya DOKUNMAZ -> birim testi burayi cagirir).
    Doner: [(id, kolon, beklenen, bulunan)] — BOS liste = yazma DOGRULANDI."""
    fark = []
    for uid in sorted(beklenti):
        alanlar = beklenti[uid]["alanlar"]
        satir = bulunan.get(uid)
        if alanlar is None:                       # silinmis OLMALI
            if satir is not None:
                fark.append((uid, "<satir>", "SILINMIS", "HALA VAR"))
            continue
        if satir is None:                         # yazilmis OLMALI ama satir YOK
            fark.append((uid, "<satir>", "VAR", "SATIR YOK"))
            continue
        for kolon in sorted(alanlar):
            b = geri_okuma_norm(kolon, alanlar[kolon])
            v = geri_okuma_norm(kolon, satir.get(kolon))
            if b != v:
                fark.append((uid, kolon, b, v))
    return fark


def geri_oku(idler, konfigur_kolonu, marka_kanon_kolonu=False, model_kanon_kolonu=False,
             marka_arama_kolonu=False):
    """Yazilan id'leri D1'den geri oku. Doner: ({id: satir}, olcum)."""
    kolonlar = (["id"] + GERI_OKUMA_KOLONLARI
                + (["konfigur"] if konfigur_kolonu else [])
                + (["marka_kanon"] if marka_kanon_kolonu else [])
                + (["model_kanon"] if model_kanon_kolonu else [])
                + (["marka_arama"] if marka_arama_kolonu else []))
    sec = ", ".join(kolonlar)
    idler = sorted(idler)
    t0 = time.time()
    bulunan, okunan, sorgu_sayisi = {}, 0, 0
    if len(idler) > TAM_OKUMA_ESIGI:
        r = sorgu("SELECT %s FROM urunler" % sec)
        sorgu_sayisi = 1
        okunan += ((r[0].get("meta") or {}).get("rows_read") or 0) if r else 0
        istenen = set(idler)
        for s in ((r[0].get("results") or []) if r else []):
            if s["id"] in istenen:
                bulunan[s["id"]] = s
        yol = "tam-tablo"
    else:
        for i in range(0, len(idler), PARCA):
            parca = idler[i:i + PARCA]
            r = sorgu("SELECT %s FROM urunler WHERE id IN (%s)"
                      % (sec, ",".join(q(x) for x in parca)))
            sorgu_sayisi += 1
            okunan += ((r[0].get("meta") or {}).get("rows_read") or 0) if r else 0
            for s in ((r[0].get("results") or []) if r else []):
                bulunan[s["id"]] = s
        yol = "hedefli"
    return bulunan, {"id": len(idler), "sorgu": sorgu_sayisi, "okunan": okunan,
                     "sure": time.time() - t0, "yol": yol}


def geri_okuma_dogrula(beklenti, konfigur_kolonu, marka_kanon_kolonu=False,
                       model_kanon_kolonu=False, marka_arama_kolonu=False):
    """Yazilan satirlari geri okur, ALAN DEGERLERINI karsilastirir; uyusmazlikta ayni
    ifadeleri BIR KEZ yeniden uygular ve TEKRAR okur. Doner: kalan fark listesi (bos = OK).
    SONSUZ DONGU YOK — tam 2 tur, ucuncu deneme yapilmaz."""
    if not beklenti:
        print("geri-okuma: yazilan satir yok — dogrulanacak sey yok")
        return []
    bulunan, olcum = geri_oku(list(beklenti), konfigur_kolonu, marka_kanon_kolonu,
                              model_kanon_kolonu, marka_arama_kolonu)
    print("geri-okuma [%s]: %d id | %d sorgu | okunan satir: %d | %.2f s"
          % (olcum["yol"], olcum["id"], olcum["sorgu"], olcum["okunan"], olcum["sure"]))
    fark = beklenti_karsilastir(beklenti, bulunan)
    if not fark:
        print("GERI-OKUMA DOGRULANDI: %d satirin yazilan alan degerleri / silinmesi D1'de "
              "teyit edildi ✅" % len(beklenti))
        return []
    kotu = sorted({f[0] for f in fark})
    print("!! GERI-OKUMA UYUSMAZLIGI (1. tur): %d satir / %d alan — YENIDEN DENENIYOR"
          % (len(kotu), len(fark)))
    for uid, kolon, b, v in fark[:10]:
        print("   - %s . %s : beklenen %r · bulunan %r" % (uid, kolon, b, v))
    onarim = []
    for uid in kotu:
        onarim += beklenti[uid]["sql"]
    yaz, _ = dosya_calistir("\n".join(onarim))
    print("   yeniden deneme: %d ifade uygulandi (wrangler IDDIASI: %d satir yazildi)"
          % (len(onarim), yaz))
    bulunan2, olcum2 = geri_oku(kotu, konfigur_kolonu, marka_kanon_kolonu,
                                model_kanon_kolonu, marka_arama_kolonu)
    print("   2. geri-okuma [%s]: %d id | %d sorgu | okunan satir: %d | %.2f s"
          % (olcum2["yol"], olcum2["id"], olcum2["sorgu"], olcum2["okunan"], olcum2["sure"]))
    fark2 = beklenti_karsilastir({u: beklenti[u] for u in kotu}, bulunan2)
    if not fark2:
        print("GERI-OKUMA DOGRULANDI (2. turda): 1. tur yazmasi KACMISTI, onarildi ✅")
        return []
    return fark2


def icerik_ekseni(urunler, d1_hash):
    """SAF (D1'e/dosyaya DOKUNMAZ -> birim testi burayi cagirir). --durum ICERIK EKSENI:
    urun_hash duzeyinde D1 ↔ urunler.json karsilastirmasi.
    Doner: (uyusmaz, eksik, fazla); uyusmaz = [(id, beklenen_hash, d1_hash)].

    🔴 NEDEN SAYI YETMEZ: bir urunun ALANI degisip D1'e yazilamazsa satir SAYISI AYNI kalir
    -> eski --durum YESIL yanardi. Bu eksen tam o vakayi kirmizi yakar."""
    gorulen = set()
    uyusmaz, eksik = [], []
    for u in urunler:
        uid = u.get("id")
        if not uid or uid in gorulen:
            continue
        gorulen.add(uid)
        b = arama.urun_hash(u)
        v = d1_hash.get(uid)
        if v is None:
            eksik.append(uid)
        elif v != b:
            uyusmaz.append((uid, b, v))
    fazla = sorted(i for i in d1_hash if i not in gorulen)
    return uyusmaz, eksik, fazla


# ═══════════════════════════════════════════════════════════════════════════════
# TURETILMIS KOLON EKSENI (4. eksen) — urun_hash'in KAPSAMADIGI kolonlarin BAYATLIGI
# ═══════════════════════════════════════════════════════════════════════════════
# 🔴 OLCULEN SESSIZ HATA (6 Agu 2026): `marka_arama` (ve kardesleri marka_kanon /
# model_kanon / konfigur / taban_fiyat) BILEREK urun_hash'in DISINDADIR — hedefli UPDATE
# ile senkronlanirlar (bkz. sema_plan / taban_plan). Ama --durum'un UC ekseni de bu
# kolonlara HIC BAKMIYORDU:
#     SAYI ekseni   -> satir sayisi degismez (kolon guncellemesi satir EKLEMEZ/SILMEZ)
#     SEMA ekseni   -> indeks/kolon VARLIGINA bakar, DEGERINE degil
#     ICERIK ekseni -> urun_hash'i kiyaslar; hash bu kolonlari OZETLEMEZ -> gormez
# Sonuc: kolon BAYAT kalirken UC EKSEN DE YESIL yanardi. Olculen vaka: bir urun partisinden
# sonra canli `marka_arama` kolonunda Honda 1898 (olmasi gereken 1979), Grom 43 (44) —
# Ege marka aramasinda yeni urunleri GOREMEZ, site gorur, hicbir alarm calmaz
# ([[ege-d1-bagimliligi]] sinifi sessiz satis kaybi).
#
# 🔴 IKINCI YUKLEM YOK: bu eksen kolonun degerini YENIDEN HESAPLAMAZ. Kolonu URETEN govdeyi
# (marka_arama_haritasi / marka_kanon_haritasi / model_kanon_haritasi / konfigur_haritasi_d1
# / taban_fiyat_haritasi) ve senkronun KENDI plan fonksiyonunu CALISTIRIR. Bayatlik tanimi
# bu yuzden "bir senkron bu kolona YAZAR MIYDI?" sorusunun ta kendisidir; uretim kurali bir
# gun degisirse eksen kendiliginden izler ([[ikiz-tanim-sessiz-ayrisma]]).
# 🔴 FAIL-CLOSED: uretici govde deger uretemezse (tek kaynak okunamadi, kolon canlida yok,
# modul dustu) sonuc YESIL DEGIL "OLCULEMEDI"dir ve cikis kodu bunu yansitir. Senkron
# yolunda ayni hal "DOKUNMA" (bayat > bos) demektir ve exit 0 doner — burada olculebilirlik
# ISTENIR, bilinmezlik yesil SAYILMAZ.

# HASH'IN (dolayisiyla ICERIK ekseninin) KAPSADIGI D1 kolonlari — IKINCI LISTE ACILMAZ,
# KOLONLAR'dan TURETILIR. Gerekce: KOLONLAR, icerik upsert'inin ON CONFLICT yolunda hash ILE
# AYNI IFADEDE yazilan kolonlardir; hash D1'de dogruysa o kolonlar FIILEN yazilmistir
# (satir_sql / GERI_OKUMA_KOLONLARI yorumlarindaki ayni gerekce). `id` catisma anahtaridir.
HASH_KAPSAMI = frozenset(KOLONLAR) | {"id"}

# TURETILMIS EKSENIN BILEREK DISINDA BIRAKILANLAR — her biri GEREKCELI (gerekcesiz giris
# YOK; kapsam_acigi() gerekcesi olmayan her kolonu OLCULEMEDI sayar).
EKSEN_DISI = {
    "rid": "SQLite rowid — urunler.json'dan TURETILMEZ, kiyaslanacak bir hedefi yok",
    "seq": "ozel turetilmis eksen: --durum tam-sayi + urunler.json kanonik sirasinda "
           "monotonluk iddiasini ayrica olcer",
    "baski": "gizli .urun-kaynaklari.json'dan gelir; dosya CI'da YOKTUR -> hedef degeri "
             "ORTAMA BAGLI. Bu eksene alinsaydi CI'da her kosum OLCULEMEDI yakardi. "
             "🔴 ACIK KALAN YUZEY: baski bayatligi bugun HICBIR eksende olculmuyor",
    "yayinda": "atomik yayin hali — yayin-kapisi.py yazar, urunler.json'dan turetilmez "
               "(taslak/yayinda ayrimi icerik degil SUREC halidir)",
    "release_id": "atomik yayin damgasi — yayin-kapisi.py yazar, ayni sinif",
}

TK_GUNCEL = "GUNCEL"
TK_BAYAT = "BAYAT"
TK_OLCULEMEDI = "OLCULEMEDI"


def konfigur_hedefleri(urunler):
    """(harita, sebep) sozlesmesine INCE sarmalayici — uretici govde konfigur_haritasi_d1.
    `atlanan` (bozuk konfigur) BILEREK yutulur: senkron yolunda da hedef '' olur (satir
    duzeyinde fail-closed), yani eksen senkronun GORDUGU hedefi gorur."""
    harita, _atlanan = konfigur_haritasi_d1(urunler)
    return harita, None


def taban_hedefleri(urunler):
    """(harita, sebep) sarmalayici — uretici govde taban_fiyat_haritasi (katalogu okumaz,
    jenerator semalarini okur).
    🔴 BOS HARITA = OLCULEMEDI, "guncel" DEGIL: taban_plan bos haritada [] doner (dokunma),
    yani sema dizini okunamadiginda eksen SESSIZCE YESIL yanardi — tam da kapattigimiz hal."""
    del urunler
    harita = taban_fiyat_haritasi()
    if not harita:
        return None, ("jenerator/urunler semasi BOS/okunamadi (%s) — taban fiyat hedefi "
                      "URETILEMEDI" % JEN_URUN_DIR)
    return harita, None


# HASH'A KARISMAYAN + urunler.json/git'teki semalardan TURETILEN kolonlarin KAYIT DEFTERI.
# Her giris: uretici govde (harita) + senkronun KENDI plan fonksiyonu + cozum komutu.
TURETILMIS_KAYIT = [
    {"kolon": "konfigur", "hedef": konfigur_hedefleri, "plan": konfigur_plan,
     "coz": "python3 tools/konfigur-bundle-kapisi.py"},
    {"kolon": "taban_fiyat", "hedef": taban_hedefleri, "plan": taban_plan,
     "coz": "python3 tools/d1-sync.py   (taban_plan hedefli UPDATE uretir)"},
    {"kolon": "marka_kanon", "hedef": marka_kanon_haritasi, "plan": marka_kanon_plan,
     "coz": "python3 tools/marka-invaryant-kapisi.py"},
    {"kolon": "model_kanon", "hedef": model_kanon_haritasi, "plan": model_kanon_plan,
     "coz": "python3 tools/model-kanon-d1-test.py"},
    {"kolon": "marka_arama", "hedef": marka_arama_haritasi, "plan": marka_arama_plan,
     "coz": "python3 tools/marka-arama-d1-test.py"},
]


def kapsam_acigi(tablo_kolonlari, kayit=None):
    """CANLI tabloda olup HICBIR eksenin kapsamadigi kolonlar (sirali liste).

    🔴 BU FONKSIYON OLMASA EKSEN KENDI KORLUGUNU TASIRDI: `marka_arama` tam olarak boyle
    dogdu — kolon canliya girdi, hash'e girmedi, kayit defterine de girmedi ve hicbir kapi
    onu SORMADI. Yeni bir kolon uc kumeden birine (hash kapsami / turetilmis kayit /
    GEREKCELI eksen disi) YAZILMADAN --durum yesil YANAMAZ."""
    kayit = TURETILMIS_KAYIT if kayit is None else kayit
    kapsanan = HASH_KAPSAMI | {k["kolon"] for k in kayit} | set(EKSEN_DISI)
    return sorted(k for k in tablo_kolonlari if k not in kapsanan)


def turetilmis_mevcut(tablo_kolonlari, kayit=None):
    """CANLI D1'deki turetilmis kolon degerleri: {kolon: {id: deger}}. TEK SELECT.
    Tabloda OLMAYAN kolon donen haritaya GIRMEZ -> cagiran onu OLCULEMEDI sayar."""
    kayit = TURETILMIS_KAYIT if kayit is None else kayit
    kolonlar = [k["kolon"] for k in kayit if k["kolon"] in tablo_kolonlari]
    if not kolonlar:
        return {}
    r = sorgu("SELECT id, %s FROM urunler" % ", ".join(kolonlar))
    satirlar = (r[0].get("results") or []) if r else []
    out = {}
    for kolon in kolonlar:
        if kolon == "taban_fiyat":     # taban_plan INT kiyaslar ('700' != 700 tuzagi)
            out[kolon] = {s["id"]: int(s.get(kolon) or 0) for s in satirlar}
        else:
            out[kolon] = {s["id"]: (s.get(kolon) or "") for s in satirlar}
    return out


def turetilmis_eksen(urunler, tablo_kolonlari, mevcutlar, kayit=None):
    """SAF (canli D1'e DOKUNMAZ — canli degerler `mevcutlar` ile GELIR) -> birim testi
    burayi cagirir, wrangler gerekmez.
    Doner: [{kolon, hal, sayi, sebep, ornek, coz}]; hal ∈ {GUNCEL, BAYAT, OLCULEMEDI}."""
    kayit = TURETILMIS_KAYIT if kayit is None else kayit
    out = []
    for k in kayit:
        kolon, coz = k["kolon"], k["coz"]

        def _olculemedi(sebep, _kolon=kolon, _coz=coz):
            out.append({"kolon": _kolon, "hal": TK_OLCULEMEDI, "sayi": None,
                        "sebep": sebep, "ornek": [], "coz": _coz})

        if kolon not in tablo_kolonlari:
            _olculemedi("kolon CANLI tabloda YOK (--sema kosmadi)")
            continue
        if kolon not in mevcutlar:
            _olculemedi("canli deger OKUNAMADI (SELECT bu kolonu dondurmedi)")
            continue
        try:
            hedefler, sebep = k["hedef"](urunler)
        except SystemExit as e:        # tek kaynak modulleri fail-closed sys.exit eder
            hedefler, sebep = None, "SystemExit: %s" % (e.code,)
        except Exception as e:                                     # noqa: BLE001
            hedefler, sebep = None, "%s: %s" % (type(e).__name__, e)
        if sebep or hedefler is None:
            _olculemedi("URETICI GOVDE hedef uretemedi: %s" % (sebep or "harita None"))
            continue
        izleme = []
        try:
            plan = k["plan"](urunler, hedefler, mevcutlar[kolon], izleme)
        except SystemExit as e:
            _olculemedi("PLAN govdesi dustu: SystemExit: %s" % (e.code,))
            continue
        except Exception as e:                                     # noqa: BLE001
            _olculemedi("PLAN govdesi dustu: %s: %s" % (type(e).__name__, e))
            continue
        out.append({"kolon": kolon, "hal": TK_BAYAT if plan else TK_GUNCEL,
                    "sayi": len(plan), "sebep": None, "coz": coz,
                    "ornek": [(i["id"], i["alanlar"].get(kolon)) for i in izleme[:5]]})
    return out


def turetilmis_sorunlari(hal, acik=()):
    """Halden INSAN OKUR sorun satirlari (bos liste = temiz).
    🔴 OLCULEMEDI de SORUNDUR: "bilmiyorum"u yesile saymak, kapatmaya calistigimiz
    sessizligin ta kendisi olurdu (fail-closed)."""
    satirlar = []
    for h in hal:
        if h["hal"] == TK_BAYAT:
            s = ("BAYAT TURETILMIS KOLON (%s): %d satirin CANLI degeri urunler.json'dan "
                 "TURETILEN degerle AYNI DEGIL. Bu kolon urun_hash'in KAPSAMI DISINDADIR -> "
                 "SAYI/SEMA/ICERIK eksenlerinin UCU DE bunu GOREMEZ (Ege bu kolondan okuyan "
                 "sorguda urunleri BULAMAZ, site bulur). Coz: %s"
                 % (h["kolon"], h["sayi"], h["coz"]))
            for uid, deger in h["ornek"]:
                s += "\n      - %s -> olmasi gereken: %s" % (uid, deger)
            satirlar.append(s)
        elif h["hal"] == TK_OLCULEMEDI:
            satirlar.append(
                "OLCULEMEDI (%s): %s — kolonun guncel olup olmadigi BILINMIYOR; YESIL "
                "SAYILMAZ (fail-closed). Coz: %s" % (h["kolon"], h["sebep"], h["coz"]))
    for kolon in acik:
        satirlar.append(
            "KAPSAM ACIGI (%s): canli tabloda VAR ama HICBIR eksen kapsamiyor — ne hash "
            "(KOLONLAR), ne TURETILMIS_KAYIT, ne GEREKCELI EKSEN_DISI. Bu kolon bugun "
            "sessizce bayatlayabilir. Coz: kolonu uc kumeden BIRINE yaz (d1-sync.py)."
            % kolon)
    return satirlar


def durum_uyumlu(d1_sayisi, urunler_benzersiz):
    """--durum FAIL-LOUD teyidi: D1 satir sayisi urunler.json'daki BENZERSIZ id sayisina
    ESIT mi? SAF fonksiyon (D1'e/dosyaya DOKUNMAZ) -> birim testi burayi cagirir, wrangler
    gerekmez. d1_sayisi None ise (D1 okunamadi / COUNT None dondu) UYUMSUZ say = fail-loud.
    NEDEN benzersiz: sync id'ye gore dedup eder (diff_plan 'gorulen'); D1'de her benzersiz id
    tam 1 satir olur, dolayisiyla dogru invariant D1 COUNT(*) == benzersiz id sayisi."""
    if d1_sayisi is None:
        return False
    try:
        return int(d1_sayisi) == int(urunler_benzersiz)
    except (TypeError, ValueError):
        return False


def sayac_uyumlu(d1_sayisi, senkron_urun_sayisi):
    """K237 (20 Agu) FAIL-LOUD teyidi: senkron.urun_sayisi, D1'in GERCEK COUNT(*)'una
    ESIT mi? SAF fonksiyon (D1'e/dosyaya DOKUNMAZ) -> birim testi burayi cagirir.

    NEDEN GEREKLI: senkron.urun_sayisi YALNIZ gercek bir YAZMA olunca tazelenir (bkz. V55e:
    yazma bayatlik/OLCULEMEDI yuzunden atlanirsa sayaç BILEREK eski degerde KALIR — "sahte
    damga yok"). Bu dogru bir korumaydi AMA --durum bu sayaci hic OKUMUYOR/KIYASLAMIYORDU:
    'D1 urun sayisi: N' satiri her zaman TAZE SELECT COUNT(*)'tan geliyordu, 'urun_sayisi = X'
    satiri ise senkron tablosundan HAM BASILIYORDU — ikisi arasinda hicbir kiyas yoktu. D1'in
    gercek satir sayisi (baska bir yazma yolundan, ya da parca-parca yazan bir kosumun sayaç
    adimina VARMADAN kesilmesinden) senkron sayacindan SESSIZCE ayrisabiliyordu (K237: D1=
    29602, urun_sayisi=29573 — fark, o gun D1'e giren ama sayilmamis 29 Seat urunuydu).
    senkron_urun_sayisi None ise (satir hic YOK) UYUMSUZ say = fail-loud."""
    if d1_sayisi is None or senkron_urun_sayisi is None:
        return False
    try:
        return int(d1_sayisi) == int(senkron_urun_sayisi)
    except (TypeError, ValueError):
        return False


def sayac_onar():
    """K237 §3 (20 Agu) — sayaci "yazma olduysa" KOLUNDAN KOPAR: D1'in KENDISINDEN turet.

    OLCULEN KUSUR: `senkron.urun_sayisi` YALNIZ urun yazan bir kosumun SONUNDAKI adimda
    (asagida, `INSERT INTO senkron ... 'urun_sayisi'`) tazeleniyordu. O adima VARMADAN
    kesilen bir kosum satirlari D1'e birakip sayaci ESKI degerde birakir (K237: D1=29602,
    sayac=29573). Sonraki kosumlar "degisiklik yok" koluna dustugu icin sayac KENDILIGINDEN
    ONARILAMIYORDU — drift ancak ELLE tam senkronla kapaniyordu. Bu govde o kolu kapatir.

    🔴 YAZILAN DEGER AGACTAN DEGIL D1'DEN OKUNUR (sahte damga yasagi, V55e sinifi): buraya
    yazilan sayi `len(gorulen)` (agacin IDDIASI) DEGIL, D1'in kendi `SELECT COUNT(*)`'udur.
    Bayat bir agac bile bu koldan D1'e YANLIS bir sayi yazamaz — yazilan sey D1'in O ANDAKI
    GERCEGIDIR. DURUSTLUK NOTU: bu kola yalniz "yazacak is YOK" halinde gelinir, yani o anda
    D1 id kumesi ile agacinki ZATEN ESITTIR (fark olsa `yeni`/`silinen` dolardi) — dolayisiyla
    iki kaynak bu kolda PROVABLY ayni sayiyi verir ve "D1'den okuyorum" secimi DAVRANISLA
    olculebilen bir iddia DEGIL, guvenlik payidir. Olculebilen iddia sudur: bayat sayac
    ONARILIR (V33e) ve sayac dogruyken TEK BIR YAZMA BILE yapilmaz (V12/V59/V33f).

    V55e BOZULMAZ: bayat/OLCULEMEDI kolunda sahte damga yasagi YAZMA yolundadir; o yol
    bayatlik kapisindan doner ve buraya HIC gelmez.

    MALIYET: sayac zaten dogruysa 0 yazma (yalniz 2 SELECT). Olculemezse (D1 okunamadi /
    COUNT None) SESSIZCE gecmez ama kosumu de kirmiziya cevirmez — yazmayan bir kosumun
    hukmu `--durum`'un SAYAC EKSENINE aittir (fail-loud orada, K237 ②).

    Doner: True = sayac FIILEN onarildi · False = onarim gerekmedi ya da OLCULEMEDI."""
    try:
        r = sorgu("SELECT COUNT(*) AS n FROM urunler")
        n = ((r[0].get("results") or [{}])[0] or {}).get("n")
        r = sorgu("SELECT anahtar, deger FROM senkron")
        satirlar = (r[0].get("results") or []) if r else []
    except SystemExit as e:
        print("  (SAYAC ONARIMI OLCULEMEDI: D1 sorgusu dustu — %s)" % (e.code,))
        return False
    except Exception as e:                                            # noqa: BLE001
        print("  (SAYAC ONARIMI OLCULEMEDI: %s)" % e)
        return False
    if n is None:
        print("  (SAYAC ONARIMI OLCULEMEDI: D1 COUNT(*) okunamadi)")
        return False
    mevcut = next((s.get("deger") for s in satirlar
                   if s.get("anahtar") == "urun_sayisi"), None)
    if sayac_uyumlu(n, mevcut):
        return False                       # zaten dogru -> HIC yazma (maliyet ekseni)
    if _dagitik_kilit_token:
        dagitik_kilit_yenile(_dagitik_kilit_token)
    dosya_calistir(
        "INSERT INTO senkron (anahtar,deger) VALUES ('urun_sayisi',%s) "
        "ON CONFLICT(anahtar) DO UPDATE SET deger=excluded.deger;" % q(str(n)))
    print("  SAYAC ONARILDI: senkron.urun_sayisi %s -> %s (kaynak: D1 gercek COUNT(*))"
          % (mevcut, n))
    return True


# ═══════════════════════════════════════════════════════════════════════════════
# KENDINI TEST — OFFLINE kabul testi (canli D1'e / aga / urunler.json'a DOKUNMAZ)
# ═══════════════════════════════════════════════════════════════════════════════
# TASARIM: sahte bir "wrangler" YAZMAK YERINE gercek bir SQLite (bellek ici) kullanilir —
# d1-sync'in urettigi SQL zaten SQLite lehcesidir, boylece test EDILEN sey aracin GERCEK
# ifadeleridir (metin eslemesi degil). Iki uc degistirilir:
#   sorgu()          -> sqlite SELECT/PRAGMA (wrangler bicimli sonuc dondurur)
#   dosya_calistir() -> sqlite executescript  ... VEYA `dusur` fikstruyle: ifadeleri
#                       UYGULAMADAN "5 satir yazildi" RAPORLAR = 31 Tem'in SESSIZ ARIZASI.
# Her yeni iddia icin POZITIF ve NEGATIF vaka AYRI AYRI kosar; yanlis-pozitif nobeti
# (degisiklik yok / normal parti) ayri iki vakadir — bu arac pre-push hook'unda kosuyor,
# yanlis-pozitif TUM mimarlarin push'unu kirar.
_KT_SEMA = """
CREATE TABLE urunler (
  rid INTEGER PRIMARY KEY,
  id TEXT NOT NULL UNIQUE,
  hash TEXT NOT NULL,
  seq NUMERIC NOT NULL,
  baslik TEXT NOT NULL DEFAULT '',
  kategori TEXT NOT NULL DEFAULT '',
  marka TEXT NOT NULL DEFAULT '[]',
  fiyat TEXT NOT NULL DEFAULT '',
  gorsel TEXT,
  parametrik INTEGER NOT NULL DEFAULT 0,
  hs TEXT NOT NULL DEFAULT '',
  aciklama TEXT NOT NULL DEFAULT '',
  ege TEXT NOT NULL DEFAULT '',
  hs_baslik TEXT NOT NULL DEFAULT '',
  hs_baslik_kok TEXT NOT NULL DEFAULT '',
  hs_govde TEXT NOT NULL DEFAULT '',
  hs_govde_kok TEXT NOT NULL DEFAULT '',
  baski TEXT NOT NULL DEFAULT '',
  taban_fiyat INTEGER NOT NULL DEFAULT 0,
  konfigur TEXT NOT NULL DEFAULT '',
  yayinda INTEGER NOT NULL DEFAULT 0,
  release_id TEXT NOT NULL DEFAULT '',
  tur TEXT NOT NULL DEFAULT '',
  stokta INTEGER NOT NULL DEFAULT -1,
  altkategori TEXT NOT NULL DEFAULT '',
  uyum TEXT NOT NULL DEFAULT '[]',
  marka_kanon TEXT NOT NULL DEFAULT '[]',
  model_kanon TEXT NOT NULL DEFAULT '[]',
  marka_arama TEXT NOT NULL DEFAULT '[]',
  tavsiye_filament TEXT NOT NULL DEFAULT '[]',
  boy_secenekleri TEXT NOT NULL DEFAULT '[]',
  boy_etiketi TEXT NOT NULL DEFAULT ''
);
CREATE TABLE senkron (anahtar TEXT PRIMARY KEY, deger TEXT NOT NULL);
"""
# 🔴 IKIZ TANIM UYARISI: yukaridaki fikstur semasi tools/d1-sema.sql'in ELLE tutulan
# kopyasidir (offline sqlite icin; gercek dosyada FTS5 trigram sanal tablosu ve tetikleyiciler
# var, sqlite3 modulunde tokenize='trigram' her derlemede yok). Kopya ORIJINALDEN AYRISIRSA
# bu kabul testi YESIL yanarken canli D1 baska bir semayla kosar. Ayrisma
# tools/stok-d1-kapisi.py C EKSENI tarafindan olculur (urunler tablosunun kolon KUMESI
# d1-sema.sql + GOC_KOLON ile birebir olmali).


def _kt_urun(uid, kategori="Oyun/Hobi", baslik=None):
    return {"id": uid, "baslik": baslik or ("Urun %s" % uid), "kategori": kategori,
            "marka": [], "fiyat": "100 TL",
            "gorseller": ["https://media.example/%s-1.jpg" % uid],
            "aciklama": "aciklama %s" % uid}


def _kt_kos(conn, urunler, argv, dusur=None, oku_patlat=False, tabanlar=None,
            bayatlik="UC", kok=None, turetilmis=None):
    """d1-sync'i OFFLINE kosar. Doner: (cikis_kodu, cikti_metni, sayac).
    dusur(sql, sayac) -> True ise o yazma UYGULANMAZ ama BASARI raporlanir (sessiz ariza).
    oku_patlat -> geri-okuma sorgusu istisna atar (OLCULEMEDI yolu).
    bayatlik -> bayatlik_olc()'un dondurecegi durum ("UC"/"BAYAT"/"OLCULEMEDI"); AG YOK.
       sayac["bayatlik"] kac kez olculdugunu tutar (maliyet ekseni: yazma yoksa 0 olmali).
    kok -> verilirse GERCEK bayatlik_olc() o git agacinda kosar (stub YOK) ve KOK oraya
       ayarlanir; uctan uca (git soyagaci + senkron) olcum icin.
    turetilmis -> TURETILMIS_KAYIT yerine gecen FIKSTUR defteri.
       🔴 NEDEN GEREKLI: gercek kayit defteri KATALOG OLCEGINDE calisir — 3 urunluk
       fiksturde `model_kanon` "kova evreni BOS" der ve `taban_fiyat` semasi bu harness'ta
       BILEREK yok edilmistir (JEN_URUN_DIR yok-dizin). Ikisi de DOGRU sekilde OLCULEMEDI
       yakar; yani fikstur verilmezse --durum senaryolari fiksturden dogan bir kirmiziyla
       kosardi. Defter fiksturlenince EKSEN MAKINESI (sqlite'tan GERCEK SELECT ile) uctan
       uca olculur; URETICI GOVDELERIN kendisi tools/d1-sync-durum-test.py'de gercek
       koduyla olculur."""
    import contextlib
    import io
    import sqlite3

    sayac = {"yazma": 0, "okuma": 0, "dusurulen": 0, "geri_okuma": 0, "bayatlik": 0}

    def _bayatlik():
        sayac["bayatlik"] += 1
        return {"durum": bayatlik, "sebep": "sentetik fikstur (%s)" % bayatlik,
                "head": "a" * 40, "uzak": "b" * 40}

    def _sorgu(sql):
        sayac["okuma"] += 1
        if "WHERE id IN (" in sql:
            sayac["geri_okuma"] += 1
            if oku_patlat:
                raise RuntimeError("sentetik geri-okuma arizasi (ag/wrangler)")
        satirlar = [dict(r) for r in conn.execute(sql).fetchall()]
        return [{"results": satirlar,
                 "meta": {"rows_read": len(satirlar), "rows_written": 0}}]

    def _dosya_calistir(sql_metin):
        # IFADE IFADE uygulanir (d1-sync ifadeleri '\n' ile birlestirir) -> fikstur TEK BIR
        # URUNUN yazmasini dusurebilir. Bu, "geri-okuma orneklem aliyor mu" iddiasini
        # olculebilir kilar (bkz. V34): 30 urunluk partide yalniz 1'i kaybolur.
        sayac["yazma"] += 1
        yaz = 0
        for satir in [x for x in sql_metin.split("\n") if x.strip()]:
            if dusur and dusur(satir, sayac):
                sayac["dusurulen"] += 1
                yaz += 5           # SAHTE BASARI: yazmadi ama "5 satir yazdim" dedi
                continue
            once = conn.total_changes
            conn.executescript(satir)
            yaz += conn.total_changes - once
        return yaz, 0

    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False,
                                     encoding="utf-8") as f:
        json.dump(urunler, f)
        yol = f.name
    g = globals()
    eski = {k: g[k] for k in ("sorgu", "dosya_calistir", "URUNLER", "KAYNAKLAR",
                              "JEN_URUN_DIR", "taban_fiyat_haritasi", "bayatlik_olc",
                              "KOK", "TURETILMIS_KAYIT")}
    eski_argv = sys.argv
    tampon = io.StringIO()
    try:
        g["sorgu"] = _sorgu
        g["dosya_calistir"] = _dosya_calistir
        if kok is None:
            g["bayatlik_olc"] = _bayatlik  # AG YOK: kapi kararini fikstur verir
        else:
            g["KOK"] = kok                 # GERCEK kapi, GERCEK git (sentetik depo)
        g["URUNLER"] = yol
        g["KAYNAKLAR"] = os.path.join(tempfile.gettempdir(), "pruvo-kt-yok.json")
        g["JEN_URUN_DIR"] = os.path.join(tempfile.gettempdir(), "pruvo-kt-yok-dizin")
        if tabanlar is not None:
            g["taban_fiyat_haritasi"] = lambda: dict(tabanlar)
        if turetilmis is not None:
            g["TURETILMIS_KAYIT"] = turetilmis
        sys.argv = ["d1-sync.py"] + argv
        kod = 0
        with contextlib.redirect_stdout(tampon):
            try:
                # Genel senkron davranisini olcer; kilit yasam dongusunun ayri kabul
                # testi vardir. Wrapper'i cagirmak sayaclara lease DDL'ini karistirir.
                _main(argumanlari_oku())
            except SystemExit as e:
                c = e.code
                if c is None or c == 0:
                    kod = 0
                elif isinstance(c, int):
                    kod = c
                else:
                    kod = 1
                    print(c)      # sys.exit(mesaj) -> mesaj ciktiya girsin (stderr yerine)
    finally:
        for k, v in eski.items():
            g[k] = v
        sys.argv = eski_argv
        os.unlink(yol)
    return kod, tampon.getvalue(), sayac


def _kt_turetilmis(hedefler=None, sebep=None):
    """TURETILMIS_KAYIT fiksturu — GERCEK kolon adlarini ve GERCEK plan govdelerini KORUR,
    yalnizca HEDEF URETICISINI fiksturler.
    hedefler = {kolon: {id: istenen deger}} · sebep = doluysa her kolon URETILEMEDI doner.
    🔴 Kolon adlari korunur: yoksa kapsam_acigi() fikstur yuzunden yanlis-pozitif yakardi
    (canli tabloda olup defterde olmayan kolonlar 'siniflandirilmamis' gorunurdu)."""
    hedefler = hedefler or {}

    def _uret(kolon):
        def _f(_urunler):
            if sebep:
                return None, sebep
            return dict(hedefler.get(kolon) or {}), None
        return _f

    return [dict(k, hedef=_uret(k["kolon"]), coz="fikstur") for k in TURETILMIS_KAYIT]


def _kt_baglan(yayinda_default=0):
    """yayinda_default: TABLO SEMASINDAKI varsayilan. 1 vermek SEMA DRIFT'ini taklit eder
    (biri DEFAULT'u degistirdi / tablo baska yoldan kuruldu). Yeni satirin taslak dogmasi
    SEMANIN DEFAULT'una DEGIL, INSERT'in acikca yazdigi degere bagli olmali."""
    import sqlite3
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.executescript(_KT_SEMA.replace("yayinda INTEGER NOT NULL DEFAULT 0",
                                        "yayinda INTEGER NOT NULL DEFAULT %d" % yayinda_default))
    # ATOMIK YAYIN indeksleri fiksture de kurulur: canli D1'de 31 Tem'den beri VARLAR
    # (kolon_goc her --sema'da idempotent kurar). Fikstur onlarsiz dogsaydi SEMA EKSENI
    # her vakada "INDEKS-YOK" derdi = fiksturden dogan YANLIS POZITIF, olculen eksen
    # (siparis gocu) da o gurultunun altinda kalirdi.
    conn.executescript("\n".join(YAYIN_INDEKS))
    return conn


def _kt_deger(conn, uid, kolon):
    r = conn.execute("SELECT %s AS v FROM urunler WHERE id=?" % kolon, (uid,)).fetchone()
    return None if r is None else r["v"]


def _kt_seyrelt(conn):
    """Fikstur tablosunun seq'lerini SEYREK hale getirir (kanonik dunyanin taklidi).

    🔴 NEDEN GEREKLI (13 Agu, olculdu): `_kt_kos` ile bootstrap edilen tablo seq'leri
    YOGUN dogar (1, 2, 3 — legacy `mseq+1` kolu). Bir sonraki kosumda dizinin SONUNA
    yeni urun eklenirse kuyruk blogunun elindeki aralik (0, 1)'dir ve orada TAM SAYI
    YOKTUR -> `diff_plan` H5 kolu HAKLI olarak fail-loud durur (`--seq-normalize` ister).
    Canli katalog normalize edilmis, yani SEYREKTIR (en dusuk seq = 1.000.000); bu yuzden
    kuyruk eklemesini FIILEN olcen fiksturler once seyreltilir. Seyreltme iddialari
    GEVSETMEZ — aksine olculmek istenen ekseni (bayatlik kapisi) seq kolunun golgesinden
    cikarir; yogun tabloda kapi HIC olculmeden once cikilir.
    K434 (5 Eki): tepe kolu artik `mseq+SEQ_ADIM` verdigi icin bootstrap zaten seyrek
    dogar; seyreltme zararsizdir (olcek x SEQ_ADIM, tam sayi + sira korunur) ve fiksturlerin
    anlamini degistirmemek icin YERINDE birakildi."""
    conn.execute("UPDATE urunler SET seq = seq * %d" % SEQ_ADIM)
    conn.commit()


def _kt_git(yol, *args):
    """Sentetik depoda git kos (kimlik + imza ayarlari sabit; kullanicinin ayarina bagli
    KALMAZ -> CI'da da yerelde de ayni davranir)."""
    p = sentetik_git(yol, *args, kimlik_ad="KT", kimlik_eposta="kt@pruvo.test",
                      ayarlar=("-c", "commit.gpgsign=false", "-c",
                                "protocol.file.allow=always"),
                      capture_output=True, text=True)
    return p.returncode, (p.stdout or "").strip()


def _kt_depo_kur(tmp, urun_sayisi=1):
    """(uzak_bare, yerel) — main dali olan bir uzak + ona bagli bir yerel checkout."""
    uzak = os.path.join(tmp, "uzak.git")
    yerel = os.path.join(tmp, "yerel")
    os.makedirs(uzak)
    _kt_git(tmp, "init", "--bare", "--quiet", uzak)
    # 🔴 HERMETIKLIK: `init --bare`in HEAD'i kosucunun `init.defaultBranch` ayarina gore
    # dogar (yerelde `main`, GitHub kosucusunda BASKA olabilir). O zaman bu bare depodan
    # `clone` yapan fikstur DOGMAMIS bir dala dusuyor ve agac "commit'siz depo" gorunuyor
    # -> V46 (sig klon) yerelde BAYAT, CI'da OLCULEMEDI veriyordu (31 Tem, yayin durdu).
    # HEAD'i ACIKCA main'e capala: fikstur artik kosucunun ayarindan BAGIMSIZ.
    _kt_git(uzak, "symbolic-ref", "HEAD", "refs/heads/main")
    os.makedirs(yerel)
    _kt_git(yerel, "init", "--quiet")
    _kt_git(yerel, "checkout", "--quiet", "-B", "main")
    _kt_git(yerel, "remote", "add", "origin", uzak)
    with open(os.path.join(yerel, "urunler.json"), "w", encoding="utf-8") as f:
        json.dump([_kt_urun("u%02d" % i) for i in range(urun_sayisi)], f)
    _kt_git(yerel, "add", "-A")
    _kt_git(yerel, "commit", "--quiet", "-m", "taban")
    _kt_git(yerel, "push", "--quiet", "origin", "main")
    return uzak, yerel


# ── GOC INDEKSI FIKSTURU (sema ekseni) ────────────────────────────────────────────
# Gercek `siparisler` tablosunun BU TEST icin gereken en kucuk hali. kanal/dis_no kolonlari
# BILEREK burada YOK: goc penceresinin iki yakasi (kolon yok / kolon var) ayri ayri
# olculebilsin diye ALTER ile eklenir — canli gocun izledigi sirayla.
_KT_SIPARIS_SEMA = """
CREATE TABLE siparisler (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  siparis_no TEXT NOT NULL UNIQUE,
  tarih TEXT NOT NULL,
  durum TEXT NOT NULL DEFAULT 'bekliyor',
  tutar_kurus INTEGER NOT NULL,
  urunler TEXT NOT NULL
);
"""
_KT_SIPARIS_ALTER = [
    "ALTER TABLE siparisler ADD COLUMN kanal TEXT NOT NULL DEFAULT 'site';",
    "ALTER TABLE siparisler ADD COLUMN dis_no TEXT NOT NULL DEFAULT '';",
]


def _kt_goc_conn(kanal_kolonu=True, yarim=False, ikiz=0, indeks=False,
                 reklam=False, reklam_yarim=False):
    """Goc fiksturu. kanal_kolonu: iki kolon da eklenmis mi · yarim: YALNIZ kanal eklendi
    (ALTER'lar yarida kaldi) · ikiz: ayni (kanal,dis_no) ile kac FAZLA satir · indeks:
    kismi UNIQUE indeks ONCEDEN kurulu mu · reklam/reklam_yarim: reklam_ref_gclid
    tablosu V75 HAL ayrimi icin kurulsun mu (tam ya da yalnizca 'ref' kolonuyla)."""
    conn = _kt_baglan()
    conn.executescript(_KT_SIPARIS_SEMA)
    if yarim:
        conn.executescript(_KT_SIPARIS_ALTER[0])
    elif kanal_kolonu:
        conn.executescript("\n".join(_KT_SIPARIS_ALTER))
    for i in range(1 + ikiz):
        if kanal_kolonu and not yarim:
            conn.execute("INSERT INTO siparisler (siparis_no,tarih,tutar_kurus,urunler,"
                         "kanal,dis_no) VALUES (?,?,?,?,?,?)",
                         ("PR-%03d" % i, "2026-07-25T10:00:00Z", 1000, "[]",
                          "whatsapp", "WA-1"))
        else:
            conn.execute("INSERT INTO siparisler (siparis_no,tarih,tutar_kurus,urunler)"
                         " VALUES (?,?,?,?)",
                         ("PR-%03d" % i, "2026-07-25T10:00:00Z", 1000, "[]"))
    if reklam_yarim:
        conn.executescript(
            "CREATE TABLE IF NOT EXISTS reklam_ref_gclid (ref TEXT PRIMARY KEY);")
    elif reklam or indeks:
        # V75b/c fiksturu: son goc indeksi reklam_ref_gclid tablosuna; fiksturde
        # siparisler disinda bu tablo yoksa CREATE INDEX patlar. Tablo en kucuk
        # haliyle once kurulur (kanonik semayla ayni kolonlar, test sadece
        # indeks varligini olcer).
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS reklam_ref_gclid (
              ref        TEXT PRIMARY KEY,
              gclid      TEXT,
              gbraid     TEXT,
              wbraid     TEXT,
              grup       TEXT,
              src        TEXT,
              ts         INTEGER,
              created_at INTEGER
            );
        """)
    if indeks:
        # K99 oncecesi: tek "son goc indeksi" vardi; K99 sonrasi GOC_INDEKS'in SONUNDA
        # reklam_ref_gclid indeksi var. V75c/d VEYA V79c/e2 fiksturu HEM siparisler indeksini
        # (KOLON VAR + INDEKS VAR halini gostermek icin) HEM reklam_ref_gclid indeksini
        # kurmak ister. Tablo adindan sec — konum kayan GOC_INDEKS'e bagimliligi
        # ortadan kaldirir.
        for ix in GOC_INDEKS:
            if ix["tablo"] == "siparisler" or ix["tablo"] == "reklam_ref_gclid":
                conn.executescript(ix["sql"])
    conn.commit()
    return conn


def _kt_goc_kos(conn, fn):
    """sorgu/dosya_calistir uclarini sqlite'a baglayip fn'i kos. (kod, cikti, sonuc).
    dosya_calistir URETIMDEKI gibi davranir: SQL duserse wrangler rc!=0 -> SystemExit."""
    import contextlib
    import io
    import sqlite3

    def _sorgu(sql):
        satirlar = [dict(r) for r in conn.execute(sql).fetchall()]
        return [{"results": satirlar, "meta": {"rows_read": len(satirlar),
                                               "rows_written": 0}}]

    def _dosya_calistir(sql_metin):
        yaz = 0
        for satir in [x for x in sql_metin.split("\n") if x.strip()]:
            once = conn.total_changes
            try:
                conn.executescript(satir)
            except sqlite3.Error as e:
                sys.exit("wrangler SIFIR-DISI cikti (rc=1): %s" % e)
            yaz += conn.total_changes - once
        return yaz, 0

    g = globals()
    eski = {k: g[k] for k in ("sorgu", "dosya_calistir")}
    tampon = io.StringIO()
    kod, sonuc = 0, None
    try:
        g["sorgu"], g["dosya_calistir"] = _sorgu, _dosya_calistir
        with contextlib.redirect_stdout(tampon):
            try:
                sonuc = fn()
            except SystemExit as e:
                c = e.code
                kod = 0 if c in (None, 0) else (c if isinstance(c, int) else 1)
                if not isinstance(c, int) and c is not None:
                    print(c)
    finally:
        for k, v in eski.items():
            g[k] = v
    return kod, tampon.getvalue(), sonuc


def _kt_sema_kos(conn):
    """GERCEK `--sema` yolunu (main) kos. SEMA dosyasi zararsiz bir DDL'e capalanir:
    olculen sey KOLON GOCU + INDEKS TEYIDI (fikstur sqlite'inda FTS5 sanal tablosu yok)."""
    with tempfile.NamedTemporaryFile("w", suffix=".sql", delete=False,
                                     encoding="utf-8") as f:
        f.write("CREATE TABLE IF NOT EXISTS senkron "
                "(anahtar TEXT PRIMARY KEY, deger TEXT NOT NULL);\n")
        yol = f.name
    g = globals()
    eski_sema, eski_argv = g["SEMA"], sys.argv
    try:
        g["SEMA"] = yol
        sys.argv = ["d1-sync.py", "--sema"]
        return _kt_goc_kos(conn, lambda: _main(argumanlari_oku()))
    finally:
        g["SEMA"], sys.argv = eski_sema, eski_argv
        os.unlink(yol)


def _kt_durum_kos(conn):
    """`--durum --hizli`i OFFLINE kos (sayi ekseni TUTAR; olculen sey SEMA EKSENI)."""
    conn.execute("INSERT INTO urunler (id,hash,seq) VALUES ('u1','h',1)")
    conn.execute("INSERT INTO senkron (anahtar,deger) VALUES ('urun_sayisi','1')")
    conn.commit()
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False,
                                     encoding="utf-8") as f:
        json.dump([_kt_urun("u1")], f)
        yol = f.name
    g = globals()
    eski_u, eski_argv = g["URUNLER"], sys.argv
    try:
        g["URUNLER"] = yol
        sys.argv = ["d1-sync.py", "--durum", "--hizli"]
        return _kt_goc_kos(conn, lambda: _main(argumanlari_oku()))
    finally:
        g["URUNLER"], sys.argv = eski_u, eski_argv
        os.unlink(yol)


def _kt_indeks_adlari(conn):
    return {r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='index' AND name NOT LIKE 'sqlite_%'")}


def _kt_siparis_sayisi(conn):
    return conn.execute("SELECT COUNT(*) FROM siparisler").fetchone()[0]


def _kt_bayatlik(yol):
    """bayatlik_olc()'u GERCEK git ile, verilen agacta kostur (AG YOK: uzak = yerel dizin)."""
    g = globals()
    eski = g["KOK"]
    try:
        g["KOK"] = yol
        return bayatlik_olc()
    finally:
        g["KOK"] = eski


def kendini_test():
    """Doner: 0 (tum vakalar gecti) / 1 (en az bir vaka kaldi)."""
    globals()["KAYNAK_SHA"] = None      # fiksturler kendi agacini olcer, secilen kaynagi degil
    gecen, kalan = [0], [0]

    def dogrula(ad, kosul, detay=""):
        if kosul:
            gecen[0] += 1
            print("  GECTI  " + ad)
        else:
            kalan[0] += 1
            print("  KALDI  " + ad + ((" — " + str(detay)[:400]) if detay else ""))

    print("d1-sync KENDINI TEST (offline sqlite fikstur; canli D1'e DOKUNULMAZ)")

    # ── 🔴 KILIT DUZLEMI IZOLASYONU (4 Eyl 2026) ──────────────────────────────────
    # Bu batarya `wrangler()`i UCTAN UCA cagirir (govdeye kacis YOK), dolayisiyla TEK
    # UCUS flock'u GERCEKTEN alinir. CANLI depo config'i kilitlenirse batarya makine
    # genelindeki bir yarisa baglanir: mesru bir pre-push yazicisi ucustayken
    # `--kendini-test` ya 480 sn bekler ya MESGUL diye duser — ustelik V73'un sahte
    # `time.sleep`i devredeyken bekleme dongusu GERCEKTEN uyumaz (mesgul dongu).
    # Bu yuzden kilit BU BATARYAYA AIT gecici bir inode'a CIVILENIR. Kilidin kendisi
    # DEVRE DISI BIRAKILMAZ — V86 onun hala alindigini VE birakildigini olcer; degisen
    # tek sey hangi dosyanin kilitlendigidir.
    # NOT: `shutil` bu fonksiyonun ILERISINDE (bayatlik bolumu) yeniden import ediliyor
    # ve bu, adi TUM fonksiyon govdesinde YEREL yapiyor; o satirdan ONCEKI her kullanim
    # `UnboundLocalError` verir. Bu yuzden burada takma ad kullanilir.
    import atexit as _atexit
    import contextlib as _ctx
    import io as _io
    import shutil as _shutil
    # 🔴 CANLI YOL TOLERANSLI COZULUR — `yazici_kilit_yolu()` ILE DEGIL. Sebep olculdu:
    # komsu mutasyon bataryalari (`d1-sync-durum-mutasyon.py`) bu bataryayi `.git`i
    # OLMAYAN bir AYNA kokte kosturur. Fail-closed cagri orada tum bataryayi bastan
    # oldururdu (0 iddia) ve mutasyon surucusu "mutant ULASMADI" gorurdu — koruma,
    # korudugu olcumu durdururdu ([[koruma-kurali-korudugunu-durdurur]]). Bu duzlemde
    # CANLI kilit diye bir sey YOKTUR; `None` mesru bir haldir.
    try:
        _canli_ortak = _ortak_git_dizini(KOK)
    except OSError:
        _canli_ortak = None
    _canli_kilit = os.path.join(_canli_ortak, "config") if _canli_ortak else None
    if _canli_kilit and not os.path.isfile(_canli_kilit):
        _canli_kilit = None
    _kt_kilit_dizin = tempfile.mkdtemp(prefix="pruvo-d1-kt-kilit-")
    _atexit.register(_shutil.rmtree, _kt_kilit_dizin, ignore_errors=True)
    _kt_kilit = os.path.join(_kt_kilit_dizin, "config")
    with open(_kt_kilit, "w", encoding="utf-8") as _kf:
        _kf.write("# d1-sync --kendini-test kilit fiksturu\n")
    _KILIT_YOLU_ONBELLEK[0] = _kt_kilit
    # Kapi CIVILEMENIN TUTTUGUNU olcer (canli yolla kiyas DEGIL — canli yol bu duzlemde
    # yok olabilir). Tutmadiysa batarya CANLI depo inode'unu kilitleyebilirdi: fail-closed.
    if yazici_kilit_yolu() != _kt_kilit:
        sys.exit("!! KENDINI-TEST KILIT IZOLASYONU KURULAMADI (etkin=%s, beklenen=%s) — "
                 "batarya CANLI depo inode'unu kilitleyebilirdi, fail-closed."
                 % (yazici_kilit_yolu(), _kt_kilit))

    # ── SAF BIRIM: karsilastirma cekirdegi ────────────────────────────────────────
    b = {"x": {"alanlar": {"hash": "H1", "kategori": "Tamirat"}, "sql": []}}
    dogrula("V1 SAF: alanlar birebir -> fark YOK",
            beklenti_karsilastir(b, {"x": {"hash": "H1", "kategori": "Tamirat"}}) == [])
    f = beklenti_karsilastir(b, {"x": {"hash": "H0", "kategori": "Oyun/Hobi"}})
    dogrula("V2 SAF: iki alan bayat -> 2 fark (kolon adlariyla)",
            [x[1] for x in f] == ["hash", "kategori"], f)
    dogrula("V3 SAF: satir HIC YOK -> '<satir>' farki",
            beklenti_karsilastir(b, {}) == [("x", "<satir>", "VAR", "SATIR YOK")])
    bs = {"x": {"alanlar": None, "sql": []}}
    dogrula("V4 SAF: silinmesi gereken satir HALA VAR -> fark",
            beklenti_karsilastir(bs, {"x": {"hash": "H"}}) ==
            [("x", "<satir>", "SILINMIS", "HALA VAR")])
    dogrula("V5 SAF: silinen satir gercekten yok -> fark YOK",
            beklenti_karsilastir(bs, {}) == [])
    bt = {"x": {"alanlar": {"taban_fiyat": 700}, "sql": []}}
    dogrula("V6 SAF (YANLIS-POZITIF NOBETI): taban_fiyat '700' (metin) == 700 (int)",
            beklenti_karsilastir(bt, {"x": {"taban_fiyat": "700"}}) == [])

    # ── SAF BIRIM: izleme kaydi (beklenti SQL'in URETILDIGI yerde dogar) ──────────
    iz = []
    u = _kt_urun("a", "Tamirat")
    diff_plan([u], {}, {"a": "PLA 0.2mm"}, True, 0, {}, iz)
    dogrula("V7 IZ: yeni urun -> hash+baslik+kategori+baski+tur+stokta beklentisi kaydedilir",
            len(iz) == 1
            and set(iz[0]["alanlar"]) == {"hash", "baslik", "kategori", "baski",
                                          "tur", "stokta"}
            and iz[0]["alanlar"]["kategori"] == "Tamirat", iz)
    # TICARI HAL geri-okumasi: `stokta` alani OLMAYAN urun -1 (BILINMIYOR) beklentisi
    # uretmeli — 0 (STOKTA DEGIL) DEGIL. Ikisi karisirsa katalogun tamami "tukendi" olur.
    dogrula("V7b IZ: `stokta` alani YOK -> beklenti -1 (BILINMIYOR), tur '' (ozel uretim)",
            iz[0]["alanlar"]["stokta"] == -1 and iz[0]["alanlar"]["tur"] == "", iz)
    iz2 = []
    diff_plan([u], {"a": ("ESKIHASH", "")}, {}, False, 1, {"a": 1}, iz2)
    dogrula("V8 IZ: DEGISEN satirda baski beklentiye GIRMEZ (ON CONFLICT baski'ya dokunmaz)",
            len(iz2) == 1 and "baski" not in iz2[0]["alanlar"], iz2)
    iz3 = []
    taban_plan([u], {"a": 700}, {}, iz3)
    sema_plan("konfigur", [u], {"a": '{"x":1}'}, {}, iz3)
    dogrula("V9 IZ: taban_plan + sema_plan hedefli UPDATE'leri de kaydeder",
            [sorted(k["alanlar"]) for k in iz3] == [["taban_fiyat"], ["konfigur"]], iz3)

    # ── DAVRANIS: POZITIF yol ─────────────────────────────────────────────────────
    conn = _kt_baglan()
    urunler = [_kt_urun("a"), _kt_urun("b"), _kt_urun("c")]
    kod, cikti, sayac = _kt_kos(conn, urunler, [])
    dogrula("V10 POZITIF: 3 yeni urun yazildi -> exit 0 + GERI-OKUMA DOGRULANDI",
            kod == 0 and "GERI-OKUMA DOGRULANDI" in cikti, cikti[-300:])
    dogrula("V11 POZITIF: geri-okuma FIILEN kosuldu (sorgu sayisi > 0)",
            sayac["geri_okuma"] >= 1, sayac)

    # YANLIS-POZITIF NOBETI 1/2 — degisiklik yok
    kod, cikti, sayac = _kt_kos(conn, urunler, [])
    dogrula("V12 YANLIS-POZITIF NOBETI: degisiklik yok -> exit 0, HIC yazma, HIC geri-okuma",
            kod == 0 and sayac["yazma"] == 0 and sayac["geri_okuma"] == 0
            and "degisiklik yok" in cikti, (kod, sayac))

    # YANLIS-POZITIF NOBETI 2/2 — normal parti (30 yeni + 1 alan degisimi)
    parti = [_kt_urun("p%02d" % i) for i in range(30)] + urunler
    parti[-3] = _kt_urun("a", "Tamirat")
    kod, cikti, sayac = _kt_kos(conn, parti, [])
    dogrula("V13 YANLIS-POZITIF NOBETI: normal parti (30 yeni + 1 alan degisimi) -> exit 0",
            kod == 0 and "GERI-OKUMA DOGRULANDI" in cikti, cikti[-300:])
    dogrula("V14 POZITIF: alan degisimi D1'e FIILEN islendi (kategori=Tamirat)",
            _kt_deger(conn, "a", "kategori") == "Tamirat", _kt_deger(conn, "a", "kategori"))

    # ── DAVRANIS: NEGATIF yol — sahte "yazildi" ───────────────────────────────────
    conn2 = _kt_baglan()
    dus_hep = lambda sql, s: "INSERT INTO urunler" in sql or "UPDATE urunler" in sql
    kod, cikti, sayac = _kt_kos(conn2, urunler, [], dusur=dus_hep)
    dogrula("V15 NEGATIF: yazma SESSIZCE dustu ama 'yazildi' denildi -> sifir-disi",
            kod != 0 and "DOGRULANAMADI" in cikti, (kod, cikti[-300:]))
    dogrula("V16 NEGATIF: mesaj SATIR YOK'u id ile gosteriyor",
            "SATIR YOK" in cikti and " a . <satir>" in cikti.replace("- a .", " a ."),
            cikti[-500:])

    # 🔴 31 TEM VAKASININ BIREBIR FIKSTURU: satir VAR, ALAN eski kaldi.
    conn3 = _kt_baglan()
    kod, _, _ = _kt_kos(conn3, urunler, [])                       # once saglikli senkron
    bozuk = [_kt_urun("a", "Tamirat"), urunler[1], urunler[2]]    # kategori degisti
    kod, cikti, sayac = _kt_kos(conn3, bozuk, [], dusur=dus_hep)
    dogrula("V17 NEGATIF (31 TEM FIKSTURU): satir VAR + alan ESKI -> sifir-disi",
            kod != 0 and "DOGRULANAMADI" in cikti, (kod, cikti[-400:]))
    dogrula("V18 NEGATIF (31 TEM FIKSTURU): mesajda kolon + beklenen/bulunan var",
            "kategori" in cikti and "'Tamirat'" in cikti and "'Oyun/Hobi'" in cikti,
            cikti[-400:])
    dogrula("V19 NEGATIF: satir VARLIGI korunuyor (varlik kontrolu TEK BASINA yakalamazdi)",
            _kt_deger(conn3, "a", "kategori") == "Oyun/Hobi",
            _kt_deger(conn3, "a", "kategori"))

    # ── YENIDEN DENEME (aralikli ariza) ───────────────────────────────────────────
    conn4 = _kt_baglan()

    def dus_ilk(sql, s):
        return s["yazma"] == 1 and "INSERT INTO urunler" in sql

    kod, cikti, sayac = _kt_kos(conn4, urunler, [], dusur=dus_ilk)
    dogrula("V20 RETRY POZITIF: 1. yazma kacti, 2. deneme tuttu -> exit 0",
            kod == 0 and "2. turda" in cikti, (kod, cikti[-400:]))
    dogrula("V21 RETRY POZITIF: yeniden deneme ciktida BASILIYOR (sessiz degil)",
            "yeniden deneme:" in cikti, cikti[-400:])
    dogrula("V22 RETRY POZITIF: satirlar gercekten D1'e girdi",
            _kt_deger(conn4, "a", "hash") is not None)

    conn5 = _kt_baglan()
    kod, cikti, sayac = _kt_kos(conn5, urunler, [], dusur=dus_hep)
    dogrula("V23 RETRY TUKENIR: iki deneme de kacti -> sifir-disi, SONSUZ DONGU YOK",
            kod != 0 and sayac["yazma"] <= 4, (kod, sayac))

    # ── SILME ekseni ──────────────────────────────────────────────────────────────
    conn6 = _kt_baglan()
    _kt_kos(conn6, urunler, [])
    kod, cikti, _ = _kt_kos(conn6, urunler[:2], [])
    dogrula("V24 SILME POZITIF: silinen satir gercekten gitti -> exit 0",
            kod == 0 and _kt_deger(conn6, "c", "hash") is None, (kod, cikti[-300:]))
    conn7 = _kt_baglan()
    _kt_kos(conn7, urunler, [])
    kod, cikti, _ = _kt_kos(conn7, urunler[:2], [],
                            dusur=lambda sql, s: "DELETE FROM urunler" in sql)
    dogrula("V25 SILME NEGATIF: DELETE kacti (satir duruyor) -> sifir-disi + 'HALA VAR'",
            kod != 0 and "HALA VAR" in cikti, (kod, cikti[-400:]))

    # ── HASH'E KARISMAYAN KOLON (taban_fiyat) ─────────────────────────────────────
    conn8 = _kt_baglan()
    _kt_kos(conn8, urunler, [])
    kod, cikti, _ = _kt_kos(conn8, urunler, [], tabanlar={"a": 700})
    dogrula("V26 TABAN POZITIF: hedefli taban_fiyat UPDATE'i yazildi + dogrulandi",
            kod == 0 and _kt_deger(conn8, "a", "taban_fiyat") == 700,
            (kod, _kt_deger(conn8, "a", "taban_fiyat")))
    conn9 = _kt_baglan()
    _kt_kos(conn9, urunler, [])
    kod, cikti, _ = _kt_kos(conn9, urunler, [], tabanlar={"a": 700},
                            dusur=lambda sql, s: "SET taban_fiyat" in sql)
    dogrula("V27 TABAN NEGATIF: taban_fiyat yazmasi kacti -> sifir-disi + kolon adi mesajda",
            kod != 0 and "taban_fiyat" in cikti, (kod, cikti[-400:]))

    # ── BOY/VARYANT (boy_secenekleri) — 17 Ara 2026 ───────────────────────────────
    # Odeme (Worker sepetiFiyatla) boy listesini YALNIZ bu kolondan okur: kolon bos/bayat
    # inerse Sol/Sag urunu "boy-desteklenmiyor"/"gecersiz-boy" ile 400 doner (sessiz satis
    # kaybi). Yeni boylu urun NORMAL senkron yolundan iner mi, fark degisince upsert kolonu
    # gunceller mi, yazma kacinca geri-okuma kolonu ADIYLA yakalar mi — uc eksen.
    connB = _kt_baglan()
    _kt_kos(connB, urunler, [])
    boylu = _kt_urun("boy1")
    boylu["boy_secenekleri"] = [{"etiket": "Sol"}, {"etiket": "Sağ", "fark_tl": 15}]
    kod, cikti, _ = _kt_kos(connB, urunler + [boylu], [])
    _bd = _kt_deger(connB, "boy1", "boy_secenekleri")
    dogrula("V90 BOY POZITIF: YENI boylu urun senkronla iner, kolon KANONIK "
            "(fark_tl'siz etiket 0 yazilir)",
            kod == 0 and _bd is not None and json.loads(_bd) ==
            [{"etiket": "Sol", "fark_tl": 0}, {"etiket": "Sağ", "fark_tl": 15}], (kod, _bd))
    degisen_boy = dict(boylu, boy_secenekleri=[{"etiket": "Sol", "fark_tl": 5},
                                               {"etiket": "Sağ", "fark_tl": 15}])
    kod, cikti, sayac = _kt_kos(connB, urunler + [degisen_boy], [])
    _bd = _kt_deger(connB, "boy1", "boy_secenekleri")
    dogrula("V91 BOY POZITIF: fark degisimi upsert ile kolona islenir (hash farki tetikler)",
            kod == 0 and sayac["yazma"] > 0 and _bd is not None
            and json.loads(_bd)[0]["fark_tl"] == 5, (kod, sayac, _bd))
    connB2 = _kt_baglan()
    _kt_kos(connB2, urunler + [boylu], [])
    kod, cikti, _ = _kt_kos(connB2, urunler + [degisen_boy], [], dusur=dus_hep)
    # Boy kolonu hash ile AYNI upsert ifadesinde yazilir (KOLONLAR) -> kacan boy yazimi hash
    # geri-okumasinda id ile yakalanir (uyum/tavsiye_filament ile ayni garanti; ayri SELECT yok).
    dogrula("V92 BOY NEGATIF: boy degisimini tasiyan upsert kacti -> sifir-disi + urun id'si "
            "mesajda; D1 kolonu ESKI degerde (sessiz 'yazildi' YOK)",
            kod != 0 and "boy1" in cikti
            and json.loads(_kt_deger(connB2, "boy1", "boy_secenekleri"))[0]["fark_tl"] == 0,
            (kod, cikti[-400:]))

    # ── --kuru: yazma da geri-okuma da YOK ────────────────────────────────────────
    conn10 = _kt_baglan()
    _kt_kos(conn10, urunler, [])
    kod, cikti, sayac = _kt_kos(conn10, bozuk, ["--kuru"])
    dogrula("V28 KURU: exit 0 + HIC yazma + HIC geri-okuma",
            kod == 0 and sayac["yazma"] == 0 and sayac["geri_okuma"] == 0
            and "geri-okuma da yapilmadi" in cikti, (kod, sayac))
    dogrula("V29 KURU: D1 degeri DEGISMEDI (kuru kosum yazmaz)",
            _kt_deger(conn10, "a", "kategori") == "Oyun/Hobi")

    # ── GERI-OKUMA SORGUSU PATLARSA -> OLCULEMEDI (yesil DEGIL) ───────────────────
    conn11 = _kt_baglan()
    kod, cikti, _ = _kt_kos(conn11, urunler, [], oku_patlat=True)
    dogrula("V30 OLCULEMEDI: geri-okuma sorgusu patladi -> sifir-disi + 'OLCULEMEDI'",
            kod != 0 and "OLCULEMEDI" in cikti, (kod, cikti[-400:]))

    # ── --durum ICERIK EKSENI ─────────────────────────────────────────────────────
    conn12 = _kt_baglan()
    _kt_kos(conn12, urunler, [])
    tk = _kt_turetilmis()
    kod, cikti, _ = _kt_kos(conn12, urunler, ["--durum"], turetilmis=tk)
    dogrula("V31 DURUM POZITIF: sayi + icerik ekseni uyumlu -> exit 0",
            kod == 0 and "teyit (ICERIK ekseni)" in cikti, (kod, cikti[-400:]))
    dogrula("V31b DURUM TURETILMIS POZITIF: hash-disi kolonlar guncel -> teyit satiri + exit 0",
            kod == 0 and "teyit (TURETILMIS KOLON ekseni)" in cikti, (kod, cikti[-400:]))
    dogrula("V31z SAYAC EKSENI POZITIF (K237): saglikli kosumdan sonra senkron.urun_sayisi "
            "D1 gercek sayisiyla ORTUSUR -> teyit satiri",
            kod == 0 and "teyit (SAYAC ekseni)" in cikti, (kod, cikti[-400:]))
    # 🔴 6 AGU SINIFI: SAYI tutuyor, HASH tutuyor, kolon BAYAT. Uc eksen de yesil yanardi.
    kod2, cikti2, _ = _kt_kos(conn12, urunler, ["--durum"],
                              turetilmis=_kt_turetilmis({"marka_arama": {"a": '["Honda"]'}}))
    dogrula("V31c DURUM TURETILMIS NEGATIF (6 AGU SINIFI): sayi + hash TUTUYOR ama "
            "marka_arama BAYAT -> sifir-disi + kolon adi + 'olmasi gereken'",
            kod2 != 0 and "BAYAT TURETILMIS KOLON (marka_arama)" in cikti2
            and "teyit (SAYI ekseni)" in cikti2 and "teyit (ICERIK ekseni)" in cikti2
            and "olmasi gereken" in cikti2, (kod2, cikti2[-600:]))
    kod3, cikti3, _ = _kt_kos(conn12, urunler, ["--durum"],
                              turetilmis=_kt_turetilmis(sebep="tek kaynak okunamadi"))
    dogrula("V31d DURUM TURETILMIS FAIL-CLOSED: uretici govde uretemedi -> OLCULEMEDI + "
            "sifir-disi (bilinmezlik YESIL sayilmaz)",
            kod3 != 0 and "OLCULEMEDI (marka_arama)" in cikti3, (kod3, cikti3[-500:]))
    conn12.execute("UPDATE urunler SET hash='BAYATHASH' WHERE id='a'")
    kod, cikti, _ = _kt_kos(conn12, urunler, ["--durum"], turetilmis=tk)
    dogrula("V32 DURUM NEGATIF (31 TEM SINIFI): SAYI TUTUYOR ama hash bayat -> sifir-disi",
            kod != 0 and "ICERIK EKSENI DRIFT" in cikti and "teyit (SAYI ekseni)" in cikti,
            (kod, cikti[-500:]))
    dogrula("V32b KORELME: turetilmis eksen eklendikten SONRA da 31 Tem vakasi ICERIK "
            "ekseninden yakalanir (turetilmis kolonlar GUNCEL iken)",
            kod != 0 and "teyit (TURETILMIS KOLON ekseni)" in cikti, (kod, cikti[-500:]))
    kod, cikti, _ = _kt_kos(conn12, urunler, ["--durum", "--hizli"], turetilmis=tk)
    dogrula("V33 DURUM --hizli: icerik ekseni BEYAN EDILEREK atlanir -> exit 0 + uyari",
            kod == 0 and "ICERIK EKSENI ATLANDI" in cikti, (kod, cikti[-400:]))
    dogrula("V33b DURUM --hizli: turetilmis eksen de BEYAN EDILEREK atlanir (sessiz DEGIL)",
            kod == 0 and "TURETILMIS KOLON EKSENI ATLANDI" in cikti, (kod, cikti[-400:]))

    # ── SAYAC EKSENI MUTANT (K237, 20 Agu) — senkron.urun_sayisi elle BAYATLATILIR ──
    # OLCUM ISTENEN: sayaci elle eskitince kapi bunu YAKALAMALI (kirmizi yanmali). Saglikli
    # bir kosumdan SONRA (senkron.urun_sayisi zaten D1'in gercek satir sayisiyla ortusuyor)
    # sayac satirini D1'in gercek durumundan FARKLI bir degere elle sabitliyoruz — tam K237
    # vakasi: D1 icerigi/sayisi DOGRU, yalniz senkron.urun_sayisi BAYAT.
    connSayac = _kt_baglan()
    _kt_kos(connSayac, urunler, [])
    connSayac.execute("UPDATE senkron SET deger='1' WHERE anahtar='urun_sayisi'")
    kodS, ciktiS, _ = _kt_kos(connSayac, urunler, ["--durum"], turetilmis=tk)
    dogrula("V33c SAYAC EKSENI MUTANT (K237): senkron.urun_sayisi elle bayatlatildi "
            "(D1'in gercek COUNT(*)'undan farkli) -> sifir-disi + 'SAYAC EKSENI DRIFT'",
            kodS != 0 and "SAYAC EKSENI DRIFT" in ciktiS, (kodS, ciktiS[-500:]))
    connSayac2 = _kt_baglan()
    _kt_kos(connSayac2, urunler, [])
    connSayac2.execute("DELETE FROM senkron WHERE anahtar='urun_sayisi'")
    kodS2, ciktiS2, _ = _kt_kos(connSayac2, urunler, ["--durum"], turetilmis=tk)
    dogrula("V33d SAYAC EKSENI SATIR YOK (K237): senkron.urun_sayisi satiri HIC yoksa da "
            "OLCULEMEYEN durum YESIL degil -> sifir-disi + 'SAYAC EKSENI'",
            kodS2 != 0 and "SAYAC EKSENI: senkron.urun_sayisi satiri YOK" in ciktiS2,
            (kodS2, ciktiS2[-500:]))

    # ── SAYAC ONARIMI (K237 §3, 20 Agu) — sayac "yazma olduysa" koluna BAGLI DEGIL ─
    # OLCUM ISTENEN: saglikli bir kosumdan SONRA sayac bayatlarsa, URUN degisikligi OLMAYAN
    # bir sonraki kosum ("degisiklik yok" kolu) sayaci KENDILIGINDEN onarmali. ESKI davranis:
    # o kol hicbir sey yazmadigi icin drift KALICIYDI ve ancak ELLE tam senkronla kapaniyordu.
    connOn = _kt_baglan()
    _kt_kos(connOn, urunler, [])                       # saglikli kosum -> sayac = 3
    connOn.execute("UPDATE senkron SET deger='1' WHERE anahtar='urun_sayisi'")
    kodO, ciktiO, sayacO = _kt_kos(connOn, urunler, [])
    _sayac_son = connOn.execute(
        "SELECT deger AS v FROM senkron WHERE anahtar='urun_sayisi'").fetchone()
    dogrula("V33e SAYAC ONARIMI (K237 §3): urun degisikligi YOKKEN bayat sayac D1'in "
            "gercek COUNT(*)'una ONARILDI (3) + 'SAYAC ONARILDI' basildi",
            kodO == 0 and _sayac_son is not None and _sayac_son["v"] == "3"
            and "SAYAC ONARILDI" in ciktiO,
            (kodO, _sayac_son["v"] if _sayac_son else None, ciktiO[-300:]))
    dogrula("V33e2 SAYAC ONARIMI: TEK yazma ile yapildi ve URUN yazmasi YOK "
            "('degisiklik yok' beyani ayakta)",
            sayacO["yazma"] == 1 and "degisiklik yok" in ciktiO, (sayacO, ciktiO[-300:]))
    # KONTROL: sayac DOGRUYKEN ayni kol HIC yazmaz -> onarim kolu "her kosumda yazan" bir
    # maliyet/gurultu kaynagi DEGIL. V12 bunu onarim kolu YOKKEN soyluyordu; burada kol
    # EKLENDIKTEN SONRA da gecerli oldugu AYRICA olculur (yanlis-pozitif nobeti).
    kodO2, ciktiO2, sayacO2 = _kt_kos(connOn, urunler, [])
    dogrula("V33f SAYAC ONARIMI KONTROL: sayac zaten dogru -> HIC yazma + 'SAYAC ONARILDI' "
            "BASILMAZ",
            kodO2 == 0 and sayacO2["yazma"] == 0 and "SAYAC ONARILDI" not in ciktiO2,
            (kodO2, sayacO2, ciktiO2[-300:]))
    # Satir HIC yoksa da onarilir (V33d'nin --durum'daki fail-closed hukmunun YAZMA ikizi).
    connOn2 = _kt_baglan()
    _kt_kos(connOn2, urunler, [])
    connOn2.execute("DELETE FROM senkron WHERE anahtar='urun_sayisi'")
    kodO3, ciktiO3, _ = _kt_kos(connOn2, urunler, [])
    _sayac_son2 = connOn2.execute(
        "SELECT deger AS v FROM senkron WHERE anahtar='urun_sayisi'").fetchone()
    dogrula("V33g SAYAC ONARIMI: senkron.urun_sayisi satiri HIC yokken de yazilir (3)",
            kodO3 == 0 and _sayac_son2 is not None and _sayac_son2["v"] == "3",
            (kodO3, _sayac_son2["v"] if _sayac_son2 else None, ciktiO3[-300:]))

    # ── ORNEKLEME YASAGI: 30 urunluk partide YALNIZ 1 urunun yazmasi kaybolur ────
    # Geri-okuma yazilan id kumesinin TAMAMINI dogrulamazsa (ornekleme/kisaltma) bu vaka
    # YESIL yanar ve tek urun sessizce bayat kalir.
    conn13 = _kt_baglan()
    buyuk = [_kt_urun("p%02d" % i) for i in range(30)]
    kod, cikti, sayac = _kt_kos(conn13, buyuk, [],
                                dusur=lambda sql, s: "'p07'" in sql)
    dogrula("V34 ORNEKLEME YASAGI: 30 urunun 1'i (p07) kacti -> sifir-disi + id mesajda",
            kod != 0 and "p07" in cikti, (kod, cikti[-400:]))
    dogrula("V35 ORNEKLEME YASAGI: diger 29 urun gercekten yazildi (yanlis-pozitif degil)",
            _kt_deger(conn13, "p08", "hash") is not None
            and _kt_deger(conn13, "p07", "hash") is None)

    # ── ATOMIK YAYIN: TASLAK/YAYINDA sozlesmesi (31 Tem) ─────────────────────────
    # IDDIA 1 (pozitif eksen): senkronun YAZDIGI yeni satir TASLAK dogar. Bozulursa
    #   (satir_sql'e yayinda=1 konursa / kolon INSERT'ten dusurulup DEFAULT degistirilirse)
    #   urun sayfasi canlida YOKKEN Ege'ye gorunur = olculen 404 penceresi geri gelir.
    # IDDIA 2 (negatif eksen): ZATEN YAYINDA olan bir urunun ICERIGI degisince satir
    #   yeniden yazilir ama yayinda 1 KALIR. Bozulursa (KOLONLAR'a yayinda eklenirse)
    #   her toplu duzeltme TUM katalogu deploy suresince Ege'den gizler.
    conn14 = _kt_baglan()
    _kt_kos(conn14, urunler, [])
    dogrula("V36 YAYIN POZITIF: yeni satir TASLAK dogar (yayinda=0)",
            _kt_deger(conn14, "a", "yayinda") == 0,
            _kt_deger(conn14, "a", "yayinda"))
    conn14.execute("UPDATE urunler SET yayinda=1, release_id='r1'")
    urunler_degisik = [dict(u) for u in urunler]
    urunler_degisik[0] = dict(urunler_degisik[0], baslik="Yeni Baslik", kategori="Tamirat")
    kod, cikti, _ = _kt_kos(conn14, urunler_degisik, [])
    dogrula("V37 YAYIN NEGATIF: icerik degisti, satir yeniden yazildi -> yayinda 1 KALDI",
            kod == 0 and _kt_deger(conn14, "a", "kategori") == "Tamirat"
            and _kt_deger(conn14, "a", "yayinda") == 1,
            (kod, _kt_deger(conn14, "a", "yayinda"), _kt_deger(conn14, "a", "kategori")))
    dogrula("V38 YAYIN: yayina alan release_id icerik upsert'inde SILINMEDI",
            _kt_deger(conn14, "a", "release_id") == "r1",
            _kt_deger(conn14, "a", "release_id"))
    # Yeni urun MEVCUT yayindaki katalogun yanina eklenince: eskiler yayinda kalir,
    # YENI olan taslak olur (karisik parti — gercek push deseni).
    kod, _, _ = _kt_kos(conn14, [_kt_urun("zz")] + urunler_degisik, [])
    dogrula("V39 YAYIN KARISIK PARTI: yeni=taslak, eskiler yayinda (tek partide ikisi)",
            kod == 0 and _kt_deger(conn14, "zz", "yayinda") == 0
            and _kt_deger(conn14, "a", "yayinda") == 1,
            (kod, _kt_deger(conn14, "zz", "yayinda"), _kt_deger(conn14, "a", "yayinda")))

    # V40/V41 — "DEFAULT'a GUVENME" iddiasi. Olculdu (fault injection, 31 Tem): `yayinda`
    # kolonu INSERT listesinden dusurulup DEFAULT'a birakilinca V36-V39'un DORDU DE YESIL
    # kaliyordu (SAG KALAN MUTANT). Yani "taslak dogar" iddiasi semanin DEFAULT'una
    # bagliydi; DEFAULT bir gun 1 olsaydi her yeni urun SESSIZCE yayinda dogar ve olculen
    # 404 penceresi geri gelirdi. Bu iki vaka o mutanti oldurur.
    conn15 = _kt_baglan(yayinda_default=1)
    _kt_kos(conn15, urunler, [])
    dogrula("V40 DEFAULT DRIFT: sema DEFAULT'u 1 olsa BILE yeni satir TASLAK dogar",
            _kt_deger(conn15, "a", "yayinda") == 0, _kt_deger(conn15, "a", "yayinda"))
    _sql = satir_sql(_kt_urun("q1"), 1, "hs", "h")
    dogrula("V41 SQL SOZLESMESI: INSERT kolon listesi `yayinda`yi ACIKCA tasir ve 0 verir",
            ",yayinda) VALUES (" in _sql and _sql.split("VALUES (")[1].split(")")[0]
            .rstrip().endswith(",0"), _sql[:160])

    # ══════════════════════════════════════════════════════════════════════════
    # BAYATLIK KAPISI (31 Tem — 9 olay / 367 id sessizce silindi, 9'unda CI success)
    # ══════════════════════════════════════════════════════════════════════════
    # A) KARAR CEKIRDEGI — GERCEK git ile, AG YOK (uzak = yerel bare dizin).
    import shutil
    tmp = tempfile.mkdtemp(prefix="pruvo-bayatlik-")
    try:
        uzak, yerel = _kt_depo_kur(tmp)
        b = _kt_bayatlik(yerel)
        dogrula("V42 BAYATLIK: HEAD == uzak main ucu -> UC (silme SERBEST)",
                b["durum"] == "UC", b)

        # PRE-PUSH HALI: yerelde yeni commit var, uzak HENUZ eski uctadir. Kapi bunu
        # BAYAT sayarsa TUM MESRU PUSH'lar kirilir (paylasimli hook = herkesin push'u).
        with open(os.path.join(yerel, "urunler.json"), "w", encoding="utf-8") as f:
            json.dump([_kt_urun("u00"), _kt_urun("yeni1")], f)
        _kt_git(yerel, "add", "-A")
        _kt_git(yerel, "commit", "--quiet", "-m", "parti")
        b = _kt_bayatlik(yerel)
        dogrula("V43 BAYATLIK (PRE-PUSH): yerel UCTAN ILERIDE -> UC (mesru push kirilmaz)",
                b["durum"] == "UC", b)
        _kt_git(yerel, "push", "--quiet", "origin", "main")

        # 🔴 BUGUNKU OLAYIN GIT EKSENI: CI eski SHA'yi checkout etti, uc ilerledi.
        eski_sha = _kt_git(yerel, "rev-parse", "HEAD~1")[1]
        ci = os.path.join(tmp, "ci")
        _kt_git(tmp, "clone", "--quiet", uzak, ci)
        _kt_git(ci, "checkout", "--quiet", eski_sha)     # bayat checkout (detached)
        b = _kt_bayatlik(ci)
        dogrula("V44 BAYATLIK (BUGUNKU OLAY): eski SHA checkout + uc ilerledi -> BAYAT",
                b["durum"] == "BAYAT", b)

        # AYRIK (diverged) agac: uctan turemeyen kendi commit'i olan bayat worktree.
        ayrik = os.path.join(tmp, "ayrik")
        _kt_git(tmp, "clone", "--quiet", uzak, ayrik)
        _kt_git(ayrik, "checkout", "--quiet", "-B", "yan", eski_sha)
        with open(os.path.join(ayrik, "urunler.json"), "w", encoding="utf-8") as f:
            json.dump([_kt_urun("u00")], f)
        _kt_git(ayrik, "add", "-A")
        _kt_git(ayrik, "commit", "--quiet", "-m", "ayrik dal")
        b = _kt_bayatlik(ayrik)
        dogrula("V45 BAYATLIK: uctan AYRIK agac (bayat worktree deseni) -> BAYAT",
                b["durum"] == "BAYAT", b)

        # SIG (shallow) checkout: uc SHA'si yerelde YOK -> bilmedigimiz bir sey yayinda.
        sig = os.path.join(tmp, "sig")
        _kt_git(tmp, "clone", "--quiet", "--depth", "1", "file://" + uzak, sig)
        with open(os.path.join(yerel, "urunler.json"), "w", encoding="utf-8") as f:
            json.dump([_kt_urun("u00"), _kt_urun("yeni1"), _kt_urun("yeni2")], f)
        _kt_git(yerel, "add", "-A")
        _kt_git(yerel, "commit", "--quiet", "-m", "parti2")
        _kt_git(yerel, "push", "--quiet", "origin", "main")
        b = _kt_bayatlik(sig)
        dogrula("V46 BAYATLIK: uc commit'i agacta YOK (sig klon + uc ilerledi) -> BAYAT",
                b["durum"] == "BAYAT", b)

        # OLCULEMEDI = FAIL-CLOSED (uzak yok / git deposu degil).
        uzaksiz = os.path.join(tmp, "uzaksiz")
        _kt_git(tmp, "init", "--quiet", uzaksiz)
        _kt_git(uzaksiz, "commit", "--quiet", "--allow-empty", "-m", "x")
        b = _kt_bayatlik(uzaksiz)
        dogrula("V47 BAYATLIK: uzak okunamiyor -> OLCULEMEDI (yesil DEGIL)",
                b["durum"] == "OLCULEMEDI", b)
        b = _kt_bayatlik(os.path.join(tmp, "hicyok"))
        dogrula("V48 BAYATLIK: git deposu degil -> OLCULEMEDI (istisna SIZMAZ)",
                b["durum"] == "OLCULEMEDI", b)

        # ── YANLIS-POZITIF NOBETI: 25 GERCEK URUN COMMIT'I (paylasimli hook!) ──────
        # Kapi yanlis-pozitif verirse TUM mimarlarin push'u kirilir. Her adimda hem
        # PUSH'TAN ONCE (yerel ileride) hem PUSH'TAN SONRA (uc = HEAD) olculur.
        yanlis, olculen = [], 0
        katalog = [_kt_urun("u00")]
        for i in range(25):
            katalog.insert(0, _kt_urun("parti%02d" % i))
            with open(os.path.join(yerel, "urunler.json"), "w", encoding="utf-8") as f:
                json.dump(katalog, f)
            _kt_git(yerel, "add", "-A")
            _kt_git(yerel, "commit", "--quiet", "-m", "urun partisi %d" % i)
            d = _kt_bayatlik(yerel)["durum"]
            olculen += 1
            if d != "UC":
                yanlis.append(("push-oncesi", i, d))
            _kt_git(yerel, "push", "--quiet", "origin", "main")
            d = _kt_bayatlik(yerel)["durum"]
            olculen += 1
            if d != "UC":
                yanlis.append(("push-sonrasi", i, d))
        dogrula("V49 YANLIS-POZITIF NOBETI: 25 gercek urun commit'i x2 olcum -> KIRMIZI 0",
                yanlis == [] and olculen == 50, (yanlis[:5], olculen))

        # ── UPSERT EKSENI YANLIS-POZITIF NOBETI (UCTAN UCA) ──────────────────────
        # Kapi artik UPSERT'i de durduruyor -> mesru akan bir parti AKISI kirilmamali.
        # Bu nobet stub KULLANMAZ: her adimda GERCEK bayatlik_olc() gercek git agacinda
        # olcer ve GERCEK senkron (sqlite sahte D1) kosar. Bir tek yanlis-pozitif TUM
        # mimarlarin urun push'unu yazmasiz birakirdi.
        connU = _kt_baglan()
        katalogU = [_kt_urun("t00")]
        yaziU, kirmiziU, yazmayanU = 0, [], 0
        yaz_katalogU = os.path.join(tmp, "upsert")
        os.makedirs(yaz_katalogU, exist_ok=True)
        for i in range(25):
            katalogU.insert(0, _kt_urun("uparti%02d" % i))
            if i % 5 == 4:                       # her 5. partide bir ALAN degisimi de var
                katalogU[-1] = _kt_urun("t00", "Tamirat" if i % 10 == 4 else "Ev")
            with open(os.path.join(yerel, "urunler.json"), "w", encoding="utf-8") as f:
                json.dump(katalogU, f)
            _kt_git(yerel, "add", "-A")
            _kt_git(yerel, "commit", "--quiet", "-m", "upsert partisi %d" % i)
            # PRE-PUSH ANI: uzak HENUZ eski uctadir, yerel ILERIDEDIR (gercek hook hali).
            kodU, ciktiU, sayacU = _kt_kos(connU, katalogU, [], kok=yerel)
            if kodU != 0:
                kirmiziU.append((i, ciktiU[-200:]))
            if sayacU["yazma"] == 0:
                yazmayanU += 1
            yaziU += sayacU["yazma"]
            _kt_git(yerel, "push", "--quiet", "origin", "main")
        dogrula("V49b UPSERT YANLIS-POZITIF NOBETI: 25 gercek parti UCTAN UCA -> kirmizi 0",
                kirmiziU == [], (len(kirmiziU), kirmiziU[:2]))
        dogrula("V49c UPSERT NOBETI: 25 partinin 25'i D1'e FIILEN yazdi (sessiz atlama YOK)",
                yazmayanU == 0 and yaziU > 0, (yazmayanU, yaziU))
        dogrula("V49d UPSERT NOBETI: son partinin urunu D1'de VAR (yazma gercekten islendi)",
                _kt_deger(connU, "uparti24", "hash") is not None)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    # B) DAVRANIS — kapi silme yolunda FIILEN devrede mi (offline sqlite fikstur).
    # 🔴 BUGUNKU OLAYIN BIREBIR YENIDEN URETIMI: D1'de 42 YENI id var (baska bir push
    # onlari yazdi), bayat agacin urunler.json'unda YOKLAR -> eski kod hepsini SILERDI.
    yeni_parti = [_kt_urun("dp%06d" % i) for i in range(42)]
    eski_agac = [_kt_urun("a"), _kt_urun("b"), _kt_urun("c")]
    connB = _kt_baglan()
    _kt_kos(connB, eski_agac + yeni_parti, [])                    # yeni parti D1'e girdi
    kod, cikti, sayac = _kt_kos(connB, eski_agac, [], bayatlik="UC")   # KAPI ONCESI davranis
    kalan_once = sum(1 for u in yeni_parti if _kt_deger(connB, u["id"], "hash") is not None)
    dogrula("V50 YENIDEN URETIM (KAPI ONCESI = UC yolu): bayat agac 42 id'yi SILDI",
            kod == 0 and kalan_once == 0 and "silinen: 42" in cikti, (kod, kalan_once))

    connC = _kt_baglan()
    _kt_kos(connC, eski_agac + yeni_parti, [])
    kod, cikti, sayac = _kt_kos(connC, eski_agac, [], bayatlik="BAYAT")  # KAPI SONRASI
    kalan_sonra = sum(1 for u in yeni_parti if _kt_deger(connC, u["id"], "hash") is not None)
    dogrula("V51 YENIDEN URETIM (KAPI SONRASI): silinen 0 — 42 id'nin 42'si D1'de DURUYOR",
            kalan_sonra == 42, kalan_sonra)
    # 16 Agu 2026: BAYAT kolu artik rc=0 ile cikiyor (beyan hizalamasi). Sessiz hata
    # DEGIL: engel metni BASILIR, 42 id yazilMAZ, yazma sayaci 0 kalir.
    dogrula("V52 YENIDEN URETIM: engel SESSIZ DEGIL -> rc=0 (beyan hizalı) + id'ler mesajda "
            "+ D1'e yazma 0",
            kod == 0 and "BAYATLIK KAPISI" in cikti and "dp0000" in cikti
            and sayac["yazma"] == 0,
            (kod, cikti[-500:], sayac))
    dogrula("V53 YENIDEN URETIM: D1'e HIC yazma yapilmadi",
            sayac["yazma"] == 0, sayac)

    # OLCULEMEDI de silmeyi durdurur (fail-closed; 'olcemedim' YESIL degildir).
    connD = _kt_baglan()
    _kt_kos(connD, eski_agac + yeni_parti, [])
    kod, cikti, _ = _kt_kos(connD, eski_agac, [], bayatlik="OLCULEMEDI")
    dogrula("V54 FAIL-CLOSED: OLCULEMEDI -> silme 0 + rc=0 (beyan hizalı, BAYAT ile AYNI kanal)",
            kod == 0 and _kt_deger(connD, "dp000000", "hash") is not None, kod)

    # ── UPSERT EKSENI (KraL karari 31 Tem): bayat agac UPSERT de YAPAMAZ ──────────
    # Bayat upsert D1'e ESKI alan degerlerini YENI degerlerin ustune yazar — silmeyle
    # AYNI sessiz-bozulma sinifi. Bugun "3 bayat hash" olarak fiilen gozlendi.
    connE = _kt_baglan()
    _kt_kos(connE, eski_agac + yeni_parti, [])
    kod, cikti, sayac = _kt_kos(
        connE, [_kt_urun("a", "Tamirat"), _kt_urun("b"), _kt_urun("c")], [],
        bayatlik="BAYAT")
    dogrula("V55 UPSERT ENGELI: bayat agacin ALAN guncellemesi D1'e YAZILMADI "
            "(rc=0 beyan hizalı)",
            _kt_deger(connE, "a", "kategori") == "Oyun/Hobi" and kod == 0,
            (_kt_deger(connE, "a", "kategori"), kod))
    dogrula("V55b UPSERT ENGELI: D1'e HIC yazma cagrisi gitmedi + is dokumu mesajda",
            sayac["yazma"] == 0 and "Engellenen is" in cikti and "degisen 1" in cikti,
            (sayac, cikti[-600:]))
    # SALT-YENI parti (silme YOK): eski kapi bunu HIC olcmezdi, yeni kapi DURDURUR.
    connE2 = _kt_baglan()
    _kt_kos(connE2, eski_agac, [])
    _kt_seyrelt(connE2)      # kuyruk eklemesine TAM SAYI yeri birak (bkz. _kt_seyrelt)
    kod, cikti, sayac = _kt_kos(connE2, eski_agac + [_kt_urun("yy")], [], bayatlik="BAYAT")
    dogrula("V55c UPSERT ENGELI: SILME YOK / yalniz YENI urun -> yine de yazilmadi "
            "(rc=0 beyan hizalı)",
            kod == 0 and sayac["yazma"] == 0 and sayac["bayatlik"] == 1
            and _kt_deger(connE2, "yy", "hash") is None, (kod, sayac))
    dogrula("V55d UPSERT ENGELI: OLCULEMEDI de upsert'i durdurur (fail-closed, rc=0)",
            _kt_kos(connE2, eski_agac + [_kt_urun("yy")], [],
                    bayatlik="OLCULEMEDI")[0] == 0
            and _kt_deger(connE2, "yy", "hash") is None)
    _sayac_deger = connE2.execute(
        "SELECT deger AS v FROM senkron WHERE anahtar='urun_sayisi'").fetchone()
    dogrula("V55e SAHTE DAMGA YOK: senkron sayaci saglikli kosumun degerinde KALDI (3)",
            _sayac_deger is not None and _sayac_deger["v"] == "3",
            _sayac_deger["v"] if _sayac_deger else None)

    # ── MESRU SILME KAPANMADI (duzelt.py --toplu senaryosu) ───────────────────────
    # duzelt.py --toplu urunleri urunler.json'dan cikarir; commit+push'ta pre-push hook
    # d1-sync'i kosar ve o an agac UCTAN ILERIDEDIR (V43) -> durum UC -> SILME GECMELI.
    connF = _kt_baglan()
    toplu = [_kt_urun("k%02d" % i) for i in range(70)] + eski_agac
    _kt_kos(connF, toplu, [])
    kod, cikti, _ = _kt_kos(connF, eski_agac, [], bayatlik="UC")
    kalan_toplu = sum(1 for i in range(70) if _kt_deger(connF, "k%02d" % i, "hash") is not None)
    dogrula("V56 MESRU SILME: duzelt.py --toplu ile kaldirilan 70 urun D1'den SILINDI (exit 0)",
            kod == 0 and kalan_toplu == 0 and "silinen: 70" in cikti, (kod, kalan_toplu))

    # ── MALIYET EKSENI: YAZACAK IS varken TAM 1 kez, yoksa HIC olculmez ─────────
    connG = _kt_baglan()
    _kt_kos(connG, eski_agac, [])
    _kt_seyrelt(connG)       # kuyruk eklemesine TAM SAYI yeri birak (bkz. _kt_seyrelt)
    kod, cikti, sayac = _kt_kos(connG, eski_agac + [_kt_urun("z1")], [])
    dogrula("V57 MALIYET: yazacak is VARKEN (yalniz yeni urun) bayatlik TAM 1 kez olculur",
            kod == 0 and sayac["bayatlik"] == 1, sayac)
    connH = _kt_baglan()
    _kt_kos(connH, eski_agac, [])
    kod, cikti, sayac = _kt_kos(connH, eski_agac[:2], [], bayatlik="UC")
    dogrula("V58 MALIYET: silme VARKEN de bayatlik TAM 1 kez olculur (mukerrer olcum YOK)",
            kod == 0 and sayac["bayatlik"] == 1, sayac)

    # ── YAZACAK IS YOKSA: kapi HIC olculmez (0 git/ag cagrisi) ──────────────────
    # Yazmayan kosum zarar veremez; bayat da olsa engellenecek bir sey yoktur.
    connI = _kt_baglan()
    _kt_kos(connI, eski_agac + yeni_parti, [])
    kod, cikti, sayac = _kt_kos(connI, eski_agac + yeni_parti, [], bayatlik="BAYAT")
    dogrula("V59 MALIYET: degisiklik yokken bayatlik HIC olculmez -> exit 0",
            kod == 0 and "degisiklik yok" in cikti and sayac["bayatlik"] == 0, (kod, sayac))
    kod, cikti, sayac = _kt_kos(connI, eski_agac, ["--kuru"], bayatlik="BAYAT")
    dogrula("V59b MALIYET: --kuru bayatligi OLCMEZ ve engellemez (planlama araci)",
            kod == 0 and sayac["bayatlik"] == 0 and sayac["yazma"] == 0, (kod, sayac))

    # ── `--bayatlik` KOLU: CI adiminin ON-KOSULU bu cikis koduna bagli ───────────
    # deploy.yml bu kolu "bayat kosum D1'e HIC dokunmasin" on-kosulu olarak kullanir;
    # cikis kodu tersine donerse (ya da hep 0 olursa) CI kolu SESSIZCE olur.
    connJ = _kt_baglan()
    kod, cikti, sayac = _kt_kos(connJ, eski_agac, ["--bayatlik"], bayatlik="UC")
    dogrula("V60 --bayatlik: UC -> exit 0 + D1'e HIC dokunmaz",
            kod == 0 and sayac["yazma"] == 0 and sayac["okuma"] == 0
            and "bayatlik: UC" in cikti, (kod, sayac, cikti[-200:]))
    kod, cikti, sayac = _kt_kos(connJ, eski_agac, ["--bayatlik"], bayatlik="BAYAT")
    dogrula("V61 --bayatlik: BAYAT -> sifir-disi (CI on-kosulu ATLAR)",
            kod != 0 and sayac["yazma"] == 0, (kod, sayac))
    kod, cikti, sayac = _kt_kos(connJ, eski_agac, ["--bayatlik"], bayatlik="OLCULEMEDI")
    dogrula("V62 --bayatlik: OLCULEMEDI -> sifir-disi (olcemedim YESIL degil)",
            kod != 0, kod)

    # ── CI ON-KOSULU CAPASI (K131): davranis + kontrol + yapisal + YAML ────────
    # NEDEN METIN DEGIL DAVRANIS: onceki V63/V64 `deploy.yml` metnini okuyordu; biri
    # `--adim` yolunu ham `python3 tools/d1-sync.py` cagrisina cevirir ve `--bayatlik`
    # kontrolunu SESSIZCE silerse, BAYAT KOSUM D1'E YAZMAYA DEVAM eder (upsert bayat
    # kalir) ve hicbir kapida kirmizi yanmaZ (ci-kapsam/is-akisi kesif metodu bu
    # adimi GORMEZ). Yeni V63: `--adim` yolunu BAYAT alt sureciyle gercekten kosar,
    # sync alt surecinin cagirilIP cagirilmadigini, cikis kodunu ve bayat mesajini
    # OLCEK. V63b ayni harness'ta UC yolunda sync'in GERCEKTEN cagirildigini teyit
    # eder (tek yonlu capinin "her zaman GECTI" diye ucuz kacmasini engeller).
    # V64 kaynak metninde `--bayatlik` cagrisinin ONCE gelmesini + returncode
    # kullanimini yapisal olarak olcer. V64b `deploy.yml` metnini OKUR (zayif ama
    # kalsin); biri adimi ham cevirirse dogrudan yine yanar.
    import contextlib as _ctx
    import io as _io
    from subprocess import CompletedProcess as _CP

    class _AltSurecKuyrugu:
        """`subprocess.run` sahtesi: `--bayatlik` ve senkron cagrisini ayri ayri
        islerlenir; her cagrinin returncode'u enjekte edilir. V63 (BAYAT) ve V63b
        (UC) ayni kuyrukla farkli sonuc verir — olu nobetci olmaz."""
        def __init__(self, bayatlik_rc=0, senkron_rc=0):
            self._bayatlik_rc = bayatlik_rc
            self._senkron_rc = senkron_rc
            self.cagrilar = []                          # komut listesi sirayla
        def run(self, cmd, *a, **kw):
            self.cagrilar.append(list(cmd))
            rc = self._bayatlik_rc if "--bayatlik" in cmd else self._senkron_rc
            return _CP(args=list(cmd), returncode=rc)

    def _adim_kos_test(bayatlik_rc, senkron_rc):
        """`_adim_kos`u alt-surec sahtesiyle calistirir. CLOUDFLARE_* env'i
        gecici olarak yerlestirir (yoksa fonk erken cikar ve test yanlis YESIL
        olur). Doner: (kod, cikti, cagrilar)."""
        tamper = _io.StringIO()
        _eski_tok = os.environ.get("CLOUDFLARE_API_TOKEN")
        _eski_acc = os.environ.get("CLOUDFLARE_ACCOUNT_ID")
        os.environ["CLOUDFLARE_API_TOKEN"] = "kendini-test"
        os.environ["CLOUDFLARE_ACCOUNT_ID"] = "kendini-test"
        _kuy = _AltSurecKuyrugu(bayatlik_rc, senkron_rc)
        _eski_fn = globals()["_alt_surec_calistir"]
        globals()["_alt_surec_calistir"] = _kuy.run
        try:
            with _ctx.redirect_stdout(tamper):
                kod = _adim_kos()
        finally:
            globals()["_alt_surec_calistir"] = _eski_fn
            if _eski_tok is None:
                os.environ.pop("CLOUDFLARE_API_TOKEN", None)
            else:
                os.environ["CLOUDFLARE_API_TOKEN"] = _eski_tok
            if _eski_acc is None:
                os.environ.pop("CLOUDFLARE_ACCOUNT_ID", None)
            else:
                os.environ["CLOUDFLARE_ACCOUNT_ID"] = _eski_acc
        return kod, tamper.getvalue(), _kuy.cagrilar

    # V63 DAVRANIS — asil kanit (K131):
    # --bayatlik BAYAT => sync alt sureci HIC cagirilMAZ + cikis 0 + BAYAT mesaj.
    kod, cikti, cagrilar = _adim_kos_test(bayatlik_rc=1, senkron_rc=0)
    _bayat_var = any("--bayatlik" in c for c in cagrilar)
    _sync_yok = not any("--bayatlik" not in c for c in cagrilar)
    dogrula("V63 DAVRANIS: --adim BAYAT donusunda sync alt sureci HIC cagirilMAZ + "
            "cikis 0 + BAYAT atlama satiri VAR",
            kod == 0 and _bayat_var and _sync_yok and "BAYAT KOSUM" in cikti,
            (cagrilar, cikti[-300:]))

    # V63b KONTROL — ters yon (K131): olu nobetci olmasin: UC yolunda sync
    # alt sureci GERCEK CALISIR (yazma girisimi olcusu).
    kod, cikti, cagrilar = _adim_kos_test(bayatlik_rc=0, senkron_rc=0)
    _bayat_var = any("--bayatlik" in c for c in cagrilar)
    _sync_var = any("--bayatlik" not in c for c in cagrilar)
    dogrula("V63b KONTROL: --adim UC donusunda sync alt sureci GERCEKTEN cagirilir",
            kod == 0 and _bayat_var and _sync_var,
            (cagrilar, cikti[-300:]))

    # V63c MUT-ONKOSUL (17 Agu 2026, serit-a2): davranis kafesi CANLI. Mutant: alt-surec
    # sahtesi HER ZAMAN rc=0 dondurur (bayatlik "yokmus" gibi). BAYAT modda bile sync
    # alt sureci cagirilir. V63 kapisi `kod==0 and _bayat_var and _sync_yok` istiyor;
    # mutant altinda sync VAR olur -> `_sync_yok` False -> V63 KIRMIZI. Olmezse kafes
    # yalan olur ve bir sonraki commit sessiz YESIL donerdi.
    class _MUT_AltSurec(_AltSurecKuyrugu):
        """`subprocess.run` sahtesi: bayatlik returncode'u HER ZAMAN 0. Simule edilen
        ortamda --bayatlik yokmus gibi davranilir; _adim_kos sync yoluna gecer."""
        def run(self, cmd, *a, **kw):
            self.cagrilar.append(list(cmd))
            return _CP(args=list(cmd), returncode=0)
    _mut_kuy = _MUT_AltSurec()
    _eski_alt2 = globals()["_alt_surec_calistir"]
    globals()["_alt_surec_calistir"] = _mut_kuy.run
    try:
        # Env secret'larini yerlestir; yoksa _adim_kos erken cikar (V63c test sinifi
        # bu yuzden sessiz YESIL olabilirdi).
        _eski_tok2 = os.environ.get("CLOUDFLARE_API_TOKEN")
        _eski_acc2 = os.environ.get("CLOUDFLARE_ACCOUNT_ID")
        os.environ["CLOUDFLARE_API_TOKEN"] = "kendini-test"
        os.environ["CLOUDFLARE_ACCOUNT_ID"] = "kendini-test"
        try:
            kod_mut = _adim_kos()
        finally:
            if _eski_tok2 is None:
                os.environ.pop("CLOUDFLARE_API_TOKEN", None)
            else:
                os.environ["CLOUDFLARE_API_TOKEN"] = _eski_tok2
            if _eski_acc2 is None:
                os.environ.pop("CLOUDFLARE_ACCOUNT_ID", None)
            else:
                os.environ["CLOUDFLARE_ACCOUNT_ID"] = _eski_acc2
    finally:
        globals()["_alt_surec_calistir"] = _eski_alt2
    _mut_bayat_var = any("--bayatlik" in c for c in _mut_kuy.cagrilar)
    _mut_sync_var = any("--bayatlik" not in c for c in _mut_kuy.cagrilar)
    # V63'in gercek cagrisiyla AYNI iddia: BAYAT'ta sync ATLANMAMALIydi. Mutant bunu
    # bozar (her iki cagriyi de cagirir + rc=0 ile sync yoluna gecer). `_mut_sync_var`
    # True olursa mutant canli; V63 kapisi KIRMIZI yakardi demek.
    dogrula("V63c MUT-ONKOSUL: --bayatlik bypass edilirse (rc her zaman 0) BAYAT'ta sync "
            "cagirilir -> V63 davranis kafesi bypass'i YAKALAMALI (kafes oldu mu?)",
            _mut_bayat_var and _mut_sync_var,
            (_mut_kuy.cagrilar, kod_mut))
    # MUT geri alindi: asil `_alt_surec_calistir` yerinde, BAYAT davranisi yine GERI DONER.
    kod2, cikti2, cagrilar2 = _adim_kos_test(bayatlik_rc=1, senkron_rc=0)
    _geri_bayat_var = any("--bayatlik" in c for c in cagrilar2)
    _geri_sync_yok = not any("--bayatlik" not in c for c in cagrilar2)
    dogrula("V63d MUT geri alindi: BAYAT'ta sync yine ATLANIYOR + cikis 0",
            kod2 == 0 and _geri_bayat_var and _geri_sync_yok and "BAYAT KOSUM" in cikti2,
            (cagrilar2, cikti2[-300:]))

    # V64 YAPISAL — kaynak metni (K131): --bayatlik sync'ten ONCE + returncode
    # fiilen KULLANILMALI (mensiyon degil). 16 Agu 2026 K129: --bayatlik cagrisi
    # disaridan ozel bir _adim_kos'a tasindi; burasi davranis kapisi icin referans.
    _kaynak = open(os.path.join(_KOD_KOK, "tools", "d1-sync.py"), encoding="utf-8").read()
    _adim_fn = _kaynak[_kaynak.find("def _adim_kos()"):_kaynak.find("\ndef ", _kaynak.find("def _adim_kos()"))]
    _bayat_idx = _adim_fn.find("--bayatlik")
    # Senkron cagrisinin imzasi: ayni "d1-sync.py" alt-string'i, BAYATLIK cagrisindan SONRA.
    # (Bunu bulmak icin BAYAT --bayatlik satirinin BITISINI bul, orada 'bitti' demek --bayatlik'ten
    # sonraki ilk "d1-sync.py" senkron satiridir.)
    _sonraki_d1 = _adim_fn.find('d1-sync.py', _bayat_idx + 1) if _bayat_idx >= 0 else -1
    _returncode_kullanimi = _adim_fn.find("returncode") > _bayat_idx and _bayat_idx >= 0
    dogrula("V64 YAPISAL: --bayatlik cagrisi senkron cagrisindan ONCE gelir VE "
            "returncode KULLANILIR (mensiyon degil)",
            _bayat_idx >= 0 and _sonraki_d1 > _bayat_idx and _returncode_kullanimi,
            (_bayat_idx, _sonraki_d1, _returncode_kullanimi))

    # V64b YAML CAPASI — zayif ama kalsin (K131): deploy.yml metninde adim
    # tam olarak `python3 tools/d1-sync.py --adim` cagirir; ham bayraksiz cagri
    # (eski V63'un metin umudu) kapidan YAKALANMAZ, bu satir o yuzden duruyor.
    _dy = os.path.join(_KOD_KOK, ".github", "workflows", "deploy.yml")
    if not os.path.exists(_dy):
        dogrula("V64b YAML CAPASI: deploy.yml BULUNAMADI (olculemedi = KIRMIZI)",
                False, _dy)
    else:
        with open(_dy, encoding="utf-8") as _f:
            _gv = _f.read()
        _adim_bolumu = _gv.split("- name: Katalogu D1'e senkronla")
        if len(_adim_bolumu) >= 2:
            _blok = _adim_bolumu[1].split("\n  - name:")[0].split("\n\n  deploy:")[0]
        else:
            _blok = ""
        _run_satiri = [l for l in _blok.splitlines() if l.strip().startswith("run:")]
        _run = _run_satiri[0] if _run_satiri else ""
        dogrula("V64b YAML CAPASI: deploy.yml senkron adimi TAM OLARAK "
                "`python3 tools/d1-sync.py --adim` cagirir (ham bayraksiz YASAK)",
                "python3 tools/d1-sync.py --adim" in _run
                and "python3 tools/d1-sync.py\n" not in _blok,
                _run)

    # ══════════════════════════════════════════════════════════════════════════
    # WRANGLER HATA SINIFLANDIRMASI + CIKTI COZUMU (31 Tem, run 30646713630)
    # ══════════════════════════════════════════════════════════════════════════
    # OLCULEN OLAY: baska bir push'un 1761 satirlik yazmasi D1'in CPU butcesini harcadi,
    # DB reset edildi ve `yayin` isi kirmizi dustu -> 25 urun TASLAK kaldi. Ariza GECICI
    # idi (ayni sorgular saniyeler sonra geciyor) ama arac onu KALICI gibi isledi:
    #   (1) tani kolu OLUYDU: gercek yuk JSON/TIRNAKLI oldugu icin alt-dize listesi
    #       hicbir kodu yakalamiyordu -> yeniden deneme HIC denenmedi;
    #   (2) hata zarfi "basarili cikti" sanilip parse ediliyor, `7429 / CPU time limit`
    #       mesaji YUTULUP "cozulemedi" basiliyordu -> teshis saatlerce gecikti.
    # Bu vakalar iki kolu da yasatir.
    _YUK_7429 = ('{\n  "error": {\n'
                 '    "text": "A request to the Cloudflare API (/accounts/dbbe2a86.../'
                 'd1/database/3d99d15e-.../query) failed.",\n'
                 '    "notes": [\n      {\n        "text": "D1 DB exceeded its CPU time '
                 'limit and was reset. [code: 7429]"\n      }\n    ],\n'
                 '    "kind": "error",\n    "name": "APIError",\n    "code": 7429,\n'
                 '    "accountTag": "00000000000000000000000000000000"\n  }\n}')
    dogrula("V65 TANI POZITIF (GERCEK CI YUKU): 7429 CPU-reset zarfi -> GECICI",
            wrangler_hata_tanisi(_YUK_7429) == "gecici", wrangler_hata_tanisi(_YUK_7429))
    _bicimler = {
        'TIRNAKLI JSON  "code": 503': '{"error": {"code": 503, "name": "APIError"}}',
        "TIRNAKSIZ metin  code: 503": "Cloudflare API failed. code: 503",
        "KOSELI not  [code: 503]": "something broke [code: 503]",
    }
    _bicim_kirmizi = {a: wrangler_hata_tanisi(h) for a, h in _bicimler.items()
                      if wrangler_hata_tanisi(h) != "gecici"}
    dogrula("V66 TANI BICIM-BAGIMSIZLIGI: 503'un UC bicimi de GECICI (tirnak/koseli/duz)",
            _bicim_kirmizi == {}, _bicim_kirmizi)
    _kod_kirmizi = {k: wrangler_hata_tanisi('{"error": {"code": %d}}' % k)
                    for k in (429, 500, 502, 503, 504, 7429)
                    if wrangler_hata_tanisi('{"error": {"code": %d}}' % k) != "gecici"}
    dogrula("V67 TANI KUME: 429/500/502/503/504/7429 JSON bicimde HEPSI gecici",
            _kod_kirmizi == {}, _kod_kirmizi)
    # NEGATIF EKSEN — kapi gevsemesin: 10000 KALICI (auth) kolunda KALIR, alakasiz metin None.
    dogrula("V68 TANI NEGATIF: 10000 auth KOLUNDA KALIR (tirnakli + tirnaksiz)",
            wrangler_hata_tanisi('{"error": {"code": 10000, "name": "APIError"}}') == "auth"
            and wrangler_hata_tanisi("Authentication error [code: 10000]") == "auth",
            (wrangler_hata_tanisi('{"error": {"code": 10000}}'),))
    dogrula("V69 TANI NEGATIF: alakasiz metin -> None (her seye 'gecici' demez)",
            wrangler_hata_tanisi("Executed 3 commands in 0.42s") is None,
            wrangler_hata_tanisi("Executed 3 commands in 0.42s"))
    # 🔴 DAR TUTMA IDDIASI: kod tespiti `code`/`status` ANAHTARINA baglidir. Serbest
    # sayi eslesmesine kaysaydi (or. `\b7429\b`) BASARILI bir cikti ya da urun id'si
    # "gecici hata" sayilir, arac saglam kosumda bekleyip sifir-disi cikardi.
    _sayi_tuzagi = {
        "satir sayisi": "Successfully wrote 7429 rows in 1.2s",
        "urun id'si": '{"results": [{"id": "t429503", "hash": "H1"}], "success": true}',
        "sure/olcum": "duration: 502.4 ms, rows_read: 500",
    }
    _tuzak_kirmizi = {a: wrangler_hata_tanisi(h) for a, h in _sayi_tuzagi.items()
                      if wrangler_hata_tanisi(h) is not None}
    dogrula("V70 TANI YANLIS-POZITIF NOBETI: icinde 429/503/500 GECEN saglam metin -> None",
            _tuzak_kirmizi == {}, _tuzak_kirmizi)

    # ── CIKTI COZUMU: hata zarfi ADIYLA raporlanir, basarili SEKIL degismez ──────
    try:
        wrangler_cikti_coz(_YUK_7429, _YUK_7429)
        _zarf_mesaj = "(SystemExit ATILMADI — hata zarfi BASARI sanildi)"
    except SystemExit as e:
        _zarf_mesaj = str(e.code)
    dogrula("V71 PARSE POZITIF: hata zarfi ADIYLA basilir (7429 + CPU time limit)",
            "7429" in _zarf_mesaj and "CPU time limit" in _zarf_mesaj
            and "cozulemedi" not in _zarf_mesaj, _zarf_mesaj[:300])
    _basari = ('[\n  {\n    "results": [{"id": "a", "hash": "H1"}],\n'
               '    "success": true,\n    "meta": {"rows_written": 1, "rows_read": 0}\n  }\n]')
    _r = wrangler_cikti_coz(_basari, _basari)
    dogrula("V72 PARSE SEKLI DEGISMEDI: basarili cikti -> r[0]['results'] okunabilir",
            isinstance(_r, list) and _r[0]["results"][0]["id"] == "a"
            and _r[0]["meta"]["rows_written"] == 1, _r)
    _r2 = wrangler_cikti_coz("\n Proxy environment variables detected...\n" + _basari
                             + "\n", "")
    dogrula("V72b PARSE: JSON'dan ONCE/SONRA log satiri olsa da basari cozulur",
            isinstance(_r2, list) and _r2[0]["results"][0]["id"] == "a", _r2)
    try:
        wrangler_cikti_coz("wrangler kilitlendi, cikti yok", "wrangler kilitlendi, cikti yok")
        _cop = "(SystemExit ATILMADI)"
    except SystemExit as e:
        _cop = str(e.code)
    dogrula("V72c PARSE NEGATIF: GERCEKTEN cozulemeyen cikti hala ciplak mesaj verir",
            "cikti vermedi" in _cop or "cozulemedi" in _cop, _cop[:200])

    # ── FAIL-LOUD NOBETI: "cozulebilir ama YANLIS" JSON parcasi BASARI SAYILAMAZ ────
    # 🔴 BAGIMSIZ CURUTUCUNUN OLCTUGU 4 VAKA (girdiler AYNEN). Ilk onarim bu vakalarda
    # eski kodun FAIL-LOUD davranisini FAIL-OPEN'a cevirmisti: `raw_decode` ILK cozulebilen
    # ON-EKI aliyordu, eski `json.loads(stdout[i:])` ise kalanin TAMAMININ gecerli olmasini
    # zorluyordu. En yikici sonuc: KESIK yuk -> `dosya_calistir` SESSIZCE "0 satir yazildi"
    # der, oysa wrangler rc=1 ile dusmustur. D1 reset ortasinda ciktinin kesik gelmesi
    # BEKLENEN haldir; yani kusur tam da bu araci yazma sebebimiz olan senaryoda vururdu.
    def _coz_sonucu(stdout, rc):
        try:
            return ("DONDU", wrangler_cikti_coz(stdout, stdout, rc))
        except SystemExit as e:
            return ("EXIT", str(e.code))

    _KESIK = '[{"results":[{"id":"a"}],"success":tr'
    _NPX = ("X [WARNING] Unexpected fields found in d1_databases[0] field\n"
            "npx: command failed")
    _UYARI_YUK = ('X [WARNING] Unexpected fields found in d1_databases[0] field\n'
                  '[{"results":[{"id":"a","urun_hash":"H1"}],"success":true,'
                  '"meta":{"rows_written":1761}}]')
    _YARIM_ZARF = '{"error": {"text": "istek dustu", "notes": []'
    _v = _coz_sonucu(_KESIK, 1)
    dogrula("V75 FAIL-LOUD: rc=1 + KESIK JSON -> EXIT (eskiden [{'id':'a'}] DONUYORDU)",
            _v[0] == "EXIT", _v)
    _v = _coz_sonucu(_KESIK, 0)
    dogrula("V75b FAIL-LOUD: KESIK JSON rc=0'da da EXIT (butunluk sarti rc'den BAGIMSIZ)",
            _v[0] == "EXIT", _v)
    _v = _coz_sonucu(_NPX, 2)
    dogrula("V76 FAIL-LOUD: rc=2 + `d1_databases[0]` uyarisi -> EXIT ([0] DONMEZ)",
            _v[0] == "EXIT", _v)
    _v = _coz_sonucu(_UYARI_YUK, 0)
    dogrula("V77 GERCEK YUK GORULUR: uyari satirindaki `[0]` DEGIL, ASIL sonuc doner",
            _v[0] == "DONDU" and isinstance(_v[1], list) and len(_v[1]) == 1
            and _v[1][0]["meta"]["rows_written"] == 1761
            and _v[1][0]["results"][0]["urun_hash"] == "H1", _v)
    _v = _coz_sonucu(_YARIM_ZARF, 0)
    dogrula("V78 FAIL-LOUD: YARIM hata zarfi -> EXIT (eski kod da yeni kod da [] donerdi)",
            _v[0] == "EXIT", _v)
    _v = _coz_sonucu(_basari, 1)
    dogrula("V79 RC KAPISI: rc=1 + TAM GECERLI JSON -> yine de EXIT (rc BASARIYI EZER)",
            _v[0] == "EXIT" and "rc=1" in _v[1], _v)
    # KUSUR-2: tani YALNIZ rc!=0'da uygulanir. Basarili bir cevabin ICINDEKI veri
    # ("code":503 tasiyan bir satir) araci "GECICI HATA" ile dusuremez.
    _kod_veri = ('[{"results":[{"id":"a","code":503}],"success":true,"meta":{}}]')

    class _SahteP2:
        def __init__(self, kod, cikti):
            self.returncode, self.stdout, self.stderr = kod, cikti, ""

    _eski_run2 = subprocess.run
    subprocess.run = lambda *a, **k: _SahteP2(0, _kod_veri)
    try:
        try:
            _rr = ("DONDU", wrangler(["--command", "SELECT 1"]))
        except SystemExit as e:
            _rr = ("EXIT", str(e.code))
    finally:
        subprocess.run = _eski_run2
    dogrula("V80 TANI KAPSAMI: rc=0 + sonuc verisinde 'code':503 -> BASARI (gecici SAYILMAZ)",
            _rr[0] == "DONDU" and _rr[1][0]["results"][0]["code"] == 503, _rr)

    # ── CAGRI SATIRI CAPASI: wrangler() -> wrangler_cikti_coz BAGI (UCTAN UCA) ────
    # 🔴 OLU IDDIA DERSI (curutucu 2. tur, C6): `wrangler_cikti_coz(..., p.returncode)`
    # cagrisindaki UCUNCU ARGUMAN dusurulup `0` yazilinca (mutant) kabul testi 101/0
    # YESIL kaliyordu — cunku V79/V81 fonksiyonu DOGRUDAN cagiriyor, yani rc gardinin
    # BESLENDIGI satir nobetsizdi. Bu evde adi konmus desen: "nobetci cagri satiri
    # nobetsiz". Asagidaki iddia bagi UCTAN UCA (sahte subprocess ile) sinar.
    # PROBE NEDEN BU KADAR DAR: yuk TAM GECERLI bir wrangler basari yuku (bos olmayan
    # liste + results/success/meta + artik YOK). Boylece `_basari_sekli_mi` de
    # `_artik_gurultu_mu` da bu vakayi GECIRIR; onu durduran TEK sey cagri satirindan
    # gecen rc'dir. Kesik/bozuk bir probe secilseydi iddia sekil kuralinin sirtina biner
    # ve C6 mutanti yine hayatta kalirdi (curutucunun olctugu davranissal delta zaten
    # YALNIZ "rc != 0 + TAM GECERLI yuk" vakasindaydi).
    def _uctan_uca_wrangler(rc, cikti):
        eski = subprocess.run
        subprocess.run = lambda *a, **k: _SahteP2(rc, cikti)
        try:
            try:
                return ("DONDU", wrangler(["--command", "SELECT 1"]))
            except SystemExit as e:
                return ("EXIT", str(e.code))
        finally:
            subprocess.run = eski

    _uu = _uctan_uca_wrangler(1, _basari)
    dogrula("V84 CAGRI SATIRI: wrangler() rc=1 + TAM GECERLI yuk -> SIFIR-DISI (bag CANLI)",
            _uu[0] == "EXIT", _uu)
    # MUT: cagri satiri rc'yi GECIRMEZ (`wrangler_cikti_coz(..., 0)`) -> iddia KIRMIZI yanmali.
    _eski_coz = wrangler_cikti_coz
    globals()["wrangler_cikti_coz"] = (
        lambda stdout, ham="", returncode=0: _eski_coz(stdout, ham, 0))
    _mut_bag = _uctan_uca_wrangler(1, _basari)
    globals()["wrangler_cikti_coz"] = _eski_coz
    dogrula("V84b MUT-CAGRI-RC-DUSUR: rc gecirilmezse rc=1 cikti BASARI sanilir (iddia CANLI)",
            _mut_bag[0] == "DONDU", _mut_bag)
    dogrula("V84c MUT geri alindi: bag yine SIFIR-DISI",
            _uctan_uca_wrangler(1, _basari)[0] == "EXIT")

    # ── 🔴 KILIT DUZLEMI (4 Eyl 2026 — bu turun kapattigi ariza + TEK UCUS NOBETI) ──
    # V85-V89 birlikte su hukmu tasir: kilit yolu KOSUM SABITIDIR ve olculen davranisin
    # (npx) sahtesinin MENZILINDE DEGILDIR; buna karsilik TEK UCUS kolu ve YAZICI kolu
    # AYNEN yasamaktadir. Ikinci yon olmadan bu bolum "kilidi susturmanin" kaniti olurdu.

    # V85: turetim GIT'IN KENDI CEVABIYLA kiyaslanir — anlati degil, GERCEK `git init` +
    # GERCEK `git worktree add`. Iki duzlem de olculur: `.git` DIZIN (normal checkout) ve
    # `.git` DOSYA + `commondir` (linked worktree). Kiyas olmadan turetim sessizce ayrisir.
    _v85_kok = os.path.realpath(tempfile.mkdtemp(prefix="pruvo-d1-kt-git-"))
    _atexit.register(_shutil.rmtree, _v85_kok, ignore_errors=True)
    _v85_ana = os.path.join(_v85_kok, "ana")
    _v85_wt = os.path.join(_v85_kok, "wt")
    os.makedirs(_v85_ana)

    def _v85_git(dizin, *args):
        return sentetik_git(dizin, *args, capture_output=True, text=True)

    def _v85_git_cevabi(dizin):
        p = _v85_git(dizin, "rev-parse", "--git-common-dir")
        if p.returncode != 0:
            return None
        o = p.stdout.strip()
        return os.path.realpath(o if os.path.isabs(o) else os.path.join(dizin, o))

    _v85_kur = _v85_git(_v85_ana, "init", "-q", ".")
    with open(os.path.join(_v85_ana, "x.txt"), "w", encoding="utf-8") as _f85:
        _f85.write("x\n")
    _v85_git(_v85_ana, "add", "x.txt")
    _v85_git(_v85_ana, "commit", "-q", "-m", "ilk")
    _v85_wt_rc = _v85_git(_v85_ana, "worktree", "add", "-q", _v85_wt).returncode
    _v85_fs_ana = _ortak_git_dizini(_v85_ana)
    _v85_fs_wt = _ortak_git_dizini(_v85_wt)
    dogrula("V85a TURETIM=GIT (normal checkout, `.git` DIZIN)",
            _v85_kur.returncode == 0 and _v85_fs_ana is not None
            and os.path.realpath(_v85_fs_ana) == _v85_git_cevabi(_v85_ana),
            "fs=%r git=%r" % (_v85_fs_ana, _v85_git_cevabi(_v85_ana)))
    dogrula("V85b TURETIM=GIT (LINKED WORKTREE, `.git` DOSYA + `commondir`)",
            _v85_wt_rc == 0 and _v85_fs_wt is not None
            and os.path.realpath(_v85_fs_wt) == _v85_git_cevabi(_v85_wt)
            and os.path.realpath(_v85_fs_wt) == os.path.realpath(_v85_fs_ana or ""),
            "fs=%r git=%r" % (_v85_fs_wt, _v85_git_cevabi(_v85_wt)))
    dogrula("V85c FAIL-CLOSED: git agaci OLMAYAN dizinde turetim None (sessiz yol UYDURMAZ)",
            _ortak_git_dizini(_v85_kok) is None, _ortak_git_dizini(_v85_kok))
    _v85_bozuk = os.path.join(_v85_kok, "bozuk")
    os.makedirs(_v85_bozuk)
    with open(os.path.join(_v85_bozuk, ".git"), "w", encoding="utf-8") as _f85b:
        _f85b.write("gitdir: /yok/olan/dizin\n")
    dogrula("V85d FAIL-CLOSED: `.git` isaretcisi var ama HEDEF YOK -> None",
            _ortak_git_dizini(_v85_bozuk) is None, _ortak_git_dizini(_v85_bozuk))

    # V86: TEK UCUS KOLU CANLI. `wrangler()` GOVDESI kosarken kilit FIILEN tutuluyor mu?
    # Ayni surecte ikinci bir fd'den LOCK_NB denenir: flock acik-dosya-tanimi bazlidir,
    # bu yuzden cakisma ayni surecte de olculebilir (olculdu). Bu iddia, kilidin sessizce
    # atlanmasini (ya da bu turun izolasyonunun kilidi ETKISIZ birakmasini) YAKALAR.
    def _kt_kilitli_mi():
        _f = open(_kt_kilit, "r+")
        try:
            fcntl.flock(_f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            fcntl.flock(_f.fileno(), fcntl.LOCK_UN)
            return False
        except BlockingIOError:
            return True
        finally:
            _f.close()

    def _kilit_gorgusu():
        _gor = {"govdede": None}
        _eski = subprocess.run

        def _gozcu(*a, **k):
            _gor["govdede"] = _kt_kilitli_mi()
            return _SahteP2(0, _basari)

        subprocess.run = _gozcu
        try:
            wrangler(["--command", "SELECT 1"])
        finally:
            subprocess.run = _eski
        _gor["sonra"] = _kt_kilitli_mi()
        return _gor

    _gor86 = _kilit_gorgusu()
    dogrula("V86 TEK UCUS CANLI: ARAC kilidi wrangler GOVDESI kosarken FIILEN TUTULUYOR",
            _gor86["govdede"] is True, _gor86)
    dogrula("V86b TEK UCUS: cagri bitince kilit BIRAKILDI (fd sizintisi yok)",
            _gor86["sonra"] is False, _gor86)
    # MUT: kilidi ZATEN tutan surec (yazici kolu) kolu ATLAR -> V86 KIRMIZI yanmali.
    # Ayni zamanda C6 davranisinin (kendini kilitleme YOK) bu duzlemdeki kaniti.
    _eski_sahiplik = _YEREL_KILIT_SAHIBI
    globals()["_YEREL_KILIT_SAHIBI"] = True
    _gor86m = _kilit_gorgusu()
    globals()["_YEREL_KILIT_SAHIBI"] = _eski_sahiplik
    dogrula("V86c MUT-KILIT-ATLA: kol atlanirsa govde KILITSIZ kosar (iddia CANLI, "
            "kendini kilitleme de YOK)",
            _gor86m["govdede"] is False, _gor86m)
    dogrula("V86d MUT geri alindi: kilit yine TUTULUYOR",
            _kilit_gorgusu()["govdede"] is True)

    # V87: YAZICI KOLU BAYT AYNI. (a) kilit tutuluyorken BEKLEMEDEN fail-closed cikar,
    # (b) basarili alimda komsu bataryanin aradigi satiri BASAR, (c) ARAC kolu — bekleme
    # olmadan aldiysa — SESSIZDIR. Ucu birden olculmezse "yazici kolu degismedi" bir
    # BEYAN olur, olcum degil.
    _tut87 = open(_kt_kilit, "r+")
    fcntl.flock(_tut87.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    try:
        try:
            yazici_kilidi_al(bekleme_sn=0.0, kol="YAZICI")
            _y87 = ("DONDU", "")
        except SystemExit as e:
            _y87 = ("EXIT", str(e.code))
    finally:
        fcntl.flock(_tut87.fileno(), fcntl.LOCK_UN)
        _tut87.close()
    dogrula("V87 YAZICI KOLU: kilit TUTULUYORKEN beklemeden fail-closed EXIT",
            _y87[0] == "EXIT" and "D1 YAZICI UCUSTA" in _y87[1], _y87)
    _buf87 = _io.StringIO()
    with _ctx.redirect_stdout(_buf87):
        _fd87 = yazici_kilidi_al(kol="YAZICI")
    yazici_kilidi_birak(_fd87)
    dogrula("V87b YAZICI KOLU: basarili alimda `D1 yazici kilidi ALINDI` HALA basilir "
            "(komsu bataryanin capasi)",
            "D1 yazici kilidi ALINDI" in _buf87.getvalue(), _buf87.getvalue()[:200])
    _buf87c = _io.StringIO()
    with _ctx.redirect_stdout(_buf87c):
        _fd87c = yazici_kilidi_al(bekleme_sn=OKUYUCU_BEKLEME_SN, kol="ARAC")
    yazici_kilidi_birak(_fd87c)
    dogrula("V87c ARAC kolu BEKLEMEDEN aldiysa SESSIZDIR (yazici satirini kirletmez)",
            _buf87c.getvalue() == "", _buf87c.getvalue()[:200])

    # V88: yol TURETILEMEZSE hala FAIL-CLOSED. Onarim bu kolu SESSIZ DUSUSE cevirmedi.
    # 🔴 IDDIA NEDEN GEREKCEYI DE OKUR: "herhangi bir EXIT" ile yetinilseydi, turetimi
    # sessizce KOK'e dusuren bir mutant HAYATTA KALIRDI (olculdu — bu turun M4'u), cunku
    # o halde de ucuncu kapi ("Git config yok") ayrica cikis verir. Kol DUSEN KAPIYI
    # adlandirmali; yoksa iki farkli ariza tek yesil/kirmiziya karisir.
    def _v88_olc(kok88):
        _eski_kok = KOK
        _eski_onb = _KILIT_YOLU_ONBELLEK[0]
        globals()["KOK"] = kok88
        _KILIT_YOLU_ONBELLEK[0] = None
        try:
            try:
                return ("DONDU", yazici_kilit_yolu())
            except SystemExit as e:
                return ("EXIT", str(e.code))
        finally:
            globals()["KOK"] = _eski_kok
            _KILIT_YOLU_ONBELLEK[0] = _eski_onb

    _bos88 = tempfile.mkdtemp(prefix="pruvo-d1-kt-gitsiz-")
    try:
        _z88 = _v88_olc(_bos88)
        # IKINCI DUZLEM: git agaci DEGIL, ama tepesinde `config` ADLI bir dosya VAR.
        # Turetim sessizce koke duserse bu duzlemde ILGISIZ bir dosya kilitlenirdi ve
        # hicbir kapi bunu soylemezdi — TEK UCUS baska bir inode'a kayar.
        with open(os.path.join(_bos88, "config"), "w", encoding="utf-8") as _f88:
            _f88.write("# git ile ilgisi olmayan bir dosya\n")
        _z88b = _v88_olc(_bos88)
    finally:
        _shutil.rmtree(_bos88, ignore_errors=True)
    dogrula("V88 FAIL-CLOSED KORUNDU: git agaci OLMAYAN kokte turetim OLCULEMEDI -> EXIT "
            "(gerekce ADIYLA: common-dir bulunamadi)",
            _z88[0] == "EXIT" and "git common-dir bulunamadi" in _z88[1], _z88)
    dogrula("V88b FAIL-CLOSED: kokte ILGISIZ bir `config` dosyasi VARSA bile kilit ONA "
            "DUSMEZ (sessiz kok dususu YOK)",
            _z88b[0] == "EXIT" and "git common-dir bulunamadi" in _z88b[1], _z88b)

    # 🔴 V89 — BU TURUN NOBETCISI. Ariza tam olarak suydu: kilit yolu cozumu bir ALT SUREC
    # aciyordu ve wrangler sahtesi onu YUTUYORDU. Nobetci `subprocess.run`u PATLAYAN bir
    # sahteyle degistirir; cozum yine de dogru yolu vermeli. Bu kol kirmizi yanarsa
    # menzil ayrimi geri gelmis demektir (5 vaka yeniden oler, CI yayini durur).
    _sayac89 = [0]
    _eski_run89 = subprocess.run
    # 🔴 GERI KOYMA "SABIT"E DEGIL, OLCUMDEN ONCEKI DEGERE yapilir: `_kt_kilit` yazilsaydi
    # V89b izolasyonu degil KENDI GERI KOYMASINI olcerdi ve civilemeyi kaldiran mutant
    # HAYATTA KALIRDI (olculdu — bu turun M7'si).
    _onb89 = _KILIT_YOLU_ONBELLEK[0]

    def _yasak_run89(*a, **k):
        _sayac89[0] += 1
        raise AssertionError("kilit yolu cozumu ALT SUREC ACTI: %r" % (a[:1],))

    _KILIT_YOLU_ONBELLEK[0] = None
    subprocess.run = _yasak_run89
    try:
        _y89, _h89 = yazici_kilit_yolu(), ""
    except BaseException as e:              # noqa: BLE001 — olculen sey ISTISNANIN KENDISI
        _y89, _h89 = None, repr(e)
    finally:
        subprocess.run = _eski_run89
        _KILIT_YOLU_ONBELLEK[0] = _onb89             # OLCUM ONCESI hal GERI KONUR
    # Iki mesru duzlem: (1) CANLI git agaci -> yol turer ve canli config'e ESITTIR;
    # (2) `.git`i olmayan AYNA kok (komsu mutasyon surucusu) -> turetim FAIL-CLOSED
    # cikar. Ikisinde de ALT SUREC SAYISI SIFIR olmali — olculen sey odur.
    _v89_yol_ok = (_y89 == _canli_kilit) if _canli_kilit else (
        _y89 is None and "OLCULEMEDI" in _h89)
    dogrula("V89 MENZIL: kilit yolu cozumu ALT SUREC ACMAZ — `subprocess.run` sahtesinin "
            "MENZILINDE DEGIL (4 Eyl arizasinin nobetcisi)",
            _sayac89[0] == 0 and _v89_yol_ok,
            "alt_surec=%d yol=%r canli=%r %s" % (_sayac89[0], _y89, _canli_kilit, _h89))
    dogrula("V89b IZOLASYON HALA YERINDE: sonraki vakalar CANLI depoyu kilitlemez",
            yazici_kilit_yolu() == _kt_kilit and _kt_kilit != _canli_kilit,
            yazici_kilit_yolu())

    # ── 🔴 MUTASYON IDDIALARI (parse kolu) ───────────────────────────────────────
    # PROBE SECIMI DAR: her probe YALNIZ oldurulen kuralin yakalayabilecegi vakadir.
    #  · rc kapisi probe'u = V79 girdisi (TAM GECERLI JSON + rc=1). Yuk saglam oldugu
    #    icin sekil/artik kurallari bu vakayi GECIRIR; onu durduran TEK sey rc kapisidir.
    #  · sekil kurali probe'u = V77 girdisi (uyaridaki `[0]` + gercek yuk, rc=0). rc
    #    kapisi burada devrede DEGIL; `[0]`i eleyen TEK sey liste-of-sonuc sartidir.
    _eski_rc = _rc_hatali
    globals()["_rc_hatali"] = lambda rc: False                 # MUT: rc kapisi NO-OP
    _mut_rc = _coz_sonucu(_basari, 1)
    globals()["_rc_hatali"] = _eski_rc
    dogrula("V81 MUT-RC-NOOP: rc kapisi oldurulunce rc=1 cikti BASARI sanilir (iddia CANLI)",
            _mut_rc[0] == "DONDU", _mut_rc)
    dogrula("V81b MUT geri alindi: rc=1 yine EXIT", _coz_sonucu(_basari, 1)[0] == "EXIT")
    _eski_sekil = _basari_sekli_mi
    globals()["_basari_sekli_mi"] = lambda d: isinstance(d, list)   # MUT: sekil sarti gevser
    _mut_sekil = _coz_sonucu(_UYARI_YUK, 0)
    globals()["_basari_sekli_mi"] = _eski_sekil
    dogrula("V82 MUT-SEKIL-NOOP: sekil sarti gevseyince uyaridaki `[0]` yuk sanilir",
            _mut_sekil == ("DONDU", [0]), _mut_sekil)
    dogrula("V82b MUT geri alindi: gercek yuk yine doner",
            _coz_sonucu(_UYARI_YUK, 0)[1][0]["meta"]["rows_written"] == 1761)
    #  · artik (butunluk) kurali probe'u AYRI bir girdi olmak ZORUNDA: V75'teki `_KESIK`
    #    yuku artik kurali no-op edilse BILE sekil kurali tarafindan eleniyor (icteki
    #    cozulebilen parca `[{"id":"a"}]` sonuc anahtari tasimaz) -> o vakayla kurulan
    #    iddia OLU olurdu. Bu probe'ta cozulen ILK deger BASARI SEKLINDE (sekil kurali
    #    GECIRIR); onu durduran TEK sey artiktaki `,` yani "bu bir BUTUNUN parcasi"dir.
    _PARCA_YUK = '{"sarmal": [{"results":[],"success":true,"meta":{}}], "hata'
    dogrula("V83 BUTUNLUK: sarmalanmis/kesik yukun ICINDEKI gecerli liste BASARI SAYILMAZ",
            _coz_sonucu(_PARCA_YUK, 0)[0] == "EXIT", _coz_sonucu(_PARCA_YUK, 0))
    _eski_artik = _artik_gurultu_mu
    globals()["_artik_gurultu_mu"] = lambda a: True             # MUT: artik sarti NO-OP
    _mut_artik = _coz_sonucu(_PARCA_YUK, 0)
    globals()["_artik_gurultu_mu"] = _eski_artik
    dogrula("V83b MUT-ARTIK-NOOP: butunluk sarti olunce parca BASARI sanilir (iddia CANLI)",
            _mut_artik[0] == "DONDU", _mut_artik)
    dogrula("V83c MUT geri alindi: parca yine EXIT",
            _coz_sonucu(_PARCA_YUK, 0)[0] == "EXIT")

    # ── GERI CEKILME: gecici sinifta ARTAN bekleme, deneme 3, TAVAN sinirli ──────
    class _SahteP:
        def __init__(self, kod, cikti):
            self.returncode, self.stdout, self.stderr = kod, cikti, ""

    _uykular, _cagri = [], [0]

    def _sahte_run(*a, **k):
        _cagri[0] += 1
        return _SahteP(1, _YUK_7429)

    _eski_run, _eski_sleep = subprocess.run, time.sleep
    subprocess.run, time.sleep = _sahte_run, _uykular.append   # GERCEK bekleme YOK
    try:
        try:
            wrangler(["--command", "SELECT 1"])
            _mesaj = "(SystemExit ATILMADI)"
        except SystemExit as e:
            _mesaj = str(e.code)
    finally:
        subprocess.run, time.sleep = _eski_run, _eski_sleep
    dogrula("V73 GERI CEKILME: 7429 -> 3 deneme yapilir (eskiden 1: kod olu, retry YOK)",
            _cagri[0] == 3, _cagri[0])
    dogrula("V73b GERI CEKILME: beklemeler ARTAN ve kozmetik DEGIL (>=2 s, toplam <=10 s)",
            _uykular == list(GECICI_BEKLEME) and _uykular[0] >= 2
            and _uykular[1] > _uykular[0] and sum(_uykular) <= 10, _uykular)
    dogrula("V73c GERI CEKILME: tukenince GECICI diye sifir-disi cikar (sessiz degil)",
            "GECICI HATA" in _mesaj, _mesaj[:200])

    # ── 🔴 MUTASYON IDDIASI: kod tespiti no-op edilirse V65 KIRMIZI yanmali ──────
    # PROBE NEDEN BU: iddiayi OLU birakmamak icin probe, YALNIZ onarilan kod-tespit
    # kuralinin yakalayabilecegi bir yuke cekildi. Gercek 7429 zarfinda ag/soket
    # alt-dizelerinden HICBIRI yok ("timeout" yok — metin "CPU time limit"; "fetch
    # failed" yok — metin "A request ... failed"), "rate limit"/"too many requests"
    # de gecmiyor. Yani bu yuku GECICI yapan TEK sey `code: 7429` tespitidir; regex
    # oldurulunce vaka DUSMEK ZORUNDA. (Desen: denetim-kapisi-test.py MUT-BOS-LISTE.)
    _eski_kod_re = _KOD_RE
    globals()["_KOD_RE"] = re.compile(r"(?!)")             # MUT: kod tespiti NO-OP
    _mutant_tani = wrangler_hata_tanisi(_YUK_7429)
    globals()["_KOD_RE"] = _eski_kod_re
    dogrula("V74 MUT-KOD-NOOP: kod tespiti oldurulunce GERCEK 7429 yuku 'gecici' OLMAZ",
            _mutant_tani != "gecici", _mutant_tani)
    dogrula("V74b MUT geri alindi: 7429 yine GECICI (mutant kalici yan etki birakmadi)",
            wrangler_hata_tanisi(_YUK_7429) == "gecici")

    # ══ SEMA EKSENI — GOC INDEKSLERI (tek-yonlu kapi nobeti) ═════════════════════
    # OLCULEN ARIZA: ALTER'lar gecip `CREATE UNIQUE INDEX` DUSERSE kolonlar VAR olur ama
    # yaris korumasi YOKTUR; yazma kapisi yalniz KOLON yoklugunu gordugu icin INSERT'ler
    # gecer. O pencerede olusan tek bir ikiz satir indeksi KALICI olarak kurulamaz yapar.
    # Once-kirmizi: bu vakalarin HEPSI eski kodda YESIL/SESSIZDI (--sema 0, --durum 0).

    # V75 HAL AYRIMI: dort hal AYRI AYRI (biri digerini maskelemesin). _ad = siparisler
    # indeksi (Tablo adiyla sec) — K99 reklam_ref_gclid'i GOC_INDEKS'in SONUNA ekledi,
    # GOC_INDEKS[-1] artik siparisler'i gostermiyor (testler fiksturu siparisler uzerinden
    # kuruyor; reklam_ref_gclid orada YOK = IX_UYGULANMAZ = tum V75/V76/V79 yanlis hedef).
    _ad = next(ix["ad"] for ix in GOC_INDEKS if ix["tablo"] == "siparisler")
    _h = lambda c: {x["ad"]: x["hal"] for x in _kt_goc_kos(c, sema_hali)[2]}   # noqa: E731
    dogrula("V75a HAL: kanal/dis_no kolonu YOK -> UYGULANMAZ (kirmizi DEGIL)",
            _h(_kt_goc_conn(kanal_kolonu=False))[_ad] == IX_UYGULANMAZ)
    dogrula("V75b HAL: kolon VAR + indeks YOK -> INDEKS-YOK (eskiden YESIL gorunuyordu)",
            _h(_kt_goc_conn(reklam=True))[_ad] == IX_INDEKS_YOK)
    dogrula("V75c HAL: kolon VAR + indeks VAR -> KURULU",
            _h(_kt_goc_conn(reklam=True, indeks=True))[_ad] == IX_KURULU)
    dogrula("V75d HAL: ALTER'lar YARIDA (yalniz kanal eklendi) -> KOLON-YARIM",
            _h(_kt_goc_conn(yarim=True))[_ad] == IX_KOLON_YARIM)

    # V76 TEMIZ GOC: indeks kurulur, kurulusu DOGRULANIR, kolon_goc True doner.
    _c = _kt_goc_conn(reklam=True)
    _kod, _cikti, _sonuc = _kt_goc_kos(_c, kolon_goc)
    dogrula("V76 TEMIZ GOC: kismi UNIQUE indeks KURULUR + kolon_goc True",
            _sonuc is True and _ad in _kt_indeks_adlari(_c), _cikti[-300:])

    # V77 IKIZ SATIR: indeks kurulamaz -> kolon_goc FALSE + ikiz SAYILIR + SILINMEZ.
    _c = _kt_goc_conn(ikiz=2)
    _once_satir = _kt_siparis_sayisi(_c)
    _kod, _cikti, _sonuc = _kt_goc_kos(_c, kolon_goc)
    dogrula("V77a IKIZ: indeks kurulamayinca kolon_goc FALSE (sessiz basari YOK)",
            _sonuc is False, _cikti[-300:])
    dogrula("V77b IKIZ: ikiz satir SAYILIR ve 'ELLE TEMIZLIK' hukmu basilir",
            "IKIZ SATIR ZATEN VAR" in _cikti and "2 FAZLA satir" in _cikti
            and "ELLE TEMIZLIK" in _cikti, _cikti[-400:])
    dogrula("V77c IKIZ: arac HICBIR SATIR SILMEDI (veri silme mimar/Okan karari)",
            _kt_siparis_sayisi(_c) == _once_satir == 3,
            "once=%s sonra=%s" % (_once_satir, _kt_siparis_sayisi(_c)))

    # V78 SIRA SERTLESTIRMESI: `--sema` indeks teyit edilmeden 'tamam' DEMEZ.
    _kod, _cikti, _ = _kt_sema_kos(_kt_goc_conn(ikiz=2))
    dogrula("V78a --sema: yarida kalmis gocte SIFIR-DISI cikar",
            _kod != 0 and "GOC YARIDA KALDI" in _cikti, "kod=%s" % _kod)
    dogrula("V78b --sema: yarida kalmis gocte 'goc TAMAM' DEMEZ",
            "goc TAMAM" not in _cikti, _cikti[-300:])
    _kod2, _cikti2, _ = _kt_sema_kos(_kt_goc_conn())
    dogrula("V78c --sema: temiz gocte exit 0 + 'goc TAMAM' (yanlis-pozitif nobeti)",
            _kod2 == 0 and "goc TAMAM" in _cikti2, "kod=%s" % _kod2)

    # V79 --durum: "kolon VAR ama indeks YOK" AYRI ve GORUNUR hal (eskiden YESIL).
    _kod, _cikti, _ = _kt_durum_kos(_kt_goc_conn())
    dogrula("V79a --durum: kolon VAR + indeks YOK -> exit 1 + 'YARIDA KALMIS GOC'",
            _kod == 1 and "YARIDA KALMIS GOC" in _cikti and _ad in _cikti,
            "kod=%s" % _kod)
    dogrula("V79b --durum: tek-yonlu kapi RISKI adiyla soylenir",
            "tek-yonlu kapi" in _cikti, _cikti[-300:])
    _kod, _cikti, _ = _kt_durum_kos(_kt_goc_conn(indeks=True))
    dogrula("V79c --durum: indeks kuruluyken SEMA ekseni TEMIZ (yanlis-pozitif nobeti)",
            _kod == 0 and "teyit (SEMA ekseni)" in _cikti, "kod=%s | %s" % (_kod, _cikti[-300:]))

    # V79d KOLON YOKKEN ESKI DAVRANIS: goc kosmadan once arac PATLAMAZ, kirmizi YAKMAZ.
    _c = _kt_goc_conn(kanal_kolonu=False)
    _kod, _cikti, _sonuc = _kt_goc_kos(_c, kolon_goc)
    _dkod, _dcikti, _ = _kt_durum_kos(_kt_goc_conn(kanal_kolonu=False))
    dogrula("V79d KOLON YOK: kolon_goc True + --durum exit 0 (eski davranis KORUNDU)",
            _sonuc is True and _dkod == 0 and "YARIDA KALMIS GOC" not in _dcikti,
            "goc=%s durum=%s" % (_sonuc, _dkod))
    # V79e — ⚠️ IDDIA 1 Agu 2026'da DEGISTI (siparis ucu dali birlestirildi). ESKI hali
    # "kolon_goc kosunca da siparisler indeksi UYGULANMAZ kalir" diyordu; o DOGRUYDU cunku
    # kanal/dis_no kolonlari BU DOSYADA TANIMLI DEGILDI. Artik GOC_KOLON_SIPARIS onlari
    # tasiyor -> kolon_goc AYNI kosumda kolonlari ekler ve indeksi kurar. Eski cumleyi
    # zorla yesil tutmak, gocun calistigini gizlemek olurdu. Iddia ikiye ayrildi:
    dogrula("V79e1 --durum (goc KOSMAMIS db): siparisler indeksi UYGULANMAZ — gurultu YOK",
            "%s=%s" % (_ad, IX_UYGULANMAZ) in _dcikti, _dcikti[-300:])
    dogrula("V79e2 kolon_goc: kolonlar YOKKEN bile TEK kosumda ALTER + indeks + DOGRULAMA",
            ("%s=%s" % (_ad, IX_KURULU)) in _cikti and _ad in _kt_indeks_adlari(_c),
            _cikti[-300:])

    # V79f SKIP DALI (kolonlari goc TASIMAYAN kayit): DDL DENENMEZ, kirmizi de YANMAZ.
    # NEDEN AYRI FIKSTUR: V79e2'den sonra gercek kayitlarin hepsinin kolonu goc listesinde
    # -> "kolonlar hazir degilse atla" dali URETIMDE ULASILMAZ hale geldi. Olculmeyen dal
    # cururur: yarin goc listesinde OLMAYAN bir kolona dayali kayit eklenirse (baska bir
    # dal, baska bir tablo) bu dal `--sema`nin tamamini dusurmemeli.
    _sahte = list(GOC_INDEKS) + [{
        "ad": "sahte_ix", "tablo": "siparisler", "yayin": False,
        "gerekli": ("hic_olmayan_kolon",), "benzersiz": False,
        "sql": "CREATE INDEX IF NOT EXISTS sahte_ix ON siparisler(hic_olmayan_kolon);"}]
    _c2 = _kt_goc_conn(kanal_kolonu=False)
    _g = globals()
    _eski_kayit = _g["GOC_INDEKS"]
    try:
        _g["GOC_INDEKS"] = _sahte
        _kod, _cikti2, _sonuc2 = _kt_goc_kos(_c2, kolon_goc)
    finally:
        _g["GOC_INDEKS"] = _eski_kayit
    dogrula("V79f SKIP: kolonu olmayan kayitta DDL denenmez, kolon_goc True kalir",
            _sonuc2 is True and "sahte_ix=%s" % IX_UYGULANMAZ in _cikti2
            and "sahte_ix" not in _kt_indeks_adlari(_c2), _cikti2[-300:])

    # V80 IKIZ TANIM NOBETI: her kaydin BEYAN ettigi `ad`, SQL'i KOSTURUNCA olusan indeks
    # adiyla AYNI olmali; `gerekli` de DDL'in dokundugu TUM kolonlari kapsamali. Beyan ile
    # uygulama ayrisirsa hal makinesi sonsuza dek "INDEKS-YOK" der (ya da tersi: kirmizi
    # yanmasi gereken hal yesil kalir). Metin AYRISTIRMASI YOK — SQL gercekten kosulur.
    import sqlite3 as _sq
    _beyan_ok, _kapsam_ok, _hata = True, True, ""
    for _ix in GOC_INDEKS:
        _t = _sq.connect(":memory:")
        _t.executescript("CREATE TABLE %s (%s);"
                         % (_ix["tablo"], ", ".join("%s TEXT" % k for k in _ix["gerekli"])))
        try:
            _t.executescript(_ix["sql"])
        except _sq.Error as e:
            _kapsam_ok, _hata = False, "%s: %s" % (_ix["ad"], e)
            continue
        _olusan = {r[0] for r in _t.execute(
            "SELECT name FROM sqlite_master WHERE type='index' AND name NOT LIKE 'sqlite_%'")}
        if _olusan != {_ix["ad"]}:
            _beyan_ok, _hata = False, "%s -> %s" % (_ix["ad"], sorted(_olusan))
    dogrula("V80a IKIZ TANIM: beyan edilen indeks adi = SQL'in FIILEN kurdugu ad",
            _beyan_ok, _hata)
    dogrula("V80b IKIZ TANIM: `gerekli` listesi DDL'in dokundugu kolonlari KAPSIYOR",
            _kapsam_ok, _hata)
    dogrula("V80c SOZLESME: YAYIN_INDEKS kayittan turer (ara-maliyet-kapisi.py bunu import "
            "eder) ve yalniz urunler indekslerini tasir",
            len(YAYIN_INDEKS) == 2 and all("urunler" in s for s in YAYIN_INDEKS))

    print("\nSONUC: %d gecti, %d kaldi" % (gecen[0], kalan[0]))
    return 0 if kalan[0] == 0 else 1


# ── K434 ESZAMANLILIK IZI (10 Eki 2026; 17 Eki'de izden hukum, sonra --eszamanli-sil) ──
# NEDEN: K434 (5 Eki) "canli >=3 eszamanli push"ta SEQ TUKENDI / YEREL_YARIS kilidi gordu;
# sinif onarimi (407de895) main'de ama "canli >=3 eszamanli push" olcutu IZ OLMADIGI icin
# 6 gun olculemedi. Her CLI senkron kosumu bitiste TEK satir ekler; pencere (+-60 sn)
# icinde >=2 kosum varsa ozet satiri basilir. Dosya yazici kilidinin yanindadir (ortak
# git dizini) -> tum worktree'ler AYNI dosyayi gorur.
# 🔴 IZ SENKRONU DEGISTIRMEZ: iz hatasi stderr'e TEK uyari, rc/SystemExit AYNEN doner.
# 🔴 YALNIZ CLI: modulu import edip main()'i cagiran bataryalar (gercek kilit yolunu
#    kullananlar dahil) canli ize SAHTE kosum yazmasin diye iz `__name__ == "__main__"`
#    kosulunda acilir; kabul testi `eszamanli_izli`'yi dogrudan cagirir.
# 🔴 IZ BIRAKMA TAVANI: her yazimda 7 gunden eski satir duser; > 256 KB ise en eski yari.
IZ_DOSYA_ADI = "d1-eszamanli.log"
IZ_PENCERE_SN = 60
IZ_SAKLAMA_SN = 7 * 86400
IZ_TAVAN_BAYT = 256 * 1024
TUKENDI_IMZASI = "SEQ TAM SAYI ARALIGI TUKENDI"
_IZ = {"yazilan": 0, "kilit_bekleme_sn": 0.0, "seq_monoton": "OLCULEMEDI",
       "atanan_seq": {}}


def _iz_sifirla():
    _IZ.update({"yazilan": 0, "kilit_bekleme_sn": 0.0, "seq_monoton": "OLCULEMEDI",
                "atanan_seq": {}})


def iz_zaman(dt):
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def iz_zaman_coz(metin):
    return datetime.strptime(metin, "%Y-%m-%dT%H:%M:%S.%fZ").replace(tzinfo=timezone.utc)


def iz_satir_coz(satir):
    """Doner: {"bas": dt, "bitis": dt, alan: deger...} ya da None (bozuk satir)."""
    parca = satir.split()
    if len(parca) < 2:
        return None
    try:
        k = {"bas": iz_zaman_coz(parca[0]), "bitis": iz_zaman_coz(parca[1])}
    except ValueError:
        return None
    for p in parca[2:]:
        if "=" in p:
            ad, deger = p.split("=", 1)
            k[ad] = deger
    return k


def iz_yolu():
    """Yazici kilidiyle AYNI ortak git dizini (yazici_kilit_yolu fail-closed sys.exit eder)."""
    return os.path.join(os.path.dirname(yazici_kilit_yolu()), IZ_DOSYA_ADI)


def seq_monoton_olc(urunler, mevcut_seq, atanan):
    """Bu kosumun ATADIGI seq'ler katalog sirasinda komsulariyla kesin azalan mi? '1'/'0'.

    Plan kilit ICINDE kurulur ve geri-okuma yazilani dogrular; atanan seq D1'e giden
    degerdir. Atama yoksa bozulacak bir sey yok -> '1'."""
    birlesik = dict(mevcut_seq or {})
    birlesik.update(atanan)
    sira = [u.get("id") for u in urunler if isinstance(u, dict) and u.get("id")]
    sira = [uid for uid in dict.fromkeys(sira) if uid in birlesik]
    for i, uid in enumerate(sira):
        if uid not in atanan:
            continue
        for j, buyuk_olmali in ((i - 1, True), (i + 1, False)):
            if 0 <= j < len(sira):
                try:
                    komsu, kendi = float(birlesik[sira[j]]), float(birlesik[uid])
                except (TypeError, ValueError):
                    continue
                if (komsu <= kendi) if buyuk_olmali else (komsu >= kendi):
                    return "0"
    return "1"


def iz_sonuc(rc, hata):
    """Senkron kosumunun sonucunu iz sinifina indir. (rc, sonuc) doner."""
    metin = ""
    if isinstance(hata, SystemExit):
        if hata.code is None or isinstance(hata.code, int):
            rc = hata.code or 0
        else:
            rc, metin = 1, str(hata.code)
    elif hata is not None:
        rc, metin = 1, str(hata)
    if TUKENDI_IMZASI in metin:
        return rc, "TUKENDI"
    if rc == 5:
        return rc, "YEREL_YARIS"
    if rc in (0, 4):                    # 4 = baska makine lease'i -> yazma YAPILMADI
        return rc, "YAZDI" if (rc == 0 and _IZ["yazilan"] > 0) else "BOS"
    return rc, "HATA"


def iz_ekle(yol, satir, simdi):
    """O_APPEND + TEK write; ayni flock altinda 7 gun / 256 KB budamasi. Kalan kayitlari doner."""
    fd = os.open(yol, os.O_RDWR | os.O_APPEND | os.O_CREAT, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        os.write(fd, satir.encode("utf-8"))
        os.lseek(fd, 0, os.SEEK_SET)
        parcalar = []
        while True:
            p = os.read(fd, 65536)
            if not p:
                break
            parcalar.append(p)
        satirlar = b"".join(parcalar).decode("utf-8", "replace").splitlines(True)
        kalan = []
        for s in satirlar:
            k = iz_satir_coz(s)
            if k and (simdi - k["bas"]).total_seconds() <= IZ_SAKLAMA_SN:
                kalan.append(s)
        if sum(len(s.encode("utf-8")) for s in kalan) > IZ_TAVAN_BAYT:
            kalan = kalan[len(kalan) // 2:]
        if kalan != satirlar:
            os.ftruncate(fd, 0)
            os.write(fd, "".join(kalan).encode("utf-8"))
        return [iz_satir_coz(s) for s in kalan]
    finally:
        try:
            fcntl.flock(fd, fcntl.LOCK_UN)
        finally:
            os.close(fd)


def eszamanli_pencere(kayitlar, bas):
    return [k for k in kayitlar if abs((k["bas"] - bas).total_seconds()) <= IZ_PENCERE_SN]


def eszamanli_ozet(pencere):
    """n >= 2 ise D1_ESZAMANLI satiri, degilse None (gurultu yok)."""
    if len(pencere) < 2:
        return None
    bekleme = []
    for k in pencere:
        try:
            bekleme.append(float(k.get("kilit_bekleme_sn", "0")))
        except ValueError:
            pass
    return ("D1_ESZAMANLI=%d TUKENDI=%d YEREL_YARIS=%d KILIT_BEKLEME_MAX_SN=%.1f "
            "SEQ_MONOTON=%d" % (
                len(pencere),
                sum(1 for k in pencere if k.get("sonuc") == "TUKENDI"),
                sum(1 for k in pencere if k.get("sonuc") == "YEREL_YARIS"),
                max(bekleme or [0.0]),
                0 if any(k.get("seq_monoton") == "0" for k in pencere) else 1))


def eszamanli_izli(govde, yol=None, simdi=None):
    """govde()'yu kos, bitiste iz satiri ekle; rc / SystemExit / istisna AYNEN doner."""
    _iz_sifirla()
    bas = simdi or datetime.now(timezone.utc)
    t0 = time.monotonic()
    rc, hata = None, None
    try:
        rc = govde()
    except BaseException as e:                                     # noqa: BLE001
        hata = e
    try:
        _rc, sonuc = iz_sonuc(rc, hata)
        bitis = bas + timedelta(seconds=time.monotonic() - t0)
        satir = "%s %s pid=%d sonuc=%s kilit_bekleme_sn=%.1f seq_monoton=%s\n" % (
            iz_zaman(bas), iz_zaman(bitis), os.getpid(), sonuc,
            _IZ["kilit_bekleme_sn"], _IZ["seq_monoton"])
        kayitlar = iz_ekle(yol or iz_yolu(), satir, bitis)
        ozet = eszamanli_ozet(eszamanli_pencere([k for k in kayitlar if k], bas))
        if ozet:
            print(ozet, flush=True)
    except (Exception, SystemExit) as e:                           # noqa: BLE001
        neden = (str(e.code) if isinstance(e, SystemExit) else str(e)).strip()
        sys.stderr.write("!! D1 ESZAMANLI IZI YAZILAMADI (%s: %s) — senkron sonucu "
                         "DEGISMEDI.\n" % (type(e).__name__, (neden.splitlines() or [""])[0][:200]))
    if hata is not None:
        raise hata
    return rc


def eszamanli_rapor(yol=None, simdi=None):
    """Son 7 gunun ozeti TEK satir (salt okuma; dosya yoksa sifirlar)."""
    simdi = simdi or datetime.now(timezone.utc)
    yol = yol or iz_yolu()
    kayitlar = []
    if os.path.exists(yol):
        with open(yol, encoding="utf-8", errors="replace") as f:
            for s in f:
                k = iz_satir_coz(s)
                if k and (simdi - k["bas"]).total_seconds() <= IZ_SAKLAMA_SN:
                    kayitlar.append(k)
    kayitlar.sort(key=lambda k: k["bas"])
    en_buyuk = max([len(eszamanli_pencere(kayitlar, k["bas"])) for k in kayitlar] or [0])
    # OLAY = +-60 sn zinciriyle bagli, >=2 kosumlu kume.
    olay, kume, onceki = 0, 0, None
    for k in kayitlar:
        if onceki is not None and (k["bas"] - onceki).total_seconds() <= IZ_PENCERE_SN:
            kume += 1
        else:
            olay += 1 if kume >= 2 else 0
            kume = 1
        onceki = k["bas"]
    olay += 1 if kume >= 2 else 0
    return ("D1_ESZAMANLI_RAPOR gun=7 kosum=%d eszamanli_olay=%d en_buyuk_n=%d tukendi=%d "
            "yerel_yaris=%d seq_monoton_ihlal=%d" % (
                len(kayitlar), olay, en_buyuk,
                sum(1 for k in kayitlar if k.get("sonuc") == "TUKENDI"),
                sum(1 for k in kayitlar if k.get("sonuc") == "YEREL_YARIS"),
                sum(1 for k in kayitlar if k.get("seq_monoton") == "0")))


def eszamanli_sil(yol=None):
    yol = yol or iz_yolu()
    if os.path.exists(yol):
        os.remove(yol)
        return "D1_ESZAMANLI_SIL=SILINDI yol=%s" % yol
    return "D1_ESZAMANLI_SIL=YOKTU yol=%s" % yol


def argumanlari_oku():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sema", action="store_true", help="semayi kur")
    ap.add_argument("--kuru", action="store_true", help="yazmadan ne yapacagini soyle")
    ap.add_argument("--durum", action="store_true", help="D1 durumu (sayi + icerik ekseni)")
    ap.add_argument("--seq-normalize", action="store_true", dest="seq_normalize",
                    help="YALNIZ seq kolonunu urunler.json kanonik sirasindan tam sayi yaz")
    ap.add_argument("--hizli", action="store_true",
                    help="--durum ile: ICERIK eksenini ATLA (yalniz sayi; ~5 s ucuz)")
    ap.add_argument("--kendini-test", action="store_true", dest="kendini",
                    help="OFFLINE kabul testi (sqlite fikstur; canli D1'e DOKUNMAZ)")
    ap.add_argument("--bayatlik", action="store_true",
                    help="YALNIZ olc: bu agac uzak main'in UCUNDA mi? (D1'e DOKUNMAZ; "
                         "UC -> 0, BAYAT/OLCULEMEDI -> 1). CI adimi bunu on-kosul yapar.")
    # KATALOG KAYNAGI (bkz. kaynak_coz ustundeki blok). BAYRAKSIZ DAVRANIS DEGISMEZ.
    ap.add_argument("--kaynak", default=None,
                    help="katalogu BU dosyadan oku (varsayilan: calisma agaci)")
    ap.add_argument("--head", action="store_true",
                    help="katalogu COMMIT'LI HEAD'den oku (git show HEAD:urunler.json) — "
                         "agactaki commit'lenmemis urunler senkrona GIRMEZ")
    # SILME KARANTINASI — bkz. tools/uzlastirici_karantina.py bas blogu.
    # BAYRAKSIZ DAVRANIS DEGISMEZ (pre-push kancasi / CI senkron adimi bayraksiz kosar).
    # Senkron kolunda: FAZLA id'ler ILK gozlemde SILINMEZ, damgaya yazilir; FARKLI bir
    # origin/main SHA'sindaki IKINCI gozlemde silinir; damga okunamazsa FAIL-CLOSED.
    # --durum kolunda: KARANTINADAKI id'ler drift HUKMUNDEN muaf tutulur (yalniz TEYIT
    # adimi icin — onarim ONCESI olcum bayraksiz kosar ve sapmayi TAM basar).
    ap.add_argument("--karantina-damgasi", dest="karantina_damgasi", default=None,
                    metavar="YOL",
                    help="D1'de FAZLA satirlarin silinmesini IKI GOZLEME yay (karantina "
                         "damgasi dosyasi). Damga okunamazsa SILME YAPILMAZ.")
    # --adim: TEK python3 cagrisi olarak `deploy.yml` "Katalogu D1'e senkronla"
    # adiminin bash kolunu (secret/bayatlik/rc=4 atlama) ikame eder. K80 (YENI CI
    # ADIMI HUKUM KAPISI) bash metakarakterli yeni satirlari OLCULEMEDI sayip
    # push'u reddediyor; --adim ayni mantigi Python'da ifade eder. Cagri kodu:
    #   python3 tools/d1-sync.py --adim
    # Davranis birebir (kimlik 5 Agu): secret YOK → 0; bayat != 0 → 0; canli
    # lease (d1-sync.py rc=4) → "D1 YAZICI UCUSTA..." + "D1_SENKRON=ATLANDI..."
    # + 0; gercek hata → d1-sync.py'nin rc'si disari (fail-closed).
    ap.add_argument("--adim", action="store_true",
                    help="CI senkron adimi: secret/bayatlik/rc=4 tek Python surecinde.")
    # K434 ESZAMANLILIK IZI (bkz. IZ_DOSYA_ADI blogu) — ikisi de D1'e DOKUNMAZ.
    ap.add_argument("--eszamanli-rapor", action="store_true", dest="eszamanli_rapor",
                    help="son 7 gun D1 senkron eszamanlilik izi ozeti (tek satir)")
    ap.add_argument("--eszamanli-sil", action="store_true", dest="eszamanli_sil",
                    help="eszamanlilik izi dosyasini sil (K434 kapanisi)")
    return ap.parse_args()


def _main(a):

    # Yazici kilitleri wrapper'da kaynak/D1 okumalarindan ONCE alinir; aksi halde ikinci
    # surec bayat planini kilit disinda kurup birincinin yazisini sonradan geri alabilir.
    # 🔴 SIRA: kaynak, katalogu okuyan HER daldan (senkron / --durum / --kuru) ONCE
    # baglanir. Bayrak verilmediyse modul sabitine DOKUNULMAZ -> bugunku davranis BAYT
    # AYNI (kancalar buna bagli). Verildiyse GURULTULU basilir: sessiz kaynak degisimi,
    # kapatmaya calistigimiz hatanin ta kendisi olurdu.
    _kaynak_yolu, _kaynak_beyan, _kaynak_gecici = kaynak_coz(a.kaynak, a.head)
    if _kaynak_yolu:
        _adet = kaynak_dogrula(_kaynak_yolu)
        _yalniz_k, _yalniz_a, _hash_farki = kaynak_sapmasi(_kaynak_yolu)
        globals()["URUNLER"] = _kaynak_yolu
        print("KATALOG KAYNAGI: %s — %d benzersiz id" % (_kaynak_beyan, _adet))
        print("  calisma agacindan SAPMA: yalniz kaynakta %d · yalniz agacta %d · "
              "hash farki %d" % (len(_yalniz_k), len(_yalniz_a), len(_hash_farki)))
        for _etiket, _liste in (("agacta VAR kaynakta YOK (senkrona GIRMEYECEK)", _yalniz_a),
                                ("kaynakta VAR agacta YOK", _yalniz_k),
                                ("iki tarafta da VAR ama ICERIGI FARKLI", _hash_farki)):
            if _liste:
                print("   - %s: %d — %s%s"
                      % (_etiket, len(_liste), ", ".join(_liste[:5]),
                         " ..." if len(_liste) > 5 else ""))

    if a.kendini:
        sys.exit(kendini_test())

    if a.bayatlik:
        b = bayatlik_olc()
        print("bayatlik: %s — %s" % (b["durum"], b["sebep"]))
        print("  HEAD=%s · uzak %s ucu=%s"
              % (str(b["head"])[:12], UZAK_DAL, str(b["uzak"])[:12]))
        sys.exit(0 if b["durum"] == "UC" else 1)

    if a.seq_normalize:
        seq_normalize(urunleri_oku())
        return

    if a.sema:
        with open(SEMA, encoding="utf-8") as f:
            if _dagitik_kilit_token:
                dagitik_kilit_yenile(_dagitik_kilit_token)
            yaz, _ = dosya_calistir(f.read())
        # 🔴 SIRA SERTLESTIRMESI: burada "sema kuruldu" DENMEZ. Sema dosyasi uygulandi
        # demek goc BITTI demek DEGIL — kolon ALTER'lari ve INDEKSLER daha kosmadi ve
        # indeks DOGRULANMADAN "tamam" hukmu basmak, tek-yonlu kapi acan sessiz basaridir.
        print("sema dosyasi uygulandi (yazilan satir: %d) — goc HENUZ tamam degil" % yaz)
        if not kolon_goc():   # tablo zaten varsa CREATE atlanir -> eksikleri ALTER ekler
            sys.exit(
                "!! GOC YARIDA KALDI — 'sema kuruldu' DENMEZ.\n"
                "   Kolonlar eklenmis olabilir ama en az bir indeks KURULMADI. Kismi UNIQUE\n"
                "   indeks yoksa yaris KORUMASIZDIR: o pencerede olusacak ikiz satir indeksi\n"
                "   KALICI olarak kurulamaz hale getirir (--sema her kosumda duser).\n"
                "   Yukaridaki hal satirlarina bak; ikiz sayimi ve 3 adimli geri alma orada.")
        print("goc TAMAM: kolonlar + indeksler DOGRULANDI ✅")
        return

    if a.durum:
        r = sorgu("SELECT COUNT(*) AS n FROM urunler")
        n = ((r[0].get("results") or [{}])[0] or {}).get("n")
        r = sorgu("SELECT anahtar, deger FROM senkron")
        senkron_satirlari = (r[0].get("results") or []) if r else []
        print("D1 urun sayisi:", n)
        for s in senkron_satirlari:
            print("  %s = %s" % (s["anahtar"], s["deger"]))
        # FAIL-LOUD teyit: D1 satir sayisi urunler.json'daki BENZERSIZ id sayisiyla ORTUSMELI.
        # Eskiden --durum yalniz sayiyi BASIP exit 0 donerdi -> insan/hook/CI iki sayiyi ELLE
        # kiyaslamak zorundaydi ve kiyaslamayan "yesil" gorup gecerdi (Ege bayat katalog okur =
        # SESSIZ satis kaybi). Artik uyumsuzlukta exit 1: pre-push hook mesajinin ve CLAUDE.md'nin
        # isaret ettigi 'teyit' fiilen bir KAPI olur.
        urunler = urunleri_oku()
        benzersiz = len({u.get("id") for u in urunler if u.get("id")})
        print("urunler.json benzersiz id:", benzersiz)
        sorunlar = []
        if durum_uyumlu(n, benzersiz):
            print("teyit (SAYI ekseni): D1 == urunler.json benzersiz (%d) ✅" % benzersiz)
        else:
            sorunlar.append(
                "SAYI EKSENI DRIFT: D1=%s != urunler.json benzersiz=%d — senkron kacmis "
                "olabilir; Ege bayat katalog goruyor (yeni urunu ONEREMEZ)." % (n, benzersiz))

        # ── SAYAC EKSENI (K237, 20 Agu) — senkron.urun_sayisi D1 COUNT(*)'una ESIT mi? ──
        # NEDEN AYRI EKSEN: yukaridaki SAYI ekseni D1 COUNT(*)'u urunler.json'daki
        # BENZERSIZ id sayisiyla kiyaslar — 'urun_sayisi' satirinin KENDISI hic
        # DOGRULANMIYORDU, yalniz yukarida HAM BASILIYORDU. Bir kosum urunler.json ile
        # AYNI kalsa bile (SAYI ekseni yesil), D1'e giren satirlar 'urun_sayisi'
        # adiminda kesilen bir kosumdan gelmisse senkron sayaci BAYAT KALIR ve bu
        # SESSIZCE gecerdi (K237: D1=29602 == urunler.json=29602 iken bile urun_sayisi
        # 29573'te donuk kalabilirdi). FAIL-LOUD: satir yoksa ya da n'den FARKLIYSA exit 1.
        urun_sayisi_kayit = next(
            (s.get("deger") for s in senkron_satirlari if s.get("anahtar") == "urun_sayisi"),
            None)
        if sayac_uyumlu(n, urun_sayisi_kayit):
            print("teyit (SAYAC ekseni): senkron.urun_sayisi == D1 COUNT(*) (%s) ✅" % n)
        elif urun_sayisi_kayit is None:
            sorunlar.append(
                "SAYAC EKSENI: senkron.urun_sayisi satiri YOK — D1 gercek sayisi (%s) ile "
                "kiyaslanamiyor (fail-closed)." % n)
        else:
            sorunlar.append(
                "SAYAC EKSENI DRIFT: senkron.urun_sayisi=%s != D1 gercek sayisi=%s — son "
                "basarili yazim ile D1'in bugunku hali ayrismis (K237 sinifi: parca-parca "
                "yazan bir kosum sayaç adimina VARMADAN kesilmis olabilir, ya da D1'e baska "
                "bir yoldan satir girmis). Coz: python3 tools/d1-sync.py   (tam senkron "
                "sayaci yeniden yazar)." % (urun_sayisi_kayit, n))

        # ── SEQ EKSENI — HASH DISI ama kanonik katalog sirasindan TURETILIR ─────────
        r_seq = sorgu("SELECT id, seq FROM urunler")
        seq_satirlar = (r_seq[0].get("results") or []) if r_seq else []
        seq_mevcut = {s["id"]: s.get("seq") for s in seq_satirlar}
        seq_kesirli, seq_sapma, seq_ornek = seq_sira_hali(urunler, seq_mevcut)
        print("seq ekseni: tam-sayi-olmayan=%d · kanonik-siradan-sapan=%d"
              % (len(seq_kesirli), len(seq_sapma)))
        for uid, deger, konum, canli_uid in seq_ornek:
            print("   - %s : canli seq=%r · beklenen konum=%d · o konumdaki canli id=%s"
                  % (uid, deger, konum, canli_uid))
        if seq_kesirli or seq_sapma:
            sorunlar.append(
                "SEQ EKSENI DRIFT: %d tam-sayi-olmayan + %d kanonik siradan sapan satir. "
                "Coz: python3 tools/d1-sync.py --seq-normalize"
                % (len(seq_kesirli), len(seq_sapma)))
        else:
            print("teyit (SEQ ekseni): seq tam sayi ve urunler.json sirasinda monoton ✅")

        # ── SEMA EKSENI (goc indeksleri) — "kolon VAR ama indeks YOK" AYRI HAL ────────
        # NEDEN BURADA: bu hal eskiden --durum'da GORUNMEZDI (sayi da icerik de tutar) ->
        # yarida kalmis bir goc YESIL raporlaniyordu. Maliyet: tablo basina 1 PRAGMA +
        # 1 sqlite_master SELECT'i (~birkac saniye); ikiz SAYIMI yalnizca BOZUK halde
        # kosar. --hizli bunu ATLAMAZ: sema hali sayi/icerik ekseninden BAGIMSIZ ve ucuz.
        hal = sema_hali()
        print("sema ekseni (goc indeksleri): "
              + " · ".join("%s=%s" % (h["ad"], h["hal"]) for h in hal))
        sema_sorun = sema_sorunlari(hal)
        if sema_sorun:
            for s in sema_sorun:
                print("   " + s)
            sorunlar.append(
                "SEMA EKSENI: YARIDA KALMIS GOC — %d indeks hali BOZUK (ayrinti yukarida). "
                "Coz: python3 tools/d1-sync.py --sema"
                % sum(1 for h in hal if h["hal"] in (IX_INDEKS_YOK, IX_KOLON_YARIM)))
        else:
            print("teyit (SEMA ekseni): beyan edilen goc indekslerinin hali temiz ✅")

        # ── TURETILMIS KOLON EKSENI (4.) — urun_hash'in KAPSAMADIGI kolonlar ───────
        # NEDEN VARSAYILAN ACIK: bu eksenin var olma sebebi, UC eksenin de YESIL yanarken
        # kolonun bayat kalabilmesiydi. Ayri bir bayrakta dursa merge-kapisi'nin zorunlu
        # D1 teyidi ayni korlukte kalirdi. --hizli BEYAN EDEREK atlar (sessiz atlama YOK).
        # MALIYET (olculdu, 20.850 urun): yerel turetim 18,0 s (model_kanon 12,9 · marka_arama
        # 4,9 · marka_kanon 0,2) + 1 SELECT. Karsiligi: kolon bayatligi artik SESSIZ degil.
        if a.hizli:
            print("!! TURETILMIS KOLON EKSENI ATLANDI (--hizli): konfigur/taban_fiyat/"
                  "marka_kanon/model_kanon/marka_arama urun_hash'in DISINDADIR -> ICERIK "
                  "ekseni onlari GORMEZ. Tam teyit: --hizli'siz kos.")
        else:
            t0 = time.time()
            tablo_kolonlari = kolonlari_oku("urunler")
            thal = turetilmis_eksen(urunler, tablo_kolonlari,
                                    turetilmis_mevcut(tablo_kolonlari))
            acik = kapsam_acigi(tablo_kolonlari)
            print("turetilmis kolon ekseni (urun_hash KAPSAMI DISI, %.2f s): "
                  % (time.time() - t0)
                  + " · ".join("%s=%s%s" % (h["kolon"], h["hal"],
                                            "" if h["sayi"] in (None, 0)
                                            else "(%d)" % h["sayi"]) for h in thal))
            turetilmis_sorun = turetilmis_sorunlari(thal, acik)
            if turetilmis_sorun:
                for s in turetilmis_sorun:
                    print("   " + s)
                sorunlar.append(
                    "TURETILMIS KOLON EKSENI: %d kolon BAYAT/OLCULEMEDI (ayrinti yukarida) "
                    "— SAYI, SEMA ve ICERIK eksenlerinin UCU DE bu hale KORDUR."
                    % len(turetilmis_sorun))
            else:
                print("teyit (TURETILMIS KOLON ekseni): %d hash-disi kolonun canli degeri "
                      "uretici govdenin bugun urettigiyle birebir ✅ "
                      "(eksen disi + GEREKCELI: %s)"
                      % (len(thal), ", ".join(sorted(EKSEN_DISI))))

        # ── ICERIK EKSENI (urun_hash) — VARSAYILAN ACIK ────────────────────────────
        # NEDEN VARSAYILAN: merge-kapisi'nin zorunlu D1 teyidi `d1-sync.py --durum` cagirir.
        # Eksen ayri bir bayrakta olsaydi (or. --derin) o kapi 31 Tem vakasina KOR kalmaya
        # devam ederdi (sayi tutuyor, icerik bayat). Maliyeti olculdu ve KABUL EDILEBILIR:
        # 15.163 satirin id+hash'i = tek SELECT, 5,2 s, rows_read 15.163, ~1,6 MB (hesap
        # Workers Paid; gunluk okuma kotasinin binde biri bile degil). Aceleci kullanim icin
        # --hizli BEYAN EDILEREK atlar ve neyin olculmedigini BASAR (sessiz atlama YOK).
        if a.hizli:
            print("!! ICERIK EKSENI ATLANDI (--hizli): ALAN guncellemesi satir SAYISINI "
                  "DEGISTIRMEZ -> sayi tutarken D1 icerigi BAYAT olabilir. Tam teyit: "
                  "--hizli'siz kos.")
        else:
            t0 = time.time()
            r = sorgu("SELECT id, hash FROM urunler")
            satirlar = (r[0].get("results") or []) if r else []
            okunan = ((r[0].get("meta") or {}).get("rows_read") or 0) if r else 0
            sure = time.time() - t0
            d1_hash = {s["id"]: s["hash"] for s in satirlar}
            uyusmaz, eksik, fazla = icerik_ekseni(urunler, d1_hash)
            print("icerik ekseni (urun_hash): %d D1 satiri | okunan satir: %d | %.2f s"
                  % (len(d1_hash), okunan, sure))
            # ── KARANTINA MUAFIYETI (YALNIZ --karantina-damgasi ile) ────────────────
            # NEDEN: karantina, ILK gozlemde silmeyi BILEREK ertelemektir. Teyit adimi
            # bu erteledigimiz satirlari "onarilamadi" sayarsa kosum HER karantina
            # aciliminda kirmizi yanar ve karantina fiilen geri alinir. Muafiyet YALNIZ
            # TEYIT adiminda (bayrakli cagride) uygulanir: onarim ONCESI olcum adimi
            # bayraksiz kosar, sapmayi TAM basar ve `d1-sapma-damgasi` alarm kanali
            # AYNEN kirmizi yakar -> sapma SUSTURULMUS OLMAZ.
            # FAIL-CLOSED: damga yoksa/bozuksa muaf kume BOStur (muafiyet KANIT ister).
            karantinali = []
            if a.karantina_damgasi:
                muaf = uzlastirici_karantina.karantinadaki(a.karantina_damgasi)
                karantinali = [u for u in fazla if u in muaf]
                fazla = [u for u in fazla if u not in muaf]
            print("  hash UYUSMAZ: %d | D1'de EKSIK: %d | D1'de FAZLA: %d%s"
                  % (len(uyusmaz), len(eksik), len(fazla),
                     (" (KARANTINADA, hukumden MUAF: %d)" % len(karantinali))
                     if karantinali else ""))
            for uid, b, v in uyusmaz[:10]:
                print("   - %s : urunler.json %s · D1 %s (D1 BAYAT)" % (uid, b, v))
            for uid in eksik[:10]:
                print("   - %s : D1'de YOK (Ege bu urunu ONEREMEZ)" % uid)
            for uid in fazla[:10]:
                print("   - %s : D1'de FAZLA (urunler.json'da yok)" % uid)
            for uid in karantinali[:10]:
                print("   - %s : D1'de FAZLA ama KARANTINADA (ilk gozlem — bu kosumda "
                      "SILINMEZ, ikinci gozlemde farkli origin/main SHA'si aranir)" % uid)
            if uyusmaz or eksik or fazla:
                sorunlar.append(
                    "ICERIK EKSENI DRIFT: %d bayat hash + %d eksik + %d fazla — SAYI tutsa "
                    "bile D1 icerigi urunler.json ile AYNI DEGIL (Ege bayat veri goruyor)."
                    % (len(uyusmaz), len(eksik), len(fazla)))
            else:
                print("teyit (ICERIK ekseni): %d urunun urun_hash'i D1 ile birebir ✅"
                      % len(d1_hash))

        if sorunlar:
            sys.exit("!! D1 SENKRON DRIFT:\n" + "\n".join("   " + s for s in sorunlar)
                     + "\n   Coz: python3 tools/d1-sync.py   (yerelde wrangler oturumu; "
                       "token gerekmez)")
        return

    urunler = urunleri_oku()
    # Tablo kolonlari TEK PRAGMA ile okunur (her kolon icin ayri sorgu = ayri wrangler
    # cagrisi = ~2,6 s bosuna).
    tablo_kolonlari = kolonlari_oku("urunler")
    # ZORUNLU kolonlar: yoksa satir_sql'in INSERT'i "no such column" ile duser ve parca
    # parca YARIM yazma birakir. FAIL-LOUD ve ONCEDEN: tek satirlik tani, yarim yazma yok.
    eksik_zorunlu = [k for k in ZORUNLU_KOLONLAR if k not in tablo_kolonlari]
    if eksik_zorunlu:
        sys.exit("!! D1 SEMASI ESKI — icerik upsert'i icin ZORUNLU kolon(lar) YOK: %s\n"
                 "   Bu kolonlar satir_sql'in INSERT listesindedir; olmadan HER upsert\n"
                 "   'no such column' ile duser (yarim yazma riski).\n"
                 "   Coz: python3 tools/d1-sync.py --sema   (once semayi kur, sonra senkron)"
                 % ", ".join(eksik_zorunlu))
    # KONFIGUR kolonu canli tabloda VAR mi? Yoksa (--sema henuz kosmadi) SELECT'e KONMAZ ve
    # konfigur senkronu ATLANIR — katalog senkronu (Ege'nin hayat damari) akmaya devam eder.
    konfigur_kolonu = "konfigur" in tablo_kolonlari
    # MARKA_KANON kolonu icin AYNI kosullu desen (bkz. d1_mevcut docstring'i): kolon canliya
    # ALTER ile girmeden bu kod push'lansa bile SELECT'e KONMAZ -> "no such column" ile
    # HERKESIN push'unu kiran sema SIRASI tuzagi yapisal olarak kapanir.
    marka_kanon_kolonu = "marka_kanon" in tablo_kolonlari
    # MODEL_KANON kolonu icin de AYNI kosullu desen (marka_kanon ile birebir): bu dal
    # ALTER'dan ONCE alinsa bile kolon SELECT'e KONMAZ, kimsenin push'u kirilmaz.
    model_kanon_kolonu = "model_kanon" in tablo_kolonlari
    # MARKA_ARAMA kolonu icin de AYNI kosullu desen (bu kolon canliya HENUZ girmedi; dal
    # ALTER'dan ONCE main'e alinsa bile senkron akmaya devam eder).
    marka_arama_kolonu = "marka_arama" in tablo_kolonlari
    (mevcut, mevcut_taban, mevcut_seq, mseq, mevcut_konfigur,
     mevcut_marka_kanon, mevcut_model_kanon, mevcut_marka_arama) = d1_mevcut(
        konfigur_kolonu, marka_kanon_kolonu, model_kanon_kolonu, marka_arama_kolonu)
    baskilar = baski_haritasi()
    tabanlar = taban_fiyat_haritasi()
    konfigurlar, konfigur_atlanan = konfigur_haritasi_d1(urunler)
    marka_kanonlar, marka_kanon_sebep = ({}, "kolon YOK")
    if marka_kanon_kolonu:
        marka_kanonlar, marka_kanon_sebep = marka_kanon_haritasi(urunler)
    model_kanonlar, model_kanon_sebep = ({}, "kolon YOK")
    if model_kanon_kolonu:
        model_kanonlar, model_kanon_sebep = model_kanon_haritasi(urunler)
    marka_aramalar, marka_arama_sebep = ({}, "kolon YOK")
    if marka_arama_kolonu:
        marka_aramalar, marka_arama_sebep = marka_arama_haritasi(urunler)
    # baski YETKISI = gizli kayit dosyasi bu ortamda VAR mi? YOKSA (CI) baski'ya HIC dokunma
    # (yoksa CI baski'yi D1'den silerdi). VARSA (yerel) baski'yi ayrica senkronla.
    baski_yetki = os.path.exists(KAYNAKLAR)
    print("urunler.json: %d urun | D1: %d urun | gizli baski kaydi: %d | baski yetki: %s | taban fiyat semasi: %d | konfigur semasi: %d"
          % (len(urunler), len(mevcut), len(baskilar),
             "EVET" if baski_yetki else "HAYIR (baski atlanir)", len(tabanlar),
             len(konfigurlar)))
    print("kanonik marka uyeligi (marka_kanon): %s"
          % ("%d urun" % len(marka_kanonlar) if marka_kanon_kolonu and not marka_kanon_sebep
             else "ATLANDI (%s)" % marka_kanon_sebep))
    print("kanonik model uyeligi (model_kanon): %s"
          % ("%d urun" % len(model_kanonlar) if model_kanon_kolonu and not model_kanon_sebep
             else "ATLANDI (%s)" % model_kanon_sebep))
    print("marka sorgusu eslesmesi (marka_arama): %s"
          % ("%d urun" % len(marka_aramalar) if marka_arama_kolonu and not marka_arama_sebep
             else "ATLANDI (%s)" % marka_arama_sebep))
    if not konfigur_kolonu:
        print("!! KONFIGUR KOLONU YOK — konfigur senkronu ATLANDI (katalog senkronu devam eder).\n"
              "   Coz: python3 tools/d1-sync.py --sema")
    if not marka_kanon_kolonu:
        print("!! MARKA_KANON KOLONU YOK — kanonik marka senkronu ATLANDI (katalog senkronu\n"
              "   devam eder; uc HENUZ bu kolonu okumamali).\n"
              "   Coz: python3 tools/d1-sync.py --sema")
    elif marka_kanon_sebep:
        # 🔴 TURETILEMEDI = "BOSALT" DEGIL "DOKUNMA". Bos harita ile plan kosulsaydi TUM
        # katalog '[]' olur ve uc her markayi bos gosterirdi (tek okuma hatasi -> katalog
        # capinda sessiz kayip). Bu yuzden SENKRON ATLANIR ve GURULTULU basilir.
        print("!! MARKA_KANON TURETILEMEDI — kolon OLDUGU GIBI birakildi (bayat > bos): %s\n"
              "   Coz: python3 tools/marka-invaryant-kapisi.py   (ayni tek kaynagi olcer)"
              % marka_kanon_sebep)
    if not model_kanon_kolonu:
        print("!! MODEL_KANON KOLONU YOK — kanonik model senkronu ATLANDI (katalog senkronu\n"
              "   devam eder; uc HENUZ bu kolonu okumamali).\n"
              "   Coz: python3 tools/d1-sync.py --sema")
    elif model_kanon_sebep:
        # 🔴 marka_kanon ile AYNI gerekce: TURETILEMEDI = "BOSALT" DEGIL "DOKUNMA".
        print("!! MODEL_KANON TURETILEMEDI — kolon OLDUGU GIBI birakildi (bayat > bos): %s\n"
              "   Coz: python3 tools/model-kanon-d1-test.py   (ayni tek kaynagi olcer)"
              % model_kanon_sebep)
    if not marka_arama_kolonu:
        print("!! MARKA_ARAMA KOLONU YOK — marka sorgusu senkronu ATLANDI (katalog senkronu\n"
              "   devam eder; uc `?q=<marka>` icin HENUZ bu kolonu okumamali).\n"
              "   Coz: python3 tools/d1-sync.py --sema")
    elif marka_arama_sebep:
        # 🔴 marka_kanon/model_kanon ile AYNI gerekce: TURETILEMEDI = "BOSALT" DEGIL "DOKUNMA".
        # Bos harita ile plan kosulsaydi TUM katalog '[]' olur ve uc HER marka sorgusuna
        # BOS donerdi (tek okuma hatasi -> katalog capinda sessiz kayip).
        print("!! MARKA_ARAMA TURETILEMEDI — kolon OLDUGU GIBI birakildi (bayat > bos): %s\n"
              "   Coz: python3 tools/marka-arama-d1-test.py   (ayni tek kaynagi olcer)"
              % marka_arama_sebep)
    if konfigur_atlanan:
        # GURULTU: bozuk konfigur SESSIZCE dusmesin. Kolon '' yapilir -> Worker fail-closed
        # 400 (WhatsApp); CI'daki bundle kapisi ayni veriyi zaten kirmizi yakar.
        print("!! BOZUK KONFIGUR (D1'de BOSALTILIR — urun kartla odenemez, WhatsApp'a duser): %d kayit"
              % len(konfigur_atlanan))
        for uid, sebep in konfigur_atlanan:
            print("   - %s: %s" % (uid, sebep))
        print("   Coz: python3 tools/konfigur-bundle-kapisi.py   (ayni veriyi dogrular)")

    # GERI-OKUMA IZI: plan fonksiyonlari SQL'i uretirken "hangi satirin hangi alani hangi
    # degere gelmeli" kaydini buraya birakir; yazmadan SONRA bu kayit D1'den geri okunup
    # dogrulanir (bkz. GERI_OKUMA_KOLONLARI bloku).
    izleme = []
    _IZ["atanan_seq"] = {}
    yeni, degisen, baski_guncelle, silinen, gorulen = diff_plan(
        urunler, mevcut, baskilar, baski_yetki, mseq, mevcut_seq, izleme)
    try:                                                          # K434 izi: olcum, karar DEGIL
        _IZ["seq_monoton"] = seq_monoton_olc(urunler, mevcut_seq, _IZ["atanan_seq"])
    except Exception:                                             # noqa: BLE001
        _IZ["seq_monoton"] = "OLCULEMEDI"
    # TABAN FIYAT senkronu: baski'dan BAGIMSIZ + HASH'ten bagimsiz (git'te oldugu icin
    # yetki kapisi da yok — CI da yerel de ayni degeri gorur). Yeni urun taban_fiyat'i
    # INSERT DEFAULT 0 alir, bu UPDATE (ifade sirasinda INSERT'ten SONRA) fiyatini yazar.
    taban_guncelle = taban_plan(urunler, tabanlar, mevcut_taban, izleme)
    # KONFIGUR senkronu: taban_fiyat ile AYNI desen (hash'ten bagimsiz + hedefli UPDATE).
    # Kolon yoksa BOS liste (yukarida gurultulu basildi).
    konfigur_guncelle = (konfigur_plan(urunler, konfigurlar, mevcut_konfigur, izleme)
                         if konfigur_kolonu else [])
    # MARKA_KANON senkronu: konfigur ile AYNI desen. TURETILEMEDIYSE plan KOSULMAZ (bos
    # harita ile kosmak kolonu topluca '[]' yapardi — bkz. yukaridaki gurultulu uyari).
    marka_kanon_guncelle = (marka_kanon_plan(urunler, marka_kanonlar, mevcut_marka_kanon,
                                             izleme)
                            if (marka_kanon_kolonu and not marka_kanon_sebep) else [])
    # MODEL_KANON senkronu: marka_kanon ile AYNI desen ve AYNI fail-closed yonu.
    model_kanon_guncelle = (model_kanon_plan(urunler, model_kanonlar, mevcut_model_kanon,
                                             izleme)
                            if (model_kanon_kolonu and not model_kanon_sebep) else [])
    # MARKA_ARAMA senkronu: marka_kanon/model_kanon ile AYNI desen ve AYNI fail-closed yonu.
    marka_arama_guncelle = (marka_arama_plan(urunler, marka_aramalar, mevcut_marka_arama,
                                             izleme)
                            if (marka_arama_kolonu and not marka_arama_sebep) else [])
    print("yeni: %d | degisen: %d | baski-guncelle: %d | taban-guncelle: %d | konfigur-guncelle: %d | marka-kanon-guncelle: %d | model-kanon-guncelle: %d | marka-arama-guncelle: %d | silinen: %d | dokunulmayan: %d"
          % (len(yeni), len(degisen), len(baski_guncelle), len(taban_guncelle),
             len(konfigur_guncelle), len(marka_kanon_guncelle), len(model_kanon_guncelle),
             len(marka_arama_guncelle), len(silinen),
             len(gorulen) - len(yeni) - len(degisen)))

    if a.kuru:
        # KURU KOSUM: yazma da geri-okuma da YAPILMAZ (ikisi de D1'e cagri demektir).
        # Bayatlik da OLCULMEZ: kuru kosum planlama araci, hicbir seyi engellemez.
        print("(--kuru: hicbir sey yazilmadi, geri-okuma da yapilmadi)")
        return
    if (not yeni and not degisen and not baski_guncelle and not taban_guncelle
            and not konfigur_guncelle and not marka_kanon_guncelle
            and not model_kanon_guncelle and not marka_arama_guncelle and not silinen):
        # YAZACAK BIR SEY YOK -> bayatlik OLCULMEZ (maliyet 0). Yazmayan kosum zarar veremez.
        # K237 §3: URUN yazilmaz ama BAYAT SAYAC burada ONARILIR (bkz. sayac_onar).
        # Sayac zaten dogruysa tek bir yazma bile yapilmaz (V12/V59 maliyet iddiasi korunur).
        onarildi = sayac_onar()
        print("degisiklik yok — D1'e urun yazilmadi ✅"
              + ("  (bayat senkron sayaci ONARILDI)" if onarildi else ""))
        return

    # ══ BAYATLIK KAPISI — BAYAT AGAC D1'e HICBIR SEY YAZAMAZ ══════════════════════
    # KraL karari (31 Tem): kapi SILME ile sinirli KALMAZ, UPSERT'i de durdurur.
    # Gerekce: bayat upsert D1'e ESKI alan degerlerini YENI degerlerin ustune yazar —
    # silmeyle AYNI sessiz-bozulma sinifi, yalnizca daha az yikici (urunu kaldirmaz,
    # alani geriye alir). Bugun fiilen gozlendi ("3 bayat hash"). `--durum` icerik ekseni
    # bunu ancak BIR SONRAKI cagride gorur -> kacak yine SESSIZ kalirdi.
    # MALIYET: yalnizca YAZILACAK is varken olculur (medyan 0,81 s) ve yayin yolunda
    # DEGIL pre-push hook'unda oturur; yazacak bir sey yoksa hic olculmez.
    # FAIL-CLOSED: OLCULEMEDI de BAYAT gibi durdurur — "olcemedim" YESIL degildir.
    # 🔴 SINIF KUSURU ONARIMI (16 Agu 2026): bu kol eskiden `sys.exit(...)` ile sifir-disi
    # cikardi ve CI adimi (`continue-on-error` YOK) YAYINI DURDURUYORDU — beyan "yayin
    # DURMAZ" diyordu, davranis durduruyordu (3 ardarda `31966004096`/`31968088742`/
    # `31969477134` komsumunda dogrulandi). Cikis kodu beyanla hizalanir: BAYAT
    # AGACTAN YAZMA YAPILMAZ, ama senkron process'i exit 0 ile BITIRILIR; yuksek sesli
    # engel metni baslir, deploy/needs zinciri etkilenmez, d1-uzlastirici.yml (yayin
    # yolu DISINDA, 15 dk) kalintiyi kapatir. GERCEK senkron hatasi (ag/yetki/SQL/
    # wrangler/sema) gene sifir-dISI cikar — fail-open kapsamini sizdirmiyoruz.
    b = bayatlik_olc()
    print("bayatlik kapisi: %s — %s (HEAD=%s · uzak uc=%s)"
          % (b["durum"], b["sebep"], str(b["head"])[:12], str(b["uzak"])[:12]))
    if b["durum"] != "UC":
        # Yazma YAPMA; yuksek sesli engel metnini BAS ve fonksiyonu NORMAL bitir (rc=0).
        print("\n".join(bayatlik_engel_metni(b, {
            "yeni": len(yeni), "degisen": len(degisen), "silinen": len(silinen),
            "baski": len(baski_guncelle), "taban": len(taban_guncelle),
            "konfigur": len(konfigur_guncelle),
            "marka_kanon": len(marka_kanon_guncelle),
            "model_kanon": len(model_kanon_guncelle),
            "marka_arama": len(marka_arama_guncelle)}, silinen)))
        return

    # ══ SILME KARANTINASI — "D1'in ILERISI" ile "gercek oksuz" AYRI SORULARDIR ═════
    # OLCULDU 11 Agu 2026 (kosum 31532464176): bayatlik kapisi UC dedi (agac uzak main
    # ucundaydi) ve buna ragmen 37 MESRU satir silindi — cunku D1 git'ten ILERIDEYDI
    # (eszamanli partinin push'u henuz inmemisti). O yon bayatlik kapisinin ekseninde
    # YOK. Karantina o ekseni ZAMANLA ikame eder: bir id ancak FARKLI bir origin/main
    # SHA'sinda IKINCI kez FAZLA gorulurse silinir. Ayrinti + gerekce:
    # tools/uzlastirici_karantina.py bas blogu.
    karantina_olculemedi = False
    if a.karantina_damgasi:
        _fazla = list(silinen)
        _kk = uzlastirici_karantina.uygula(_fazla, a.karantina_damgasi, b["uzak"])
        silinen = list(_kk["silinecek"])
        # OLCULEMEDI hukmu YALNIZ silinecek aday VARKEN kosumu kirmiziya cevirir:
        # silme kolu bos bir kosumda okunamayan damga hicbir seyi engellememistir
        # (ve `uygula` o kosumda TAZE bir damga yazarak kendini onarir). Bayatlik
        # kapisinin "yalnizca SILINECEK id varken olcülür" ilkesiyle ayni yon.
        karantina_olculemedi = bool(_fazla) and _kk["hukum"] == "OLCULEMEDI"

    ifadeler = []
    for parca in [silinen[i:i + PARCA] for i in range(0, len(silinen), PARCA)]:
        ifadeler.append("DELETE FROM urunler WHERE id IN (%s);" % ",".join(q(i) for i in parca))
    # SIRA ONEMLI: yeni (INSERT) taban_guncelle/konfigur_guncelle'den (UPDATE) ONCE gelmeli ->
    # yeni urun once eklenir, sonra taban_fiyat'i ve konfigur'u yazilir (ayni --file'da sirali).
    ifadeler += (degisen + yeni + baski_guncelle + taban_guncelle + konfigur_guncelle
                 + marka_kanon_guncelle + model_kanon_guncelle + marka_arama_guncelle)

    top_yaz = 0
    for i in range(0, len(ifadeler), PARCA):
        if _dagitik_kilit_token:
            dagitik_kilit_yenile(_dagitik_kilit_token)
        yaz, _ = dosya_calistir("\n".join(ifadeler[i:i + PARCA]))
        top_yaz += yaz
        print("  parca %d/%d — yazilan satir: %d"
              % (i // PARCA + 1, (len(ifadeler) + PARCA - 1) // PARCA, yaz))

    if _dagitik_kilit_token:
        dagitik_kilit_yenile(_dagitik_kilit_token)
    yaz, _ = dosya_calistir(
        "INSERT INTO senkron (anahtar,deger) VALUES ('urun_sayisi',%s) "
        "ON CONFLICT(anahtar) DO UPDATE SET deger=excluded.deger;" % q(str(len(gorulen)))
    )
    top_yaz += yaz

    print("TOPLAM yazilan satir (wrangler IDDIASI, asagida DOGRULANIR): %d" % top_yaz)
    if top_yaz > 100000:
        print("!! UYARI: bu tek calisma 100.000 satir yazma esigini asti.")

    # ── GERI-OKUMA DOGRULAMASI — "yazildi" IDDIASI burada KANITA cevrilir ────────────
    # Wrangler exit 0 + "N satir yazildi" TEK BASINA BASARI DEGILDIR (31 Tem: iddia dogru,
    # canli deger eski). Hata sinifi SESSIZ: site dogru gosterir, Ege bayat okur.
    beklenti = beklenti_kur(izleme, silinen)
    try:
        fark = geri_okuma_dogrula(beklenti, konfigur_kolonu, marka_kanon_kolonu,
                                  model_kanon_kolonu, marka_arama_kolonu)
    except SystemExit as e:
        # sorgu()/dosya_calistir() kendi icinde sys.exit ediyor olabilir. YUTMA: bu bir
        # "yesil" degil OLCULEMEDI'dir -> sifir-disi cikilir.
        sys.exit("!! GERI-OKUMA OLCULEMEDI (D1 sorgusu basarisiz) — yazma DOGRULANMADI, "
                 "'yazildi' iddiasi KANITSIZ.\n   %s" % (e.code,))
    except Exception as e:                                        # noqa: BLE001
        sys.exit("!! GERI-OKUMA OLCULEMEDI (%s) — yazma DOGRULANMADI, 'yazildi' iddiasi "
                 "KANITSIZ.\n   %s" % (type(e).__name__, e))
    if fark:
        satirlar = [
            "!! D1 YAZMA DOGRULANAMADI — iddia edilen yazma IKI DENEMEDE de D1'e islemedi.",
            "   Site urunu dogru gosterir ama Ege (WhatsApp botu) BAYAT veri gorur = sessiz",
            "   satis kaybi. Uyusmayan alan sayisi: %d" % len(fark)]
        for uid, kolon, b, v in fark[:20]:
            satirlar.append("   - %s . %s : beklenen %r · bulunan %r" % (uid, kolon, b, v))
        if len(fark) > 20:
            satirlar.append("   ... +%d alan daha" % (len(fark) - 20))
        satirlar.append("   Coz: python3 tools/d1-sync.py   (tekrar kos) — surerse ES ZAMANLI "
                        "ikinci bir senkron (CI adimi / baska oturumun pre-push hook'u) BAYAT "
                        "bir urunler.json ile ustune yaziyor olabilir.")
        sys.exit("\n".join(satirlar))

    # ── KARANTINA OLCULEMEDI -> SIFIR-DISI CIKIS (fail-closed, EN SONDA) ────────────
    # EKSIK/degisen kollari (ekleme + guncelleme) YAPILDI ve geri-okumayla dogrulandi;
    # bu satira gelmis olmak onun kanitidir. YALNIZ silme kolu olculemedi. "Olcemedim"
    # bu depoda YESIL DEGILDIR: sifir-disi cikilir, uzlastirici-onarim.py bunu imzadan
    # tanir (rc 4) ve YENIDEN DENEMEZ — tekrar okumak damgayi var etmez.
    if karantina_olculemedi:
        sys.exit(
            "%s hukum bu kosumda verilemedi.\n"
            "   Upsert kolu (EKSIK + bayat hash) UYGULANDI ve dogrulandi; SILME kolu "
            "fail-closed KAPALI kaldi.\n"
            "   Coz: karantina damgasi artifact'inin (`%s`) indirilmesini onar "
            "(actions: read izni / saklama suresi)."
            % (uzlastirici_karantina.OKUNAMADI_IMZASI, uzlastirici_karantina.DAMGA_ADI))


def _alt_surec_calistir(args):
    """Alt surec cagrisi TEK NOKTASI (K131).

    `_adim_kos` iki alt surec cagirir (--bayatlik + senkron). Her ikisi de
    buradan gecsin diye sinirli; kendini-test altinda bu ISIM (global)
    sahte ile degistirilir ve davranis kapisi (V63/V63b) BAYAT donusunun
    sync'i atlayip atlamadigini olcebilir. Diger yerde cagri YAPILMAZ; yeni
    alt surec eklenirse de buradan gecmeli.
    """
    return subprocess.run(args)


def _adim_kos():
    """CI senkron adimi: secret/bayatlik/rc=4 tek Python surecinde.

    `deploy.yml` "Katalogu D1'e senkronla" adiminin bash kolunu (kimlik 5 Agu:
    secret YOK / bayat / canli lease / gercek hata) tek bir python3 cagrisi
    olarak ifade eder. K80 (YENI CI ADIMI HUKUM KAPISI) bash metakarakterli
    yeni satirlari OLCULEMEDI sayip push'u reddediyor; bu kol ayni SESLE
    AYNI sonucu uretir. Recursion YOK: iceride cagirilan `d1-sync.py` alt
    surecleri `--adim` bayragi TASIMAZ (sadece senkron/bayatlik yapar).

    Cikis kodu (deploy.yml'in step logic'i ile BIRE AYNI):
      0  secret YOK / bayat / basarili senkron / canli lease (yazma ATLANDI)
      N  d1-sync.py'nin gercek hata kodu (sema/ag/yetki/SQL/IO; fail-closed)
    """
    # (1) SECRET YOK → eski bash davranisi: tek satir mesaj + exit 0.
    if not os.environ.get("CLOUDFLARE_API_TOKEN") or not os.environ.get("CLOUDFLARE_ACCOUNT_ID"):
        print("CLOUDFLARE_API_TOKEN / CLOUDFLARE_ACCOUNT_ID secret yok — D1 senkronu atlandi.")
        return 0
    # (2) BAYATLIK on-kosulu: bayat degilse devam; degilse eski bash davranisi.
    #     --bayatlik KENDI yolunda D1'e DOKUNMAZ (sadece git ls-remote + merge-base).
    #     DAVRANIS KAPISI (K131): donus kodu YOKSAYMAZ; sifir-disi => sync ATLANIR.
    bayatlik = _alt_surec_calistir(
        [sys.executable, os.path.join(_KOD_KOK, "tools", "d1-sync.py"), "--bayatlik"])
    if bayatlik.returncode != 0:
        print("BAYAT KOSUM — bu checkout uzak main'in ucunda DEGIL; D1 senkronu ATLANDI.")
        print("(Ucta kosan is + pre-push hook + d1-uzlastirici.yml katalogu senkron tutar.)")
        return 0
    # (3) ASIL SENKRON — bash'teki `python3 tools/d1-sync.py` cagrisinin karsiligi.
    #     Canli lease halinde main() DagitikYaziciCanliLease'i yakalar ve rc=4 ile
    #     cikar; gercek hata sys.exit ile fail-closed.
    senkron = _alt_surec_calistir(
        [sys.executable, os.path.join(_KOD_KOK, "tools", "d1-sync.py")])
    if senkron.returncode == 4:
        # CANLI lease (16 Agu 2026): baska makine aktif yaziyor; yazma YAPILMAZ,
        # yayin DEVAM. Emniyet agi zaten var: ucta kosan is + pre-push hook +
        # d1-uzlastirici.yml. Adim `continue-on-error` ALMAZ — bu kol susturur.
        print("D1 YAZICI UCUSTA (baska makine) — bu kosumda senkron ATLANDI; "
              "ucta kosan is + pre-push hook + d1-uzlastirici.yml katalogu senkron tutar.")
        print("D1_SENKRON=ATLANDI SEBEP=YAZICI_UCUSTA")
        return 0
    return senkron.returncode


def main(_izli=False):
    """Yerel flock + D1 lease'i tum okuma-planlama-yazma-dogrulama boyunca tut.

    Cikis kodu:
      0  basarili (yazildi / yazacak bir sey yoktu)
      4  baska makine canli D1 lease tutuyor; bu kosumda yazma YAPILMAZ (CI adimi
         `rc=4` -> `exit 0` ile ATLAR; emniyet agi zaten var: ucta kosan is + pre-push
         hook + d1-uzlastirici.yml)
      1+ gercek hata (sema / ag / yetki / SQL / IO) — fail-closed
    """
    global _dagitik_kilit_token, _YEREL_KILIT_SAHIBI
    a = argumanlari_oku()
    if a.adim:
        return _adim_kos()
    if a.eszamanli_rapor:
        print(eszamanli_rapor())
        return 0
    if a.eszamanli_sil:
        print(eszamanli_sil())
        return 0
    # K434 IZI: yalniz CLI'dan kosan SENKRON yazici kolu (pre-push/CI/uzlastirici cagrisi);
    # --sema / --seq-normalize iz DISI. Iz senkronun rc'sini DEGISTIRMEZ. Kilit kablosu
    # (yerel+dagitik al, finally birak) bu fonksiyonda KALIR; iz onu disaridan sarar.
    if (__name__ == "__main__" and not _izli and yazici_yolu_mu(a)
            and not (a.sema or a.seq_normalize)):
        return eszamanli_izli(lambda: main(_izli=True))
    # YEREL YARIS (26 Eyl) — bkz. YARIS_RC blogu. Ortam degiskeni yoksa bekleme 0 =
    # eski davranis (aninda durur), yalniz rc 1 yerine YARIS_RC + jeton.
    try:
        yerel = yazici_kilidi_al(bekleme_sn=yaris_bekleme_sn()) \
            if yazici_yolu_mu(a) else None
    except YerelYaziciUcusta as e:
        sys.stderr.write(e.mesaj + "\n")
        sys.stderr.write("%s — yazma YAPILMADI; teyit: python3 tools/d1-sync.py --durum\n"
                         % YARIS_JETONU)
        return 5
    if yerel is not None and _SON_KILIT_BEKLEDI[0]:
        karar, sebep = yaris_olc(os.environ.get(YARIS_PUSH_SHA_ENV, ""))
        print("D1 YARIS SONRASI OLCUM: %s — %s" % (karar, sebep))
        if karar != "YAZ":
            yazici_kilidi_birak(yerel)
            if karar == "KAPSANDI":
                print("%s — yazma YAPILMADI (daha yeni push kapsadi)" % KAPSANDI_JETONU)
                return 0
            sys.stderr.write("%s — yazma YAPILMADI; teyit: python3 tools/d1-sync.py "
                             "--durum\n" % YARIS_JETONU)
            return 5
    # YAZICI kolu kilidi TUM kosum boyunca tutar (eski davranis). `wrangler()` bunu
    # gorup kilidi YENIDEN ALMAZ — ayni dosyaya ikinci flock ayni surecte kendini kilitler.
    _YEREL_KILIT_SAHIBI = yerel is not None
    dagitik = None
    try:
        if yazici_yolu_mu(a):
            dagitik = dagitik_kilit_al()  # CANLI lease -> DagitikYaziciCanliLease
            _dagitik_kilit_token = dagitik
        # _main(a)'in donusu bilgi amacli (ornek: yazilan satir sayisi) — cikis koduna
        # sizmamali. Gercek hata yollari zaten _main icinde sys.exit(...) ile cikar.
        _main(a)
        return 0
    except DagitikYaziciCanliLease as e:
        # CANLI lease — yazma YAPILMAZ. CI adimi rc=4'u yakalar ve sessizce 0 sayar
        # (emniyet agi zaten var: ucta kosan is + pre-push hook + d1-uzlastirici.yml).
        # GURULTULU + makine-okunur: logdan "kalici tikanmis lease" sayilabilsin.
        sys.stderr.write("D1 YAZICI UCUSTA (baska makine) — bu kosumda senkron ATLANDI; "
                         "ucta kosan is + pre-push hook + d1-uzlastirici.yml katalogu senkron tutar.\n")
        sys.stderr.write("D1_SENKRON=ATLANDI SEBEP=YAZICI_UCUSTA\n")
        return 4
    finally:
        if dagitik:
            dagitik_kilit_birak(dagitik)
        _dagitik_kilit_token = None
        _YEREL_KILIT_SAHIBI = False
        yazici_kilidi_birak(yerel)


_dagitik_kilit_token = None


if __name__ == "__main__":
    sys.exit(main())
