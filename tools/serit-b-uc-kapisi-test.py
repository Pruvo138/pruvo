#!/usr/bin/env python3
"""serit-b-uc-kapisi.py kabul bataryasi — AG YOK.

gh ve git, `PRUVO_SERIT_GH` / `PRUVO_SERIT_GIT` ile gecici dizindeki sahte ikiliye
yonlendirilir; sahteler ciktilarini ENV'den okur (kosum-id'ye gore jobs, job-id'ye
gore log, `run list`, `merge-base`, `diff`, `show`). Mutantlar yalniz tempfile
altindaki IZOLE kopyaya uygulanir (canli govde degismez); once mutasyonsuz kopya
TABAN olarak kosulur — taban kirmiziysa her mutant "oldu" gorunurdu.

Vakalar: V1 esit+success -> ESIT rc0 · V2 bayat sha -> RED bayat-sha · V3 surmekte ·
V4 baska dal · V5 gh hatasi -> OLCULEMEDI rc2 · V6 is akisi farkli · V7 basarisiz ·
V8 git hatasi -> OLCULEMEDI · V9 bayat+cancelled (10 Eki vakasi) -> bayat-sha.
Parite satiri (ikinci satir): V10 GECTI · V11 yayin-kuyrugu borcu · V12 jeton yok · V15/V16 fikstur etiketi hukum DEGIL ·
V13 log okunamadi · V14 hijyen-a3 isi yok -> hepsi rc 0, GECTI disi BORC.
NABIZ SINIFI (1 Ara 2026, BaBa 23:1x): N1 ikinci failure job -> RED · N2 DUSEN KOL'da A4 -> RED ·
N3 exit code 2 -> RED · N4 log okunamadI -> RED · N5 main son kosum yesil -> RED ·
N6 cron-nabiz-kapisi.py degismis -> RED · N7 `- cron:` satiri degismis -> RED ·
N8 cron-nabzi job bloguna hunk -> RED · N9 dortu tutar -> rc 0, ESIT + NABIZ + parite.
Mutantlar: M1 sha karsilastirmasi kalkar -> V2 yesil · M2 OLCULEMEDI rc 0 -> V5 ·
M3 borc GECTI'ye cevrilir -> V11 · M4 okunamayan log GECTI -> V13 ·
M5 sart-c kontrolu kaldirilir -> N5 · M6 DUSEN KOL A4 reddi kaldirilir -> N2 ·
M7 sart-d kontrolu kaldirilir -> N6 · M8 kirmizi-kol kumesi 'icerir' olur -> N1 ·
M9 jeton satira sabitli degil -> V15.

A4 "elle" ALT HALI (3 Ara 2026, BaBa 11:3x ⓐ′): E1 A4 elle taze (yas 2.0 + gecen 1 sa)
+ A0/A3/A5 -> ESIT + `sebep=teslim+elle-olcum` · E2 A4 bayat -> RED · E3 A4 yok -> RED ·
E4 elle ama yas 8.5 + gecen 1 sa (>tavan) -> RED · E5 A4 + A1 -> RED · E6 exit code 2 -> RED ·
E7 A4'suz eski alarm -> eski NABIZ satiri birebir · E8 completedAt yok -> RED ·
E9 elle + ✔ KIRMIZI TEYITLI eki (13 Ara, 49019220247) -> ESIT · E10 elle + yabanci ek -> RED.
SAHTE IKILI (3 Ara 2026): S1 `PRUVO_SERIT_GH` set -> her hukum satiri `TEST ` ile baslar,
gercek `^SERIT_UC=` satiri 0 · S2 hicbir `PRUVO_SERIT_*` yok -> cikti BUGUNKU gibi (oneksiz).
Mutantlar: EM1 ⓑ2 yas kontrolu kaldirildi (E4) · EM2 ⓑ1 sablon eslesmesi True (E2/E3) ·
EM3 tavan sabiti 999 (E4) · EM4 `TEST ` oneki kaldirildi (S1).
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KAPI = os.path.join(KOK, "tools", "serit-b-uc-kapisi.py")
CRON_NABIZ = os.path.join(KOK, "tools", "cron-nabiz-kapisi.py")
NOBET_YML = os.path.join(KOK, ".github", "workflows", "nobet.yml")
DAL = "kral/ornek-dal"
UC = "a" * 40
BAYAT = "b" * 40
RUN = "123456"
MAIN_RUN = "999999"
NABIZ_JOB_ID = "78"

SAHTE_GH = """import os, sys
if os.environ.get("SAHTE_GH_RC", "0") != "0":
    sys.stderr.write("gh: sahte hata\\n"); sys.exit(int(os.environ["SAHTE_GH_RC"]))
a = sys.argv[1:]
if a[:1] == ["api"]:
    parcalar = a[1].split("/") if len(a) > 1 else []
    if parcalar[-1:] == ["logs"]:
        jobid = parcalar[-2] if len(parcalar) >= 2 else ""
        log = os.environ.get("SAHTE_GH_LOG_" + jobid, os.environ.get("SAHTE_GH_LOG"))
        if log is None:
            sys.stderr.write("gh: log yok\\n"); sys.exit(1)
        sys.stdout.write(log); sys.exit(0)
    # job METADATASI (completed_at) — GitHub REST: /actions/jobs/<id>
    jobid = parcalar[-1] if parcalar else ""
    sys.stdout.write(os.environ.get("SAHTE_GH_JOB_" + jobid,
        os.environ.get("SAHTE_GH_JOB", "{}"))); sys.exit(0)
