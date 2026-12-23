#!/usr/bin/env python3
# KraL sabah rutini — her gün 06:20'de cron ile koşar, o günün Tamirci spec'ini üretir.
# Kaynak-doğrusu: kutu + açık-kalem defteri + DEVAM + gh run list + git branch.
# Çıktı: ~/.claude/cron/tamirci-spec/KraL-Tamirci-<YYYYAAGG>.md
#
# Fail-loud: herhangi bir girdi okunamazsa o alan "OLCULEMEDI" olur VE rc=1 döner.
#
# ============================================================================
# 27 AĞU 2026 — `KraL-SabahTeslim-27Agu`: ÜÇ SINIF ONARIMI (tekil yama DEĞİL)
# ----------------------------------------------------------------------------
# ARIZA: cron 06:20'de `/usr/bin/python3` ile koştu, araç açılışta
#   `TypeError: unsupported operand type(s) for |: 'type' and 'NoneType'`
# ile düştü → o günün spec'i HİÇ ÜRETİLMEDİ ve kimse bunu görmedi.
#
# ① YORUMLAYICI VARSAYIMI KALDIRILDI (pin DEĞİL, KOD İNDİRİLDİ).
#    `X | None` / `tuple[list[dict], int]` gibi yazımlar annotation'ları
#    TANIM ANINDA değerlendirir; 3.9'da `type.__or__` yoktur → TypeError.
#    ÇARE `from __future__ import annotations`: TÜM annotation'lar dizgeye
#    döner, hiçbiri çalıştırma anında değerlendirilmez. Bu tek satır dosyadaki
#    HER annotation'ı — bugünküleri de yarın eklenecekleri de — kapsar; tek
#    satırı 3.9'a çevirmek yalnız BUGÜNKÜ yüzü kapatırdı.
#    🔴 CRONTAB'A DOKUNULMADI, gerekçe yazılı: (a) crontab satırının uzun yolu
#    ~100 karakterde kesen bilinen tuzağı var ([[crontab-uzun-yolu-keser]]),
#    (b) yorumlayıcıyı ÇİVİLEMEK varsayımı kaldırmaz, YERİNİ DEĞİŞTİRİR —
#    `/opt/homebrew/bin/python3` bir brew yükseltmesinde kaybolabilir ve arıza
#    BİREBİR geri gelir. Kod her iki yorumlayıcıda koşarsa varsayım YOK olur.
#
# ② VARSAYIM ÖLÇÜLÜYOR — VE ÖLÇÜT TEK KAYNAKTAN OKUNUYOR.
#    `--kendini-test` yorumlayıcı adlarını ELLE TAŞIMAZ: `crontab -l` içinden
#    bu betiği çağıran satırı bulup yorumlayıcıyı ORADAN okur (ikiz tanım YOK),
#    sonra aracı O yorumlayıcıyla `--ortam-testi` modunda FİİLEN çalıştırır.
#    Bugünkü arıza bu kolla ADIYLA düşerdi: `CAPRAZ_ORTAM=DUSTU`.
#    crontab okunamazsa `OLCULEMEDI` + rc≠0 (fail-closed).
#
# ③ 🔴 SONUÇ KOLU — ASIL KÖR NOKTA. Bugünkü arızayı gizleyen şey `rc` değildi;
#    kimse "spec ÜRETİLDİ Mİ" diye SORMUYORDU. Araç `rc=0` dönse bile dosya
#    yoksa bu bir ARIZADIR. `sonuc_kolu()` yazımdan SONRA diskten ölçer ve
#    `SONUC_KOLU=SPEC_URETILMEDI` basıp rc'yi yükseltir.
# ============================================================================
#
# Bayraklar:
#   --kuru          : dosya yazmaz, sadece özet satırı basar
#   --kendini-test  : iç sağlık + ÇAPRAZ ORTAM kontrolü; rc=0/1 ile çıkar (A1)
#   --ortam-testi   : modülü yükler, tek satır ortam raporu basar, çıkar
#   --spec-dizin D  : spec'in yazılacağı dizini değiştirir (A3 fikstürü)

from __future__ import annotations

import argparse
import ast
import datetime as dt
import importlib.util
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

# ---- sabit yollar ----
KUTU = Path("/Users/okan/.claude/projects/-Users-okan-dev-pruvo/memory/mimar-posta-kutusu.md")
KALEMLER = Path("/Users/okan/.claude/projects/-Users-okan-dev-pruvo/memory/acik-kalemler.md")
DEVAM = Path("/Users/okan/dev/pruvo/DEVAM.md")
REPO = Path("/Users/okan/dev/pruvo")
SPEC_DIR = Path.home() / ".claude/cron/tamirci-spec"
# Günlük motor raporu (cron-dir, git-dışı); tablo_metni import edilir.
MOTOR_RAPORU_DOSYA = Path("/Users/okan/.claude/cron/gunluk-motor-raporu.py")

# ---- ORTAM SÖZLEŞMESİ (① + ②) ----
BU_BETIK = Path(os.path.abspath(__file__))

# ============================================================================
# 🔴 27 AĞU 2026 — `KraL-SabahYorumlayici-27Agu`: ASGARİ SÜRÜM ARTIK LİTERAL DEĞİL
# ----------------------------------------------------------------------------
# ESKİ HÂL: `ASGARI_SURUM = (3, 7)` — ELLE yazılmış bir sayı; gerekçesi yalnız
# üstündeki YORUM SATIRINDA duruyordu. Kusur bu evin tekrar eden sınıfının bir
# yüzü: bir yerde ÜRETİLEN değerin tüketicisi BAŞKA EKSENİ okur. Burada tüketici
# (`ortam_uyumlu`) "kodun gerçekten neye ihtiyacı var" sorusunu değil, "birinin
# bir gün yazdığı sayı" sorusunu okuyordu. Sonuç: dosyaya çalıştırma anında
# değerlendirilen bir `X | Y` ya da `match` girdiği anda literal 3.7'de KALIR,
# kol 3.9'da `UYUM=EVET` basar ve araç KENDİ ÇALIŞAMAYACAĞI sürümü ONAYLAR.
# 27 Ağu sabahı `kral-sabah.log`a düşen tam olarak buydu: TypeError'ın hemen
# ardından `ASGARI=3.7 UYUM=EVET`.
#
# YENİ HÂL: asgari sürüm KAYNAĞIN KENDİSİNDEN türetilir (AST taraması). Yarın
# eklenecek sözdizimi de kapsanır, çünkü ölçülen şey METNİN KENDİSİDİR.
# 🔴 FAIL-CLOSED: türetme yapılamıyorsa (kaynak okunamadı / bu yorumlayıcı
# kaynağı DERLEYEMİYOR) hüküm `ASGARI=OLCULEMEDI UYUM=HAYIR`dır — sessiz yeşil
# YOK. "Çalışamayacağım sürümde yeşil yakmak" bu kalemin ta kendisiydi.
#
# ⚠️ SINIR (bilerek yazıldı, iddia edilmiyor): bu tarama SÖZDİZİMİ eksenini
# ölçer, KÜTÜPHANE eksenini (`str.removeprefix`, `zoneinfo`, …) DEĞİL. Kütüphane
# sapması ② ÇAPRAZ ORTAM kolunun işidir — orada araç crontab'ın kendi
# yorumlayıcısıyla FİİLEN koşturulur.
# ============================================================================

# Sözdizimi-kapısı olmayan bir dosyanın tabanı: f-string (3.6).
_SURUM_TABANI = (3, 7)

# PEP 585 — yerleşik jenerikler (`list[int]`), 3.9.
_PEP585_ADLARI = ("list", "dict", "set", "frozenset", "tuple", "type")
# PEP 604 — `X | Y` yalnız BU adlar/`None` arasında görülürse tip birleşimi
# sayılır. Amaç yanlış-pozitifi kesmek: `bayrak | MASKE` bir tip ifadesi DEĞİL,
# ve yanlış-pozitif fail-closed kolu yüzünden aracı DURDURURDU.
_TIP_ADLARI = ("str", "int", "float", "bool", "bytes", "bytearray", "complex",
               "object", "list", "dict", "set", "frozenset", "tuple", "type",
               "Path", "Any")


def surum_dizgesi(vi=None) -> str:
    vi = vi or sys.version_info
    return "%d.%d.%d" % (vi[0], vi[1], vi[2])


