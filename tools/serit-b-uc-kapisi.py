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

Test icin `PRUVO_SERIT_GH` / `PRUVO_SERIT_GIT` sahte ikiliye yonlendirir (ag YOK).
"""
import json
import os
import re
import subprocess
import sys

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NOBET_YML = os.path.join(KOK, ".github", "workflows", "nobet.yml")
REPO = "Pruvo138/pruvo"
GH = os.environ.get("PRUVO_SERIT_GH", "gh")
GIT = os.environ.get("PRUVO_SERIT_GIT", "git")


def olculemedi(sebep):
    print(f"SERIT_UC=OLCULEMEDI sebep={sebep}")
    return 2


def red(sebep, ayrinti):
    print(f"SERIT_UC=RED sebep={sebep}")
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
# Teslim ekseni: A0 (damga/sessizlik) · A3 (cron teslimi) · A5 (pencere sayimi).
# A4 = PAKET bayatligi, A1/A2 = baska eksenler: bu sinifa GIRMEZ (RED kalir).
IZINLI_EKSENLER = ("A0", "A3", "A5")
# GitHub log satiri: '<ISO damga>Z SONUC: ...' (damgasiz yerel kosum da kabul)
SONUC_SATIRI = re.compile(r"^(?:\S+Z )?SONUC: ")
KRON_CAPASI = (".github/workflows/d1-uzlastirici.yml",
               ".github/workflows/paket-tazelik-alarmi.yml",
               "tools/cron-nabiz-kapisi.py")
EXIT_KOD = re.compile(r"exit code\s+(\d+)")
HUNK_BAS = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@")
KRON_ONERI = ("on:", "schedule:", "- cron:", "cron:")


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


def _sart_b(joblar):
    """(ok, sebep) — cron-nabzi logu: exit code 1 + DUSEN KOL yalniz A0/A3/A5."""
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
    yasak = [k for k in eksenler if k not in IZINLI_EKSENLER]
    if yasak:
        return False, "dusen-kol:" + ",".join(yasak)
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
    ok, sebep = _sart_b(joblar)
    if not ok:
        return None, "sart-b:" + sebep
    ok, sebep = _sart_c(run_id)
    if not ok:
        return None, "sart-c:" + sebep
    ok, sebep = _sart_d(dal)
    if not ok:
        return None, "sart-d:" + sebep
    return NABIZ_SATIR, ""


def main(argv):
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
        print(f"SERIT_UC=ESIT run={run_id} sha={uc[:12]}")
        print(parite_satiri(run_id))
        return 0
    if sonuc == "failure":
        # NABIZ SINIFI: dort sart tutarsa ESIT + KIRMIZI teslim satiri; tutmazsa
        # RED AYNEN (hangi sart dustugu stderr'e).
        satir, sebep = nabiz_satiri(run_id, dal)
        if satir is None:
            return red("basarisiz", f"nabiz: {sebep}")
        print(f"SERIT_UC=ESIT run={run_id} sha={uc[:12]}")
        print(satir)
        print(parite_satiri(run_id))
        return 0
    return red("basarisiz", f"conclusion={sonuc}")


if __name__ == "__main__":
    sys.exit(main(sys.argv))
