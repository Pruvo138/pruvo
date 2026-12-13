#!/usr/bin/env python3
"""SERIT B UCU KAPISI — merge edilen SHA'nin SERIT B kosumu var mi?

Olculen ariza (10 Eki 2026): dal SERIT B kosumu `38029942603` headSha `9d2aa8e8` iken
dal ucu `aec9b6e2` idi (2 dosya fark) — "yesil SERIT B" merge'e yetiyor sanildi, ama
yesil olan SHA merge edilen SHA degildi. Bu kapi o boslugu kapatir.

Kullanim: python3 tools/serit-b-uc-kapisi.py <dal> <run_id>

Hukum (tek satir, jetonlar ayrik):
  SERIT_UC=ESIT run=<id> sha=<12>          rc 0 — headSha == origin/<dal> ucu
                                                  ∧ headBranch == dal ∧ completed ∧ success
                                                  ∧ workflowName == nobet.yml `name:`
  SERIT_UC=RED sebep=<...>                 rc 1 — is-akisi-farkli | dal-farkli | bayat-sha
                                                  | surmekte | basarisiz
  SERIT_UC=OLCULEMEDI sebep=<...>          rc 2 — gh/git hatasi; ASLA sessiz yesil

Kontrol sirasi: is-akisi → dal → sha → durum → sonuc. SHA, durumdan ONCE: bayat bir
kosumun sonucu ne olursa olsun bu dal ucu icin hukum tasimaz.

PARITE SATIRI (21 Eki 2026, BaBa 22:4x): ESIT'ten sonra ikinci satir TEST 5'in
(`hijyen-a3` logundaki `PARITE_TEST5=` jetonu, tools/filament-test.py) hukmunu tasir:
  SERIT_PARITE=GECTI
  SERIT_PARITE=OLCULEMEDI sebep=<yayin-kuyrugu|diger|jeton-yok|log-okunamadi> kapanis=deploy-nobeti
OLCULEMEDI parite kabulu DEGILDIR: merge-kapisi §5 geregi deploy nobetinde kapanir,
kapanmadan sonraki merge YOK. rc DEGISMEZ (ESIT = 0): RED donseydi merge Pages kuyrugunu
beklerdi, yani TEK DENEME'nin kaldirdigi bekleme merge'e tasinirdi. Okunamayan log
YESIL sayilmaz (OLCULEMEDI).

NABIZ SINIFI (1 Ara 2026, BaBa 23:1x — ①(b) hükmü; emsali PARITE satırı):
`conclusion == "failure"` iken (is-akisi/dal/sha/completed kontrolleri AYNEN önce) şu DÖRT
şart BİRLİKTE tutulursa ESIT'in ARDINDAN ikinci satırda TESLİM ekseni bildirilir:
  SERIT_NABIZ=KIRMIZI sebep=teslim kapanis=main-nobeti
  ⓐ dal koşumunun failure olan job kümesi TAM {"cron-nabzi"};
  ⓑ `cron-nabzi` job logu: `exit code 1` VAR (rc=2 OLCULEMEDI → RED) ve `SONUC: 🔴 ALARM`
     satırındaki `DUSEN KOL:` listesi BOŞ DEĞİL, eksen kodları {A0, A3, A5} içinde
     (A4/A1/A2 = paket/başka ekseni → bu sınıfa GİRMEZ → RED);
  ⓒ origin/main'in son tamamlanan nobet.yml koşumunda da failure kümesi TAM {"cron-nabzi"}
     (main yeşilse dalın kırmızısı dalındır → RED);
  ⓓ dal farkı cron çapasına dokunmamış: d1-uzlastirici.yml · paket-tazelik-alarmi.yml ·
     tools/cron-nabiz-kapisi.py değişmemiş · `on:`/`schedule:`/`cron:` satırı değişmemiş ·
     nobet.yml `cron-nabzi` job bloğuna düşen hunk 0.
Biri tutmazsa ya da ÖLÇÜLEMEZSE (gh/git hatası, log okunamadı, jeton yok) çıktı AYNEN
`SERIT_UC=RED sebep=basarisiz` rc 1 olur; hangi şartın düştüğü stderr'e yazılır.
Satır 3 mevcut PARITE satırıdır; rc DEĞİŞMEZ (ESIT = 0).

A4 "elle" ALT HALI (3 Ara 2026, BaBa 11:3x ⓐ′ hükmü): ⓑ'in izinli kümesi {A0,A3,A5}
genişler → {A0,A3,A5,A4}. A4 listede YOKSA davranış VE çıktı AYNEN (eski NABIZ satırı).
A4 listede VARSA ⓑ1 ve ⓑ2 BİRLİKTE tutmalı:
  ⓑ1 `cron-nabzi` logundaki `🔴 A4 PAKET ->` satırı A4_SABLON["elle"] halidir —
     eşleşme regex'i ŞABLONDAN TÜRETİLİR (tools/cron-nabiz-kapisi.py importlib ile
     yüklenir; metin KOPYALANMAZ). `bayat`/`yok` hali → RED.
  ⓑ2 satırdaki damga yaşı (ilk %.1f) + cron-nabzi job'ının completedAt'inden kapı
     anına geçen saat ≤ PAKET_BAYATLIK_TAVAN_SAAT (sabit aynı modülden; 9 yazılmaz).
Biri tutmaz/ölçülemezse AYNEN `SERIT_UC=RED sebep=basarisiz`. Tutarsa:
  SERIT_NABIZ=KIRMIZI sebep=teslim+elle-olcum kapanis=main-nobeti elle_kosum=<koşum no> yas_saat=<toplam>
ⓐ ⓒ ⓓ DEĞİŞMEZ; A1/A2 ve diğer kodlar RED kalır.

SAHTE IKILI (3 Ara 2026, ArTisT 08:2x ④): `PRUVO_SERIT_GH` / `PRUVO_SERIT_GIT` YALNIZ
test içindir. Değişkenlerden biri set ise kapının bastığı HER hüküm satırı `TEST `
önekiyle başlar ve stderr'e `SAHTE_IKILI=<yol>` yazılır; rc anlamı AYNI kalır.
Gerçek çağrıda (değişken yok) çıktı AYNEN bugünkü gibi.

Test icin `PRUVO_SERIT_GH` / `PRUVO_SERIT_GIT` sahte ikiliye yonlendirir (ag YOK).
"""
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NOBET_YML = os.path.join(KOK, ".github", "workflows", "nobet.yml")
REPO = "Pruvo138/pruvo"
GH = os.environ.get("PRUVO_SERIT_GH", "gh")
GIT = os.environ.get("PRUVO_SERIT_GIT", "git")