if a[:2] == ["run", "list"]:
    sys.stdout.write(os.environ.get("SAHTE_GH_RUNLIST", "[]")); sys.exit(0)
if a[:2] == ["run", "view"] and a[-1:] == ["jobs"]:
    rid = a[2] if len(a) > 2 else ""
    sys.stdout.write(os.environ.get("SAHTE_GH_JOBS_" + rid,
        os.environ.get("SAHTE_GH_JOBS",
        '{"jobs":[{"name":"hijyen-a2","databaseId":76},{"name":"hijyen-a3","databaseId":77}]}')))
    sys.exit(0)
sys.stdout.write(os.environ["SAHTE_GH_JSON"])
"""
LOG_GECTI = "2026-10-21T18:41:08Z   ✅ TEST 5 — parite\n2026-10-21T18:41:08Z PARITE_TEST5=GECTI\n"
LOG_KUYRUK = "2026-10-21T18:41:08Z PARITE_TEST5=OLCULEMEDI sebep=yayin-kuyrugu\n"
# Ayni job'daki fikstur adiminin ETIKET satirlari (SERIT B 40245275387'de birebir boyle):
LOG_FIKSTUR = ("2026-10-25T23:59:21Z   ✅ yayin kuyrugu jetonu: PARITE_TEST5=OLCULEMEDI "
               "sebep=yayin-kuyrugu\r\n2026-10-25T23:59:21Z   ✅ kod-senkron jetonu: "
               "PARITE_TEST5=OLCULEMEDI sebep=kod-senkron\r\n")
LOG_KOD_SENKRON = "2026-10-25T23:58:00Z PARITE_TEST5=OLCULEMEDI sebep=kod-senkron\r\n"
BORC = "SERIT_PARITE=OLCULEMEDI sebep=%s kapanis=deploy-nobeti"

# ── NABIZ FIKSTURLERI (1 Ara 2026, BaBa 23:1x) ───────────────────────────────
# Gercek cron-nabzi job logunun bicimi (tools/cron-nabiz-kapisi.py `rapor()`):
#   SONUC: 🔴 ALARM — esigi asan sure boyunca DENETLENMEDI (ya da cron sessiz) —
#   DUSEN KOL: A0 · A3(d1-uzlastirici.yml). Bu denetim(ler) YAPILMIYOR ...
NABIZ_JOBS = json.dumps({"jobs": [
    {"name": "hijyen-a2", "databaseId": 76, "conclusion": "success"},
    {"name": "hijyen-a3", "databaseId": 77, "conclusion": "success"},
    {"name": "cron-nabzi", "databaseId": 78, "conclusion": "failure"},
]})
NABIZ_JOBS_IKI = json.dumps({"jobs": [
    {"name": "hijyen-a2", "databaseId": 76, "conclusion": "success"},
    {"name": "hijyen-a3", "databaseId": 77, "conclusion": "success"},
    {"name": "cron-nabzi", "databaseId": 78, "conclusion": "failure"},
    {"name": "serit-b-4", "databaseId": 79, "conclusion": "failure"},
]})
NABIZ_JOBS_YESIL = json.dumps({"jobs": [
    {"name": "hijyen-a2", "databaseId": 76, "conclusion": "success"},
    {"name": "cron-nabzi", "databaseId": 78, "conclusion": "success"},
]})


def _nabiz_log(dusen_kol="A0 · A3(d1-uzlastirici.yml)", rc="1"):
    return ("2026-12-01T23:05:11Z UZLASTIRMA NABIZ KAPISI — depo Pruvo138/pruvo\n"
            "2026-12-01T23:05:11Z SONUC: 🔴 ALARM — esigi asan sure boyunca "
            "DENETLENMEDI (ya da cron sessiz) — DUSEN KOL: %s. Bu denetim(ler) "
            "YAPILMIYOR ve baska hicbir kapi bunu gormez.\n"
            "2026-12-01T23:05:12Z ##[error]Process completed with exit code %s.\n"
            % (dusen_kol, rc))


LOG_NABIZ = _nabiz_log()
LOG_NABIZ_A4 = _nabiz_log("A0 · A4(paket-tazelik-alarmi.yml)")
LOG_NABIZ_RC2 = _nabiz_log(rc="2")
# 2 Ara 2026 gercek kosum 46768789078: cron-nabzi logu ONCE kendi test cikisini basar;
# o satirlarda da 'DUSEN KOL:' gecer. Test yankisi gercek SONUC satirini golgelememeli.
LOG_NABIZ_YANKI = ("2026-12-01T23:34:22Z   [PASS] K999 yanki -> SONUC: 🔴 ALARM — "
                   "DENETLENMEDI — DUSEN KOL: A0. ozet\n"
                   + _nabiz_log("A0 · A4 · A3(paket-tazelik-alarmi.yml)"))

# ── A4 "elle" FIKSTURLERI (3 Ara 2026, BaBa 11:3x ⓐ′) ─────────────────────────
# A4 satırının METNİ ŞABLONDAN alınır (tools/cron-nabiz-kapisi.py — tek kaynak):
# test de metni kopyalamaz, kapı da eşleşme regex'ini şablondan türetir.
def _cron_nabiz_mod():
    import importlib.util
    spec = importlib.util.spec_from_file_location("cron_nabiz_kapisi", CRON_NABIZ)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_CN_MOD = _cron_nabiz_mod()
A4_SABLON = _CN_MOD.A4_SABLON
# ✔ KIRMIZI TEYITLI eki (13 Ara 2026): GERCEK uretici `_duzeltme_notu`'ndan — kopya YOK.
# OLCULDU: 49019220247 (12 Ara) A4 elle satiri bu eki tasiyordu, E1 tasimiyordu.
TEYIT_EKI = _CN_MOD._duzeltme_notu({"teyit": {"sinif": "dogrulandi", "beyan": 3,
                                               "en_yeni_metin": "11.3 sa once",
                                               "deneme": 1}}, None)
DUSEN_A4 = "A0 · A3(d1-uzlastirici.yml) · A5 · A4(paket-tazelik-alarmi.yml)"
DUSEN_A4_A1 = DUSEN_A4 + " · A1"


def _tamam_iso(saat_geri):
    """GitHub REST `completed_at` bicimi (YYYY-MM-DDTHH:MM:SSZ)."""
    return (datetime.now(timezone.utc) - timedelta(hours=saat_geri)).strftime(
        "%Y-%m-%dT%H:%M:%SZ")


def _a4_log(hal="elle", yas=2.0, kosum="47007133181", n=9, dusen=DUSEN_A4, rc="1", ek=""):
    """cron-nabzi logu: A4 satırı + SONUC (DUSEN KOL) + exit code satırı."""
    sablon = A4_SABLON[hal]
    if hal == "elle":
        metin = sablon % (yas, kosum, n) + ek
    elif hal == "bayat":
        metin = sablon % (yas, n, yas, kosum, "abcdef123456")
    else:
        metin = sablon % ("artifact-yok", n)
    return ("2026-12-03T10:22:33Z   🔴 A4 PAKET -> %s\n"
            "2026-12-03T10:22:34Z SONUC: 🔴 ALARM — esigi asan sure boyunca "
            "DENETLENMEDI (ya da cron sessiz) — DUSEN KOL: %s. Bu denetim(ler) "
            "YAPILMIYOR ve baska hicbir kapi bunu gormez.\n"
            "2026-12-03T10:22:35Z ##[error]Process completed with exit code %s.\n"
            % (metin, dusen, rc))


LOG_A4_ELLE = _a4_log()
LOG_A4_BAYAT = _a4_log(hal="bayat")
LOG_A4_YOK = _a4_log(hal="yok")
LOG_A4_A1 = _a4_log(dusen=DUSEN_A4_A1)
LOG_A4_RC2 = _a4_log(rc="2")
LOG_A4_YASLI = _a4_log(yas=8.5)
LOG_A4_TEYITLI = _a4_log(ek=TEYIT_EKI)
LOG_A4_YABANCI_EK = _a4_log(ek=" · ⚠ yabanci ek")
JOB_TAMAM_1SA = json.dumps({"completed_at": _tamam_iso(1)})
JOB_TAMAM_YOK = "{}"

# ⓓ fiksturleri: `git diff -U0` ciktilari (dal agacindaki nobet.yml = gercek nobet.yml)
DIFF_CRON_SATIRI = (
    "diff --git a/.github/workflows/nobet.yml b/.github/workflows/nobet.yml\n"
    "--- a/.github/workflows/nobet.yml\n"
    "+++ b/.github/workflows/nobet.yml\n"
    "@@ -66,3 +66,3 @@\n"
    "   schedule:\n"
    '-    - cron: "*/15 * * * *"\n'
    '+    - cron: "*/30 * * * *"\n'
)
DIFF_NOBET_BLOKU = (
    "diff --git a/.github/workflows/nobet.yml b/.github/workflows/nobet.yml\n"
    "--- a/.github/workflows/nobet.yml\n"
    "+++ b/.github/workflows/nobet.yml\n"
    "@@ -150,0 +151,2 @@\n"
    "+      - name: yeni adim\n"
    "+        run: echo merhaba\n"
)

# 2 Ara (KraL bagimsiz kabul): baska workflow dosyasindaki hunk, nobet.yml'nin cron-nabzi
# blogunun SATIR ARALIGINA denk gelse de o bloga DOKUNMAZ (kral-wa-metin: deploy.yml @@ +189).
DIFF_DEPLOY_AYNI_SATIR = (
    "diff --git a/.github/workflows/deploy.yml b/.github/workflows/deploy.yml\n"
    "--- a/.github/workflows/deploy.yml\n"
    "+++ b/.github/workflows/deploy.yml\n"
    "@@ -150,0 +151,2 @@\n"
    "+      - name: yeni adim\n"
    "+        run: echo merhaba\n"
)

SAHTE_GIT = """import os, sys
if os.environ.get("SAHTE_GIT_RC", "0") != "0":
    sys.exit(int(os.environ["SAHTE_GIT_RC"]))
