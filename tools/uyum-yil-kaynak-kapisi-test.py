#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""KABUL — `uyum-yil-kaynak-kapisi.py` capraz testi: 10 VAKA + 5 MUTANT.

  python3 tools/uyum-yil-kaynak-kapisi-test.py            # rc=0 olmali
  python3 tools/uyum-yil-kaynak-kapisi-test.py --rapor    # ayrintili (vaka/mutant)

NE OLCEYIZ (Okan, 3 Ara 2026): otomobil/motosiklet uyumunda aciklamaya YAZILAN yil
KAYNAKSIZ olmamali. Kapi, hedefteki YENI yil jetonlarini (tabanla farki) defterdeki
kaynakli satirlarla karsilastirir; karsiligi olmayan her (id, yil) KIRMIZI'dir.

VARSA SOZLESMESI
  Y1  yeni yil + kaynakli defter            -> YESIL   rc0
  Y2  yeni yil, defterde satiri YOK          -> KIRMIZI rc1  + `KAYNAKSIZ id=.. yil=..`
  Y3  yil tabanda ZATEN var                  -> sayilmaz, YESIL rc0 (yeni_yil=0)
  Y4  kaynak "kitap" (http:// yok)           -> KIRMIZI rc1
  Y5  yil BASKA id'nin satirinda             -> KIRMIZI rc1
  Y6  bozuk JSONL satiri                     -> OLCULEMEDI rc2
  Y7  "2012-2019" satiri iki yili da kapsar  -> YESIL rc0 (yeni_yil=2 kapsanan=2)
  Y8  yeni id (tabanda yok)                 -> tum yillari yeni, YESIL rc0
  Y9  ayni id+yil tabanda 1, hedefte 2 kez   -> 1 yeni (coklu kume), kaynakli YESIL rc0
  Y10 ayni id+yil tabanda 1, hedefte 2, defter bos -> KIRMIZI rc1 (tekil kume kacirirdi)

MUTANT SOZLESMESI (kapinin IZOLE kopyasinda metin degistirme)
  M1 taban dusumu kaldirildi · M2 kaynak bicim kontrolu kaldirildi
  M3 id eslesmesi kaldirildi · M4 OLCULEMEDI -> rc0 · M5 coklu kume -> tekil kume
  Her mutant EN AZ bir vakayi YANLIS hükme goturmelidir (yakalanmali).

SAHTE REPO: `git init` YALNIZ tempfile dizininde kurulur. Gercek depo (~/dev/pruvo)
hicbir zaman `git init` / yazma / `rm -rf` almaz; test yalniz kendi gecici dizininde
calisir ve is bitince dizini SILER (Okan: diskte iz birakma).
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from git_ortami import git_ortami, sentetik_git  # noqa: E402

GATE = os.path.join(HERE, "uyum-yil-kaynak-kapisi.py")

VAKA_SAYISI = 10
MUTANT_SAYISI = 5


def u(pid, aciklama):
    return {"id": pid, "aciklama": aciklama}


def kaynak(pid):
    return "https://ornek.example.com/urun/%s" % pid


VAKALAR = [
    {
        "ad": "Y1",
        "aciklama": "yeni yil + kaynakli defter -> YESIL",
        "base": [u("p1", "Alfa 2005 parca")],
        "hedef": [u("p1", "Alfa 2005 2011 parca")],
        "defter": [{"id": "p1", "yil": "2011", "kaynak": kaynak("p1")}],
        "rc": 0, "sonuc": "YESIL", "yeni_yil": 1, "kapsanan": 1,
    },
    {
        "ad": "Y2",
        "aciklama": "yeni yil, defterde satiri YOK -> KIRMIZI + KAYNAKSIZ satiri",
        "base": [u("p1", "Alfa 2005 parca")],
        "hedef": [u("p1", "Alfa 2005 2011 parca")],
        "defter": [{"id": "p1", "yil": "2005", "kaynak": kaynak("p1")}],
        "rc": 1, "sonuc": "KIRMIZI", "kaynaksiz": 1,
        "kaynaksiz_listesi": [("p1", "2011")],
    },
    {
        "ad": "Y3",
        "aciklama": "yil tabanda zaten var -> sayilmaz, YESIL",
        "base": [u("p1", "Alfa 2005 2011 parca")],
        "hedef": [u("p1", "Alfa 2005 2011 parca")],
        "defter": [],
        "rc": 0, "sonuc": "YESIL", "yeni_yil": 0, "kapsanan": 0,
    },
    {
        "ad": "Y4",
        "aciklama": "kaynak 'kitap' (http yok) -> KIRMIZI",
        "base": [u("p1", "Alfa 2005 parca")],
        "hedef": [u("p1", "Alfa 2005 2011 parca")],
        "defter": [{"id": "p1", "yil": "2011", "kaynak": "kitap: Alfa 2005-2011"}],
        "rc": 1, "sonuc": "KIRMIZI", "kaynaksiz": 1,
        "kaynaksiz_listesi": [("p1", "2011")],
    },
    {
        "ad": "Y5",
        "aciklama": "yil baska id'nin satirinda -> KIRMIZI",
        "base": [u("p1", "Alfa 2005 parca")],
        "hedef": [u("p1", "Alfa 2005 2011 parca")],
        "defter": [{"id": "pBASKA", "yil": "2011", "kaynak": kaynak("p-baska")}],
        "rc": 1, "sonuc": "KIRMIZI", "kaynaksiz": 1,
        "kaynaksiz_listesi": [("p1", "2011")],
    },
    {
        "ad": "Y6",
        "aciklama": "bozuk JSONL satiri -> OLCULEMEDI rc2",
        "base": [u("p1", "Alfa 2005 parca")],
        "hedef": [u("p1", "Alfa 2005 2011 parca")],
        "defter_raw": '{"id": "p1", "yil": "2011", "kaynak"\n',
        "rc": 2, "sonuc": "OLCULEMEDI",
    },
    {
        "ad": "Y7",
        "aciklama": "'2012-2019' satiri iki yili da kapsar -> YESIL",
        "base": [u("p1", "Alfa 2005 parca")],
        "hedef": [u("p1", "Alfa 2012 2019 parca")],
        "defter": [{"id": "p1", "yil": "2012-2019", "kaynak": kaynak("p1")}],
        "rc": 0, "sonuc": "YESIL", "yeni_yil": 2, "kapsanan": 2,
    },
    {
        "ad": "Y8",
        "aciklama": "yeni id (tabanda yok) -> tum yillari yeni, YESIL",
        "base": [u("p1", "Alfa 2005 parca")],
        "hedef": [u("p1", "Alfa 2005 parca"), u("pYENI", "Teta 1999 2024 parca")],
        "defter": [{"id": "pYENI", "yil": "1999", "kaynak": kaynak("p-yeni")},
                   {"id": "pYENI", "yil": "2024", "kaynak": kaynak("p-yeni")}],
        "rc": 0, "sonuc": "YESIL", "yeni_yil": 2, "kapsanan": 2,
    },
    {
        "ad": "Y9",
        "aciklama": "ayni id, ayni yil tabanda 1, hedefte 2 kez -> 1 yeni (coklu kume), kaynakli YESIL",
        "base": [u("p4", "Delta 2001 parca")],
        "hedef": [u("p4", "Delta 2001 parca. Uyum: Delta 2001")],
        "defter": [{"id": "p4", "yil": "2001", "kaynak": kaynak("p4")}],
        "rc": 0, "sonuc": "YESIL", "yeni_yil": 1, "kapsanan": 1,
    },
    {
        "ad": "Y10",
        "aciklama": "ayni id, mevcut yilin yanina AYNI yil kaynaksiz eklendi -> KIRMIZI (tekil kume kacirirdi)",
        "base": [u("p4", "Delta 2001 parca")],
        "hedef": [u("p4", "Delta 2001 parca. Uyum: Delta 2001")],
        "defter": [],
        "rc": 1, "sonuc": "KIRMIZI", "kaynaksiz": 1,
        "kaynaksiz_listesi": [("p4", "2001")],
    },
]

# (ad, aciklama, degistirilecek TAM metin, yerine gelen metin)
MUTANTLAR = [
    ("M1", "taban dusumu kaldirildi",
     '        yeni = yillar - base.get(pid, Counter())',
     '        yeni = yillar'),
    ("M5", "coklu kume tekil kumeye indirildi",
     '        yeni = yillar - base.get(pid, Counter())',
     '        yeni = Counter(set(yillar) - set(base.get(pid, Counter())))'),
    ("M2", "kaynak bicim kontrolu kaldirildi",
     '    return bool(m) and "." in host',
     '    return True'),
    ("M3", "id eslesmesi kaldirildi",
     '    return str(satir.get("id", "")).strip() == str(pid).strip()',
     '    return True'),
    ("M4", "OLCULEMEDI -> rc0",
     'OLCULEMEDI_RC = 2',
     'OLCULEMEDI_RC = 0'),
]


def git_calistir(repo, *args):
    """Sentetik depoda git cagrisi — KANONIK yol (tools/git_ortami.py).

    NEDEN kanonik: sentetik `git init` dogrudan subprocess ile cagrilinirsa depo
    KESIFI miras alinan GIT_* ile GERCEK depoya kayabilir (9 Eki 2026 kazasi) ve
    pre-commit'teki sentetik-git sizinti kapisi bu dosyayi REDDeder. Tek kapi:
    `sentetik_git` — kimlik `-c` ile gecer, hicbir config dosyasi yazilmaz.
    """
    p = sentetik_git(repo, *args, capture_output=True, text=True,
                     ayarlar=("-c", "commit.gpgsign=false"))
    if p.returncode != 0:
        raise RuntimeError("git %s basarisiz: %s"
                           % (" ".join(args), (p.stdout or "") + (p.stderr or "")))
    return p.stdout or ""


def hata(yol, metin):
    with open(yol, "w", encoding="utf-8") as f:
        f.write(metin)


def kapi_calistir(kapi_yolu, repo, taban, hedef, defterler):
    argv = [sys.executable, kapi_yolu, "--taban", taban, "--hedef", hedef]
    for d in defterler:
        argv += ["--defter", d]
    # GIT_* baglami SIZDIRILMASIN: kapi kendi icinde `git show` cagiriyor; miras
    # alinan GIT_DIR onu sahte repo yerine GERCEK depoya baglardi.
    # PYTHONPATH: MUTANT kopyasi gecici dizinde oldugu icin kanonik `git_ortami`
    # modulunu kendi dizininde BULAMAZ; ikinci kopya acmadan orijinali PYTHONPATH
    # uzerinden cozuyoruz (kapinin kendi dizini de sys.path'e ekliyor).
    ortam = git_ortami()
    ortam["PYTHONPATH"] = HERE + os.pathsep + ortam.get("PYTHONPATH", "")
    p = subprocess.run(argv, cwd=repo, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       env=ortam)
    return p.returncode, p.stdout.decode("utf-8", "replace")


def hukmun(cikti):
    for s in ("SONUC=YESIL", "SONUC=KIRMIZI", "SONUC=OLCULEMEDI"):
        if s in cikti:
            return s
    return "SONUC_YOK"


def vaka_bekle(case, rc, cikti):
    """Beklenen hukumden sapma var mi? Sapma listesi doner (bos = tamam)."""
    sapma = []
    if rc != case["rc"]:
        sapma.append("rc=%d beklenen=%d" % (rc, case["rc"]))
    bek = case["sonuc"]
    if bek == "YESIL":
        satir = "SONUC=YESIL yeni_yil=%d kapsanan=%d" % (case["yeni_yil"], case["kapsanan"])
        if satir not in cikti:
            sapma.append("beklenen satir yok: %s" % satir)
    elif bek == "KIRMIZI":
        satir = "SONUC=KIRMIZI kaynaksiz=%d" % case["kaynaksiz"]
        if satir not in cikti:
            sapma.append("beklenen satir yok: %s" % satir)
        for pid, yil in case.get("kaynaksiz_listesi", []):
            if ("KAYNAKSIZ id=%s yil=%s" % (pid, yil)) not in cikti:
                sapma.append("KAYNAKSIZ satiri yok: id=%s yil=%s" % (pid, yil))
    elif bek == "OLCULEMEDI":
        if "SONUC=OLCULEMEDI" not in cikti:
            sapma.append("SONUC=OLCULEMEDI yok")
    return sapma


def main():
    ayrinti = "--rapor" in sys.argv[1:]

    if not os.path.isfile(GATE):
        print("KAPI YOK: %s — test calistirilamaz." % GATE)
        print("SONUC KIRMIZI vaka=0/%d mutant=0/%d" % (VAKA_SAYISI, MUTANT_SAYISI))
        return 1

    gecici = tempfile.mkdtemp(prefix="yil-kaynak-test-")
    repo = os.path.join(gecici, "sahte-repo")
    defter_dizini = os.path.join(gecici, "defterler")
    os.makedirs(repo)
    os.makedirs(defter_dizini)

    vaka_artan = 0
    mutant_artan = 0
    try:
        # --- SAHTE REPO (yalniz gecici dizin) ---
        git_calistir(repo, "init", "-q")

        # --- HER VAKA icin: taban etiketi + hedef etiketi ---
        ref_hedefleri = {}
        for i, case in enumerate(VAKALAR, 1):
            for rol, veri in (("b", case["base"]), ("t", case["hedef"])):
                etiket = "%s%d" % (rol, i)
                hata(os.path.join(repo, "urunler.json"),
                     json.dumps(veri, ensure_ascii=False, indent=1))
                git_calistir(repo, "add", "urunler.json")
                git_calistir(repo, "commit", "-q", "--allow-empty", "-m", etiket)
                git_calistir(repo, "tag", etiket)
                ref_hedefleri[(case["ad"], rol)] = etiket

        # --- DEFTER dosyalari (jsonl) ---
        defter_yollari = {}
        for i, case in enumerate(VAKALAR, 1):
            yol = os.path.join(defter_dizini, "%s.jsonl" % case["ad"])
            if "defter_raw" in case:
                hata(yol, case["defter_raw"])
            else:
                hata(yol, "".join(json.dumps(s, ensure_ascii=False) + "\n"
                                  for s in case.get("defter", [])))
            defter_yollari[case["ad"]] = yol

        # --- VAKALAR ---
        for case in VAKALAR:
            rc, cikti = kapi_calistir(
                GATE, repo,
                ref_hedefleri[(case["ad"], "b")],
                ref_hedefleri[(case["ad"], "t")],
                [defter_yollari[case["ad"]]])
            sapma = vaka_bekle(case, rc, cikti)
            if sapma:
                print("[KIRMIZI] %s — %s" % (case["ad"], case["aciklama"]))
                for s in sapma:
                    print("        sapma: %s" % s)
                print("        cikti: %s" % cikti.strip().replace("\n", " | "))
            else:
                vaka_artan += 1
                if ayrinti:
                    print("[YESIL]   %s — %s (rc=%d)" % (case["ad"], case["aciklama"], rc))

        # --- MUTANTLAR (kapinin IZOLE kopyasi) ---
        kaynak_kod = open(GATE, "r", encoding="utf-8").read()
        for ad, aciklama, eski, yeni in MUTANTLAR:
            kopya_yolu = os.path.join(gecici, "mutant-%s.py" % ad)
            if kaynak_kod.count(eski) != 1:
                print("[KIRMIZI] %s — mutant metni kapida %d kez bulundu (BEKLENEN 1); "
                      "mutant UYGULANAMADI." % (ad, kaynak_kod.count(eski)))
                continue
            hata(kopya_yolu, kaynak_kod.replace(eski, yeni))
            yakalanan = []
            bozuk = []
            for case in VAKALAR:
                rc, cikti = kapi_calistir(
                    kopya_yolu, repo,
                    ref_hedefleri[(case["ad"], "b")],
                    ref_hedefleri[(case["ad"], "t")],
                    [defter_yollari[case["ad"]]])
                if hukmun(cikti) == "SONUC_YOK":
                    # Mutant CALISMADI (import/çökme). Bu "yakalama" DEGILDIR: mutant
                    # yalniz kendi mutasyonu yuzunden huke degistirmisse yakalanmis sayilir.
                    bozuk.append(case["ad"])
                    continue
                sapma = vaka_bekle(case, rc, cikti)
                if sapma:
                    yakalanan.append(case["ad"])
            if bozuk:
                print("[KIRMIZI] %s — %s (mutant BOZUK: SONUC satiri yok, vaka: %s)"
                      % (ad, aciklama, ",".join(bozuk)))
            elif yakalanan:
                mutant_artan += 1
                if ayrinti:
                    print("[YESIL]   %s — %s (yakalayan vaka: %s)"
                          % (ad, aciklama, ",".join(yakalanan)))
            else:
                print("[KIRMIZI] %s — %s (hicbir vakayi bozadi; MUTANT YAKALANMADI)"
                      % (ad, aciklama))
    finally:
        shutil.rmtree(gecici, ignore_errors=True)
        silindi = not os.path.exists(gecici)
        print("TEMIZLIK gecici dizin: %s -> %s"
              % (gecici, "SILINDI" if silindi else "KALDI (SORUN)"))

    if vaka_artan == VAKA_SAYISI and mutant_artan == MUTANT_SAYISI and silindi:
        print("SONUC YESIL vaka=%d/%d mutant=%d/%d"
              % (vaka_artan, VAKA_SAYISI, mutant_artan, MUTANT_SAYISI))
        return 0
    print("SONUC KIRMIZI vaka=%d/%d mutant=%d/%d"
          % (vaka_artan, VAKA_SAYISI, mutant_artan, MUTANT_SAYISI))
    return 1


if __name__ == "__main__":
    sys.exit(main())