# 🔴 SAHTE IKILI DELIGI (3 Ara 2026, ArTisT 08:2x ④ — "PRUVO_SERIT_GH ile gercek gh'a
# dolanmayi not etti"): bu iki degisken YALNIZ test icindir; bir isci gercek gh yerine
# sahte ikili koyup ESIT URETEBILIR. Kural: degiskenlerden biri set ise kapinin bastigi
# HER hukum satiri `TEST ` onekiyle baslar ve stderr'e `SAHTE_IKILI=<yol>` yazilir.
# rc ANLAMI AYNI kalir; gercek cagri (degisken yok) cikti AYNEN bugunku gibi.
SAHTE_IKALI = bool(os.environ.get("PRUVO_SERIT_GH") or os.environ.get("PRUVO_SERIT_GIT"))


def hk(satir):
    """Hukum satiri basar: sahte ikili ile kosulduysa `TEST ` oneki ONCE gelir."""
    if SAHTE_IKALI:
        print("TEST " + satir)
    else:
        print(satir)


def sahte_ikali_bildir():
    """stderr'e `SAHTE_IKALI=<yol>` (sahte ikili ile kosulduysa)."""
    if not SAHTE_IKALI:
        return
    for v in ("PRUVO_SERIT_GH", "PRUVO_SERIT_GIT"):
        yol = os.environ.get(v)
        if yol:
            print("SAHTE_IKILI=%s" % yol, file=sys.stderr)


def olculemedi(sebep):
    hk(f"SERIT_UC=OLCULEMEDI sebep={sebep}")
    return 2


def red(sebep, ayrinti):
    hk(f"SERIT_UC=RED sebep={sebep}")
    print(f"  {ayrinti}", file=sys.stderr)
    return 1


def is_akisi_adi():
    """nobet.yml'nin ust duzey `name:` degeri (tek kaynak; elle kopyalanmaz)."""
    try:
        with open(NOBET_YML, encoding="utf-8") as f:
            for satir in f:
                m = re.match(r"^name:\s*(.+?)\s*$", satir)
                if m:
                    ad = m.group(1)
                    if len(ad) >= 2 and ad[0] == ad[-1] and ad[0] in "\"'":
                        ad = ad[1:-1]
                    return ad
    except OSError:
        return None
    return None