def _annotation_dugumleri(agac):
    """Annotation BAĞLAMINDA duran düğümlerin kimlik kümesi.

    `from __future__ import annotations` YALNIZ bu bağlamı dizgeye çevirir;
    çalıştırma bağlamındaki aynı yazım hâlâ o sürümü İSTER. Ayrım bu yüzden şart.
    """
    kokler = []
    for d in ast.walk(agac):
        if isinstance(d, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if d.returns is not None:
                kokler.append(d.returns)
            a = d.args
            gruplar = [getattr(a, "posonlyargs", None) or [], a.args, a.kwonlyargs]
            for grup in gruplar:
                for arg in grup:
                    if arg.annotation is not None:
                        kokler.append(arg.annotation)
            for arg in (a.vararg, a.kwarg):
                if arg is not None and arg.annotation is not None:
                    kokler.append(arg.annotation)
        elif isinstance(d, ast.AnnAssign) and d.annotation is not None:
            kokler.append(d.annotation)
    icinde = set()
    for k in kokler:
        for d in ast.walk(k):
            icinde.add(id(d))
    return icinde


def _tip_ifadesi_mi(d) -> bool:
    """`X | Y`nin operandı bir TİP gibi mi duruyor (yanlış-pozitif kesici)."""
    if isinstance(d, ast.Constant):
        return d.value is None
    if isinstance(d, ast.Name):
        return d.id in _TIP_ADLARI
    if isinstance(d, ast.Attribute):
        return d.attr in _TIP_ADLARI or d.attr[:1].isupper()
    if isinstance(d, ast.Subscript):
        return _pep585_mi(d) or _tip_ifadesi_mi(d.value)
    if isinstance(d, ast.BinOp) and isinstance(d.op, ast.BitOr):
        return _tip_ifadesi_mi(d.left) and _tip_ifadesi_mi(d.right)
    return False


def _pep585_mi(d) -> bool:
    return isinstance(d, ast.Subscript) and isinstance(d.value, ast.Name) \
        and d.value.id in _PEP585_ADLARI


def asgari_surum_turet(kaynak=None, yol=None):
    """KAYNAK METNİN gerçek asgari Python sürümünü TÜRETİR (literal YOK).

    Döner: (surum|None, kanit, sebep)
      * `surum is None` ⇒ `sebep` doludur ve hüküm FAIL-CLOSED'dur.
      * `kanit` = [(surum, etiket, satir), ...] — sayının NEREDEN geldiği.
    """
    yol = str(yol or BU_BETIK)
    if kaynak is None:
        try:
            with open(yol, encoding="utf-8") as f:
                kaynak = f.read()
        except Exception as e:
            return None, [], "KAYNAK_OKUNAMADI %s: %s" % (type(e).__name__, str(e)[:120])
    try:
        agac = ast.parse(kaynak, filename=yol)
    except SyntaxError as e:
        # 🔴 Bu KESİN OLUMSUZ bir hükümdür, "ölçemedim" değil: koşan yorumlayıcı
        #    bu kaynağı DERLEYEMİYOR. Sürüm numarası kıyaslamaya bile gerek yok.
        return None, [], "SOZDIZIM satir=%s: %s" % (
            getattr(e, "lineno", "-"), str(getattr(e, "msg", e))[:120])

    annot = _annotation_dugumleri(agac)
    kanit = []

    def talep(surum, etiket, dugum):
        kanit.append((surum, etiket, int(getattr(dugum, "lineno", 0) or 0)))

    gelecek_annot = False
    for d in ast.walk(agac):
        if isinstance(d, ast.ImportFrom) and d.module == "__future__":
            for al in d.names:
                if al.name == "annotations":
                    gelecek_annot = True
                    talep((3, 7), "from __future__ import annotations", d)

    Match = getattr(ast, "Match", None)
    TryStar = getattr(ast, "TryStar", None)
    NamedExpr = getattr(ast, "NamedExpr", None)

    for d in ast.walk(agac):
        annot_icinde = id(d) in annot
        if NamedExpr is not None and isinstance(d, NamedExpr):
            talep((3, 8), "walrus ':='", d)
        elif isinstance(d, ast.arguments) and getattr(d, "posonlyargs", None):
            talep((3, 8), "yalniz-konumsal parametre '/'", d)
        elif Match is not None and isinstance(d, Match):
            talep((3, 10), "match/case", d)
        elif TryStar is not None and isinstance(d, TryStar):
            talep((3, 11), "except*", d)
        elif isinstance(d, ast.BinOp) and isinstance(d.op, ast.BitOr) \
                and _tip_ifadesi_mi(d.left) and _tip_ifadesi_mi(d.right):
            if annot_icinde and gelecek_annot:
                continue  # dizgeye döner; çalıştırma anında DEĞERLENDİRİLMEZ
            talep((3, 10), "PEP604 'X | Y'%s" % (
                " (annotation, __future__ YOK)" if annot_icinde else " (calistirma baglami)"), d)
        elif _pep585_mi(d):
            if annot_icinde and gelecek_annot:
                continue
            talep((3, 9), "PEP585 '%s[...]'%s" % (
                d.value.id,
                " (annotation, __future__ YOK)" if annot_icinde else " (calistirma baglami)"), d)

    if not kanit:
        return _SURUM_TABANI, [], ""
    return max(k[0] for k in kanit), kanit, ""


# 🔴 TÜRETİLİR — modül yüklenirken, KENDİ kaynağından. Elle atanmaz.
ASGARI_SURUM, ASGARI_KANIT, ASGARI_SEBEP = asgari_surum_turet()


def asgari_dizgesi(surum=-1) -> str:
    """(3, 10) -> '3.10' · None -> 'OLCULEMEDI'. Varsayılan: bu betiğinki."""
    if surum == -1:
        surum = ASGARI_SURUM
    if surum is None:
        return "OLCULEMEDI"
    return "%d.%d" % (surum[0], surum[1])


def asgari_kaynagi() -> str:
    """Sayının NEREDEN türediği — tek satır, makine-okunur."""
    if ASGARI_SEBEP:
        return ASGARI_SEBEP.replace(" ", "_")
    if not ASGARI_KANIT:
        return "TABAN_%d.%d(surum-kapili_sozdizimi_YOK)" % _SURUM_TABANI
    en = max(k[0] for k in ASGARI_KANIT)
    etiket, satir = [(k[1], k[2]) for k in ASGARI_KANIT if k[0] == en][0]
    return "%s@satir%d" % (etiket.replace(" ", "_"), satir)


def ortam_satiri() -> str:
    """Koşum ortamının TEK SATIRLIK, makine-okunur raporu."""
    uyum = "EVET" if ortam_uyumlu() else "HAYIR"
    return "ORTAM yorumlayici=%s surum=%s ASGARI=%s ASGARI_KAYNAK=%s UYUM=%s" % (
        sys.executable or "-", surum_dizgesi(), asgari_dizgesi(), asgari_kaynagi(), uyum)


def ortam_uyumlu() -> bool:
    # 🔴 FAIL-CLOSED: türetilemediyse UYUMLU SAYILMAZ.
    if ASGARI_SURUM is None:
        return False
    return sys.version_info[:2] >= ASGARI_SURUM


def crontab_yorumlayicilari(betik=None, crontab_metni=None):
    """crontab'ta BU betiği çağıran satırların YORUMLAYICILARI.

    🔴 İKİZ TANIM YOK: yorumlayıcı adı buraya ELLE yazılmaz, kendi kaynağından
    (`crontab -l`) okunur. Crontab yarın `/opt/homebrew/bin/python3`e çevrilse
    kabul kolu kendiliğinden ONU ölçer.

    Döner: (yorumlayicilar, sebep). Liste BOŞ ve sebep dolu ise ÖLÇÜLEMEDİ.
    """
    betik = str(betik or BU_BETIK)
    hedef_ad = os.path.basename(betik)
    if crontab_metni is None:
        try:
            r = subprocess.run(["crontab", "-l"], capture_output=True, text=True, timeout=20)
        except FileNotFoundError:
            return [], "crontab PATH'ta yok"
        except subprocess.TimeoutExpired:
            return [], "crontab timeout 20s"
        except Exception as e:
            return [], "%s: %s" % (type(e).__name__, str(e)[:100])
        if r.returncode != 0:
            return [], "crontab -l rc=%d" % r.returncode
        crontab_metni = r.stdout or ""

    bulunan = []
    for satir in crontab_metni.splitlines():
        s = satir.strip()
        if not s or s.startswith("#"):
            continue
        if hedef_ad not in s:
            continue
        parcalar = s.split()
        for i, p in enumerate(parcalar):
            if p.endswith(hedef_ad) and i > 0:
                aday = parcalar[i - 1]
                if "python" in os.path.basename(aday):
                    bulunan.append(aday)
                break
    if not bulunan:
        return [], "crontab'ta %s satiri YOK" % hedef_ad
    # benzersiz + sıralı
    return sorted(set(bulunan)), ""


def capraz_ortam_olc(betik=None, crontab_metni=None):
    """② VARSAYIM ÖLÇÜMÜ: crontab'ın NAMED yorumlayıcısı bu aracı FİİLEN
    çalıştırabiliyor mu. Sadece sürüm KIYASLAMAZ — aracı gerçekten koşturur,
    çünkü bugünkü arıza bir SÜRÜM numarası değil, bir ÇALIŞTIRMA hatasıydı.

    Döner: (hukum, satirlar). hukum ∈ {GECTI, DUSTU, OLCULEMEDI}
    """
    betik = str(betik or BU_BETIK)
    yorumlayicilar, sebep = crontab_yorumlayicilari(betik, crontab_metni)
    if not yorumlayicilar:
        return "OLCULEMEDI", ["CAPRAZ_ORTAM=OLCULEMEDI sebep=%s" % (sebep or "-")]

    satirlar = []
    dusen = 0
    for py in yorumlayicilar:
        if not os.path.exists(py):
            satirlar.append("CAPRAZ_ORTAM yorumlayici=%s SONUC=YOK (diskte bulunamadi)" % py)
            dusen += 1
            continue
        try:
            r = subprocess.run([py, betik, "--ortam-testi"],
                               capture_output=True, text=True, timeout=60)
            rc = r.returncode
            son = (r.stdout or "").strip().splitlines()
            son = son[-1] if son else ((r.stderr or "").strip().splitlines() or ["-"])[-1]
        except Exception as e:
            rc, son = 125, "%s: %s" % (type(e).__name__, str(e)[:120])
        satirlar.append("CAPRAZ_ORTAM yorumlayici=%s rc=%d SONUC=%s | %s" % (
            py, rc, "GECTI" if rc == 0 else "DUSTU", son[:160]))
        if rc != 0:
            dusen += 1
    satirlar.append("CAPRAZ_ORTAM_OZET adet=%d dusen=%d" % (len(yorumlayicilar), dusen))
    return ("GECTI" if dusen == 0 else "DUSTU"), satirlar


def oku_yol(p: Path) -> str | None:
    """Salt okuma; yoksa/okunamazsa None döner (fail-loud kanalı)."""
    try:
        if not p.exists():
            return None
        return p.read_text(encoding="utf-8")
    except Exception:
        return None


_BOLUCU_ONBELLEK: list = []


def _kanonik_bolucu():
    """K382 kanonik bolucu + acik durum kumesi (`tools/parti-borc-kapisi.py`).

    Doner: (hucrelere_bol, ACIK_DURUMLAR) — cozulemezse (None, None).
    IKINCI bir bolucu/kume burada TANIMLANMAZ ([[ikiz-tanim-sessiz-ayrisma]]).
    """
    if _BOLUCU_ONBELLEK:
        return _BOLUCU_ONBELLEK[0]
    try:
        yol = REPO / "tools" / "parti-borc-kapisi.py"
        spec = importlib.util.spec_from_file_location("pruvo_t4_bolucu_sabah", yol)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _BOLUCU_ONBELLEK.append((mod.hucrelere_bol, mod.ACIK_DURUMLAR))
    except Exception:                                              # noqa: BLE001
        _BOLUCU_ONBELLEK.append((None, None))
    return _BOLUCU_ONBELLEK[0]


def acik_kalemleri_topla(kalemler_txt: str) -> tuple[list[dict], int]:
    """Markdown tablo satırlarını parse eder; durum ∈ ACIK_DURUMLAR (tek parser
    kümesi: ACIK/UCUSTA/OKAN-KAPISI/🔧) olanları döner.
    Tablo formatı: '| id | tarih | kimden→kime | iş | durum | kapanış kanıtı |'.
    Hücre konumları sabit (F0..F5); `\\|` kaçışı kanonik bölücüde çözülür.
    Boş dönerse (>=0) çağıran "ölçülemedi" dememeli; None ise zaten okunamadı demektir.
    """
    out: list[dict] = []
    if kalemler_txt is None:
        return out, 0
    # 🔴 K382 — KANONIK BOLUCU. Eski hal `" | "` (bosluk-pipe-bosluk) ile
    # boluyordu; bu, `\|` kacisini KAZARA tolere ediyordu ama iki ayri kor
    # noktasi vardi: (a) hucre icinde bosluklu ` | ` gecen her satiri kaydirir,
    # (b) `K\d+` kimlik kalibi `K339-EK` gibi ek-tasiyan kimligi HIC gormezdi
    # (canli defterde 1 satir OLCULDU: K339-EK aylardir sabah teslimine
    # girmiyordu). Bolucu tek kaynaktan alinir; ikinci yuklem KURULMAZ.
    bol, acik_durumlar = _kanonik_bolucu()
    for line in kalemler_txt.splitlines():
        if not line.lstrip().startswith("|"):
            continue
        if bol is not None:
            jetonlar = bol(line.rstrip())
            parts = [p for p in jetonlar[1:-1]] if len(jetonlar) >= 2 else []
        else:
            # 🔴 FAIL-LOUD: bolucu cozulemezse ham split'e DUSULMEZ **ve** bos
            # liste DONULMEZ. Bos liste donmek olumcul olurdu: cagiran taraf
            # "dosya okunabildi ama kalem yok" halini `ACIK KALEM=YOK (defter
            # bos, hepsi KAPANDI)` diye basar — yani OLCULEMEDI bir hal
            # YANLIS-YESIL olarak raporlanirdi.
            raise RuntimeError(
                "K382 BOLUCU OLCULEMEDI — acik-kalemler.md ayristirilamaz "
                "(tools/parti-borc-kapisi.py yuklenemedi)")
        # 🔴 5 Kas 2026 — KONUM SOZLESMESI = TEK PARSER (`parti-borc-kapisi.py::
        # acik_kalem_listesi`): durum = F4, is = F3, kanit = F5. Eski "son 2
        # hucre = durum/kanit" kurali 7 hucreli satirda (K442: `kabul:` ayri
        # hucre) durumu `kabul:` hucresinden okuyup kalemi DUSURUYORDU.
        # Kimlik kalibi (`^K\d+...`) FILTRE DEGIL: `D1-YOGUNLUK-04KAS` gibi
        # K-oneksiz kimlik de kalemdir; tek parser kimlik suzmez, baslik
        # ("durum") ve ayrac ("---") durum kumesine girmedigi icin elenir.
        # Olcum: canli defterde blok 5 kalemin 1'ini gosteriyordu.
        parts = [p.strip() for p in parts]
        if len(parts) < 5:
            continue
        kid = parts[0]
        durum = parts[4]
        if not kid or durum not in acik_durumlar:
            continue
        out.append({
            "id": kid,
            "tarih": parts[1],
            "kimden": parts[2],
            "is": parts[3][:200],
            "durum": durum,
            "kanit": (parts[5] if len(parts) > 5 else "")[:120],
        })
    return out, len(out)


# ============================================================================
# 🔴 28 AĞU 2026 — K333 (`KraL-K333-SabahPATH-28Agu`): `gh` ARTIK PATH'E SORULMUYOR
# ----------------------------------------------------------------------------
# ESKİ HÂL: `subprocess.run(["gh", ...])`. Bu çağrı `gh`'ı ÇAĞIRAN KABUĞUN PATH'inde
# arar. Etkileşimli kabukta PATH `/opt/homebrew/bin` içerir ve araç YEŞİL koşar;
# cron'un PATH'i `/usr/bin:/bin:/usr/sbin:/sbin`tir ve `gh` ORADA YOK. Yani araç,
# GERÇEK koşumunda (cron) ölçemediği bir alanı, TEST koşumunda (kabuk) ölçüyordu.
# Aynı ortam-farkı ailesi 27 Ağu'da `X | Y` TypeError'ıyla düşmüştü — o gün de kabuk
# yeşildi. **Etkileşimli kabukta yeşil görmek bu araç için KANIT DEĞİLDİR.**
#
# ÖLÇÜLDÜ (28 Ağu, cron ortamı taklidiyle): çıplak `gh` → FileNotFoundError ·
# `/opt/homebrew/bin/gh --version` → rc=0 (2.96.0) · aynı yolla `gh run list`,
# `GH_TOKEN` OLMADAN → rc=0 ve veri döndü. Yani kimlik ekseni temizdi; kırılan
# YALNIZ PATH ekseniydi. Bu yüzden çare de yalnız PATH ekseninde: aday tam yollar.
#
# 🔴 ENJEKSİYON AYRIMI ([[mutant-canli-govdede-yasamaz]]): `_KRAL_SABAH_GH_YOL`
# bir **YOL** enjeksiyonudur — aracın NEREYE baktığını değiştirir, NE HÜKMETTİĞİNİ
# DEĞİL. Karar dalı açan bir env (`if _mutant_aktif(): return ...`) bu gövdede YOKTUR.
# Yol enjeksiyonunun şartı yerine getirilir: **kullanılan yol çıktıda basılır**
# (`GH_YOL=`), böylece yönlendirilmiş koşum gerçek koşum sanılamaz.
# ============================================================================

# Aday tam yollar — PATH'ten ÖNCE denenir; sıra "en olası" düzenindedir.
GH_ADAY_YOLLARI = (
    "/opt/homebrew/bin/gh",   # Apple Silicon Homebrew (bu makine)
    "/usr/local/bin/gh",      # Intel Homebrew / elle kurulum
    "/opt/local/bin/gh",      # MacPorts
    "/usr/bin/gh",            # sistem paketi
)

# PATH'e güvenmek zorunda kalırsak önce onu TAZELE: cron'un daralttığı PATH'e
# bilinen bin dizinlerini ekle. (Aday listesi zaten kapsıyor; bu son çare.)
_PATH_EKLERI = ("/opt/homebrew/bin", "/usr/local/bin", "/opt/local/bin")


def gh_yolu() -> tuple[str | None, str]:
    """`gh`'ı ORTAMDAN BAĞIMSIZ çözer.

    Döner: (yol|None, kaynak_etiketi). `kaynak` çıktıda basılır — hangi ikilinin
    koştuğu (ya da neden koşmadığı) her zaman GÖRÜNÜR olsun diye.
    """
    ov = os.environ.get("_KRAL_SABAH_GH_YOL")
    if ov is not None:
        # YOL enjeksiyonu: yalnız NEREYE bakıldığını değiştirir. Var olmayan bir
        # yol verilirse hüküm `OLCULEMEDI` olur — bu bir bypass DEĞİL, ölçüm kolunun
        # kendisidir (mutant fikstürü bunu kullanır).
        uygun = os.path.isfile(ov) and os.access(ov, os.X_OK)
        return (ov if uygun else None), "OVERRIDE:%s%s" % (ov, "" if uygun else "(YOK)")
    for aday in GH_ADAY_YOLLARI:
        if os.path.isfile(aday) and os.access(aday, os.X_OK):
            return aday, "ADAY"
    import shutil
    yol = shutil.which("gh")
    if yol:
        return yol, "PATH"
    tazelenmis = os.pathsep.join(list(_PATH_EKLERI) + [os.environ.get("PATH", "")])
    yol = shutil.which("gh", path=tazelenmis)
    if yol:
        return yol, "PATH_TAZELENMIS"
    return None, "BULUNAMADI(aday=%d)" % len(GH_ADAY_YOLLARI)


def _repo_slug() -> str | None:
    """`owner/repo` — TEK KAYNAK `tools/gh_repo.py`; o okunamazsa git remote'tan
    TÜRETİLİR. Hiçbir kolda ELLE YAZILMAZ; çözülemezse `None` döner (`""` DEĞİL)."""
    try:
        if str(REPO / "tools") not in sys.path:
            sys.path.insert(0, str(REPO / "tools"))
        import gh_repo  # type: ignore
        return gh_repo.slug()
    except Exception:
        pass
    try:
        r = subprocess.run(["git", "-C", str(REPO), "remote", "get-url", "origin"],
                           capture_output=True, text=True, timeout=15)
        if r.returncode != 0:
            return None
        url = r.stdout.strip()
        if url.endswith(".git"):
            url = url[:-4]
        if url.startswith("git@") and ":" in url:
            url = url.split(":", 1)[1]
        elif "://" in url:
            url = url.split("://", 1)[1]
            url = url.split("/", 1)[1] if "/" in url else url
        parcalar = [p for p in url.split("/") if p]
        return "/".join(parcalar[-2:]) if len(parcalar) >= 2 else None
    except Exception:
        return None


KIRMIZI_KUME = ("failure", "cancelled", "timed_out")
YESIL_KUME = ("success", "neutral", "skipped")
# Seviyeyi belirleyen HÜKÜM kümesi: `cancelled` hüküm DEĞİLDİR (K339 — concurrency
# iptali koşumu öldürür, sonucu söylemez); ardıl aranırken atlanır.
HUKUM_KUME = ("success", "failure", "timed_out")


def _run_zamani(run):
    try:
        return dt.datetime.fromisoformat((run.get("createdAt") or "").replace("Z", "+00:00"))
    except Exception:
        return None


ANA_DAL = "main"


def ata_mi_git(ata_sha, torun_sha):
    """`ata_sha` commit'i `torun_sha`'nın ATASI mı? True/False; ölçülemezse None.

    gh `run list` verisi commit ata ilişkisini TAŞIMAZ (K435) → yerel git sorulur.
    rc 0 = ata · rc 1 = ata DEĞİL · başka her şey (sha yerelde yok, git yok, zaman
    aşımı) None: çağıran None'ı "ata" saymaz, kırmızı CANLI görünür kalır.
    """
    try:
        r = subprocess.run(["git", "-C", str(REPO), "merge-base", "--is-ancestor",
                            ata_sha, torun_sha],
                           capture_output=True, text=True, timeout=15)
    except Exception:
        return None
    if r.returncode == 0:
        return True
    if r.returncode == 1:
        return False
    return None


_ICERIK_ONBELLEK = {}


def icerik_main_de_mi_git(run_sha, main_sha):
    """`run_sha` commit'inin KENDİ değişiklikleri `main_sha`'da BİREBİR var mı? (K435, 12 Eki)

    `ata_mi_git` yalnız MERGE (ata) yolunu görür. Dal main'e SQUASH / PARÇA PARÇA /
    cherry-pick ile girince (12 Eki: `kral/k80-zaman-12eki` @`f67920c6` → main "parça 1/4..4/4")
    kırmızının SHA'sı main atası DEĞİLDİR → kırmızı gün sonuna dek `CANLI` kalır (K435'in
    "commit-tree merge boşluğu"). Burada ATA yerine İÇERİK sorulur: dalın merge-base'e göre
    değiştirdiği HER dosya `main_sha`'da dal ucuyla BİREBİR aynı mı? (`git diff --name-only`
    iki çağrı, pathspec listesi YOK → dosya sayısından bağımsız.)

    True  = dalın tüm kendi değişiklikleri `main_sha`'da var (kod main'e girdi).
    False = en az bir dosya farklı (kısmi iniş / sonradan değişmiş / hiç girmemiş).
    None  = ölçülemedi (sha yerelde yok · git yok · zaman aşımı) — çağıran None'ı
            "içerik var" saymaz, kırmızı CANLI görünür kalır.
    Bilerek DAR: DEVAM.md gibi defter dosyası için istisna YOK — dal onu değiştirdiyse ve main
    sonra değiştirdiyse False döner (CANLI kalır; görünür yön). Sonuç (REPO, sha, sha) başına
    önbelleklenir: ardıl taraması her kırmızı × her main koşumu için çağırır.
    """
    anahtar = (str(REPO), run_sha, main_sha)
    if anahtar in _ICERIK_ONBELLEK:
        return _ICERIK_ONBELLEK[anahtar]

    def _git(*arg):
        return subprocess.run(["git", "-C", str(REPO)] + list(arg),
                              capture_output=True, text=True, timeout=30)
    try:
        mb = _git("merge-base", run_sha, main_sha)
        if mb.returncode != 0 or not mb.stdout.strip():
            sonuc = None
        else:
            kendi = _git("diff", "--name-only", "--no-renames", "-z", mb.stdout.strip(), run_sha)
            fark = _git("diff", "--name-only", "--no-renames", "-z", run_sha, main_sha)
            if kendi.returncode != 0 or fark.returncode != 0:
                sonuc = None
            else:
                kendi_k = {x for x in kendi.stdout.split("\0") if x}
                fark_k = {x for x in fark.stdout.split("\0") if x}
                sonuc = not (kendi_k & fark_k)
    except Exception:
        sonuc = None
    _ICERIK_ONBELLEK[anahtar] = sonuc
    return sonuc


def _ana_dalda_ardil(run, d, ata_mi, icerik_mi=None):
    """DAL kırmızısı `run`ın, ana daldaki `d` koşumu ardılı sayılabilir mi? (K435)

    Dal main'e MERGE edilip silinince o dalda ardıl hiç doğmaz; kırmızıyı kapatan
    şey main'deki aynı iş akışının koşumudur. Yalnız kırmızının commit'i `d`'nin
    commit'inin ATASIYSA (kod `d`'ye girdi) sayılır; `ata_mi` yoksa / ölçemezse /
    False dönerse SAYILMAZ (kırmızı CANLI kalır — görünür yön).

    K435 (12 Eki): ATA değilse `icerik_mi(run_sha, d_sha)` da sorulur — dal SQUASH / parça /
    cherry-pick ile girdiyse kırmızının SHA'sı ata olmaz ama İÇERİĞİ `d`'de BİREBİR durur.
    `icerik_mi` verilmezse davranış BİREBİR eski.
    """
    if (ata_mi is None and icerik_mi is None) or d.get("headBranch") != ANA_DAL:
        return False
    a, b = run.get("headSha"), d.get("headSha")
    if not a or not b:
        return False
    if ata_mi is not None and ata_mi(a, b) is True:
        return True
    return icerik_mi is not None and icerik_mi(a, b) is True


def ardil_hukum(data, run, ata_mi=None, suruyor=False, icerik_mi=None):
    """`run` ile AYNI iş akışı + dalda, ondan SONRA açılmış EN YENİ hükümlü koşum.

    Yoksa None. Bir kırmızının kapanıp kapanmadığı kırmızının kendisinden değil,
    iş akışının SEVİYESİNDEN okunur (K326 ekseni: "ardılı olmayan kırmızı").

    K435 (8 Eki 2026): `run` ana dal DEĞİLSE ve `ata_mi` verilmişse, kırmızının
    commit'ini ATA olarak taşıyan ana dal koşumları da (aynı iş akışı) ardıl adayıdır.

    K435 (11 Eki 2026, KraL-Tamirci-11Eki): `suruyor=True` TERSİNİ sorar — aynı aday
    kümesinde (aynı iş akışı/dal/zaman kuralı) HENÜZ hükümsüz (koşuyor/sırada) EN YENİ
    koşum. Neden: spec 03:3xZ'de üretilirken main'in ardıl SERIT B koşumları sürüyordu;
    `cancelled` kırmızı "CANLI: ardıl hüküm YOK" bastı ve Tamirci onu tamir edilecek iş
    sandı (9 Eki · 10 Eki · 11 Eki: 3 gün, 3/3 sahte). Sayı DEĞİŞMEZ (görünür yön),
    yalnız satır "ardıl SÜRÜYOR, hükmü bekle" der. Varsayılan (False) davranış BİREBİR eski.

    K435 (12 Eki 2026, KraL-Tamirci-12Eki): `icerik_mi` verilirse SHA'sı main atası OLMAYAN
    ama İÇERİĞİ main koşumunda BİREBİR duran dal kırmızısı da (squash / parça / cherry-pick
    inişi) o main koşumunu ardıl sayar — bkz. `icerik_main_de_mi_git`.
    """
    t0 = _run_zamani(run)
    if t0 is None:
        return None
    en_yeni, en_yeni_t = None, None
    for d in data:
        if d.get("name") != run.get("name"):
            continue
        t = _run_zamani(d)
        if t is None or t <= t0:
            continue
        if (d.get("headBranch") != run.get("headBranch")
                and not _ana_dalda_ardil(run, d, ata_mi, icerik_mi)):
            continue
        tamam = (d.get("status") or "").lower() == "completed"
        if tamam == suruyor:
            continue
        if not suruyor and (d.get("conclusion") or "").lower() not in HUKUM_KUME:
            continue
        if en_yeni_t is None or t > en_yeni_t:
            en_yeni, en_yeni_t = d, t
    return en_yeni


def kirmizi_siniflandir(data, bugun, ata_mi=None, icerik_mi=None):
    """Bugünün koşumlarını kovalara ayırır (saf fonksiyon — gh/ağ YOK, testlenir).

    `ata_mi(ata_sha, torun_sha)` (isteğe bağlı, K435): dal kırmızısı main'e katılıp
    dal silinince ardıl main'de aranır — bkz. `ardil_hukum`. Verilmezse davranış
    18 Eyl sözleşmesiyle BİREBİR aynıdır (yalnız aynı iş akışı + aynı dal).

    Döner: (kirmizi_satirlari, hukumsuz_satirlari, canli_n, ardili_yesil_n)

    🔴 K356 (31 Ağu 2026) — ÜÇÜNCÜ KOVA: "HÜKMÜ HENÜZ OLMAYAN KOŞUM".
    Eski döngü İKİ kova tanıyordu: kırmızı küme ve "geri kalan". Sürmekte
    olan koşumun `conclusion`u null'dur → ikinci kovaya düşer → SESSİZCE
    YEŞİL sayılırdı ([[iki-kovali-siniflama-ucuncu-sinifi-yutar]],
    [[yeni-hal-cozucunun-varsayilan-kovasina-duser]]).
    ÖLÇÜLDÜ (31 Ağu, iddia değil): `Nöbet şeridi (SERIT B)` koşumu
    02:24:45Z başladı, **03:30:16Z `failure` kapandı**; spec 03:20:02Z
    üretildi → o an `status=in_progress, conclusion=null`, atlandı ve
    başlık "HÜKÜM=OK · ADET=0 (ÖLÇÜLDÜ)" bastı. AYNI KOD 09:5xZ'de tek
    satır değiştirilmeden `KIRMIZI=1` verdi. Tarihsel tarama (300 koşum,
    28–31 Ağu): 4 günün 2'sinde kesim anında hükümsüz bir koşum vardı ve
    İKİSİ DE sonradan `failure` kapandı; 1 gün TAM SAHTE YEŞİL doğdu.
    "Yeşil yok" bir KIRMIZI değildir, HÜKMÜN YOKLUĞUDUR (K339 sınıfı) →
    kırmızı yoksa ve hükümsüz varsa alan `OLCULEMEDI`dir, `0` DEĞİL.

    🔴 18 Eyl 2026 (KraL-Tamirci-18Eyl) — KIRMIZININ SEVİYESİ. Spec 03:20Z'de
    `ADET=8` bastı; satırda SHA/run yoktu, Tamirci her kırmızıyı elle SHA'ya
    eşlemek zorunda kaldı. Ölçüldü: o anda 3 Build&deploy satırı ZATEN kapalıydı
    (ardılı `45616be8` success 02:09Z), 5 SERIT B satırı canlıydı (en yeni hüküm
    `45616be8` failure; ardıl `84a60965` 04:33Z'de success kapattı). "8 kırmızı"
    ile "3 kapalı + 5 canlı" aynı sayıya çöküyordu. Artık her kırmızı ardılının
    hükmüyle basılır:
    ardılı `success` → KAPANDI; ardıl yok / ardıl kırmızı → CANLI. `ADET`
    anlamı DEĞİŞMEDİ (k333 bataryası onu yer gerçeğiyle kıyaslar).
    """
    kirmizi, hukumsuz = [], []
    canli_n = kapanan_n = 0
    for run in data:
        t = _run_zamani(run)
        if t is None or t.date() != bugun:
            continue
        durum = (run.get("status") or "").lower()
        conc = (run.get("conclusion") or "").lower()
        ad = run.get("name", "?")
        dal = run.get("headBranch", "?")
        if durum != "completed":
            hukumsuz.append("- [{}] {} · dal={} (HÜKÜM YOK: koşum sürüyor)".format(
                durum or "durum-yok", ad, dal))
        elif conc in KIRMIZI_KUME:
            sha = (run.get("headSha") or "?")[:8]
            rid = run.get("databaseId", "?")
            ardil = ardil_hukum(data, run, ata_mi, icerik_mi=icerik_mi)
            if ardil is not None and (ardil.get("conclusion") or "").lower() == "success":
                kapanan_n += 1
                if ardil.get("headBranch") != run.get("headBranch"):
                    # ata mı, yoksa yalnız İÇERİK mi (squash/parça/cherry-pick)? Etiket ayırır:
                    ata = (ata_mi is not None
                           and ata_mi(run.get("headSha"), ardil.get("headSha")) is True)
                    seviye = "KAPANDI: {}, main ardılı `{}` success (run {})".format(
                        "dal main'e katıldı" if ata else
                        "dal İÇERİĞİ main'e girdi (SHA ata değil: squash/parça/cherry-pick)",
                        (ardil.get("headSha") or "?")[:8], ardil.get("databaseId", "?"))
                else:
                    seviye = "KAPANDI: ardılı `{}` success (run {})".format(
                        (ardil.get("headSha") or "?")[:8], ardil.get("databaseId", "?"))
            else:
                canli_n += 1
                seviye = ("CANLI: ardıl hüküm YOK" if ardil is None else
                          "CANLI: ardılı `{}` {} (run {})".format(
                              (ardil.get("headSha") or "?")[:8],
                              (ardil.get("conclusion") or "").lower(),
                              ardil.get("databaseId", "?")))
                # K435 (11 Eki): hükümlü ardıl YOK ama aday kümede KOŞAN ardıl VAR -> sayı
                # aynı (CANLI), satır "hükmü bekle" der. Yalnız `ardil is None` kolunda:
                # hükümlü failure ardıl varken satır DEĞİŞMEZ (görünür yön korunur).
                bekleyen = (ardil_hukum(data, run, ata_mi, suruyor=True, icerik_mi=icerik_mi)
                            if ardil is None else None)
                if bekleyen is not None:
                    seviye += (" · ARDIL SÜRÜYOR: run {} {} @`{}` — hükmü bekle, "
                               "ŞİMDİ TAMİR ETME".format(
                                   bekleyen.get("databaseId", "?"),
                                   (bekleyen.get("status") or "?").lower(),
                                   (bekleyen.get("headSha") or "?")[:8]))
            kirmizi.append("- [{}] {} · dal={} · sha=`{}` · run {} → {}".format(
                conc, ad, dal, sha, rid, seviye))
        elif conc not in YESIL_KUME:
            # Bilinmeyen sonuç (action_required/stale/yeni bir hâl) da varsayılan
            # yeşil kovasına DÜŞMEZ; adıyla hükümsüz sayılır.
            hukumsuz.append("- [{}] {} · dal={} (BİLİNMEYEN SONUÇ)".format(
                conc or "sonuc-yok", ad, dal))
    return kirmizi, hukumsuz, canli_n, kapanan_n


def canli_akislar_git(dal=None):
    """`origin/<dal>` (yoksa `<dal>`) ağacındaki iş akışı dosyalarını okur.

    Döner: {iş_akışı_adı: dosya_yolu} ya da ÖLÇÜLEMEDİYSE `None` (git yok / ref yok /
    dosya okunamadı). `name:` taşımayan dosyanın adı GitHub'da dosya yoludur.
    🔴 `None` ≠ boş küme: tüketici `None`da ÖLÜ hükmü VEREMEZ (fail-closed görünürlük —
    ölçemediysek kırmızı DEVREDEN kalır, sessizce düşmez).
    """
    dal = dal or ANA_DAL
    for ref in ("origin/" + dal, dal):
        try:
            r = subprocess.run(["git", "ls-tree", "--name-only", ref, ".github/workflows/"],
                               capture_output=True, text=True, timeout=20, cwd=str(REPO))
        except Exception:
            return None
        if r.returncode != 0:
            continue
        yollar = [y for y in r.stdout.splitlines() if y.endswith((".yml", ".yaml"))]
        if not yollar:
            return None
        akislar = {}
        for yol in yollar:
            try:
                g = subprocess.run(["git", "show", "%s:%s" % (ref, yol)],
                                   capture_output=True, text=True, timeout=20, cwd=str(REPO))
            except Exception:
                return None
            if g.returncode != 0:
                return None
            ad = None
            for satir in g.stdout.splitlines():
                m = re.match(r"^name:\s*(.+?)\s*$", satir)
                if m:
                    ad = m.group(1).strip().strip("'\"")
                    break
            akislar[ad or yol] = yol
        return akislar
    return None


def devreden_canlilar(data, bugun, dal="main", canli_adlar=None, olu=None):
    """`dal` üzerinde iş akışı başına EN YENİ hükümlü koşum kırmızıysa ve o koşum
    BUGÜNDEN ÖNCE açıldıysa satırını döner (saf fonksiyon — gh/ağ YOK, testlenir).

    🔴 22 Ara 2026 (DEVREDEN-FANTOM-26EKI) — ÖLÜ İŞ AKIŞI ≠ CANLI KIRMIZI. `canli_adlar`
    (main'de DOSYASI olan iş akışı adları kümesi) verilirse, adı o kümede OLMAYAN iş
    akışının kırmızısı DEVREDEN SAYILMAZ: dosyası silinmiş iş akışı bir daha koşmaz,
    ardıl success HİÇ gelmez, kalem hiç kapanmaz. ÖLÇÜLDÜ 26 Eki: `Reklam OCI kosucu`
    `27e44cd3f`'te silindi, son koşumu failure → spec günlerce `DEVREDEN_CANLI=1` bastı.
    Ölü satır SESSİZCE düşmez: `olu` listesi verilirse ORAYA yazılır (ayrı blokta basılır).
    `canli_adlar is None` (ölçülemedi / verilmedi) → davranış 19 Eyl sözleşmesiyle AYNI.

    🔴 19 Eyl 2026 (KraL-Tamirci-19Eyl) — TARİH FİLTRESİ CANLI KIRMIZIYI YUTAR.
    `kirmizi_siniflandir()` tarihi `bugun` olmayan her koşumu İLK satırda atar.
    ÖLÇÜLDÜ: main `3d73bc45`'te SERIT B üç koşum üst üste `failure` (18 Eyl
    15:17Z push · 19:13Z · 22:50Z schedule; 19 Eyl 05:08Z koşumu `cancelled` =
    hüküm DEĞİL); spec 19 Eyl 03:20Z'de "Bugün kırmızı CI yok · ADET=0" bastı
    ve Tamirci'ye tamir edilecek tek kalemi GÖSTERMEDİ. Bu eksen ADET'e GİRMEZ
    (k333 sözleşmesi: ADET = bugünün kırmızı koşumları); ayrı satırla basılır.
    Bugün açılmış en-yeni kırmızı zaten ana eksende CANLI görünür → burada ATLANIR.
    """
    son = {}
    for run in data:
        if run.get("headBranch") != dal:
            continue
        if (run.get("status") or "").lower() != "completed":
            continue
        if (run.get("conclusion") or "").lower() not in HUKUM_KUME:
            continue
        t = _run_zamani(run)
        if t is None:
            continue
        ad = run.get("name", "?")
        if ad not in son or t > son[ad][0]:
            son[ad] = (t, run)
    satirlar = []
    for ad, (t, run) in sorted(son.items()):
        conc = (run.get("conclusion") or "").lower()
        if conc not in KIRMIZI_KUME or t.date() >= bugun:
            continue
        if canli_adlar is not None and ad not in canli_adlar:
            if olu is not None:
                olu.append("- [{}] {} · dal={} · sha=`{}` · run {} · {} → ÖLÜ İŞ AKIŞI: "
                           "main'de dosyası YOK (silinmiş/yeniden adlandırılmış); bir daha "
                           "koşmaz, DEVREDEN SAYILMAZ".format(
                               conc, ad, dal, (run.get("headSha") or "?")[:8],
                               run.get("databaseId", "?"), t.strftime("%Y-%m-%d %H:%MZ")))
            continue
        satirlar.append("- [{}] {} · dal={} · sha=`{}` · run {} · {} → DEVREDEN CANLI: "
                        "iş akışının EN YENİ hükmü bu (ardıl success YOK)".format(
                            conc, ad, dal, (run.get("headSha") or "?")[:8],
                            run.get("databaseId", "?"), t.strftime("%Y-%m-%d %H:%MZ")))
    return satirlar


# Pencere tamamlama tavanı: 300 koşumluk pencerede main koşumu HİÇ görünmeyen canlı iş
# akışı başına 1 `gh` çağrısı; tavanı aşan iş akışı TARANMAZ ve blokta ADIYLA yazılır.
PENCERE_TAMAMLAMA_TAVANI = 6


def pencere_disi_akislar(data, canli_akislar, dal="main"):
    """Pencerede `dal` üzerinde HİÇ hükümlü koşumu görünmeyen canlı iş akışları (saf).

    🔴 22 Ara 2026 (DEVREDEN-FANTOM-26EKI ikinci kol) — DEVREDEN taraması 300 koşumluk
    pencereye bağlıydı: seyrek koşan iş akışının son kırmızısı pencereden çıkınca kalem
    SESSİZCE kayboluyordu (ölçüldü 26 Eki: 06:20 spec'inde VAR, 07:5x'te YOK).
    Döner: [(ad, dosya_yolu)] — ada göre sıralı.
    """
    gorulen = set()
    for run in data:
        if run.get("headBranch") != dal:
            continue
        if (run.get("status") or "").lower() != "completed":
            continue
        if (run.get("conclusion") or "").lower() not in HUKUM_KUME:
            continue
        gorulen.add(run.get("name", "?"))
    return sorted((ad, yol) for ad, yol in (canli_akislar or {}).items() if ad not in gorulen)


def _pencere_tamamla(data, canli_akislar, dal="main"):
    """Pencere dışı canlı iş akışlarının son koşumlarını `gh` ile çekip veriye EKLER.

    Döner: (genişletilmiş_veri, taranamayan_adlar). `gh` yoksa / çağrı düşerse o iş akışı
    `taranamayan`a yazılır (ÖLÇÜLEMEDİ görünür kalır, yeşil sayılmaz).
    """
    eksik = pencere_disi_akislar(data, canli_akislar, dal)
    if not eksik:
        return data, []
    yol, _kaynak = gh_yolu()
    ek, taranamayan = [], []
    slug = _repo_slug() if yol else None
    for i, (ad, dosya) in enumerate(eksik):
        if yol is None or i >= PENCERE_TAMAMLAMA_TAVANI:
            taranamayan.append(ad)
            continue
        argv = [yol, "run", "list", "--workflow", os.path.basename(dosya), "--branch", dal,
                "--limit", "5",
                "--json", "conclusion,name,createdAt,headBranch,status,headSha,databaseId"]
        if slug:
            argv += ["-R", slug]
        try:
            r = subprocess.run(argv, capture_output=True, text=True, timeout=20, cwd=str(REPO))
            if r.returncode != 0:
                taranamayan.append(ad)
                continue
            import json
            ek.extend(json.loads(r.stdout or "[]"))
        except Exception:
            taranamayan.append(ad)
    return list(data) + ek, taranamayan


def _devreden_blogu(data, bugun):
    canli_akislar = canli_akislar_git()
    taranamayan = []
    if canli_akislar is not None:
        data, taranamayan = _pencere_tamamla(data, canli_akislar)
    olu = []
    satirlar = devreden_canlilar(
        data, bugun,
        canli_adlar=(set(canli_akislar) if canli_akislar is not None else None), olu=olu)
    blok = ""
    if satirlar:
        blok += ("\n\n> 🔴 **DEVREDEN_CANLI={}** — bugünden ÖNCE düşmüş, iş akışının EN YENİ "
                 "hükmü hâlâ kırmızı (main). ADET'e GİRMEZ ama TAMİR EDİLECEK kalemdir:\n"
                 .format(len(satirlar)) + "\n".join(satirlar))
    if olu:
        blok += ("\n\n> ⚪ **OLU_AKIS={}** — son hükmü kırmızı ama iş akışı dosyası main'de "
                 "YOK. Tamir edilecek kalem DEĞİLDİR (ardıl success gelmez), bilgi için:\n"
                 .format(len(olu)) + "\n".join(olu))
    if taranamayan:
        blok += ("\n\n> ⚠️ **DEVREDEN_TARANAMADI={}** — pencerede main koşumu görünmeyen canlı "
                 "iş akışı, son hükmü ÖLÇÜLEMEDİ (yeşil SAYILMAZ): {}"
                 .format(len(taranamayan), " · ".join(taranamayan)))
    return blok


# Sabah spec'i yerel 06:20'de (03:20Z) üretilir; yerel gün UTC gününden bu kadar saat ÖNCE
# başlar (Europe/Istanbul sabit UTC+3, yaz saati yok).
YEREL_UTC_FARK_SAAT = 3


def gece_gecisi_kirmizilari(data, bugun, ata_mi=None, icerik_mi=None):
    """DÜNKÜ UTC gününün son `YEREL_UTC_FARK_SAAT` saatinde doğan kırmızılar (saf).

    🔴 22 Ara 2026 (CI-GUN-SINIRI-27KAS) — "BUGÜNÜN KIRMIZILARI" UTC gününe bağlı; yerel
    00:00–03:00 arası (= dünkü UTC 21:00–24:00) doğan kırmızı BUGÜNÜN spec'inde görünmüyor,
    dünün spec'i de çoktan üretilmiş oluyordu (ölçüldü 27 Kas: run `45901590284`, 26 Kas
    21:57Z = yerel 27 Kas 00:57, hiçbir günün listesine girmedi). ADET sözleşmesi (k333:
    ADET = bugün UTC) DEĞİŞMEZ; bu eksen AYRI blokta basılır. Seviye (CANLI / KAPANDI)
    `kirmizi_siniflandir` ile AYNI kuraldan gelir; ardıl aranırken verinin TAMAMI kullanılır
    (dünkü erken koşumlar ardıl OLAMAZ — ardıl daha GEÇ açılan koşumdur — o yüzden atılır).
    Döner: (satirlar, canli_n, kapanan_n)
    """
    dun = bugun - dt.timedelta(days=1)
    esik = 24 - YEREL_UTC_FARK_SAAT
    alt = []
    for run in data:
        t = _run_zamani(run)
        if t is not None and t.date() == dun and t.hour < esik:
            continue
        alt.append(run)
    kirmizi, _hukumsuz, canli_n, kapanan_n = kirmizi_siniflandir(alt, dun, ata_mi, icerik_mi)
    # `→ CANLI` ile BAŞLAMASIN: `mekanik_adaylari()` yalnız bugünün bloğundan aday seçer.
    satirlar = [s.replace(" → ", " → GECE GEÇİŞİ · ", 1) for s in kirmizi]
    return satirlar, canli_n, kapanan_n


def _gece_gecisi_blogu(data, bugun, ata_mi=None, icerik_mi=None):
    satirlar, canli_n, kapanan_n = gece_gecisi_kirmizilari(data, bugun, ata_mi, icerik_mi)
    if not satirlar:
        return ""
    return ("\n\n> 🌙 **GECE_GECISI={}** (CANLI={} · ARDILI_YESIL={}) — dünkü UTC gününün son "
            "{} saatinde (yerel gece yarısından sonra) doğan kırmızılar. ADET'e GİRMEZ "
            "(ADET = bugün UTC); CANLI olan TAMİR EDİLECEK kalemdir:\n"
            .format(len(satirlar), canli_n, kapanan_n, YEREL_UTC_FARK_SAAT)
            + "\n".join(satirlar))


def bugunun_kirmizilari() -> tuple[str, str, int | None, str]:
    """Bugünün kırmızı CI koşumlarını ölçer.

    🔴 K333 — DÖNÜŞ ARTIK BİR HÜKÜM BİTİ TAŞIYOR. Eskiden dönüş `(metin, 0)` idi ve
    "ölçemedim" ile "bugün kırmızı yok" AYNI SAYIYA (0) çöküyordu; tüketici (spec +
    log satırı) ikisini AYIRT EDEMİYORDU. `OLCULEMEDI ≠ TEMİZ`
    ([[olculemedi-bypass-degil-menzil-daraltmasi]]) — bu yüzden ölçülemeyen hâlde
    adet artık `None`dır, `0` DEĞİL. Sıfırı kim yazarsa yazsın, ölçülmüş bir sıfırdır.

    Döner: (hukum, metin_blok, adet|None, gh_kaynak)
        hukum ∈ {OK, OLCULEMEDI}
    """
    yol, kaynak = gh_yolu()
    if yol is None:
        return ("OLCULEMEDI",
                "CI=OLCULEMEDI (gh ikilisi bulunamadı; aranan: %s · kaynak=%s)"
                % (", ".join(GH_ADAY_YOLLARI), kaynak), None, kaynak)
    # 🔴 K352 (30 Ağu 2026) — `gh` REPOYU cwd'DEN ÇÖZER, VE CRON `$HOME`'DAN KOŞAR.
    # K333 `gh` İKİLİSİNİN yerini çözmüştü; repo ekseni AÇIK kalmıştı ve sabah
    # spec'i 29+30 Ağu'da `rc=1 failed to determine base repo: … not a git
    # repository` ile KÖR doğdu. Çare İKİ ÇİVİ birden (biri düşerse öbürü tutar):
    #   ① `-R <slug>` — slug TEK KAYNAKTAN (`tools/gh_repo.py` → git remote) TÜRER,
    #      elle yazılmaz; çözülemezse `None`dır, uydurulmaz.
    #   ② `cwd=REPO`  — argv çivisi hiç kurulamasa bile çağrı repo kökünden koşar.
    # Ölçen: `tools/gh-civi-nobetcisi.py` (AST, üç kova, mutant 4/4).
    # 🔴 PENCERE (24 Eki 2026, KraL-Tamirci-24Eki ③ · BaBa tik 110): `--limit 30` günün
    # yalnız son ~4 saatini görüyordu (24 Eki UTC 88 koşum → 58'i pencere dışı) ve 04:55Z'deki
    # CANLI kırmızıyı ADET=0 diye kaçırıyordu. 300 = birkaç günün tamamı; kabul V36.
    argv = [yol, "run", "list", "--limit", "300",
            "--json", "conclusion,name,createdAt,headBranch,status,headSha,databaseId"]
    slug = _repo_slug()
    if slug:
        argv += ["-R", slug]
    try:
        r = subprocess.run(
            argv,
            capture_output=True, text=True, timeout=20, cwd=str(REPO),
        )
        if r.returncode != 0:
            return ("OLCULEMEDI",
                    "CI=OLCULEMEDI (gh run list rc={} · yol={})\n{}".format(
                        r.returncode, yol, r.stderr.strip()[:200]), None, kaynak)
        import json
        data = json.loads(r.stdout or "[]")
        bugun = dt.datetime.now(dt.timezone.utc).date()
        kirmizi, hukumsuz, canli_n, kapanan_n = kirmizi_siniflandir(
            data, bugun, ata_mi_git, icerik_main_de_mi_git)
        devreden = _devreden_blogu(data, bugun)
        devreden += _gece_gecisi_blogu(data, bugun, ata_mi_git, icerik_main_de_mi_git)
        if kirmizi:
            suruyor_n = len([x for x in kirmizi if "ARDIL SÜRÜYOR" in x])
            blok = ("> SEVİYE (iş akışı+dal başına EN YENİ hükümlü koşum; `cancelled` hüküm "
                    "DEĞİL): **CANLI={}** · ARDILI_YESIL={} · ARDIL_SURUYOR={} — ADET bugünün TÜM "
                    "kırmızı koşumlarını sayar; tamir edilecek olan yalnız CANLI olanlardır "
                    "(ARDIL_SURUYOR = CANLI'nın ardılı HÂLÂ KOŞAN kısmı: hüküm bekle, tamir etme, "
                    "kapanınca YENİDEN ölç).\n\n".format(
                        canli_n, kapanan_n, suruyor_n)
                    + "\n".join(kirmizi))
            if hukumsuz:
                blok += ("\n\n> ⚠️ AYRICA HÜKMÜ OLMAYAN {} koşum var — ADET'e GİRMEZLER, "
                         "kırmızı çıkabilirler; hüküm kapanınca YENİDEN ölç:\n".format(len(hukumsuz))
                         + "\n".join(hukumsuz))
            return "OK", blok + devreden, len(kirmizi), kaynak
        if hukumsuz:
            return ("OLCULEMEDI",
                    "CI=OLCULEMEDI (kapanmış kırmızı YOK ama {} koşumun HÜKMÜ YOK — "
                    "sürüyor/bilinmeyen sonuç; hüküm kapandıktan sonra YENİDEN ölçülmeli "
                    "· gh={})\n{}".format(len(hukumsuz), yol, "\n".join(hukumsuz))
                    + devreden,
                    None, kaynak)
        return ("OK",
                "Bugün kırmızı CI yok (ÖLÇÜLDÜ: 30 koşum tarandı, filtre: bugün + "
                "failure/cancelled/timed_out; HÜKMÜ OLMAYAN koşum da YOK · gh=%s)." % yol
                + devreden, 0, kaynak)
    except FileNotFoundError:
        return ("OLCULEMEDI", "CI=OLCULEMEDI (gh yolu koşturulamadı: %s)" % yol, None, kaynak)
    except subprocess.TimeoutExpired:
        return ("OLCULEMEDI", "CI=OLCULEMEDI (gh timeout 20s · yol=%s)" % yol, None, kaynak)
    except Exception as e:
        return ("OLCULEMEDI",
                "CI=OLCULEMEDI ({}: {} · yol={})".format(type(e).__name__, str(e)[:120], yol), None, kaynak)


def merge_kuyrugu() -> tuple[str, int, list[str]]:
    """main dışı dalları listeler; merge bekleyenleri ölçer.
    Dönüş: (metin_blok, adet, dal_listesi).

    🔴 KRA-L-TamirciTavan-10Eyl: üçüncü değer eklendi (dal_listesi). Metin ve
    adet davranışı AYNEN korunur — eski çağrı `(metin, adet)` yerine artık
    `(metin, adet, dallar)` bekler. Boş/ölçülemedi kollarında liste `[]` döner.
    """
    try:
        r = subprocess.run(
            ["git", "-C", str(REPO), "branch", "-a"],
            capture_output=True, text=True, timeout=10,
        )
        if r.returncode != 0:
            return "DAL=OLCULEMEDI (git branch rc={})".format(r.returncode), 0, []
        dallar = []
        for line in (r.stdout or "").splitlines():
            s = line.strip().lstrip("*").strip()
            if not s or s.startswith("remotes/origin/HEAD"):
                continue
            # 'main' ya da 'origin/main' YOK sayılır; çıplak '*' olmayanlar da uzak
            if s == "main" or s == "origin/main" or s.endswith("/main") or s.endswith("/HEAD"):
                continue
            # Uzaktaki origin/<x> ve yerel <x> ayrımı; origin/ prefix'i sıyır
            temiz = s.replace("remotes/origin/", "")
            dallar.append(temiz)
        # benzersiz + sıralı
        dallar = sorted(set(dallar))
        if not dallar:
            return "Main dışı dal YOK (yalnız main var).", 0, []
        satirlar = ["- " + d for d in dallar]
        # kapsam ölçmek pahalı (her dal için merge-base + diff); burada YALNIZCA dal adedi raporlanır
        satirlar.append("")
        satirlar.append("> Kapsam ölçümü (merge-base + diff --stat) HER DAL İÇİN ayrı koşulur; bu özet yalnız adı verir, boyut chip düşünce hesaplanır.")
        return "\n".join(satirlar), len(dallar), dallar
    except subprocess.TimeoutExpired:
        return "DAL=OLCULEMEDI (git branch timeout)", 0, []
    except Exception as e:
        return "DAL=OLCULEMEDI ({}: {})".format(type(e).__name__, str(e)[:120]), 0, []


def kutuda_yeni(kutu_txt: str | None) -> tuple[str, int]:
    """Son 24 saatte kutuya düşen '## YYYY-MM-DD — ...' başlıklarını sayar.
    Bugünün tarihini TÜRKİYE saatine göre alır (yerel makine)."""
    if kutu_txt is None:
        return "KUTU=OLCULEMEDI (kutu okunamadı)", 0
    bugun = dt.date.today()
    dun = bugun - dt.timedelta(days=1)
    baslik_re = re.compile(r"^## (\d{4}-\d{2}-\d{2})\s*[—-]")
    bulunan: list[str] = []
    for line in kutu_txt.splitlines():
        m = baslik_re.match(line)
        if not m:
            continue
        tarih = dt.date.fromisoformat(m.group(1))
        if tarih in (bugun, dun):
            bulunan.append(line.strip())
    if not bulunan:
        return "Son 24 saatte kutuya yeni blok DÜŞMEMİŞ ({} ve {} boş).".format(dun, bugun), 0
    satirlar = ["- " + b for b in bulunan]
    satirlar.append("")
    satirlar.append("> Tam metin kutu dosyasında; bu yalnız başlık indeksidir.")
    return "\n".join(satirlar), len(bulunan)


def devam_ozet(devam_txt: str | None) -> str:
    """DEVAM.md'nin üstündeki canlı bloktan kısa özet (ilk 40 satır)."""
    if devam_txt is None:
        return "DEVAM=OLCULEMEDI"
    satirlar = devam_txt.splitlines()[:40]
    return "\n".join(satirlar)


# ============================================================================
# 🔴 KRA-L-TamirciTavan-10Eyl — TAVAN FRENİ (kayıpsız kırpma)
# ----------------------------------------------------------------------------
# SABİT: panel tavanı 32.000 karakter; teslim kolu spec'i ~1.500 karakterlik
# başlık/altlıkla sarıyor → 28.000 + 1.500 = 29.500, tavana **2.500 karakter
# emniyet payı** kalır. Kabul ① (`≤ 30.000`) fazlasıyla karşılanır.
# BAYT DEĞİL, KARAKTER (len(str)) — UTF-8'de çok karakterli glyph'lerde
# bayt > karakter olur; panel `len()` kullanıyor.
SPEC_TAVANI = 28000

# Merdiven — `(sinir_kalem, sinir_dal, sinir_devam_kar)`. Üstten alta sırayla
# denenir; ilk tavan-altı sonuçta durulur. Hâlâ aşılırsa SON EMNİYET kolu
# metni ÖLÇÜLMÜŞ payla (işaretçi + kuyruk notu uzunluğu çıkarılarak) keser.
MERDIVEN = ((40, 64, 4000), (30, 48, 3000), (20, 32, 2000),
            (12, 24, 1500), (8, 16, 1000), (5, 10, 700),
            (3, 6, 500), (2, 4, 400), (1, 2, 300), (0, 0, 200))


def tavana_indir(uret, tam_metin, ek_yolu, tavan=SPEC_TAVANI):
    """Saf fonksiyon (yan etkisiz).

    `uret(sinir_kalem, sinir_dal, sinir_devam_kar) -> spec metni` çağrılabilir
    bir callable; dış dünya (dosya/IO) burada YOK.

    Döner: (metin, ek_metin_or_None, olcum_dict).
      * `metin`        → çağırana verilecek nihai spec (tavan ≤ tavan); kırpma
                          yapıldıysa metne İŞARETÇİ BLOĞU burada yerleştirilir.
      * `ek_metin`     → kırpma OLDU ise kırpma öncesi TAM metin; yoksa `None`.
      * `olcum_dict`   → `kirpildi`, `tam_kar`, `son_kar`, `tavan`, `sinir_kalem`,
        `sinir_dal`, `sinir_devam_kar`, `kirpilan_kalem`, `kirpilan_dal`,
        `son_emniyet` alanları.

    🔴 Bu kol `len(sonuc) <= tavan`'ı KOŞULSUZ garanti eder (son emniyet).
    🔴 Kırpma yapıldığında işaretçi bloğu döndürülen metnin İÇİNE burada
       yerleştirilir — çağıran yere değil (sınıf: kapının menzili mekanizmanın
       İÇİ olmalı). `tavana_indir`'i doğrudan çağıran her yer de işaretçili
       metni alır; sessiz veri kaybı olmaz.

    🔴 10 Eyl — TAVAN İŞARETÇİ EKLENDİKTEN SONRA ÖLÇÜLÜR. Eski kod işaretçiyi
       `len(aday) <= tavan` denetiminin GEÇMESİNDEN SONRA yerleştiriyordu;
       işaretçi bloğu ~470 karakter eklediğinden ölçüm yapılan metin ile
       teslim edilen metin AYNI DEĞİLDİ. Son emniyet kolunda ise sabit 240
       karakter payı kullanılıyordu; `ek_yolu` uzadıkça blok büyüyor, pay
       yetmiyordu. Artık işaretçi ÖNCE kurulup uzunluğu ÖLÇÜLÜYOR, hedef
       bu ölçümden türetiliyor ve son kelepçe ile tavan KOŞULSUZ korunuyor.
    """

    def _isaretci_metni(olcum):
        """İşaretçi bloğunun ham metnini kurar (YERLEŞTİRMEZ)."""
        return (
            "\n> 🔴 TAVAN FRENİ ETKİN — bu spec KAYIPSIZ KIRPILDI.\n"
            "> TAM METİN (birebir, kırpma öncesi): `{ek}`\n"
            "> Ölçüm: tam={tam} kar. → teslim={son} kar. · tavan={tavan} · "
            "kırpılan: KALEM {kl} madde · DAL {dl} dal · DEVAM {dkr} kar.\n"
            "> Kırpılan hiçbir madde SİLİNMEDİ; hepsi yukarıdaki dosyada tam metniyle duruyor.\n\n"
        ).format(ek=ek_yolu, tam=olcum["tam_kar"],
                 son=olcum["son_kar"], tavan=olcum["tavan"],
                 kl=olcum["kirpilan_kalem"],
                 dl=olcum["kirpilan_dal"],
                 dkr=olcum["sinir_devam_kar"] or 0)

    def _yerlestir_isaretci(metin, olcum):
        """İşaretçi bloğunu metne kurar ve döndürür.

        Biçim + alanlar + yerleşim kuralı TAVAN FRENİ hükmüne birebir uyar.
        ÇAĞIRANIN işi DEĞİL — kolun menzilinin parçası.
        """
        isaretci = _isaretci_metni(olcum)
        # İşaretçiyi CI bölüm başlığından HEMEN ÖNCE yerleştir.
        ci_marker = "## BUGÜNÜN KIRMIZILARI (CI — bugün UTC)"
        ind = metin.find(ci_marker)
        if ind >= 0:
            return metin[:ind] + isaretci + metin[ind:]
        # CI bölümü yoksa (savunmacı) meta'dan sonra ekle
        ilk_bosluk = metin.find("\n\n")
        if ilk_bosluk >= 0:
            return metin[:ilk_bosluk + 2] + isaretci + metin[ilk_bosluk + 2:]
        return isaretci + metin

    tam_kar = len(tam_metin)
    bos = {"kirpildi": False, "tam_kar": tam_kar, "son_kar": tam_kar,
           "tavan": tavan, "sinir_kalem": None, "sinir_dal": None,
           "sinir_devam_kar": None, "kirpilan_kalem": 0, "kirpilan_dal": 0,
           "son_emniyet": False}
    if tam_kar <= tavan:
        return tam_metin, None, bos

    # Ek metni = kırpma öncesi TAM metin (KAYIPSIZ, birebir).
    ek_metin = tam_metin

    for sk, sd, skr in MERDIVEN:
        aday = uret(sk, sd, skr)
        # İŞARETÇİYİ ÖNCE YERLEŞTİR, SONRA ÖLÇ. İşaretçi ~470 karakter ekliyor;
        # ölçümü işaretçisiz metin üzerinde yapmak tavanı aşan teslimatlar
        # üretiyordu (bugünkü A9-7 arızası = 28289 > 28000).
        olcum = {"kirpildi": True, "tam_kar": tam_kar,
                 "tavan": tavan, "sinir_kalem": sk, "sinir_dal": sd,
                 "sinir_devam_kar": skr, "kirpilan_kalem": sk,
                 "kirpilan_dal": sd, "son_emniyet": False,
                 "son_kar": len(aday)}  # ilk tahmin
        aday_tam = _yerlestir_isaretci(aday, olcum)
        olcum["son_kar"] = len(aday_tam)
        # Digit width değiştiyse (örn. 9999 → 10000) işaretçiyi yeniden kur.
        if len(str(len(aday))) != len(str(len(aday_tam))):
            aday_tam = _yerlestir_isaretci(aday, olcum)
            olcum["son_kar"] = len(aday_tam)
        if len(aday_tam) <= tavan:
            return aday_tam, ek_metin, olcum

    # Merdiven bitip hâlâ aşıyorsa — SON EMNİYET.
    # Sabit 240 karakter payı YETERSİZ; işaretçi bloğunun uzunluğu `ek_yolu`
    # boyutuna bağlı (yol uzadıkça blok uzar). Pay ölçümlü olmalı.
    kuyruk_notu = "\n\n> 🔴 KUYRUK KESİLDİ (son emniyet) — TAM METİN: %s\n" % ek_yolu
    olcum = {"kirpildi": True, "tam_kar": tam_kar,
             "tavan": tavan, "sinir_kalem": MERDIVEN[-1][0],
             "sinir_dal": MERDIVEN[-1][1], "sinir_devam_kar": MERDIVEN[-1][2],
             "kirpilan_kalem": MERDIVEN[-1][0], "kirpilan_dal": MERDIVEN[-1][1],
             "son_emniyet": True,
             "son_kar": 0}  # yakınsama başlangıcı
    # İteratif: hedef = tavan - len(isaretci) - len(kuyruk_notu). İşaretçi
    # metninin içindeki `{son}` sayısal genişliği `son_kar`'a bağlı, o da
    # `hedef`'e bağlı — sabit noktaya 2-3 adımda yakınsar.
    for _ in range(10):
        isaretci_len = len(_isaretci_metni(olcum))
        hedef = tavan - isaretci_len - len(kuyruk_notu)
        if hedef < 0:
            hedef = 0
        kesik = tam_metin[:hedef]
        olcum["son_kar"] = len(kesik) + len(kuyruk_notu)
    son = kesik + kuyruk_notu
    son_final = _yerlestir_isaretci(son, olcum)
    olcum["son_kar"] = len(son_final)
    # 🔴 SON KELEPÇE: tavan, İŞARETÇİ eklendikten sonra ölçülür. Buna rağmen
    # aşılırsa metni KOŞULSUZ kırp. Normal yolda ateşlenmez ama KALDIRILMAZ.
    if len(son_final) > tavan:
        son_final = son_final[:tavan]
        olcum["son_kar"] = tavan
    return son_final, ek_metin, olcum


def spec_yaz(icerik: str, tarih: dt.date, kuru: bool, spec_dizin=None):
    """Hedef yolu hesaplar; kuru=False ise yazar, True ise yazmaz (yolu döner).

    🔴 27 Ağu: yazım artık İSTİSNA FIRLATMAZ. Eskiden `write_text` bir OSError
    verirse araç traceback ile ölürdü ve SONUÇ KOLU hiç koşamazdı — yani asıl
    ölçmek istediğimiz hâl (spec üretilmedi) ölçüm kolunu da öldürüyordu.
    Döner: (hedef_yol, hata_dizgesi|None)
    """
    dizin = Path(spec_dizin) if spec_dizin else SPEC_DIR
    hedef = dizin / "KraL-Tamirci-{}.md".format(tarih.strftime("%Y%m%d"))
    if kuru:
        return hedef, None
    try:
        dizin.mkdir(parents=True, exist_ok=True)
        hedef.write_text(icerik, encoding="utf-8")
    except Exception as e:
        return hedef, "%s: %s" % (type(e).__name__, str(e)[:120])
    return hedef, None


def sonuc_kolu(hedef, kuru: bool, yazim_hatasi=None) -> tuple[str, bool]:
    """③ SONUÇ KOLU — "spec ÜRETİLDİ Mİ" sorusunu SORAN tek yer.

    🔴 Bu kol `rc`'ye BAKMAZ; DİSKE bakar. Bugünkü arızanın gizlenme biçimi tam
    olarak buydu: hiçbir kol sonucu ölçmüyordu. `rc=0` dönen bir koşumda bile
    dosya yoksa bu bir ARIZADIR ve ADIYLA raporlanır.

    Döner: (satir, kirmizi_mi)
    """
    if kuru:
        return "SONUC_KOLU=KURU yol=%s (yazim istenmedi)" % hedef, False
    if yazim_hatasi:
        return ("SONUC_KOLU=SPEC_URETILMEDI yol=%s boyut=-1 sebep=YAZILAMADI:%s"
                % (hedef, yazim_hatasi)), True
    try:
        if not os.path.isfile(str(hedef)):
            return ("SONUC_KOLU=SPEC_URETILMEDI yol=%s boyut=-1 sebep=DOSYA_YOK"
                    % hedef), True
        boyut = os.path.getsize(str(hedef))
    except OSError as e:
        return ("SONUC_KOLU=SPEC_URETILMEDI yol=%s boyut=-1 sebep=OLCULEMEDI:%s"
                % (hedef, type(e).__name__)), True
    if boyut <= 0:
        return ("SONUC_KOLU=SPEC_URETILMEDI yol=%s boyut=%d sebep=BOS_DOSYA"
                % (hedef, boyut)), True
    return "SONUC_KOLU=SPEC_VAR yol=%s boyut=%d" % (hedef, boyut), False


# 🔴 K333 — ÖLÇÜLEMEYEN CI, BOŞ LİSTE DEĞİL **AÇIK KALEM**DİR.
# Spec'in tüketicisi (o günün Tamirci çipi) "bugün ne yapacağım"ı AÇIK KALEMLER
# bölümünden okur. `CI=OLCULEMEDI` yalnız KIRMIZILAR bölümünde bir cümle olarak
# dururken, kalem listesi ondan HABERSİZDİ: en pahalı halka (hangi işi yapacağız)
# sessizce boşalıyordu. Ölçülemeyen alan artık kalem listesine ADIYLA girer.
CI_OLCULEMEDI_KALEM_ID = "CI-OLCULEMEDI"


def ci_olculemedi_kalemi(kirmizi_blok: str) -> dict:
    """Ölçülemeyen CI alanını, defter kalemleriyle AYNI ŞEKİLDE taşınan bir kaleme çevirir."""
    return {
        "id": CI_OLCULEMEDI_KALEM_ID,
        "tarih": dt.date.today().isoformat(),
        "kimden": "kral-sabah.py (K333 kolu — üretim anında doğdu, defterde YOK)",
        "is": ("🔴 **BUGÜNÜN CI KIRMIZI LİSTESİ ÖLÇÜLEMEDİ — bu spec'te CI alanı BOŞ DEĞİL, "
               "BİLİNMİYOR.** Sebep: %s · Bu kalem kapanmadan 'bugün kırmızı yok' HÜKMÜ VERİLEMEZ."
               % kirmizi_blok.splitlines()[0][:180]),
        "durum": "ACIK",
        "kanit": ("kabul: `gh run list --limit 30` ORTAMDAN BAĞIMSIZ koşturulur (cron'un kendi "
                  "PATH'i + yorumlayıcısıyla) ve günün kırmızı sayısı SAYIYLA yazılır."),
    }


# 🔴 K375 (2 Eyl 2026) — `gunluk-motor-raporu.py` K375 ile zenginleşti;
# sabah raporu bu modülü import edip `tablo_metni(...)` çıktısını SONA ekler.
# Fail-soft: hata olursa OLCULEMEDI yazıp devam eder, sabah raporunu ÇÖKERTMEZ.
#
# 🔴 KRA-L-TamirciTavan-10Eyl tur 2 — ÖNBELLEK (tarih anahtarlı).
# Tavan freni `_uret`'i 1 (tam) + en çok 10 (merdiven) = 11 kez çağırır; eski
# hâlde her çağrı `gunluk-motor-raporu.py`'yi YENİDEN import + exec ediyordu
# (jsonl/isci.log TARAMA), ~32 sn × 11 ≈ 353 sn gerileme. Aynı tarih için
# ikinci kez import/exec YAPILMAZ; başarılı VE başarısız sonuç birlikte
# saklanır — `OLCULEMEDI` dönen bir çağrı 11 kez tekrar denenmez (fail-soft
# davranış AYNEN korunur). Fonksiyonun dönüş değeri hiçbir girdide değişmez.
_MOTOR_RAPORU_ONBELLEK: dict = {}


def _motor_raporu_bolumu(tarih: dt.date) -> str:
    """`gunluk-motor-raporu.py`'dan `tablo_metni(...)` çağırır; hata olursa OLCULEMEDI.

    Fail-soft: sabah raporunun geri kalanını ÇÖKERTMEZ (bilgi bölümü), ama
    sessiz boş da bırakmaz. Aynı `tarih` için modül düzeyinde önbelleğe alınır.
    """
    anahtar = tarih.isoformat()
    if anahtar in _MOTOR_RAPORU_ONBELLEK:
        return _MOTOR_RAPORU_ONBELLEK[anahtar]
    try:
        if not MOTOR_RAPORU_DOSYA.is_file():
            sonuc = ("## GÜNLÜK MOTOR RAPORU\n\n"
                    "GÜNLÜK MOTOR RAPORU: OLCULEMEDI (dosya yok: %s)" % MOTOR_RAPORU_DOSYA)
        else:
            spec = importlib.util.spec_from_file_location(
                "gunluk_motor_raporu", str(MOTOR_RAPORU_DOSYA))
            if spec is None or spec.loader is None:
                sonuc = ("## GÜNLÜK MOTOR RAPORU\n\n"
                        "GÜNLÜK MOTOR RAPORU: OLCULEMEDI (spec_from_file_location=None)")
            else:
                mod = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(mod)
                tablo = mod.tablo_metni(tarih.isoformat())
                sonuc = "## GÜNLÜK MOTOR RAPORU\n\n" + tablo
    except Exception as e:
        sonuc = ("## GÜNLÜK MOTOR RAPORU\n\n"
                "GÜNLÜK MOTOR RAPORU: OLCULEMEDI (%s: %s)" % (type(e).__name__, e))
    _MOTOR_RAPORU_ONBELLEK[anahtar] = sonuc
    return sonuc


def build_spec(tarih: dt.date, kalemler: list[dict], kirmizi_blok: str, dal_blok: str,
               kutu_blok: str, devam_blok: str, kirmizi_n, dal_n: int, kutu_n: int,
               okunabilir: dict, ci_hukum: str = "OK", gh_kaynak: str = "-",
               dallar: list = None, sinir_kalem: int = None, sinir_dal: int = None,
               sinir_devam_kar: int = None, ek_yolu: str = None,
               rotasyon_satiri: str = None, drive_hata_satiri: str = None) -> str:
    """Spec gövdesini kurar. ZORUNLU bölümler: KIRMIZI · MERGE · KALEMLER · KUTUDA YENİ · DİSİPLİN.

    🔴 KRA-L-TamirciTavan-10Eyl: yeni parametreler (`dallar`, `sinir_kalem`,
    `sinir_dal`, `sinir_devam_kar`, `ek_yolu`) **hepsi varsayılanlı**. Hiçbiri
    verilmediğinde çıktı bugünküyle BİREBİR AYNI olmalı (A9-0 kabulü).
    Sınır parametreleri verildiğinde render **sınırlı** yapılır; kırpılan bölümün
    sonuna `+K madde/dal/karakter KIRPILDI — TAM LİSTE: <ek_yolu>` notu girer.
    """
    # 🔴 K333: hüküm biti ölçülür, dizge aranmaz. `ci_hukum` OLCULEMEDI ise
    # ölçülemeyen alan kalem listesine BAŞA eklenir (sıra: en pahalı bilinmezlik önce).
    if ci_hukum != "OK":
        kalemler = [ci_olculemedi_kalemi(kirmizi_blok)] + list(kalemler)
    baslik = "# KraL-Tamirci-{} — sabah spec'i\n".format(tarih.isoformat())
    # 🔴 K-SabahRotasyon-5Eki: rotasyon satırı başlığın HEMEN altına, TEK satır.
    # Verilmezse (A9 doğrudan çağrısı) çıktı eskisiyle BİREBİR aynı kalır.
    if rotasyon_satiri:
        baslik += "`{}`\n".format(rotasyon_satiri)
    # 🔴 7 Eki: DRIVE_TAHLIYE KIRMIZI/OLCULEMEDI ise ADIYLA, rotasyonun altında.
    # Verilmezse (yeşil ya da doğrudan çağrı) çıktı eskisiyle BİREBİR aynı kalır.
    if drive_hata_satiri:
        baslik += "`{}`\n".format(drive_hata_satiri)
    meta = (
        "Ev: KraL · Etiket: `kabul-sabah-rutini` · Üretici: `/Users/okan/.claude/cron/kral-sabah.py`\n"
        "Üretim anı: {} (yerel TR) · MANDATE: o günün Tamirci çipinin TEK spec'idir.\n".format(
            dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        )
    )

    # --- KALEM BLOĞU (sınırlı render destekli) ---
    kalem_blok = ""
    if not kalemler and not okunabilir["kalemler"]:
        kalem_blok = "ACIK KALEMLER=OLCULEMEDI (acik-kalemler.md okunamadı)"
    elif not kalemler:
        kalem_blok = "ACIK KALEM=YOK (defter boş, hepsi KAPANDI)."
    else:
        # Sınır verilmişse ilk N'i render et + kuyruk notu
        kirpilacak_kalem = 0
        if sinir_kalem is not None and len(kalemler) > sinir_kalem:
            kirpilacak_kalem = len(kalemler) - sinir_kalem
            gosterilecek = kalemler[:sinir_kalem]
        else:
            gosterilecek = kalemler
        satirlar = []
        for k in gosterilecek:
            satirlar.append(
                "- **{id}** [{durum}] {is_}  \n  _kimden:_ {kimden} · _kanıt sütunu:_ {kanit}".format(
                    id=k["id"], durum=k["durum"], is_=k["is"], kimden=k["kimden"], kanit=k["kanit"]
                )
            )
        if kirpilacak_kalem > 0 and ek_yolu:
            satirlar.append("")
            satirlar.append(
                "- … +%d madde daha KIRPILDI — TAM LİSTE: %s"
                % (kirpilacak_kalem, ek_yolu)
            )
        kalem_blok = "\n".join(satirlar)

    # --- MERGE BLOĞU (sınırlı render destekli) ---
    dal_blok_render = dal_blok
    kirpilacak_dal = 0
    if sinir_dal is not None and dallar is not None and len(dallar) > sinir_dal:
        # Yeniden render et (dallar listesi merge_kuyrugu'ndan gelir)
        kirpilacak_dal = len(dallar) - sinir_dal
        satirlar2 = ["- " + d for d in dallar[:sinir_dal]]
        satirlar2.append("")
        satirlar2.append("> Kapsam ölçümü (merge-base + diff --stat) HER DAL İÇİN ayrı koşulur; bu özet yalnız adı verir, boyut chip düşünce hesaplanır.")
        dal_blok_render = "\n".join(satirlar2)
        if kirpilacak_dal > 0 and ek_yolu:
            dal_blok_render += "\n\n- … +%d dal daha KIRPILDI — TAM LİSTE: %s" % (
                kirpilacak_dal, ek_yolu)

    # --- DEVAM BLOĞU (karakter sınırı destekli) ---
    devam_blok_render = devam_blok
    if sinir_devam_kar is not None and len(devam_blok) > sinir_devam_kar:
        kirpilacak_kar = len(devam_blok) - sinir_devam_kar
        devam_blok_render = devam_blok[:sinir_devam_kar]
        if ek_yolu:
            devam_blok_render += "\n… (+%d karakter KIRPILDI — TAM METİN: %s)" % (
                kirpilacak_kar, ek_yolu)

    disiplin = (
        "## DİSİPLİN\n"
        "- Rapor, işçi→mimar rapor protokol adıyla yazılır ve DALDA tutulur; İZLENEN bırakılamaz.\n"
        "- İşçi etiketi `kabul-` içerir; `kabul:` alanı doluysa kalem kapatılabilir.\n"
        "- Bu rutin İŞÇİ DAĞITMAZ / TUR AÇMAZ — yalnız spec üretir; çipi teslim kolu düşürür.\n"
        # 23 Ara 2026: işçi, açık dalda zaten onarılmış satırı ikinci kez onarıp yerel main'e aldı.
        "- 🔴 ÖNCE AÇIK DALLARA BAK: bir dosyayı onarmadan önce `git fetch origin` ve "
        "`git log --oneline --branches --remotes --not origin/main -- <dosya>` koş; çıkan commit'leri "
        "`git show` ile oku. Aynı satır/kusur bir dalda onarılmışsa DUR: onarım YAZMA, rapora "
        "`HUKUM=DALDA_ONARILMIS dal=<ad> sha=<sha>` yaz.\n"
        "- 🔴 MAIN'E ALMA: onarımı `fix/tamirci-<konu>` dalında, kendi worktree'nde commit'le, dalı it, "
        "rapora dal + SHA yaz ve orada BIRAK. main'e merge/push YOK; `tools/onarim-commit.py` KOŞULMAZ "
        "(main'e alıp iter; ortak talimattaki o yordam bu kolda GEÇMEZ). Merge hükmü KraL'ındır.\n"
        # 23 Ara 2026: kapanan işçilerin ağaçları 28'e birikip diski doldurdu.
        "- 🔴 SON ADIM, AĞACINI KALDIR: dal itildiyse (`git rev-parse HEAD` = `origin/<dal>`) ve "
        "`git status --short` boşsa ana klasörden `git worktree remove <ağaç>` koş (`--force` YOK), "
        "rapora `AGAC=KALDIRILDI` yaz. İtilmemiş ya da kirliyse KALDIRMA, "
        "`AGAC=KALDI yol=<ağaç> sebep=<neden>` yaz. Yalnız KENDİ açtığın ağaç; rapor dosyasını önce ağacın dışına al.\n"
        "- Ölçülemeyen alana `OLCULEMEDI` yazılır; SESSİZCE sıfır yazılmaz.\n"
        "- 🔴 Ölçülemeyen CI alanı BOŞ LİSTE DEĞİL, AÇIK KALEMDİR (`{ci_kalem}`): kapanmadan "
        "'bugün kırmızı yok' hükmü verilemez.\n"
        "- Dosya yolu: `~/.claude/cron/tamirci-spec/` (git-dışı; diske yazılır, repoya GİRMEZ).\n"
    ).format(ci_kalem=CI_OLCULEMEDI_KALEM_ID)

    giris_durumu = (
        "## GİRİŞ DURUMU (okunabilirlik)\n"
        "- kutu: {kutu}\n"
        "- acik-kalemler.md: {kalemler}\n"
        "- DEVAM.md: {devam}\n"
        "- gh run list: {gh}\n"
        "- gh ikilisi (K333 — ortamdan bağımsız çözüm): {gh_kaynak}\n"
        "- git branch: {git}\n".format(
            kutu="OK" if okunabilir["kutu"] else "OLCULEMEDI",
            kalemler="OK" if okunabilir["kalemler"] else "OLCULEMEDI",
            devam="OK" if okunabilir["devam"] else "OLCULEMEDI",
            gh="OK" if okunabilir["gh"] else "OLCULEMEDI",
            gh_kaynak=gh_kaynak,
            git="OK" if okunabilir["git"] else "OLCULEMEDI",
        )
    )

    # 🔴 K333: bölüm başlığı artık HÜKMÜ taşır. Ölçülemeyen hâlde başlığın kendisi
    # "liste boş" okunmasını ENGELLER ve kalemin adını verir.
    ci_basligi = (
        "## BUGÜNÜN KIRMIZILARI (CI — bugün UTC) · HÜKÜM={hukum} · ADET={adet}\n".format(
            hukum=ci_hukum,
            adet=("OLCULEMEDI" if kirmizi_n is None else kirmizi_n),
        )
    )
    if ci_hukum != "OK":
        ci_basligi += (
            "> 🔴 BU BÖLÜM BOŞ DEĞİL, **BİLİNMİYOR.** Ölçülemeyen CI aşağıda "
            "`{kalem}` kimlikli AÇIK KALEM olarak taşınıyor.\n".format(kalem=CI_OLCULEMEDI_KALEM_ID)
        )

    return "\n".join([
        baslik, meta,
        ci_basligi + kirmizi_blok + "\n",
        "## MERGE KUYRUĞU (main dışı dallar)\n" + dal_blok_render + "\n",
        "## AÇIK KALEMLER (defter — `acik-kalemler.md`, durum ∈ {ACIK, UCUSTA, OKAN-KAPISI, 🔧})\n" + kalem_blok + "\n",
        "## KUTUDA YENİ (son 24 saat — bugün+dün)\n" + kutu_blok + "\n",
        "## DEVAM (canlı — ilk 40 satır özeti)\n```\n" + devam_blok_render + "\n```\n",
        _motor_raporu_bolumu(tarih) + "\n",
        disiplin,
        giris_durumu,
    ])


# ============================================================================
# 🔴 5 EKİ 2026 — `KraL-SabahRotasyon-5Eki` (BaBa 4 Eki 02:5x madde 2, EMİR):
# KUTU ROTASYONU SPEC ÜRETİMİNDEN ÖNCE KOŞAR.
# ----------------------------------------------------------------------------
# ARIZA (aynı sınıf 2. tur): kutu 2 Eki 460 → 3 Eki 514 satır; tavan 500
# aşılınca `defter-kota-kapisi` KraL'ın TÜM commit'lerini kilitledi. Rotasyon
# yalnız elle/kanca ile koşuyordu; sabah rutini kutuyu OKUYOR ama İNDİRMİYORDU.
#
# ÇARE: spec girdileri okunmadan önce `tools/kutu-arsivle.py --tavan 300` alt
# süreç olarak koşar (0 jeton). KORUMALI + çift koruması aracın KENDİSİNDE durur,
# burada TEKRAR EDİLMEZ (ikinci kopya yok). Sonuç TEK satırdır; hem log'a
# (stdout → cron `>> kral-sabah.log`) hem spec başlığının altına yazılır.
#
# 🔴 SESSİZ YUTMA YOK: araç düşerse (rc≠0 / HUKUM satırı yok / zaman aşımı)
# spec üretimi DURMAZ ama satır `ROTASYON=OLCULEMEDI rc=<n>` olur ve koşumun
# rc'si en az 1'e çıkar (K333 fail-loud ailesi).
#
# 🔴 FİKSTÜR KORUMASI ([[test-gercek-home-yazarsa-komsu-bataryanin-onculunu-kirletir]]):
# `--kuru`/`--kendini-test` → rotasyon da `--kuru`. `--spec-dizin` (fikstür
# bayrağı) verilip kutu yolu ENJEKTE EDİLMEDİYSE → rotasyon yine `--kuru`
# (gerçek kutuya yazmaz). Yazan tek kip: bayraksız üretim koşumu (cron 06:20).
# Enjeksiyonlar YOL enjeksiyonudur (gh_yolu ile aynı ilke): NEREYE bakıldığını
# değiştirir, NE hükmedildiğini değil; kullanılan yol satırda basılır.
#   `_KRAL_SABAH_ROTASYON_KUTU` → rotasyonun kutusu (kum)
#   `_KRAL_SABAH_ROTASYON_ARAC` → rotasyon aracı (sahte araç fikstürü)
# ============================================================================
ROTASYON_ARACI = REPO / "tools" / "kutu-arsivle.py"
ROTASYON_TAVANI = 300
ROTASYON_ZAMAN_ASIMI = 300


def kutu_rotasyonu(kuru: bool, fikstur: bool) -> tuple[str, bool]:
    """Kutu rotasyonunu alt süreç olarak koşar. Döner: (tek_satir, olculemedi_mi)."""
    kutu_ov = os.environ.get("_KRAL_SABAH_ROTASYON_KUTU")
    arac_ov = os.environ.get("_KRAL_SABAH_ROTASYON_ARAC")
    kutu = kutu_ov if kutu_ov else str(KUTU)
    arac = arac_ov if arac_ov else str(ROTASYON_ARACI)
    if kuru:
        kip = "KURU"
    elif fikstur and not kutu_ov:
        kip = "KURU_FIKSTUR"
    else:
        kip = "YAZ"
    argv = [sys.executable, arac, "--kutu", kutu, "--tavan", str(ROTASYON_TAVANI)]
    if kip != "YAZ":
        argv.append("--kuru")
    kaynak = "kutu=%s arac=%s" % (
        ("OVERRIDE:" + kutu) if kutu_ov else "VARSAYILAN",
        ("OVERRIDE:" + arac) if arac_ov else "VARSAYILAN")
    try:
        r = subprocess.run(argv, capture_output=True, text=True,
                           timeout=ROTASYON_ZAMAN_ASIMI)
        rc, cikti = r.returncode, (r.stdout or "") + (r.stderr or "")
    except subprocess.TimeoutExpired:
        rc, cikti = 124, ""
    except Exception as e:
        rc, cikti = 125, "%s: %s" % (type(e).__name__, str(e)[:80])
    hukum = once = sonra = None
    for satir in cikti.splitlines():
        m = re.match(r"HUKUM=(\S+)", satir)
        if m:
            hukum = m.group(1)
        m = re.match(r"once_satir=(\d+)", satir)
        if m:
            once = m.group(1)
        m = re.search(r"\bsonra_satir=(\d+)", satir)
        if m:
            sonra = m.group(1)
    if rc != 0 or hukum is None:
        sebep = ("HUKUM_SATIRI_YOK" if rc == 0 else
                 {124: "ZAMAN_ASIMI", 125: "BASLATILAMADI"}.get(rc, "ARAC_RC"))
        return ("ROTASYON=OLCULEMEDI rc=%d sebep=%s tavan=%d kip=%s %s" % (
            rc, sebep, ROTASYON_TAVANI, kip, kaynak)), True
    return ("ROTASYON=OK rc=0 HUKUM=%s once_satir=%s sonra_satir=%s tavan=%d kip=%s %s" % (
        hukum, once or "-", sonra or "-", ROTASYON_TAVANI, kip, kaynak)), False


# ============================================================================
# 🔴 6 EKİ 2026 — `KraL-Sabah-DiskSupurme-6Eki` (BaBa 11:0x madde A b/c, EMİR):
# DİSK SÜPÜRME adımı, kaynaktan BAĞIMSIZ.
# ----------------------------------------------------------------------------
# ÖLÇÜLDÜ (6 Eki, mimar): `~/Library/Caches/Google/Chrome-headless/scoped_dir*`
# 6.557 dizin / 36 GB birikmişti (kesilen headless turlar bırakıyor; PRUVO
# deposunda headless açan izlenen kod 0, kaynak işçi hattının playwright MCP'si +
# kardeş evler). `~/.wrangler/logs` 29.373 dosya / 11 GB (her wrangler çağrısı
# bir debug logu, rotasyon yok). İkisi de elle silindi; tekrar birikmesin.
#
# Chrome kolu: kökün DOĞRUDAN alt dizinlerinden adı `scoped_dir` ile başlayan
# VE mtime'ı 120 dakikadan eski olanlar SİLİNİR. Başka ad (ör. profil dizini)
# SİLİNMEZ — ad filtresi olmadan alttaki TÜM eski dizinler uçar, kazara.
# Wrangler kolu: kök altında mtime'ı 48 saatten (2 gün) eski DÜZENLI dosyalar
# SİLİNİR; dizinler ve yeni dosyalar kalır.
#
# `kuru=True` ise HİÇBİR ŞEY silinmez, yalnız SAYILIR (A11c kanıtı).
#
# Tek satır basar: `DISK_SUPURME chrome_dizin=<n> chrome_bayt=<b>
# wrangler_dosya=<n> wrangler_bayt=<b> kuru=<0|1>`. Hata olursa
# `DISK_SUPURME HATA=<sinif>` basar ve main'in rc'sini DEĞİŞTİRMEZ — sabah
# rutini durmaz, günün spec'i yine yazılır (bilgi ekseni, kritik yol değil).
#
# 🔴 PARAMETRE YAPISI (testen için): gerçek yollar `Path.home()` üzerinden
# çözülür; test ortamı kökleri parametreyle geçer ve HİÇBİR gerçek dosyaya
# dokunmaz. `simdi` testin deterministik ölçümü içindir (mtime eşiklerini
# ayarlar); üretimde None olur ve `time.time()` çağrılır.
# ============================================================================
CHROME_ESIK_DAKIKA = 120
WRANGLER_ESIK_SAAT = 48


def disk_supurme(kuru=False, chrome_kok=None, wrangler_kok=None, simdi=None):
    """Chrome scoped_dir + wrangler log temizliği.

    Döner: tek-satır özet metni (main'e aynen verilir). Hata durumunda
    `DISK_SUPURME HATA=...` döner; main'in rc'sini DEĞİŞTİRMEZ.
    """
    try:
        if simdi is None:
            simdi = time.time()
        if chrome_kok is None:
            chrome_kok = Path.home() / "Library" / "Caches" / "Google" / "Chrome-headless"
        if wrangler_kok is None:
            wrangler_kok = Path.home() / ".wrangler" / "logs"

        chrome_esik_sn = CHROME_ESIK_DAKIKA * 60
        wrangler_esik_sn = WRANGLER_ESIK_SAAT * 3600

        chrome_n = 0
        chrome_bayt = 0
        wrangler_n = 0
        wrangler_bayt = 0

        # ---- Chrome kolu ----
        try:
            if chrome_kok.is_dir():
                for entry in chrome_kok.iterdir():
                    try:
                        if not entry.is_dir():
                            continue
                    except OSError:
                        continue
                    if not entry.name.startswith("scoped_dir"):
                        continue
                    try:
                        mt = entry.stat().st_mtime
                    except OSError:
                        continue
                    if (simdi - mt) < chrome_esik_sn:
                        continue
                    # Silinecek aday — bayt sayımı (boyut sıfırsa da sayılır).
                    try:
                        boyut = 0
                        for ic in entry.rglob("*"):
                            try:
                                if ic.is_file():
                                    boyut += ic.stat().st_size
                            except OSError:
                                continue
                    except OSError:
                        boyut = 0
                    chrome_n += 1
                    chrome_bayt += boyut
                    if not kuru:
                        try:
                            shutil.rmtree(entry, ignore_errors=True)
                        except OSError:
                            pass
        except OSError:
            pass

        # ---- Wrangler kolu ----
        try:
            if wrangler_kok.is_dir():
                for entry in wrangler_kok.iterdir():
                    try:
                        if not entry.is_file():
                            continue
                    except OSError:
                        continue
                    try:
                        mt = entry.stat().st_mtime
                    except OSError:
                        continue
                    if (simdi - mt) < wrangler_esik_sn:
                        continue
                    try:
                        boyut = entry.stat().st_size
                    except OSError:
                        boyut = 0
                    wrangler_n += 1
                    wrangler_bayt += boyut
                    if not kuru:
                        try:
                            entry.unlink()
                        except OSError:
                            pass
        except OSError:
            pass

        return "DISK_SUPURME chrome_dizin=%d chrome_bayt=%d wrangler_dosya=%d wrangler_bayt=%d kuru=%d" % (
            chrome_n, chrome_bayt, wrangler_n, wrangler_bayt, 1 if kuru else 0)
    except Exception as hata:
        return "DISK_SUPURME HATA=%s:%s" % (
            type(hata).__name__, str(hata)[:80])


# ============================================================================
# 🔴 DRIVE TAHLİYE (7 Eki 2026): PRUVO Drive yerel kopyalarının tek süpürücüsü
# `tools/drive-tahliye.py` (yalnız evict, SİLME YOK) sabah DISK_SUPURME kolunda
# koşar. Aracın `DRIVE_TAHLIYE ...` satırı loga AYNEN basılır; KIRMIZI /
# OLCULEMEDI / çağrı hatası ise ek olarak `DRIVE_TAHLIYE HATA=<sinif>:<ayrinti>`
# döner ve spec başlığına girer (ADIYLA görünür). main'in rc'si DEĞİŞMEZ.
# Fikstür/kendini-test koşumunda araç ÇAĞRILMAZ (gerçek Drive'a dokunulmaz).
# 🔴 7 Eki (devir-drive-tahliye-2): kabul bataryası (`sabah-kabul.py`) A2/A3/A5'te
# aracı BAYRAKSIZ/`--kuru` koşar; o koşumlar `--spec-dizin` taşımaz ama HEPSİ
# `_KRAL_SABAH_ROTASYON_KUTU` kum kutusuyla koşar (batarya `_genel_rotasyon_kumu`;
# cron bu değişkeni ASLA kurmaz). Yeni bayrak İCAT ETMEDEN aynı işaret kullanılır:
# kum kutusu varsa canlı Drive'a dokunulmaz → `DRIVE_TAHLIYE ATLANDI=fikstur`.
# Aksi halde batarya canlı tahliyeyi koşuyor, A5a/A5b iki tur arasında kayıyordu.
# ============================================================================
DRIVE_TAHLIYE_ARAC = REPO / "tools" / "drive-tahliye.py"
DRIVE_TAHLIYE_ZAMAN_ASIMI = 1800


def drive_tahliye(kuru=False, argv=None, zaman_asimi=DRIVE_TAHLIYE_ZAMAN_ASIMI):
    """Döner: (log_satiri, hata_satiri|None). `argv` yalnız test enjeksiyonu."""
    try:
        if argv is None:
            argv = [sys.executable, str(DRIVE_TAHLIYE_ARAC)] + (["--kuru"] if kuru else [])
        r = subprocess.run(argv, capture_output=True, text=True, timeout=zaman_asimi)
        satirlar = [s for s in (r.stdout or "").splitlines() if s.startswith("DRIVE_TAHLIYE")]
        if not satirlar:
            hata = "DRIVE_TAHLIYE HATA=SATIR_YOK:rc=%d:%s" % (
                r.returncode, (r.stderr or "").strip()[-80:])
            return hata, hata
        satir = satirlar[-1]
        if r.returncode == 0 and "HUKUM=YESIL" in satir:
            return satir, None
        sinif = "KIRMIZI" if r.returncode == 1 else "OLCULEMEDI" if r.returncode == 2 else (
            "RC_%d" % r.returncode)
        return satir, "DRIVE_TAHLIYE HATA=%s:%s" % (sinif, satir[len("DRIVE_TAHLIYE "):])
    except Exception as hata:
        h = "DRIVE_TAHLIYE HATA=%s:%s" % (type(hata).__name__, str(hata)[:80])
        return h, h


# ============================================================================
# 🔧 MEKANİK KOL KENDİ BAŞLAR (13 Ara 2026, BaBa 06:4x hükmü · KraL)
# ----------------------------------------------------------------------------
# ÖLÇÜLEN BOŞLUK: spec 06:20'de doğuyor, mekanik kol (`isci.sh sonnet <ev>
# <spec> tamir`) ise BaBa'nın 09:00 teslim bloğu KraL'a ulaşıp bir oturum onu
# okuyunca koşuyordu — canlı kırmızı en az ~3 saat (makine kapalıysa günlerce)
# tamirsiz bekliyordu. Artık spec yazıldığı AN, BİLİNEN süzgecinden sonra CANLI
# kırmızı kalmışsa kol buradan, AYRIK oturumda (setsid) başlar. Yargı kolu
# (kutuya "TAMİRCİ <gün> <Ay> YARGI") DEĞİŞMEDİ: o KraL ana oturumunda kalır.
# Aday  = spec'in kırmızı bloğunda `→ CANLI` satırı; `ARDIL SÜRÜYOR` olan DEĞİL
#         (spec'in kendisi "hükmü bekle, ŞİMDİ TAMİR ETME" der).
# BİLİNEN (tetik DEĞİL; BaBa teslim kolu ile AYNI anlam):
#   ⓐ koşumun failure job kümesi TAM {"cron-nabzi"} (NABIZ sınıfı — uç kapısı
#      tools/serit-b-uc-kapisi.py ⓐ ile aynı küme; her gün CANLI görünen kronik);
#   ⓑ kutuda run no'su İŞARETLİ/BİLİNEN damgalı bir satırda geçiyor.
# Job kümesi ÖLÇÜLEMEZSE aday CANLI sayılır (tamire doğru fail-closed: gerçek
# kırmızıyı "bilinen" sanıp susturmak, boş bir tamir turundan pahalıdır).
# Aynı gün İKİNCİ kez başlamaz (işaret dosyası `<spec>.mekanik`).
# Satır: MEKANIK_KOL=BASLADI|ATLANDI|ENGEL … — ENGEL rc'yi 1'e yükseltir.
# ============================================================================
MEKANIK_MOTOR = "sonnet"
MEKANIK_ETIKET = "tamir"
ISCI_SH = Path(os.environ.get("_KRAL_SABAH_ISCI_SH")
               or (Path.home() / ".claude/cron/isci.sh"))
MEKANIK_LOG = Path.home() / ".claude/cron/kral-sabah-mekanik.log"
NABIZ_JOB_KUMESI = frozenset({"cron-nabzi"})
_KIRMIZI_SATIR_RE = re.compile(
    r"^- \[[^\]]+\] (?P<ad>.+?) · dal=(?P<dal>\S+) · sha=`[^`]*` · run (?P<run>\d+) → "
    r"(?P<seviye>.*)$")
_BILINEN_DAMGA_RE = re.compile(r"B[İI]L[İI]NEN|[İI][ŞS]ARETL[İI]")


def mekanik_adaylari(kirmizi_blok: str) -> list[tuple[str, str]]:
    """Spec kırmızı bloğundan (run_no, iş_akışı) — CANLI ve ardılı KOŞMAYAN (saf)."""
    adaylar = []
    for satir in (kirmizi_blok or "").splitlines():
        m = _KIRMIZI_SATIR_RE.match(satir.strip())
        if not m:
            continue
        seviye = m.group("seviye")
        if seviye.startswith("CANLI") and "ARDIL SÜRÜYOR" not in seviye:
            adaylar.append((m.group("run"), m.group("ad")))
    return adaylar


def _gh_job_kirmizilari(run_no: str):
    """run'ın failure job adları (frozenset) ya da None (ÖLÇÜLEMEDİ)."""
    yol, _ = gh_yolu()
    if yol is None:
        return None
    argv = [yol, "run", "view", str(run_no), "--json", "jobs"]
    slug = _repo_slug()
    if slug:
        argv += ["-R", slug]
    try:
        r = subprocess.run(argv, capture_output=True, text=True, timeout=20, cwd=str(REPO))
        if r.returncode != 0:
            return None
        import json
        joblar = json.loads(r.stdout or "{}").get("jobs") or []
        return frozenset(j.get("name") for j in joblar
                         if (j.get("conclusion") or "").lower() == "failure")
    except Exception:
        return None


def _kutuda_bilinen(run_no: str, kutu_txt) -> bool:
    if not kutu_txt:
        return False
    desen = re.compile(r"(?<!\d)%s(?!\d)" % re.escape(str(run_no)))
    return any(desen.search(s) and _BILINEN_DAMGA_RE.search(s)
               for s in kutu_txt.splitlines())


def _isci_baslat(spec_yolu: str):
    """isci.sh'i AYRIK oturumda başlatır; (pid, hata)."""
    if not ISCI_SH.is_file():
        return None, "ISCI_SH_YOK:%s" % ISCI_SH
    try:
        MEKANIK_LOG.parent.mkdir(parents=True, exist_ok=True)
        with open(MEKANIK_LOG, "a", encoding="utf-8") as log:
            log.write("=== %s MEKANIK_KOL spec=%s\n" % (
                dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), spec_yolu))
            log.flush()
            p = subprocess.Popen(
                [str(ISCI_SH), MEKANIK_MOTOR, str(REPO), str(spec_yolu), MEKANIK_ETIKET],
                stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                start_new_session=True, cwd=str(REPO))
        return p.pid, None
    except Exception as e:
        return None, "POPEN:%s:%s" % (type(e).__name__, str(e)[:80])


