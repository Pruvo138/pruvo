#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""KABUL — pre-push kancasi D1 senkronunu PUSH EDILEN COMMIT'ten mi besliyor?

  python3 tools/prepush-d1-kaynak-test.py

SORUN (olculen kusur, 9 Agu 2026):
`tools/kancalar/pre-push` d1-sync.py'yi BAYRAKSIZ cagiriyordu; d1-sync bayraksiz kosunca
katalogu CALISMA AGACINDAKI urunler.json'dan okur. Bes ev (KraL · MaCiT · KaaN · ArTisT ·
HocA) ayni checkout'u paylasiyor: bir oturumun YARIM parti urun degisikligi agacta dururken
BASKA bir oturum push ederse o yarim parti CANLI D1'e (Ege'nin okudugu katalog) yazilirdi —
ve hicbir sey kirmizi yakmaz, push YESIL doner. `--head` bayragi bu amacla MEVCUTTU ama
kancaya BAGLANMAMISTI.

BU TESTIN OLCTUGU SEY — DAVRANIS, BEYAN DEGIL:
Sentetik GERCEK git depolarinda (calisan uzak + kurulu kanca) GERCEK `git push` kosulur;
senkronun FIILEN okudugu katalog kaydedilir ve icerigi olculur. Kabuk taklidi YOK.

  A. commit'lenmemis urun senkrona GIRMEZ · commit'li urun GIRER (kontrol ayagi — yoksa
     "hicbir sey senkronlanmiyor" mutanti yesil gecerdi).
  B. KONTROL MUTANTI: cagridan bayrak sokulunce A KIRMIZI yanar (yanmazsa test hicbir sey
     olcmuyor demektir).
  C. KOPRU: `git push origin dal:main` — push edilen sha HEAD DEGIL. `--head` orada YANLIS
     agaci okurdu; kanca `--kaynak` ile push edilen commit'i cikarir.
  D. FAIL-CLOSED (K85): katalog push edilen commit'ten cikarilamazsa YA DA senkron
     ARIZA verirse push BLOKLANIR (rc != 0); calisma agacina SESSIZCE DUSMEZ.
  E. SURE TAVANI: her gercek push <= 30 sn (fail-slow = fail-open; asili kalan kol iptal
     edilir ve kapi hic olculmez).

CANLI D1'e / wrangler'a / AGA DOKUNMAZ: sentetik depodaki `tools/d1-sync.py` bir KAYIT
stub'idir; kaynak secimini GERCEK d1-sync.py'nin `kaynak_coz()` fonksiyonuna delege eder
(fikstur gercek davranisi taklit etmek zorunda degil — gercegini CAGIRIR), sonra yalnizca
okudugu katalogu diske yazar.
"""
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
from git_ortami import sentetik_git
import time

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(KOK, "tools")
KANCA_KAYNAGI = os.path.join(TOOLS, "kancalar", "pre-push")
GERCEK_SYNC = os.path.join(TOOLS, "d1-sync.py")
SURE_TAVANI = 30.0

gecen = [0]
kalan = [0]
sureler = []


def dogrula(ad, kosul, detay=""):
    if kosul:
        gecen[0] += 1
        print("  GECTI " + ad)
    else:
        kalan[0] += 1
        print("  KALDI " + ad + (" — " + detay if detay else ""))


# ── sentetik depo yardimcilari ────────────────────────────────────────────────
def _temiz_env():
    """GIT_* degiskenlerini SIL: bu test bir kanca icinden kosarsa (ya da baska bir
    git surecinin altinda) miras alinan GIT_DIR sentetik depoyu ANA depoya baglar."""
    env = dict(os.environ)
    for anahtar in list(env):
        if anahtar.startswith("GIT_"):
            del env[anahtar]
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    env["HOME"] = env.get("PRUVO_TEST_HOME", env.get("HOME", "/tmp"))
    return env


def _git(kok, *args, **kw):
    return sentetik_git(kok, *args, capture_output=True, text=True,
                         kimlik_ad="t", kimlik_eposta="t@t",
                         timeout=kw.get("zaman", 120))


def _urun(uid):
    return {"id": uid, "baslik": "urun %s" % uid, "kategori": "Oyun/Hobi", "marka": [],
            "fiyat": "100 TL", "gorseller": ["https://media.example/%s-1.jpg" % uid],
            "aciklama": "aciklama %s" % uid}


def _katalog_yaz(kok, idler):
    with open(os.path.join(kok, "urunler.json"), "w", encoding="utf-8") as f:
        json.dump([_urun(u) for u in idler], f, ensure_ascii=False)


def _yaz(yol, metin, calistirilabilir=False):
    os.makedirs(os.path.dirname(yol), exist_ok=True)
    with open(yol, "w", encoding="utf-8") as f:
        f.write(metin)
    if calistirilabilir:
        os.chmod(yol, os.stat(yol).st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


_KAPI_STUB = "#!/usr/bin/env python3\nimport sys\nsys.stdin.read()\nsys.exit(0)\n"

_KAYIT_STUB = '''#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SENTETIK KAYIT STUB'I — canli D1'e DOKUNMAZ.
Kaynak secimini GERCEK d1-sync.py'ye delege eder (taklit DEGIL), okudugu katalogu yazar."""
import argparse
import importlib.util
import json
import os
import sys

GERCEK = %(gercek)r
KAYIT = %(kayit)r