def kos(argv):
    # gh JSON'undaki databaseId TAMSAYIDIR; argv'ye int girerse Popen TypeError atar
    # ve kapi jetonsuz cokerdi (2 Ara 2026 kosum 46851277672).
    argv = [str(a) for a in argv]
    try:
        p = subprocess.run(argv, capture_output=True, text=True, timeout=120, cwd=KOK)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if p.returncode != 0:
        return None
    return p.stdout


PARITE_JOB = "hijyen-a3"
# 🔴 SATIRA SABITLI (26 Eki 2026, KraL halef-62 — OLCULDU, SERIT B 40245275387): ayni job'daki
# "KOD-SENKRON kabul" adimi (`filament-test.py --parite-eslem-testi`) fikstur ETIKETI olarak
# `... jetonu: PARITE_TEST5=OLCULEMEDI sebep=yayin-kuyrugu` basar. Sabitsiz findall o etiketi
# GERCEK TEST 5 hukmu sandi: TEST 5 `PARITE_TEST5=GECTI` iken uc kapisi "yayin-kuyrugu borcu"
# dedi. Jeton yalniz KENDI satirinda sayilir: [zaman damgasi + bosluk] + jeton + satir sonu.
PARITE_JETON = re.compile(r"^(?:\S+ )?PARITE_TEST5=(GECTI|KIRMIZI|OLCULEMEDI)"
                          r"(?: sebep=([a-z0-9-]+))?[^\S\n]*$", re.M)


def parite_satiri(run_id):
    """TEST 5 hukmu: hijyen-a3 logundaki PARITE_TEST5 jetonu. GECTI disi her hal borctur."""
    borc = "SERIT_PARITE=OLCULEMEDI sebep=%s kapanis=deploy-nobeti"
    cikti = kos([GH, "run", "view", run_id, "--repo", REPO, "--json", "jobs"])
    try:
        joblar = json.loads(cikti)["jobs"] if cikti is not None else None
        job_id = next((j["databaseId"] for j in joblar or []
                       if j.get("name") == PARITE_JOB), None)
    except (ValueError, KeyError, TypeError):
        job_id = None
    log = kos([GH, "api", f"repos/{REPO}/actions/jobs/{job_id}/logs"]) if job_id else None
    if log is None:
        return borc % "log-okunamadi"
    jetonlar = PARITE_JETON.findall(log)
    if not jetonlar:
        return borc % "jeton-yok"
    if all(h == "GECTI" for h, _ in jetonlar):
        return "SERIT_PARITE=GECTI"
    kotu = next((h, s) for h, s in jetonlar if h != "GECTI")
    return borc % (kotu[1] or kotu[0].lower())


# ── NABIZ SINIFI (1 Ara 2026, BaBa 23:1x) ────────────────────────────────────
# KAYNAK: BaBa hükmü ①(b) — `serit-b-uc-kapisi.py` dar NABIZ sınıfı. Kapı bugün
# failure'da YALNIZ `red("basarisiz")` döner; bu sınıf dört şart BİRLİKTE tutarsa
# ESIT + `SERIT_NABIZ=KIRMIZI sebep=teslim kapanis=main-nobeti` verir (rc 0).
# KAPSAM DAR: dört şarttan biri tutmazsa/ölçülemezse çıktı AYNEN RED kalır.
NABIZ_JOB = "cron-nabzi"
NABIZ_SATIR = "SERIT_NABIZ=KIRMIZI sebep=teslim kapanis=main-nobeti"
# A4 "elle" alt hali: teslim ekseni elle ölçümle de kapanır (koşum no + toplam yaş).
NABIZ_SATIR_A4 = ("SERIT_NABIZ=KIRMIZI sebep=teslim+elle-olcum kapanis=main-nobeti"
                  " elle_kosum=%s yas_saat=%.1f")
# Teslim ekseni: A0 (damga/sessizlik) · A3 (cron teslimi) · A5 (pencere sayimi).
# A1/A2 = baska eksenler: bu sinifa GIRMEZ (RED kalir). A4 = PAKET bayatligi: 3 Ara
# 2026'da "elle" ALT HALI ile bu sinifa GIRER (yalniz ⓑ1 elle eslesmesi + ⓑ2 yas
# tavani tutarsa; aksi RED).
IZINLI_EKSENLER = ("A0", "A3", "A5")
# GitHub log satiri: '<ISO damga>Z SONUC: ...' (damgasiz yerel kosum da kabul)
SONUC_SATIRI = re.compile(r"^(?:\S+Z )?SONUC: ")
KRON_CAPASI = (".github/workflows/d1-uzlastirici.yml",
               ".github/workflows/paket-tazelik-alarmi.yml",
               "tools/cron-nabiz-kapisi.py")