def mekanik_kol(spec_yolu, kirmizi_blok: str, *, ci_hukum: str, kuru: bool,
                fikstur: bool, spec_var: bool, kutu_txt=None,
                job_okuyucu=None, baslatici=None) -> tuple[str, bool]:
    """(satır, engel_mi). `job_okuyucu`/`baslatici` yalnız test enjeksiyonudur.

    Kapalı kipler (gerçek isci.sh BAŞLATILMAZ):
      `_KRAL_SABAH_MEKANIK_KAPALI` dolu → sebep=KAPALI (elle kapatma anahtarı);
      `_KRAL_SABAH_ROTASYON_KUTU` tanımlı → sebep=FIKSTUR (sabah-kabul bataryası
      aracı BAYRAKSIZ koşar — A2/A5; kum kutusu olmadan gerçek tamir turu doğardı.
      A12 drive-tahliye korumasıyla AYNI işaret, yeni bayrak değil).
    """
    if os.environ.get("_KRAL_SABAH_MEKANIK_KAPALI"):
        return "MEKANIK_KOL=ATLANDI sebep=KAPALI", False
    if kuru:
        return "MEKANIK_KOL=ATLANDI sebep=KURU", False
    # Not: `os.environ.get(...)` BİÇİMİ BURADA YAZILMAZ — sabah-kabul A12 o dizgeyi
    # drive-tahliye kum koşulunun TEKİL çapası olarak sayar (adet 2 → A12 OLCULEMEDI).
    if fikstur or "_KRAL_SABAH_ROTASYON_KUTU" in os.environ:
        return "MEKANIK_KOL=ATLANDI sebep=FIKSTUR", False
    if not spec_var or not spec_yolu or not Path(str(spec_yolu)).is_file():
        return "MEKANIK_KOL=ENGEL sebep=SPEC_YOK yol=%s" % spec_yolu, True
    if ci_hukum != "OK":
        return "MEKANIK_KOL=ENGEL sebep=CI_OLCULEMEDI (canli kirmizi bilinemedi)", True
    isaret = Path(str(spec_yolu) + ".mekanik")
    job_okuyucu = job_okuyucu or _gh_job_kirmizilari
    canli, bilinen, olculemedi = [], [], 0
    for run_no, ad in mekanik_adaylari(kirmizi_blok):
        if _kutuda_bilinen(run_no, kutu_txt):
            bilinen.append(run_no)
            continue
        kume = job_okuyucu(run_no)
        if kume is None:
            olculemedi += 1
            canli.append(run_no)
        elif kume == NABIZ_JOB_KUMESI:
            bilinen.append(run_no)
        else:
            canli.append(run_no)
    sayilar = "canli=%d bilinen=%d job_olculemedi=%d" % (len(canli), len(bilinen), olculemedi)
    if not canli:
        return "MEKANIK_KOL=ATLANDI sebep=CANLI_YOK %s" % sayilar, False
    if isaret.exists():
        return "MEKANIK_KOL=ATLANDI sebep=ZATEN_BASLADI isaret=%s %s" % (isaret, sayilar), False
    pid, hata = (baslatici or _isci_baslat)(str(spec_yolu))
    if pid is None:
        return "MEKANIK_KOL=ENGEL sebep=%s %s" % (hata, sayilar), True
    try:
        isaret.write_text("pid=%s runlar=%s\n" % (pid, ",".join(canli)), encoding="utf-8")
    except OSError as e:
        return ("MEKANIK_KOL=BASLADI pid=%s %s motor=%s runlar=%s (ISARET YAZILAMADI: %s)"
                % (pid, sayilar, MEKANIK_MOTOR, ",".join(canli), e)), True
    return ("MEKANIK_KOL=BASLADI pid=%s %s motor=%s runlar=%s"
            % (pid, sayilar, MEKANIK_MOTOR, ",".join(canli))), False


