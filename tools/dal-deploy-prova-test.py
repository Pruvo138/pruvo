#!/usr/bin/env python3
"""tools/dal-deploy-prova.py kabul bataryasi — sentetik git deposu + kucuk deploy.yml fiksturu.

Vakalar:
  (Y) yesil adimlar -> YESIL (sayilar BIREBIR)
  (K) bir komut rc 1 -> KIRMIZI, ayni adimin sonraki satiri ve sonraki adimlar YINE kosulur
  (C) capa adimi (bas ya da son) yok -> OLCULEMEDI sebep=capa-yok rc 2
  (S) env'de `secrets.` / `${{` -> OLCULEMEDI sayilir, kosulmaz, YESIL'e girmez
  (H) --haric -> KOSULMADI
  (D) agac kosum oncesi kirli -> OLCULEMEDI sebep=agac-kirli
  (A) adim agaci kirletir -> AGAC_KIRLETILDI + rc 1
  (A2) serit-a2 adimi kirmizi -> KIRMIZI (23 Ara vakasi) · kurulum adimi KOSULMAZ ·
      serit-a2 job'i yok -> OLCULEMEDI
  (EK) `deploy: needs` icindeki ek serit (serit-a5) adimi kirmizi -> KIRMIZI · job yoksa OLCULEMEDI
  (P) PyYAML ve satir ayristiricisi AYNI adim listesini verir (fikstur + GERCEK deploy.yml)
  (G) GERCEK deploy.yml'den turetilen liste "Reklam atif halkasi kapisi" ile baslar, foto adimini icerir, >=10 adim
MUTANTLAR (izole kopyada; canli araca ASLA yazilmaz): turetme bos liste -> (Y)/(G) · ilk kirmizida
dur -> (K) · secret adimi yesil -> (S). Mutantin beklenen kirmizi kumesi kirmizi kumenin alt kumesi
degilse SURVIVOR.

--agir: M4/M5 KABUL VAKASI (14 Eki, Pages 38505301885). `git archive HEAD` -> gecici dizin, temiz
ortamla `git init`+commit; kopyada foto-uretec-kosucu-test.py M4 beklenen kumesi `{"T4"}`'e geri
cevrilir -> prova KIRMIZI ve ilk= foto adimi; bozulmamis kopya -> YESIL. Varsayilan kosumda ATLANIR.

Ag YOK, canli agaca YAZMAZ; gecici dizinler is bitince silinir (GECICI_DIZIN_KALAN=0 basilir).
"""
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time

EV = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARAC = os.path.join(EV, "tools", "dal-deploy-prova.py")
CAPA_BAS = "Reklam atif halkasi kapisi"
FOTO_KOSUCU = "Fotograf uretim kosucusu kabul testi"
GECICI = []

sys.path.insert(0, os.path.join(EV, "tools"))
from git_ortami import sentetik_git  # noqa: E402

FIKSTUR = """name: fikstur
on:
  push:
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - name: "Serit derinlik olcumu (build job'i, aralik disi)"
        run: echo build
  serit-a3:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0
      - name: Onceki adim (aralik disi)
        run: exit 1
      # yorum satiri adimlar arasinda
      - name: %(BAS)s (fikstur)
        run: |
          echo bir
          %(KOMUT)s
          echo iki

      - name: "Ikinci adim: tirnakli"
        run: echo ikinci > /dev/null
      - name: Secretli adim
        env:
          %(ENV)s
        run: echo secret
      - name: "Kanca kablosu (fikstur)"
        if: ${{ !cancelled() }}
        run: echo kanca
      - name: Son adim
        run: |
          %(SON)s
      - name: "%(SONCAPA)s (kalan kirmizi)"
        if: failure()
        run: exit 1
  %(A2JOB)s:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Kurulum
        run: pip install pruvo-olmayan-paket
      - name: "Yalniz Pages adimi (a2)"
        run: %(A2)s
      - name: "Serit derinlik olcumu (a2)"
        if: failure()
        run: exit 1
  deploy:
    needs: [serit-a3, %(A2JOB)s%(EKNEEDS)s]
    runs-on: ubuntu-latest
    steps:
      - run: echo deploy
"""


def fikstur(KOMUT="true", ENV="ANAHTAR: ${{ secrets.GIZLI }}", SON="echo son", BAS=CAPA_BAS,
            SONCAPA="Serit derinlik olcumu", A2="echo a2", A2JOB="serit-a2", EKNEEDS="", EKJOB=""):
    return FIKSTUR.replace("  deploy:\n", EKJOB + "  deploy:\n") % dict(EKNEEDS=EKNEEDS, A2=A2, A2JOB=A2JOB, KOMUT=KOMUT, ENV=ENV, SON=SON, BAS=BAS, SONCAPA=SONCAPA)