EXIT_KOD = re.compile(r"exit code\s+(\d+)")
HUNK_BAS = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@")
KRON_ONERI = ("on:", "schedule:", "- cron:", "cron:")

# ── A4 "elle" ALT HALI (3 Ara 2026, BaBa 11:3x ⓐ′) ─────────────────────────────
# ⓑ'in izinli kumesi {A0,A3,A5} genişler → {A0,A3,A5,A4}. A4 listede YOKSA davranış ve
# çıktı AYNEN (eski NABIZ satırı). A4 listede VARSA ⓑ1 (elle eşleşmesi) ve ⓑ2 (yaş
# tavanı) BİRLİKTE tutmalı; biri tutmaz/ölçülemezse AYNEN RED.
A4_EKSEN = "A4"
# GitHub log satırı: '<ISO damga>Z   🔴 A4 PAKET -> ...' (rapor(): "  " + satır)
A4_SATIR_BAS = re.compile(r"^(?:\S+Z )?\s*🔴 A4 PAKET -> ")
CRON_NABIZ_YOL = os.path.join(KOK, "tools", "cron-nabiz-kapisi.py")
# A4_SABLON["elle"] içindeki yer tutucular sırayla: %.1f (yaş) · %s (koşum no) · %d.
YER_TUTUCU = re.compile(r"%%|%\.\df|%s|%d")


def _sablon_regexi(sablon):
    """A4_SABLON["elle"] → regex. YER TUTUCU TÜRETİLİR: %.1f → sayı grubu · %s → (.+?) ·
    %d → (\\d+) · %% → % · GERİ KALAN re.escape. Metin KOPYALANMAZ."""
    def degis(m):
        t = m.group(0)
        if t == "%%":
            return "%"
        if t == "%.1f":
            return r"([0-9]+\.[0-9]+)"
        if t == "%s":
            return r"(.+?)"
        return r"(\d+)"

    parcalar = []
    son = 0
    for m in YER_TUTUCU.finditer(sablon):
        parcalar.append(re.escape(sablon[son:m.start()]))
        parcalar.append(degis(m))
        son = m.end()
    parcalar.append(re.escape(sablon[son:]))
    return re.compile("".join(parcalar))


# ── A4 "elle" + ✔ TEYIT EKİ (13 Ara 2026, KraL — ÖLÇÜLEN HOL) ───────────────────
# ÖLÇÜLDÜ: 7. birleşim SERIT B 49019220247 (12 Ara 22:12Z) cron-nabzi A4 satırı
# A4_SABLON["elle"] halinin AYNISI + sonuna `_duzeltme_notu` ✔ KIRMIZI TEYITLI eki
# (K430, 3 Eki). fullmatch eki tanımadığı için kapı `sart-b:a4-elle-degil` dedi; test
# fikstürü eki taşımadığı için (E1) bu hol 3 Ara'dan beri GÖRÜNMEZDİ. Ek, kırmızının iki
# bağımsız gözlemle TEYİT edildiğini söyler (hal değişmez: hâlâ elle). YALNIZ ✔ TEYITLI
# eki kabul edilir; metni KOPYALANMAZ — cron-nabiz-kapisi.py `_duzeltme_notu`'ndan
# nöbetçi değerlerle TÜRETİLİR. Türetilemezse ek kabul EDİLMEZ (eski davranış, fail-closed).
TEYIT_NOBETCI = ("\x00A\x00", "\x00B\x00", "\x00C\x00")


def _teyit_eki_deseni(mod):
    """`_duzeltme_notu`'nun ✔ TEYITLI eki → regex deseni ('' = türetilemedi, ek YOK)."""
    try:
        a, b, c = TEYIT_NOBETCI
        ek = mod._duzeltme_notu({"teyit": {"sinif": "dogrulandi", "beyan": a,
                                            "en_yeni_metin": b, "deneme": c}}, None)
    except Exception:
        return ""
    if not isinstance(ek, str) or not all(n in ek for n in TEYIT_NOBETCI):
        return ""
    parcalar = re.split("|".join(re.escape(n) for n in TEYIT_NOBETCI), ek)
    return "(?:.+?)".join(re.escape(p) for p in parcalar)