# ============================================================================
# 🔧 MEKANİK KOL KAYDI (BaBa hükmü 14 Ara 03:5x — bekçinin `KANIT_VAR_TAMIR_BORCU_YOK`
# kolunun TEK kaynağı). O günün spec'inin yanına `<spec>.mekanik-kol` dosyası:
#   TARIH=YYYY-MM-DD MEKANIK_KOL=… (mekanik_kol satırı birebir)
# BİLİNEN tanımı bekçide İKİNCİ KEZ yazılmaz: bekçi yalnız bu satırı okur.
# KAPALI / KURU / FIKSTUR koşumları KAYIT YAZMAZ (ölçüm yapmadılar; günün gerçek
# kaydını ezmesinler) — kayıt yoksa bekçi KIRMIZI kalır (fail-closed).
# ============================================================================
MEKANIK_KAYIT_EKI = ".mekanik-kol"
_KAYITSIZ_SEBEP_RE = re.compile(r"^MEKANIK_KOL=ATLANDI sebep=(KAPALI|KURU|FIKSTUR)\b")


def mekanik_kaydi_yaz(spec_yolu, tarih, satir: str) -> str | None:
    """Kayıt satırını yazar; döner: hata dizgesi ya da None (yazıldı/atlandı)."""
    if not spec_yolu or _KAYITSIZ_SEBEP_RE.match(satir or ""):
        return None
    yol = Path(str(spec_yolu) + MEKANIK_KAYIT_EKI)
    try:
        yol.write_text("TARIH=%s %s\n" % (tarih.isoformat(), satir), encoding="utf-8")
    except OSError as e:
        return "%s: %s" % (type(e).__name__, str(e)[:120])
    return None