spec = importlib.util.spec_from_file_location("gercek_d1_sync", GERCEK)
m = importlib.util.module_from_spec(spec)
sys.modules["gercek_d1_sync"] = m
spec.loader.exec_module(m)

kok = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
m.KOK = kok
# 2 Ara 2026: --head HEAD'i KODUN checkout'undan (_KOD_KOK) okur; gercek kancada arac
# push eden deponun tools/'undadir -> stub da o depoyu gosterir.
m._KOD_KOK = kok
m.URUNLER = os.path.join(kok, "urunler.json")

ap = argparse.ArgumentParser()
ap.add_argument("--kaynak", default=None)
ap.add_argument("--head", action="store_true")
a, _artan = ap.parse_known_args()

# FAIL-CLOSED yol GERCEK fonksiyonda: cozulemezse sys.exit -> KAYIT YAZILMAZ.
yol, beyan, _gecici = m.kaynak_coz(a.kaynak, a.head)
if yol is None:
    yol, beyan = m.URUNLER, "calisma agaci"
with open(yol, encoding="utf-8") as f:
    d = json.load(f)
with open(KAYIT, "w", encoding="utf-8") as f:
    json.dump({"argv": sys.argv[1:], "beyan": beyan,
               "idler": [u.get("id") for u in d]}, f, ensure_ascii=False)
print("KAYIT: %%s" %% beyan)
'''


# SENTETIK ARIZA STUB'I (K85) — d1-sync'in D1 yazmasinda patladigini taklit eder.
# Kaynak secimini DELEGE ETMEZ: senkronun KENDISI basarisiz olursa kancanin
# fail-closed davranmasi gerektigini olcer (BASARISIZ kolu, ATLANDI kolu degil).
_HATA_STUB = "#!/usr/bin/env python3\nimport sys\nsys.exit(1)\n"

# SENTETIK "ATLANDI" STUB'I (K261, 20 Agu 2026) — d1-sync'in rc=4 kolunu taklit eder.
# rc=4 = BASKA MAKINE canli D1 lease tutuyor; yazma YAPILMAZ ama bu bir ARIZA DEGILDIR
# (aracin kendi docstring'i: "CI adimi bunu 0 sayar, emniyet agi zaten var: ucta kosan
# is + pre-push hook + d1-uzlastirici.yml"). Kanca bunu BASARISIZ sayarsa yayin
# yanlis-pozitif olarak durur — 20 Agu'da UC ust uste push boyle blokland.
_ATLANDI_STUB = "#!/usr/bin/env python3\nimport sys\nsys.exit(4)\n"

# SENTETIK "YARIS" STUB'I (26 Eyl 2026) — d1-sync'in rc=5 kolunu taklit eder: ayni
# makinede baska yazici ucustaydi / uzak bekleme sirasinda ayristi, yazma YAPILMADI.
_YARIS_STUB = ("#!/usr/bin/env python3\nimport sys\n"
               "sys.stderr.write('D1_SENKRON=YARIS SEBEP=YEREL_YARIS\\n')\nsys.exit(5)\n")

# ORTAM KAYIT STUB'I — kancanin d1-sync'e YARIS ortamini (bekleme + push sha) gecirip
# gecirmedigini olcer. %(kayit)r depo DISINDA bir dosya.
_ORTAM_STUB = '''#!/usr/bin/env python3
import json, os
with open(%(kayit)r, "w", encoding="utf-8") as f:
    json.dump({k: os.environ.get(k) for k in
               ("PRUVO_D1_YARIS_BEKLE_SN", "PRUVO_D1_PUSH_SHA")}, f)