def _cron_nabiz_modulu():
    """tools/cron-nabiz-kapisi.py'yi importlib ile yükler (TEK KAYNAK: A4_SABLON +
    PAKET_BAYATLIK_TAVAN_SAAT)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("cron_nabiz_kapisi", CRON_NABIZ_YOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _a4_tavan(mod):
    """PAKET_BAYATLIK_TAVAN_SAAT — sabit cron-nabiz-kapisi.py'den (9 YAZILMAZ)."""
    return mod.PAKET_BAYATLIK_TAVAN_SAAT


def _iso_ayir(ts):
    """ISO damga metnini datetime'e çevirir (okunamazsa None)."""
    if not isinstance(ts, str) or not ts.strip():
        return None
    s = ts.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        d = datetime.fromisoformat(s)
    except ValueError:
        return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    return d


def _a4_elle_satiri(log, sablon_re):
    """(ok, yas, kosum, sebep) — logdaki `🔴 A4 PAKET ->` satırı 'elle' hali mi?

    Birden çok A4 satırı varsa SONUNCU alınır: cron-nabzi logunda kendini-test adımı
    önce, GERÇEK rapor sonra yazılır (`SONUC:` satırında aynı kural uygulanır)."""
    aday = None
    for satir in log.splitlines():
        m = A4_SATIR_BAS.match(satir)
        if m:
            aday = satir[m.end():]
    if aday is None:
        return False, 0.0, "", "a4-satiri-yok"
    mm = sablon_re.fullmatch(aday)
    if mm is None:
        return False, 0.0, "", "a4-elle-degil"
    return True, float(mm.group(1)), mm.group(2), ""


def _a4_job_completed_at(job_id):
    """(iso_metni, sebep) — cron-nabzi job'ının completed_at damgası (GitHub REST)."""
    meta = kos([GH, "api", f"repos/{REPO}/actions/jobs/{job_id}"])
    if meta is None:
        return None, "a4-job-meta-okunamadi"
    try:
        return json.loads(meta)["completed_at"], ""
    except (ValueError, KeyError, TypeError):
        return None, "a4-completed-at-yok"


def _a4_kosullari(log, job_id):
    """(ok, sebep, kosum, toplam_yas) — ⓑ1 (elle eşleşmesi) + ⓑ2 (yaş tavanı).

    Şablon VE tavan `tools/cron-nabiz-kapisi.py`'den gelir (importlib) — metin/sabit
    KOPYALANMAZ. ⓑ2: satırdaki damga yaşı + job'ın completedAt'inden kapı anına geçen
    saat ≤ tavan. Saat kayması (completedAt > şimdi) ölçüm hatasıdır: 0 (EN KÖTÜ YANLI
    YÖN) kabul edilir — yaş zaten logdan gelir."""
    try:
        mod = _cron_nabiz_modulu()
        sablon = mod.A4_SABLON["elle"]
        tavan = _a4_tavan(mod)
    except Exception:
        return False, "a4-sablon-okunamadi", "", 0.0
    sablon_re = _sablon_regexi(sablon)
    ek = _teyit_eki_deseni(mod)
    if ek:
        sablon_re = re.compile(sablon_re.pattern + "(?:" + ek + ")?")
    ok, yas, kosum, sebep = _a4_elle_satiri(log, sablon_re)
    if not ok:
        return False, sebep, "", 0.0
    tamam, sebep = _a4_job_completed_at(job_id)
    if tamam is None:
        return False, sebep, "", 0.0
    dt = _iso_ayir(tamam)
    if dt is None:
        return False, "a4-completed-at-okunamadi", "", 0.0
    gecen = max(0.0, (datetime.now(timezone.utc) - dt).total_seconds() / 3600.0)
    toplam = yas + gecen
    if toplam > tavan:
        return False, "a4-yas-tavan", "", 0.0
    return True, "", kosum, toplam


def _gh_joblar(run_id):
    """gh run view <id> --json jobs -> (joblar, hata). hata bos ise joblar doludur."""
    cikti = kos([GH, "run", "view", run_id, "--repo", REPO, "--json", "jobs"])
    if cikti is None:
        return None, "gh-jobs"
    try:
        joblar = json.loads(cikti)["jobs"]
    except (ValueError, KeyError, TypeError):
        return None, "gh-jobs-json"
    if not isinstance(joblar, list):
        return None, "gh-jobs-json"
    return joblar, ""


def _kirmizi_adlar(joblar):
    """failure sonucu olan job adlarinin kumesi (None = job listesi okunamadi)."""
    adlar = set()
    for j in joblar:
        if not isinstance(j, dict):
            return None
        if j.get("conclusion") == "failure":
            adlar.add(j.get("name"))
    return adlar


