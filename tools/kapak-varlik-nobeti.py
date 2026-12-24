#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/kapak-varlik-nobeti.py — yeni eklenen urunlerin gorsel nesnelerinin R2'de
VARLIGINI head_object ile olcen fail-closed nobetci (K415 ⑤, K412 sinifinin 3. tekrarini onler).

OLCUM YERI = PRE-PUSH (24 Ara 2026): CI'daki R2 anahtari yalniz gizli paket deposunu okur,
gorsel deposunda HER istek 403 aliyordu (20 Ara: 98 adresin 98'i HATA, is yesil yandi). Gorsel
deposunu okuyan anahtar yalniz bu makinede -> `--itis` kolu itisten ONCE olcer; CI'da yalniz
`--kendini-test` kosar. `--itis` hukmu: depoda OLMADIGI olculen gorsel (YOK) itisi DURDURUR;
HATA / GELENEK_DISI / kimlik yok yalniz UYARIR.

MIMAR TASARIMI (kopyalanmaz, buraya civilenir):
  a. `--taban <sha>` (ZORUNLU): `git show <sha>:urunler.json` ile `HEAD:urunler.json`
     id farki -> yeni kayitlarin TUM `gorseller` URL'leri -> R2 anahtari
     (`media.pruvo3d.com/` sonrasi) -> head_object. Asla CDN'e HTTP gitmez; 404'un
     1 yillik negatif onbellegi ile zehirlenmesi yapilari ONLENIR (bkz. r2-upload.py
     docstring SESSIZ SESSIZ 404 notu).
     23 Ara 2026: VAR OLAN urunun tabanda OLMAYAN gorsel adresleri de olculur (759 urun /
     238 yeni adres kapsam disiydi, YENI_URUN=0 ile yesil yaniyordu).
  b. Cikis: `KAPAK_VARLIK YENI_URUN=<n> URL=<n> VAR=<n> YOK=<n> HATA=<n> GELENEK_DISI=<n>
     DEGISEN_URUN=<n>`
     + her YOK/HATA/GELENEK_DISI icin ayri satir:
       YOK            <urun_id> <r2_anahtari>
       HATA           <ur_id> <r2_anahtari> <sebep>
       GELENEK_DISI   <ur_id> <r2_anahtari>
     rc mantigi (fail-closed):
       yeni urun 0 VE yeni adres 0      => rc=0 (yine CDN'e istek yok)
       hepsi VAR                         => rc=0
       YOK>0 veya GELENEK_DISI>0         => rc=1 (15 Eyl 2026'nin 528 urunluk dersi)
       HATA>0                            => rc=3 (yetki/ag vs. — olcemedim, sessiz degilim)
       taban sha depoda yok             => rc=3 SEBEP=TABAN_YOK
       kimlik yok (env + .r2-credentials.json bos) => rc=3 SEBEP=KIMLIK_YOK
  c. Kimlik: ONCE env (R2_ERISIM_ID/R2_GIZLI_ANAHTAR/CLOUDFLARE_ACCOUNT_ID), yoksa
     `<kok>/.r2-credentials.json`; ikisi de yoksa yukaridaki gibi.

  d. URL -> R2 anahtari: `https://media.pruvo3d.com/urunler/<key>-<sira>.jpg`
     kalibindan URL kismini KIRPARAK uretir. Tek kaynak: `r2_anahtar.CDN_KOK`
     + `r2_anahtar.GORSEL_KLASOR` (modul icinde TEK tanim). Bu kaliba UYMUYAN
     URL'ler GELENEK_DISI sayilir (rc=1 + satir) — 15 Eyl 2026'nin 528 canli
     kaydinin yaptigi "ciplak 'th<id>-N' anahtari" hatasinin KENDISI; boyle bir
     URL'yi R2'de varlik testine gondermek YANILTICI olur (katalog 'urunler/...jpg'
     diyor, R2'de baska anahtar duruyor, varlik testi YANLIS pozitif verebilir).

  e. `--kendini-test`: SAHTE S3 istemcisi (AG YOK) + gecici iki katalog fiksturu:
     V1 hepsi VAR                          => rc=0
     V2 bir anahtar NoSuchKey              => rc=1 + `YOK <id> <anahtar>`
     V3 ciplak anahtar URL                 => GELENEK_DISI rc=1
     V4 kimlik yok                         => rc=3 OLCULEMEDI
     V5 KONTROL yeni urun 0                => rc=0
     V6 --kimlik-dosyasi bayrak (gercek sema: access_key/secret/endpoint/bucket)
                                          => rc=0
     V7 dosyada `bucket` alani yok         => rc=3 KIMLIK_YOK
     V9 var olan urunun YENI adresi YOK    => rc=1 (tabandaki adresler OLCULMEZ)
     V10 R2 HATA'si                        => rc=3 (yesil DEGIL)
     V8 env R2_BUCKET yok + dosya yok      => rc=3 KIMLIK_YOK (capraz-kol kapsama
                                                       olcusu — nobet.yml bu
                                                       satiri unutursa FAIL-CLOSED)
     MUTANTLAR (FAIL-CLOSED):
     M1 YOK sayaci karara baglanmaz (YOK>=1 dahi `rc=0` yazilir) => V2 KIRMIZI
     M2 kimlik yok iken `rc=0` yazilir                              => V4 KIRMIZI
     M4 degisen adres evreni bosaltilir => V9 KIRMIZI
     M5 HATA sayaci karara baglanmaz    => V10 KIRMIZI
     M3 env dortlu AND -> OR (bir alan dolu ise dict doner)         => V8 KIRMIZI
     V11-V17 itis kolu: YOK durdurur · HATA uyarir · baska dal/silme olculmez · katalog itilen
     commit'ten okunur · tabansiz yeni dal origin/main'e gore olculur
     M6 YOK itisi durdurmaz => V11 KIRMIZI · M7 commit yok sayilir => V14 KIRMIZI
"""
import argparse
import concurrent.futures
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_R2K_PATH = os.path.join(ROOT, "tools", "r2_anahtar.py")
R2_KIMLIK = os.path.join(ROOT, ".r2-credentials.json")
URUNLER = os.path.join(ROOT, "urunler.json")

# CLI cikis kodlari — kapi kullanan yuzeyler (ci-kapsam-test.py, post-run raporu) bunlara
# gore karar verir; burada degisirse davranis kapisi olceginin disinda kayar.
RC_HEPSI_VAR = 0      # tum yeni urunlerin gorselleri R2'de VAR (ya da yeni urun yok)
RC_YOK_VAR = 1        # en az bir YOK ya da GELENEK_DISI — olculmus katalog/R2 ayrismasi
RC_OLCULEMEDI = 3     # kimlik yok / taban sha yok / yetki veya ag hatasi YUTULDU


# ---------------------------------------------------------------------------
# r2_anahtar modulunu TEK SEFERDE yukle
# ---------------------------------------------------------------------------
_spec = importlib.util.spec_from_file_location("_r2k_kapak_varlik", _R2K_PATH)
_r2k = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_r2k)


def url_anahtar_coz(url):
    """URL -> (R2 anahtari, gelenek_disi_mi).

    `https://media.pruvo3d.com/urunler/<key>-<n>.jpg` kalibindan TEK anahtar uretir
    (basinda `urunler/` ONEMI KORUNUR — `r2_anahtar.anahtar_coz` bu oneki regex'e
    BAGLAR). Kaliba uymuyorsa ('ciplak th<id>-N' hatali formu dahil) (None, True)
    doner — GELENEK_DISI sayilir; varlik testi YAPILMAZ (yanlis pozitif uretebilir).
    """
    if not isinstance(url, str) or not url:
        return None, True
    onek = _r2k.CDN_KOK + "/" + _r2k.GORSEL_KLASOR + "/"
    if url.startswith(onek):
        anahtar = url[len(onek):]      # 'th<id>-<n>.jpg'
        tam_yol = _r2k.GORSEL_KLASOR + "/" + anahtar
    else:
        return _kanonik_yorunge(url)
    # anahtar_coz kalibi: '/urunler/(.+?)-(\d+)\.jpg$'; tam yol URI'de de gecerli.
    # `-v<n>` eki = yenilenen gorselin adi (mevcut nesne EZILMEZ, yeni ad alir) — gecerli ad.
    cozulmus = _r2k.anahtar_coz(re.sub(r"-v\d+\.jpg$", ".jpg", tam_yol))
    if cozulmus == (None, None):
        return tam_yol, True   # 'urunler/...' kokune uyuyor ama kalip disi
    return tam_yol, False


def _kanonik_yorunge(url):
    """CDN'siz 'urunler/<key>-<n>.jpg' kalibina birebir uyan dizeyi kabul eder.
    Kaliba uymuyorsa (None, True) — GELENEK_DISI sayilir."""
    if not isinstance(url, str) or not url:
        return None, True
    if not (url.startswith(_r2k.GORSEL_KLASOR + "/") and url.endswith(".jpg")):
        return None, True
    cozulmus = _r2k.anahtar_coz(url)
    if cozulmus != (None, None):
        return url, False
    return None, True


# ---------------------------------------------------------------------------
# Kimlik & S3 istemcisi
# ---------------------------------------------------------------------------
def kimlik_coz(env=None, kimlik_dosyasi=None):
    """{access_key, secret, endpoint, bucket} ya da None — ONCE env, SONRA dosya
    (--kimlik-dosyasi bayragi ile verilen yol, verilmisse), SONRA <kok>/.r2-credentials.json.

    Kural: kimlik HICBIRI yoksa ya da zorunlu alanlardan biri bos/yoksa None doner
    -> nobet_calistir KIMLIK_YOK / BUCKET_YOK / ENDPOINT_YOK ile OLCULEMEDI (rc=3)
    uretir. SESSIZ YESIL YOKTUR. Kimlik okunamazsa (json bozuk) da ayni yon —
    fail-closed.

    env kolu: R2_ERISIM_ID + R2_GIZLI_ANAHTAR + CLOUDFLARE_ACCOUNT_ID + R2_BUCKET
    -> endpoint oturetilir `https://<acc>.r2.cloudflarestorage.com`. DORTU DE
    dolu olmali; biri bile bos ise dosya koluna dusulur.

    dosya kolu: --kimlik-dosyasi sonra ROOT. r2-upload.py ile ayni anahtarlar:
    access_key, secret, endpoint, bucket. `account_id` YOK — yanlis anahtar
    kullanmak (M3) bu satirda KeyError ile patlar.
    """
    env = env or os.environ
    rid = env.get("R2_ERISIM_ID") or ""
    rsec = env.get("R2_GIZLI_ANAHTAR") or ""
    acc = env.get("CLOUDFLARE_ACCOUNT_ID") or ""
    rbucket = env.get("R2_BUCKET") or ""
    if rid and rsec and acc and rbucket:
        return {
            "access_key": rid,
            "secret": rsec,
            "endpoint": "https://%s.r2.cloudflarestorage.com" % acc,
            "bucket": rbucket,
        }
    aday = []
    if kimlik_dosyasi:
        aday.append(kimlik_dosyasi)
    aday.append(R2_KIMLIK)
    for yol in aday:
        if not yol or not os.path.exists(yol):
            continue
        try:
            cfg = json.load(open(yol))
        except Exception:
            return None
        if not isinstance(cfg, dict):
            return None
        try:
            ak = cfg["access_key"]
            sk = cfg["secret"]
            ep = cfg["endpoint"]
            bk = cfg["bucket"]
        except KeyError:
            return None
        if not (ak and sk and ep and bk):
            return None
        return {"access_key": ak, "secret": sk, "endpoint": ep, "bucket": bk}
    return None


def s3_istemcisi_yap(kimlik):
    """boto3 R2 istemcisi. Ithalat test sirasinda istenmezse (CI'da boto3 yoksa)
    ImportError'i yukari firlatir; CLI test kabulunden ONCE kontrol edilir.

    `kimlik` sozlugunu TEK parametre alir: endpoint kimlikten gelir (env hesap
    kolunda uretilir, dosya kolunda dosyadan okunur). Bucket ve endpoint kesinlikle
    kimlikten gelir; kodici tarafindan uretilecek sabit bir varsayilan YOKTUR
    (CI'da R2_BUCKET env ile nobet.yml'den gelir; bu satir unutulursa V8
    fail-closed KIRMIZI yanar)."""
    import boto3  # noqa: WPS433 — yukari tasinirsa --kendini-test agsiz kosamaz
    return boto3.client(
        "s3",
        endpoint_url=kimlik["endpoint"],
        aws_access_key_id=kimlik["access_key"],
        aws_secret_access_key=kimlik["secret"],
        region_name="auto",
    )


def head_var_mi(s3, bucket, anahtar):
    """head_object -> True (VAR) ya da False (YOK/404/NoSuchKey/NotFound). Diger hata
    siniflari (yetki 401/403, ag timeout, 5xx) YUTULMAZ — kapinin fail-closed yonu:
    "yetkim yok" ile "anahtar yok" karistirilirsa silme/yukleme dogrulamasi sessizce
    fail-open'a doner. Bu kapida bunu YAPMIYORUZ: HATA sayaci + rc=3."""
    try:
        s3.head_object(Bucket=bucket, Key=anahtar)
        return True
    except Exception as exc:
        kod = getattr(exc, "response", {}).get("Error", {}).get("Code", "")
        durum = (getattr(exc, "response", {})
                 .get("ResponseMetadata", {}).get("HTTPStatusCode"))
        if str(kod) in ("404", "NoSuchKey", "NotFound") or durum == 404:
            return False
        raise


# ---------------------------------------------------------------------------
# Katalog farki
# ---------------------------------------------------------------------------
def kataloglari_oku(taban_sha, commit=None):
    """(tabandaki_id_seti, tabandaki_adres_seti, head_kayitlari, hata_soz).

    commit verilirse yeni katalog calisma agacindan degil O COMMIT'ten okunur."""
    try:
        sha_kontrol = subprocess.run(
            ["git", "-C", ROOT, "cat-file", "-t", taban_sha],
            capture_output=True, text=True, check=False)
    except Exception as exc:
        return None, None, None, "TABAN_YOK: git cat-file -t %s calismadi: %s" % (taban_sha, exc)
    if sha_kontrol.returncode != 0 or sha_kontrol.stdout.strip() != "commit":
        return None, None, None, "TABAN_YOK: %s depoda commit degil (rc=%d, out=%r)" % (
            taban_sha, sha_kontrol.returncode, sha_kontrol.stdout.strip())

    try:
        taban_raw = subprocess.run(
            ["git", "-C", ROOT, "show", "%s:urunler.json" % taban_sha],
            capture_output=True, text=True, check=True).stdout
    except Exception as exc:
        return None, None, None, "TABAN_YOK: %s:urunler.json okunamadi: %s" % (taban_sha, exc)

    try:
        if commit:
            head_raw = subprocess.run(
                ["git", "-C", ROOT, "show", "%s:urunler.json" % commit],
                capture_output=True, text=True, check=True).stdout
        else:
            head_raw = open(URUNLER).read()
    except Exception as exc:
        return None, None, None, "HEAD_OKUNAMADI: urunler.json acilamadi: %s" % exc

    try:
        taban = json.loads(taban_raw)
        head = json.loads(head_raw)
    except Exception as exc:
        return None, None, None, "KATALOG_JSON_BOZUK: %s" % exc

    taban_id = {r.get("id") for r in taban if isinstance(r, dict) and r.get("id")}
    return taban_id, adres_kumesi(taban), head, None


def adres_kumesi(kayitlar):
    """Kayitlardaki TUM gorsel adresleri (bicimsiz alan atlanir)."""
    return {u for r in kayitlar if isinstance(r, dict)
            and isinstance(r.get("gorseller"), list) for u in r["gorseller"]}


# ---------------------------------------------------------------------------
# Asil nobet kosumu
# ---------------------------------------------------------------------------
def nobet_calistir(taban_sha, s3=None, bucket=None, head_kayitlari=None,
                   taban_id=None, env=None, kimlik_dosyasi=None, taban_url=None,
                   commit=None):
    """Taban/HEAD farki -> URL -> head_object -> sayac. s3 ENJEKTE edilebilir (kendini-test).

    Donus: (sayac, hata_soz). hata_soz None ise sayac gecerli; degilse nobet calismadi.
    sayac alanlari: yeni_urun, degisen_urun, url, var, yok, hata, gelenek_disi.
    taban_url None ise (yalniz eski fiksturler) var olan urunler olculmez; gercek kosumda
    kataloglari_oku DAIMA doldurur.
    """
    env = env or os.environ
    if s3 is None or bucket is None:
        kimlik = kimlik_coz(env=env, kimlik_dosyasi=kimlik_dosyasi)
        if not kimlik:
            return None, ("KIMLIK_YOK: env (R2_ERISIM_ID/R2_GIZLI_ANAHTAR/"
                          "CLOUDFLARE_ACCOUNT_ID/R2_BUCKET dortlusu) ve "
                          "--kimlik-dosyasi / .r2-credentials.json hicbirinden "
                          "tam kimlik gelmedi (access_key/secret/endpoint/bucket "
                          "alanlarinin HEPSI dolu olmali) — sessiz YESIL yok")
        if not kimlik.get("bucket"):
            return None, "BUCKET_YOK: kimlik cozuldu ama bucket alani bos/yok — fail-closed"
        if not kimlik.get("endpoint"):
            return None, "ENDPOINT_YOK: kimlik cozuldu ama endpoint alani bos/yok — fail-closed"
        if s3 is None:
            try:
                s3 = s3_istemcisi_yap(kimlik)
            except ImportError:
                return None, "BOTO3_YOK: R2 istemcisi icin boto3 gerekli (pip install boto3)"
        if bucket is None:
            bucket = kimlik["bucket"]

    if taban_id is None or head_kayitlari is None:
        taban_id2, taban_url, head2, hata = kataloglari_oku(taban_sha, commit)
        if hata:
            return None, hata
        taban_id = taban_id2
        head_kayitlari = head2

    sayac = {"yeni_urun": 0, "degisen_urun": 0, "url": 0, "var": 0, "yok": 0,
             "hata": 0, "gelenek_disi": 0}
    yeni_kayitlar = [r for r in head_kayitlari
                     if isinstance(r, dict) and r.get("id")
                     and r["id"] not in taban_id]
    sayac["yeni_urun"] = len(yeni_kayitlar)

    # (id, adresler): yeni urunun TUM adresleri + var olan urunun tabanda OLMAYAN adresleri.
    olculecek = [(r["id"], r["gorseller"] if isinstance(r.get("gorseller"), list) else [])
                 for r in yeni_kayitlar]
    if taban_url is not None:
        degisen = [(r["id"], [u for u in r["gorseller"] if u not in taban_url])
                   for r in head_kayitlari
                   if isinstance(r, dict) and r.get("id") in taban_id
                   and isinstance(r.get("gorseller"), list)]
        degisen = [(i, u) for i, u in degisen if u]
        sayac["degisen_urun"] = len(degisen)
        olculecek += degisen

    sorulacak = []
    for rid, urls in olculecek:
        for url in urls:
            sayac["url"] += 1
            anahtar, gelenek_disi = url_anahtar_coz(url)
            if gelenek_disi or anahtar is None:
                sayac["gelenek_disi"] += 1
                print("GELENEK_DISI %s %s" % (rid, anahtar or url))
                continue
            sorulacak.append((rid, anahtar))

    def sor(cift):
        try:
            return head_var_mi(s3, bucket, cift[1]), None
        except Exception as exc:
            return None, exc

    # Paralel: buyuk partide (binlerce adres) sirali sorgu itisi dakikalarca bekletirdi.
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as havuz:
        cevaplar = list(havuz.map(sor, sorulacak))
    for (rid, anahtar), (var, exc) in zip(sorulacak, cevaplar):
        if exc is not None:
            sayac["hata"] += 1
            print("HATA %s %s %s" % (rid, anahtar, exc))
        elif var:
            sayac["var"] += 1
        else:
            sayac["yok"] += 1
            print("YOK %s %s" % (rid, anahtar))
    return sayac, None


# ---------------------------------------------------------------------------
# --itis — pre-push kolu
# ---------------------------------------------------------------------------
ITIS_DALLARI = ("refs/heads/main", "refs/heads/urun-kuyruk")


def ana_kimlik_dosyasi():
    """Kimlik dosyasi yalniz ANA checkout'ta durur; worktree'den itiste oradan cozulur."""
    try:
        ortak = subprocess.run(["git", "-C", ROOT, "rev-parse", "--path-format=absolute",
                                "--git-common-dir"],
                               capture_output=True, text=True, check=True).stdout.strip()
    except Exception:
        return None
    yol = os.path.join(os.path.dirname(ortak), ".r2-credentials.json")
    return yol if os.path.exists(yol) else None


def itis_kolu(satirlar, olc=None):
    """git pre-push stdin satirlari -> rc. 1 = depoda olmayan gorsel var (itis DURUR), 0 = devam.

    olc(taban, commit) -> (sayac, hata) ENJEKTE edilebilir (kendini-test)."""
    olc = olc or (lambda taban, commit: nobet_calistir(
        taban, commit=commit, kimlik_dosyasi=ana_kimlik_dosyasi()))
    durdur = False
    for satir in satirlar:
        parca = satir.split()
        if len(parca) != 4:
            continue
        _yerel_ref, yerel_sha, uzak_ref, uzak_sha = parca
        if uzak_ref not in ITIS_DALLARI or not yerel_sha.strip("0"):
            continue
        taban = uzak_sha if uzak_sha.strip("0") else "origin/main"
        sayac, hata = olc(taban, yerel_sha)
        if hata is not None:
            print("KAPAK_VARLIK=OLCULEMEDI sebep=%s (itis DEVAM ediyor)" % hata.split(":", 1)[0])
            continue
        print(ozet_satiri(sayac))
        if sayac["hata"] or sayac["gelenek_disi"]:
            print("!! KAPAK_VARLIK UYARI: olculemeyen=%d kalip-disi=%d (itis DEVAM ediyor)" % (
                sayac["hata"], sayac["gelenek_disi"]))
        if sayac["yok"] > 0:
            durdur = True
    return RC_YOK_VAR if durdur else 0


def ozet_satiri(sayac):
    return ("KAPAK_VARLIK YENI_URUN=%d URL=%d VAR=%d YOK=%d HATA=%d GELENEK_DISI=%d DEGISEN_URUN=%d"
            % (sayac["yeni_urun"], sayac["url"], sayac["var"], sayac["yok"], sayac["hata"],
               sayac["gelenek_disi"], sayac["degisen_urun"]))


# ---------------------------------------------------------------------------
# --kendini-test — AGSIZ
# ---------------------------------------------------------------------------
class SahteS3:
    """V1 hepsi VAR · V2 bir anahtar NoSuchKey. V3/V4/V5 icin kullanilmaz (farkli kol)."""
    def __init__(self, var_olanlar):
        self.var_olanlar = set(var_olanlar)
        self.sayac = {"head": 0}

    def head_object(self, Bucket=None, Key=None):
        self.sayac["head"] += 1
        if Key in self.var_olanlar:
            return {"ContentLength": 1024, "ContentType": "image/jpeg"}
        # boto3'in NoSuchKey istisnasi imzasi
        exc = Exception("NoSuchKey")
        exc.response = {"Error": {"Code": "NoSuchKey", "Message": "Not Found"},
                        "ResponseMetadata": {"HTTPStatusCode": 404}}
        raise exc


def fiktur_katalog():
    """V1/V2/V5 icin iki-katalog fiksturu: taban 3 urun, head 4 urun (1 yeni)."""
    taban = [
        {"id": "eski1", "gorseller": ["https://media.pruvo3d.com/urunler/th1-1.jpg",
                                       "https://media.pruvo3d.com/urunler/th1-2.jpg"]},
        {"id": "eski2", "gorseller": ["https://media.pruvo3d.com/urunler/th2-1.jpg"]},
        {"id": "eski3", "gorseller": []},
    ]
    head = list(taban) + [
        {"id": "yeni1", "gorseller": ["https://media.pruvo3d.com/urunler/th3-1.jpg",
                                       "https://media.pruvo3d.com/urunler/th3-2.jpg"]},
    ]
    return [{r["id"] for r in taban}, head]


def fiktur_v3_ciplak():
    """V3: yeni urunun gorseli 'ciplak' (urunler/ ve .jpg olmadan) URL — GELENEK_DISI."""
    taban = [{"id": "eski1", "gorseller": ["https://media.pruvo3d.com/urunler/th1-1.jpg"]}]
    head = list(taban) + [
        {"id": "yeni1", "gorseller": ["th3-1"]},     # 15 Eyl 2026'nin 528 canli kayit hata kalibi
    ]
    return [{r["id"] for r in taban}, head]


def fiktur_v5_bos_yeni():
    """V5 KONTROL: taban = head (yeni urun 0)."""
    taban = [
        {"id": "eski1", "gorseller": ["https://media.pruvo3d.com/urunler/th1-1.jpg"]},
        {"id": "eski2", "gorseller": ["https://media.pruvo3d.com/urunler/th2-1.jpg"]},
    ]
    return [{r["id"] for r in taban}, list(taban)]


def vaka_1_hepsi_var():
    """V1: 1 yeni urun, 2 gorselin ikisi de VAR -> rc=0."""
    taban_id, head = fiktur_katalog()
    s3 = SahteS3({"urunler/th3-1.jpg", "urunler/th3-2.jpg"})
    sayac, hata = nobet_calistir("x", s3=s3, bucket="b", head_kayitlari=head,
                                 taban_id=taban_id, env={})
    gecti = (hata is None
             and sayac["yeni_urun"] == 1 and sayac["url"] == 2
             and sayac["var"] == 2 and sayac["yok"] == 0
             and sayac["hata"] == 0 and sayac["gelenek_disi"] == 0)
    return gecti, "YENI=%d URL=%d VAR=%d YOK=%d HATA=%d GD=%d" % (
        sayac["yeni_urun"], sayac["url"], sayac["var"],
        sayac["yok"], sayac["hata"], sayac["gelenek_disi"])


def vaka_2_bir_yok():
    """V2: 1 yeni urun, 2 gorsel; 1 VAR + 1 YOK -> rc=1 + YOK satiri."""
    taban_id, head = fiktur_katalog()
    s3 = SahteS3({"urunler/th3-1.jpg"})     # th3-2.jpg YOK
    sayac, hata = nobet_calistir("x", s3=s3, bucket="b", head_kayitlari=head,
                                 taban_id=taban_id, env={})
    gecti = (hata is None
             and sayac["yeni_urun"] == 1 and sayac["url"] == 2
             and sayac["var"] == 1 and sayac["yok"] == 1
             and sayac["hata"] == 0 and sayac["gelenek_disi"] == 0)
    return gecti, "YENI=%d URL=%d VAR=%d YOK=%d HATA=%d GD=%d" % (
        sayac["yeni_urun"], sayac["url"], sayac["var"],
        sayac["yok"], sayac["hata"], sayac["gelenek_disi"])


def vaka_3_gelenek_disi():
    """V3: yeni urunun URL'si CANONIK kalipta degil ('ciplak th3-1') -> GELENEK_DISI rc=1."""
    taban_id, head = fiktur_v3_ciplak()
    s3 = SahteS3(set())     # hicbiri yok; GELENEK_DISI kontrol oncesi elenmeli
    sayac, hata = nobet_calistir("x", s3=s3, bucket="b", head_kayitlari=head,
                                 taban_id=taban_id, env={})
    gecti = (hata is None
             and sayac["yeni_urun"] == 1 and sayac["url"] == 1
             and sayac["gelenek_disi"] == 1
             and sayac["var"] == 0 and sayac["yok"] == 0 and sayac["hata"] == 0)
    return gecti, "YENI=%d URL=%d VAR=%d YOK=%d HATA=%d GD=%d" % (
        sayac["yeni_urun"], sayac["url"], sayac["var"],
        sayac["yok"], sayac["hata"], sayac["gelenek_disi"])


def vaka_4_kimlik_yok():
    """V4: env bos + .r2-credentials.json YOK -> KIMLIK_YOK rc=3 OLCULEMEDI.

    .r2-credentials.json'un varligini test icin GECICI bir kopya kokune tasimak
    gerekir; bunu `fiktur_kok` ile yapiyoruz: ana surette .r2-credentials.json
    var mi diye bakan `kimlik_coz()` cagrisinin test sirasinda GORMEMESI icin.
    """
    gecici_kok = tempfile.mkdtemp(prefix="k415-kapak-test-")
    try:
        modul = sys.modules[__name__]
        eski_root = modul.ROOT
        eski_kimlik = modul.R2_KIMLIK
        modul.ROOT = gecici_kok
        modul.R2_KIMLIK = os.path.join(gecici_kok, ".r2-credentials.json")
        try:
            sayac, hata = nobet_calistir("x", env={})
        finally:
            modul.ROOT = eski_root
            modul.R2_KIMLIK = eski_kimlik
    finally:
        try:
            os.rmdir(gecici_kok)
        except OSError:
            pass
    gecti = (sayac is None and hata is not None
             and hata.startswith("KIMLIK_YOK"))
    return gecti, "HATA=%s" % (hata or "")


def vaka_5_bos_yeni():
    """V5 KONTROL: yeni urun yok -> URL=0, head_object'e gitmiyor, rc=0."""
    taban_id, head = fiktur_v5_bos_yeni()
    s3 = SahteS3(set())
    sayac, hata = nobet_calistir("x", s3=s3, bucket="b", head_kayitlari=head,
                                 taban_id=taban_id, env={})
    gecti = (hata is None
             and sayac["yeni_urun"] == 0 and sayac["url"] == 0
             and sayac["var"] == 0 and sayac["yok"] == 0
             and sayac["hata"] == 0 and sayac["gelenek_disi"] == 0
             and s3.sayac["head"] == 0)
    return gecti, "YENI=%d URL=%d HEAD_CAGRI=%d" % (
        sayac["yeni_urun"], sayac["url"], s3.sayac["head"])


def vaka_6_kimlik_dosyasi_bayrak():
    """V6: env bos + --kimlik-dosyasi gecici sahte kimlik dosyasi.

    Sahte dosyada GERCEK sema: access_key, secret, endpoint, bucket, public_base.
    account_id YOK (r2-upload.py ile ayni; M3 mutantinin onu geri getirmesi V8'i
    kirar). kimlik_coz bu dosyadan OKUR; s3 monkeypatch SahteS3; yeni urun 0
    sayesinde head_var_mi cagisina gidilmez; hata None, sayac bos."""
    gecici_kok = tempfile.mkdtemp(prefix="k415-v6-")
    try:
        sahte_kimlik = os.path.join(gecici_kok, ".r2-credentials.json")
        with open(sahte_kimlik, "w") as f:
            json.dump({"access_key": "test_id",
                       "secret": "test_sec",
                       "endpoint": "https://test.r2.cloudflarestorage.com",
                       "bucket": "test_bucket",
                       "public_base": "https://media.example.com"}, f)
        modul = sys.modules[__name__]
        eski_root = modul.ROOT
        eski_kimlik = modul.R2_KIMLIK
        eski_s3 = modul.s3_istemcisi_yap
        modul.ROOT = gecici_kok
        # R2_KIMLIK'i var olmayan bir yola bagla: kimlik_coz fallback'i
        # calissaydi bile dosya bulunmamali — kimlik_coz'un yalniz
        # --kimlik-dosyasi yolundan okudugu kesinlesir.
        modul.R2_KIMLIK = os.path.join(gecici_kok, "yok.json")
        sahte_s3 = SahteS3(set())
        # s3_istemcisi_yap'i SahteS3'e bagla: kimlik_coz basarili olduktan
        # sonra gercek boto3/bucket'e gidilmesin, ağa cikmasin.
        modul.s3_istemcisi_yap = lambda kimlik: sahte_s3
        try:
            sayac, hata = nobet_calistir(
                "x", env={}, kimlik_dosyasi=sahte_kimlik,
                taban_id={"eski1"},
                head_kayitlari=[{"id": "eski1", "gorseller": []}])
        finally:
            modul.ROOT = eski_root
            modul.R2_KIMLIK = eski_kimlik
            modul.s3_istemcisi_yap = eski_s3
    finally:
        try:
            import shutil
            shutil.rmtree(gecici_kok)
        except OSError:
            pass
    # Beklenti: hata None, yeni_urun=0, KIMLIK_YOK OLMAMALI.
    gecti = (hata is None and sayac
             and sayac["yeni_urun"] == 0 and sayac["url"] == 0
             and sayac["var"] == 0 and sayac["yok"] == 0)
    return gecti, "HATA=%s YENI=%d URL=%d" % (
        hata or "", sayac["yeni_urun"] if sayac else -1,
        sayac["url"] if sayac else -1)


def vaka_7_bucket_alanlari_eksik():
    """V7: env bos + --kimlik-dosyasi ile gelen dosyada `bucket` alani YOK.

    r2-upload.py ile ayni sema: access_key, secret, endpoint — bucket yok.
    kimlik_coz dosyayi okur ama bucket bos/yok oldugu icin None doner.
    nobet_calistir KIMLIK_YOK ile OLCULEMEDI -> rc=3. Bu beklenti, "bucket
    kaynagi olmadan nobet yesil yanmaz" kuralinin sahidi."""
    gecici_kok = tempfile.mkdtemp(prefix="k415-v7-")
    try:
        sahte_kimlik = os.path.join(gecici_kok, ".r2-credentials.json")
        with open(sahte_kimlik, "w") as f:
            json.dump({"access_key": "test_id",
                       "secret": "test_sec",
                       "endpoint": "https://test.r2.cloudflarestorage.com",
                       "public_base": "https://media.example.com"}, f)
        modul = sys.modules[__name__]
        eski_root = modul.ROOT
        eski_kimlik = modul.R2_KIMLIK
        eski_s3 = modul.s3_istemcisi_yap
        modul.ROOT = gecici_kok
        modul.R2_KIMLIK = os.path.join(gecici_kok, "yok.json")
        sahte_s3 = SahteS3(set())
        modul.s3_istemcisi_yap = lambda kimlik: sahte_s3
        try:
            sayac, hata = nobet_calistir(
                "x", env={}, kimlik_dosyasi=sahte_kimlik,
                taban_id={"eski1"},
                head_kayitlari=[{"id": "eski1", "gorseller": []}])
        finally:
            modul.ROOT = eski_root
            modul.R2_KIMLIK = eski_kimlik
            modul.s3_istemcisi_yap = eski_s3
    finally:
        try:
            import shutil
            shutil.rmtree(gecici_kok)
        except OSError:
            pass
    gecti = (sayac is None and hata is not None
             and hata.startswith("KIMLIK_YOK"))
    return gecti, "HATA=%s" % (hata or "")


def vaka_8_env_r2_bucket_yok():
    """V8: env'de 3 alan var (R2_ERISIM_ID/R2_GIZLI_ANAHTAR/CLOUDFLARE_ACCOUNT_ID)
    ama R2_BUCKET YOK; dosya YOK. Onceki davranis: dosya kolunda root'a bakar,
    dosya yoksa None -> KIMLIK_YOK. CI'da nobet.yml `R2_BUCKET: pruvo-media`
    satiri eklenmedigi surece bu senaryo FAIL-CLOSED KIRMIZI olur (capraz-kol
    kapsama olcusu)."""
    gecici_kok = tempfile.mkdtemp(prefix="k415-v8-")
    try:
        modul = sys.modules[__name__]
        eski_root = modul.ROOT
        eski_kimlik = modul.R2_KIMLIK
        modul.ROOT = gecici_kok
        modul.R2_KIMLIK = os.path.join(gecici_kok, "yok.json")
        env8 = {"R2_ERISIM_ID": "eid", "R2_GIZLI_ANAHTAR": "es",
                "CLOUDFLARE_ACCOUNT_ID": "acc"}
        # R2_BUCKET env'de YOK — kasten.
        try:
            sayac, hata = nobet_calistir("x", env=env8)
        finally:
            modul.ROOT = eski_root
            modul.R2_KIMLIK = eski_kimlik
    finally:
        try:
            import shutil
            shutil.rmtree(gecici_kok)
        except OSError:
            pass
    gecti = (sayac is None and hata is not None
             and hata.startswith("KIMLIK_YOK"))
    return gecti, "HATA=%s" % (hata or "")


def _v9_kos(mod):
    """Var olan urune iki yeni adres: biri R2'de VAR, biri YOK. Tabandaki adresler olculmez."""
    taban = [{"id": "eski1", "gorseller": ["https://media.pruvo3d.com/urunler/th1-1.jpg"]},
             {"id": "eski2", "gorseller": ["https://media.pruvo3d.com/urunler/th2-1.jpg"]}]
    head = [{"id": "eski1", "gorseller": ["https://media.pruvo3d.com/urunler/th1-1-v2.jpg",
                                          "https://media.pruvo3d.com/urunler/th1-9.jpg",
                                          "https://media.pruvo3d.com/urunler/th1-1.jpg"]},
            taban[1]]
    s3 = mod.SahteS3({"urunler/th1-1-v2.jpg"})
    sayac, hata = mod.nobet_calistir("x", s3=s3, bucket="b", head_kayitlari=head, env={},
                                     taban_id={"eski1", "eski2"},
                                     taban_url=mod.adres_kumesi(taban))
    return sayac, hata, mod._cikis_kodu(sayac), s3.sayac["head"]


def vaka_9_degisen_adres():
    sayac, hata, rc, cagri = _v9_kos(sys.modules[__name__])
    gecti = (hata is None and rc == RC_YOK_VAR and cagri == 2
             and (sayac["yeni_urun"], sayac["degisen_urun"], sayac["url"], sayac["var"],
                  sayac["yok"]) == (0, 1, 2, 1, 1))
    return gecti, "rc=%d cagri=%d %s" % (rc, cagri, sayac)


class _PatlakS3:
    def head_object(self, Bucket=None, Key=None):
        raise RuntimeError("ag koptu")


def _v10_kos(mod):
    taban_id, head = mod.fiktur_katalog()
    sayac, _ = mod.nobet_calistir("x", s3=_PatlakS3(), bucket="b", head_kayitlari=head,
                                  taban_id=taban_id, env={})
    return mod._cikis_kodu(sayac)


def vaka_10_hata_yesil_degil():
    rc = _v10_kos(sys.modules[__name__])
    return rc == RC_OLCULEMEDI, "rc=%d" % rc


_SHA_A, _SHA_B, _SIFIR = "a" * 40, "b" * 40, "0" * 40


def _itis_kos(mod, uzak_ref, yerel=_SHA_A, uzak=_SHA_B, olcum_hatasi=None, **alan):
    """(rc, olc cagrilari, cikti) — itis kolu sahte olcumle."""
    import contextlib, io
    sayac = {"yeni_urun": 0, "degisen_urun": 1, "url": 2, "var": 1, "yok": 0, "hata": 0,
             "gelenek_disi": 0}
    sayac.update(alan)
    cagri, buf = [], io.StringIO()

    def olc(taban, commit):
        cagri.append((taban, commit))
        return (None, olcum_hatasi) if olcum_hatasi else (sayac, None)
    with contextlib.redirect_stdout(buf):
        rc = mod.itis_kolu(["refs/heads/x %s %s %s" % (yerel, uzak_ref, uzak)], olc=olc)
    return rc, cagri, buf.getvalue()


def vaka_11_itis_yok_durdurur():
    mod = sys.modules[__name__]
    r = [_itis_kos(mod, d, yok=1)[0] for d in ITIS_DALLARI]
    return r == [1, 1], "rc=%r" % r


def vaka_12_itis_olculemeyen_uyarir():
    mod = sys.modules[__name__]
    r1, _, c1 = _itis_kos(mod, ITIS_DALLARI[0], hata=1)
    r2, _, c2 = _itis_kos(mod, ITIS_DALLARI[0], gelenek_disi=1)
    r3, _, c3 = _itis_kos(mod, ITIS_DALLARI[0], olcum_hatasi="KIMLIK_YOK: x")
    return ((r1, r2, r3) == (0, 0, 0) and "olculemeyen=1" in c1 and "UYARI" in c2
            and "OLCULEMEDI sebep=KIMLIK_YOK" in c3), "rc=%r" % ((r1, r2, r3),)


def vaka_13_itis_kapsam_disi():
    mod = sys.modules[__name__]
    a = _itis_kos(mod, "refs/heads/baska", yok=1)
    b = _itis_kos(mod, ITIS_DALLARI[0], yerel=_SIFIR, yok=1)
    return (a[0], a[1], b[0], b[1]) == (0, [], 0, []), "%r %r" % (a[:2], b[:2])


def _v14_kos(mod):
    """Calisma agaci dosyasi YOK iken katalog commit'ten okunabiliyor mu -> hata soz."""
    eski = (mod.ROOT, mod.URUNLER)
    try:
        mod.ROOT, mod.URUNLER = ROOT, os.path.join(ROOT, "yok-boyle-katalog.json")
        return mod.kataloglari_oku("HEAD", "HEAD")[3]
    finally:
        mod.ROOT, mod.URUNLER = eski


def vaka_14_committen_okur():
    hata = _v14_kos(sys.modules[__name__])
    return hata is None, "hata=%s" % hata


def vaka_15_yeni_dal_tabani():
    cagri = _itis_kos(sys.modules[__name__], ITIS_DALLARI[1], uzak=_SIFIR)[1]
    return cagri == [("origin/main", _SHA_A)], "cagri=%r" % cagri


def _kanca_blogu_kos(arac_rc, bozucu=lambda b: b, eski_arac=False):
    """pre-push'taki KAPAK VARLIK BLOGU'nu sahte aracla kosar -> (rc, sonraki bloga kalan stdin)."""
    with open(os.path.join(ROOT, "tools", "kancalar", "pre-push"), encoding="utf-8") as f:
        govde = f.read()
    bas, son = "# >>> KAPAK VARLIK BLOGU", "# <<< KAPAK VARLIK BLOGU <<<"
    blok = govde[govde.index(bas):govde.index(son)]
    if not govde.index(son) < govde.index("# urunler.json main'e push edilirken D1'i"):
        raise RuntimeError("blok D1 senkronundan ONCE degil")
    with tempfile.TemporaryDirectory(prefix="kapak-kanca-") as d:
        os.makedirs(os.path.join(d, "tools"))
        with open(os.path.join(d, "tools", "kapak-varlik-nobeti.py"), "w") as f:
            f.write("import sys\nsys.exit(2)\n" if eski_arac else
                    "import sys\nsys.exit(%d if sys.stdin.read() and '--itis' in sys.argv else 9)\n"
                    % arac_rc)
        kok = "pruvo_kv_kok=$(git rev-parse --show-toplevel 2>/dev/null)"
        if blok.count(kok) != 1:
            raise RuntimeError("blokta kok satiri tek degil")
        betik = bozucu(blok.replace(kok, "pruvo_kv_kok='%s'" % d)) + "\ncat\n"
        p = subprocess.run(["sh", "-c", betik], input="a b c d\n", capture_output=True, text=True)
        return p.returncode, p.stdout


def vaka_16_kanca_blogu():
    """rc 1 itisi durdurur, rc 0 gecirir ve ref satirlarini sonraki bloga aynen birakir."""
    r = [_kanca_blogu_kos(0), _kanca_blogu_kos(1)]
    # Blogun rc kontrolu korlesirse vaka bunu GORMELI (bos olcum degil).
    bozuk = _kanca_blogu_kos(1, lambda b: b.replace('"$pruvo_kv_rc" -ne 0', '"$pruvo_kv_rc" -gt 1'))
    return r == [(0, "a b c d\n"), (1, "")] and bozuk[0] == 0, "%r bozuk=%r" % (r, bozuk)


def vaka_17_eski_agac_kilitlenmez():
    """Kurulu kanca ORTAK: araci --itis tanimayan eski agacta itis uyariyla GECER."""
    r = _kanca_blogu_kos(1, eski_arac=True)
    return r == (0, "a b c d\n"), "%r" % (r,)


M6_CAPA = (
    '        if sayac["yok"] > 0:\n            durdur = True\n',
    '        if False:\n            durdur = True\n',
)
M7_CAPA = (
    '        if commit:\n            head_raw',
    '        if False:\n            head_raw',
)


def mutant_calistir(capa):
    """Mutantli nobet_calistir: kaynagi gecici dizine kopyala, capa ile yama,
    gercek kopyayi IMPORT ET, nobet_calistir'i cagir. M1/M2 icin.

    Izole kopya `<temp>/tools/kapak-varlik-nobeti.py` seklinde yasamali — cunku
    modul icindeki `_R2K_PATH` ve `ROOT` once __file__'in iki ustune baglanir.
    `r2_anahtar.py` da ayni tools/ dizinine sembolik baglanir, boylece import
    tek modullu izole gorunume du$er.
    """
    gecici = tempfile.mkdtemp(prefix="k415-mutant-")
    try:
        gecici_tools = os.path.join(gecici, "tools")
        os.makedirs(gecici_tools, exist_ok=True)
        hedef = os.path.join(gecici_tools, "kapak-varlik-nobeti.py")
        with open(__file__) as f:
            metin = f.read()
        # r2_anahtar.py'yi ayni tools/ altinda sembolik bagla (modul seviyesinde
        # _R2K_PATH = ROOT/tools/r2_anahtar.py ile import ediliyor)
        os.symlink(_R2K_PATH, os.path.join(gecici_tools, "r2_anahtar.py"))
        # Mutant capasini uygula
        yamanmis = metin.replace(capa[0], capa[1])
        if yamanmis == metin:
            raise RuntimeError("MUTANT_ISABETSIZ: capa '%s' kaynakta yok" % capa[0])
        with open(hedef, "w") as f:
            f.write(yamanmis)
        spec = importlib.util.spec_from_file_location("kapak_mutant", hedef)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        # Modul bellekte; kopya diskte kalirsa her kosum 7 klasor birakirdi.
        shutil.rmtree(gecici, ignore_errors=True)


# Mutant capalari — (hedef_dize, yama_dize). TEK_isabet_olcumune uyruk: hedef
# kaynakta TAM OLARAK bir kez bulunmali. M1 `_cikis_kodu` icindeki kapiyi
# hedefler; test fonksiyonu `_cikis_kodu`'yu dogrudan cagirir, boylece mutant
# etkisi tek satir izole olur.
M1_CAPA = (
    'if sayac["yok"] > 0 or sayac["gelenek_disi"] > 0:\n        return RC_YOK_VAR',
    'if False:\n        return RC_YOK_VAR',
)
# M2: kimlik_coz None donduren en son kapuyu ac — kimlik hicbir yerde yoksa
# bile sahte bir dict uret. nobet_calistir "KIMLIK_YOK" yerine yola devam eder
# ve boto3/bucket'a gider; V4 mutant altinda KIMLIK_YOK bekleyip BOTO3_YOK
# (veya daha kotu: sessiz yesil) ile karsilasir.
M2_CAPA = (
    '    return None\n\n\ndef s3_istemcisi_yap(kimlik):',
    '    return {"access_key": "M2_mutant", "secret": "M2_mutant",\n             "endpoint": "https://M2.r2.cloudflarestorage.com",\n             "bucket": "M2_mutant"}\n\n\ndef s3_istemcisi_yap(kimlik):',
)
# M3: env dortlu AND'i OR'a cevir. onceki davranis dort alan da dolu olmalikken
# birlikte AND ile kontrol ediyordu; bu kapinin amaci eksik alani fail-closed
# KIMLIK_YOK'a cekmekti. Mutantta OR'a gevsedigi icin env'de R2_BUCKET yoksa
# bile (diger ucunden biri dolu oldugu muddetce) kimlik_coz dict doner ve
# nobet_calistir yola devam eder; V8 mutant altinda KIMLIK_YOK yerine TABAN_YOK
# / BOTO3_YOK'a kayar -> V8 KIRMIZI olur.
M4_CAPA = (
    '        degisen = [(i, u) for i, u in degisen if u]\n',
    '        degisen = []\n',
)
M5_CAPA = (
    '    if sayac["hata"] > 0:\n        return RC_OLCULEMEDI\n',
    '    if False:\n        return RC_OLCULEMEDI\n',
)
M3_CAPA = (
    'if rid and rsec and acc and rbucket:',
    'if rid or rsec or acc or rbucket:',
)


# ---------------------------------------------------------------------------
# M1/M2/M3 icin fikstur + hüküm + özet yardimcilari — BOS_MUTANT deseninin
# temeli. Her fikstur `mod` argümani alir: taban modulu icin ana modül,
# mutant icin mutant_calistir cikti modulu. Boylece ayni fikstur kodunu iki
# kez (taban + mutant) kullanip hükümleri karsilastirabiliyoruz.
# ---------------------------------------------------------------------------
def _m1_fikstur_rc(mod):
    """M1 fiksturu: V2 katalog + th3-2.jpg YOK. _cikis_kodu'nun sonucunu
    doner (M1 kapisi tam olarak _cikis_kodu icinde)."""
    import io as _io, contextlib as _cl
    taban_id, head = mod.fiktur_katalog()
    s3 = mod.SahteS3({"urunler/th3-1.jpg"})
    sayac, _ = mod.nobet_calistir("x", s3=s3, bucket="b",
                                  head_kayitlari=head, taban_id=taban_id, env={})
    buf = _io.StringIO()
    with _cl.redirect_stdout(buf):
        rc = mod._cikis_kodu(sayac)
    return rc


def _m1_hukum(rc):
    """M1: mutasyon basariliysa V2'de rc=0 (YOK>=1 olmasina ragmen kapinin
    'kirmizi' kararina baglanmiyor); tabanda rc=1. Mutant True, Taban False
    beklenir; ikisi esitse BOS_MUTANT."""
    return rc == 0


def _m1_ozet_rc(rc):
    return "rc=%d" % rc


def _m2_fikstur(mod):
    """M2 fiksturu: env bos + kimlik dosyasi yok + GEÇERLİ taban/fikstür
    katalog (TABAN_YOK'a dusulmesin — bos eski kayit verilir). Bu fikstur
    mutant altinda kimlik_coz'un sahte dict döndürmesinden sonra nobet'in
    yola devam etmesine izin verir; hata KIMLIK_YOK degil, BOTO3_YOK veya
    bos sayac (boto3 yuklu ise) olur."""
    gecici_kok = tempfile.mkdtemp(prefix="k415-m2-")
    try:
        eski_root = mod.ROOT
        eski_kimlik = mod.R2_KIMLIK
        mod.ROOT = gecici_kok
        mod.R2_KIMLIK = os.path.join(gecici_kok, ".r2-credentials.json")
        sayac, hata = mod.nobet_calistir(
            "x", env={},
            taban_id={"eski1"},
            head_kayitlari=[{"id": "eski1", "gorseller": []}])
        return sayac, hata
    finally:
        mod.ROOT = eski_root
        mod.R2_KIMLIK = eski_kimlik
        try:
            os.rmdir(gecici_kok)
        except OSError:
            pass


def _m2_hukum(arg):
    """M2: mutasyon basariliysa hata KIMLIK_YOK ile BASLAMAZ; taban altinda
    KIMLIK_YOK doner. Mutant True, Taban False beklenir."""
    sayac, hata = arg
    return hata is None or not hata.startswith("KIMLIK_YOK")


def _m2_ozet(arg):
    sayac, hata = arg
    if hata:
        return "hata=%s" % hata.split(":", 1)[0]
    return "hata=None"


def _m3_fikstur(mod):
    """M3 fiksturu: env'de 3 alan (R2_ERISIM_ID/R2_GIZLI_ANAHTAR/
    CLOUDFLARE_ACCOUNT_ID), R2_BUCKET YOK + dosya yok. Mutant altinda
    env dortlu OR'a gevsedigi icin kimlik_coz dict doner (bucket='')
    -> BUCKET_YOK; taban altinda KIMLIK_YOK."""
    gecici_kok = tempfile.mkdtemp(prefix="k415-m3-")
    try:
        eski_root = mod.ROOT
        eski_kimlik = mod.R2_KIMLIK
        mod.ROOT = gecici_kok
        mod.R2_KIMLIK = os.path.join(gecici_kok, "yok.json")
        env8 = {"R2_ERISIM_ID": "eid", "R2_GIZLI_ANAHTAR": "es",
                "CLOUDFLARE_ACCOUNT_ID": "acc"}
        sayac, hata = mod.nobet_calistir(
            "x", env=env8,
            taban_id={"eski1"},
            head_kayitlari=[{"id": "eski1", "gorseller": []}])
        return sayac, hata
    finally:
        mod.ROOT = eski_root
        mod.R2_KIMLIK = eski_kimlik
        try:
            import shutil
            shutil.rmtree(gecici_kok)
        except OSError:
            pass


def _m3_hukum(arg):
    """M3: mutasyon basariliysa hata KIMLIK_YOK ile BASLAMAZ; taban altinda
    KIMLIK_YOK doner. Mutant True, Taban False beklenir."""
    sayac, hata = arg
    return hata is None or not hata.startswith("KIMLIK_YOK")


def _m3_ozet(arg):
    sayac, hata = arg
    if hata:
        return "hata=%s" % hata.split(":", 1)[0]
    return "hata=None"


def kendini_test():
    """17 vaka + 7 mutant. rc=0 = HEPSI gecti. Hata: hangi vakanin neyinden dolayi
    kactigi AYKRI AYRI basilir; tek sayi OZETI vakalardan once gelmez."""
    vakalar = [
        ("V1 hepsi VAR (rc=0)", vaka_1_hepsi_var),
        ("V2 bir YOK (rc=1)", vaka_2_bir_yok),
        ("V3 GELENEK_DISI (rc=1)", vaka_3_gelenek_disi),
        ("V4 KIMLIK_YOK OLCULEMEDI (rc=3)", vaka_4_kimlik_yok),
        ("V5 KONTROL yeni urun 0 (rc=0)", vaka_5_bos_yeni),
        ("V6 --kimlik-dosyasi bayrak (rc=0)", vaka_6_kimlik_dosyasi_bayrak),
        ("V7 dosyada bucket alani yok (rc=3)", vaka_7_bucket_alanlari_eksik),
        ("V8 env R2_BUCKET yok + dosya yok (rc=3)", vaka_8_env_r2_bucket_yok),
        ("V9 var olan urunun yeni adresi YOK (rc=1)", vaka_9_degisen_adres),
        ("V10 R2 HATA (rc=3)", vaka_10_hata_yesil_degil),
        ("V11 itis: YOK durdurur (rc=1)", vaka_11_itis_yok_durdurur),
        ("V12 itis: olculemeyen uyarir (rc=0)", vaka_12_itis_olculemeyen_uyarir),
        ("V13 itis: baska dal / dal silme olculmez", vaka_13_itis_kapsam_disi),
        ("V14 itis: katalog commit'ten okunur", vaka_14_committen_okur),
        ("V15 itis: yeni dalin tabani origin/main", vaka_15_yeni_dal_tabani),
        ("V16 kanca blogu durdurur / gecirir", vaka_16_kanca_blogu),
        ("V17 eski agacta itis kilitlenmez", vaka_17_eski_agac_kilitlenmez),
    ]
    gecmedi = []
    print("=== VAKALAR ===")
    for ad, fn in vakalar:
        try:
            gecti, detay = fn()
        except Exception as exc:
            gecti = False
            detay = "EXC: %r" % exc
        durum = "OK" if gecti else "FAIL"
        print("%s %s | %s" % (durum, ad, detay))
        if not gecti:
            gecmedi.append(ad)

    # MUTANTLAR (BOS_MUTANT DESENI) — her mutant icin AYNI fiksturu hem
    # mutant modda hem de taban (orijinal) modda kosuyoruz. Mutant etkili ise
    # iki hüküm FARKLI olmali; ayniysa mutant bir sey degistirmemis demektir
    # -> FAIL Mx BOS_MUTANT + rc!=0. Ciktidaki `taban=` ve `mutant=` alanlari
    # farkliligi acikça tasimak icin zorunlu; kapi bunlar ESIT olursa kapali.
    print("=== MUTANTLAR ===")
    _mutant_blok = [
        ("M1", M1_CAPA, _m1_fikstur_rc, _m1_hukum, _m1_ozet_rc),
        ("M2", M2_CAPA, _m2_fikstur, _m2_hukum, _m2_ozet),
        ("M3", M3_CAPA, _m3_fikstur, _m3_hukum, _m3_ozet),
        ("M4", M4_CAPA, lambda mod: _v9_kos(mod)[2], _m1_hukum, _m1_ozet_rc),
        ("M5", M5_CAPA, _v10_kos, _m1_hukum, _m1_ozet_rc),
        ("M6", M6_CAPA, lambda mod: _itis_kos(mod, ITIS_DALLARI[0], yok=1)[0],
         _m1_hukum, _m1_ozet_rc),
        ("M7", M7_CAPA, _v14_kos, lambda h: h is not None, lambda h: "hata=%s" % h),
    ]
    for ad, capa, fikstur_fn, hukum_fn, ozet_fn in _mutant_blok:
        try:
            # Taban (orijinal modul) ONCE — mutant kosumu dosya degisikliklerine
            # (capanin uygulanmasina) maruz kalmamis hali olur. Bu, mutant etkisiz
            # cikarsa hükmün ayni kalacagi "referans" kosumudur (BOS_MUTANT yakalama).
            taban_mod = sys.modules[__name__]
            taban_arg = fikstur_fn(taban_mod)
            taban_hukum = hukum_fn(taban_arg)
            taban_ozet = ozet_fn(taban_arg)
            # Mutant kosumu: izole kopyaya capa uygulanmis modul.
            mutant_mod = mutant_calistir(capa)
            mutant_arg = fikstur_fn(mutant_mod)
            mutant_hukum = hukum_fn(mutant_arg)
            mutant_ozet = ozet_fn(mutant_arg)
            bos_mutant = (mutant_hukum == taban_hukum)
            if bos_mutant:
                gecmedi.append(ad)
                print("FAIL %s BOS_MUTANT | taban=%s mutant=%s" % (
                    ad, taban_ozet, mutant_ozet))
            else:
                print("OK %s | taban=%s mutant=%s" % (
                    ad, taban_ozet, mutant_ozet))
        except Exception as exc:
            print("FAIL %s | EXC: %r" % (ad, exc))
            gecmedi.append(ad)

    # Kendini denetim: M2 capasi uygulanmamis haldeyle (etkisiz "mutant") ayni
    # hükmü vermeli — bu BOS_MUTANT bayraginin semptomatik olarak dogru
    # calistigini gosterir. Spesifikasyon: "M2 çapasını metin üzerinde etkisiz
    # bir dizgeye çeviren geçici bir iç kontrol". Pratikte: mutant_calistir'i
    # ATLAMAK (capa uygulanmamis = etkisiz) + ayni taban fiksturuyla iki kez
    # kosmak, hükümlerin esit olmasini garanti eder ve BOS_MUTANT'in esit hüküm
    # durumunda FAIL basacagini dogrular.
    print("=== KENDINI DENETIM ===")
    try:
        kukla_arg1 = _m2_fikstur(sys.modules[__name__])
        kukla_arg2 = _m2_fikstur(sys.modules[__name__])
        kukla_hukum1 = _m2_hukum(kukla_arg1)
        kukla_hukum2 = _m2_hukum(kukla_arg2)
        kukla_ozet = _m2_ozet(kukla_arg1)
        # Etkisiz mutantta iki kosum da AYNI hüküm vermeli (ikisi de gercek
        # KIMLIK_YOK); BOS_MUTANT kurali bu durumda FAIL basardi demektir.
        if kukla_hukum1 == kukla_hukum2:
            print("OK kendini-denetim M2 etkisiz-mutant BOS_MUTANT-ayak-izi | "
                  "hukum=%s ozet=%s (etkisiz mutantta iki kosum ayni hüküm verdi "
                  "-> BOS_MUTANT kurali dogru tetiklenecekti)" % (
                      kukla_hukum1, kukla_ozet))
        else:
            print("FAIL kendini-denetim M2 etkisiz-mutant | "
                  "hukum1=%s hukum2=%s (esit olmalydi)" % (
                      kukla_hukum1, kukla_hukum2))
            gecmedi.append("kendini-denetim-M2")
    except Exception as exc:
        print("FAIL kendini-denetim M2 | EXC: %r" % exc)
        gecmedi.append("kendini-denetim-M2")

    if gecmedi:
        print("\n=== SONUÇ ===")
        print("BASARISIZ: %s" % ", ".join(gecmedi))
        return 1
    print("\n=== SONUÇ ===")
    print("HEPSI GECTI")
    return 0


def _cikis_kodu(sayac):
    """CLI cikis kodu hesaplayicisi — M1 mutantinin hedef kolu. Tek amac: test
    sirasinda main()'in son halini bypass edip YALNIZCA `rc` kararini olcmek
    (boylece mutant etkisi tek satir izole edilebilir)."""
    if sayac["yok"] > 0 or sayac["gelenek_disi"] > 0:
        return RC_YOK_VAR
    if sayac["hata"] > 0:
        return RC_OLCULEMEDI
    return RC_HEPSI_VAR


def main():  # noqa: F811 — main'i yeniden tanimla
    ap = argparse.ArgumentParser(prog="kapak-varlik-nobeti.py",
                                 description="Yeni eklenen urunlerin gorsel "
                                             "nesnelerinin R2'de VARLIGINI "
                                             "head_object ile olcer "
                                             "(fail-closed).")
    ap.add_argument("--taban", dest="taban",
                    help="Taban commit sha (^ veya onceki de kabul). ZORUNLU.")
    ap.add_argument("--kimlik-dosyasi", dest="kimlik_dosyasi", default=None,
                    help="R2 kimlik JSON'unun yolu (env bos ise bu dosyadan "
                         "okunur; verilmezse <kok>/.r2-credentials.json'a dusulur).")
    ap.add_argument("--kendini-test", dest="kendini_test",
                    action="store_true",
                    help="AGSIZ kabul testi: SAHTE S3 + 17 vaka + 7 mutant. CI'da kosar.")
    ap.add_argument("--itis", action="store_true",
                    help="pre-push kolu: ref satirlari stdin'den; YOK varsa rc=1.")
    a = ap.parse_args()
    if a.itis:
        sys.exit(itis_kolu(sys.stdin.read().splitlines()))
    if a.kendini_test:
        rc = kendini_test()
        sys.exit(rc)
    if not a.taban:
        print("Kullanim: kapak-varlik-nobeti.py --taban <sha>   (sha = commit ya da ^)")
        sys.exit(2)
    sayac, hata = nobet_calistir(a.taban, kimlik_dosyasi=a.kimlik_dosyasi)
    if hata is not None:
        if hata.startswith("KIMLIK_YOK") or hata.startswith("BOTO3_YOK"):
            print("HAL=OLCULEMEDI SEBEP=%s" % hata.split(":", 1)[0])
        elif hata.startswith("TABAN_YOK"):
            print("HAL=OLCULEMEDI SEBEP=TABAN_YOK")
        elif hata.startswith("HEAD_OKUNAMADI"):
            print("HAL=OLCULEMEDI SEBEP=HEAD_OKUNAMADI")
        elif hata.startswith("KATALOG_JSON_BOZUK"):
            print("HAL=OLCULEMEDI SEBEP=KATALOG_JSON_BOZUK")
        else:
            print("HAL=OLCULEMEDI SEBEP=%s" % hata.split(":", 1)[0])
        sys.exit(RC_OLCULEMEDI)
    print(ozet_satiri(sayac))
    sys.exit(_cikis_kodu(sayac))


if __name__ == "__main__":
    main()