'''


def fikstur_kur(tmp, ad, kanca_govdesi=None, sync_stub=None):
    """GERCEK git deposu + GERCEK uzak (bare) + KURULU pre-push kancasi.
    Doner: (depo_yolu, kayit_yolu)."""
    depo = os.path.join(tmp, ad)
    uzak = os.path.join(tmp, ad + "-uzak.git")
    kayit = os.path.join(tmp, ad + "-kayit.json")      # depo DISINDA: agaci kirletmez
    os.makedirs(depo)
    _git(tmp, "init", "-q", "--bare", uzak)
    _git(uzak, "symbolic-ref", "HEAD", "refs/heads/main")
    _git(depo, "init", "-q")
    _git(depo, "symbolic-ref", "HEAD", "refs/heads/main")
    _git(depo, "remote", "add", "origin", uzak)

    # Kancanin fail-closed on-kapilari: sentetik depoda stub (bu test onlari olcmez).
    _yaz(os.path.join(depo, "tools", "ci-kapsam-test.py"), _KAPI_STUB)
    _yaz(os.path.join(depo, "tools", "gecmis-geri-donus-kapisi.py"), _KAPI_STUB)
    shutil.copy2(os.path.join(TOOLS, "git_ortami.py"),
                 os.path.join(depo, "tools", "git_ortami.py"))
    stub = sync_stub if sync_stub is not None else \
        (_KAYIT_STUB % {"gercek": GERCEK_SYNC, "kayit": kayit})
    _yaz(os.path.join(depo, "tools", "d1-sync.py"), stub)

    govde = kanca_govdesi if kanca_govdesi is not None else \
        open(KANCA_KAYNAGI, encoding="utf-8").read()

    # 🔴 STUB KUMESI KANCA GOVDESINDEN TURER — ELLE DEFTERDEN DEGIL (14 Agu 2026).
    # Yukaridaki iki satir (ci-kapsam-test / gecmis-geri-donus) bir ZAMANLAR yeterliydi;
    # `ebebb966` kancaya yeni bir arac cagrisi ekleyince (is-akisi-kapisi.py, 0c) liste
    # bayatladi ve bu fikstur sentetik depoda olmayan araci arayip YANLIS-KIRMIZI verdi —
    # yayin tikandi. Ayni kor nokta ayni gun KARDES fiksturde de patladi
    # ([[kapsam-evrenini-cagri-grafindan-turet]]: ad/defter listesi BAYATLAR, cagri grafi
    # bayatlamaz). Artik govdedeki HER `tools/<ad>.py` referansi taranir; `GERCEK` kumesi
    # DISINDAKI her arac stub'lanir. Ne stub'landigi BASILIR: sessiz kapsam genislemesi
    # olmaz, operator hangi ayagin GERCEK hangisinin taklit oldugunu GORUR.
    # `GERCEK` DAR ve BILINCLIDIR: `d1-sync.py` bu testin OLCTUGU aractir (stub'lanirsa
    # test hicbir sey olcmez), `git_ortami.py` ise yukarida gercek kopyasiyla serilir.
    #
    # 🔴 TURETIM KABUK SEMANTIGINI IZLER — "hepsini stub'la" YANLISTI (14 Agu, olculdu):
    #   (1) `[ ! -f <arac> ] ... exit 1`  -> fail-closed ON KAPI: arac YOKSA kanca DURUR
    #                                       -> STUB SART.
    #   (2) `[ -f <arac> ]` (olumsuzlamasiz) -> OPSIYONEL/rapor kolu: arac YOKSA blok ATLANIR
    #                                       -> sentetik depoda YOK KALMALI. Stub'lanirsa blok
    #                                          KOSAR ve fikstur davranisi DEGISIR (bu tam da
    #                                          ilk denemede `RC1=1`'e yol acan hataydi).
    #   (3) varlik testi YOK, dogrudan cagri -> ZORUNLU -> STUB SART.
    gercek_araclar = {"d1-sync.py", "git_ortami.py"}
    stublanan, opsiyonel = [], []
    for arac in sorted(set(re.findall(r"tools/([A-Za-z0-9._-]+\.py)", govde))
                       - gercek_araclar):
        kacis = re.escape(arac)
        zorunlu = bool(re.search(r"!\s*-f\s+[^\n]*" + kacis, govde))
        opsiyonel_mu = (not zorunlu
                        and bool(re.search(r"(?<!!\s)-f\s+[^\n]*" + kacis, govde)))
        if opsiyonel_mu:
            opsiyonel.append(arac)
            continue
        arac_yolu = os.path.join(depo, "tools", arac)
        if not os.path.exists(arac_yolu):
            _yaz(arac_yolu, _KAPI_STUB)
            stublanan.append(arac)
    if stublanan:
        print("  fikstur[%s] govdeden turetilen ZORUNLU stub: %s"
              % (ad, ", ".join(stublanan)))
    if opsiyonel:
        print("  fikstur[%s] OPSIYONEL (bilerek YOK birakildi): %s"
              % (ad, ", ".join(opsiyonel)))

    _yaz(os.path.join(depo, ".git", "hooks", "pre-push"), govde, calistirilabilir=True)

    _katalog_yaz(depo, ["u-taban"])
    _git(depo, "add", "-A")
    _git(depo, "commit", "-q", "-m", "taban")
    _git(depo, "push", "-q", "origin", "main")
    if os.path.exists(kayit):
        os.unlink(kayit)                                # taban push'unun kaydi SAYILMAZ
    return depo, kayit


def push_et(depo, *arglar):
    """GERCEK push. Doner: (rc, cikti, sure)."""
    t0 = time.time()
    p = _git(depo, "push", *(arglar or ("origin", "main")))
    sure = time.time() - t0
    sureler.append((depo, sure))
    return p.returncode, (p.stdout or "") + (p.stderr or ""), sure


def kayit_oku(kayit):
    if not os.path.exists(kayit):
        return None
    with open(kayit, encoding="utf-8") as f:
        return json.load(f)


tmp = tempfile.mkdtemp(prefix="prepush-d1-kaynak-")
try:
    # ══ A) DAVRANIS AYAGI — GERCEK push, commit'siz urun senkrona GIRMEZ ══════════
    print("\n[A] DAVRANIS — gercek push: commit'lenmemis urun senkrona GIRIYOR mu?")
    depo_a, kayit_a = fikstur_kur(tmp, "a")
    _katalog_yaz(depo_a, ["u-commitli", "u-taban"])
    _git(depo_a, "add", "urunler.json")
    _git(depo_a, "commit", "-q", "-m", "commitli urun")
    # 🔴 FIKSTUR AYIRT EDICI OLMAK ZORUNDA: agac commit'ten SAPMALI, yoksa iki kaynak
    # ayni sonucu verir ve eksen sessizce olculmez olur ([[fikstur-degeri-mutasyon-koru]]).
    _katalog_yaz(depo_a, ["u-COMMITSIZ", "u-commitli", "u-taban"])
    rc_a, cikti_a, sure_a = push_et(depo_a)
    kyt_a = kayit_oku(kayit_a)
    dogrula("A0 push BASARILI (rc=0) — kanca yayini bloklamadi", rc_a == 0,
            "rc=%d %s" % (rc_a, cikti_a[-300:]))
    dogrula("A1 senkron FIILEN kostu (kayit yazildi) — 'hic kosmadi' mutanti burada duser",
            kyt_a is not None, "kayit YOK")
    if kyt_a:
        dogrula("A2 🔴 commit'lenmemis urun senkrona GIRMEDI (okunan: %s)" % kyt_a["idler"],
                "u-COMMITSIZ" not in kyt_a["idler"], str(kyt_a["idler"]))
        dogrula("A3 KONTROL AYAGI: commit'li urun GIRDI (senkron bos degil)",
                "u-commitli" in kyt_a["idler"] and "u-taban" in kyt_a["idler"],
                str(kyt_a["idler"]))
        dogrula("A4 kanca bayragi FIILEN gecirdi (argv=%s)" % kyt_a["argv"],
                "--head" in kyt_a["argv"], str(kyt_a["argv"]))
        dogrula("A5 kaynak beyani COMMIT'LI HEAD diyor (operator hangi agactan "
                "kostugunu GORUR): %s" % kyt_a["beyan"], "HEAD" in kyt_a["beyan"],
                kyt_a["beyan"])

    # KONTROL AYAGI 2 — ayni urun COMMIT'lenince senkrona GIRER (tek yon olculseydi
    # "hep bos senkronluyor" mutanti de gecerdi).
    # Idempotent: yukaridaki A1 KIRMIZI ise kayit hic yazilmamistir. Ciplak `unlink`
    # burada FileNotFoundError firlatip TUM testi TRACEBACK'e dusuruyordu — kirmizi bir
    # IDDIA, tanisiz bir COKMEYE donusuyordu. Kardes kalip satir 181-182'de zaten boyle.
    if os.path.exists(kayit_a):
        os.unlink(kayit_a)
    _git(depo_a, "add", "urunler.json")
    _git(depo_a, "commit", "-q", "-m", "artik commitli")
    rc_a2, cikti_a2, _ = push_et(depo_a)
    kyt_a2 = kayit_oku(kayit_a)
    dogrula("A6 KONTROL: AYNI urun commit'lenip push edilince senkrona GIRDI",
            rc_a2 == 0 and kyt_a2 is not None and "u-COMMITSIZ" in kyt_a2["idler"],
            "rc=%d kayit=%s" % (rc_a2, kyt_a2 and kyt_a2["idler"]))

    # ══ B) KONTROL MUTANTI — bayrak sokulunce A KIRMIZI yanmali ══════════════════
    print("\n[B] KONTROL MUTANTI — cagridan bayrak sokulunce eksen KIRMIZI yaniyor mu?")
    ham = open(KANCA_KAYNAGI, encoding="utf-8").read()
    mutant = ham.replace('python3 "$sync" "$@"\nd1_rc=$?', 'python3 "$sync"\nd1_rc=$?')
    dogrula("B0 mutasyon FIILEN uygulandi (govde degisti) — uygulanmayan mutant "
            "'oldurulmus' sanilirdi", mutant != ham,
            "cagri satiri bulunamadi: 'python3 \"$sync\" \"$@\"' + 'd1_rc=$?'")
    depo_b, kayit_b = fikstur_kur(tmp, "b", kanca_govdesi=mutant)
    _katalog_yaz(depo_b, ["u-commitli", "u-taban"])
    _git(depo_b, "add", "urunler.json")
    _git(depo_b, "commit", "-q", "-m", "commitli urun")
    _katalog_yaz(depo_b, ["u-COMMITSIZ", "u-commitli", "u-taban"])
    rc_b, _cikti_b, _ = push_et(depo_b)
    kyt_b = kayit_oku(kayit_b)
    dogrula("B1 🔴 MUTANT: bayraksiz cagri commit'lenmemis urunu senkrona SOKUYOR "
            "(eski kusur birebir ureriyor) — A2 bu mutantta KIRMIZI yanardi",
            rc_b == 0 and kyt_b is not None and "u-COMMITSIZ" in kyt_b["idler"],
            "rc=%d kayit=%s" % (rc_b, kyt_b and kyt_b["idler"]))
    dogrula("B2 MUTANTTA argv BOS (bayrak fiilen kaybolmus)",
            kyt_b is not None and kyt_b["argv"] == [], str(kyt_b and kyt_b["argv"]))

    # ══ C) KOPRU — push edilen sha HEAD DEGIL (`git push origin dal:main`) ════════
    print("\n[C] KOPRU — push edilen sha HEAD degil: `--head` YANLIS agaci okurdu")
    depo_c, kayit_c = fikstur_kur(tmp, "c")
    _git(depo_c, "checkout", "-q", "-b", "dal")
    _katalog_yaz(depo_c, ["u-DALDA", "u-taban"])
    _git(depo_c, "add", "urunler.json")
    _git(depo_c, "commit", "-q", "-m", "dal urunu")
    _git(depo_c, "checkout", "-q", "main")              # HEAD = main (u-DALDA YOK)
    _katalog_yaz(depo_c, ["u-COMMITSIZ", "u-taban"])    # agac ayrica KIRLI
    rc_c, cikti_c, _ = push_et(depo_c, "origin", "dal:main")
    kyt_c = kayit_oku(kayit_c)
    dogrula("C0 push BASARILI (rc=0)", rc_c == 0, "rc=%d %s" % (rc_c, cikti_c[-300:]))
    dogrula("C1 senkron kostu ve PUSH EDILEN commit'i okudu (u-DALDA VAR)",
            kyt_c is not None and "u-DALDA" in kyt_c["idler"],
            str(kyt_c and kyt_c["idler"]))
    dogrula("C2 🔴 KIRLI AGAC yine GIRMEDI (u-COMMITSIZ YOK)",
            kyt_c is not None and "u-COMMITSIZ" not in kyt_c["idler"],
            str(kyt_c and kyt_c["idler"]))
    dogrula("C3 bu kolda kanca `--kaynak` kullandi (`--head` HEAD=main'i okurdu, "
            "u-DALDA'yi KACIRIRDI): argv=%s" % (kyt_c and kyt_c["argv"]),
            kyt_c is not None and "--kaynak" in kyt_c["argv"] and
            "--head" not in kyt_c["argv"], str(kyt_c and kyt_c["argv"]))

    # ══ D) FAIL-CLOSED — kaynak cozulemezse senkron KOSMAZ, agaca DUSMEZ ══════════
    print("\n[D] FAIL-CLOSED — push edilen commit'ten katalog cikarilamazsa")
    depo_d, kayit_d = fikstur_kur(tmp, "d")
    _git(depo_d, "rm", "-q", "urunler.json")
    _git(depo_d, "commit", "-q", "-m", "katalog silindi")
    _katalog_yaz(depo_d, ["u-AGACTA-KALDI"])            # agacta HALA katalog var
    rc_d, cikti_d, _ = push_et(depo_d)
    kyt_d = kayit_oku(kayit_d)
    dogrula("D1 🔴 kaynak cozulemedi -> senkron CALISMA AGACINA DUSMEDI (kayit YOK)",
            kyt_d is None, str(kyt_d and kyt_d["idler"]))
    dogrula("D2 🔴 FAIL-CLOSED (K85): senkron ARIZA -> push BLOKLANDI (rc != 0)",
            rc_d != 0, "rc=%d %s" % (rc_d, cikti_d[-300:]))

    # D3 — KOPRU kolunun fail-closed'i (kancanin KENDI kodu; D1 d1-sync'in kodu).
    depo_d2, kayit_d2 = fikstur_kur(tmp, "d2")
    _git(depo_d2, "checkout", "-q", "-b", "dal2")
    _git(depo_d2, "rm", "-q", "urunler.json")
    _git(depo_d2, "commit", "-q", "-m", "dalda katalog silindi")
    _git(depo_d2, "checkout", "-q", "main")
    _katalog_yaz(depo_d2, ["u-AGACTA-KALDI"])
    rc_d2, cikti_d2, _ = push_et(depo_d2, "origin", "dal2:main")
    kyt_d2 = kayit_oku(kayit_d2)
    dogrula("D3 KOPRU kolu da fail-closed: kayit YOK ve kanca KOSULAMADI gerekcesini BASTI",
            kyt_d2 is None and "D1 SENKRONU KOSULAMADI" in cikti_d2,
            "rc=%d kayit=%s cikti=%s" % (rc_d2, kyt_d2, cikti_d2[-300:]))
    dogrula("D4 🔴 KOPRU fail-closed kolu push'u BLOKLADI (rc != 0)", rc_d2 != 0,
            "rc=%d" % rc_d2)

    # ══ D5/D6) BASARISIZ kolu — senkron ARIZA verince push BLOKLANIR (K85) ══════
    print("\n[D5/D6] FAIL-CLOSED (K85) — senkron ARIZA verince push BLOKLANIR")
    depo_d3, _kayit_d3 = fikstur_kur(tmp, "d3", sync_stub=_HATA_STUB)
    _katalog_yaz(depo_d3, ["u-commitli", "u-taban"])
    _git(depo_d3, "add", "urunler.json")
    _git(depo_d3, "commit", "-q", "-m", "commitli urun")
    rc_d3, cikti_d3, _ = push_et(depo_d3)
    dogrula("D5a 🔴 senkron ARIZA -> push BLOKLANDI (rc != 0)", rc_d3 != 0,
            "rc=%d %s" % (rc_d3, cikti_d3[-300:]))
    dogrula("D5b gerekce BASILIYOR (PUSH DURDURULDU — D1 SENKRONU BASARISIZ)",
            "PUSH DURDURULDU" in cikti_d3 and "D1 SENKRONU BASARISIZ" in cikti_d3,
            cikti_d3[-300:])

    # D6 — KONTROL MUTANTI: BASARISIZ kolu fail-open'a cevrilince D5 KIRMIZI yanmali
    ham_fc = open(KANCA_KAYNAGI, encoding="utf-8").read()
    mutant_fc = ham_fc.replace(
        '[ -n "$kaynak_gecici" ] && rm -f "$kaynak_gecici"\n  exit 1\nfi',
        '[ -n "$kaynak_gecici" ] && rm -f "$kaynak_gecici"\n  exit 0\nfi')
    dogrula("D6a mutasyon FIILEN uygulandi (fail-open'a cevrildi)", mutant_fc != ham_fc,
            "hedef dizi bulunamadi")
    depo_d4, _kayit_d4 = fikstur_kur(tmp, "d4", kanca_govdesi=mutant_fc,
                                     sync_stub=_HATA_STUB)
    _katalog_yaz(depo_d4, ["u-commitli", "u-taban"])
    _git(depo_d4, "add", "urunler.json")
    _git(depo_d4, "commit", "-q", "-m", "commitli urun")
    rc_d4, _cikti_d4, _ = push_et(depo_d4)
    dogrula("D6b 🔴 MUTANT: senkron ARIZA vermesine ragmen push GECTI (fail-open)",
            rc_d4 == 0, "rc=%d" % rc_d4)

    # ══ G) K261 — rc=4 "ATLANDI" ile rc!=0 "BASARISIZ" AYRI kollardir ════════════
    # OLCULEN ARIZA (20 Agu 2026, KraL): kanca `if ! python3 "$sync" "$@"` ile HER
    # sifir-disi kodu BASARISIZ sayiyordu. `d1-sync.py` rc=4'u "baska makine canli
    # lease tutuyor, yazma ATLANDI" icin ayirmis ve CI adimi onu ACIKCA 0 sayiyor —
    # gerekcesinde emniyet aglarindan biri olarak TAM DA BU KANCAYI sayiyor. Iki
    # tuketici AYNI rc'yi TERS okuyordu; sonuc: `d1-sync.py --durum` bes eksende
    # YESIL iken UC ust uste push yanlis-pozitif olarak bloklandi.
    # 🔴 IKI YON DE OLCULUR: rc=4 GECER **ve** rc=1 BLOKLAR. Tek yon olcmek
    # "gevsetme"yi kutsardi.
    print("\n[G] K261 — rc=4 ATLANDI gecer, rc!=0 BASARISIZ bloklar (IKI YON)")
    depo_g1, kayit_g1 = fikstur_kur(tmp, "g1", sync_stub=_ATLANDI_STUB)
    _katalog_yaz(depo_g1, ["u-commitli", "u-taban"])
    _git(depo_g1, "add", "urunler.json")
    _git(depo_g1, "commit", "-q", "-m", "commitli urun")
    rc_g1, cikti_g1, _ = push_et(depo_g1)
    dogrula("G1 🔴 rc=4 (lease CANLI) -> push GECTI (rc=0); yanlis-pozitif blok YOK",
            rc_g1 == 0, "rc=%d %s" % (rc_g1, cikti_g1[-300:]))
    dogrula("G2 gerekce BASILIYOR ve 'BASARISIZ' DEMIYOR (sessiz gecis DEGIL)",
            "D1 SENKRONU ATLANDI (rc=4)" in cikti_g1
            and "D1 SENKRONU BASARISIZ" not in cikti_g1, cikti_g1[-300:])

    # G3 — HEDEF MUTANT: rc=4 kolu kaldirilir (eski davranisa donus).
    ham_g = open(KANCA_KAYNAGI, encoding="utf-8").read()
    mutant_g = ham_g.replace(
        'if [ "$d1_rc" = "4" ]; then', 'if [ "$d1_rc" = "9999" ]; then')
    dogrula("G3a mutasyon FIILEN uygulandi (rc=4 kolu erisilemez kilindi)",
            mutant_g != ham_g, "hedef dizi bulunamadi: 'if [ \"$d1_rc\" = \"4\" ]; then'")
    depo_g2, _kayit_g2 = fikstur_kur(tmp, "g2", kanca_govdesi=mutant_g,
                                     sync_stub=_ATLANDI_STUB)
    _katalog_yaz(depo_g2, ["u-commitli", "u-taban"])
    _git(depo_g2, "add", "urunler.json")
    _git(depo_g2, "commit", "-q", "-m", "commitli urun")
    rc_g2, _cikti_g2, _ = push_et(depo_g2)
    dogrula("G3b 🔴 MUTANT: rc=4 kolu olunce G1 OLDU (push yine BLOKLANDI) — "
            "K261'in birebir eski hali", rc_g2 != 0, "rc=%d" % rc_g2)

    # G3c — HEDEF-KOL ATFI: AYNI mutant altinda rc=1 kolu DEGISMEMELI. Degisirse
    # mutant "blokladi" degil "her seyi blokladi" demek olurdu ve G3b hedef kola
    # ATFEDILEMEZDI ([[ad-iki-rolde-mutanti-golgeler]]).
    depo_g3, _kayit_g3 = fikstur_kur(tmp, "g3", kanca_govdesi=mutant_g,
                                     sync_stub=_HATA_STUB)
    _katalog_yaz(depo_g3, ["u-commitli", "u-taban"])
    _git(depo_g3, "add", "urunler.json")
    _git(depo_g3, "commit", "-q", "-m", "commitli urun")
    rc_g3, cikti_g3, _ = push_et(depo_g3)
    dogrula("G3c HEDEF-KOL ATFI: ayni mutantta rc=1 kolu AYNEN bloklamaya devam etti "
            "(mutant rc=4 kolunu oldurdu, blogun tamamini degil)",
            rc_g3 != 0 and "D1 SENKRONU BASARISIZ" in cikti_g3,
            "rc=%d %s" % (rc_g3, cikti_g3[-300:]))

    # G4 — GEVSETME KONTROLU: BASARISIZ kolu susturulursa rc=1 GECER. Bu mutant,
    # onarimin "her sifir-disi kodu affetmeye" kaymadigini kanitlar.
    mutant_g4 = ham_g.replace(
        'elif [ "$d1_rc" != "0" ]; then', 'elif [ "$d1_rc" = "9999" ]; then')
    dogrula("G4a mutasyon FIILEN uygulandi (BASARISIZ kolu erisilemez kilindi)",
            mutant_g4 != ham_g,
            "hedef dizi bulunamadi: 'elif [ \"$d1_rc\" != \"0\" ]; then'")
    depo_g4, _kayit_g4 = fikstur_kur(tmp, "g4", kanca_govdesi=mutant_g4,
                                     sync_stub=_HATA_STUB)
    _katalog_yaz(depo_g4, ["u-commitli", "u-taban"])
    _git(depo_g4, "add", "urunler.json")
    _git(depo_g4, "commit", "-q", "-m", "commitli urun")
    rc_g4, _cikti_g4, _ = push_et(depo_g4)
    dogrula("G4b 🔴 MUTANT: BASARISIZ kolu olunce rc=1 GECTI — demek ki TABANDA o kol "
            "GERCEKTEN blokluyor (onarim gevsetme DEGIL, AYIRIM)",
            rc_g4 == 0, "rc=%d" % rc_g4)

    # ══ H) YEREL YARIS (26 Eyl 2026) — rc=5 AYRI kol + ortam GECIRILIYOR ══════════
    # OLCULEN SAHTE RED: iki push ayni anda senkronlarken ikincisi yerel flock'a carpip
    # rc=1 ("BASARISIZ") verdi, `--durum` hemen ardindan uyusmaz 0 dedi. d1-sync artik
    # YARIS'i rc=5 ile ayirir ve kancanin gecirdigi ortamla BEKLEYIP yeniden olcer
    # (davranis: tools/d1-yaris-test.py). Burada kancanin IKI yuzu olculur.
    print("\n[H] YEREL YARIS — rc=5 ayri gerekceyle bloklar, ortam d1-sync'e gecer")
    depo_h1, _k = fikstur_kur(tmp, "h1", sync_stub=_YARIS_STUB)
    _katalog_yaz(depo_h1, ["u-commitli", "u-taban"])
    _git(depo_h1, "add", "urunler.json")
    _git(depo_h1, "commit", "-q", "-m", "commitli urun")
    rc_h1, cikti_h1, _ = push_et(depo_h1)
    dogrula("H1 rc=5 (yazma YAPILMADI) -> push BLOKLANDI (rc != 0)", rc_h1 != 0,
            "rc=%d" % rc_h1)
    dogrula("H2 gerekce YARIS diyor, 'BASARISIZ' DEMIYOR (sahte ariza metni yok)",
            "D1 YARISI (rc=5)" in cikti_h1 and "D1 SENKRONU BASARISIZ" not in cikti_h1,
            cikti_h1[-300:])

    ham_h = open(KANCA_KAYNAGI, encoding="utf-8").read()
    mutant_h = ham_h.replace('if [ "$d1_rc" = "5" ]; then', 'if [ "$d1_rc" = "9999" ]; then')
    dogrula("H3a mutasyon FIILEN uygulandi (rc=5 kolu erisilemez)", mutant_h != ham_h)
    depo_h3, _k = fikstur_kur(tmp, "h3", kanca_govdesi=mutant_h, sync_stub=_YARIS_STUB)
    _katalog_yaz(depo_h3, ["u-commitli", "u-taban"])
    _git(depo_h3, "add", "urunler.json")
    _git(depo_h3, "commit", "-q", "-m", "commitli urun")
    rc_h3, cikti_h3, _ = push_et(depo_h3)
    dogrula("H3b 🔴 MUTANT: rc=5 kolu olunce YARIS yine 'BASARISIZ' diye basildi "
            "(H2 bu mutantta KIRMIZI yanardi)",
            rc_h3 != 0 and "D1 SENKRONU BASARISIZ" in cikti_h3
            and "D1 YARISI" not in cikti_h3, cikti_h3[-300:])

    kayit_h4 = os.path.join(tmp, "h4-ortam.json")
    depo_h4, _k = fikstur_kur(tmp, "h4", sync_stub=_ORTAM_STUB % {"kayit": kayit_h4})
    _katalog_yaz(depo_h4, ["u-commitli", "u-taban"])
    _git(depo_h4, "add", "urunler.json")
    _git(depo_h4, "commit", "-q", "-m", "commitli urun")
    sha_h4 = _git(depo_h4, "rev-parse", "HEAD").stdout.strip()
    rc_h4, cikti_h4, _ = push_et(depo_h4)
    ort_h4 = kayit_oku(kayit_h4) or {}
    dogrula("H4 kanca d1-sync'e PUSH EDILEN sha'yi ve pozitif bekleme tavanini GECIRDI "
            "(sha=%s bekle=%s)" % (str(ort_h4.get("PRUVO_D1_PUSH_SHA"))[:12],
                                   ort_h4.get("PRUVO_D1_YARIS_BEKLE_SN")),
            rc_h4 == 0 and ort_h4.get("PRUVO_D1_PUSH_SHA") == sha_h4
            and float(ort_h4.get("PRUVO_D1_YARIS_BEKLE_SN") or 0) > 0,
            "rc=%d ortam=%s %s" % (rc_h4, ort_h4, cikti_h4[-200:]))
    mutant_h5 = ham_h.replace('PRUVO_D1_YARIS_BEKLE_SN=480 PRUVO_D1_PUSH_SHA="$push_sha" '
                              'python3 "$sync" "$@"', 'python3 "$sync" "$@"')
    dogrula("H5a mutasyon FIILEN uygulandi (ortam cagridan sokuldu)", mutant_h5 != ham_h)
    kayit_h5 = os.path.join(tmp, "h5-ortam.json")
    depo_h5, _k = fikstur_kur(tmp, "h5", kanca_govdesi=mutant_h5,
                              sync_stub=_ORTAM_STUB % {"kayit": kayit_h5})
    _katalog_yaz(depo_h5, ["u-commitli", "u-taban"])
    _git(depo_h5, "add", "urunler.json")
    _git(depo_h5, "commit", "-q", "-m", "commitli urun")
    push_et(depo_h5)
    ort_h5 = kayit_oku(kayit_h5) or {}
    dogrula("H5b 🔴 MUTANT: ortam sokulunce d1-sync push sha'yi GORMEDI (H4 KIRMIZI yanardi)",
            not ort_h5.get("PRUVO_D1_PUSH_SHA"), str(ort_h5))

    # ══ I) KUCUK KAPAK — ITILEN commit'in katalogu (23 Ara 2026) ══════════════════
    # Olculen vaka: worktree'den itiste ana kopya gerideydi, kapak adimi eski katalogu
    # okudu (THUMB_URETILEN=0, 759 kapak eksik). Kanca itilen sha'yi FIILEN gecirmeli.
    print("\n[I] KUCUK KAPAK — kanca itilen commit'i geciriyor mu")

    def _kapak_vakasi(ad, govde):
        iz = os.path.join(tmp, ad + "-kapak.json")
        depo, _k = fikstur_kur(tmp, ad, kanca_govdesi=govde)
        _yaz(os.path.join(depo, "tools", "thumbnail-uret.py"),
             "import json, sys\njson.dump(sys.argv[1:], open(%r, 'w'))\n" % iz)
        _katalog_yaz(depo, ["u-commitli", "u-taban"])
        _git(depo, "add", "-A")
        _git(depo, "commit", "-q", "-m", "commitli urun")
        sha = _git(depo, "rev-parse", "HEAD").stdout.strip()
        rc, _c, _s = push_et(depo)
        return rc, kayit_oku(iz), sha

    ham_i = open(KANCA_KAYNAGI, encoding="utf-8").read()
    rc_i, argv_i, sha_i = _kapak_vakasi("i1", ham_i)
    dogrula("I1 🔴 kapak adimi itilen commit'le kostu (argv=%s)" % argv_i,
            rc_i == 0 and argv_i == ["--commit", sha_i], "rc=%d sha=%s" % (rc_i, sha_i))
    mutant_i = ham_i.replace('python3 "$thumb" --commit "$push_sha"; then', 'python3 "$thumb"; then')
    dogrula("I2a mutasyon FIILEN uygulandi (commit cagridan sokuldu)", mutant_i != ham_i)
    rc_i2, argv_i2, _sha = _kapak_vakasi("i2", mutant_i)
    dogrula("I2b 🔴 MUTANT: commit sokulunce kapak adimi calisma agacina bakar (I1 KIRMIZI "
            "yanardi)", rc_i2 == 0 and argv_i2 == [], str(argv_i2))

    # ══ E) SURE TAVANI — fail-slow = fail-open ═══════════════════════════════════
    print("\n[E] SURE — asili kalan kol iptal edilir, kapi HIC olculmez")
    en_uzun = max(s for _d, s in sureler) if sureler else 0.0
    dogrula("E1 her gercek push <= %.0f sn (olculen en uzun: %.1f sn, %d push)"
            % (SURE_TAVANI, en_uzun, len(sureler)), en_uzun <= SURE_TAVANI,
            "%.1f sn" % en_uzun)

    # ══ F) KAYNAK CAPASI (ucuz, yapisal) ═════════════════════════════════════════
    print("\n[F] KAYNAK CAPASI — izlenen kanca kaynagi")
    dogrula("F1 izlenen kaynakta HER IKI kol da var (--head + --kaynak)",
            "--head" in ham and "--kaynak" in ham)
    dogrula("F2 bayat beyan yok: eski 'calisma agacindaki urunler.json'u okur' NOTU "
            "kaldirilmis", "calisma agacindaki urunler.json'u okur" not in ham)
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print("\nNE OLCULMEDI (beyan):")
print("  1. CANLI D1: sentetik depodaki d1-sync bir KAYIT stub'idir (kaynak secimini")
print("     GERCEK kaynak_coz()'e delege eder, ama D1'e YAZMAZ). Yazma yolunun kendisi")
print("     tools/d1-kaynak-test.py + tools/d1-sync-durum-test.py eksenlerindedir.")
print("  2. Kancanin ON kapilari (ci-kapsam, gecmis-geri-donus) burada STUB'dir; onlarin")
print("     kablolamasi tools/kanca-kablolama-nobeti.py'de olculur.")
print("  3. Kurulu kopyanin izlenen kaynakla ayni olmasi burada olculmez -> ")
print("     tools/kanca-nobeti.py + kanca-kur.py --tazele.")

print("\nSONUC: %d gecti, %d kaldi" % (gecen[0], kalan[0]))
sys.exit(1 if kalan[0] else 0)