def _sart_a(joblar):
    """(ok, sebep) — dal kosumunda failure kumesi TAM {cron-nabzi} olmali."""
    adlar = _kirmizi_adlar(joblar)
    if adlar is None:
        return False, "jobs-json"
    if adlar != {NABIZ_JOB}:
        return False, "kirmizi-kol:" + ",".join(sorted(str(a) for a in adlar))
    return True, ""


def _exit_kodu(log):
    """(kod, sebep) — job logunda `exit code 1` olmali (rc=2 OLCULEMEDI -> RED)."""
    kodlar = EXIT_KOD.findall(log)
    if "1" not in kodlar or any(k != "1" for k in kodlar):
        return None, "exit-kod:" + (kodlar[-1] if kodlar else "yok")
    return "1", ""


def _dusen_kol_kodlari(log):
    """(kodlar, sebep) — 'SONUC: ... ALARM ... DUSEN KOL:' listesinin eksen kodlari.

    Liste ayraci ' · '; her kol 'A3(d1-uzlastirici.yml)' biciminde olup eksen kodu
    parantez ONCESIDIR. Liste, derinlik 0'da ilk nokta ile biter
    ('... DUSEN KOL: A0 · A3(d1-uzlastirici.yml). Bu denetim(ler) ...').

    Yalniz zaman damgasindan SONRA dogrudan 'SONUC:' ile baslayan satir sayilir ve
    SONUNCUSU alinir: cron-nabzi logu once kendi test cikisini basar, o '[PASS] ...'
    satirlarinda da 'DUSEN KOL:' gecer (2 Ara 2026 kosum 46768789078). Yanki gercek
    hukmu golgelerse A4'lu alarm A0'li gorunur = fail-open."""
    adaylar = [s for s in log.splitlines() if SONUC_SATIRI.match(s) and "ALARM" in s]
    for satir in adaylar[-1:]:
        i = satir.find("DUSEN KOL:")
        if i < 0:
            return None, "dusen-kol-yok"
        kalan = satir[i + len("DUSEN KOL:"):]
        derinlik = 0
        for j, ch in enumerate(kalan):
            if ch == "(":
                derinlik += 1
            elif ch == ")":
                derinlik = max(0, derinlik - 1)
            elif ch == "." and derinlik == 0:
                kalan = kalan[:j]
                break
        kodlar = []
        for parca in kalan.split("·"):
            m = re.match(r"\s*([A-Z][0-9]+)(?:\([^)]*\))?\s*$", parca)
            if not m:
                return None, "dusen-kol-bicim"
            kodlar.append(m.group(1))
        return kodlar, ""
    return None, "alarm-satiri-yok"


def _sart_b(joblar, ek=None):
    """(ok, sebep) — cron-nabzi logu: exit code 1 + DUSEN KOL yalniz A0/A3/A5 (+A4).

    A4 DUSEN KOL listesinde varsa ⓑ1/ⓑ2 (elle eşleşmesi + yaş tavanı) da tutmalıdır;
    tutarsa `ek` sözlüğüne `elle_kosum`/`yas_saat` yazılır (NABIZ satırı bunları taşır)."""
    job_id = next((j.get("databaseId") for j in joblar
                   if isinstance(j, dict) and j.get("name") == NABIZ_JOB), None)
    if job_id is None:
        return False, "cron-nabzi-job-yok"
    log = kos([GH, "api", f"repos/{REPO}/actions/jobs/{job_id}/logs"])
    if log is None:
        return False, "log-okunamadi"
    kod, sebep = _exit_kodu(log)
    if kod is None:
        return False, sebep
    eksenler, sebep = _dusen_kol_kodlari(log)
    if eksenler is None:
        return False, sebep
    if not eksenler:
        return False, "dusen-kol-bos"
    yasak = [k for k in eksenler if k not in IZINLI_EKSENLER and k != A4_EKSEN]
    if yasak:
        return False, "dusen-kol:" + ",".join(yasak)
    if A4_EKSEN in eksenler:
        ok, sebep, kosum, toplam = _a4_kosullari(log, job_id)
        if not ok:
            return False, sebep
        if ek is not None:
            ek["elle_kosum"] = kosum
            ek["yas_saat"] = toplam
    return True, ""


