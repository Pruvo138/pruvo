#!/usr/bin/env python3
"""kral-sabah MEKANİK KOL kabul bataryası (13 Ara 2026, BaBa 06:4x hükmü · KraL).

Kullanım: python3 tools/sabah-teslim/kral-sabah-mekanik-test.py   (rc 0 = hepsi geçti)
Kaynak: aynı dizindeki kral-sabah.py (kanonik kopya; kurulu kopyaya `kur.py` taşır).

ÖNCE-KIRMIZI: `mekanik_kol` eklenmeden önceki kral-sabah.py'de M0 düşer (fonksiyon yok).
Kırmızı satırlar ELLE yazılmaz: modülün kendi `kirmizi_siniflandir()` çıktısından
üretilir (satır biçimi değişirse ayrıştırıcı da kırmızı yanar). Gerçek kutuya,
gerçek isci.sh'e, gerçek log'a DOKUNMAZ (hepsi geçici dizinde).
"""
import datetime as dt
import importlib.util
import os
import sys
import tempfile
import time
from pathlib import Path

KAYNAK = Path(__file__).with_name("kral-sabah.py")
gecen = kalan = 0


def dogrula(ad, kosul, ayrinti=""):
    global gecen, kalan
    if kosul:
        gecen += 1
        print("GECTI  %s" % ad)
    else:
        kalan += 1
        print("KALDI  %s  %s" % (ad, ayrinti))


def modul_yukle(isci_sh):
    os.environ["_KRAL_SABAH_ISCI_SH"] = str(isci_sh)
    spec = importlib.util.spec_from_file_location("kral_sabah_mekanik_alt", KAYNAK)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


# Fikstür kayıtları "şimdi"den en çok 50 dk geridedir; UTC 00:00-00:50 arasında düne düşer ve
# sınıflandırıcı onları (doğru olarak) bugünden saymaz → M1 sahte kırmızı (1 Oca 2027 00:08Z).
def an_taban(simdi=None):
    """Son bir saati AYNI UTC gününde kalan an: gece yarısından sonraki ilk saatte bir saat geri."""
    simdi = simdi or dt.datetime.now(dt.timezone.utc)
    return simdi if simdi.hour >= 1 else simdi - dt.timedelta(hours=1)


def kosum(rid, ad, conc, dakika_once, dal="main", sha="a" * 40, durum="completed", an=None):
    t = (an or an_taban()) - dt.timedelta(minutes=dakika_once)
    return {"databaseId": rid, "name": ad, "conclusion": conc, "status": durum,
            "headBranch": dal, "headSha": sha, "createdAt": t.strftime("%Y-%m-%dT%H:%M:%SZ")}