a = sys.argv[1:]
if "rev-parse" in a:
    sys.stdout.write(os.environ["SAHTE_GIT_SHA"] + "\\n"); sys.exit(0)
if "merge-base" in a:
    sys.stdout.write(os.environ.get("SAHTE_GIT_MERGE_BASE", "c" * 40) + "\\n"); sys.exit(0)
if "diff" in a:
    if "--name-only" in a:
        sys.stdout.write(os.environ.get("SAHTE_GIT_DIFF_ISIMLER", "")); sys.exit(0)
    sys.stdout.write(os.environ.get("SAHTE_GIT_DIFF_WORKFLOWS", "")); sys.exit(0)
if a[:1] == ["show"]:
    yol = os.environ.get("SAHTE_GIT_NOBET_DAL")
    if yol and os.path.exists(yol):
        with open(yol, encoding="utf-8") as f:
            sys.stdout.write(f.read())
    sys.exit(0)
sys.exit(0)
"""

# stderr'de hangi sartin dustugu gorulmeli (N vakalari icin; RED ciktisi AYNEN kalir)
STDERR_BEK = {
    "N1": "sart-a:kirmizi-kol",
    # 3 Ara 2026: A4 izinli kumeye girdi; N2'nin DUSEN KOL fiksturu A4 icerir ama A4
    # SATIRI YOKTUR -> reddin sebebi artik "A4 elle degil" (kume degil, sart).
    "N2": "sart-b:a4-satiri-yok",
    "N3": "sart-b:exit-kod:2",
    "N4": "sart-b:log-okunamadi",
    "N5": "sart-c:main-kirmizi-kol",
    "N6": "sart-d:dosya:tools/cron-nabiz-kapisi.py",
    "N7": "sart-d:cron-satiri",
    "N8": "sart-d:cron-nabzi-blogu",
    # A4 "elle" alt hali (3 Ara 2026): hangi sart dustugu stderr'de gorulmeli.
    "E2": "sart-b:a4-elle-degil",
    "E3": "sart-b:a4-elle-degil",
    "E4": "sart-b:a4-yas-tavan",
    "E5": "sart-b:dusen-kol:A1",
    "E6": "sart-b:exit-kod:2",
    "E8": "sart-b:a4-completed-at-yok",
    "E10": "sart-b:a4-elle-degil",
    "S1": "SAHTE_IKILI=",
}

# Vaka calistirma modu: "yol_ile" = PRUVO_SERIT_* DEGISKENI YOK (sahte ikili PATH'ten),
# "yol_ile_gh" = YALNIZ PRUVO_SERIT_GH set (git PATH'ten). Gercek cagirdaki cikti
# BUGUNKI gibi olmali (oneksiz) — S2 bunu olcer.
CASE_MOD = {"S1": "yol_ile_gh", "S2": "yol_ile"}


def T(satir):
    """Beklenen hukum satiri: sahte ikili ile kosuldugu icin `TEST ` oneki beklenir."""
    return "TEST " + satir


def is_akisi_adi():
    import importlib.util
    spec = importlib.util.spec_from_file_location("serit_kapi", KAPI)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.is_akisi_adi()


def sahte_kur(dizin):
    yollar = {}
    for ad, govde in (("gh", SAHTE_GH), ("git", SAHTE_GIT)):
        yol = os.path.join(dizin, ad)
        with open(yol, "w", encoding="utf-8") as f:
            f.write(f"#!{sys.executable}\n" + govde)
        os.chmod(yol, 0o755)
        yollar[ad] = yol
    return yollar


def kosum(ad, sha=UC, dal=DAL, status="completed", conclusion="success", is_akisi=None):
    return json.dumps({"headSha": sha, "headBranch": dal, "status": status,
                       "conclusion": conclusion, "workflowName": is_akisi or ad})


def nabiz_env(ad, ek=None, log78=LOG_NABIZ, jobs=NABIZ_JOBS, main_jobs=NABIZ_JOBS,
              job_meta=None):
    """failure kosumu icin NABIZ sinifinin dort sartini AYRI ayri ayarlanabilir env."""
    env = {
        "SAHTE_GH_JSON": kosum(ad, conclusion="failure"),
        "SAHTE_GH_JOBS_" + RUN: jobs,
        "SAHTE_GH_LOG_77": LOG_GECTI,
        # gercek gh databaseId'yi TAMSAYI dondurur (2 Ara kosum 46851277672 TypeError)
        "SAHTE_GH_RUNLIST": json.dumps([{"databaseId": int(MAIN_RUN)}]),
        "SAHTE_GH_JOBS_" + MAIN_RUN: main_jobs,
    }
    if log78 is not None:
        env["SAHTE_GH_LOG_" + NABIZ_JOB_ID] = log78
    if job_meta is not None:
        env["SAHTE_GH_JOB_" + NABIZ_JOB_ID] = job_meta
    if ek:
        env.update(ek)
    return env


def vakalar(ad):
    # (kimlik, env, beklenen rc, beklenen ilk satir, *ek satirlar)
    v = [
        ("V1", {"SAHTE_GH_JSON": kosum(ad)}, 0, f"SERIT_UC=ESIT run={RUN} sha={UC[:12]}"),
        ("V2", {"SAHTE_GH_JSON": kosum(ad, sha=BAYAT)}, 1, "SERIT_UC=RED sebep=bayat-sha"),
        ("V3", {"SAHTE_GH_JSON": kosum(ad, status="in_progress", conclusion="")}, 1,
         "SERIT_UC=RED sebep=surmekte"),
        ("V4", {"SAHTE_GH_JSON": kosum(ad, dal="kral/baska-dal")}, 1,
         "SERIT_UC=RED sebep=dal-farkli"),
        ("V5", {"SAHTE_GH_JSON": kosum(ad), "SAHTE_GH_RC": "1"}, 2,
         "SERIT_UC=OLCULEMEDI sebep=gh"),
        ("V6", {"SAHTE_GH_JSON": kosum(ad, is_akisi="Yayin")}, 1,
         "SERIT_UC=RED sebep=is-akisi-farkli"),
        ("V7", {"SAHTE_GH_JSON": kosum(ad, conclusion="failure")}, 1,
         "SERIT_UC=RED sebep=basarisiz"),
        ("V8", {"SAHTE_GH_JSON": kosum(ad), "SAHTE_GIT_RC": "128"}, 2,
         "SERIT_UC=OLCULEMEDI sebep=git-fetch"),
        ("V9", {"SAHTE_GH_JSON": kosum(ad, sha=BAYAT, conclusion="cancelled")}, 1,
         "SERIT_UC=RED sebep=bayat-sha"),
        # PARITE SATIRI (ikinci satir): GECTI disi her hal borc; rc DEGISMEZ.
        ("V10", {"SAHTE_GH_JSON": kosum(ad), "SAHTE_GH_LOG": LOG_GECTI}, 0,
         f"SERIT_UC=ESIT run={RUN} sha={UC[:12]}", "SERIT_PARITE=GECTI"),
        ("V11", {"SAHTE_GH_JSON": kosum(ad), "SAHTE_GH_LOG": LOG_GECTI + LOG_KUYRUK}, 0,
         f"SERIT_UC=ESIT run={RUN} sha={UC[:12]}", BORC % "yayin-kuyrugu"),
        ("V12", {"SAHTE_GH_JSON": kosum(ad), "SAHTE_GH_LOG": "TEST 5 yok\n"}, 0,
         f"SERIT_UC=ESIT run={RUN} sha={UC[:12]}", BORC % "jeton-yok"),
        ("V13", {"SAHTE_GH_JSON": kosum(ad)}, 0,
         f"SERIT_UC=ESIT run={RUN} sha={UC[:12]}", BORC % "log-okunamadi"),
        ("V14", {"SAHTE_GH_JSON": kosum(ad), "SAHTE_GH_LOG": LOG_GECTI,
                 "SAHTE_GH_JOBS": '{"jobs":[{"name":"hijyen-a2","databaseId":76}]}'}, 0,
         f"SERIT_UC=ESIT run={RUN} sha={UC[:12]}", BORC % "log-okunamadi"),
        # V15/V16 (26 Eki): fikstur ETIKETI hukum DEGILDIR — yalniz kendi satirindaki jeton.
        ("V15", {"SAHTE_GH_JSON": kosum(ad), "SAHTE_GH_LOG": LOG_GECTI + LOG_FIKSTUR}, 0,
         f"SERIT_UC=ESIT run={RUN} sha={UC[:12]}", "SERIT_PARITE=GECTI"),
        ("V16", {"SAHTE_GH_JSON": kosum(ad), "SAHTE_GH_LOG": LOG_KOD_SENKRON + LOG_FIKSTUR}, 0,
         f"SERIT_UC=ESIT run={RUN} sha={UC[:12]}", BORC % "kod-senkron"),
    ]
    # NABIZ SINIFI (1 Ara 2026, BaBa 23:1x): dort sart tutmazsa RED AYNEN.
    v += [
        ("N1", nabiz_env(ad, jobs=NABIZ_JOBS_IKI), 1, "SERIT_UC=RED sebep=basarisiz"),
        ("N2", nabiz_env(ad, log78=LOG_NABIZ_A4), 1, "SERIT_UC=RED sebep=basarisiz"),
        ("N3", nabiz_env(ad, log78=LOG_NABIZ_RC2), 1, "SERIT_UC=RED sebep=basarisiz"),
        ("N4", nabiz_env(ad, log78=None), 1, "SERIT_UC=RED sebep=basarisiz"),
        ("N5", nabiz_env(ad, main_jobs=NABIZ_JOBS_YESIL), 1, "SERIT_UC=RED sebep=basarisiz"),
        ("N6", nabiz_env(ad, {"SAHTE_GIT_DIFF_ISIMLER": "tools/cron-nabiz-kapisi.py\n"}), 1,
         "SERIT_UC=RED sebep=basarisiz"),
        ("N7", nabiz_env(ad, {"SAHTE_GIT_DIFF_WORKFLOWS": DIFF_CRON_SATIRI}), 1,
         "SERIT_UC=RED sebep=basarisiz"),
        ("N8", nabiz_env(ad, {"SAHTE_GIT_DIFF_WORKFLOWS": DIFF_NOBET_BLOKU}), 1,
         "SERIT_UC=RED sebep=basarisiz"),
        ("N10", nabiz_env(ad, {"SAHTE_GIT_DIFF_WORKFLOWS": DIFF_DEPLOY_AYNI_SATIR}), 0,
         f"SERIT_UC=ESIT run={RUN} sha={UC[:12]}",
         "SERIT_NABIZ=KIRMIZI sebep=teslim kapanis=main-nobeti", "SERIT_PARITE=GECTI"),
        ("N11", nabiz_env(ad, log78=LOG_NABIZ_YANKI), 1, "SERIT_UC=RED sebep=basarisiz"),
        ("N9", nabiz_env(ad), 0,f"SERIT_UC=ESIT run={RUN} sha={UC[:12]}",
         "SERIT_NABIZ=KIRMIZI sebep=teslim kapanis=main-nobeti", "SERIT_PARITE=GECTI"),
    ]
    # A4 "elle" ALT HALI (3 Ara 2026, BaBa 11:3x ⓐ′): A4 DUSEN KOL listesinde VARKA
    # ⓑ1 (elle eslesmesi) ve ⓑ2 (yas tavani) BIRLIKTE tutmali; A4'suz hal AYNEN
    # eski NABIZ satiri (E7).
    NABIZ_A4 = ("SERIT_NABIZ=KIRMIZI sebep=teslim+elle-olcum kapanis=main-nobeti"
                " elle_kosum=47007133181 yas_saat=3.0")
    v += [
        ("E1", nabiz_env(ad, log78=LOG_A4_ELLE, job_meta=JOB_TAMAM_1SA), 0,
         f"SERIT_UC=ESIT run={RUN} sha={UC[:12]}", NABIZ_A4, "SERIT_PARITE=GECTI"),
        ("E2", nabiz_env(ad, log78=LOG_A4_BAYAT, job_meta=JOB_TAMAM_1SA), 1,
         "SERIT_UC=RED sebep=basarisiz"),
        ("E3", nabiz_env(ad, log78=LOG_A4_YOK, job_meta=JOB_TAMAM_1SA), 1,
         "SERIT_UC=RED sebep=basarisiz"),
        ("E4", nabiz_env(ad, log78=LOG_A4_YASLI, job_meta=JOB_TAMAM_1SA), 1,
         "SERIT_UC=RED sebep=basarisiz"),
        ("E5", nabiz_env(ad, log78=LOG_A4_A1, job_meta=JOB_TAMAM_1SA), 1,
         "SERIT_UC=RED sebep=basarisiz"),
        ("E6", nabiz_env(ad, log78=LOG_A4_RC2, job_meta=JOB_TAMAM_1SA), 1,
         "SERIT_UC=RED sebep=basarisiz"),
        ("E7", nabiz_env(ad), 0, f"SERIT_UC=ESIT run={RUN} sha={UC[:12]}",
         "SERIT_NABIZ=KIRMIZI sebep=teslim kapanis=main-nobeti", "SERIT_PARITE=GECTI"),
        ("E8", nabiz_env(ad, log78=LOG_A4_ELLE, job_meta=JOB_TAMAM_YOK), 1,
         "SERIT_UC=RED sebep=basarisiz"),
        # 13 Ara 2026: E9 elle + ✔ TEYITLI eki (49019220247 bicimi) -> ESIT · E10 elle +
        # YABANCI ek -> RED (ek kabulu genel kuyruk DEGIL, yalniz teyit eki).
        ("E9", nabiz_env(ad, log78=LOG_A4_TEYITLI, job_meta=JOB_TAMAM_1SA), 0,
         f"SERIT_UC=ESIT run={RUN} sha={UC[:12]}", NABIZ_A4, "SERIT_PARITE=GECTI"),
        ("E10", nabiz_env(ad, log78=LOG_A4_YABANCI_EK, job_meta=JOB_TAMAM_1SA), 1,
         "SERIT_UC=RED sebep=basarisiz"),
        # S1: YALNIZ PRUVO_SERIT_GH set (CASE_MOD "yol_ile_gh") -> `TEST ` oneki.
        ("S1", nabiz_env(ad, log78=LOG_A4_ELLE, job_meta=JOB_TAMAM_1SA), 0,
         f"SERIT_UC=ESIT run={RUN} sha={UC[:12]}", NABIZ_A4, "SERIT_PARITE=GECTI"),
    ]
    return v


def calistir(kapi, sahte, env_ek, mod=None):
    """Kapıyı sahte gh/git ile koşur. `mod`:
      None          → PRUVO_SERIT_GH + PRUVO_SERIT_GIT set (sahte ikili yollari)
      "yol_ile_gh" → YALNIZ PRUVO_SERIT_GH set; git PATH'ten (sahte ikili dizini)
      "yol_ile"    → HİÇBİR PRUVO_SERIT_* set; ikisi de PATH'ten (gerçek çağrı gibi)"""
    env = {k: v for k, v in os.environ.items()
           if not k.startswith("SAHTE_")
           and k not in ("PRUVO_SERIT_GH", "PRUVO_SERIT_GIT")}
    env.update({"SAHTE_GIT_SHA": UC, "SAHTE_GIT_NOBET_DAL": NOBET_YML})
    if mod and mod.startswith("yol_ile"):
        env["PATH"] = os.path.dirname(sahte["gh"]) + os.pathsep + env.get("PATH", "")
        if mod == "yol_ile_gh":
            env["PRUVO_SERIT_GH"] = sahte["gh"]
    else:
        env.update({"PRUVO_SERIT_GH": sahte["gh"], "PRUVO_SERIT_GIT": sahte["git"]})
    env.update(env_ek)
    p = subprocess.run([sys.executable, kapi, DAL, RUN], capture_output=True, text=True,
                       env=env, timeout=60)
    return p.returncode, p.stdout.splitlines(), p.stderr