def _sart_c(run_id):
    """(ok, sebep) — main'in son tamamlanan nobet.yml kosumunda da failure TAM {cron-nabzi}."""
    cikti = kos([GH, "run", "list", "--repo", REPO, "--workflow", "nobet.yml",
                 "--branch", "main", "--status", "completed", "--limit", "1",
                 "--json", "databaseId"])
    if cikti is None:
        return False, "gh-run-list"
    try:
        kosumlar = json.loads(cikti)
        rid = kosumlar[0]["databaseId"]
    except (ValueError, KeyError, IndexError, TypeError):
        return False, "gh-run-list-json"
    joblar, hata = _gh_joblar(rid)
    if joblar is None:
        return False, hata
    adlar = _kirmizi_adlar(joblar)
    if adlar is None:
        return False, "jobs-json"
    if adlar != {NABIZ_JOB}:
        return False, "main-kirmizi-kol:" + ",".join(sorted(str(a) for a in adlar))
    return True, ""


def _cron_satiri_degisti(diff):
    """+/- satirlarindan 'on:' · 'schedule:' · '- cron:' · 'cron:' ile baslayan var mi."""
    for satir in diff.splitlines():
        if satir.startswith("+++") or satir.startswith("---"):
            continue
        if not (satir.startswith("+") or satir.startswith("-")):
            continue
        if satir[1:].strip().startswith(KRON_ONERI):
            return True
    return False


NOBET_YOLU = ".github/workflows/nobet.yml"


def _hunk_araliklari(diff):
    """diff'teki YALNIZ nobet.yml hunk'larinin yeni-taraf araliklari (bas, uzunluk).

    2 Ara 2026 (KraL bagimsiz kabul): diff tum `.github/workflows` dizinini kapsar; baska
    dosyanin hunk'i (kral-wa-metin: deploy.yml @@ +189) nobet.yml blogunun satir araligina
    denk gelirse SAHTE RED dogardi. Dosya `+++ b/<yol>` / `--- a/<yol>` basligindan izlenir."""
    dosya = None
    for satir in diff.splitlines():
        if satir.startswith("diff --git "):
            dosya = None
            continue
        if satir.startswith("+++ "):
            yol = satir[4:].strip()
            if yol != "/dev/null":
                dosya = yol[2:] if yol.startswith("b/") else yol
            continue
        if satir.startswith("--- "):
            yol = satir[4:].strip()
            if yol != "/dev/null" and dosya is None:
                dosya = yol[2:] if yol.startswith("a/") else yol
            continue
        if dosya != NOBET_YOLU:
            continue
        m = HUNK_BAS.match(satir)
        if m:
            uz = int(m.group(2)) if m.group(2) is not None else 1
            yield int(m.group(1)), uz


def _cron_nabzi_blogu_bozulmus(diff, nobet):
    """nobet.yml'nin `cron-nabzi` job bloguna (dal agacinda) dusen hunk var mi?

    Blog: dal agacindaki nobet.yml'de `^  cron-nabzi:$` satiri ile bir sonraki
    `^  [A-Za-z0-9_-]+:$` satiri arasinda kalan aralik. Hunk yeni-taraf araligi
    bu aralikla KESISIRSE bozulmus sayilir (silme hunk'unun yeni-taraf araligi
    bos oldugundan zaten kesismez)."""
    satirlar = nobet.splitlines()
    bas = next((i for i, s in enumerate(satirlar, 1)
                if re.match(r"^  %s:$" % re.escape(NABIZ_JOB), s)), None)
    if bas is None:
        return True
    bitis = next((i - 1 for i, s in enumerate(satirlar, 1)
                  if i > bas and re.match(r"^  [A-Za-z0-9_-]+:$", s)), len(satirlar))
    for yeni_bas, uz in _hunk_araliklari(diff):
        if uz <= 0:
            continue
        if yeni_bas <= bitis and yeni_bas + uz - 1 >= bas:
            return True
    return False


def _sart_d(dal):
    """(ok, sebep) — dal farki cron capasi + nobet.yml'nin cron-nabzi bloguna dokunmamis."""
    taban = kos([GIT, "merge-base", "origin/main", f"origin/{dal}"])
    if taban is None:
        return False, "merge-base"
    taban = taban.strip()
    if not re.fullmatch(r"[0-9a-f]{40}", taban):
        return False, "merge-base"
    isimler = kos([GIT, "diff", "--name-only", taban, f"origin/{dal}"])
    if isimler is None:
        return False, "diff-isimler"
    dosyalar = [d.strip() for d in isimler.splitlines() if d.strip()]
    for yasak in KRON_CAPASI:
        if yasak in dosyalar:
            return False, "dosya:" + yasak
    diff = kos([GIT, "diff", "-U0", taban, f"origin/{dal}", "--", ".github/workflows"])
    if diff is None:
        return False, "diff-workflows"
    if _cron_satiri_degisti(diff):
        return False, "cron-satiri"
    nobet = kos([GIT, "show", f"origin/{dal}:.github/workflows/nobet.yml"])
    if nobet is None:
        return False, "nobet-okunamadi"
    if _cron_nabzi_blogu_bozulmus(diff, nobet):
        return False, "cron-nabzi-blogu"
    return True, ""