def main() -> int:
    ap = argparse.ArgumentParser(description="KraL sabah spec'i")
    ap.add_argument("--kuru", action="store_true", help="dosya yazma, yalnız özet bas")
    ap.add_argument("--kendini-test", action="store_true", help="iç sağlık + çapraz ortam (A1)")
    ap.add_argument("--ortam-testi", action="store_true",
                    help="modülü yükler, tek satır ortam raporu basar (çapraz ölçüm hedefi)")
    ap.add_argument("--spec-dizin", default=None,
                    help="spec'in yazılacağı dizin (A3 fikstürü; varsayılan ~/.claude/cron/tamirci-spec)")
    ap.add_argument("--asgari", nargs="?", const="", default=None, metavar="YOL",
                    help="verilen dosyanın (varsayılan: bu betik) asgari sürümünü TÜRETİP basar")
    args = ap.parse_args()

    # --- --asgari: türetme kolunun FİKSTÜRE UYGULANABİLİR yüzü. Bir 3.10
    #     yorumlayıcısı olmadan da "bu kaynak 3.10 ister" hükmü ölçülebilsin
    #     diye ayrı bayrak; ORTAM kolundan ÖNCE, çünkü uyumsuz kaynağı da
    #     ölçebilmeli. ---
    if args.asgari is not None:
        hedef = args.asgari or str(BU_BETIK)
        surum, kanit, sebep = asgari_surum_turet(yol=hedef)
        uyum = "HAYIR" if surum is None else (
            "EVET" if sys.version_info[:2] >= surum else "HAYIR")
        en = None if surum is None else max(k[0] for k in kanit) if kanit else surum
        if sebep:
            kaynak_alani = sebep.replace(" ", "_")
        elif not kanit:
            kaynak_alani = "TABAN_%d.%d(surum-kapili_sozdizimi_YOK)" % _SURUM_TABANI
        else:
            etiket, satir = [(k[1], k[2]) for k in kanit if k[0] == en][0]
            kaynak_alani = "%s@satir%d" % (etiket.replace(" ", "_"), satir)
        print("ASGARI_TURETME hedef=%s ASGARI=%s ASGARI_KAYNAK=%s kanit=%d UYUM=%s" % (
            hedef, asgari_dizgesi(surum), kaynak_alani, len(kanit), uyum))
        for s, etiket, satir in sorted(kanit, reverse=True):
            print("  KANIT %d.%d  %-52s satir=%d" % (s[0], s[1], etiket, satir))
        return 0 if uyum == "EVET" else 3

    # --- ① ORTAM: her koşumun İLK satırı; uyumsuzluk ADIYLA basılır ---
    print(ortam_satiri())
    if not ortam_uyumlu():
        print("ORTAM_UYUMSUZ: bu araç en az Python %s ister, koşum %s ile yapıldı "
              "(kaynak: %s). SESSIZ COKME YERINE ADIYLA DURDUM." % (
                  asgari_dizgesi(), surum_dizgesi(), asgari_kaynagi()), file=sys.stderr)
        return 3

    # --- --ortam-testi: çapraz ölçümün HEDEFİ. Modül YÜKLENDİ (annotation'lar
    #     dahil), argparse koştu; bugünkü arıza bu noktaya gelmeden düşerdi. ---
    if args.ortam_testi:
        print("ORTAM_TESTI=OK")
        return 0

    # --- 🔴 KUTU ROTASYONU: spec girdileri okunmadan ÖNCE (BaBa 4 Eki, madde 2) ---
    rotasyon_satiri, rotasyon_olculemedi = kutu_rotasyonu(
        kuru=bool(args.kuru or args.kendini_test), fikstur=args.spec_dizin is not None)
    print(rotasyon_satiri)

    # --- 🔴 DİSK SÜPÜRME: rotasyondan SONRA, kaynaktan bağımsız (BaBa 11:0x
    #     madde A b/c). `--kuru`, `--kendini-test` ve fikstür (`--spec-dizin`)
    #     koşumlarında sayım YAPILIR ama silme YAPILMAZ (kuru=True) — rotasyonla
    #     AYNI kural: test koşumu gerçek HOME'da silmez. Hata `DISK_SUPURME HATA=`
    #     ile basılır ve rc'yi değiştirmez. ---
    disk_kuru = bool(args.kuru or args.kendini_test or args.spec_dizin is not None)
    disk_satiri = disk_supurme(kuru=disk_kuru)
    print(disk_satiri)
    drive_atla = bool(args.kendini_test or args.spec_dizin is not None
                      or os.environ.get("_KRAL_SABAH_ROTASYON_KUTU"))
    if drive_atla:
        drive_hata_satiri = None
        print("DRIVE_TAHLIYE ATLANDI=fikstur")
    else:
        drive_satiri, drive_hata_satiri = drive_tahliye(kuru=bool(args.kuru))
        print(drive_satiri)
        if drive_hata_satiri and drive_hata_satiri != drive_satiri:
            print(drive_hata_satiri)

    # --- girdi okuma (fail-loud) ---
    kutu_txt = oku_yol(KUTU)
    kalem_txt = oku_yol(KALEMLER)
    devam_txt = oku_yol(DEVAM)
    okunabilir = {"kutu": kutu_txt is not None, "kalemler": kalem_txt is not None,
                  "devam": devam_txt is not None}

    # --- toplama ---
    try:
        kalemler, kalem_n = acik_kalemleri_topla(kalem_txt)
    except RuntimeError:
        # 🔴 K382: bolucu yoksa hal OLCULEMEDI'dir, "kalem yok" DEGIL.
        # `okunabilir["kalemler"]=False` mevcut OLCULEMEDI kolunu atesler.
        kalemler, kalem_n = [], 0
        okunabilir["kalemler"] = False
    ci_hukum, kirmizi_blok, kirmizi_n, gh_kaynak = bugunun_kirmizilari()
    dal_blok, dal_n, dallar = merge_kuyrugu()
    kutu_blok, kutu_n = kutuda_yeni(kutu_txt)
    devam_blok = devam_ozet(devam_txt)

    # 🔴 K333: hüküm BİTİ okunur, dizge ARANMAZ. Eskiden burada
    # `kirmizi_blok.startswith("CI=OLCULEMEDI")` vardı: hükmü metnin şeklinden
    # türetiyordu. Metin bir gün değişse hüküm SESSİZCE tersine dönerdi
    # ([[isci-yesil-tablo-ic-olcumu-bosaltir]] sınıfı: iddianın ADI durur, ölçümü boşalır).
    okunabilir["gh"] = (ci_hukum == "OK")
    okunabilir["git"] = not dal_blok.startswith("DAL=OLCULEMEDI")

    # --- spec inşası (FRENSİZ — sınır verilmedi, A9-0 davranış korunur) ---
    bugun = dt.date.today()
    spec = build_spec(bugun, kalemler, kirmizi_blok, dal_blok, kutu_blok, devam_blok,
                      kirmizi_n, dal_n, kutu_n, okunabilir,
                      ci_hukum=ci_hukum, gh_kaynak=gh_kaynak,
                      dallar=dallar, rotasyon_satiri=rotasyon_satiri,
                      drive_hata_satiri=drive_hata_satiri)

    # ============================================================================
    # 🔴 TAVAN FRENİ (KRA-L-TamirciTavan-10Eyl): tavanı aşan spec KAYIPSIZ kırpılır.
    # Koşul: `--kuru` ve `--kendini-test` koşumlarında fren UYGULANMAZ (bunlar
    # sağlık/fikstür koşumları; kanıt üretmez — A2 uyumu). Yalnız GERÇEK üretim
    # koşumunda (`kuru=False`) tavan kontrol edilir.
    # ============================================================================
    kuru = bool(args.kuru or args.kendini_test)
    ek_yolu = None
    tavan_olcum = {"kirpildi": False, "tam_kar": len(spec), "son_kar": len(spec),
                   "tavan": SPEC_TAVANI, "sinir_kalem": None, "sinir_dal": None,
                   "sinir_devam_kar": None, "kirpilan_kalem": 0, "kirpilan_dal": 0,
                   "son_emniyet": False}
    if not kuru:
        # Ek dosya yolu = spec'in yanına (--spec-dizin'e saygılı)
        spec_dizin_eff = Path(args.spec_dizin) if args.spec_dizin else SPEC_DIR
        ek_yolu = str(spec_dizin_eff / "KraL-Tamirci-{}-TAM.md".format(
            bugun.strftime("%Y%m%d")))

        def _uret(sk, sd, skr):
            return build_spec(bugun, kalemler, kirmizi_blok, dal_blok, kutu_blok,
                              devam_blok, kirmizi_n, dal_n, kutu_n, okunabilir,
                              ci_hukum=ci_hukum, gh_kaynak=gh_kaynak,
                              dallar=dallar, sinir_kalem=sk, sinir_dal=sd,
                              sinir_devam_kar=skr, ek_yolu=ek_yolu,
                              rotasyon_satiri=rotasyon_satiri,
                              drive_hata_satiri=drive_hata_satiri)

        yeni_spec, ek_metin, tavan_olcum = tavana_indir(_uret, spec, ek_yolu)
        # İşaretçi bloğu `tavana_indir` İÇİNDE yerleştirildi (kapının menzili);
        # burada yalnız döndürülen metni devralıyoruz + ek dosya yazımını
        # yönetiyoruz. İKİNCİ KOPYA YOK — metinde işaretçi 1 kez görünür.
        spec = yeni_spec
        if tavan_olcum["kirpildi"]:
            # EK DOSYA yaz (kırpma öncesi TAM metin). Hata spec üretimini ÇÖKERTMEZ;
            # işaretçiye `(EK YAZILAMADI: <ad>)` eklenir ve `rc = max(rc, 1)`.
            try:
                Path(ek_yolu).parent.mkdir(parents=True, exist_ok=True)
                Path(ek_yolu).write_text(ek_metin, encoding="utf-8")
            except Exception as e:
                ek_hatasi = "%s: %s" % (type(e).__name__, str(e)[:80])
                # İşaretçide yolu güncelle: yazılamadı notu
                spec = spec.replace(
                    ek_yolu, "%s (EK YAZILAMADI: %s)" % (ek_yolu, ek_hatasi))
                rc = max(rc, 1)
        else:
            ek_yolu = None  # kırpma yoksa alan YOK

    # --- fail-loud: KALEMLER okunamadıysa ---
    rc = 0
    if not okunabilir["kalemler"]:
        rc = 1

    # 🔴 K333 fail-loud: CI ölçülemediyse koşum SESSİZ YEŞİL DÖNEMEZ. `OLCULEMEDI`
    # bir "temiz" hâli DEĞİLDİR ([[olculemedi-bypass-degil-menzil-daraltmasi]]);
    # cron log'unda rc=0 görmek tam da bugünkü arızanın gizlenme biçimiydi.
    if ci_hukum != "OK":
        rc = max(rc, 1)

    # 🔴 Rotasyon düştüyse spec YİNE yazılır, ama koşum sessiz yeşil dönemez.
    if rotasyon_olculemedi:
        rc = max(rc, 1)

    # --- yazma ---
    # `--kendini-test` YAZMAZ (27 Ağu): sağlık kontrolünün yan etkisi günün
    # kanıtını üretmek olmamalı — aksi halde A2 ("gerçek koşum spec üretiyor")
    # kabulü kendi test koşumuyla YEŞİLE boyanırdı.
    hedef, yazim_hatasi = spec_yaz(spec, bugun, kuru=kuru, spec_dizin=args.spec_dizin)
    sabah_spec_alan = "KURU" if kuru else str(hedef)

    # --- çıktı: tek özet satırı ---
    # 🔴 K333: `KIRMIZI=` alanı ölçülemeyen hâlde ARTIK `0` BASMAZ. Eski satır
    # "ölçemedim" ile "bugün kırmızı yok"u aynı sayıya çöktürüyordu; log'a bakan
    # (insan ya da kol) ikisini ayırt edemiyordu. `CI_HUKUM` ve `GH_YOL` alanları
    # ölçümün KENDİSİNİ görünür kılar — yönlendirilmiş koşum gerçek sanılmasın.
    # 🔴 KRA-L-TamirciTavan-10Eyl: `KARAKTER=` ve `TAVAN=` alanları SONA eklenir;
    # mevcut alan sırası DEĞİŞMEZ.
    tavan_alan = "KIRPILMADI" if not tavan_olcum["kirpildi"] else (
        "KIRPILDI:tam=%d,ek=%s" % (tavan_olcum["tam_kar"], ek_yolu or "-"))
    print("SABAH_SPEC={} KALEM={} KIRMIZI={} CI_HUKUM={} GH_YOL={} DAL={} KUTU_YENI={} rc={} KARAKTER={} TAVAN={}".format(
        sabah_spec_alan, kalem_n,
        ("OLCULEMEDI" if kirmizi_n is None else kirmizi_n),
        ci_hukum, gh_kaynak, dal_n, kutu_n, rc,
        len(spec), tavan_alan
    ))

    # --- ③ SONUÇ KOLU: rc'den BAĞIMSIZ, diskten ölçer ---
    sonuc_satiri, sonuc_kirmizi = sonuc_kolu(hedef, kuru, yazim_hatasi)
    print(sonuc_satiri)
    if sonuc_kirmizi:
        rc = max(rc, 1)

    # --- 🔧 MEKANİK KOL: spec diskteyse ve BİLİNEN dışı CANLI kırmızı varsa başlar ---
    mekanik_satiri, mekanik_engel = mekanik_kol(
        hedef, kirmizi_blok, ci_hukum=ci_hukum, kuru=kuru,
        fikstur=args.spec_dizin is not None, spec_var=not sonuc_kirmizi,
        kutu_txt=kutu_txt)
    print(mekanik_satiri)
    if mekanik_engel:
        rc = max(rc, 1)
    kayit_hatasi = mekanik_kaydi_yaz(hedef, bugun, mekanik_satiri)
    if kayit_hatasi:
        print("MEKANIK_KAYIT=YAZILAMADI %s" % kayit_hatasi)
        rc = max(rc, 1)

    # --- ② kendini-test: ÇAPRAZ ORTAM ÖLÇÜMÜ + iç sağlık ---
    if args.kendini_test:
        ek = []
        ek.append("KENDINI_TEST: KUTU={} KALEMLER={} DEVAM={} GH={} GIT={}".format(
            "OK" if okunabilir["kutu"] else "OLCULEMEDI",
            "OK" if okunabilir["kalemler"] else "OLCULEMEDI",
            "OK" if okunabilir["devam"] else "OLCULEMEDI",
            "OK" if okunabilir["gh"] else "OLCULEMEDI",
            "OK" if okunabilir["git"] else "OLCULEMEDI",
        ))
        ek.append("KENDINI_TEST: KALEM_ADET_OKUMA={}".format("VAR" if kalem_txt is not None else "YOK"))
        ek.append("KENDINI_TEST: SPEC_BASLIK='# KraL-Tamirci-{}'".format(bugun.isoformat()))
        ek.append("KENDINI_TEST: SPEC_UZUNLUK={}".format(len(spec)))
        print("\n".join(ek))

        hukum, satirlar = capraz_ortam_olc()
        print("\n".join(satirlar))
        print("KENDINI_TEST: CAPRAZ_ORTAM=%s" % hukum)
        if hukum != "GECTI":
            rc = max(rc, 1)
        return rc

    return rc


if __name__ == "__main__":
    sys.exit(main())