def tutar(vaka, rc, satirlar, stderr=""):
    """Vaka beklentisi: rc + ilk satir (+ verildiyse 2./3. satir) birebir.

    Beklenen satırlar `TEST ` önekli: kapı sahte ikili ile koşulduğu için HER hüküm
    satırı önekli basar (S1 bunu ayrıca ölçer)."""
    _, _, b_rc, b_satir, *b_ek = vaka
    if rc != b_rc:
        return False
    if not satirlar or satirlar[0] != T(b_satir):
        return False
    for i, bek in enumerate(b_ek):
        if len(satirlar) <= i + 1 or satirlar[i + 1] != T(bek):
            return False
    bek_stderr = STDERR_BEK.get(vaka[0])
    if bek_stderr and bek_stderr not in stderr:
        return False
    return True


def izole_kopya(kok, mutasyon=None):
    """kok altina tools/serit-b-uc-kapisi.py + tools/cron-nabiz-kapisi.py +
    .github/workflows/nobet.yml kopyasi (kapı A4 sablonunu importlib ile buradan
    okur — dosya yoksa modul YUKLENMEZ ve A4 kolu olculemez)."""
    os.makedirs(os.path.join(kok, "tools"))
    os.makedirs(os.path.join(kok, ".github", "workflows"))
    shutil.copy(NOBET_YML, os.path.join(kok, ".github", "workflows", "nobet.yml"))
    shutil.copy(CRON_NABIZ, os.path.join(kok, "tools", "cron-nabiz-kapisi.py"))
    with open(KAPI, encoding="utf-8") as f:
        govde = f.read()
    if mutasyon:
        eski, yeni = mutasyon
        if govde.count(eski) != 1:
            raise SystemExit(f"MUTANT CAPASI TUTMADI ({govde.count(eski)} eslesme): {eski!r}")
        govde = govde.replace(eski, yeni)
    hedef = os.path.join(kok, "tools", "serit-b-uc-kapisi.py")
    with open(hedef, "w", encoding="utf-8") as f:
        f.write(govde)
    return hedef