def nabiz_satiri(run_id, dal):
    """(satir, sebep) — dort sart tutarsa (NABIZ_SATIR, "") degilse (None, sebep)."""
    joblar, hata = _gh_joblar(run_id)
    if joblar is None:
        return None, hata
    ok, sebep = _sart_a(joblar)
    if not ok:
        return None, "sart-a:" + sebep
    ek = {}
    ok, sebep = _sart_b(joblar, ek)
    if not ok:
        return None, "sart-b:" + sebep
    ok, sebep = _sart_c(run_id)
    if not ok:
        return None, "sart-c:" + sebep
    ok, sebep = _sart_d(dal)
    if not ok:
        return None, "sart-d:" + sebep
    if ek:
        return NABIZ_SATIR_A4 % (ek["elle_kosum"], ek["yas_saat"]), ""
    return NABIZ_SATIR, ""


def main(argv):
    sahte_ikali_bildir()
    if len(argv) != 3:
        print("kullanim: serit-b-uc-kapisi.py <dal> <run_id>", file=sys.stderr)
        return olculemedi("arguman")
    dal, run_id = argv[1], argv[2]
    if not run_id.isdigit() or not dal or dal.startswith("-") or ".." in dal:
        return olculemedi("arguman")

    beklenen_ad = is_akisi_adi()
    if not beklenen_ad:
        return olculemedi("nobet-yml-adi")

    cikti = kos([GH, "run", "view", run_id, "--repo", REPO,
                 "--json", "headSha,headBranch,status,conclusion,workflowName"])
    if cikti is None:
        return olculemedi("gh")
    try:
        kosum = json.loads(cikti)
        head_sha = kosum["headSha"]
        head_dal = kosum["headBranch"]
        durum = kosum["status"]
        sonuc = kosum["conclusion"]
        is_akisi = kosum["workflowName"]
    except (ValueError, KeyError, TypeError):
        return olculemedi("gh-json")
    if not isinstance(head_sha, str) or not re.fullmatch(r"[0-9a-f]{40}", head_sha):
        return olculemedi("gh-json")

    if kos([GIT, "fetch", "--quiet", "origin",
            f"+refs/heads/{dal}:refs/remotes/origin/{dal}"]) is None:
        return olculemedi("git-fetch")
    uc = kos([GIT, "rev-parse", "--verify", "--quiet", f"refs/remotes/origin/{dal}"])
    uc = (uc or "").strip()
    if not re.fullmatch(r"[0-9a-f]{40}", uc):
        return olculemedi("git-rev-parse")

    if is_akisi != beklenen_ad:
        return red("is-akisi-farkli", f"kosum is akisi={is_akisi!r} beklenen={beklenen_ad!r}")
    if head_dal != dal:
        return red("dal-farkli", f"kosum dali={head_dal} istenen={dal}")
    if head_sha != uc:
        return red("bayat-sha", f"kosum sha={head_sha[:12]} dal ucu={uc[:12]} -> yeni dispatch")
    if durum != "completed":
        return red("surmekte", f"status={durum}")
    if sonuc == "success":
        hk(f"SERIT_UC=ESIT run={run_id} sha={uc[:12]}")
        hk(parite_satiri(run_id))
        return 0
    if sonuc == "failure":
        # NABIZ SINIFI: dort sart tutarsa ESIT + KIRMIZI teslim satiri; tutmazsa
        # RED AYNEN (hangi sart dustugu stderr'e).
        satir, sebep = nabiz_satiri(run_id, dal)
        if satir is None:
            return red("basarisiz", f"nabiz: {sebep}")
        hk(f"SERIT_UC=ESIT run={run_id} sha={uc[:12]}")
        hk(satir)
        hk(parite_satiri(run_id))
        return 0
    return red("basarisiz", f"conclusion={sonuc}")


if __name__ == "__main__":
    sys.exit(main(sys.argv))