def temiz_ortam():
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return env


def gecici(onek="dal-prova-test-"):
    d = tempfile.mkdtemp(prefix=onek)
    GECICI.append(d)
    return d


_BOS_KANCA = []


def git(cwd, *arg):
    # Kanonik yol (GIT_* baglami temizlenir — kanca icinde kosarsa gercek depoyu bozmaz);
    # bos kanca dizini: global core.hooksPath'teki gercek kancalar kopyada KOSMAZ.
    if not _BOS_KANCA:
        _BOS_KANCA.append(gecici("dal-prova-kanca-"))
    r = sentetik_git(cwd, *arg, ayarlar=("-c", "core.hooksPath=" + _BOS_KANCA[0], "-c", "commit.gpgsign=false",
                                         "-c", "core.autocrlf=false"),
                     capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError("git %s rc=%d: %s" % (" ".join(arg), r.returncode, r.stderr.strip()[-300:]))
    return r.stdout


def depo(yml):
    d = gecici()
    os.makedirs(os.path.join(d, ".github", "workflows"))
    with open(os.path.join(d, ".github", "workflows", "deploy.yml"), "w", encoding="utf-8") as f:
        f.write(yml)
    git(d, "init", "-q")
    git(d, "add", "-A")
    git(d, "commit", "-q", "-m", "fikstur")
    return d


def kos(arac, agac, *ek):
    r = subprocess.run([sys.executable, arac, agac, *ek], capture_output=True, text=True,
                       env=temiz_ortam(), stdin=subprocess.DEVNULL, timeout=3600)
    satirlar = r.stdout.rstrip("\n").split("\n")
    return r.returncode, r.stdout, satirlar[-1] if satirlar else ""


# ----------------------------------------------------------------------------- vakalar
def v_Y(arac):
    rc, _, son = kos(arac, depo(fikstur()))
    return rc == 0 and son == "DAL_PROVA=YESIL kosulan=5 kirmizi=0 olculemedi=1 kosulmadi=2", "rc=%d %s" % (rc, son)


def v_K(arac):
    rc, out, son = kos(arac, depo(fikstur(KOMUT="false", SON="echo son-adim-kostu")))
    ok = (rc == 1 and son == "DAL_PROVA=KIRMIZI kirmizi=1 ilk=%s (fikstur)" % CAPA_BAS
          and "rc=1 sure=" in out and ":: echo iki" in out
          and ":: echo son-adim-kostu" in out and "ADIM=Son adim HAL=YESIL" in out
          and "ADIM=Ikinci adim: tirnakli HAL=YESIL" in out)
    return ok, "rc=%d %s" % (rc, son)


def v_C(arac):
    sonuc = []
    for yml in (fikstur(BAS="Fotograf kabul testi"), fikstur(SONCAPA="Derinlik")):
        rc, _, son = kos(arac, depo(yml))
        sonuc.append((rc, son))
    ok = all(rc == 2 and son == "DAL_PROVA=OLCULEMEDI sebep=capa-yok" for rc, son in sonuc)
    return ok, " | ".join("rc=%d %s" % x for x in sonuc)


def v_S(arac):
    sonuc = []
    for env in ("ANAHTAR: ${{ secrets.GIZLI }}", "SHA: ${{ github.sha }}"):
        rc, out, son = kos(arac, depo(fikstur(ENV=env)))
        sonuc.append(rc == 0 and "ADIM=Secretli adim HAL=OLCULEMEDI sebep=secret" in out
                     and ":: echo secret" not in out
                     and son == "DAL_PROVA=YESIL kosulan=5 kirmizi=0 olculemedi=1 kosulmadi=2")
    return all(sonuc), "env-vakalari=%s" % sonuc


def v_H(arac):
    rc, out, son = kos(arac, depo(fikstur()), "--haric", "Kanca kablosu")
    ok = (rc == 0 and "ADIM=Kanca kablosu (fikstur) HAL=KOSULMADI sebep=haric" in out
          and ":: echo kanca" not in out
          and son == "DAL_PROVA=YESIL kosulan=4 kirmizi=0 olculemedi=1 kosulmadi=3")
    return ok, "rc=%d %s" % (rc, son)


def v_D(arac):
    d = depo(fikstur())
    with open(os.path.join(d, "yabanci.txt"), "w") as f:
        f.write("x\n")
    rc, out, son = kos(arac, d)
    return rc == 2 and son == "DAL_PROVA=OLCULEMEDI sebep=agac-kirli" and "KOMUT" not in out, "rc=%d %s" % (rc, son)


def v_A(arac):
    rc, out, son = kos(arac, depo(fikstur(SON="touch kirli.txt")))
    return rc == 1 and "AGAC_KIRLETILDI=kirli.txt" in out and son.startswith("DAL_PROVA=KIRMIZI"), "rc=%d %s" % (rc, son)


def v_A2(arac):
    rc, out, son = kos(arac, depo(fikstur(A2="exit 3")))
    kirmizi_ok = (rc == 1 and son == "DAL_PROVA=KIRMIZI kirmizi=1 ilk=Yalniz Pages adimi (a2)"
                  and "ADIM=Kurulum HAL=KOSULMADI sebep=kurulum" in out and ":: pip install" not in out)
    rc2, _, son2 = kos(arac, depo(fikstur(A2JOB="serit-baska")))
    return kirmizi_ok and rc2 == 2 and son2 == "DAL_PROVA=OLCULEMEDI sebep=a2-job-yok", \
        "rc=%d %s | rc=%d %s" % (rc, son, rc2, son2)


EK_SERIT = """  serit-a5:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: "Ek serit adimi"
        run: exit 4
"""


def v_EK(arac):
    rc, _, son = kos(arac, depo(fikstur(EKNEEDS=", serit-a5", EKJOB=EK_SERIT)))
    rc2, _, son2 = kos(arac, depo(fikstur(EKNEEDS=", serit-a5")))
    return rc == 1 and son == "DAL_PROVA=KIRMIZI kirmizi=1 ilk=Ek serit adimi" and rc2 == 2 \
        and son2 == "DAL_PROVA=OLCULEMEDI sebep=serit-a5-job-yok", "rc=%d %s | rc=%d %s" % (rc, son, rc2, son2)


def v_P(arac):
    try:
        import yaml  # noqa: F401
    except ImportError:
        return False, "OLCULEMEDI: PyYAML yok (ayristirici paritesi olculemez)"
    notlar, ok = [], True
    for ad, agac in (("fikstur", depo(fikstur())), ("gercek", EV)):
        cikti = {}
        for ay in ("yaml", "satir"):
            rc, out, son = kos(arac, agac, "--liste", "--tum", "--ayristirici", ay)
            cikti[ay] = (rc, out)
        esit = cikti["yaml"] == cikti["satir"] and cikti["yaml"][0] == 0
        n = cikti["yaml"][1].count("ADIM_IMZA ")
        ok = ok and esit and n > 0
        notlar.append("%s esit=%s adim=%d" % (ad, esit, n))
    return ok, " · ".join(notlar)


def v_G(arac):
    rc, out, son = kos(arac, EV, "--liste")
    adlar = [s.split("\t", 1)[1] for s in out.splitlines() if s.startswith("ADIM_IMZA ")]
    ok = rc == 0 and len(adlar) >= 10 and adlar[0].startswith(CAPA_BAS) \
        and any(a.startswith(FOTO_KOSUCU) for a in adlar) and any(a.startswith("Turnstile bot kapisi") for a in adlar) and son == "ADIM_LISTE=%d" % len(adlar)
    return ok, "rc=%d adim=%d ilk=%s" % (rc, len(adlar), adlar[0] if adlar else "-")


VAKALAR = [("Y", v_Y), ("K", v_K), ("C", v_C), ("S", v_S), ("H", v_H), ("D", v_D), ("A", v_A), ("A2", v_A2), ("EK", v_EK),
           ("P", v_P), ("G", v_G)]

MUTANTLAR = [
    ("M-BOS-TURETIM", "    aralik = adimlar[bas[0]:son[0]]\n", "    aralik = []\n", {"Y", "G"}),
    ("M-ILK-KIRMIZIDA-DUR", "        if kirmizi_mi: kirmizi.append(ad)\n",
     "        if kirmizi_mi: kirmizi.append(ad); break\n", {"K"}),
    ("M-A2-ATLA", "    aralik = aralik + a2_turet(a2)\n", "", {"A2", "G"}),
    ("M-EK-ATLA", "        a2 = a2 + ek_adim\n", "        pass\n", {"EK", "G"}),
    ("M-SECRET-YESIL", '    return any("secrets." in v or "${{" in v for v in adim["env"].values())\n',
     "    return False\n", {"S"}),
]


def bataryayi_kos(arac, bas=True):
    kirmizi = set()
    for ad, f in VAKALAR:
        try:
            ok, detay = f(arac)
        except Exception as e:  # vaka cokerse KIRMIZI sayilir, gizlenmez
            ok, detay = False, "COKTU: %r" % e
        if not ok:
            kirmizi.add(ad)
        if bas:
            print("VAKA=%s %s :: %s" % (ad, "GECTI" if ok else "KIRMIZI", detay), flush=True)
    return kirmizi


def mutantlari_kos():
    with open(ARAC, encoding="utf-8") as f:
        kaynak = f.read()
    survivor = 0
    for ad, eski, yeni, beklenen in MUTANTLAR:
        if kaynak.count(eski) != 1:
            print("MUTANT=%s HUKUM=SURVIVOR sebep=capa-%d-kez" % (ad, kaynak.count(eski)), flush=True)
            survivor += 1
            continue
        d = gecici("dal-prova-mutant-")
        yol = os.path.join(d, "dal-deploy-prova.py")
        with open(yol, "w", encoding="utf-8") as f:
            f.write(kaynak.replace(eski, yeni))
        kirmizi = bataryayi_kos(yol, bas=False)
        oldu = beklenen <= kirmizi
        survivor += 0 if oldu else 1
        print("MUTANT=%s kirmizi=%s beklenen=%s HUKUM=%s" % (ad, sorted(kirmizi), sorted(beklenen),
                                                            "OLDU" if oldu else "SURVIVOR"), flush=True)
    return survivor


# ----------------------------------------------------------------------------- agir vaka
M4_ESKI, M4_YENI = '{"T4", "RR3"}', '{"T4"}'


def agir():
    kok = gecici("dal-prova-agir-")
    tar = os.path.join(kok, "ev.tar")
    git(EV, "archive", "--format=tar", "-o", tar, "HEAD")
    sonuc = []
    for etiket, boz in (("bozuk", True), ("saglam", False)):
        kopya = os.path.join(kok, etiket)
        os.makedirs(kopya)
        with tarfile.open(tar) as t:
            if hasattr(tarfile, "data_filter"):
                t.extractall(kopya, filter="data")
            else:
                t.extractall(kopya)
        if boz:
            hedef = os.path.join(kopya, "tools", "foto-uretec-kosucu-test.py")
            with open(hedef, encoding="utf-8") as f:
                satirlar = f.read().split("\n")
            m4 = [i for i, s in enumerate(satirlar) if s.lstrip().startswith('"M4": (') and M4_ESKI in s]
            if len(m4) != 1:
                print("AGIR=OLCULEMEDI sebep=m4-capa-%d-kez" % len(m4), flush=True)
                return False
            satirlar[m4[0]] = satirlar[m4[0]].replace(M4_ESKI, M4_YENI)
            with open(hedef, "w", encoding="utf-8") as f:
                f.write("\n".join(satirlar))
        git(kopya, "init", "-q")
        git(kopya, "add", "-A")
        git(kopya, "commit", "-q", "-m", "agir-" + etiket)
        t0 = time.time()
        rc, out, son = kos(ARAC, kopya, "--haric", "Kanca kablosu")
        sure = time.time() - t0
        if boz:
            ok = rc == 1 and son.startswith("DAL_PROVA=KIRMIZI") and ("ilk=" + FOTO_KOSUCU) in son
        else:
            ok = rc == 0 and son.startswith("DAL_PROVA=YESIL")
        for s in out.splitlines():
            if s.startswith("ADIM=") or s.startswith("AGAC_KIRLETILDI"):
                print("  [%s] %s" % (etiket, s), flush=True)
        print("AGIR=%s %s rc=%d sure=%.1fs :: %s" % (etiket, "GECTI" if ok else "KIRMIZI", rc, sure, son), flush=True)
        sonuc.append(ok)
        shutil.rmtree(kopya)
    return all(sonuc)


def main():
    agir_mi = "--agir" in sys.argv[1:]
    rc = 1
    try:
        kirmizi = bataryayi_kos(ARAC)
        survivor = mutantlari_kos()
        agir_ok = True
        if agir_mi:
            agir_ok = agir()
        else:
            print("AGIR=ATLANDI (M4/M5 kopya vakasi icin --agir ver)", flush=True)
        print("VAKA=%d/%d SURVIVOR=%d" % (len(VAKALAR) - len(kirmizi), len(VAKALAR), survivor), flush=True)
        rc = 0 if not kirmizi and survivor == 0 and agir_ok else 1
    finally:
        for d in GECICI:
            shutil.rmtree(d, ignore_errors=True)
        kalan = sum(1 for d in GECICI if os.path.exists(d))
        print("GECICI_DIZIN_KALAN=%d (olusturulan=%d)" % (kalan, len(GECICI)), flush=True)
        if kalan:
            rc = 1
    print("SONUC: %s" % ("YESIL" if rc == 0 else "KIRMIZI"), flush=True)
    sys.exit(rc)


if __name__ == "__main__":
    main()