MUTANTLAR = [
    ("M1", "sha karsilastirmasi kaldirildi", ("if head_sha != uc:", "if False:"), "V2"),
    ("M2", "OLCULEMEDI rc 0'a cevrildi",
     ('hk(f"SERIT_UC=OLCULEMEDI sebep={sebep}")\n    return 2',
      'hk(f"SERIT_UC=OLCULEMEDI sebep={sebep}")\n    return 0'), "V5"),
    # On-kosul kapanmadiginda (yayin kuyrugu) GECTI basan surum KIRMIZI yakmali.
    ("M3", "parite borcu GECTI'ye cevrildi",
     ('if all(h == "GECTI" for h, _ in jetonlar):', "if True:"), "V11"),
    ("M4", "okunamayan log GECTI sayildi",
     ('        return borc % "log-okunamadi"', '        return "SERIT_PARITE=GECTI"'), "V13"),
    # NABIZ SINIFI: dort sartin biri kaldirilirsa ilgili N vakasi olur.
    ("M5", "sart-c (main nobeti) kontrolu kaldirildi",
     ('    ok, sebep = _sart_c(run_id)\n    if not ok:\n        return None, "sart-c:" + sebep',
      '    ok, sebep = _sart_c(run_id)\n    if False:\n        return None, "sart-c:" + sebep'),
     "N5"),
    ("M6", "DUSEN KOL A4 reddi kaldirildi (3 Ara: A4 artik izinli; reddi ⓑ1/ⓑ2 ustun)",
     ("    if A4_EKSEN in eksenler:", "    if False:"), "N2"),
    ("M7", "sart-d (dal cron kapasi) kontrolu kaldirildi",
     ('    ok, sebep = _sart_d(dal)\n    if not ok:\n        return None, "sart-d:" + sebep',
      '    ok, sebep = _sart_d(dal)\n    if False:\n        return None, "sart-d:" + sebep'),
     "N6"),
    ("M8", "kirmizi-kol kumesi esitlik yerine 'icerir' oldu",
     ('    if adlar != {NABIZ_JOB}:\n        return False, "kirmizi-kol:"',
      '    if not {NABIZ_JOB} <= adlar:\n        return False, "kirmizi-kol:"'), "N1"),
    # Satir sabiti kalkarsa fikstur etiketi GERCEK GECTI'yi borca cevirir (40245275387 vakasi).
    ("M9", "jeton satira sabitli degil",
     ('PARITE_JETON = re.compile(r"^(?:\\S+ )?PARITE_TEST5=', 'PARITE_JETON = re.compile(r"PARITE_TEST5='),
     "V15"),
    # A4 "elle" alt hali + sahte ikili deligi (3 Ara 2026).
    ("EM1", "ⓑ2 yas kontrolu kaldirildi",
     ('    if toplam > tavan:\n        return False, "a4-yas-tavan", "", 0.0',
      '    if False:\n        return False, "a4-yas-tavan", "", 0.0'), "E4"),
    ("EM2", "ⓑ1 sablon eslesmesi hep True",
     ('    if not ok:\n        return False, sebep, "", 0.0',
      '    if False:\n        return False, sebep, "", 0.0'), "E2"),
    ("EM3", "A4 tavan sabiti 999",
     ("    return mod.PAKET_BAYATLIK_TAVAN_SAAT", "    return 999"), "E4"),
    ("EM4", "`TEST ` oneki kaldirildi",
     ('        print("TEST " + satir)', '        print(satir)'), "S1"),
]