def main():
    # Kapali kip anahtarlari test ortamindan sizmasin (M12/M13 onlari ACIKCA kurar).
    os.environ.pop("_KRAL_SABAH_MEKANIK_KAPALI", None)
    os.environ.pop("_KRAL_SABAH_ROTASYON_KUTU", None)
    td = Path(tempfile.mkdtemp(prefix="kral-sabah-mekanik-"))
    try:
        cagri_kaydi = td / "argv.txt"
        sahte = td / "isci.sh"
        sahte.write_text("#!/bin/sh\necho \"$@\" > '%s'\nps -o pgid= -p $$ >> '%s'\n"
                         % (cagri_kaydi, cagri_kaydi))
        sahte.chmod(0o755)
        m = modul_yukle(sahte)
        dogrula("M0 mekanik_kol fonksiyonu VAR", hasattr(m, "mekanik_kol"))
        if not hasattr(m, "mekanik_kol"):
            raise SystemExit(1)
        m.MEKANIK_LOG = td / "mekanik.log"
        an = an_taban()
        bugun = an.date()

        # Gerçek sınıflandırıcıdan satırlar: 101 CANLI (ardıl yok) · 202 KAPANDI · 303 CANLI+ARDIL SÜRÜYOR
        data = [
            kosum(101, "Nöbet şeridi", "failure", 30, an=an),
            kosum(202, "Build & deploy", "failure", 40, an=an),
            kosum(203, "Build & deploy", "success", 20, an=an),
            kosum(303, "Spec ifsasi", "failure", 50, an=an),
            kosum(304, "Spec ifsasi", None, 5, durum="in_progress", an=an),
        ]
        kirmizi, _h, canli_n, kapanan_n = m.kirmizi_siniflandir(data, bugun)
        blok = "\n".join(kirmizi)
        adaylar = m.mekanik_adaylari(blok)
        dogrula("M1 gercek satir bicimi ayristirilir: yalniz CANLI+ardili kosmayan aday",
                [a[0] for a in adaylar] == ["101"],
                "adaylar=%s canli_n=%d kapanan=%d\n%s" % (adaylar, canli_n, kapanan_n, blok))
        gece = []
        for dk in (0, 8, 49, 59, 60):
            g = an_taban(dt.datetime(2027, 1, 1, tzinfo=dt.timezone.utc) + dt.timedelta(minutes=dk))
            satirlar = m.kirmizi_siniflandir([kosum(101, "Nöbet şeridi", "failure", 50, an=g)], g.date())[0]
            gece.append([a[0] for a in m.mekanik_adaylari("\n".join(satirlar))] == ["101"])
        dogrula("M22 UTC gece yarisi: fikstur ayni gunde kalir (00:00 00:08 00:49 00:59 01:00)",
                all(gece), str(gece))

        spec = td / "KraL-Tamirci-test.md"
        spec.write_text("# spec\n")
        cagrilar = []

        def baslat(yol):
            cagrilar.append(yol)
            return 4242, None

        satir, engel = m.mekanik_kol(spec, blok, ci_hukum="OK", kuru=False, fikstur=False,
                                     spec_var=True, kutu_txt="",
                                     job_okuyucu=lambda r: frozenset({"hijyen-a3"}),
                                     baslatici=baslat)
        dogrula("M2 bilinmeyen canli kirmizi -> BASLADI, baslatici 1 kez, isaret yazildi",
                satir.startswith("MEKANIK_KOL=BASLADI pid=4242") and not engel
                and len(cagrilar) == 1 and Path(str(spec) + ".mekanik").is_file(), satir)

        satir, engel = m.mekanik_kol(spec, blok, ci_hukum="OK", kuru=False, fikstur=False,
                                     spec_var=True, kutu_txt="",
                                     job_okuyucu=lambda r: frozenset({"hijyen-a3"}),
                                     baslatici=baslat)
        dogrula("M3 ayni gun ikinci cagri -> ATLANDI ZATEN_BASLADI, baslatici cagrilmaz",
                "sebep=ZATEN_BASLADI" in satir and len(cagrilar) == 1, satir)
        Path(str(spec) + ".mekanik").unlink()

        satir, engel = m.mekanik_kol(spec, blok, ci_hukum="OK", kuru=False, fikstur=False,
                                     spec_var=True, kutu_txt="",
                                     job_okuyucu=lambda r: frozenset({"cron-nabzi"}),
                                     baslatici=baslat)
        dogrula("M4 yalniz cron-nabzi (NABIZ) -> BILINEN, ATLANDI CANLI_YOK",
                "sebep=CANLI_YOK" in satir and "bilinen=1" in satir and len(cagrilar) == 1, satir)

        satir, engel = m.mekanik_kol(spec, blok, ci_hukum="OK", kuru=False, fikstur=False,
                                     spec_var=True,
                                     kutu_txt="- run 101 BİLİNEN: kronik, tamir yok\n- run 1010 baska",
                                     job_okuyucu=lambda r: frozenset({"hijyen-a3"}),
                                     baslatici=baslat)
        dogrula("M5 kutuda BILINEN damgali run -> tetik DEGIL",
                "sebep=CANLI_YOK" in satir and "bilinen=1" in satir and len(cagrilar) == 1, satir)

        satir, engel = m.mekanik_kol(spec, blok, ci_hukum="OK", kuru=False, fikstur=False,
                                     spec_var=True, kutu_txt="- run 1010 BİLİNEN",
                                     job_okuyucu=lambda r: frozenset({"cron-nabzi", "hijyen-a3"}),
                                     baslatici=baslat)
        dogrula("M6 cron-nabzi + baska job -> BILINEN DEGIL (kume TAM esitlik); 1010 damgasi 101'i ORTMEZ",
                satir.startswith("MEKANIK_KOL=BASLADI") and len(cagrilar) == 2, satir)
        Path(str(spec) + ".mekanik").unlink()

        satir, engel = m.mekanik_kol(spec, blok, ci_hukum="OK", kuru=False, fikstur=False,
                                     spec_var=True, kutu_txt="",
                                     job_okuyucu=lambda r: None, baslatici=baslat)
        dogrula("M7 job kumesi OLCULEMEDI -> canli sayilir (fail-closed) ve basladi",
                satir.startswith("MEKANIK_KOL=BASLADI") and "job_olculemedi=1" in satir, satir)
        Path(str(spec) + ".mekanik").unlink()

        s1, e1 = m.mekanik_kol(spec, blok, ci_hukum="OK", kuru=True, fikstur=False, spec_var=True,
                               baslatici=baslat)
        s2, e2 = m.mekanik_kol(spec, blok, ci_hukum="OK", kuru=False, fikstur=True, spec_var=True,
                               baslatici=baslat)
        dogrula("M8 --kuru / fikstur -> ATLANDI, baslatma YOK",
                s1 == "MEKANIK_KOL=ATLANDI sebep=KURU" and s2 == "MEKANIK_KOL=ATLANDI sebep=FIKSTUR"
                and not e1 and not e2 and len(cagrilar) == 3, "%s | %s" % (s1, s2))

        s1, e1 = m.mekanik_kol(td / "yok.md", blok, ci_hukum="OK", kuru=False, fikstur=False,
                               spec_var=True, baslatici=baslat)
        s2, e2 = m.mekanik_kol(spec, blok, ci_hukum="OLCULEMEDI", kuru=False, fikstur=False,
                               spec_var=True, baslatici=baslat)
        dogrula("M9 spec yok / CI olculemedi -> ENGEL (rc yukselir), baslatma YOK",
                "sebep=SPEC_YOK" in s1 and e1 and "sebep=CI_OLCULEMEDI" in s2 and e2
                and len(cagrilar) == 3, "%s | %s" % (s1, s2))

        s, e = m.mekanik_kol(spec, blok, ci_hukum="OK", kuru=False, fikstur=False, spec_var=True,
                             kutu_txt="", job_okuyucu=lambda r: frozenset({"x"}),
                             baslatici=lambda y: (None, "ISCI_SH_YOK:/yok"))
        dogrula("M10 baslatici engeli -> ENGEL satiri + isaret YAZILMAZ",
                s.startswith("MEKANIK_KOL=ENGEL sebep=ISCI_SH_YOK") and e
                and not Path(str(spec) + ".mekanik").exists(), s)

        # M11 GERCEK baslatici, SAHTE isci.sh: argv + ayrik oturum.
        # REPO gecici dizine yonlenir: CI'da /Users/okan/dev/pruvo YOK (Popen cwd'si).
        m.REPO = td
        s, e = m.mekanik_kol(spec, blok, ci_hukum="OK", kuru=False, fikstur=False, spec_var=True,
                             kutu_txt="", job_okuyucu=lambda r: frozenset({"x"}))
        for _ in range(50):
            if cagri_kaydi.is_file() and len(cagri_kaydi.read_text().splitlines()) >= 2:
                break
            time.sleep(0.1)
        satirlar = cagri_kaydi.read_text().splitlines() if cagri_kaydi.is_file() else []
        beklenen = "sonnet %s %s tamir" % (m.REPO, spec)
        pgid = satirlar[1].strip() if len(satirlar) > 1 else ""
        dogrula("M11 gercek baslatici: argv `sonnet <ev> <spec> tamir` + AYRIK surec grubu",
                s.startswith("MEKANIK_KOL=BASLADI") and satirlar[:1] == [beklenen]
                and pgid and pgid != str(os.getpgid(0)),
                "satir=%s kayit=%s kendi_pgid=%s" % (s, satirlar, os.getpgid(0)))
        isaret = Path(str(spec) + ".mekanik")
        if isaret.exists():
            isaret.unlink()
        n_once = len(cagrilar)

        # M12 KAPALI anahtari: bilinmeyen CANLI kirmizi VARKEN bile baslatma YOK
        os.environ["_KRAL_SABAH_MEKANIK_KAPALI"] = "1"
        try:
            s, e = m.mekanik_kol(spec, blok, ci_hukum="OK", kuru=False, fikstur=False,
                                 spec_var=True, kutu_txt="",
                                 job_okuyucu=lambda r: frozenset({"hijyen-a3"}),
                                 baslatici=baslat)
        finally:
            os.environ.pop("_KRAL_SABAH_MEKANIK_KAPALI", None)
        dogrula("M12 _KRAL_SABAH_MEKANIK_KAPALI -> ATLANDI KAPALI, baslatma ve isaret YOK",
                s == "MEKANIK_KOL=ATLANDI sebep=KAPALI" and not e
                and len(cagrilar) == n_once and not isaret.exists(), s)

        # M13 sabah-kabul kumu (_KRAL_SABAH_ROTASYON_KUTU, BOS deger dahil) -> FIKSTUR
        os.environ["_KRAL_SABAH_ROTASYON_KUTU"] = ""
        try:
            s, e = m.mekanik_kol(spec, blok, ci_hukum="OK", kuru=False, fikstur=False,
                                 spec_var=True, kutu_txt="",
                                 job_okuyucu=lambda r: frozenset({"hijyen-a3"}),
                                 baslatici=baslat)
        finally:
            os.environ.pop("_KRAL_SABAH_ROTASYON_KUTU", None)
        dogrula("M13 batarya kumu tanimli (bos bile) -> ATLANDI FIKSTUR, baslatma YOK",
                s == "MEKANIK_KOL=ATLANDI sebep=FIKSTUR" and not e
                and len(cagrilar) == n_once and not isaret.exists(), s)

        # M14 KONTROL: anahtarlar kalkinca ayni girdi BASLATIR (M12/M13 bos yesil degil)
        s, e = m.mekanik_kol(spec, blok, ci_hukum="OK", kuru=False, fikstur=False,
                             spec_var=True, kutu_txt="",
                             job_okuyucu=lambda r: frozenset({"hijyen-a3"}),
                             baslatici=baslat)
        dogrula("M14 KONTROL anahtarsiz ayni girdi -> BASLADI",
                s.startswith("MEKANIK_KOL=BASLADI") and len(cagrilar) == n_once + 1, s)

        # M15-M17 MEKANIK KOL KAYDI (BaBa 14 Ara 03:5x): bekcinin
        # KANIT_VAR_TAMIR_BORCU_YOK kolu bu kaydi OKUR — yazici/okuyucu bicimi
        # BEKCININ KENDI fonksiyonuyla capraz olculur (ikinci desen yazilmaz).
        bekci_yol = KAYNAK.parent.parent / "nobet-onarim" / "cron" / "cip_dogum_bekcisi.py"
        bspec = importlib.util.spec_from_file_location("cdb_mekanik_kayit", bekci_yol)
        bekci = importlib.util.module_from_spec(bspec)
        bspec.loader.exec_module(bekci)
        yerel_bugun = dt.date.today()
        spec2 = td / "KraL-Tamirci-kayit.md"
        spec2.write_text("# spec\n")
        s, e = m.mekanik_kol(spec2, blok, ci_hukum="OK", kuru=False, fikstur=False,
                             spec_var=True, kutu_txt="",
                             job_okuyucu=lambda r: frozenset({"cron-nabzi"}),
                             baslatici=baslat)
        hata = m.mekanik_kaydi_yaz(spec2, yerel_bugun, s)
        kayit = Path(str(spec2) + m.MEKANIK_KAYIT_EKI)
        dogrula("M15 CANLI_YOK kaydi yazilir ve bekci okuyucusu YESIL der",
                hata is None and kayit.is_file()
                and bekci.tamir_borcu_yok_olc(yerel_bugun, spec2) is True
                and m.MEKANIK_KAYIT_EKI == bekci.MEKANIK_KAYIT_EKI,
                "%s | %s | %s" % (s, hata, kayit.read_text() if kayit.is_file() else "YOK"))
        once = kayit.read_text()
        yazilan = [m.mekanik_kaydi_yaz(spec2, yerel_bugun, "MEKANIK_KOL=ATLANDI sebep=%s" % x)
                   for x in ("KAPALI", "KURU", "FIKSTUR")]
        dogrula("M16 KAPALI/KURU/FIKSTUR kayit YAZMAZ (gunun kaydini ezmez)",
                yazilan == [None, None, None] and kayit.read_text() == once, kayit.read_text())
        hata = m.mekanik_kaydi_yaz(td / "yok-dizin" / "spec.md", yerel_bugun, s)
        dogrula("M17 yazilamayan kayit hata DONER (sessiz gecmez)", bool(hata), str(hata))

        # M18-M20 KOL TALIMATI (BaBa 23 Ara): 23 Ara 07:22'de kol iscisi, acik dalda zaten
        # onarilmis satiri ikinci kez onarip yerel main'e aldi. Uretilen spec iki kurali tasir.
        m._motor_raporu_bolumu = lambda _t: "## MOTOR"
        metin = m.build_spec(bugun, [], blok, "", "", "", 1, 0, 0,
                             dict.fromkeys(("kutu", "kalemler", "devam", "gh", "git"), True))
        disiplin = metin.split("## DİSİPLİN", 1)[-1].split("\n## ", 1)[0]
        dogrula("M18 talimat: onarimdan ONCE acik dallara bakilir, onarilmissa DUR",
                "--branches --remotes --not origin/main -- <dosya>" in disiplin
                and "HUKUM=DALDA_ONARILMIS" in disiplin, disiplin)
        dogrula("M19 talimat: main'e alma yok, onarim-commit.py kosulmaz",
                "main'e merge/push YOK" in disiplin
                and "`tools/onarim-commit.py` KOŞULMAZ" in disiplin, disiplin)
        dogrula("M20 kol emekli motorla acilmaz", m.MEKANIK_MOTOR in ("sonnet", "haiku"),
                m.MEKANIK_MOTOR)
        # M21 (BaBa 23 Ara): kapanan iscilerin agaclari 28'e birikip diski doldurdu.
        dogrula("M21 talimat: isci kapanista kendi agacini kaldirir, zorlama yok",
                "`git worktree remove <ağaç>`" in disiplin and "`--force` YOK" in disiplin
                and "AGAC=KALDI " in disiplin, disiplin[-400:])
    finally:
        for p in sorted(td.rglob("*"), reverse=True):
            p.unlink() if p.is_file() else p.rmdir()
        td.rmdir()
    print("SONUC: %d gecti, %d kaldi" % (gecen, kalan))
    return 0 if kalan == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