def main():
    ad = is_akisi_adi()
    if not ad:
        print("KIRMIZI: nobet.yml `name:` okunamadi")
        return 1
    hata = 0
    gecici = tempfile.mkdtemp(prefix="serit-b-uc-test-")
    try:
        sahte = sahte_kur(gecici)
        tablo = {v[0]: v for v in vakalar(ad)}

        for vaka in tablo.values():
            rc, satirlar, stderr = calistir(KAPI, sahte, vaka[1], CASE_MOD.get(vaka[0]))
            ok = tutar(vaka, rc, satirlar, stderr)
            hata += not ok
            sebep = stderr.strip().replace("\n", " ") if vaka[0] in STDERR_BEK else ""
            print(f"{'YESIL' if ok else 'KIRMIZI'} {vaka[0]} rc={rc} (beklenen {vaka[2]}) | "
                  f"{' | '.join(satirlar)}{' | stderr: ' + sebep if sebep else ''}")

        # S1 EK: her huküm satırı `TEST ` önekli + gerçek `^SERIT_UC=` satırı 0.
        rc, satirlar, stderr = calistir(KAPI, sahte, tablo["S1"][1], CASE_MOD["S1"])
        onek = all(s.startswith("TEST ") for s in satirlar)
        gercek = [s for s in satirlar if re.match(r"^SERIT_UC=", s)]
        ok = rc == 0 and onek and not gercek and "SAHTE_IKILI=" in stderr
        hata += not ok
        print(f"{'YESIL' if ok else 'KIRMIZI'} S1-ek (her satir `TEST ` onekli · gercek "
              f"^SERIT_UC= sayisi {len(gercek)} · stderr SAHTE_IKILI) rc={rc}")

        # S2: HİÇBİR PRUVO_SERIT_* yok -> çıktı BUGUNKİ gibi (öneksiz), stderr bildirimi yok.
        rc, satirlar, stderr = calistir(KAPI, sahte, tablo["E1"][1], CASE_MOD["S2"])
        ok = (rc == 0 and len(satirlar) == 3
              and satirlar[0] == f"SERIT_UC=ESIT run={RUN} sha={UC[:12]}"
              and satirlar[1].startswith("SERIT_NABIZ=KIRMIZI sebep=teslim+elle-olcum")
              and satirlar[2] == "SERIT_PARITE=GECTI"
              and "SAHTE_IKILI=" not in stderr)
        hata += not ok
        print(f"{'YESIL' if ok else 'KIRMIZI'} S2 (PRUVO_SERIT_* yok -> cikti oneksiz) "
              f"rc={rc} | {' | '.join(satirlar)}")

        # TABAN: mutasyonsuz izole kopya, mutantlarin hedef vakalarinda yesil olmali
        taban = izole_kopya(os.path.join(gecici, "taban"))
        for _, _, _, hedef in MUTANTLAR:
            rc, satirlar, stderr = calistir(taban, sahte, tablo[hedef][1],
                                            CASE_MOD.get(hedef))
            ok = tutar(tablo[hedef], rc, satirlar, stderr)
            hata += not ok
            print(f"{'YESIL' if ok else 'KIRMIZI'} TABAN-{hedef} rc={rc} | "
                  f"{' | '.join(satirlar)}")

        for kimlik, aciklama, mutasyon, hedef in MUTANTLAR:
            kopya = izole_kopya(os.path.join(gecici, kimlik), mutasyon)
            rc, satirlar, stderr = calistir(kopya, sahte, tablo[hedef][1],
                                            CASE_MOD.get(hedef))
            yakalandi = not tutar(tablo[hedef], rc, satirlar, stderr)
            hata += not yakalandi
            print(f"{'YAKALANDI' if yakalandi else 'KACTI'} {kimlik} ({aciklama}) -> "
                  f"{hedef} rc={rc} | {' | '.join(satirlar)}")
    finally:
        shutil.rmtree(gecici, ignore_errors=True)

    print(f"SONUC: {'YESIL' if hata == 0 else 'KIRMIZI'} hata={hata}")
    return 1 if hata else 0


if __name__ == "__main__":
    sys.exit(main())
